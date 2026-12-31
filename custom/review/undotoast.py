"""Undo right after an answer (`undo_toast`, on; Phone › Answer Bar › After Answering › Undo for a Moment).

For 3.5 s after each answer a small capsule floats at the bottom of the card: the button's colour and name, the interval
it gave, Edit and Undo. A tap on Undo takes the answer back (Anki's own undo: the card comes back to be answered again),
one on Edit opens the answered card's note, and the grade stays (editlast.py). Touches on the capsule are its own
(gestures.js leaves anything fixed in place alone), and while a finger is on it it stays; nothing else keeps it longer.
It sits above another add-on's panel at the bottom, Remaining Time's timer say. A capsule message (toast.py) and this
one share a line: the one on screen gives way to the new one.

Anki's messages after a card or a note was suspended, buried or deleted in a review come as the same capsule, in Anki's
words and with Undo alone (`said`, asked by toast.py). They come whether or not `undo_toast` is on, which is about
answers. Undo takes back that very step (`if_newest`): once anything newer was done the capsule is gone, or its tap does
nothing. With the last card of a deck the review ends and its page with it: the message goes on over the next screen,
as one of toast.py's with Undo in it (`_left`).

Nothing is asked of Anki's engine for an answer's: the interval is the label Anki worked out to draw the button, kept
as it drew them, and the names are looked up once per language. Its script goes to the page with the next card's
(onescript.py).
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any, NamedTuple

from ..bars import accent
from ..config import on, settings
from ..core import assets, guard, pages, patch
from ..core.clock import now
from ..core.state import anki_text
from . import cardpage, editlast, onescript
from .askonce import instead

logger = logging.getLogger(__name__)

SHOW_MS = 3500
LINE = 14  # px from the card's bottom (the answer bar's top) to the capsule's: its CSS
COLOURS = {1: "color_again", 2: "color_hard", 3: "color_good", 4: "color_easy"}
NAMES = {
    1: ("studying_again", "Again"),
    2: ("studying_hard", "Hard"),
    3: ("studying_good", "Good"),
    4: ("studying_easy", "Easy"),
}

# what Anki says of so many cards after each of these, and what it calls the step in Undo
STEPS: tuple[tuple[Callable[[Any, int], str], str], ...] = (
    (lambda tr, _n: tr.studying_card_suspended(), "studying_suspend"),
    (lambda tr, _n: tr.studying_note_suspended(), "studying_suspend"),
    (lambda tr, n: tr.studying_cards_buried(count=n), "studying_bury"),
    (lambda tr, n: tr.browsing_cards_deleted(count=n), "studying_delete_note"),
)


class Done(NamedTuple):
    """A card or a note suspended, buried or deleted: what the capsule names instead of an answer."""

    text: str
    step: str  # what Anki's Undo calls it
    number: int  # the engine's count then
    until: float  # when the capsule goes by itself


_words: dict[str, dict[Any, str]] = {}  # by Anki's language
_line = LINE  # where the capsule sits now
_up = False  # one was shown and hasn't been put away since (it may have gone by itself)
_card = 0  # the one whose answer it names
_done: Done | None = None  # what it names if that is no answer
_last: Done | None = None  # what the last message with Undo is about, until Anki tells of something newer


# --- what it says ---------------------------------------------------------------------------------------------------


def words() -> dict[Any, str]:
    """The buttons' names (by ease), Edit, Undo, and what the menu's Undo is called after an answer, in Anki's
    language."""
    try:
        import anki.lang

        lang = str(anki.lang.current_lang)
    except Exception:
        lang = ""
    found = _words.get(lang)
    if found is None:
        found = {ease: anki_text(key, fallback) for ease, (key, fallback) in NAMES.items()}
        found["edit"] = anki_text("studying_edit", "Edit")
        found["undo"] = anki_text("undo_undo", "Undo")
        try:
            from aqt.utils import tr

            found["answered"] = str(tr.undo_undo_action(val=tr.actions_answer_card()))
        except Exception:
            found["answered"] = ""  # (_of_answer() then can't tell)
        _words.clear()
        _words[lang] = found
    return found


def _labels(reviewer: Any) -> Any:
    """The interval labels on the buttons now: the ones Anki worked out to draw them, for the same card and the same
    scheduling. The answer is built from reviewer._v3.states: anything that set new states since (a custom scheduler
    that finished late) has them asked again."""
    kept = getattr(reviewer, "_kc_labels", None)
    v3 = getattr(reviewer, "_v3", None)
    if kept is not None and kept[0] is v3 and kept[1] is getattr(v3, "states", None):
        return kept[2]
    return reviewer.mw.col.sched.describe_next_states(reviewer._v3.states)


def info(reviewer: Any, ease: int) -> dict[str, Any]:
    ivl = ""
    try:
        ivl = str(_labels(reviewer)[ease - 1]).replace("<", "").strip()
    except Exception:
        pass  # (no interval: the name alone)
    names = words()
    return {
        "name": names.get(ease, str(ease)),
        "ivl": ivl,
        "color": settings().get(COLOURS.get(ease, ""), "#8e8e93"),
        "edit": names["edit"],
        "undo": names["undo"],
        "ms": SHOW_MS,
    }


def _keep_labels() -> None:
    """While Anki draws the answer buttons, the labels it works out for them are kept with the card's scheduling."""
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "_showEaseButtons")
    def _show_ease_buttons(plain: Any, self: Any) -> Any:
        sched = getattr(getattr(self.mw, "col", None), "sched", None)
        describe = getattr(sched, "describe_next_states", None)
        if describe is None or not on("undo_toast"):
            return plain(self)

        def describe_next_states(states: Any) -> Any:
            labels = describe(states)
            self._kc_labels = (getattr(self, "_v3", None), states, list(labels))
            return labels

        with instead(sched, "describe_next_states", describe_next_states):
            return plain(self)


