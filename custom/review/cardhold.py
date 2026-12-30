"""Hold a card in review for Edit, Bury and Suspend (`card_hold`; Phone › Cards).

A finger held on the card for half a second opens a short menu there. iOS's own text selection starts with the same
hold, so it gives way: Select Text, in the menu, turns it back on for that card."""

from __future__ import annotations

import json
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from . import cardpage


@guard.safe(None)
def _menu() -> None:
    import aqt
    from aqt.qt import QCursor
    from aqt.utils import tr

    from ..input import haptics
    from ..ui import menus

    mw = aqt.mw
    reviewer = mw.reviewer
    if (
        not on("card_hold")
        or mw.state != "review"
        or reviewer.card is None
        or reviewer.state not in ("question", "answer")
    ):  # (graded or buried: the next card is on its way)
        return
    haptics.impact(haptics.MEDIUM, "flip_tick")
    held = reviewer.card.id

    def same(action: Any) -> Any:
        """Only while the held card is still the one on screen."""
        return lambda: action() if reviewer.card is not None and reviewer.card.id == held else None

    rows: list[Any] = [
        (tr.editing_edit_current(), same(mw.onEditCurrent)),
        (tr.studying_bury_card(), same(reviewer.bury_current_card)),
        (tr.actions_suspend_card(), same(reviewer.suspend_current_card)),
        None,
        (tr.actions_card_info(), same(reviewer.on_card_info)),
        ("Select Text", lambda: mw.web.eval("window.kcHoldText && kcHoldText();")),
    ]
    menus.show(mw, rows, QCursor.pos())


def _held(what: str, _context: Any) -> None:
    if what == "menu":
        _menu()


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.head += assets.style("review/cardhold.css")
        content.body += assets.script("review/cardhold.js", ON=on("card_hold"))


@guard.safe(None)
def apply() -> None:
    cardpage.tell(f"window.kcHold && kcHold({json.dumps(on('card_hold'))});")


def install() -> None:
    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-hold", _held)
