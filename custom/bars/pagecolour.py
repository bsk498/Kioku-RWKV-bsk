"""The main page's colour, given to the bars that float on it (Bar Style › Capsule).

The top bar, the page and the answer bar are three web views, one above the other. A capsule's own page is painted in
the main page's colour (the deck list's, a deck page's, the card's background in a review), so the capsule seems to
float on it. The colour is known before a screen is drawn (`expect`) and read from the page once it has (`refresh`); a
card's comes with cardedge's own message (`card_colour`).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, pages
from ..core.state import is_night, reviewing
from . import barstyle

logger = logging.getLogger(__name__)

LOOK_MS = 350  # after a change of screen or theme: the page has been drawn

# a page's colour: its body's, else its root's (Anki paints one or the other)
COLOUR_JS = """(function(){function c(e){if(!e)return '';var v=getComputedStyle(e).backgroundColor;
return (!v||v==='transparent'||/rgba\\([^)]*,\\s*0\\)$/.test(v))?'':v;}
return c(document.body)||c(document.documentElement)||'';})()"""
_COLOUR = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([0-9., ]+\))$")


@dataclass
class _Page:
    colour: str = ""  # the main page's, as last seen
    told: str | None = None  # what the bars have
    cards: dict[bool, str] = field(default_factory=dict)  # the last card's, light and dark
    right: set[tuple] = field(default_factory=set)  # where the page had the colour it was thought to have (_place)


page = _Page()


def clean(colour: Any) -> str:
    """A colour as a page may say it, else ""."""
    text = str(colour or "").strip()
    return text if _COLOUR.match(text) else ""


def hex_of(text: str) -> str:
    """ "rgb(1, 2, 3)" or a hex colour as #rrggbb; "" for anything else."""
    from ..review import cardedge

    if len(text) == 7 and text[0] == "#":
        return text
    rgb = cardedge.parse(text or "")
    return barstyle.hex_rgb(*rgb) if rgb else ""


def _canvas() -> str:
    """Anki's own colour for a page."""
    from aqt import colors
    from aqt.theme import theme_manager

    c = theme_manager.qcolor(colors.CANVAS)
    return f"rgb({c.red()}, {c.green()}, {c.blue()})"


def as_hex() -> str:
    """The page's colour as last seen, else Anki's own."""
    return hex_of(page.colour) or hex_of(_canvas())


# --- known before the page is there -----------------------------------------------------------


def expect(card: bool) -> None:
    """The screen or the theme is about to change: the colour the page will have, at once (the look at the page
    itself, or the card's own message, puts right what this gets wrong)."""
    set_page(_expected(card))


def _expected(card: bool) -> str:
    from ..decks import deckskin

    if card:
        return page.cards.get(is_night()) or _canvas()
    return deckskin.page_colour()


@guard.safe(None)
def theme_turned(*_args: Any) -> None:
    if barstyle.capsule():
        expect(reviewing())


@guard.safe(None)
def turning(*_args: Any) -> None:
    """The theme is changing: no script of its own, the one each bar gets for the theme has the colour
    (barpages.look_js)."""
    if barstyle.capsule():
        set_page(_expected(reviewing()), ())


def card_colour(rgb: Any) -> None:
    """A card's background, when it is another one than the last card's (cardedge hears it from the card's page): each
    note type can have its own."""
    try:
        r, g, b = (int(v) for v in rgb[:3])
    except Exception:
        return
    colour = page.cards[is_night()] = f"rgb({r}, {g}, {b})"
    set_page(colour)


# --- the bars ---------------------------------------------------------------------------------

BARS = ("toolbarWeb", "bottomWeb")


def set_page(colour: str, bars: tuple[str, ...] = BARS) -> None:
    """The page about to be shown has this colour: the bars have it before the page is on screen."""
    from ..review import firstcard

    colour = clean(colour)
    if not colour or colour == page.colour or not barstyle.capsule():
        return
    page.colour = colour
    if firstcard.coming():
        # A review opens: with its pages, as the answer bar does (that bar's new page has the colour). At the tap it
        # would draw the whole window twice before they can load, around a deck page still on screen
        firstcard.once_there(lambda: _tell(bars[:1]))
    else:
        _tell(bars)


def _tell(bars: tuple[str, ...] = BARS) -> None:
    import aqt

    from . import barpages, deckbar, strip

    mw = aqt.mw
    if mw is None or not barstyle.capsule():
        return
    page.told = page.colour
    for name in bars:
        bar = getattr(mw, name, None)
        if bar is None or deckbar.held_closed(bar):  # (a closed bar's page is not shown again)
            continue
        try:
            bar.eval(f"document.documentElement.style.setProperty('--kc-corner-page','{page.colour}');")
        except Exception:
            logger.exception("the page's colour: %s", name)
        # and what is behind the bar's page: at Kioku's 85% that page ends a point short of its view, and the last
        # screen's colour would stay there as a line under the top bar
        barpages.paint_view(bar)
    strip.refresh_window()  # (the strip behind the status bar goes with the page)


# --- the page itself, once it is drawn ----------------------------------------------------------


def _place() -> tuple[str, bool, str]:
    import aqt

    return getattr(aqt.mw, "state", ""), is_night(), page.colour


def _known() -> bool:
    """No need to ask the page: a card's says its colour itself (cardedge), and the deck list and a deck's page have
    had this one before (they are asked again when it is another one)."""
    from ..review import cardedge

    place = _place()
    if page.colour != page.told:
        return False
    return cardedge.active() if place[0] == "review" else place in page.right


@guard.safe(None)
def refresh(*_args: Any) -> None:
    """After a change of screen, theme or bar style."""
    import aqt

    if aqt.mw is None:
        return
    if barstyle.capsule():
        aqt.mw.progress.single_shot(LOOK_MS, _ask, False)
    else:
        page.told = None  # (a card may turn another colour meanwhile: with capsules again the page is asked)


def _ask() -> None:
    import aqt

    ask = getattr(getattr(aqt.mw, "web", None), "evalWithCallback", None)
    if ask is None or not barstyle.capsule() or _known():
        return
    asked = _place()

    def got(value: Any) -> None:
        colour = clean(value)
        if not colour:
            return
        if colour == page.colour == page.told:
            if asked == _place():
                page.right.add(asked)
            return
        page.colour = colour
        _tell()

    try:
        ask(COLOUR_JS, got)
    except Exception:
        logger.exception("the page's colour")


def _page_content(web_content: Any, context: Any) -> None:
    if not on("enabled"):
        return
    review = type(context).__name__ == "Reviewer"
    if barstyle.capsule():
        expect(review)
    if review:  # (the type-in answer's field, rounded as iOS's fields)
        web_content.head += '<style id="kc-corners-style">#typeans { border-radius: 10px !important; }</style>'


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "DeckBrowser", "Overview", "Reviewer")
    gui_hooks.state_did_change.append(refresh)
    gui_hooks.theme_did_change.append(turning)
    gui_hooks.theme_did_change.append(refresh)