# --- shown and put away ---------------------------------------------------------------------------------------------


def _close_message() -> None:
    """A capsule message on screen gives way; Anki's own tooltip sits elsewhere and stays."""
    try:
        import aqt.utils as utils

        from ..ui import toast

        if toast.is_toast(getattr(utils, "_tooltipLabel", None)):
            utils.closeTooltip()
    except Exception:
        pass


@guard.safe(None)
def _answered(reviewer: Any, card: Any, ease: int) -> None:
    global _up, _card, _done
    if not on("undo_toast"):
        return
    _up, _card, _done = True, card.id, None
    _close_message()
    _show(reviewer, info(reviewer, ease))


def _show(reviewer: Any, what: dict[str, Any]) -> None:
    js = f"window.kcUndoToast && kcUndoToast({assets.as_js(what)});"
    if onescript.shows(getattr(getattr(reviewer, "bottom", None), "web", None), onescript.NO_TIMEBOX):
        onescript.later(reviewer.web, js)  # with the next card, in one script
    else:
        reviewer.web.eval(js)  # (a timebox: Anki may ask about it before the next card)


def newest(text: str, step: str) -> Done | None:
    """What a message with Undo is about: the newest step, if Anki calls it that."""
    global _last
    import aqt

    status = aqt.mw.col.undo_status()
    _last = Done(text, step, status.last_step, now() + SHOW_MS / 1000) if status.undo == step else None
    return _last


def _operated(changes: Any, _handler: Any) -> None:
    """An operation has ended, or was undone. (One of the same name has changed cards; any other tells by its name.)"""
    global _last
    import aqt

    if _last is not None and changes.card and aqt.mw.col.undo_status().last_step != _last.number:
        _last = None


def is_newest(what: Done) -> bool:
    """Nothing was done after it, and no sync has emptied Anki's list of steps. (The engine's count alone won't do: it
    goes up as well with what Undo leaves out, a setting such as the order of Browse's list, or a folded deck.)"""
    import aqt

    return what is _last and aqt.mw.col.undo_status().undo == what.step


@guard.safe(None)
def if_newest(what: Done, undo: Callable[[], Any]) -> None:
    """undo(), if that step is still the newest."""
    import aqt
    from aqt.operations import QueryOp

    @guard.safe(None)
    def take_back(_none: Any = None) -> None:
        if is_newest(what):
            logger.info("%s: undone from its message", what.step)
            undo()

    if aqt.mw.col.undo_status().last_step == what.number:
        take_back()
    else:
        # A setting, or something of the same name that Anki tells of in a moment: once all it is at now has ended.
        QueryOp(parent=aqt.mw, op=lambda _col: None, success=take_back).run_in_background()


def _step_of(msg: str) -> str:
    """What Anki's Undo calls the step that it says this of; "": of none of STEPS."""
    from aqt.utils import tr

    number = re.search(r"\d+", msg)
    cards = int(number[0]) if number else 1
    return next((str(getattr(tr, step)()) for says, step in STEPS if msg == str(says(tr, cards))), "")


@guard.safe(False)
def said(msg: str) -> bool:
    """A message of Anki's in a review: whether the capsule says it, with Undo."""
    global _up, _done
    import aqt

    step = _step_of(msg)
    done = newest(msg, step) if step else None
    if done is None:  # (or something else is newer already)
        return False
    _up, _done = True, done
    _show(aqt.mw.reviewer, {"name": msg, "plain": True, "undo": words()["undo"], "ms": SHOW_MS})
    return True


