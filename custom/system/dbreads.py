"""Around every read of the collection's database: slow ones are named, and Review Heatmap's are answered by history.py.

A read that holds the main thread for SLOW_S or more goes to kioku.log, the first time for each asker, with who asked:
the add-on's folder and function, or Anki's own caller. The profiler's stall lines end at Anki's database layer.

The one thing the kit puts around Anki's database layer, as every read of the app passes it.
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

logger = logging.getLogger(__name__)

SLOW_S = 0.25
KINDS = 12  # of slow reads named; an add-on's always
LINES = 6
HERE = (__file__, patch.__file__)
WRITES = ("insert", "update", "delete", "replace")

_history: Any = None  # history.py's, from the add-on's first read on (its patterns take 2 ms to make)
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


def _heatmaps(plain: Any, db: Any, sql: str) -> Any:
    global _history
    if threading.current_thread() is not threading.main_thread():
        return None
    if _history is None:
        from .history import History

        _history = History()
    try:
        return _history.answer(db, sql, plain)
    except Exception:
        logger.exception("history reads: switched off until the next launch")
        _history.off = True
        return None


def _patch() -> None:
    from anki.dbproxy import DBProxy

    clock = time.perf_counter

    @patch.around(DBProxy, "_query")
    def query(plain: Any, self: Any, sql: str, *args: Any, first_row_only: bool = False, **kwargs: Any) -> Any:
        started = clock()
        try:
            if "revlog" in sql:
                if "STRFTIME" in sql and not (args or kwargs or first_row_only):
                    rows = _heatmaps(plain, self, sql)
                    if rows is not None:
                        return rows
                elif _history is not None and _history.entries and _may_write(sql):
                    _history.forget()  # something wrote to the review history from Python
            return plain(self, sql, *args, first_row_only=first_row_only, **kwargs)
        finally:
            took = clock() - started
            if took >= SLOW_S:
                _note_slow(sql, took)


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state != Qt.ApplicationState.ApplicationActive:
        if _history is not None:
            _history.save()
        _say()


def _closing() -> None:
    if _history is not None:
        _history.close()


def install() -> None:
    from aqt import gui_hooks

    after_backend("history reads", _patch)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
    gui_hooks.profile_will_close.append(_closing)
