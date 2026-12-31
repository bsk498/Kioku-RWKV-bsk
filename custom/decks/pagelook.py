"""The deck list and a deck's page as iOS lists (`ios_pages`; Phone › General › Look › iOS Look for Decks and Overview).

The same pages, links and counts, by Anki's own markup and handlers, in the kit's look; nothing is removed.

- The deck list (web/decks/decklist.css and .js) is one inset, grouped card: rows of 50 px with hairlines, a tap
  anywhere on one opens its deck, a chevron turns down when a deck is open and answers as far as the card's edge, a long
  name has two lines (longnames.js), ⋯ at the end of every row has the deck's options, which a hold opens too
  (hold.js). Beside its title are Search Decks and Due Only (`deck_search`,
  deckfind.py), and over it the counts of today in one card (`today_card`, today.js); pulled down it syncs
  (`pull_sync`, pull.js). Come back to, it is where it was (keepplace.py).
- A deck's page (deckpage.css and .js): its name as a large title under its parents', the counts beside each other in
  one card, Study Now as wide as that, and the rest under it in an order of its own (underdeck.py).
- Both have the links of Anki's bottom bar when that is closed (capsules.py), the list at its end, and the background,
  spacing and covers of deckskin.py.
- Every page of Anki's that isn't a card or the editor (these two, the top bar, the bottom bars) is in the system font.
  Anki asks for Qt's by name, which on iOS is ".AppleSystemUIFont"; WebKit takes no name that starts with a dot, and
  would show Helvetica.

Only style and a few lines of script that run as a page opens: no Python while it is on the screen.
"""

from __future__ import annotations

import logging
import sys
from functools import lru_cache
from typing import Any

from ..bars import accent
from ..config import on
from ..core import assets, pages
from . import capsules, deckfind, deckskin, keepplace, tablename, underdeck

logger = logging.getLogger(__name__)

FONT = '-apple-system, system-ui, "SF Pro Text", "Helvetica Neue", sans-serif'
# (cards and the editor keep their own)
FONT_PAGES = (
    "DeckBrowser",
    "Overview",
    "TopToolbar",
    "BottomToolbar",
    "DeckBrowserBottomBar",
    "OverviewBottomBar",
    "ReviewerBottomBar",
)

_SVG = "data:image/svg+xml,%3Csvg fill='GREY' xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E"
CHEVRON = _SVG + (
    "%3Cpath d='M9 5l7 7-7 7' fill='none' stroke='GREY' stroke-width='2.6' stroke-linecap='round' "
    "stroke-linejoin='round'/%3E%3C/svg%3E"
)
ELLIPSIS = _SVG + (
    "%3Ccircle cx='12' cy='12' r='10' fill='none' stroke='GREY' stroke-width='1.6'/%3E%3Ccircle cx='7.5' cy='12' "
    "r='1.5'/%3E%3Ccircle cx='12' cy='12' r='1.5'/%3E%3Ccircle cx='16.5' cy='12' r='1.5'/%3E%3C/svg%3E"
)

JQUERY_UI = "js/vendor/jquery-ui.min.js"
# (at the body's start, where Anki's scripts come: in the head it would run before jQuery is there)
NO_DRAGGING = (
    "<script>window.jQuery&&['draggable','droppable'].forEach(function(n){"
    "jQuery.fn[n]=jQuery.fn[n]||function(){return this;};});</script>"
)


# The Today card's place, there with the list's first frame: today.js puts the figures in once the rows are read
TODAY = (
    '<div id="kc-today">'
    + "".join(
        f'<div class="kc-tile {name}"><b>&nbsp;</b><span>{words}</span></div>'
        for name, words in (("kc-due", "Due"), ("kc-learn", "Learning"), ("kc-new", "New"))
    )
    + "</div>"
)


def active() -> bool:
    return on("ios_pages")


# --- the deck list ------------------------------------------------------------------------------------------


def _greys() -> tuple[tuple[str, str], tuple[str, str]]:
    """For light and for dark, (the subtle one, the faint one): Anki's, or what reads on deeper cards."""
    from . import deckskin

    try:
        from aqt import colors

        subtle, faint = colors.FG_SUBTLE, colors.FG_FAINT
        theirs = (subtle["light"], faint["light"]), (subtle["dark"], faint["dark"])
    except Exception:
        logger.info("Anki's greys", exc_info=True)
        theirs = ("#737373", "#afafaf"), ("#858585", "#545454")
    light, dark = (
        (inks.get("fg-subtle", grey[0]), inks.get("fg-faint", grey[1]))
        for inks, grey in zip((deckskin.inks(False), deckskin.inks(True)), theirs)
    )
    return light, dark


