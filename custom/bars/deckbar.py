"""The bottom bar of the deck list and of a deck's page (Create Deck, Import; Options, Custom Study), and the space
under every bottom bar.

Its buttons get little padding and, like the answer bar's, reach less far into the home indicator's area
(`bottom_space`; the settings are the answer bar's). The bar takes the height its page says it has once laid out
(`_said`).

A closed bar has no height. It is closed on both screens while the kit's own look for them is on (`ios_pages`,
pagelook.py), which draws the buttons in the page, and on a screen where an add-on hides all of its buttons: an empty
band is what would stay. That is found by a look at the page a moment after the screen has come (`_Look`) and kept in
`empty_bars`, so the next time the bar is closed from its first draw. Anki's own measuring can't open a closed bar
(`_hold_closed`).
"""

from __future__ import annotations

import contextlib
import logging
from dataclasses import dataclass, field
from typing import Any

from ..config import on, save, value
from ..core import assets, guard, pages, pagescale, patch, uikit
from .timers import later

logger = logging.getLogger(__name__)

CHECK_MS = 700  # from a new screen, or a new drawing of its bar, to the look at it
LATE_MS = 1500  # from that to a second one, where the bar should be closed
ANSWER_MS = 2500
SCREENS = {"deckBrowser": "deck list", "overview": "overview"}  # Anki's state, and what the log calls it
PAGES = {"DeckBrowserBottomBar": "deck list", "OverviewBottomBar": "overview"}  # the page's context in Anki
ASK_HEIGHT = "document.documentElement.offsetHeight"  # how Anki asks a bar's page
CLOSE_JS = "document.documentElement.classList.add('kc-bar-empty');"
OPEN_JS = "document.documentElement.classList.remove('kc-bar-empty');"


@dataclass
class _Bar:
    entry: int = 0  # counts the changes of screen: an answer for an earlier one is late
    nothing: set[str] = field(default_factory=set)  # screens whose page has no buttons, drawn again or not
    said: set = field(default_factory=set)  # what the log has


_s = _Bar()


# --- closed or open -----------------------------------------------------------------------------


def _ios_pages() -> bool:
    """The kit draws the buttons in the deck list and a deck's page itself."""
    try:
        from ..decks import pagelook

        return pagelook.active()
    except Exception:
        return False


def _empty_bars() -> set[str]:
    """The screens whose bottom bar is closed."""
    return set(SCREENS.values()) if _ios_pages() else _found_empty()


def _found_empty() -> set[str]:
    try:
        return set(value("empty_bars") or [])
    except TypeError:  # (not a list)
        return set()


def _set_empty(screen: str, empty: bool) -> None:
    now = _found_empty()
    if not _ios_pages() and (screen in now) != empty:
        save({"empty_bars": sorted(now | {screen} if empty else now - {screen})})


def held_closed(web: Any) -> bool:
    """This is the bottom bar on a screen whose buttons the kit draws in the page: closed, whatever its page
    measures."""
    import aqt

    mw = aqt.mw
    try:
        return web is getattr(mw, "bottomWeb", None) and mw.state in SCREENS and on("enabled") and _ios_pages()
    except Exception:
        return False


def head(web: Any, context: Any) -> str:
    """Added to a bottom bar's page (barpages.extra_head). An answer bar has bottombar.py's own style."""
    screen = PAGES.get(type(context).__name__)
    closed = screen in _empty_bars()
    web._kc_closed_bar = closed  # (one is not drawn again over another: _draw)
    parts = []
    ours = on("bottombar") and type(context).__name__ != "ReviewerBottomBar"
    if ours:
        parts.append(assets.style("bars/deckbar.css", PAD=bottom_space()))
    if closed:
        parts += [assets.style("bars/deckbar_closed.css"), f"<script>{CLOSE_JS}</script>"]
    if ours and screen:
        parts.append(assets.script("bars/deckbar_size.js"))
    return "".join(parts)


# --- the space under the buttons -------------------------------------------------------------------


def bottom_space() -> int:
    """Under the bottom bars' buttons, in px; upright and on its side have their own (Phone › Answer Bar)."""
    from ..review import barsettings

    return int(value(barsettings.size_key("bottom_padding" if uikit._landscape() else "bottom_padding_portrait")))


def push_bottom_space() -> None:
    """After the phone was turned or a setting changed: no redraw. A closed bar isn't told: it is drawn again before it
    shows (iOS Look for Decks turned off, or All Phone Changes)."""
    import aqt

    from ..review import barlayout, bottombar
    from . import tabbar

    mw = aqt.mw
    if mw is None or not on("enabled") or getattr(mw, "bottomWeb", None) is None:
        return
    if mw.state == "review":
        bottombar.push_live()
        barlayout.refresh()
        return
    tabbar.push_space()
    if on("bottombar") and not held_closed(mw.bottomWeb):
        mw.bottomWeb.eval(f"document.documentElement.style.setProperty('--kc-pad', '{bottom_space()}px');")
        mw.progress.single_shot(50, mw.bottomWeb.adjustHeightToFit, False)


