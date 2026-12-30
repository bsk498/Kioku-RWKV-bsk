"""The card's page, for the features that add to it: a script for it while it shows a card, a style in it changed at
once, and what its touch scripts share (web/review/cardpage.js).

The main view shows the deck list and the decks' pages too, so a setting changed there is no news for the page: the next
review's page is made with it.
"""

from __future__ import annotations

import json
from typing import Any

from ..config import on
from ..core import assets, pages
from ..core.state import reviewing


def tell(script: str) -> None:
    """script() in the card's page, if a review is on the screen."""
    import aqt

    web = getattr(getattr(aqt.mw, "reviewer", None), "web", None)
    if web is not None and reviewing():
        web.eval(script)


def restyle(name: str, css: str) -> None:
    """The kit's style of this id in the card's page is this now."""
    tell(
        f"(function(id,css){{var s=document.getElementById(id);if(!s){{s=document.createElement('style');s.id=id;"
        f"document.head.appendChild(s);}}s.textContent=css;}})({json.dumps(name)},{json.dumps(css)});"
    )


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.body += assets.script("review/cardpage.js")


def install() -> None:
    pages.dress(_page_content, "Reviewer")
