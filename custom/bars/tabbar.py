"""The capsule style's tab bar and large titles, on the deck list and a deck's page (Bar Style › Capsule with iOS Look
for Decks). In a review the top bar keeps the links (there the bottom belongs to the answer buttons), and with Classic
everywhere.

- Anki's links (toplinks.py) move from the top bar to a floating capsule at the bottom, where a thumb is: a symbol and
  its name each, Sync with its spinner and a dot when something waits to be synced. They are the same links: a tap
  runs the top bar's own handler. Scrolling down draws the capsule smaller, symbols alone; scrolling up, or the top,
  brings it back. A tap on Decks while the list is scrolled goes to its top, as iOS's tab bars do.
- The page starts with its name in iOS's large title, and when that scrolls away the name fades into the middle of the
  top bar, where the profile's stands until then (`top_profile`).

The capsule is part of the page, not a web view of its own. Shrinking is a transform and an opacity (nothing is laid out
again), and WebKit tells when the title leaves (an IntersectionObserver): Python hears of it only then.
"""

from __future__ import annotations

import html
import json
import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from ..core.state import anki_text
from . import barstyle, toplinks

logger = logging.getLogger(__name__)

SCREENS = {"deckBrowser": "DeckBrowser", "overview": "Overview"}  # Anki's state, and its page's context
HEIGHT = 56  # the capsule, page px
MOST = 7  # links in the capsule; an add-on's beyond that are in the top bar during a review

_LINE = 'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"'
SYMBOLS = {
    "decks": f'<rect x="6.5" y="3.5" width="13" height="14" rx="3" {_LINE}/>'
    f'<path d="M4 7.6v9.9a3.4 3.4 0 0 0 3.4 3.4h8.1" {_LINE}/>',
    "add": f'<circle cx="12" cy="12" r="8.6" {_LINE}/><path d="M12 8v8M8 12h8" {_LINE}/>',
    "browse": f'<circle cx="10.8" cy="10.8" r="6.6" {_LINE}/><path d="M15.8 15.8L20.4 20.4" {_LINE}/>',
    "stats": f'<path d="M5.2 19.5v-6M12 19.5V4.5M18.8 19.5v-10" {_LINE} style="stroke-width:3.2"/>',
    "sync": f'<path d="M19.6 10.4A8 8 0 0 0 5.4 7.4M4.4 13.6a8 8 0 0 0 14.2 3" {_LINE}/>'
    f'<path d="M5 3.4v4.2h4.2M19 20.6v-4.2h-4.2" {_LINE}/>',
    "": "".join(f'<circle cx="{x}" cy="12" r="1.4" {_LINE}/>' for x in (6, 12, 18)),
}


@dataclass
class _Title:
    name: str = ""  # of the page on the screen
    gone: bool = False  # its large title has scrolled away
    list_gone: bool = False  # the deck list's has, or had when the list was left: it comes back there (keepplace.py)
    opens: bool = False  # the page made last opens with it gone
    told: list[Any] | None = None  # what the top bar's page has (_now); None: nothing


_s = _Title()


def active() -> bool:
    """The tab bar goes with the kit's look for the deck list and a deck's page, and with its top bar."""
    from ..decks import pagelook

    return barstyle.capsule() and pagelook.active()


def _here() -> bool:
    import aqt

    return getattr(aqt.mw, "state", "") in SCREENS and active()


# --- the capsule --------------------------------------------------------------------------------------


def tabs_html() -> str:
    items = []
    for cmd, label in toplinks.links()[:MOST]:
        here = ' aria-current="page"' if cmd == "decks" else ""
        items.append(
            f'<a href="#" role="button" data-tab="{html.escape(cmd)}" aria-label="{html.escape(label)}"{here}>'
            f'<svg viewBox="0 0 24 24" aria-hidden="true">{SYMBOLS.get(cmd, SYMBOLS[""])}</svg>'
            f'<span aria-hidden="true">{html.escape(label)}</span></a>'
        )
    return f'<nav id="kc-tabs">{"".join(items)}</nav>'


def style() -> str:
    from . import accent, barpages

    return _painted(accent.name(), barpages.colour() if barstyle.coloured() else "")


@lru_cache(maxsize=8)
def _painted(_accent: str, tint: str) -> str:
    """The style in the accent colour, and in the bars' own colour (#rrggbb) when they have one."""
    from . import accent

    sides = {"SIDES": 2 * barstyle.SIDE, "WIDE_SIDES": 2 * barstyle.SIDE_WIDE}
    css = accent.paint(assets.load("bars/tabbar.css", **sides))
    if tint:
        r, g, b = (int(tint[i : i + 2], 16) for i in (1, 3, 5))
        css += assets.load("bars/tabbar_tint.css", GLASS=f"rgba({r}, {g}, {b}, .86)")
    return css


def _space() -> int:
    from . import deckbar

    return max(6, deckbar.bottom_space())


def _space_css() -> str:
    return f":root {{ --kc-tab-b: {_space()}px; }}"


@guard.safe(None)
def push_space() -> None:
    """The space under the capsule after the phone was turned or the setting changed."""
    import aqt

    if _here():
        aqt.mw.web.eval(f"document.documentElement.style.setProperty('--kc-tab-b','{_space()}px');")


def clearance() -> int:
    """How far up from the screen's bottom the capsule reaches (page px), for messages shown over it; 0 where there is
    none."""
    return _space() + HEIGHT if _here() else 0


def _sync_now() -> dict[str, Any]:
    """How Sync's symbol looks at the moment (tabbar.js, kcTabs)."""
    return {"sync": toplinks._s.waits, "spin": toplinks._s.spins}


