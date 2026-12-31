"""A deck's page at the tap, with the counts of its row or of the review it comes from (see inplace.py).

Anki's own drawing follows once RWKV has scored the deck and its queue is built; that one, too, asks the collection
nothing on the main thread (deckread.py).
"""

from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

from ..config import on
from ..core import guard, patch
from . import deckread, heatmap, inplace
from .deckfacts import enabled, facts, last_counts
from .pageparts import DECK

PICKED_S = 2.0  # a deck tapped longer ago than this is asked for again


class _Screen:
    arriving = False  # Anki is about to show this screen: its next drawing is the first
    labels = False  # Anki's "Show remaining card count" (the "(≤N)" beside the reviews goes with it), as last read
    pending = -1  # the number of a drawing that waits for RWKV and is on the screen


@guard.safe(None)
def _at_once(overview: Any) -> None:
    from aqt import gui_hooks

    mw, deck, done, facts.done = overview.mw, facts.deck, facts.done, False
    if DECK in inplace.view.off or deck is None or done or not enabled():
        return
    if inplace.on_screen(DECK) and inplace.view.shown.deck == int(deck["id"]):  # type: ignore[union-attr]
        return  # (its page is on the screen already)
    if deckread.markdown(deck) and deckread.markdown(deck) not in facts.html:
        return  # (the collection would be asked to turn it into HTML)
    data = last_counts(mw.deckBrowser)
    node = mw.col.decks.find_deck_in_tree(data.tree, deck["id"]) if data is not None else None
    if node is None or not (node.new_count or node.learn_count or node.review_count):
        return  # (nothing left: most likely done for today, which is another page)
    own = overview._rwkv_counts_pending
    overview._rwkv_counts_pending = deck["id"] in mw.deckBrowser._rwkv_pending_deck_ids
    try:
        with (
            inplace.only(gui_hooks.overview_will_render_content, inplace.told, heatmap.put_on_deck),
            deckread.reads(_as_read(deck, node)),
        ):
            inplace.at_once(DECK, overview._renderPage, bare=False)
    finally:
        overview._rwkv_counts_pending = own


def _as_read(deck: Any, node: Any) -> dict[str, Any]:
    """What deckread.read_deck would give, from the deck's row in the list."""
    return {
        "did": deck["id"],
        "deck": deck,
        "finished": False,
        "buried": deck["id"] in facts.buried,
        "node": node,
        "limit": _Screen.labels,
        "queued": SimpleNamespace(
            new_count=node.new_count,
            learning_count=node.learn_count,
            review_count=node.review_count,
            rwkv_waiting_review_count=0,
            rwkv_review_headroom=getattr(node, "rwkv_review_headroom", 0),
        ),
    }


def _wanted(counts: Any) -> bool:
    """Not for each look at whether RWKV is done: only for one that is drawn."""
    import aqt

    overview, waits = aqt.mw.overview, bool(counts[1])
    now = overview._rwkv_count_generation
    if aqt.mw.state != "overview" or waits and _Screen.pending == now:
        return False
    _Screen.pending = now if waits else -1
    return True


def _drawn(_counts: Any, read: Any) -> None:
    if read:
        _Screen.labels, facts.deck = bool(read["limit"]), read["deck"]
        (facts.buried.add if read["buried"] else facts.buried.discard)(read["did"])


def _patch() -> None:
    import aqt.main
    import aqt.overview as module

    screen = module.Overview

    @patch.around(screen, "show")
    def show(plain: Any, self: Any) -> None:
        _Screen.arriving = True
        try:
            plain(self)
        finally:
            _Screen.arriving = False

    @patch.around(screen, "refresh")
    def refresh(plain: Any, self: Any) -> None:
        if _Screen.arriving:
            _Screen.arriving = False
            _at_once(self)
        plain(self)

    @patch.around(screen, "_renderPage")
    def draw(plain: Any, self: Any) -> None:
        inplace.starts()
        with deckread.served(self):
            plain(self)

    @patch.around(screen, "_make_bottom_links")
    def links(plain: Any, self: Any) -> Any:
        with deckread.served(self):
            return plain(self)

    @patch.around(aqt.main.AnkiQt, "_selectedDeck")
    def selected(plain: Any, self: Any) -> Any:
        """(asked just before a deck's page is shown)"""
        (deck, when), facts.picked = facts.picked or (None, 0.0), None
        if deck is None or time.monotonic() - when > PICKED_S:
            deck = facts.deck  # (back from its review: one question, not three)
            if deck is None or not enabled() or int(deck["id"]) != int(self.col.decks.selected()):
                deck = plain(self)
        facts.deck = deck
        return deck

    def read(col: Any) -> dict[str, Any] | None:
        got = deckread.read_deck(col)
        return got and {**got, "heat": heatmap.of_deck(col, got["node"])}

    def least(col: Any) -> dict[str, Any] | None:
        if not on("heat_deck"):  # (or every deck would be counted for nothing)
            return None
        return {"heat": heatmap.of_deck(col, col.sched.deck_due_tree(col.decks.get_current_id()))}

    deckread.alongside(
        module, "get_counts", read=read, wanted=_wanted, before=lambda _counts: None, after=_drawn, least=least
    )


def install() -> None:
    from ..core.start import after_backend

    after_backend("a deck's page at once", _patch)
