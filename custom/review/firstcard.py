"""From Study Now to the first card: the answer bar opens once, with its button in it, before the card goes into its
page.

A review opens with two new pages, the card's and the answer bar's. Anki sends the bar its button once the card is on
the screen, so the bar would open in two steps, 53 and then 87 points high, and each lays the card's page out again and
draws the whole window. Instead:

- The bar's page comes with its Show Answer button and counts (`question_js`): what Anki's own _showAnswerButton sends,
  asked for while the page is made. It is inert, as Anki keeps the bar until the card is on the screen; what Anki sends
  then finds the same picture there and only makes it answer.
- So the page's first word about its height (barheight.py) is the last one, and it comes before the page is drawn.
- What else changes the window around the pages waits for that moment (`once_there`), and is drawn with it.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable
from typing import Any

from ..core import patch
from .askonce import instead

logger = logging.getLogger(__name__)

# what Anki's _showAnswerButton sends to the bar's page: these two, or the page is left as Anki makes it
_SHOW = re.compile(r'showQuestion\((".*"),(\d+)\);', re.S)
_BOX = re.compile(r"setTimeboxProgress\(-?\d+, -?\d+, -?\d+\);")

_coming = False  # Reviewer.nextCard runs
_inert = False  # ... and has made a bar with its button in it, not to be tapped yet
_waiting: list[Callable[[], Any]] = []


def coming() -> bool:
    """A review's pages are being made, and Anki's _showQuestion follows."""
    return _coming


# --- the answer bar's page with its question side -------------------------------------------------------------------


def question_js(reviewer: Any) -> str:
    """The question side of the card about to be shown, as a script for the bar's page; "" when Anki's own way has
    changed (its script then comes with the card on the screen)."""
    global _inert
    if not coming() or getattr(reviewer, "card", None) is None:
        return ""
    from . import limitlabel

    sent: list[str] = []
    web = reviewer.bottom.web
    try:
        with instead(web, "eval", sent.append), instead(web, "adjustHeightToFit", lambda: None), limitlabel.at_hand():
            reviewer._showAnswerButton()
        show, box = (_SHOW.fullmatch(sent[0]), _BOX.fullmatch(sent[1])) if len(sent) == 2 else (None, None)
        if show is None or box is None:
            return ""
        json.loads(show[1])
    except Exception:
        logger.exception("the answer bar's page without its button")
        return ""
    _inert = True
    html, limit = show[1].replace("<", "\\u003c"), show[2]
    return (
        "if (window.kcFirst && window.setReviewerTransitionActive) "
        f"{{ setReviewerTransitionActive(true); kcFirst({html}, {limit}); {box[0]} }}"
    )


# --- once the review's pages are there ------------------------------------------------------------------------------


def once_there(work: Callable[[], Any]) -> None:
    """Something around the pages that changes with the screen: now, or with the first of a review's new pages while
    they are on their way (one drawing of the window instead of one more, and none before they load)."""
    if coming():
        _waiting.append(work)
    else:
        work()


def arrived(*_args: Any) -> None:
    """The answer bar's page is there (or the card is on the screen, or the review is over already)."""
    while _waiting:
        try:
            _waiting.pop(0)()
        except Exception:
            logger.exception("with the review's pages")


def _state(new: str, _old: str) -> None:
    if new != "review":
        arrived()


def install() -> None:
    from aqt import gui_hooks
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "nextCard")
    def next_card(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        global _coming, _inert
        before, _coming, _inert = _coming, True, False
        try:
            return plain(self, *args, **kwargs)
        finally:
            _coming = before
            if _inert and not getattr(self, "_qa_transition_active", False):  # (never a bar that nothing wakes)
                self.bottom.web.eval("window.setReviewerTransitionActive && setReviewerTransitionActive(false);")
            _inert = False

    gui_hooks.reviewer_did_show_question.append(arrived)
    gui_hooks.state_did_change.append(_state)