def _tell_sync() -> None:
    import aqt

    if _here():
        aqt.mw.web.eval(f"window.kcTabs && kcTabs({json.dumps(_sync_now())});")


def _script(name: str, with_html: bool) -> str:
    config = {
        "list": name == "DeckBrowser",
        "now": _sync_now() if with_html else {},
        "html": tabs_html() if with_html else "",
    }
    return assets.load("bars/tabbar.js", CONFIG=config)


# --- the pages ---------------------------------------------------------------------------------------


def _title(name: str) -> str:
    if name == "DeckBrowser":
        return anki_text("actions_decks", "Decks")
    import aqt

    from ..decks import inplace

    try:
        return str((inplace.known("deck") or aqt.mw.col.decks.current())["name"]).split("::")[-1]
    except Exception:
        return ""


def _comes_scrolled(name: str) -> bool:
    """The page for this screen opens where the last one was, which had its large title out of view."""
    from ..decks import keepplace

    return name == "DeckBrowser" and _s.list_gone and keepplace.returns()


def _page_content(web_content: Any, context: Any) -> None:
    from ..decks import inplace

    if not active():
        return
    name = type(context).__name__
    title = _title(name)
    large = f'<h1 id="kc-large">{html.escape(title)}</h1>' if name == "DeckBrowser" else ""
    scrolled = _s.opens = _comes_scrolled(name)
    web_content.head += (
        f'<style id="kc-tabs-style">{style()}</style>'
        f'<style id="kc-now-space">{_space_css()}</style>'  # (push_space tells the page of a new one)
    )
    web_content.body = (
        large
        + web_content.body
        + tabs_html()
        + f'<script id="kc-now-sync">kcNow={json.dumps(_sync_now())};</script>'
        + ('<script id="kc-now-title">kcGone=true;</script>' if scrolled else "")  # (what the top bar shows by then)
        + f"<script>{_script(name, False)}</script>"
    )
    _name(title, inplace.may_stay(inplace.LIST if name == "DeckBrowser" else inplace.DECK), scrolled)


def congrats_js() -> str:
    """The same on Anki's congrats page (a deck with nothing left), which isn't made by stdHtml: pagelook adds it with
    that page's look."""
    if not active():
        return ""
    from . import pagecolour

    pagecolour.expect(False)
    _name(_title("Overview"))
    return (
        "(function(){var s=document.createElement('style');s.id='kc-tabs-style';"
        f"s.textContent={json.dumps(style() + _space_css())};document.head.appendChild(s);}})();"
        + _script("Overview", True)
    )


# --- the names in the top bar ---------------------------------------------------------------------------


def _top_page(web_content: Any, _context: Any) -> None:
    _s.told = _now() if active() else None
    if _s.told is not None:
        web_content.head += assets.style("bars/toptitle.css") + assets.script("bars/toptitle.js", NOW=_s.told)


def _now() -> list[Any]:
    """What the top bar shows (toptitle.js, kcBar): on a screen of these; the page's name, and whether it stands
    there; the profile's."""
    here = _here()
    return [here, _s.name, here and _s.gone, _who()]


def _who() -> str:
    import aqt

    return str(getattr(getattr(aqt.mw, "pm", None), "name", None) or "") if on("top_profile") else ""


def _tell_top() -> None:
    import aqt

    web, now = getattr(aqt.mw, "toolbarWeb", None), _now()
    if web is None or now == _s.told or (_s.told is None and not active()):
        return
    _s.told = now
    web.eval(f"window.kcBar && kcBar({', '.join(map(json.dumps, now))});")


def _name(title: str, may_stay: bool = False, scrolled: bool = False) -> None:
    """A page of these is being made: its name, and its large title in view again, unless the page opens `scrolled` (a
    page that goes in place of the one on the screen leaves it as far down as it was: `_loaded` when it didn't)."""
    _s.name, _s.gone = title, _s.gone and may_stay or scrolled
    _tell_top()


def _loaded() -> None:
    _s.gone = _s.opens
    _tell_top()


@guard.safe(None)
def _state_changed(new: str, old: str) -> None:
    if new not in SCREENS:
        _s.gone = False
    elif new == "deckBrowser" != old:
        name = SCREENS[new]
        _s.name, _s.gone = _title(name), _comes_scrolled(name)  # (as its page, a moment later, says)
    _tell_top()


def list_again() -> None:
    """A search for a deck is over: where the list stayed scrolled down, the title doesn't come back or say so."""
    _s.list_gone = _s.gone


def _heard(what: str, _context: Any) -> None:
    """From a page: "title:1", the large title has scrolled away (0: it is back); "tab:decks", a tap."""
    import aqt

    from ..decks import deckfind

    what, _, value = what.partition(":")
    if what == "title":
        _s.gone = value == "1"
        if aqt.mw.state == "deckBrowser" and not deckfind.searching():  # (that takes the title away: not for good)
            _s.list_gone = _s.gone
        _tell_top()
    elif what == "tab":
        toolbar = aqt.mw.toolbar
        if value in toolbar.link_handlers:
            toolbar._linkHandler(value)
        else:
            logger.info("tab bar: no link %r in the top bar", value)


def install() -> None:
    from aqt import gui_hooks

    from ..decks import inplace

    toplinks.install()
    toplinks.when_changed.append(_tell_sync)
    pages.dress(_page_content, *SCREENS.values())
    pages.dress(_top_page, "TopToolbar")
    pages.listen("kcnb", _heard)
    gui_hooks.state_did_change.append(_state_changed)
    inplace.when_loaded.append(_loaded)
