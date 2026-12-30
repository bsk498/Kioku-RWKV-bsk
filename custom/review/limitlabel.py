"""The review limit's "(/total)" after the review count, without reading the deck tree on the main thread after every
answer (`quick_limit_label`; Phone › General › Speed › Review Limit Count).

When a deck's daily review limit hides some due reviews, the reviewer shows "12 (/40)": 12 to do today, 40 due. For the
40 Anki's `Reviewer._review_limit_label` asks for the whole deck tree (`col.sched.deck_due_tree`) each time the counts
are drawn: once when a card shows and again when RWKV's queue refresh has finished. On a phone that is 68 to 81 ms on
the main thread after every answer.

Here the tree is read on a background thread: when reviewing starts, after an undo, and every few cards. In between each
review answered takes one off the total, which is what answering a due review does. A read that comes back with another
number corrects the label on the page. RWKV's own "(≤N)" label, which needs no tree, is unchanged. Off: Anki's own
method.
"""

from __future__ import annotations

import contextlib
import json
import logging
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import patch
from ..core.start import after_backend

logger = logging.getLogger(__name__)

KEY = "quick_limit_label"
EVERY = 5  # cards between background reads (and at review start, and after an undo)
LATER_MS = 300  # a read begins this long after the label asked for it
QUEUE_REVIEW = 2


@dataclass
class _Due:
    """The deck's due reviews, as far as they are known."""

    col: Any = None  # the collection the total was read from
    total: int | None = None  # due reviews in the deck and its subdecks, when last read
    until: float = 0.0  # the read is for today: until the day's cutoff
    answered: int = 0  # due reviews answered since that read started
    cards: int = 0  # cards shown since then
    shown: tuple[int, int] | None = None  # the review count last drawn, and the card it was for
    soon: int | None = None  # a read is about to begin, for this card
    busy: bool = False  # a read is running
    again: bool = False  # ... and another is wanted
    at_hand: bool = False  # only a label that needs no deck tree, and nothing noted (`at_hand`)


_due = _Due()


def _label(total: int, review_count: int) -> tuple[str, str]:
    from aqt.utils import tr

    if total <= review_count:
        return "", ""
    return f" (/{total})", tr.decks_review_limit_tooltip(total=total, count=review_count)


def _known(col: Any) -> int | None:
    if _due.col is not col or _due.total is None or time.time() >= _due.until:
        return None
    return max(0, _due.total - _due.answered)


def _card(reviewer: Any) -> int:
    """The card on the screen, by its number in the review: each card shown gets the next."""
    return getattr(reviewer, "_review_card_generation", 0)


def forget() -> None:
    """Reviewing started (maybe in another deck) or an answer was undone: read again."""
    _due.total, _due.cards = None, EVERY


@contextlib.contextmanager
def at_hand() -> Iterator[None]:
    """While the answer bar's page is made (firstcard.py): RWKV's own label, else none yet. The total known may be
    another deck's, and the engine isn't asked before the card is on the screen."""
    _due.at_hand = True
    try:
        yield
    finally:
        _due.at_hand = False


# --- the read -------------------------------------------------------------------------------------------------------


def _read_soon(reviewer: Any) -> None:
    """A moment after the label is drawn: a read holds the collection for 70 ms, and right after the label come others
    who need it on the main thread (the Remaining Time box's figures, the restored card's message after an undo)."""
    import aqt

    mw, col, card = aqt.mw, aqt.mw.col, _card(reviewer)
    if _due.soon == card:
        return
    _due.soon = card

    def now() -> None:
        if _due.soon != card:  # (another card since, with a read of its own on the way: two undos in a row)
            return
        _due.soon = None
        if mw.state == "review" and mw.col is col and reviewer.state == "question" and _card(reviewer) == card:
            _read(reviewer)  # (turned or graded meanwhile: with the next card, not between a tap and its answer)

    mw.progress.single_shot(LATER_MS, now, False)


def _read(reviewer: Any) -> None:
    import aqt

    if _due.busy:
        _due.again = True
        return
    mw, col, answered_before = aqt.mw, aqt.mw.col, _due.answered
    _due.busy, _due.again, _due.cards = True, False, 0

    def work() -> tuple[int | None, float]:
        node = col.sched.deck_due_tree(col.decks.get_current_id())
        return None if node is None else int(node.review_uncapped_including_children), float(col.sched.day_cutoff)

    def done(future: Any) -> None:
        _due.busy = False
        try:
            total, until = future.result()
        except Exception:
            logger.exception("reading the deck's due reviews")
            return
        if mw.col is not col:
            return
        before = _known(col)
        _due.col, _due.total, _due.until, _due.answered = col, total, until, _due.answered - answered_before
        if _known(col) != before:
            _redraw(mw, col)
        if _due.again:
            _read(reviewer)

    mw.taskman.run_in_background(work, done, uses_collection=True)


def _redraw(mw: Any, col: Any) -> None:
    """The label on the page, from the total just read: every copy of it, the strip's and the hidden one in #ansbut."""
    reviewer, total = getattr(mw, "reviewer", None), _known(col)
    if mw.state != "review" or reviewer is None or total is None:
        return
    if _due.shown is None or _due.shown[1] != _card(reviewer):
        return
    text, title = _label(total, _due.shown[0])
    reviewer.bottom.web.eval(
        "(function(t,h){document.querySelectorAll('.review-limit').forEach(function(e){"
        f"if(e.textContent!==t){{e.textContent=t;e.title=h;}}}});}})({json.dumps(text)},{json.dumps(title)});"
    )


# --- Anki's label ---------------------------------------------------------------------------------------------------


def _patch() -> None:
    import aqt.reviewer
    from aqt import gui_hooks

    potential = aqt.reviewer.rwkv_review_potential_label

    @patch.around(aqt.reviewer.Reviewer, "_review_limit_label")
    def label(plain: Any, self: Any, review_count: Any, queued: Any) -> tuple[str, str]:
        if not on(KEY) and not _due.at_hand:
            return plain(self, review_count, queued)
        col = self.mw.col
        if not col.conf["dueCounts"] or not isinstance(review_count, int):
            return "", ""
        headroom = getattr(queued, "rwkv_review_headroom", None)
        rwkvs = potential(review_count, headroom, getattr(queued, "rwkv_waiting_review_count", 0))
        if rwkvs or _due.at_hand:
            return rwkvs or ("", "")
        if _due.shown is None or _due.shown[1] != _card(self):
            _due.cards += 1
        _due.shown = (review_count, _card(self))
        total = _known(col)
        if total is None or _due.cards >= EVERY:
            _read_soon(self)
        return ("", "") if total is None else _label(total, review_count)  # (none yet: filled in by the read)

    def will_answer(ease: Any, _reviewer: Any, card: Any) -> Any:
        if on(KEY) and ease[0] and getattr(card, "queue", None) == QUEUE_REVIEW:
            _due.answered += 1
        return ease

    def state_changed(new: str, old: str) -> None:
        if new == "review" and old != "review":
            forget()

    gui_hooks.reviewer_will_answer_card.append(will_answer)
    gui_hooks.state_did_undo.append(lambda *_a: forget())
    gui_hooks.state_did_change.append(state_changed)


def install() -> None:
    after_backend("limitlabel", _patch)
