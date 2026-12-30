"""Touches that answer, cards that come in moving, the edge of a scrolled page (Phone › Appearance and Cards).

Each is a class on the root of the main pages and the bars (web/bars/motion.css and motion.js), so a switch needs no
new page:

- `press_shrink`: buttons and the top bar's links shrink a little while a finger is on them, as iOS's do.
- `card_fade` and `card_anim`: a new card fades in, turns up as the back of a card (Flip) or comes in from the right
  (Slide); on the answer side only what is under the answer line moves, so the question doesn't blink. It begins in
  the step that puts the card in, before anything of it is drawn, with the card partly there from the first frame.
- `scroll_shadow`: while a page is scrolled down, a faint shadow under Classic's flat bar; under a capsule the page
  fades out into its own colour, unless it runs on behind the capsule (floating.py).

Between screens: pagemoves.py. Dark Mode and windows: covers.py. All of it follows iOS's Reduce Motion.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from ..config import on, value
from ..core import assets, guard, pages
from . import barstyle

logger = logging.getLogger(__name__)

ANIMATIONS = {"fade": "Fade", "flip": "Flip", "slide": "Slide"}  # card_anim
MAIN = ("DeckBrowser", "Overview", "Reviewer")
BARS = ("TopToolbar", "ReviewerBottomBar", "DeckBrowserBottomBar", "OverviewBottomBar", "BottomToolbar")


def _config() -> dict[str, Any]:
    return {
        "press": on("press_shrink"),
        "fade": on("card_fade"),
        "shadow": on("scroll_shadow"),
        "float": barstyle.capsule(),
        "anim": str(value("card_anim") or "fade"),
    }


def _page_content(content: Any, context: Any) -> None:
    if not on("enabled"):
        return
    name = type(context).__name__
    content.head += f'<style id="kc-motion-style">{assets.load("bars/motion.css")}</style>'
    if name == "Reviewer":
        content.head += f'<style id="kc-ankihub-link">{ankihub_css()}</style>'
    if name in MAIN:
        content.body += assets.script("bars/motion.js", CONFIG=_config())
    else:
        content.body += assets.script("bars/motion_bar.js", CONFIG=_config())


@guard.safe(None)
def apply() -> None:
    """A switch was flipped: the pages shown now follow at once."""
    import aqt

    for name in ("web", "toolbarWeb", "bottomWeb"):
        view = getattr(aqt.mw, name, None)
        if view is not None:
            try:
                view.eval(f"window.kcMotion && window.kcMotion({json.dumps(_config())});")
            except Exception:
                logger.exception("motion: %s", name)


# --- AnkiHub's link on a card (`hide_ankihub_link`) ----------------------------------------------------

# AnkiHub puts its button into the note types' templates, again at each of its syncs: left out of the page, the
# templates stay
ANKIHUB_CSS = '.ankihub-view-note, a[href*="ankihub.net/decks/notes/"] { display: none !important; }'


def ankihub_css() -> str:
    return ANKIHUB_CSS if on("hide_ankihub_link") else ""


@guard.safe(None)
def apply_ankihub() -> None:
    """The switch was flipped with a card on screen."""
    import aqt

    if aqt.mw is not None and aqt.mw.state == "review":
        aqt.mw.web.eval(
            "(function(){var s=document.getElementById('kc-ankihub-link');"
            f"if(s)s.textContent={json.dumps(ankihub_css())};}})()"
        )


def install() -> None:
    pages.dress(_page_content, *MAIN, *BARS)