@lru_cache(maxsize=4)
def _icons(light: tuple[str, str], dark: tuple[str, str]) -> str:
    """The rows' chevron and ⋯ as pictures of their colours: a mask over a grey box, two to a row, is drawn apart and
    cut out for each."""

    def picture(svg: str, grey: str) -> str:
        colour = grey.replace("#", "%23").replace("'", "").replace('"', "")
        return f'url("{svg.replace("GREY", colour)}")'

    return "\n".join(
        f"{root} {{ --kc-chevron: {picture(CHEVRON, subtle)}; --kc-more: {picture(ELLIPSIS, faint)};"
        f" --kc-more-on: {picture(ELLIPSIS, subtle)}; }}"
        for root, (subtle, faint) in ((":root", light), (":root.night-mode", dark))
    )


def _phone() -> bool:
    return sys.platform == "ios"


def _no_dragging(content: Any) -> None:
    """The deck list without jQuery UI, 255 KB to read and run at every return to it. Anki drags a deck onto another
    with it, by a mouse only: it knows no touch, so on a phone it does nothing. An iPad keeps it, for a trackpad."""
    from . import sidebar

    files = getattr(content, "js", None)
    if not files or JQUERY_UI not in files or not _phone() or sidebar.tablet():
        return
    files.remove(JQUERY_UI)
    content.body = NO_DRAGGING + content.body


def _deck_list(content: Any, browser: Any) -> None:
    if not active():
        return
    from . import deckmenu

    css = [
        assets.load("decks/colours.css"),
        _icons(*_greys()),
        assets.load("decks/decklist.css"),
        assets.load("decks/hold.css"),
        assets.load("decks/place.css"),
    ]
    js = [
        assets.load("decks/decklist.js"),
        assets.load("decks/hold.js", HOLD=deckmenu.hold_command(), DRAG=deckmenu.drag_wanted()),
    ]
    if deckskin.density() != "compact":  # (its rows have no room for two lines)
        js.append(assets.load("decks/longnames.js"))
    named = tablename.give(content)
    _no_dragging(content)
    if on("today_card"):
        if named:
            content.body = content.body.replace(tablename.NAMED, TODAY + tablename.NAMED, 1)
        css.append(assets.load("decks/today.css"))
        js.append(assets.load("decks/today.js"))
    if named and deckfind.wanted():  # (after the Today card: it stands over it)
        deckfind.put(content, browser, css, js)
    if on("pull_sync"):
        css.append(assets.load("decks/pull.css"))
        js.append(assets.load("decks/pull.js"))
    if capsules.wanted("deck list"):
        css.append(capsules.style())
        js.append(capsules.script())
        content.body += capsules.row(capsules.for_list())
    head = _head("DeckBrowser", css, js)
    content.head += (head if named else tablename.without(head)) + keepplace.head(content, browser)
    content.body += keepplace.foot()  # (last: nothing after it changes how high the page is)


# --- a deck's page, and both -----------------------------------------------------------------------------------


def _deck_page(content: Any, overview: Any) -> None:
    if not active():
        return
    css, js = [assets.load("decks/colours.css"), assets.load("decks/deckpage.css")], [assets.load("decks/deckpage.js")]
    buttons = ""
    if capsules.wanted("overview"):
        css.append(capsules.style())
        js.append(capsules.script())
        buttons = capsules.row(capsules.for_deck(overview))
    if not underdeck.arrange(content, buttons):
        content.body += buttons
    content.head += _head("Overview", css, js)


def _head(kind: str, css: list[str], js: list[str]) -> str:
    """The settings' own style (deckskin.py) comes last."""
    style = accent.paint("\n".join([*css, assets.load("decks/landscape.css")]))
    return f"<style>{style}\n{deckskin.page_css(kind)}</style><script>{chr(10).join(js)}</script>"


def _font(content: Any, _context: Any) -> None:
    if active():
        content.head += f"<style>html, body, button, input, select, textarea {{ font-family: {FONT}; }}</style>"


def _pulled(_rest: str, _browser: Any) -> None:
    """The list pulled down: a sync. One that is running already (Kioku's own on coming back, a moment after the list
    shows) isn't started a second time; nor is the media log opened, as Anki's Sync button would while pictures and
    sounds sync."""
    from aqt import mw

    if mw is None:
        return
    try:
        busy = bool(mw.progress.busy() or mw.media_syncer.is_syncing())
    except Exception:
        busy = False
    if busy:
        logger.info("deck list pulled down: a sync is already running")
        return
    logger.info("deck list pulled down: sync")
    mw.on_sync_button_clicked()


def redraw() -> None:
    """The deck list or a deck's page drawn again, after a setting it shows has changed."""
    import aqt

    mw = aqt.mw
    if mw is None:
        return
    try:
        if mw.state == "deckBrowser":
            mw.deckBrowser.refresh()
        elif mw.state == "overview":
            mw.overview.refresh()
        if mw.state in ("deckBrowser", "overview"):
            mw.bottomWeb.adjustHeightToFit()
    except Exception:
        logger.exception("redrawing after a setting changed")


def install() -> None:
    pages.dress(_font, *FONT_PAGES)
    pages.dress(_deck_list, "DeckBrowser")
    pages.dress(_deck_page, "Overview")
    pages.listen("kcsync", _pulled, "DeckBrowser")
