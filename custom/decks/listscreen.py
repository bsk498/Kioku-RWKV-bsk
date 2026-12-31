"""The deck list, shown at the tap from its last counts, and folded in place (inplace.py tells the whole).

Its last page's parts are there at once: the rows with their counts as they must be by now (deckfacts.py), and under
them what was there. What a script draws comes with Anki's own drawing, unless nothing was studied since: then it is
what will be there.
"""

from __future__ import annotations

import time
from typing import Any

from ..config import on
from ..core import guard, patch
from . import covers, deckfind, deckread, heatmap, inplace
from .deckfacts import enabled, facts, last_counts
from .pageparts import LIST, is_scripted, pieces

_arriving = [False]  # Anki is about to show this screen: its next drawing is the first


@guard.safe(None)
def _at_once(browser: Any) -> None:
    """The deck list as it was last known, while Anki counts the decks."""
    from aqt import gui_hooks

    facts.done = False
    if LIST in inplace.view.off or inplace.on_screen(LIST) or not enabled():
        return
    data, all_of_it = last_counts(browser), pieces(facts.under)
    if data is None or all_of_it is None:
        return
    if facts.deck is not None:
        data.current_deck_id = facts.deck["id"]
    if not on("heat_list"):  # (switched off since)
        all_of_it = tuple(piece for piece in all_of_it if not piece.startswith(heatmap.START))
    under = all_of_it if facts.same else tuple(p for p in all_of_it if not is_scripted(p))

    def fill(_browser: Any, content: Any) -> None:
        content.stats = "".join(under)

    with (
        inplace.only(gui_hooks.deck_browser_will_render_content, inplace.told, covers.put_covers, fill),
        inplace.only(gui_hooks.deck_browser_did_render),
        inplace.only(gui_hooks.deck_browser_did_update_counts),
    ):
        inplace.at_once(LIST, lambda: browser._DeckBrowser__renderPage(None), len(under) < len(all_of_it))


@guard.safe(None)
def _keep_folds(data: Any) -> None:
    """A deck folded while Anki counted stays folded."""
    import aqt

    for did, folded in facts.folds.items():
        node = aqt.mw.col.decks.find_deck_in_tree(data.tree, did)
        if node:
            node.collapsed = folded


@guard.safe(None)
def _counted(data: Any, read: Any) -> None:
    import aqt

    if getattr(aqt.mw.deckBrowser, "_render_data", None) is data:  # (not one that came too late)
        facts.counted(aqt.mw.col, read and read["tops"])


def _left(new: str, old: str) -> None:
    if old == "deckBrowser" != new:
        import aqt

        aqt.mw.deckBrowser.cancel_rwkv_count_refresh()  # (Anki draws a list still being counted over the next screen)


def _patch() -> None:
    import aqt.deckbrowser as module

    screen = module.DeckBrowser

    @patch.around(screen, "show")
    def show(plain: Any, self: Any) -> None:
        _arriving[0] = True
        try:
            plain(self)
        finally:
            _arriving[0] = False

    @patch.around(screen, "_renderPage")
    def render(plain: Any, self: Any, reuse: bool = False) -> None:
        if reuse:  # a deck folded or unfolded: no page asked where it stands, it stays there
            if inplace.may_stay(LIST) and inplace.stays(lambda: self._DeckBrowser__renderPage(None)):
                return
        else:
            facts.folds = {}
            if _arriving[0] and self.mw.state == "deckBrowser":
                _arriving[0] = False
                _at_once(self)
        plain(self, reuse)

    @patch.around(screen, "_DeckBrowser__renderPage")
    def draw(plain: Any, self: Any, offset: Any) -> None:
        inplace.starts()
        plain(self, offset)

    @patch.around(screen, "_collapse")
    def collapse(plain: Any, self: Any, did: Any) -> None:
        plain(self, did)
        node = self.mw.col.decks.find_deck_in_tree(self._render_data.tree, did)
        if node:
            facts.folds[node.deck_id] = node.collapsed

    @patch.around(screen, "_render_rwkv_deck_counts")
    def counts_written(plain: Any, self: Any) -> None:
        if inplace.on_screen(LIST):
            inplace.view.shown.stale = True  # type: ignore[union-attr]
        plain(self)
        deckfind.counted(self)

    @patch.around(module, "set_current_deck")
    def set_current_deck(plain: Any, *, deck_id: Any, **more: Any) -> Any:
        """The deck is read right after it was set, not on the main thread when its page is to be shown."""
        op = plain(deck_id=deck_id, **more)
        own = getattr(op, "_op", None)

        def both(col: Any) -> Any:
            result = own(col)
            deck = col.decks.get(deck_id, default=False)
            deckread.describe(col, deck)
            facts.picked = (deck, time.monotonic())
            return result

        if own is not None and enabled():
            op._op = both
        return op

    deckread.alongside(
        module,
        "get_data",
        read=lambda col: {"tops": deckread.tops(col), "heat": heatmap.of_all(col)},
        wanted=lambda _data: True,
        before=_keep_folds,
        after=_counted,
        least=lambda col: {"heat": heatmap.of_all(col)},
    )


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    gui_hooks.state_will_change.append(_left)
    after_backend("the deck list at once", _patch)
