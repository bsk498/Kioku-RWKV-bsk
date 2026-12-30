"""Where Kioku's processor time goes: each thread's, from Mach (iOS and macOS; None elsewhere), and what the threads
are."""

from __future__ import annotations

import collections
import contextlib
import logging
import sys
import threading
from collections.abc import Iterator
from typing import Any

logger = logging.getLogger(__name__)

Times = dict[int, tuple[str, float]]  # the thread's system id: (its name, seconds of processor time so far)

# What a thread is, from its name: the first of these that fits
KINDS = MAIN, ENGINE, QT, WEB, TASKS, SYSTEM, OTHER = (
    "Main (taps, Python, drawing)",
    "Anki engine and RWKV",
    "Qt",
    "Web pages (Kioku's side)",
    "Background tasks",
    "iOS system work",
    "Other",
)
ENGINE_WORDS = ("rayon", "tokio", "rwkv", "ort", "onnx", "backend", "rslib", "candle")


def kind(name: str) -> str:
    low = (name or "").lower()
    if low in ("mainthread", "main") or low.startswith("com.apple.main-thread"):
        return MAIN
    if any(word in low for word in ENGINE_WORDS):
        return ENGINE
    if "qt" in low or (low.startswith("q") and "thread" in low):
        return QT
    if "webkit" in low or "javascript" in low or low.startswith("wk"):
        return WEB
    if low.startswith(("threadpoolexecutor", "thread-", "kioku", "anki")) or "sync" in low:
        return TASKS
    if low.startswith(("com.apple", "gcd")) or "dispatch" in low:
        return SYSTEM
    return OTHER


def groups(before: Times | None, after: Times | None, seconds: float) -> list[tuple[str, float]]:
    """% of one core by kind of thread between two readings, busiest first."""
    if not before or not after or seconds <= 0:
        return []
    used: dict[str, float] = collections.defaultdict(float)
    for tid, (name, secs) in after.items():
        spent = secs - before.get(tid, (name, secs))[1]
        if spent > 0:
            used[kind(name)] += spent
    return sorted(((k, v / seconds * 100) for k, v in used.items()), key=lambda kv: -kv[1])


def busiest(before: Times, after: Times, seconds: float, top: int) -> list[tuple[str, float]]:
    """% of one core by thread between two readings, those with the same name together (a pool's workers)."""
    used: dict[str, float] = collections.defaultdict(float)
    for tid, (name, secs) in after.items():
        spent = secs - before.get(tid, (name, 0.0))[1]
        if spent > 0:
            used[name or f"thread {tid}"] += spent
    ranked = sorted(used.items(), key=lambda kv: -kv[1])[:top]
    return [(name, spent / max(0.001, seconds) * 100) for name, spent in ranked]


# --- Mach ---------------------------------------------------------------------------------------

_mach: Any = None  # libSystem with its argument types set; False when it can't be used

# thread_info's flavours, and how many 32-bit words each fills
BASIC = (3, 10)  # user s, µs, system s, µs, …
IDENTIFIER = (4, 6)  # the thread's id (64 bits), …
EXTENDED = (5, 28)  # … its name, 64 bytes from byte 48


def times() -> Times | None:
    """Every thread's. Named as Python's threading has it, else as the thread itself does (Qt, Anki's engine)."""
    global _mach
    if _mach is False or sys.platform not in ("ios", "darwin"):
        return None
    try:
        if _mach is None:
            _mach = _library()
        named = {t.native_id: t.name for t in threading.enumerate() if t.native_id}
        out: Times = {}
        with _ports(_mach) as ports:
            for port in ports:
                ident, basic = _info(port, IDENTIFIER), _info(port, BASIC)
                if ident is None or basic is None:
                    continue
                tid = ident[0] | (ident[1] << 32)
                name = named.get(tid, "") or _own_name(port)
                out[tid] = (name, basic[0] + basic[1] / 1e6 + basic[2] + basic[3] / 1e6)
        return out
    except OSError:  # (Mach said no: this reading only)
        logger.debug("no threads' times", exc_info=True)
        return None
    except Exception:
        logger.warning("per-thread CPU unavailable", exc_info=True)
        _mach = False
        return None


def _library() -> Any:
    import ctypes

    lib = ctypes.CDLL(None)
    u32, p_u32 = ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)
    lib.task_threads.argtypes = [u32, ctypes.POINTER(p_u32), p_u32]
    lib.thread_info.argtypes = [u32, ctypes.c_int, ctypes.c_void_p, p_u32]
    lib.mach_port_deallocate.argtypes = [u32, u32]
    lib.vm_deallocate.argtypes = [u32, ctypes.c_size_t, ctypes.c_size_t]
    for call in (lib.task_threads, lib.thread_info, lib.mach_port_deallocate, lib.vm_deallocate):
        call.restype = ctypes.c_int
    return lib


@contextlib.contextmanager
def _ports(lib: Any) -> Iterator[list[int]]:
    """A port to each thread, given back at the end with the list they came in."""
    import ctypes

    task = ctypes.c_uint32.in_dll(lib, "mach_task_self_").value
    found, count = ctypes.POINTER(ctypes.c_uint32)(), ctypes.c_uint32(0)
    if lib.task_threads(task, ctypes.byref(found), ctypes.byref(count)) != 0:
        raise OSError("task_threads")
    ports = [found[i] for i in range(count.value)]
    try:
        yield ports
    finally:
        for port in ports:
            lib.mach_port_deallocate(task, port)
        size = count.value * ctypes.sizeof(ctypes.c_uint32)
        lib.vm_deallocate(task, ctypes.cast(found, ctypes.c_void_p).value or 0, size)


def _info(port: int, flavour: tuple[int, int]) -> Any:
    """What thread_info says; None for a thread that has ended since."""
    import ctypes

    number, words = flavour
    out, count = (ctypes.c_uint32 * words)(), ctypes.c_uint32(words)
    return out if _mach.thread_info(port, number, out, ctypes.byref(count)) == 0 else None


def _own_name(port: int) -> str:
    more = _info(port, EXTENDED)
    return "" if more is None else bytes(more)[48:112].split(b"\0")[0].decode("utf-8", "replace")