@guard.safe(None)
def _left(state: str, before: str) -> None:
    """The review has ended with the capsule up: what it says of a card or a note goes on over this screen."""
    global _up
    done = _done
    if before != "review" or state == "review":
        return
    up, _up = _up, False
    if up and done is not None and now() < done.until:
        from ..ui import toast

        toast.offer(done.text, words()["undo"], lambda: _take_back(done), SHOW_MS)


@guard.safe(None)
def _hide(*_args: Any) -> None:
    """Undone some other way, or a capsule message in its place."""
    global _up
    if _up:
        _up = False
        cardpage.tell("window.kcUndoHide && kcUndoHide();")


def line() -> int:
    """How far above the answer bar the capsule sits now (higher over an add-on's panel at the bottom of the card)."""
    return _line


def _moved(px: str, _context: Any) -> None:
    """(a panel's edge can be between two pixels)"""
    global _line
    try:
        _line = max(0, min(400, round(float(px))))
    except ValueError:
        pass


# --- Undo and Edit --------------------------------------------------------------------------------------------------


def _of_answer(done: Any) -> bool:
    """Undo would take back an answer (or Anki's words for it aren't there to compare)."""
    answered = words()["answered"]
    return not answered or getattr(done, "undo_text", answered) == answered


def _take_back(what: Done) -> None:
    import aqt

    if_newest(what, aqt.mw.undo)


def _tapped(what: str, reviewer: Any) -> None:
    if what == "edit":
        editlast.show(_card)
        return
    if _done is not None:
        _take_back(_done)
        return
    done = reviewer.mw.undo_actions_info()
    if done.can_undo and _of_answer(done):  # (else: something was done as the tap was on its way)
        logger.info("answer undone from the capsule")
        reviewer.mw.undo()


def _undoable(done: Any) -> None:
    """The next card flagged or marked, or its note edited, while the capsule is up: Undo would take that back, not
    what it names."""
    if not _up:
        return
    if _done is None:
        same = _of_answer(done)
    else:
        from aqt.utils import tr

        same = getattr(done, "undo_text", "") == str(tr.undo_undo_action(val=_done.step))
    if not same:
        _hide()


_HOLDS = ("_set_qa_interaction_enabled", "_set_bottom_transition_active")


def _review_only() -> None:
    """Undo on the deck list and on a deck's page leaves the card's page and the answer bar alone: Anki tells them to
    hold taps and then to let them go, four scripts for pages that aren't there, two of them an error."""
    from aqt.reviewer import Reviewer

    if not all(hasattr(Reviewer, name) for name in _HOLDS):
        raise RuntimeError("Reviewer's scripts around an undo not found")

    def elsewhere(self: Any) -> bool:
        return on("enabled") and getattr(self.mw, "state", "review") != "review"

    def quietly(step: Any, self: Any, *args: Any) -> None:
        with instead(self, _HOLDS[0], lambda _on: None), instead(self, _HOLDS[1], lambda _on: None):
            step(self, *args)

    @patch.around(Reviewer, "begin_undo")
    def begin_undo(plain: Any, self: Any) -> None:
        self._kc_quiet_undo = elsewhere(self)
        quietly(plain, self) if self._kc_quiet_undo else plain(self)

    @patch.around(Reviewer, "finish_undo")
    def finish_undo(plain: Any, self: Any, *args: Any) -> None:
        """(quiet only if its beginning was: taps that were held are let go)"""
        quiet = getattr(self, "_kc_quiet_undo", False) and elsewhere(self)
        quietly(plain, self, *args) if quiet else plain(self, *args)


# --- the card's page ------------------------------------------------------------------------------------------------


def _page_content(content: Any, _context: Any) -> None:
    """Whatever the switch says: _answered() asks it, and one turned on in a review works at the next card."""
    if on("enabled"):
        content.head += accent.paint(assets.style("review/undotoast.css")) + assets.script("review/undotoast.js")


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    gui_hooks.operation_did_execute.append(_operated)  # (first: Browse's messages count on it)
    after_backend("undo outside a review", _review_only)
    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-undo", _tapped, "Reviewer")
    pages.listen("kc-undo-line", _moved, "Reviewer")
    gui_hooks.reviewer_did_answer_card.append(_answered)
    gui_hooks.state_did_undo.append(_hide)
    gui_hooks.undo_state_did_change.append(_undoable)
    gui_hooks.state_did_change.append(_left)
    guard.safe(None)(_keep_labels)()  # (without it each answer asks Anki for them)
