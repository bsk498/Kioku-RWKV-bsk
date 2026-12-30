"""One line in kioku.log per review session: how soon cards came up and how hard Kioku worked. Always on with the kit
(two clock readings a card); the numbers to compare between versions and settings, and to tell lag in the app from lag
in a page.

    review: 212 cards in 24.6 min; next card 0.21 s after an answer (9 in 10 within 0.48 s, slowest 1.9 s); answer shown
    after 0.06 s (slowest 0.31 s); answer buttons made in 6 ms (slowest 18 ms), 196 times with the answer; Kioku used
    38 % of one core; thermal fair

- next card: from an answer (a button, a gesture, a key, a controller) to the next question being on screen, as the page
  reports it. It holds everything in between: saving the answer, the RWKV work that has to finish first, fetching and
  drawing the card.
- answer shown: from Show Answer to the answer being on screen.
- answer buttons: working out what they say, RWKV's intervals included, on the main thread; and how often they came with
  the answer rather than after it (review/together.py).
- Kioku's CPU: all of the app's own threads (Python, Qt, Anki's engine and RWKV), not the pages, which iOS runs in
  processes of their own.
- thermal: iOS's own reading as the session ends.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, patch
from . import readings

logger = logging.getLogger(__name__)

LONGEST = 120.0  # seconds; a longer span was a pause (a dialog, the app left), not lag


@dataclass
class Session:
    start: float  # time.monotonic()
    cpu: float  # time.process_time()
    cards: int = 0
    next: list[float] = field(default_factory=list)  # seconds, as the three below
    shown: list[float] = field(default_factory=list)
    buttons: list[float] = field(default_factory=list)
    together: int = 0  # how often the buttons came with the answer
    answered_at: float | None = None  # an answer was given, and the next card isn't there yet
    asked_at: float | None = None  # Show Answer was pressed, and it isn't there yet


_session: Session | None = None


# --- the line -----------------------------------------------------------------------------------


def _span(values: list[float]) -> tuple[float, float, float]:
    """Median, the value 9 in 10 stay within, and the slowest. (Not the statistics module: 12 ms of every start.)"""
    ordered = sorted(values)
    n = len(ordered)
    return (ordered[(n - 1) // 2] + ordered[n // 2]) / 2, ordered[min(n - 1, int(n * 0.9))], ordered[-1]


def summary(session: Session, now: float, cpu: float, thermal: str) -> str | None:
    if not session.cards:
        return None
    seconds = max(0.001, now - session.start)
    parts = [f"review: {session.cards} card{'s' if session.cards != 1 else ''} in {seconds / 60:.1f} min"]
    if session.next:
        mid, nine, worst = _span(session.next)
        parts.append(f"next card {mid:.2f} s after an answer (9 in 10 within {nine:.2f} s, slowest {worst:.2f} s)")
    if session.shown:
        mid, _nine, worst = _span(session.shown)
        parts.append(f"answer shown after {mid:.2f} s (slowest {worst:.2f} s)")
    if session.buttons:
        mid, _nine, worst = _span(session.buttons)
        made = f"answer buttons made in {mid * 1000:.0f} ms (slowest {worst * 1000:.0f} ms)"
        parts.append(f"{made}, {session.together} times with the answer")
    parts.append(f"Kioku used {(cpu - session.cpu) / seconds * 100:.0f} % of one core")
    if thermal:
        parts.append(f"thermal {thermal}")
    return "; ".join(parts)


# --- the clocks ---------------------------------------------------------------------------------


@guard.safe()
def _on_state(new: str, old: str) -> None:
    global _session
    if new == "review" and old != "review":
        _session = Session(time.monotonic(), time.process_time()) if on("enabled") else None
    elif old == "review" and new != "review" and _session is not None:
        session, _session = _session, None
        heat = readings.HEAT_LOGGED.get(readings.thermal(), "")
        if line := summary(session, time.monotonic(), time.process_time(), heat):
            logger.info(line)


def _question_shown(*_args: Any) -> None:
    if _session is None:
        return
    since, _session.answered_at, _session.asked_at = _session.answered_at, None, None
    _add(_session.next, since)


def _answer_shown(*_args: Any) -> None:
    if _session is None:
        return
    since, _session.asked_at = _session.asked_at, None
    _add(_session.shown, since)


def _add(spans: list[float], since: float | None) -> None:
    if since is not None and (span := time.monotonic() - since) < LONGEST:
        spans.append(span)


def _answered(*_args: Any) -> None:
    if _session is not None:
        _session.cards += 1


def buttons(seconds: float | None = None) -> None:
    """The main thread's time for one card's answer buttons, RWKV's intervals included. Without it: the answer is on
    screen, and they came with it (review/together.py)."""
    if _session is None:
        return
    if seconds is None:
        _session.together += 1
    else:
        _session.buttons.append(seconds)


def _patch() -> None:
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "_answerCard")
    def answer_card(plain: Any, self: Any, ease: Any) -> Any:
        # the first press counts; one made while Anki is busy with it doesn't
        if _session is not None and _session.answered_at is None and getattr(self, "state", None) == "answer":
            _session.answered_at = time.monotonic()
        return plain(self, ease)

    @patch.around(Reviewer, "_getTypedAnswer")
    def show_answer(plain: Any, self: Any) -> Any:
        if _session is not None and _session.asked_at is None and getattr(self, "state", None) == "question":
            _session.asked_at = time.monotonic()
        return plain(self)


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    after_backend("pace", _patch)
    gui_hooks.state_did_change.append(_on_state)
    gui_hooks.reviewer_did_show_question.append(_question_shown)
    gui_hooks.reviewer_did_show_answer.append(_answer_shown)
    gui_hooks.reviewer_did_answer_card.append(_answered)
