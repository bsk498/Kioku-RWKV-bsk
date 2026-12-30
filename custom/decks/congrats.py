"""The page of a deck with nothing left today, in the kit's look ("Congratulations! You have finished this deck for
now.").

Anki loads it by its address, so it isn't made by stdHtml and nothing that dresses pages (core/pages.py) sees it: a
page loaded that way gets Anki's theme, and in the main window with a deck's page showing it is this one. It gets a
deck page's background, inset, type and accent, the news in the middle under a mark as iOS shows an empty screen, and
the deck page's capsules at its end when Anki's bottom bar is closed.
"""

from __future__ import annotations

import logging
from typing import Any

from ..bars import accent
from ..config import on
from ..core import assets, guard, pages
from . import capsules, deckskin, pagelook

logger = logging.getLogger(__name__)


def look(links: list[tuple[str, str]] | None) -> str:
    """The page's look, and the capsules (None: Anki's own bar has the links)."""
    from ..bars import tabbar

    css = [
        assets.load("decks/colours.css"),
        assets.load("decks/congrats.css", FONT=pagelook.FONT),
        deckskin.glow_css(),
    ]
    if links is not None:
        css.append(capsules.style())
    return f"""
if (/\\/congrats$/.test(location.pathname) && !document.getElementById("kc-congrats")) {{
  (function () {{
    var style = document.createElement("style");
    style.id = "kc-congrats";
    style.textContent = {assets.as_js(accent.paint(chr(10).join(css)))};
    document.head.appendChild(style);
  }})();
  {capsules.late(links) if links is not None else ""}
  {tabbar.congrats_js()}
}}
"""


@guard.safe(None)
def _styled(web: Any) -> None:
    if not pagelook.active():
        return
    import aqt

    mw = aqt.mw
    if mw is None or web is not getattr(mw, "web", None) or getattr(mw, "state", None) != "overview":
        return
    web.eval(look(capsules.for_deck(mw.overview) if capsules.wanted("overview") else None))


def _made(_content: Any, context: Any) -> None:
    """A page that Anki makes goes into the main window: its styling for pages loaded by their address is off again.

    This page turns it on (load_sveltekit_page) and nothing of Anki's turns it off, so after the first finished deck
    every later page there would have it too: a script and a style pass more at each load, add-ons'
    webview_did_inject_style_into_page called, and Study Now in Helvetica, by Anki's rule for a button's font. Pages
    made by Anki carry that styling already."""
    web = getattr(context, "web", None)
    if web is None or not getattr(web, "_uses_dynamic_styling", False) or not on("enabled"):
        return
    import aqt

    if web is getattr(aqt.mw, "web", None):
        web._uses_dynamic_styling = False


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_made)
    styled = getattr(gui_hooks, "webview_did_inject_style_into_page", None)
    if styled is not None:  # (without it the page keeps Anki's look)
        styled.append(_styled)
