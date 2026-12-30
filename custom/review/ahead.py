"""The next card quicker (`card_ahead`; Phone › General).

After a grade, Anki's engine and RWKV record it (about 25 ms), Kioku fetches and hands over the next card (23 ms, 4 of
them drawing it), and the page puts it on the screen. Two things make the wait feel longer than that:

1. The page holds a card back until its pictures are loaded and decoded. So while the answer is being read, the pictures
   of the next cards in the queue are loaded into the page already. Which cards: the queue's next few, asked in the
   background (the same call Anki makes for one card), their notes' pictures only. Nothing is drawn, no add-on runs, and
   a card without pictures costs the page nothing. Only when the next card is known: if RWKV will score the queue
   between the grade and the next card, there is nothing to ask the queue for (`_found_later`).
2. RWKV scores the whole queue again after every answer (about 0.65 s over several cores), and begins in the same moment
   as the new card is being drawn. It is the same work with the same result, started a fifth of a second later, once the
   card is on the screen.
"""

from __future__ import annotations

import html
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.start import after_backend

logger = logging.getLogger(__name__)

READING_MS = 220  # after the answer shows
AFTER_SHOWN_MS = 200
CARDS = 4  # the one on screen, and three that may be next
MOST = 8  # pictures
SCHEDULER = ("get_queued_cards_without_states", "rebuild_queued_cards_preserving_current_card")
_IMG = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.I)


@dataclass
class _Ahead:
    shown: int = 0  # the card whose answer is being read
    sent: list[str] = field(default_factory=list)  # the pictures the page has
    busy: bool = False  # the next ones are being looked up


_now = _Ahead()


# --- which pictures -------------------------------------------------------------------------------------------------


def pictures(text: str) -> list[str]:
    """A note's pictures in the phone's media folder, in order."""
    out: list[str] = []
    for m in _IMG.finditer(text):
        src = html.unescape(m.group(1).strip("\"'"))
        if src and not re.match(r"(?i)[a-z][a-z0-9+.-]*:|//", src) and src not in out:
            out.append(src)
    return out


def _coming(col: Any, shown: int) -> list[Any]:
    """The queue's first cards. On the collection's thread, where grades are saved: one waits for this, and what was
    made sure of here still holds for it.

    The question itself can make the queue. The engine throws it away when RWKV's order goes (a flag, a mark, an edit)
    or comes, or a card, a deck or an option changes, and makes a new one for whoever asks next, without knowing which
    card is on the screen. With another card first it refuses the grade ("not at top of queue") and nothing is saved: a
    card that was flagged, marked or edited and then read for a moment. Without a queue it takes any grade.
    So if the card on the screen isn't first, the queue is made again behind it, as Anki does after RWKV's order. That
    holds for the current deck's cards only: if another deck was chosen meanwhile (in Statistics), nothing is asked."""
    import aqt

    def here() -> bool:
        card = aqt.mw.reviewer.card
        return card is not None and card.id == shown

    def ask() -> list[Any]:
        return list(col.sched.get_queued_cards_without_states(fetch_limit=CARDS).cards)

    if not here() or aqt.mw.reviewer.state != "answer":
        return []
    did = col.db.scalar("select did from cards where id = ?", shown)
    if did not in col.decks.deck_and_child_ids(col.decks.get_current_id()):
        return []
    queued = ask()
    if (not queued or queued[0].card.id != shown) and here():
        col.sched.rebuild_queued_cards_preserving_current_card(shown)
        queued = ask()
    return queued


def _look(col: Any, shown: int) -> list[str]:
    """In the background: plain calls to Anki's engine, no hooks."""
    out: list[str] = []
    notes = set()
    for entry in _coming(col, shown):
        card = entry.card
        if card.id == shown or card.note_id in notes:
            continue
        notes.add(card.note_id)
        for src in pictures("\x1f".join(col.get_note(card.note_id).fields)):
            if src not in out:
                out.append(src)
    return out[:MOST]


