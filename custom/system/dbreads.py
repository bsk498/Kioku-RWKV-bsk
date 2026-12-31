"""Around every read of the collection's database: slow ones are named.

A read that holds the main thread for SLOW_S or more goes to kioku.log, the first time for each asker, with who asked:
the add-on's folder and function, or Anki's own caller. The profiler's stall lines end at Anki's database layer.

The one thing the kit puts around Anki's database layer, as every read of the app passes it. So it is also here that a
write to the review log from Python is seen, after which the heat map counts anew (heatdata.py).
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Any

from ..core import patch
from ..core.start import after_backend
from ..core.state import watch_front
from ..decks.heatdata import store

logger = logging.getLogger(__name__)

SLOW_S = 0.25
KINDS = 12  # of slow reads named; an add-on's always
LINES = 6
HERE = (__file__, patch.__file__)
WRITES = ("insert", "update", "delete", "replace")

_slow: dict[tuple[str, str], list[float]] = {}  # (who, the start of the query) -> the seconds of each
_named = 0  # slow reads there were at the last summary


def _caller() -> str:
    """The add-on that asked (folder, file and function), else the first caller outside the anki package."""
    other = ""
    frame: Any = sys._getframe(2)
    for _ in range(40):
        if frame is None:
            break
        path, function = frame.f_code.co_filename.replace("\\", "/"), frame.f_code.co_name
        if "/addons21/" in path:
            return f"add-on {path.split('/addons21/', 1)[1]}:{function}"
        if not other and "/anki/" not in path and path not in HERE:
            other = f"{'/'.join(path.split('/')[-2:])}:{function}"
        frame = frame.f_back
    return other or "?"


def _note_slow(sql: str, seconds: float) -> None:
    if threading.current_thread() is not threading.main_thread():
        return
    who, head = _caller(), " ".join(sql.split())[:90]
    times = _slow.setdefault((who, head), [])
    times.append(seconds)
    if len(times) == 1 and (len(_slow) <= KINDS or who.startswith("add-on")):
        logger.info("slow read on the main thread: %.2f s, asked by %s: %s", seconds, who, head)


def _say() -> None:
    """The slowest askers in all, when there are new ones."""
    global _named
    count = sum(map(len, _slow.values()))
    if count == _named:
        return
    _named = count
    for (who, head), times in sorted(_slow.items(), key=lambda item: -sum(item[1]))[:LINES]:
        if len(times) > 1:
            logger.info("slow reads: %d times, %.1f s in all, asked by %s: %s", len(times), sum(times), who, head)


def _may_write(sql: str) -> bool:
    """Anything but a read. "with …" can begin either: Remaining Time and RWKV Calibration read so."""
    head = sql.lstrip()[:6].lower()
    if head.startswith("with"):
        lower = sql.lower()
        return any(word in lower for word in WRITES)
    return head != "select"


def _patch() -> None:
    from anki.dbproxy import DBProxy

    clock = time.perf_counter

    @patch.around(DBProxy, "_query")
    def query(plain: Any, self: Any, sql: str, *args: Any, first_row_only: bool = False, **kwargs: Any) -> Any:
        started = clock()
        try:
            return plain(self, sql, *args, first_row_only=first_row_only, **kwargs)
        finally:
            took = clock() - started
            if "revlog" in sql and _may_write(sql):
                store.forget()
            if took >= SLOW_S:
                _note_slow(sql, took)

    @patch.around(DBProxy, "executemany")
    def executemany(plain: Any, self: Any, sql: str, *args: Any, **kwargs: Any) -> Any:
        try:
            return plain(self, sql, *args, **kwargs)
        finally:
            if "revlog" in sql:
                store.forget()


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state != Qt.ApplicationState.ApplicationActive:
        _say()


def install() -> None:
    from aqt import gui_hooks

    after_backend("reads of the database", _patch)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
