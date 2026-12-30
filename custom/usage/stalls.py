"""Lag, while Profiling is on: each time the main thread (taps, drawing) is held up for more than STALL_MS, how long and
what it ran then; and each call of Anki's engine on it over BACKEND_MS, with the code that made it.

A timer on the main thread beats while Kioku is in front. A thread of its own sleeps until the last beat would be late
(two to four looks a second), looks every WATCH_S only while the main thread is held up, and sleeps while Kioku is away.
"""

from __future__ import annotations

import sys
import threading
import time
from typing import Any

from aqt.qt import Qt, QTimer, qconnect

from ..core import patch
from ..core.state import watch_front
from . import profilelog
from .sampler import place

HEART_MS = 250
STALL_MS = 250
WATCH_S = 0.1
ASLEEP_S = 30  # a beat older than this: iOS suspended Kioku without a word, no stall
AWAY_WATCH_S = 1.0  # how often that is looked at
BACKEND_MS = 50

Held = tuple[float, str]  # (ms, where)
AROUND = patch.around.__code__.co_filename  # (the kit's own wrappers say nothing about who called)

held_up: list[Held] = []
slow_calls: list[Held] = []
_heart: QTimer | None = None
_watchdog: Watchdog | None = None
_listening = False


def main_stack() -> str:
    """The main thread's four innermost functions, and who asked for them. In a slow database read those four are all
    Anki's own (_backend, dbproxy), so the add-on in the chain is named too, or the first caller outside Anki's
    engine."""
    frame = sys._current_frames().get(threading.main_thread().ident or 0)
    if frame is None:
        return "?"
    parts: list[str] = []
    while frame is not None and len(parts) < 4:
        if frame.f_code.co_filename != AROUND:
            parts.append(place(frame))
        frame = frame.f_back
    asked = ""
    for _ in range(40):
        if frame is None:
            break
        name = frame.f_code.co_filename.replace("\\", "/")
        if "/addons21/" in name:
            asked = f"… add-on {name.split('/addons21/', 1)[1]}:{frame.f_code.co_name}"
            break
        if not asked and "/anki/" not in name and frame.f_code.co_filename != AROUND:
            asked = f"… {place(frame)}"
        frame = frame.f_back
    return " ← ".join([*parts, asked] if asked else parts)


class Watchdog(threading.Thread):
    def __init__(self) -> None:
        super().__init__(name="kc-watchdog", daemon=True)
        self.stop = threading.Event()
        self.back = threading.Event()  # Kioku came back to the front, or the watch ends
        self.beat = time.monotonic()  # the main thread's last
        self.front = True
        self.turns = 0  # how often Kioku left the front or came back: what spans one is no stall

    def run(self) -> None:
        late = (HEART_MS + STALL_MS) / 1000
        while not self.stop.is_set():
            if not self.front:
                self.back.clear()
                if not self.front:  # (not back in between: `moved` says so first)
                    self.back.wait()
                continue
            beat, turns = self.beat, self.turns
            age = time.monotonic() - beat
            if age <= late:
                self.stop.wait(late - age + 0.005)
            elif age > ASLEEP_S:
                self.stop.wait(AWAY_WATCH_S)
            else:
                self._held_up(beat, turns)

    def _held_up(self, beat: float, turns: int) -> None:
        """No beat since: what the main thread does, and for how long."""
        where = main_stack()
        while self.beat == beat:
            if self.stop.wait(WATCH_S) or not self.front or time.monotonic() - beat > ASLEEP_S:
                return
        if self.turns == turns:
            ms = (self.beat - beat) * 1000 - HEART_MS  # less the heart's own interval
            held_up.append((ms, where))
            profilelog.write(f"stall {ms:.0f} ms: {where}")

    def moved(self, front: bool) -> None:
        """Kioku came to the front or left it."""
        self.turns += 1
        self.front = front
        if front:
            self.beat = time.monotonic()
            self.back.set()


def _beat() -> None:
    if _watchdog is not None:
        _watchdog.beat = time.monotonic()


def _front_changed(state: Any) -> None:
    front = state == Qt.ApplicationState.ApplicationActive
    if _watchdog is not None:
        _watchdog.moved(front)
    if _heart is not None and front:
        _heart.start()
    elif _heart is not None:
        _heart.stop()  # (with Keep Running in the Background on it would wake Kioku four times a second there)


def watch(want: bool) -> None:
    global _heart, _watchdog, _listening
    if want and _watchdog is None:
        if not _listening:
            _listening = True
            watch_front(_front_changed)
        _watchdog = Watchdog()
        _heart = QTimer()
        _heart.setInterval(HEART_MS)
        qconnect(_heart.timeout, _beat)
        _heart.start()
        _watchdog.start()
    elif not want and _watchdog is not None:
        if _heart is not None:
            _heart.stop()
        _watchdog.stop.set()
        _watchdog.back.set()  # it may be waiting for Kioku to come back
        _heart = _watchdog = None


def time_backend() -> None:
    from anki._backend import RustBackend

    @patch.around(RustBackend, "_run_command")
    def run_command(plain: Any, self: Any, service: int, method: int, input: bytes) -> bytes:
        if _watchdog is None or threading.current_thread() is not threading.main_thread():
            return plain(self, service, method, input)
        start = time.perf_counter()
        try:
            return plain(self, service, method, input)
        finally:
            ms = (time.perf_counter() - start) * 1000
            if ms >= BACKEND_MS:
                where = _callers(sys._getframe(1))
                slow_calls.append((ms, where))
                call = f"service {service}, method {method}"
                profilelog.write(f"backend {ms:.0f} ms on the main thread ({call}): {where}")


def _callers(frame: Any) -> str:
    """The three nearest functions outside Anki's engine."""
    out: list[str] = []
    while frame is not None and len(out) < 3:
        name = frame.f_code.co_filename
        if "_backend" not in name and name != AROUND:
            out.append(place(frame))
        frame = frame.f_back
    return " ← ".join(out)


def clear() -> None:
    held_up.clear()
    slow_calls.clear()


def report() -> list[str]:
    lines = []
    if held_up:
        worst = "; ".join(f"{ms:.0f} ms in {where}" for ms, where in sorted(held_up, reverse=True)[:5])
        lines.append(f"main thread held up {len(held_up)} times, {_seconds(held_up)} s in all; longest: {worst}")
    if slow_calls:
        lines.append(f"slow backend calls on the main thread: {len(slow_calls)}, {_seconds(slow_calls)} s in all")
    return lines


def _seconds(times: list[Held]) -> str:
    return f"{sum(ms for ms, _where in times) / 1000:.1f}"
