"""What was studied today, for the top bar's pill: cards done, how many of them right, the minutes.

Counted as Anki does (Stats › Today, and "Studied … today" under the decks): every answer since the day began, in all
decks, "correct" being any but Again. Read from the review log in the background, only while the pill shows one of
these: a moment after an answer, an undo, a sync, a change of screen or a return to Kioku. Nothing is timed, and no
CPU or battery reading is taken for them.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any

from ..core import guard

logger = logging.getLogger(__name__)

MODES = ("cards", "correct", "minutes")
AFTER_MS = 600  # (the next card first; several answers in that time, one read)
SQL = (
    "select count(), coalesce(sum(ease > 1), 0), coalesce(sum(time), 0) from revlog"
    " where id > ? and ease between 1 and 4"
)


@dataclass
class _Today:
    got: tuple[int, int, int] | None = None  # (answers, right ones, ms); None before the first read
    until: float = 0.0  # when that day ends
    reading: bool = False
    again: bool = False  # something changed while it was read
    timer: Any = None


_s = _Today()


def wanted() -> bool:
    from ..usage import choices

    return any(mode in MODES for mode in choices.shown())


def text(mode: str, alone: bool = True) -> str:
    got = _s.got if time.time() < _s.until else None
    cards, right, ms = got or (0, 0, 0)
    count = "–" if got is None else f"{cards:,}"
    if mode == "cards":
        return count + ("" if not alone else " card" if cards == 1 else " cards")
    if mode == "minutes":
        return ("–" if got is None else f"{ms / 60000:.0f}") + " min"
    return f"{right / cards * 100:.0f}%" if cards else "–%"


def read_today(col: Any) -> tuple[int, tuple[int, int, int]]:
    end = int(col.sched.day_cutoff)
    n, right, ms = col.db.first(SQL, (end - 86400) * 1000)
    return end, (int(n), int(right), int(ms))


@guard.safe(None)
def read() -> None:
    import aqt

    mw = aqt.mw
    col = getattr(mw, "col", None)
    if col is None or not wanted():
        return
    if _s.reading:
        _s.again = True
        return
    _s.reading = True

    def done(future: Any) -> None:
        _s.reading = False
        try:
            found = future.result()
            if mw.col is col:
                _s.until, _s.got = found
        except Exception:
            if mw.col is col:  # (else closed under it)
                logger.exception("what was studied today")
        if _s.again:
            _s.again = False
            read()
        elif wanted():
            from ..usage import monitor

            monitor._push_bar()

    mw.taskman.run_in_background(lambda: read_today(col), done, uses_collection=False)


@guard.safe(None)
def soon(*_args: Any) -> None:
    """Something that can change them happened."""
    if not wanted():
        return
    from aqt.qt import QTimer

    timer = _s.timer
    if timer is None:
        timer = _s.timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(read)
    timer.start(AFTER_MS)


def _forget(*_args: Any) -> None:
    """Another profile."""
    _s.got, _s.until = None, 0.0


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.profile_will_close.append(_forget)
    for hook in (
        gui_hooks.reviewer_did_answer_card,
        gui_hooks.state_did_undo,
        gui_hooks.state_did_change,
        gui_hooks.sync_did_finish,
    ):
        hook.append(soon)
