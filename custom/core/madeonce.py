"""What Python works out anew at every start, kept from the last one: the methods of data classes, and patterns.

Anki, the RWKV fork, their libraries and the kit make some 150 data classes as they load. For each, Python writes the
methods as text and compiles that, which the app's bytecode files don't cover: they hold the modules alone. The same
goes for 240 patterns. Both come out alike every time, and take an eighth of a start's processor time (offscreen).

So the compiled ones are kept in a file of iOS's caches, by their text. A text that isn't in it (a new version of Anki
or RWKV) is compiled as always: nothing old can stand in for something new. `begin` runs before Anki is imported, `end`
when the main window is there; from then on Python has its own way again. Anki's web server and its workers compile
patterns of their own meanwhile, so what one thread is at stays in its own names.

The file holds code that is run, so it is only read if this version of the kit and this Python wrote it, whole. While a
start uses it, it has another name: a start that doesn't finish leaves none behind, and the next begins from nothing.
"""

from __future__ import annotations

import _sre
import dataclasses
import importlib.util
import logging
import marshal
import os
import re
import re._compiler
import threading
import zlib
from array import array
from collections.abc import Callable
from typing import Any

from .. import VERSION

logger = logging.getLogger(__name__)

FILE = "kioku-custom-made-once"
WORTH = 8  # so many new ones are worth writing the file again
MOST = 3000  # more than a start's: what no start asked for lately goes
HEAD = b"|".join((importlib.util.MAGIC_NUMBER, str(_sre.MAGIC).encode(), VERSION.encode())) + b"\n"


class _State:
    path = ""
    on = False

    def __init__(self) -> None:
        self.kept: dict[Any, Any] = {}  # as the file had them
        self.used: dict[Any, Any] = {}  # by this start
        self.new = 0
        self.compile: Callable[..., Any] = re._compiler.compile


_s = _State()


# --- the file ---------------------------------------------------------------------------------------------------------


def _read(path: str) -> dict[Any, Any]:
    with open(path, "rb") as f:
        data = f.read()
    start = len(HEAD) + 4
    body = memoryview(data)[start:]
    if data[: len(HEAD)] != HEAD or int.from_bytes(data[len(HEAD) : start], "big") != zlib.crc32(body):
        return {}
    kept = marshal.loads(body)
    return kept if isinstance(kept, dict) else {}


def _write(path: str, made: dict[Any, Any]) -> None:
    body = marshal.dumps(made)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "wb") as f:
        f.write(HEAD + zlib.crc32(body).to_bytes(4, "big") + body)
    os.replace(path + ".new", path)


# --- in Python's place ------------------------------------------------------------------------------------------------


def _exec(text: Any, names: Any = None, into: Any = None) -> None:
    """dataclasses' exec: a class's methods, from their text."""
    s = _s
    code = s.kept.get(text) or s.used.get(text)
    if code is None:
        code = compile(text, "<string>", "exec", dont_inherit=True)
        s.new += 1
    s.used[text] = code
    exec(code, names, into)


def _program(p: Any, flags: int) -> tuple[Any, ...]:
    """What re._compiler.compile gives to _sre.compile, which keeps it to itself."""
    parsed = re._parser.parse(p, flags)
    program, state = re._compiler._code(parsed, flags), parsed.state
    places: list[str | None] = [None] * state.groups
    for name, at in state.groupdict.items():
        places[at] = name
    packed = array("I", program).tobytes()
    return int(flags | state.flags), packed, state.groups - 1, dict(state.groupdict), tuple(places)


def _pattern(p: Any, flags: int = 0) -> Any:
    """re's compile: a pattern's program, the last start's if it has one."""
    s = _s
    if type(p) not in (str, bytes) or flags & re.DEBUG:  # (a str of a class of its own can't be written)
        return s.compile(p, flags)
    key = (p, int(flags))
    made = s.kept.get(key) or s.used.get(key)
    try:
        new = made is None
        their_flags, packed, *rest = made = made or _program(p, flags)
        got = _sre.compile(p, their_flags, array("I", packed).tolist(), *rest)
    except Exception:  # (a pattern that is none, for one: Python says so itself)
        s.kept.pop(key, None)
        return s.compile(p, flags)
    if not their_flags & re.LOCALE:
        s.used[key] = made
        s.new += new
    return got


def begin(folder: str) -> None:
    global _s
    _s = _State()
    _s.path = os.path.join(folder, FILE)
    in_use = _s.path + ".in-use"
    try:
        os.replace(_s.path, in_use)
        _s.kept = _read(in_use)
    except FileNotFoundError:
        pass
    except Exception:
        logger.exception("what the last start made")
    dataclasses.exec = _exec  # type: ignore[attr-defined]  (the module's own name for it comes before the builtin)
    re._compiler.compile = _pattern
    _s.on = True


def end() -> None:
    """Python's own way again; the file is put back, or written if this start made more. Not on the main thread."""
    global _s
    done = _s
    if not done.on:
        return
    vars(dataclasses).pop("exec", None)
    re._compiler.compile = done.compile
    _s = _State()  # (it asks for re's compile: once that is Python's again)
    logger.info("made once: %d kept from the last start, %d new", len(done.used) - done.new, done.new)

    def put_back() -> None:
        try:
            if done.new < WORTH and done.kept:
                os.replace(done.path + ".in-use", done.path)
                return
            used = dict(done.used)
            both = {**done.kept, **used}
            _write(done.path, both if len(both) <= MOST else used)
        except Exception:
            logger.exception("what this start made")

    threading.Thread(target=put_back, name="made once", daemon=True).start()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(end)
