"""The finished deck's page offers the next one (`next_deck`; Phone › Decks).

"Next: Cardiology", with what is due there, over the page's links: one tap opens that deck and its first card, as Study
Now does on the deck's own page, so RWKV scores it exactly as ever. A controller's select button takes it too.

Next goes by the deck list, whose counts are at hand (deckfacts.look_at_counts): first the decks beside the finished
one, from there to the end and then from the start; then on down the list from their parent, and from its top (`choose`
says it exactly). Only where the list hasn't been drawn since a start or a sync are the decks counted for it, in the
background and without RWKV (`_count`). If a count was old and the deck turns out to be done, its own finished page
offers the one after it: a deck that was finished isn't offered again until the list has been counted anew.
"""

from __future__ import annotations

import html
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import assets, guard, pages, patch
from .deckfacts import facts, look_at_counts

logger = logging.getLogger(__name__)

SHOWN = [0]  # the deck that the page on the screen offers; 0: none


@dataclass
class Next:
    did: int
    name: str
    counts: list[int] | None  # new, learning, due; None: they aren't known yet


# --- which one ----------------------------------------------------------------------------------------------


def _path(node: Any, did: int) -> list[Any]:
    """From the tree's root down to this deck, both of them in it."""
    if node.deck_id == did:
        return [node]
    for child in node.children:
        if below := _path(child, did):
            return [node, *below]
    return []


def _all(node: Any) -> Iterator[Any]:
    yield node
    for child in node.children:
        yield from _all(child)


def _in_turn(tree: Any, did: int) -> Iterator[Any]:
    """The decks in the order they are to be tried. The finished one's parents come last of all: what is due in them is
    due in the decks beside it, which come first, or it is their own few cards."""
    path = _path(tree, did)
    if len(path) < 2:  # (it isn't in the list: Default, with nothing in it)
        yield from tree.children
        return
    # those beside it, from it on and then from the first; then those beside its parent; ...
    for parent, child in zip(reversed(path[:-1]), reversed(path[1:])):
        beside = list(parent.children)
        at = next(i for i, node in enumerate(beside) if node.deck_id == child.deck_id)
        yield from beside[at + 1 :] + beside[:at]
    yield from reversed(path[1:-1])


def choose(tree: Any, did: int, counts: dict[int, list[int]], filtered: bool = False) -> Any:
    """The deck to go on with after `did`; None: there is nothing due. A filtered deck only if nothing else is."""

    zero = [0, 0, 0]

    def lent(node: Any) -> list[int]:
        """What is due in this deck by way of filtered ones."""
        if node.filtered:
            return counts.get(node.deck_id, zero)
        return [sum(column) for column in zip(zero, *map(lent, node.children))]

    def own(node: Any) -> list[int]:
        due = counts.get(node.deck_id, zero)
        return due if filtered else [max(0, a - b) for a, b in zip(due, lent(node))]

    for node in _in_turn(tree, did):
        if not any(own(node)):
            continue
        # a deck whose cards are all in one deck in it is only the way there
        while len(due := [child for child in node.children if any(own(child))]) == 1 and own(due[0]) == own(node):
            node = due[0]
        return node
    return None if filtered else choose(tree, did, counts, True)


def _after(tree: Any, did: int, counts: dict[int, list[int]], sure: bool) -> Next | None:
    import aqt

    node = choose(tree, did, counts)
    if node is None:
        return None
    waits = getattr(aqt.mw.deckBrowser, "_rwkv_pending_deck_ids", ())
    known = sure and node.deck_id not in waits
    return Next(int(node.deck_id), str(node.name), counts[node.deck_id] if known else None)


# --- the button -----------------------------------------------------------------------------------------------


def words(counts: list[int] | None) -> str:
    """ "12 new · 3 learning · 148 due", as a held deck's card has it (deckmenu.py)."""
    named = zip(counts or [], ("new", "learning", "due"))
    return " · ".join(f"{n} {word}" for n, word in named if n)


def button_js(following: Next) -> str:
    under = words(following.counts)
    text = f"<b>Next: {html.escape(following.name)}</b>" + (f"<span>{under}</span>" if under else "")
    said = f"Next deck, {following.name}" + (f", {under.replace(' · ', ', ')}" if under else "")
    return assets.load("decks/nextdeck.js", TEXT=text, SAID=said, DID=following.did)


def css() -> str:
    return assets.load("decks/nextdeck.css")


@guard.safe("")
def for_page() -> str:
    """What puts the button on the finished deck's page, which is on its way; "": nothing, or not yet."""
    import aqt

    SHOWN[0] = 0
    if not on("next_deck"):
        return ""
    did = int(aqt.mw.col.decks.get_current_id())
    facts.finished.add(did)
    known = look_at_counts(aqt.mw.deckBrowser)
    if known is None:
        _count(did)
        return ""
    return _offer(_after(known[0], did, known[1], True))


def _offer(following: Next | None) -> str:
    SHOWN[0] = following.did if following is not None else 0
    return button_js(following) if following is not None else ""


def _count(did: int) -> None:
    """The decks counted by Anki in the background: enough to know where there is something, not how many reviews RWKV
    would have there."""
    import aqt
    from aqt.operations import QueryOp

    mw = aqt.mw

    @guard.safe(None)
    def got(tree: Any) -> None:
        if mw.state != "overview" or SHOWN[0] or int(mw.col.decks.get_current_id()) != did:
            return
        counts = {
            int(node.deck_id): [node.new_count, node.learn_count, node.review_count]
            for top in tree.children
            for node in _all(top)
        }
        for node in (node for one in facts.finished if (path := _path(tree, one)) for node in path[-1:]):
            counts[node.deck_id] = [0, 0, 0]
        if js := _offer(_after(tree, did, counts, False)):
            mw.web.eval(f"if (/\\/congrats$/.test(location.pathname)) {{ {js} }}")

    QueryOp(parent=mw, op=lambda col: col.sched.deck_due_tree(), success=got).run_in_background()


# --- taken ---------------------------------------------------------------------------------------------------


def go(did: int) -> None:
    """That deck and its first card."""
    import aqt

    from ..system import lastdeck

    mw = aqt.mw
    if mw.state != "overview" or not mw.col.decks.name_if_exists(did):
        return
    SHOWN[0] = 0
    logger.info("on to the next deck")
    lastdeck.on_to_cards()
    mw.deckBrowser.set_current_deck(did)


def _tapped(did: str, _context: Any) -> None:
    go(int(did))


def _gone(*_args: Any) -> None:
    SHOWN[0] = 0


def _patch_pad() -> None:
    from kioku import gamepad

    @patch.around(gamepad.Actions, "run")
    def run(plain: Any, self: Any, action: str) -> None:
        if action == "select" and SHOWN[0] and _on_top():
            go(SHOWN[0])
        else:
            plain(self, action)


def _on_top() -> bool:
    """The finished deck's page is what the controller acts on: no window or menu over it."""
    import aqt
    from aqt.qt import QApplication

    from kioku import gamepad

    from ..ui import nativeprompt

    return (
        aqt.mw.state == "overview"
        and gamepad._target_window() is aqt.mw
        and QApplication.activePopupWidget() is None
        and not nativeprompt.up()
    )


def install() -> None:
    from aqt import gui_hooks

    from . import inplace

    pages.listen("kcnext", _tapped)
    gui_hooks.state_will_change.append(_gone)
    inplace.when_loaded.append(_gone)
    _patch_pad()