# --- its height, and a look at it --------------------------------------------------------------------


def _said(told: str, context: Any) -> None:
    """The bar's page has said how tall it is, "height:width" in its own px."""
    import aqt

    mw, screen = aqt.mw, PAGES[type(context).__name__]
    css, _, inner = told.partition(":")
    height = pagescale.page_to_qt(int(float(css)), float(inner or 0), mw.bottomWeb)
    if on("enabled") and SCREENS.get(mw.state) == screen and screen not in _empty_bars() and 0 < height < 400:
        _fit(mw.bottomWeb, screen, height, "its page")


def _fit(web: Any, screen: str, height: int, source: str) -> None:
    now = int(web.height())
    if abs(now - height) <= 1:
        return
    _log_once(
        (screen, now, height), "%d px for a %d px page (%s); set to %d px", now, height, source, height, screen=screen
    )
    web.setFixedHeight(height)


def _log(screen: str, text: str, *values: Any) -> None:
    logger.info("bottom bar (%s): " + text, screen, *values)


def _log_once(key: Any, text: str, *values: Any, screen: str) -> None:
    if key not in _s.said:
        _s.said.add(key)
        _log(screen, text, *values)


def _state_changed(new_state: str, _old_state: str) -> None:
    import aqt

    _s.entry += 1
    if new_state not in SCREENS or not on("enabled"):
        return
    if SCREENS[new_state] in _empty_bars():
        try:
            web = aqt.mw.bottomWeb
            if (opening := getattr(web, "animation", None)) is not None:  # (it sets the height again as it ends)
                opening.stop()
            web.setFixedHeight(0)
        except Exception:
            logger.exception("closing the empty bottom bar")
    entry = _s.entry
    later(CHECK_MS, lambda: _check_bottom(entry, False))


@guard.safe(None)
def _check_bottom(entry: int, again: bool) -> None:
    import aqt

    mw = aqt.mw
    if mw is None or entry != _s.entry or mw.state not in SCREENS or not on("enabled"):
        return
    if _ios_pages():  # (nothing in it to look at)
        if mw.bottomWeb.height() > 0:
            _log(SCREENS[mw.state], "closed again (%d px)", mw.bottomWeb.height())
            _shut(mw.bottomWeb)
        if not again:  # (what iOS may have done later still)
            later(LATE_MS, lambda: _check_bottom(entry, True))
        return
    look = _Look(mw, entry, again)
    mw.bottomWeb.evalWithCallback(assets.load("bars/deckbar_look.js"), look.got)
    later(ANSWER_MS, look.no_answer)


def _shut(web: Any, tell: bool = True) -> None:
    if tell:
        web.eval(CLOSE_JS)
    if web.height() > 0:
        web.setFixedHeight(0)


