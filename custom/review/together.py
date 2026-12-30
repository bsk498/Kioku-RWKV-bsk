"""The answer bar changes with the card; part of Speed, no switch of its own.

Anki gives the card's page the new side, waits until the page says it is on the screen (two frames), and only then draws
the answer bar: every answer would stand there two or three frames before Again … Easy, and every question before its
Show Answer. Here the bar gets its new side when the card gets its own, so both are there in one frame, or as near as
two pages come.

Only the drawing is early. The bar stays inert, and Anki's own state stays "not on the screen yet", until the page's
message; a tap in between does nothing, nor does one that began before it (web/review/together.js). When the message
comes, Anki draws the bar again with the same thing: left out (`_shown_already`) as long as nothing it is made from has
changed since; otherwise Anki's own call runs, and it has the last word. That covers what can happen in between: another
card, an undo, an edit, an operation from another window, settings, new counts (RWKV's go into the bar by Anki's own
script), a bar drawn afresh.

Not early:
- the answer buttons, while their intervals can still change: a custom scheduler at work, states not there yet, RWKV
  busy or not ready (its first try is broken off before any add-on is asked), or taking longer than SLOW: they are
  worked out on the main thread, which the card's page needs to come up;
- a card the page has to wait for (pictures, fonts, style sheets) or work on (MathJax): there the bar waits until the
  page says that the side is in (onescript.js), not to say Show Answer under an answer for 200 ms;
- while a background task has the collection (RWKV sorting the queue after an answer; quickflip.py): drawing the bar
  would wait for it on the main thread, and the card with it;
- a bar whose page is still loading (a review's first card).

If a card never comes up, the bar shows its buttons, inert, where Anki would leave the last card's, inert: putting those
back would flash on every slow card.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import sys
import time
from collections.abc import Iterator
from typing import Any

from .. import config
from ..config import on
from ..core import assets, pages, patch
from ..core.start import after_backend
from ..system import barmeasure, speed
from ..usage import pace
from . import onescript, quickflip
from .askonce import instead

logger = logging.getLogger(__name__)

SLOW = 0.020  # s: answer buttons that take longer than this (their moving average) come after the card
FRESH = 2.0  # s: a side drawn longer ago than this is drawn again
DRAW = {"question": "_showAnswerButton", "answer": "_showEaseButtons"}
SEND = {"question": "_showQuestion(", "answer": "_showAnswer("}
USED = (  # Reviewer's: what is wrapped here, and what is asked before the answer buttons are drawn early
    "_showQuestion",
    "_render_answer",
    "_on_question_rendered",
    "_on_answer_rendered",
    *DRAW.values(),
    "_scheduling_states_are_populated",
)
INERT = "setReviewerTransitionActive(true);"
# what the page waits for (preloadResources, reviewer.js) or works on before a side is on screen
WAITS = re.compile(r"<img\b|<link\b|@import|@font-face|\\\(|\\\[", re.I)

_mine: dict[str, Any] = {}  # Reviewer's two drawing functions as they are with the kit's around them
_operations = 0  # Anki's, but for the reviewer's own answers
_off = False  # after an error: Anki's way until the next start
cost = 0.0  # s: the answer buttons, moving average


class _NotYet(Exception):
    """The answer buttons' intervals aren't final."""


def _enabled() -> bool:
    return speed.enabled() and on("bottombar") and not _off


def _key(reviewer: Any, side: str) -> tuple:
    """What the bar's side is made from."""
    v3 = reviewer._v3
    return (
        side,
        reviewer.card.id,
        reviewer._review_card_generation,
        reviewer._qa_update_id,
        barmeasure.bottom_page(),
        config.revision,
        _operations,
        v3,
        getattr(v3, "states", None),
        getattr(reviewer, "_rwkv_remaining_count_override", None),
    )


def _can(reviewer: Any, side: str) -> bool:
    if not (
        _enabled()
        and reviewer.state == side
        and getattr(reviewer, "_qa_transition_active", False)
        and reviewer.card is not None
        and reviewer._v3 is not None
        and reviewer.bottom.web._domDone
        and not quickflip.busy()
    ):
        return False
    return side == "question" or (
        cost < SLOW and not reviewer._state_mutation and reviewer._scheduling_states_are_populated()
    )


@contextlib.contextmanager
def _final() -> Iterator[None]:
    """While the answer buttons are drawn early: only with RWKV's answer for this card, unless it's not in use."""
    import aqt.rwkv_scheduler
    from aqt.rwkv import runtime_state, scheduling_states

    update = aqt.rwkv_scheduler.update_reviewer_scheduling_states

    def checked(states: Any, reviewer: Any, card: Any) -> Any:
        new = update(states, reviewer, card)
        if (
            runtime_state._reviewer_backend is not None
            and scheduling_states._current_reviewer_prediction(reviewer, card) is None
        ):
            raise _NotYet
        return new

    with instead(aqt.rwkv_scheduler, "update_reviewer_scheduling_states", checked):
        yield


def _failed(what: str) -> None:
    """Anki's own call follows when the card is up; from now on it does all the work."""
    global _off
    _off = True
    logger.exception("%s: the bar comes after the card until the next start", what)
    tb = sys.exc_info()[2]
    while tb is not None:
        if tb.tb_frame.f_code.co_filename.endswith("hooks.py"):
            sys.excepthook(*sys.exc_info())  # an add-on's error (Anki has dropped its hook): shown, as Anki would
            return
        tb = tb.tb_next


