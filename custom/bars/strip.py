"""The strip behind iOS's clock: the main window's own margin over the top bar.

It takes the colour of what is around the bars' parts (barpages.around), a card's while the top bar is away
(roomy.py), and a shade's (tone.py) or a sheet's (`dim`) over that; iOS's clock and icons turn white or black with it.
Set as the window's colour, and that of each widget between it and the top bar: one with a background of its own would
show as a line there.

Qt alone leaves the strip in the last screen's colour at times, so iOS lays a plain view of its own over the margin,
under the pages (`Native`), and a new colour is there with the next frame. In a review under capsules it has the
colour the card on screen says it has. Where a page passes behind the clock (floating.py) it is in front of that view.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, patch, uikit
from ..core.state import is_night, reviewing
from . import barpages, barstyle, clockfade, tone
from .timers import later

logger = logging.getLogger(__name__)

LIGHT_TEXT = 140  # a strip darker than this (of 255) has iOS's clock in white
AGAIN_MS = (250, 1200)  # after a new colour, Qt's part once more: iOS has kept the frame drawn before (seen on a phone)


@dataclass
class _Strip:
    painted: list[Any] = field(default_factory=list)  # the widgets that have the strip's colour, not the application's
    dim: float = 0.0  # how much of it a sheet over the page takes away
    native: Any = None  # the view iOS lays over it
    key: tuple | None = None  # what that view shows
    filter: Any = None
    pending: bool = False
    said: tuple | None = None


_s = _Strip()


# --- the window's colour ----------------------------------------------------------------------


def _own_colour() -> Any:
    """The strip's colour with a look of the kit's, or None (Anki's own)."""
    from aqt.qt import QColor

    from ..review import roomy

    card = roomy.strip_colour()
    if card is not None:  # (the top bar is away: the strip goes with the card)
        return QColor(tone.blend(barstyle.hex_rgb(*card), False))
    if barstyle.styled():
        return QColor(tone.blend(barpages.around(), barpages.app_night()))
    return None


def _canvas() -> Any:
    from aqt import colors
    from aqt.qt import QColor
    from aqt.theme import theme_manager

    return QColor(tone.blend(theme_manager.qcolor(colors.CANVAS).name(), is_night()))


def _dimmed(c: Any) -> Any:
    from aqt.qt import QColor

    keep = 1 - _s.dim
    return QColor(int(c.red() * keep), int(c.green() * keep), int(c.blue() * keep)) if _s.dim else c


def _behind_top_bar(mw: Any) -> list[Any]:
    """The main window and the widgets between it and the top bar."""
    widgets = [mw]
    w = getattr(mw, "toolbarWeb", None)
    while w is not None and w is not mw:
        widgets.append(w)
        w = w.parentWidget()
    return widgets


def _paint(mw: Any, colour: Any) -> None:
    """The window and what is behind the top bar in this colour, where they haven't it yet: Qt tells every widget in the
    window of a new palette."""
    from aqt.qt import QPalette

    changed = False
    for widget in _behind_top_bar(mw):
        palette = widget.palette()
        if widget in _s.painted and palette.color(QPalette.ColorRole.Window) == colour:
            continue
        palette = QPalette(palette)
        palette.setColor(QPalette.ColorRole.Window, colour)
        widget.setPalette(palette)
        if widget not in _s.painted:
            _s.painted.append(widget)
        changed = True
    if changed and not _s.dim:  # (a sheet's shade comes in steps)
        for ms in AGAIN_MS:
            later(ms, _repaint)


@guard.safe(None)
def _repaint() -> None:
    import aqt

    top = aqt.mw.contentsMargins().top()
    if top > 0:
        aqt.mw.update(0, 0, aqt.mw.width(), top)


def _unpaint() -> None:
    """Back to the application's palette."""
    from aqt.qt import QPalette

    for widget in _s.painted:
        try:
            widget.setPalette(QPalette())
        except RuntimeError:  # (it is gone)
            pass
    _s.painted.clear()


def refresh_window(*_args: Any, by_window: bool = False) -> None:
    """The strip and iOS's clock as they should be now. From the moment the main window is built, not only once a
    profile has loaded: until then it would have the light window colour. by_window: as in `draw`."""
    import aqt

    mw = aqt.mw
    if mw is None:
        return
    light = barpages.app_night()
    try:
        own = _own_colour()
        if own is not None:
            light = own.lightness() < LIGHT_TEXT
        if own is not None or _s.dim or tone.current() is not None:
            _paint(mw, _dimmed(own or _canvas()))
        else:
            _unpaint()
    except Exception:
        logger.exception("main window background")
    uikit.set_light_status_bar(light)
    draw(by_window)
    clockfade.draw()


def _theme_changed() -> None:
    """The card on the screen says its colour in the new theme a moment later (cardedge.py): the one it said last is the
    old theme's."""
    refresh_window(by_window=True)
    soon()


def dim(amount: float) -> None:
    """The strip darkened with a page under a sheet (deckmenu.py); 0 gives it its own colour back."""
    _s.dim = max(0.0, min(1.0, amount))
    refresh_window()


def turn_first() -> None:
    """The theme turns (darkmode.show_first; Anki's says the new one for now): the strip at once, whatever the
    window's other colours. A card hasn't said its new colour yet."""
    import aqt
    from aqt.qt import QColor

    try:
        around = QColor(tone.blend(barpages.around(), is_night())) if barstyle.styled() else _canvas()
        _paint(aqt.mw, around)
        uikit.set_light_status_bar(around.lightness() < LIGHT_TEXT)
    except Exception:
        logger.exception("the strip behind the status bar")
    draw(by_window=True)


@guard.safe(None)
def check_strip() -> None:
    """With each question: the strip has the colour it should have (a comparison, nothing more, while it has)."""
    import aqt
    from aqt.qt import QPalette

    mw = aqt.mw
    want, now = _own_colour(), mw.palette().color(QPalette.ColorRole.Window)
    if want is None or now.name() == _dimmed(want).name():
        draw()
        return
    logger.warning("the strip behind the status bar was %s, not %s", now.name(), want.name())
    refresh_window()


# --- iOS's view over it -----------------------------------------------------------------------


class Native:
    """The Objective-C side, in points (the tests have their own)."""

    def __init__(self) -> None:
        from kioku_platform import webview
        from rubicon.objc import CGPoint, CGRect, CGSize, ObjCClass, ObjCInstance

        self.w, self.ObjC, self.Point, self.Rect, self.Size = webview, ObjCInstance, CGPoint, CGRect, CGSize
        self.view = ObjCClass("UIView").alloc().initWithFrame_(CGRect(CGPoint(0, 0), CGSize(0, 0)))
        self.view.setUserInteractionEnabled_(False)
        self.view.setAutoresizingMask_(2)  # (as wide as the window)

    def show(self, window: Any, height: float, rgb: tuple[int, int, int]) -> None:
        """height: Qt px of the main window; 0 hides it."""
        from ctypes import c_void_p

        host = self.ObjC(c_void_p(int(window.winId())))
        parent = self.w.prop(self.view, "superview")
        if parent is None or not self.w.same(parent, host):
            self.view.removeFromSuperview()
            host.insertSubview_atIndex_(self.view, 0)  # (over what Qt paints, under the pages and the bars)
        wide = float(self.w.prop(host, "bounds").size.width)
        self.view.setFrame_(self.Rect(self.Point(0, 0), self.Size(wide, height * wide / max(1, window.width()))))
        self.view.setBackgroundColor_(self.w.UIColor.colorWithRed_green_blue_alpha_(*(c / 255 for c in rgb), 1.0))
        self.view.setHidden_(height <= 0)


def possible() -> bool:
    return sys.platform == "ios" or _s.native is not None


def card_colour() -> Any:
    """The colour the card on screen says it has, with the shade over it; None: none is known, or a sheet is over it."""
    from aqt.qt import QColor

    from ..review import cardedge

    card = cardedge._s.get("set")
    if card is None or _s.dim:
        return None
    return QColor(tone.blend(barstyle.hex_rgb(*card), barpages.app_night()))


def colour(mw: Any, by_window: bool = False) -> Any:
    """What the strip should show: in a review under capsules the card's own colour, else the window's."""
    from aqt.qt import QPalette

    painted = mw.palette().color(QPalette.ColorRole.Window)
    card = card_colour() if not by_window and reviewing() and barstyle.capsule() else None
    if card is None:
        return painted
    if card.rgb() != painted.rgb() and _s.said != (card.name(), painted.name()):
        _s.said = (card.name(), painted.name())
        logger.warning("behind the clock: the window has %s, the card %s", painted.name(), card.name())
    return card


@guard.safe(None)
def draw(by_window: bool = False) -> None:
    """The view as it should be now; two comparisons while it is. by_window: in the window's colour, whatever the
    card's."""
    import aqt
    from aqt.qt import QPalette

    mw = aqt.mw
    if not possible() or mw is None or not mw.isVisible():
        return
    now = colour(mw, by_window)
    rgb = (now.red(), now.green(), now.blue())
    if now.rgb() != mw.palette().color(QPalette.ColorRole.Window).rgb():  # (by which refresh_window sets iOS's clock)
        light = now.lightness() < LIGHT_TEXT
        if light != uikit._light_status_bar:
            uikit.set_light_status_bar(light)
    key = (int(mw.winId()), mw.width(), mw.contentsMargins().top() if on("enabled") else 0, rgb)
    if key == _s.key:
        return
    if _s.native is None:
        _s.native = Native()
    _s.native.show(mw, key[2], rgb)
    _s.key = key


def soon(*_args: Any) -> None:
    if not _s.pending:
        _s.pending = True
        later(0, _now)


def _now() -> None:
    _s.pending = False
    draw()


@guard.safe(None)
def _start() -> None:
    import aqt
    from aqt.qt import QEvent, QObject

    if not possible():
        return
    kinds = frozenset((QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.ContentsRectChange, QEvent.Type.WinIdChange))

    class Places(QObject):
        def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
            if evt.type() in kinds:
                soon()
            return False

    _s.filter = Places(aqt.mw)
    aqt.mw.installEventFilter(_s.filter)
    soon()


def _card_said() -> None:
    draw()
    clockfade.draw()


def install() -> None:
    from aqt import gui_hooks
    from aqt.main import AnkiQt

    from ..review import cardedge

    patch.after(AnkiQt, "setupMainWindow", refresh_window)
    patch.after(cardedge, "set_view", _card_said)
    gui_hooks.main_window_did_init.append(refresh_window)
    gui_hooks.profile_did_open.append(refresh_window)
    gui_hooks.theme_did_change.append(_theme_changed)
    gui_hooks.main_window_did_init.append(_start)
    gui_hooks.state_did_change.append(soon)