def _urls(col: Any, found: list[str]) -> list[str]:
    """As the card itself will ask for them. In the background too: it is a call to the engine."""
    if not found:
        return []
    try:
        # (not html.escape's own quotes: the engine takes the # of &#x27; for a part of the name)
        tags = "".join('<img src="' + html.escape(s, quote=False).replace('"', "&quot;") + '">' for s in found)
        urls = re.findall(r'<img src="([^"]*)">', col.media.escape_media_filenames(tags))
        if len(urls) == len(found):
            return [html.unescape(u) for u in urls]
    except Exception:
        logger.info("the next cards' picture names", exc_info=True)
    return found


# --- once the answer is being read ----------------------------------------------------------------------------------


@guard.safe(None)
def _answer_shown(card: Any) -> None:
    if on("card_ahead"):
        import aqt

        _now.shown = card.id
        aqt.mw.progress.single_shot(READING_MS, lambda: _start(card.id), False)


def _found_later(reviewer: Any) -> bool:
    """The next card isn't known before this one is graded, or this one goes: nothing to ask the queue for."""
    import aqt

    if getattr(reviewer, "_refresh_needed", None):
        return True  # changed from another window: taken up when the review is in front again
    rwkv = getattr(aqt, "rwkv_scheduler", None)
    if rwkv is None or not rwkv.reviewer_queue_order_enabled(reviewer):
        return False
    # RWKV scores the queue between the grade and the next card after a flag, a mark or an edit, and after every answer
    # while the deck option "Precompute next card before this card answer" is off. (With it on, the next card is the
    # first of the order that is there already, and the scoring for the card after it runs behind it.)
    sorts_first = getattr(rwkv, "reviewer_queue_order_refresh_before_next_card", lambda _reviewer: False)
    return bool(rwkv.reviewer_queue_order_refresh_required(reviewer) or sorts_first(reviewer))


@guard.safe(None)
def _start(card_id: int) -> None:
    import aqt

    mw = aqt.mw
    reviewer = getattr(mw, "reviewer", None)
    if _now.busy or _now.shown != card_id or mw.state != "review" or getattr(reviewer, "state", "") != "answer":
        return
    if getattr(reviewer, "_rwkv_queue_refresh_in_flight", False):
        # RWKV's order is on its way and holds the queue: once it is in
        mw.progress.single_shot(READING_MS, lambda: _start(card_id), False)
        return
    col = mw.col
    if _found_later(reviewer) or not all(hasattr(col.sched, name) for name in SCHEDULER):
        return  # (another scheduler: Anki's own way)
    _now.busy = True

    def done(future: Any) -> None:
        _now.busy = False
        try:
            urls = future.result()
        except Exception:
            logger.info("the next cards' pictures not looked up", exc_info=True)
            return
        if urls and urls != _now.sent and mw.state == "review" and mw.col is col:
            _now.sent = urls
            _load(mw.web, urls)

    mw.taskman.run_in_background(lambda: _urls(col, _look(col, card_id)), done)


def _load(web: Any, urls: list[str]) -> None:
    """Kept by the page until the next ones come, so WebKit keeps them decoded."""
    web.eval(
        "(function(u){window.kcAhead=u.map(function(s){var i=new Image();i.decoding='async';i.src=s;"
        f"if(i.decode){{i.decode().catch(function(){{}});}}return i;}});}})({json.dumps(urls)});"
    )


def _left(new: str, old: str) -> None:
    if old == "review" and new != "review":
        _now.sent = []


# --- RWKV's scoring once the card is on the screen ------------------------------------------------------------------


def _patch() -> None:
    from aqt.reviewer import Reviewer

    if not hasattr(Reviewer, "_run_after_question_shown_callbacks"):
        return  # (a Kioku without RWKV's queue refresh after the card: nothing to move)

    @patch.around(Reviewer, "_run_after_question_shown_callbacks")
    def run(plain: Any, self: Any) -> None:
        if not on("card_ahead") or not getattr(self, "_rwkv_after_question_shown_callbacks", None):
            return plain(self)
        self.mw.progress.single_shot(AFTER_SHOWN_MS, lambda: plain(self), False)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.reviewer_did_show_answer.append(_answer_shown)
    gui_hooks.state_did_change.append(_left)
    after_backend("the next card's pictures", _patch)
