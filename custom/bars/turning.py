"""The phone is turned: what is on the screen goes, and comes back in place (Phone › Appearance › Animations,
`page_moves`).

A turn reaches the pages in steps. iOS turns the window; Qt gives its views their new sizes; each page is laid out
again in a process of its own, and until then its old picture, as narrow as the screen was, stands in the wide view;
then come the bars' heights, the safe insets and, once iOS's turn is over, the way the phone is held. Each would move
something in plain sight.

- A plain view in the page's colour lies over the window from the moment Qt has the new size. It fades out once the
  pages have said that they are laid out for it and hold still (web/bars/turning.js), MOST_MS later at the latest. It
  takes no touches.
- Which side the Dynamic Island is on is asked of iOS at once and told to the card's page (`kcSide`), which by itself
  learns of it only at the end.

Nothing runs between turns.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import assets, guard, pages, uikit
from ..core.state import watch_screen
from . import covers
from .timers import later

LEAST_MS, MOST_MS = 90, 650
FADE_MS = 160
SIDES = {3: "left", 4: "right"}  # UIInterfaceOrientation, landscape: where the phone's top is
ASK_MS = (60, 200, 450)  # the way it is held, while iOS still says it is upright


@dataclass
class _Turn:
    native: Any = None
    wide: bool | None = None
    side: str = ""  # the island's: "left", "right" or "" (upright, or not known)
    n: int = 0  # this turn: an answer for an earlier one is late
    up: bool = False  # the view covers the window
    due: bool = False  # LEAST_MS are over
    waits: int = 0  # pages that haven't said yet that they hold still


_s = _Turn()


class Native:
    """The Objective-C side (the tests have their own)."""

    def __init__(self) -> None:
        from kioku_platform import webview
        from rubicon.objc import CGPoint, CGRect, CGSize, ObjCClass

        self.w = webview
        self.view = ObjCClass("UIView").alloc().initWithFrame_(CGRect(CGPoint(-1500, -1500), CGSize(4500, 4500)))
        self.view.setUserInteractionEnabled_(False)

    def show(self, rgb: tuple[int, int, int]) -> None:
        window = covers.ios_window()

        def make() -> None:
            self.w.prop(self.view, "layer").removeAllAnimations()
            self.view.setBackgroundColor_(self.w.UIColor.colorWithRed_green_blue_alpha_(*(c / 255 for c in rgb), 1.0))
            self.view.setAlpha_(1.0)
            window.addSubview_(self.view)  # (in front of everything that is in it)

        uikit.without_animation(make)  # (iOS would add its own turn's)

    def fade(self, ms: int) -> None:
        covers.fade_away(self.view, ms, "easeOut")

    def drop(self) -> None:
        self.view.removeFromSuperview()

    def side(self) -> str:
        import kioku_platform as platform

        scene = self.w.prop(platform.key_window(), "windowScene")
        return SIDES.get(int(self.w.prop(scene, "interfaceOrientation")), "")


def _native() -> Any:
    if _s.native is None and sys.platform == "ios":
        _s.native = Native()
    return _s.native


# --- which side the island is on ------------------------------------------------------------------------------


def side_js() -> str:
    return f'window.kcSide="{_s.side}";'


@guard.safe(None)
def _ask_side(turn: int = 0, step: int = 0) -> None:
    import aqt

    if turn != _s.n:
        return  # (turned again since)
    native = _native() if _s.wide else None
    side = native.side() if native is not None else ""
    if native is not None and not side and step < len(ASK_MS):
        later(ASK_MS[step], lambda: _ask_side(turn, step + 1))
    if side != _s.side:
        _s.side = side
        if aqt.mw.state == "review":
            aqt.mw.web.eval(side_js() + "window.rtBar&&rtBar.turned&&rtBar.turned();")


def _card_page(content: Any, _context: Any) -> None:
    if _s.wide:
        native = _native()
        _s.side = native.side() if native is not None else ""  # (it can go from one side straight to the other)
        if _s.side:
            content.head += f"<script>{side_js()}</script>"


# --- the cover ---------------------------------------------------------------------------------------------------


def _colour(window: Any) -> tuple[int, int, int]:
    import aqt
    from aqt.qt import QPalette

    from . import strip

    c = strip.colour(window) if window is aqt.mw else window.palette().color(QPalette.ColorRole.Window)
    return c.red(), c.green(), c.blue()


def _pages(window: Any) -> list[tuple[Any, float, bool | None]]:
    """(page, its old width in its own px or 0, whether it will be wide): what is known of each page on the screen."""
    import aqt
    from aqt.webview import AnkiWebView

    mw = aqt.mw
    if window is not mw:
        return [(web, 0, None) for web in window.findChildren(AnkiWebView) if web.isVisible() and web.height() > 4]
    got = [(mw.web, 0, _s.wide)]
    for bar in (mw.toolbarWeb, mw.bottomWeb):
        told = getattr(bar, "_kc_told", None)  # (barheight.told)
        if told and told[1] and bar.isVisible() and bar.height() > 4 and not getattr(bar, "hidden", False):
            got.append((bar, told[1], None))
    return got


@guard.safe(None)
def turned(rect: Any) -> None:
    """Qt has the screen's new size; its windows get theirs next."""
    from ..input import touch

    wide = rect.width() > rect.height()
    if wide == _s.wide:
        return
    _s.wide = wide
    _s.n += 1
    turn = _s.n
    if not on("enabled"):
        return
    _ask_side(turn)
    native, window = _native(), touch._front_window()
    if native is None or window is None or not on("page_moves"):
        return
    later(MOST_MS, lambda: _uncover(turn))  # (first of all: whatever happens next, it goes)
    native.show(_colour(window))
    _s.up, _s.due, _s.waits = True, False, 0
    later(LEAST_MS, lambda: _least(turn))
    for page, was, will in _pages(window):
        page.eval(assets.load("bars/turning.js", TURN=turn, WAS=was, WIDE=will))
        _s.waits += 1


def _least(turn: int) -> None:
    if turn == _s.n:
        _s.due = True
        if _s.waits <= 0:
            _uncover(turn)


def _still(turn: str, _context: Any) -> None:
    """A page holds still."""
    if turn == str(_s.n):
        _s.waits -= 1
        if _s.waits <= 0 and _s.due:
            _uncover(_s.n)


@guard.safe(None)
def _uncover(turn: int) -> None:
    if turn != _s.n or not _s.up:
        return
    _s.up = False
    later(FADE_MS + 60, lambda: None if _s.up else _s.native.drop())
    _s.native.fade(FADE_MS)


@guard.safe(None)
def _start() -> None:
    from aqt.qt import QGuiApplication

    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return
    size = screen.size()
    _s.wide = size.width() > size.height()
    watch_screen(turned)
    _ask_side()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
    pages.dress(_card_page, "Reviewer")
    pages.listen("kc-turned", _still)
