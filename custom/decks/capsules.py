"""The row of small capsule buttons at the end of the deck list and the finished deck's page, and under Study Now on a
deck's page.

They are the links of Anki's bottom bar, which has no buttons in view when an add-on hides them and is then closed
(topbar.py): Create Deck, Import File, Get Shared Decks; Options, Custom Study and the rest. On a deck's page they stand
over the heat map and what add-ons put there (underdeck.py), in view without scrolling; on the other two under
everything else. pagelook.py and congrats.py ask for them.
"""

from __future__ import annotations

import html
import logging
from typing import Any

from ..core import assets
from ..core.state import anki_text

logger = logging.getLogger(__name__)


def wanted(screen: str) -> bool:
    """Whether Anki's bottom bar for this screen ("deck list", "overview") has nothing in view."""
    try:
        from ..bars.deckbar import _empty_bars

        return screen in _empty_bars()
    except Exception:
        return False


def for_list() -> list[tuple[str, str]]:
    return [
        ("create", anki_text("decks_create_deck", "Create Deck")),
        ("import", anki_text("decks_import_file", "Import File")),
        ("shared", anki_text("decks_get_shared", "Get Shared Decks")),
    ]


def for_deck(overview: Any) -> list[tuple[str, str]]:
    """The links as Anki makes them for this deck: Unbury when cards are buried, no Description for a filtered deck.
    This list if Anki's can't be had."""
    try:
        return [(str(cmd), str(label)) for _key, cmd, label in overview._make_bottom_links()]
    except Exception:
        logger.debug("the overview's links", exc_info=True)
    try:
        filtered = bool(overview.mw.col.decks.current().get("dyn"))
    except Exception:
        filtered = False
    if filtered:
        rows = [("refresh", anki_text("actions_rebuild", "Rebuild")), ("empty", anki_text("actions_empty", "Empty"))]
    else:
        rows = [("studymore", anki_text("actions_custom_study", "Custom Study"))]
    return [
        ("opts", anki_text("actions_options", "Options")),
        *rows,
        ("description", anki_text("scheduling_description", "Description")),
    ]


def row(links: list[tuple[str, str]]) -> str:
    """The row as it stands in a page."""
    from . import inplace

    if inplace.bare():  # (what comes above them isn't known yet: they come with it)
        links = []
    buttons = (f'<a href="#" data-kc="{html.escape(cmd)}">{html.escape(label)}</a>' for cmd, label in links)
    return f'<div class="kc-actions kc-small">{"".join(buttons)}</div>'


def style() -> str:
    return assets.load("decks/capsules.css")


def script() -> str:
    return assets.load("decks/capsules.js")


def late(links: list[tuple[str, str]]) -> str:
    """The script that puts the row into a page that is already there."""
    return script() + "\n" + assets.load("decks/capsules_late.js", ROW=row(links))
