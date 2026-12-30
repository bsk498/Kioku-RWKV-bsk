"""Between a grade and the next card nothing else happens; part of Speed, no switch of its own.

Slips of Anki's own, each with what is done about it:

- Auto advance. The time for an answer waits while an operation runs, the save of a grade too, and then rings for
  whatever card is there. With Bury Card, Anki's first choice when the time is up, a card graded just before had the
  next one buried before anyone had seen it. A side's time counts only for that side here, and while it's on the screen.
- Something else ending while a grade is being saved: an edit, a reset, RWKV's sort for another change. It draws the
  graded card again or takes the next one, and the grade's own step then finds itself out of date: no next card comes,
  or nobody hears of the grade (Undo capsule, leech notice, timebox). The next card is that step's to bring.
- A card buried, suspended, forgotten or rescheduled keeps working until RWKV has sorted the queue. With Show Answer
  tapped meanwhile no next card comes, and its grade is an error. Here it stays on the screen, but nothing on it works.
- A new day while a card is up (a review left open overnight): its buttons are made from yesterday's state of it, and
  the engine takes no such grade. Turned before RWKV has sorted for the new day, or brought back by an undo, it would
  stay, for an error. It goes as a buried one does.
- One suspended or deleted in Browse, and then another flagged there: only the flag is still known when Browse is
  closed, and the card stays, for an error. A smaller change doesn't take a bigger one's place here.
- A note or a flag saved while a review opens, with no card there yet: an error. Anki's hooks drop whatever fails, so
  the main window would hear of no change any more until the next start. Its own two handlers stay, whatever fails
  there.
"""

from __future__ import annotations

import functools
import sys
from collections.abc import Callable
from typing import Any

from ..core import patch
from ..core.start import after_backend
from ..system import speed