class _Look:
    """One look at the bar, 0.7 s after its screen came or it was drawn again (`again`), and what follows from it."""

    def __init__(self, mw: Any, entry: int, again: bool) -> None:
        self.mw, self.entry, self.again = mw, entry, again
        self.screen, self.web = SCREENS[mw.state], mw.bottomWeb
        self.answered = False

    def _current(self) -> bool:
        return self.entry == _s.entry and SCREENS.get(self.mw.state) == self.screen

    def _draw_again(self) -> None:
        if self.mw.state == "deckBrowser":
            self.mw.deckBrowser._drawButtons()
        else:
            self.mw.overview._renderBottom()
        later(CHECK_MS, lambda: _check_bottom(self.entry, True))

    @guard.safe(None)
    def got(self, seen: Any) -> None:
        self.answered = True
        if not self._current() or not isinstance(seen, (list, tuple)) or len(seen) < 7:
            return
        buttons, sized, shown, page, _view = (round(float(x)) for x in seen[:5])
        page = pagescale.page_to_qt(page, float(seen[7]) if len(seen) > 7 else 0.0, self.web)
        why, closed, bar = str(seen[5]), bool(seen[6]), int(self.web.height())
        if not buttons:
            self._no_buttons(page, bar)
        elif not sized:
            if self.screen not in _empty_bars():
                _log(self.screen, "its %d buttons are hidden (%s); the bar is closed", buttons, why)
                _set_empty(self.screen, True)
            _shut(self.web, not closed)
        elif closed or self.screen in _empty_bars():
            _log(self.screen, "its buttons show again; the bar is open")
            _set_empty(self.screen, False)
            self.web.eval(OPEN_JS)
            type(self.web).adjustHeightToFit(self.web)
        elif abs(bar - page) > 1 and 0 < page < 400:
            _fit(self.web, self.screen, page, "check")
        elif shown < buttons:
            key = (self.screen, buttons, shown, page, bar)
            text = "%d of %d buttons in view, bar %d px for a %d px page"
            _log_once(key, text, shown, buttons, bar, page, screen=self.screen)
        else:
            _log_once(self.screen, "%d buttons, %d px", buttons, bar, screen=self.screen)

    def _no_buttons(self, page: int, bar: int) -> None:
        """Drawn again, once."""
        if self.screen in _s.nothing:
            return
        if self.again:
            _s.nothing.add(self.screen)
            _log(self.screen, "still no buttons after drawing it again; left as it is")
            return
        _log(self.screen, "no buttons in its page (page %d px, bar %d px); drawing it again", page, bar)
        self._draw_again()

    @guard.safe(None)
    def no_answer(self) -> None:
        """Drawn again only when that can help: not a closed bar (nothing in it to show), and never while its page is
        still loading, which that would only begin afresh."""
        if self.answered or not self._current():
            return
        wait = ANSWER_MS / 1000
        if self.screen in _empty_bars():
            _log(self.screen, "its page didn't answer in %.1f s; the bar is closed, left as it is", wait)
        elif not getattr(self.web, "_domDone", True):
            if not self.again:
                _log(self.screen, "its page is still loading after %.1f s; asked again later", wait)
                later(ANSWER_MS, lambda: _check_bottom(self.entry, True))
        elif not self.again:
            _log(self.screen, "its page didn't answer in %.1f s; drawing it again", wait)
            self._draw_again()


# --- closed whatever Anki measures ----------------------------------------------------------------------


def _hold_closed() -> None:
    """While `held_closed`: the measures Anki asks for as a review ends, answered after the screen has changed, give
    the bar no height, and its page isn't drawn (the deck list draws the bar's at each refresh, a deck's page at each
    of its renders: a whole page for WebKit to load, lay out and measure, never shown)."""
    from aqt.toolbar import BottomBar, BottomWebView

    @patch.around(BottomWebView, "_onHeight")
    def on_height(plain: Any, self: Any, height: Any) -> None:
        plain(self, 0 if height is not None and held_closed(self) else height)

    @patch.around(BottomWebView, "animate_height")
    def animate_height(plain: Any, self: Any, height: int) -> None:
        plain(self, 0 if held_closed(self) else height)

    @patch.around(BottomWebView, "evalWithCallback")
    def ask(plain: Any, self: Any, js: str, cb: Any) -> Any:
        if js == ASK_HEIGHT and held_closed(self):  # (the answer would be made 0 above)
            if self.maximumHeight() > 0:
                self.setFixedHeight(0)
            return None
        return plain(self, js, cb)

    @patch.around(BottomBar, "draw")
    def draw(plain: Any, self: Any, buf: str = "", web_context: Any = None, link_handler: Any = None) -> None:
        web = self.web
        # (the first page is drawn all the same: it starts the view's web process, and the first review needn't wait
        # for it)
        if type(web_context).__name__ in PAGES and held_closed(web) and getattr(web, "_kc_drawn", False):
            if not getattr(web, "_kc_closed_bar", False):  # (the answer bar's page is still in it)
                web._kc_closed_bar = True
                web.eval("window.kcRest && kcRest();")
            web.set_bridge_command(link_handler or self._linkHandler, web_context)
            if web.height() > 0:
                web.setFixedHeight(0)
            return
        web._kc_drawn = True
        plain(self, buf, web_context, link_handler)


def _leave_quietly() -> None:
    """At the end of a review Anki tells the card's page and the answer bar to take taps again: they go at that
    moment."""
    from aqt.main import AnkiQt

    from ..review.askonce import instead

    @patch.around(AnkiQt, "_reviewCleanup")
    def cleanup(plain: Any, self: Any, newState: str) -> None:  # noqa: N803
        with contextlib.ExitStack() as stack:
            if newState in SCREENS and on("enabled"):
                for name in ("_set_qa_interaction_enabled", "_set_bottom_transition_active"):
                    stack.enter_context(instead(self.reviewer, name, lambda _on: None))
            plain(self, newState)


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    gui_hooks.state_did_change.append(_state_changed)
    pages.listen("kcbarh", _said, *PAGES)
    after_backend("the deck list's and overview's bar held closed", _hold_closed)
    after_backend("leaving a review", _leave_quietly)
