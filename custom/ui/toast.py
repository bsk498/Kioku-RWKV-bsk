"""Anki's short messages as iOS capsules (`ios_toasts`).

Anki's tooltip() ("Card buried.", "Note suspended.", "Copied.") is a desktop tooltip: a pale yellow box with a 2 px
frame at the window's left edge, 100 px above its bottom, for 3 s. Here it is a capsule centred on the screen: the
menus' panel and shadow, 15 px medium text, at most the screen's width less 24 px a side (longer text wraps, and the
capsule becomes a rounded box). On the main screen it stands on the Undo capsule's line above the bottom bar, elsewhere
at Anki's height. It fades in, and out when its time is up; a tap closes it at once.

How: Kioku has aqt.utils.tooltip call aqt.utils._kioku_tooltip, Anki's own, and then fits the label to the screen.
`tooltip` takes _kioku_tooltip's place, and its labels need no fitting (kcToast). Anki's timing, its closeTooltip() and
the globals add-ons read (_tooltipLabel, _tooltipTimer) stay.
"""

from __future__ import annotations

import logging
from typing import Any

import aqt
from aqt.qt import QLabel, QPainter, QPoint, Qt

from ..config import on
from ..core import guard
from ..core.state import is_night
from . import menupanel, menuplace
from .fades import Fade
from .look import SHADOW, menu_palette

logger = logging.getLogger(__name__)

FADE_IN_MS = 160
FADE_OUT_MS = 220
SIDE = 24  # px from the screen's sides
PAD_X, PAD_Y = 20, 12
RADIUS = 22.0
ABOVE_BAR = 14  # px between the bottom bar and the capsule, when the Undo capsule's line isn't known

_anki: Any = None  # Anki's own tooltip