def _around(owner: Any, name: str) -> Callable[[Callable[[Any, Any], Any]], Callable[[Any, Any], Any]]:
    """As patch.around, for fn(own, self): own() is Anki's call as it came, and with Speed off nothing else runs."""

    def put(fn: Callable[[Any, Any], Any]) -> Callable[[Any, Any], Any]:
        def run(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
            own = functools.partial(plain, self, *args, **kwargs)
            return fn(own, self) if speed.enabled() else own()

        run.__qualname__ = fn.__qualname__  # (two of them may stand around one function: patch.around tells them apart)
        patch.around(owner, name)(run)
        return fn

    return put


# --- auto advance ---------------------------------------------------------------------------------------------------


def _patch_auto_advance(reviewer: Any) -> None:
    def rings(own: Any, rev: Any, side: str, timer: str) -> None:
        started = rev.__dict__.get(timer, False)  # (False: named otherwise in this version)
        over = started is False or started is not None and started.remainingTime() <= 0
        if rev.state == side and getattr(rev, f"_{side}_rendered", True) and over:
            own()

    @_around(reviewer, "_on_show_answer_timeout")
    def question_over(own: Any, rev: Any) -> None:
        rings(own, rev, "question", "_show_answer_timer")

    @_around(reviewer, "_on_show_question_timeout")
    def answer_over(own: Any, rev: Any) -> None:
        rings(own, rev, "answer", "_show_question_timer")


# --- while a grade is being saved -----------------------------------------------------------------------------------


def _patch_saving(reviewer: Any) -> None:
    @_around(reviewer, "_redraw_current_card")
    def redraw(own: Any, rev: Any) -> None:
        if rev.card is not None and rev.state != "transition":
            own()

    @_around(reviewer, "_after_answering")
    def saved(own: Any, rev: Any) -> None:
        rev._kc_saving = None
        own()

    def being_saved(rev: Any) -> bool:
        return (
            rev.state == "transition"
            and rev.__dict__.get("_kc_saving") == getattr(rev, "_review_card_generation", 0)
            and rev._qa_transition_active  # (over: the save has failed, and this is its next card)
            and rev.mw.progress.busy()  # (never waits for a grade whose end went wrong)
            and rev.mw.col.db.scalar("select 1 from cards where id = ?", rev.card.id)  # (deleted: it can't be saved)
        )

    @_around(reviewer, "nextCard")
    def next_card(own: Any, rev: Any) -> None:
        if not being_saved(rev):
            own()

    @_around(reviewer, "_answerCard")  # (after the two that need it)
    def grade(own: Any, rev: Any) -> None:
        if rev.state != "answer":
            return own()
        rev._kc_saving = getattr(rev, "_review_card_generation", 0)  # another card, or the review left: another number
        try:
            own()
        finally:
            if rev.state != "transition":
                rev._kc_saving = None  # not accepted


# --- a card that is no longer to be answered ------------------------------------------------------------------------


def _inert(rev: Any) -> None:
    """The card stays on the screen until the next one comes, and nothing on it works: as after a grade."""
    rev.state = "transition"
    rev._clear_auto_advance_timers()
    rev._begin_qa_transition()


def _patch_gone(reviewer: Any, window: Any, scheduling_state: Callable[[Any], Any]) -> None:
    @_around(reviewer, "_current_card_was_deleted")  # asked before RWKV sorts, for the next card
    def gone(own: Any, rev: Any) -> bool:
        had = scheduling_state(rev.card)
        if own():
            return True
        if (
            rev.state in ("question", "answer")
            and not getattr(rev, "_rwkv_undo_restored_card_active", False)
            and (rev.card.queue < 0 or scheduling_state(rev.card) != had)
        ):
            _inert(rev)
        return False

    @_around(window, "_check_day_rollover")  # as the new day starts, or as the phone is taken up again after that
    def new_day(own: Any, mw: Any) -> None:
        rev = mw.reviewer
        if (
            mw.state == "review"
            and rev.card is not None
            and rev.state in ("question", "answer")
            and mw._last_day_cutoff != mw.col.sched.day_cutoff
        ):
            rev._rwkv_undo_restored_card_active = False  # (else Anki leaves a card there that an undo has brought back)
            _inert(rev)
        own()


# --- refreshes asked for behind another window ----------------------------------------------------------------------


def _patch_refresh(reviewer: Any, needed: Any, screens: tuple[Any, ...]) -> None:
    @_around(reviewer, "op_executed")
    def heard(own: Any, rev: Any) -> bool:
        waits = rev._refresh_needed is needed.QUEUES  # (for the window in front to close)
        dirty = own()
        if waits and rev._refresh_needed is not None:
            rev._refresh_needed = needed.QUEUES
        return dirty

    def done(screen: Any) -> None:
        screen._refresh_needed = None
        screen.mw.fade_in_webview()

    @_around(reviewer, "refresh_if_needed")
    def refresh(own: Any, rev: Any) -> None:
        if rev.card is None and rev._refresh_needed in (needed.NOTE_TEXT, needed.FLAG):
            done(rev)  # (the card that comes is read afresh)
        own()

    def once(own: Any, screen: Any) -> None:
        """One error, one box: closing it brings the focus back, and that asks for the refresh again."""
        try:
            own()
        except Exception:
            done(screen)
            raise

    for screen in screens:
        _around(screen, "refresh_if_needed")(once)


def _patch_window(window: Any) -> None:
    def told(own: Any, _mw: Any) -> None:
        try:
            own()
        except Exception:
            sys.excepthook(*sys.exc_info())  # Anki's own error box

    for name in ("on_operation_did_execute", "on_focus_did_change"):
        _around(window, name)(told)


def _patch() -> None:
    from aqt.deckbrowser import DeckBrowser
    from aqt.main import AnkiQt
    from aqt.overview import Overview
    from aqt.reviewer import RefreshNeeded, Reviewer, _card_scheduling_state

    _patch_auto_advance(Reviewer)
    _patch_saving(Reviewer)
    _patch_gone(Reviewer, AnkiQt, _card_scheduling_state)
    _patch_refresh(Reviewer, RefreshNeeded, (Reviewer, Overview, DeckBrowser))
    _patch_window(AnkiQt)


def install() -> None:
    after_backend("nothing between a grade and the next card", _patch)
