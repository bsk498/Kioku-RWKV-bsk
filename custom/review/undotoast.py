"""Undo right after an answer (`undo_toast`, on; Phone › Answer Bar › After Answering › Undo for a Moment).

For 3.5 s after each answer a small capsule floats at the bottom of the card: the button's colour and name, the interval
it gave, Edit and Undo. A tap on Undo takes the answer back (Anki's own undo: the card comes back to be answered again),
one on Edit opens the answered card's note, and the grade stays (editlast.py). Touches on the capsule are its own
(gestures.js leaves anything fixed in place alone), and while a finger is on it it stays; nothing else keeps it longer.
It sits above another add-on's panel at the bottom, Remaining Time's timer say. A capsule message (toast.py) and this
one share a line: the one on screen gives way to the new one.

Nothing is asked of Anki's engine for it: the interval is the label Anki worked out to draw the button, kept as it drew
them, and the names are looked up once per language. Its script goes to the page with the next card's (onescript.py).
"""

from __future__ import annotations

import logging
from typing import Any

from ..bars import accent
from ..config import on, settings
from ..core import assets, guard, pages, patch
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

_words: dict[str, dict[Any, str]] = {}  # by Anki's language
_line = LINE  # where the capsule sits now
_up = False  # one was shown and hasn't been put away since (it may have gone by itself)
_card = 0  # the one whose answer it names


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
    global _up, _card
    if not on("undo_toast"):
        return
    _up, _card = True, card.id
    _close_message()
    js = f"window.kcUndoToast && kcUndoToast({assets.as_js(info(reviewer, ease))});"
    if onescript.shows(getattr(getattr(reviewer, "bottom", None), "web", None), onescript.NO_TIMEBOX):
        onescript.later(reviewer.web, js)  # with the next card, in one script
    else:
        reviewer.web.eval(js)  # (a timebox: Anki may ask about it before the next card)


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


def _tapped(what: str, reviewer: Any) -> None:
    if what == "edit":
        editlast.show(_card)
        return
    done = reviewer.mw.undo_actions_info()
    if done.can_undo and _of_answer(done):  # (else: something was done as the tap was on its way)
        logger.info("answer undone from the capsule")
        reviewer.mw.undo()


def _undoable(done: Any) -> None:
    """The next card flagged or marked, or its note edited, while the capsule is up: Undo would take that back, not the
    answer it names."""
    if _up and not _of_answer(done):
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

    after_backend("undo outside a review", _review_only)
    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-undo", _tapped, "Reviewer")
    pages.listen("kc-undo-line", _moved, "Reviewer")
    gui_hooks.reviewer_did_answer_card.append(_answered)
    gui_hooks.state_did_undo.append(_hide)
    gui_hooks.undo_state_did_change.append(_undoable)
    guard.safe(None)(_keep_labels)()  # (without it each answer asks Anki for them)
