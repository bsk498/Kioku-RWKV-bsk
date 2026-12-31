"""Hold a card in review for its flags, Mark, Edit, Bury and Suspend (`card_hold`; Phone › Cards).

A finger held on the card for half a second opens a short menu there. On top are Anki's flags in one row, with the
names it has for them; the card's own is marked, and a tap on it takes it off. All rows run the reviewer's functions, as
Anki's shortcuts do. iOS's own text selection starts with the same hold, so it gives way: Select Text, in the menu,
turns it back on for that card."""

from __future__ import annotations

import functools
import json
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from ..core.state import is_night
from . import cardpage


@guard.safe(None)
def _flags(reviewer: Any, same: Callable[[Any], Any]) -> Any:
    from aqt.utils import tr

    from ..ui.menupalette import Choice, Palette

    now, night = reviewer.card.user_flag(), is_night()
    choices = [
        Choice(
            flag.label,
            "flag",
            flag.icon.current_color(night),
            flag.index == now,
            same(functools.partial(reviewer.set_flag_on_current_card, flag.index)),
        )
        for flag in reviewer.mw.flags.all()
    ]
    return Palette(tr.studying_flag_card(), choices)


@guard.safe(None)
def _menu() -> None:
    import aqt
    from anki.tags import MARKED_TAG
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

    marked = reviewer.card.note().has_tag(MARKED_TAG)
    rows: list[Any] = [
        _flags(reviewer, same),
        ("Unmark Note" if marked else tr.studying_mark_note(), same(reviewer.toggle_mark_on_current_note)),
        None,
        ("Edit Note", same(mw.onEditCurrent)),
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
