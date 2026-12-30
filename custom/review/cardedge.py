"""The card's own colour behind its page (`card_edge`, on), so no light line shows over the answer bar under a dark
card.

At Kioku's 85% size the card's page comes out a fraction of a point shorter than its view, and the rest of the view
shows the colour Anki gave it, the theme's canvas: a light row one point high right over the bar, across the whole
width, with a dark card and Anki's theme Light. So the page says what colour its card is once Anki has drawn it
(web/review/cardedge.js, as the last step in Anki's own queue, and only when it is another colour), and the view takes
that colour.

The deck list and the decks' pages are drawn in the same view and get their own colour behind them: pulled past its end,
a page shows the view there.

The bars' corners, the strip behind the status bar and what fades out under a capsule take the card's colour from here.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from ..config import on, save, value
from ..core import assets, guard, pages
from ..core.state import is_night
from . import cardpage

logger = logging.getLogger(__name__)

KEY = "card_edge"
_s: dict[str, Any] = {"set": None}  # the card's colour the view has now (r, g, b); the clock's strip and fade read it


def active() -> bool:
    return on(KEY)


def parse(text: str) -> tuple[int, int, int] | None:
    """'rgb(44, 44, 44)' or 'rgba(44, 44, 44, 1)' → (44, 44, 44). A colour that is partly see-through is left alone: the
    view's colour shows through it anyway."""
    m = re.match(r"rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)(?:[,\s/]+([\d.]+))?\s*\)", text.strip())
    if not m or (m[4] is not None and float(m[4]) < 1):
        return None
    r, g, b = (min(255, int(m[i])) for i in (1, 2, 3))
    return r, g, b


def _page_content(content: Any, _context: Any) -> None:
    if active():
        content.body += assets.script("review/cardedge.js")


def _said(text: str, context: Any) -> None:
    from ..bars import pagecolour

    rgb = parse(text)
    if rgb is not None:
        if active():
            set_view(context.web, rgb)
        pagecolour.card_colour(rgb)


@guard.safe(None)
def set_view(web: Any, rgb: tuple[int, int, int]) -> None:
    from aqt.qt import QColor

    from ..bars import strip
    from . import roomy

    if _s["set"] == rgb:
        return
    web.page().setBackgroundColor(QColor(*rgb))
    _s["set"] = rgb
    if roomy.strip_colour() is not None:
        strip.refresh_window()


# --- the last card's colour, for the next review's page until its first card is in ----------------------------------


def _was() -> list[Any]:
    """[light, dark]"""
    was = value("card_was")
    return [*was] if isinstance(was, list) and len(was) == 2 else [None, None]


def last_colour() -> str:
    """The last card's in this theme ("": not known)."""
    rgb = _was()[is_night()]
    return f"rgb({', '.join(map(str, rgb))})" if rgb else ""


@guard.safe(None)
def _keep_colour() -> None:
    """At the end of a review, and only when it is another one; saved a moment later, not while the deck list comes."""
    was = _was()
    if _s["set"] is not None and was[is_night()] != [*_s["set"]]:
        was[is_night()] = [*_s["set"]]
        from aqt.qt import QTimer

        QTimer.singleShot(1500, guard.safe(None)(lambda: save({"card_was": was})))


# --- leaving a review, a deck's page, another theme -----------------------------------------------------------------


@guard.safe(None)
def page_view() -> None:
    """The deck list's and deck pages' colour behind the page as well."""
    import aqt
    from aqt.qt import QColor

    from ..bars.pagecolour import hex_of as QColorOf
    from ..decks import deckskin

    web = getattr(aqt.mw, "web", None)
    if web is not None:
        web.page().setBackgroundColor(QColor(QColorOf(deckskin.page_colour())))


def _deck_page(_content: Any, _context: Any) -> None:
    page_view()


@guard.safe(None)
def _left(deck_page: bool) -> None:
    """The view in a deck page's colour, or the theme's again; the next card says its own."""
    import aqt
    from aqt import colors
    from aqt.theme import theme_manager

    if deck_page:  # it comes in the card's place, with a page of its own: nothing to forget
        page_view()
    was, _s["set"] = _s["set"], None
    if was is not None and not deck_page:
        aqt.mw.web.page().setBackgroundColor(theme_manager.qcolor(colors.CANVAS))
        aqt.mw.web.eval("window.kcCardBg = '';")


def _state_changed(new: str, old: str) -> None:
    if old == "review" and new != "review":
        _keep_colour()
        _left(new in ("deckBrowser", "overview"))


@guard.safe(None)
def _theme_changed() -> None:
    """Anki has given the view its canvas again: the card is asked once more, a deck's page gets its colour back after
    the view's own answer to the theme."""
    import aqt

    _s["set"] = None
    if active():
        cardpage.tell("window.kcCardLook && kcCardLook();")
    if getattr(aqt.mw, "state", "") in ("deckBrowser", "overview"):
        aqt.mw.progress.single_shot(0, page_view, False)


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "Reviewer")
    pages.dress(_deck_page, "DeckBrowser", "Overview")
    pages.listen("kc-cardbg", _said, "Reviewer")
    gui_hooks.state_did_change.append(_state_changed)
    gui_hooks.theme_did_change.append(_theme_changed)
