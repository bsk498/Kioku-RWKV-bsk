"""Documents/kioku.log: fewer lines, and written out every 2 s instead of after each one (`battery`, on; no row).

- Anki's and the RWKV fork's INFO lines are left out unless Profiling is on. Kioku's own stay: it is what it debugs
  with.
- RWKV rescheduling changes a card's states in its own hook, and the reviewer writes a WARNING with both of them in full
  for every answer, though they differ only in the time taken. Left out whenever the kit is on.
- The rest is written out at most every FLUSH_SECONDS, but at once for a warning or an error, while the start guard
  still counts (what a start that crashes said last matters), and as Kioku leaves the front or quits.

Kioku's launcher sends stdout and stderr to the system's log and to the file through `_Tee`, a class of its __main__
that flushes at every write; it is changed here as it runs.
"""

from __future__ import annotations

import contextlib
import logging
import sys
import threading
import time
from typing import Any

from ..config import on
from ..core import safestart
from ..core.patch import around

logger = logging.getLogger(__name__)

QUIET = ("aqt", "anki")
FLUSH_SECONDS = 2.0
AT_ONCE = ("Traceback", "Error", "WARNING")


class _StateChange(logging.Filter):
    """The reviewer's line for every answer; nothing else of its is filtered."""

    STARTS = "reviewer_will_update_scheduling_states changed current state"

    def filter(self, record: logging.LogRecord) -> bool:
        return not (isinstance(record.msg, str) and record.msg.startswith(self.STARTS))


_state_change = _StateChange()


def apply_log_levels() -> None:
    quiet = on("battery") and not on("profiling")
    for name in QUIET:
        logging.getLogger(name).setLevel(logging.WARNING if quiet else logging.NOTSET)
    reviewer = logging.getLogger("aqt.reviewer")
    if on("enabled"):
        reviewer.addFilter(_state_change)  # (a second time does nothing)
    else:
        reviewer.removeFilter(_state_change)


class Paced:
    """The log's file: what is in its buffer is written out once FLUSH_SECONDS are over, also if nothing follows."""

    def __init__(self, file: Any) -> None:
        self.file = file
        self.flushed = 0.0
        self.due = False  # (a timer is on its way)

    def add(self, text: str) -> None:
        self.file.write(text)
        if (
            time.monotonic() - self.flushed >= FLUSH_SECONDS
            or not safestart.steady()
            or any(word in text for word in AT_ONCE)
        ):
            self.flush()
        elif not self.due:
            self.due = True
            timer = threading.Timer(FLUSH_SECONDS, self.flush)
            timer.daemon = True
            timer.start()

    def flush(self) -> None:
        self.due = False
        with contextlib.suppress(Exception):  # (a file that can't be written: nothing to say it in)
            self.file.flush()
            self.flushed = time.monotonic()


_log: Paced | None = None


def flush_now() -> None:
    if _log is not None:
        _log.flush()


def _patch_tee() -> None:
    global _log
    tee = type(sys.stdout)
    file = getattr(sys.stdout, "_log", None)
    if tee.__name__ != "_Tee" or file is None:
        logger.info("kioku.log: no _Tee to tune")
        return
    paced = _log = Paced(file)
    with contextlib.suppress(Exception):
        file.reconfigure(line_buffering=False)

    @around(tee, "write")
    def write(plain: Any, self: Any, text: str) -> int:
        if self._log is not file or not on("battery"):
            return plain(self, text)
        with contextlib.suppress(Exception):
            self._stream.write(text)
        with contextlib.suppress(Exception):
            paced.add(text)
        return len(text)


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state != Qt.ApplicationState.ApplicationActive:
        flush_now()


def _started() -> None:
    from aqt.qt import QApplication, qconnect

    from ..core.state import watch_front

    apply_log_levels()
    watch_front(_app_state)
    app = QApplication.instance()
    if app is not None:
        qconnect(app.aboutToQuit, flush_now)


def install() -> None:
    from aqt import gui_hooks

    _patch_tee()
    apply_log_levels()
    gui_hooks.main_window_did_init.append(_started)