class Toast(QLabel):
    silentlyClose = True
    kcToast = True

    def __init__(self, msg: str, parent: Any) -> None:
        super().__init__(msg, parent)
        self.setWindowFlags(
            Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setTextFormat(Qt.TextFormat.AutoText)
        self.night = is_night()
        # (the room for the shadow and the capsule's padding as the style sheet's padding: a style sheet sets a label's
        # contents margins itself)
        self.setStyleSheet(
            "QLabel { background: transparent; border: none; font-size: 15px; font-weight: 500; "
            f"color: {menu_palette(self.night)['fg']}; padding: {SHADOW + PAD_Y}px {SHADOW + PAD_X}px; }}"
        )
        self.fade = Fade(self)
        self._cleared = False

    @guard.safe()
    def mousePressEvent(self, evt: Any) -> None:  # noqa: N802
        evt.accept()
        self.hide()

    @guard.safe()
    def showEvent(self, evt: Any) -> None:  # noqa: N802
        super().showEvent(evt)
        if not self._cleared:
            self._cleared = True
            menupanel.clear_layer(self)

    def paintEvent(self, evt: Any) -> None:  # noqa: N802
        self._paint_panel()
        super().paintEvent(evt)

    @guard.safe()  # (the text alone, if this fails)
    def _paint_panel(self) -> None:
        w, h = self.width(), self.height()
        p = QPainter(self)
        radius = min(RADIUS, (h - 2 * SHADOW) / 2)
        p.drawPixmap(0, 0, menupanel.panel_pixmap(w, h, self.night, self.devicePixelRatioF(), radius))
        p.end()

    def place(self, window: Any, y_offset: int) -> None:
        """Centred on the screen, as wide as its text (wrapped past the screen's width)."""
        area = ((window.screen() if window is not None else None) or self.screen()).availableGeometry()
        safe = menuplace.safe_rect()  # (in landscape the Dynamic Island's side is 59 points deep, and the other too)
        left = max(area.left() + SIDE, safe.left())
        right = min(area.right() + 1 - SIDE, safe.right() + 1)
        size, room = self.sizeHint(), right - left + 2 * SHADOW
        if size.width() > room:
            self.setWordWrap(True)
            size.setWidth(room)
            size.setHeight(self.heightForWidth(room))
        self.resize(size)
        bar = _bottom_bar_top(window)
        if bar is None:
            bar = _tab_bar_top(window)
        if bar is not None:
            top = bar - above_bar() - (size.height() - SHADOW)
        elif window is not None:
            top = window.mapToGlobal(QPoint(0, window.height() - y_offset)).y() - SHADOW
        else:
            top = area.bottom() - y_offset - SHADOW
        self.move((left + right - size.width()) // 2, min(max(top, area.top()), area.bottom() - size.height()))


# --- where on the main screen -------------------------------------------------------------------


def above_bar() -> int:
    """The Undo capsule's line, so that every capsule sits at one height. It is in the review page's px, which the
    pages' scale makes smaller than Qt's."""
    try:
        from ..core import pagescale
        from ..review import undotoast

        return pagescale.to_qt(undotoast.line())
    except Exception:
        return ABOVE_BAR


def _bottom_bar_top(window: Any) -> int | None:
    """The main window's bottom bar's top edge on the screen, if it shows."""
    bar = getattr(aqt.mw, "bottomWeb", None) if window is not None and window is aqt.mw else None
    if bar is None or not bar.isVisible() or bar.height() <= 0:
        return None
    return bar.mapToGlobal(QPoint(0, 0)).y()


def _tab_bar_top(window: Any) -> int | None:
    """On the deck list and a deck's page, the tab bar's top edge on the screen."""
    from ..bars import tabbar
    from ..core import pagescale

    if window is None or window is not aqt.mw or not (up := tabbar.clearance()):
        return None
    return window.mapToGlobal(QPoint(0, window.height() - pagescale.to_qt(up))).y()


# --- in the place of Anki's ---------------------------------------------------------------------


def is_toast(label: Any) -> bool:
    return bool(getattr(label, "kcToast", False))


def tooltip(msg: str, period: int = 3000, parent: Any = None, x_offset: int = 0, y_offset: int = 100) -> None:
    """In the place of aqt.utils._kioku_tooltip, and as it when the setting is off or this fails."""
    from aqt import utils

    if on("ios_toasts"):
        try:
            utils.closeTooltip()
            _show(str(msg), period, _window(parent), y_offset)
            return
        except Exception:
            logger.exception("capsule message")
            utils.closeTooltip()
    _anki(msg, period, parent, x_offset, y_offset)


def _window(parent: Any) -> Any:
    try:
        if parent is not None:
            parent.isVisible()
            return parent
    except RuntimeError:  # it has closed
        pass
    return aqt.mw.app.activeWindow() or aqt.mw


def _show(msg: str, period: int, window: Any, y_offset: int) -> None:
    from aqt import utils

    if window is aqt.mw and getattr(aqt.mw, "state", None) == "review":
        from ..review import undotoast

        undotoast._hide()  # (this message takes the Undo capsule's place)
    toast = Toast(msg, window)
    toast.place(window, y_offset)
    toast.setWindowOpacity(0.0)
    toast.show()
    toast.fade.run(0.0, 1.0, FADE_IN_MS)
    utils._tooltipTimer = aqt.mw.progress.timer(
        period, lambda: _time_up(toast), False, requiresCollection=False, parent=window
    )
    utils._tooltipLabel = toast


def _time_up(toast: Toast) -> None:
    from aqt import utils

    def gone() -> None:
        if utils._tooltipLabel is toast:
            utils.closeTooltip()

    try:
        toast.fade.run(toast.windowOpacity(), 0.0, FADE_OUT_MS, gone)
    except RuntimeError:  # closed with its window
        gone()


def install() -> None:
    global _anki
    from aqt import utils

    from ..core import compat

    missing = compat.missing(utils, "_kioku_tooltip", "_kioku_fit_tooltip", "closeTooltip")
    if missing:
        raise RuntimeError("Kioku's tooltip changed: " + ", ".join(missing))
    if utils._kioku_tooltip is not tooltip:
        _anki, utils._kioku_tooltip = utils._kioku_tooltip, tooltip