def _draw(reviewer: Any, side: str) -> None:
    """The bar's new side, inert."""
    bar = reviewer.bottom.web
    with onescript.hold(bar):
        waiting = bar._pendingActions
        if ("eval", (INERT, None)) not in waiting:
            bar.eval(INERT)
        before = len(waiting)
        try:
            with _final() if side == "answer" else contextlib.nullcontext():
                getattr(reviewer, DRAW[side])()
        except _NotYet:
            del waiting[before:]
            return
        except Exception:
            del waiting[before:]
            return _failed("drawing the bar with the card")
        # (with a timebox Anki's own call follows, for its clock)
        if not any(
            str(args[0]).startswith("setTimeboxProgress(") and args[0] != onescript.NO_TIMEBOX
            for _name, args in waiting
        ):
            reviewer._kc_early = (_key(reviewer, side), time.monotonic())


def _plan(reviewer: Any, web: Any, side: str) -> bool:
    """Anki's script with the new side waits in the queue: whether the bar may follow at once."""
    for i, (name, args) in enumerate(web._pendingActions):
        if name == "eval" and args[0].startswith(SEND[side]):
            now = _can(reviewer, side)
            if now and WAITS.search(json.JSONDecoder().raw_decode(args[0], len(SEND[side]))[0]):
                now, reviewer._kc_waits = False, f"{side}:{reviewer._qa_update_id}:{reviewer.card.id}"
            script = onescript.side(onescript.quiet(web), reviewer._kc_waits or "")
            web._pendingActions.insert(i, ("eval", (script, None)))
            return now
    return False


def _step(reviewer: Any, original: Any, side: str) -> None:
    """Anki puts a side in the card's page; the bar's goes right after it."""
    reviewer._kc_early = reviewer._kc_waits = None
    web, bar = reviewer.web, reviewer.bottom.web
    if not _enabled() or not hasattr(web, "_pendingActions") or not hasattr(bar, "_pendingActions"):
        return original(reviewer)
    now = False
    with onescript.hold(bar):
        with onescript.hold(web):
            original(reviewer)
            try:
                now = _plan(reviewer, web, side)
            except Exception:
                _failed("the card's script")
        if now:
            _draw(reviewer, side)


def _side_is_in(which: str, reviewer: Any) -> None:
    """The page had to wait for something in this side (as `_plan` named it); now it's in."""
    if which != getattr(reviewer, "_kc_waits", None):
        return
    reviewer._kc_waits = None
    side = which.partition(":")[0]
    if _can(reviewer, side):
        _draw(reviewer, side)


def _shown_already(reviewer: Any, side: str) -> bool:
    """Anki draws the bar because the card is on screen, and the bar has it."""
    early, reviewer._kc_early = getattr(reviewer, "_kc_early", None), None
    own, reviewer._kc_presented = getattr(reviewer, "_kc_presented", None), None
    return (
        own == side
        and early is not None
        and time.monotonic() - early[1] < FRESH
        and early[0] == _key(reviewer, side)
        # (an add-on that wrapped the drawing gets its turn)
        and getattr(type(reviewer), DRAW[side], None) is _mine.get(side)
        and DRAW[side] not in reviewer.__dict__
    )


def _patch() -> None:
    from aqt.reviewer import Reviewer

    # all or none of it: with only the early drawing in place the answer buttons would be made twice for every card
    for name in USED:
        if not hasattr(Reviewer, name):
            raise AttributeError(f"Reviewer.{name} isn't there: an update moved it")

    def with_the_card(name: str, side: str) -> None:
        @patch.around(Reviewer, name)
        def draw(plain: Any, self: Any) -> None:
            _step(self, plain, side)

    def on_the_screen(name: str, side: str) -> None:
        @patch.around(Reviewer, name)
        def rendered(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
            self._kc_waits, self._kc_presented = None, side
            try:
                plain(self, *args, **kwargs)
            finally:
                self._kc_presented = None

    with_the_card("_showQuestion", "question")
    with_the_card("_render_answer", "answer")
    on_the_screen("_on_question_rendered", "question")
    on_the_screen("_on_answer_rendered", "answer")

    @patch.around(Reviewer, DRAW["question"])
    def question(plain: Any, self: Any) -> None:
        if not _shown_already(self, "question"):
            plain(self)

    @patch.around(Reviewer, DRAW["answer"])
    def answer(plain: Any, self: Any) -> None:
        global cost
        if _shown_already(self, "answer"):
            return pace.buttons()
        waits, start = quickflip.busy(), time.perf_counter()
        plain(self)
        took = time.perf_counter() - start
        if not waits:  # (else it's the wait for the collection)
            cost += (took - cost) * 0.2
        pace.buttons(took)

    _mine.update(question=question, answer=answer)


def _operation(_changes: Any, handler: Any) -> None:
    global _operations
    if type(handler).__name__ != "Reviewer":  # (the last card's answer reports back when the next is already drawn)
        _operations += 1


def _page_content(content: Any, _context: Any) -> None:
    if _enabled():
        content.body += assets.script("review/together.js")


def install() -> None:
    from aqt import gui_hooks

    after_backend("the answer bar changes with the card", _patch)
    gui_hooks.operation_did_execute.append(_operation)
    pages.listen("kc-in", _side_is_in, "Reviewer")
    pages.dress(_page_content, "ReviewerBottomBar")
