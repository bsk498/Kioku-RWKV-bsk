"""Open into the last deck (`resume_deck`; Phone › Start and Sync): the page of the deck studied last, or its cards.

Anki moves to its deck list once the collection has loaded. That one move, the first of a start, goes to the deck's page
instead, so the list isn't drawn only to be left; back from there is the deck list. If the deck is gone or has no cards,
the deck list opens as always.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on, value
from ..core import patch
from . import startsync

logger = logging.getLogger(__name__)

CHOICES = {"off": "Deck List", "page": "Last Deck", "cards": "Last Deck's Cards"}
SETTLE_MS = 150  # after the deck's page, before its cards

_first = True  # the start's move to the deck list hasn't come yet
_study = False  # the deck's page that comes next is to go on to its cards
_next = False  # ...which that deck has, as the finished deck's Next said
_deck = 0  # the one of that page


def choice() -> str:
    got = str(value("resume_deck") or "off")
    return got if on("enabled") and got in CHOICES else "off"


def _deck_ok(mw: Any) -> bool:
    if mw.col is None:
        return False
    deck = mw.col.decks.selected()
    if not deck or not mw.col.decks.name_if_exists(deck):
        return False
    return int(deck) != 1 or mw.col.decks.card_count(deck, include_subdecks=True) > 0


def _instead(mw: Any) -> bool:
    """The start goes to the last deck."""
    global _study
    try:
        want = choice()
        if want == "off" or not _deck_ok(mw):
            return False
    except Exception:
        logger.exception("opening the last deck: the deck list instead")
        return False
    _study = want == "cards"
    logger.info("opened on the last deck (%s)", want)
    return True


def _patch() -> None:
    from aqt.main import AnkiQt

    @patch.around(AnkiQt, "moveToState")
    def move(plain: Any, self: Any, state: str, *args: Any) -> Any:
        global _first
        if _first and state == "deckBrowser":
            _first = False
            if _instead(self):
                state = "overview"
        return plain(self, state, *args)


def on_to_cards() -> None:
    """The deck's page asked for now goes on to its cards by itself (the finished deck's Next, nextdeck.py)."""
    global _study, _next
    _study = _next = True


def _state(new: str, _old: str) -> None:
    global _study, _deck
    import aqt

    study, _study = _study, False  # (another screen came instead: not from there)
    if study and new == "overview":
        _deck = int(aqt.mw.col.decks.get_current_id())
        aqt.mw.progress.single_shot(SETTLE_MS, _cards)


def _cards() -> None:
    """Unless a sync's question or a tap elsewhere came first: then the deck's page is where to stay.

    Until RWKV has scored the deck its queue holds only what is due by date, which may be nothing. So after Next it
    isn't asked: the review waits for RWKV, as after Study Now. Unless that deck, too, has shown its finished page."""
    global _next
    import aqt

    from ..decks.deckfacts import facts

    if startsync.when_over(_cards):  # (RWKV loads after the start's sync, and its queue is what the review needs)
        return
    known, _next = _next, False
    mw = aqt.mw
    if mw.state != "overview" or mw.col is None or int(mw.col.decks.get_current_id()) != _deck:
        return
    if _deck not in facts.finished if known else any(mw.col.sched.counts()):
        mw.overview._linkHandler("study")


def install() -> None:
    from aqt import gui_hooks

    _patch()
    gui_hooks.state_did_change.append(_state)
