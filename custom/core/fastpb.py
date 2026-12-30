"""Compiled protobuf (upb) in place of the pure-Python one Kioku runs with.

Every call between Python and Anki's Rust backend, RWKV's included, encodes and decodes protobuf messages. Kioku asks
for protobuf's pure-Python implementation (kioku/__main__.py), as PyPI has no compiled one for iOS. The one in this app
is protobuf's own C source of the version Kioku ships, built for arm64 iOS and packed like Kioku's other compiled
modules (google/_upb/_message.fwork). Offscreen, with protobuf 7.36.2 and Anki's own messages, µs per operation, pure
Python and compiled: scheduling states parsed 89 and 0.6, written 46 and 0.5; a tree of 370 decks parsed 2,542 and 17;
a rendered card 12.8 and 0.6. 984 random messages over Anki's 25 .proto files decoded to the same values.

`choose` decides before anything imports protobuf. No switch; a guard looks after it, by files in Documents:

- A start with it on counts itself in TRYING, which goes once Anki's window or profile is up: by then protobuf has
  carried hundreds of messages. MAX_UNFINISHED starts in a row that don't get there, and the next writes OFF and hides
  the module. Once it has run on this Python and iOS (PROVED), it takes MAX_UNFINISHED_PROVED: a launch that iOS ends
  early (an update being installed, the app left at once) is ordinary.
- OFF names the build that wrote it. Another build tries again.

If the module can't be loaded, protobuf itself falls back to pure Python.
"""

from __future__ import annotations

import importlib.util
import logging
import os
import platform
import sys
from typing import Any

logger = logging.getLogger(__name__)

MODULE = "google._upb._message"
CHOICE = "PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"  # protobuf's own environment variable
OFF = ".kc-fastpb-off"
TRYING = ".kc-fastpb-trying"
PROVED = ".kc-fastpb-ok"
GUARD_NOTE = "the last start with compiled protobuf didn't finish"
MAX_UNFINISHED = 2
MAX_UNFINISHED_PROVED = 6

_documents = ""
_state = "not chosen"  # for Diagnostics
_settled = False


# --- the guard's files ----------------------------------------------------------------------------------------------


def _path(name: str) -> str:
    return os.path.join(_documents, name)


def _read(name: str) -> str | None:
    """None: there is no such file."""
    try:
        with open(_path(name), encoding="utf-8") as f:
            return f.read()
    except OSError:
        return None


def _write(name: str, text: str) -> None:
    try:
        with open(_path(name), "w", encoding="utf-8") as f:
            f.write(text)
    except OSError:
        pass


def _remove(name: str) -> None:
    try:
        os.remove(_path(name))
    except OSError:
        pass


def _key() -> str:
    """The Python and iOS it ran on: with a new one of either it is unproven."""
    return f"{sys.version_info[0]}.{sys.version_info[1]}|{platform.release()}"


# --- choosing -------------------------------------------------------------------------------------------------------


class _Hide:
    """A finder that keeps protobuf from loading the module, which it tries whenever that is present, whatever CHOICE
    says."""

    def find_spec(self, name: str, path: Any = None, target: Any = None) -> Any:
        if name == MODULE:
            raise ImportError("compiled protobuf switched off")
        return None


def _hide(reason: str) -> None:
    global _state
    sys.meta_path.insert(0, _Hide())
    os.environ[CHOICE] = "python"
    _state = f"off ({reason})"


def _present() -> bool:
    try:
        return importlib.util.find_spec("google._upb") is not None
    except Exception:
        return False


def choose(documents: str) -> None:
    """At the start, before anything imports protobuf."""
    global _documents, _state
    from .. import VERSION

    _documents = documents
    if "google.protobuf" in sys.modules:
        _state = "too late (protobuf already loaded)"
        return
    if not _present():
        _state = "not in this build"
        return
    off = _read(OFF)
    if off is not None:
        if VERSION in off:
            _hide("switched off")
            return
        _remove(OFF)
        _remove(TRYING)
    counted = (_read(TRYING) or "").strip()
    unfinished = int(counted) if counted.isdigit() else 0
    proved = (_read(PROVED) or "").strip() == _key()
    if unfinished >= (MAX_UNFINISHED_PROVED if proved else MAX_UNFINISHED):
        _write(OFF, f"{GUARD_NOTE} ({unfinished} in a row; kit {VERSION})\n")
        _remove(TRYING)
        logger.warning("compiled protobuf: %d starts in a row with it didn't finish; switched off", unfinished)
        _hide("the last starts with it didn't finish")
        return
    _write(TRYING, str(unfinished + 1))
    os.environ[CHOICE] = "upb"
    _state = "on"
    if off is not None:
        _state += " (switched back on: it was off after a start that didn't finish)"
    elif unfinished:
        _state += f" (the last {unfinished} start{'s' if unfinished > 1 else ''} didn't finish)"


def settled() -> None:
    """Anki's window or profile is up: this start counts as finished."""
    global _settled
    if _settled:
        return
    _settled = True
    if _documents and os.path.exists(_path(TRYING)):
        _remove(TRYING)
        if implementation() == "upb":
            _write(PROVED, _key())
    logger.info("compiled protobuf: %s", status())


# --- Diagnostics ----------------------------------------------------------------------------------------------------


def implementation() -> str:
    try:
        from google.protobuf.internal import api_implementation

        return api_implementation.Type()
    except Exception:
        return "?"


def status() -> str:
    return f"{_state}; protobuf in use: {implementation()}"


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(settled)
    gui_hooks.profile_did_open.append(settled)
