"""Anki's short messages as iOS capsules (`ios_toasts`).

Anki's tooltip() ("Card buried.", "Note suspended.", "Copied.") is a desktop tooltip: a pale yellow box with a 2 px
frame at the window's left edge, 100 px above its bottom, for 3 s. Here it is a capsule centred on the screen: the
menus' panel and shadow, 15 px medium text, at most the screen's width less 24 px a side (longer text wraps, and the
capsule becomes a rounded box). On the main screen it stands on the Undo capsule's line above the bottom bar, in Browse
at the end of the list, clear of the buttons for chosen cards, elsewhere at Anki's height. It fades in, and out when its
time is up; a tap closes it at once.

`say` is for what changes while it shows, the card's text size under a held button: the message on the screen gets the
new text and stays where it is, instead of one closing and the next fading in ten times a second.

In a review, what Anki says of a card or a note that was suspended, buried or deleted is the Undo capsule's
(review/undotoast.py), which asks for a message with a button on the next screen when the review ends there: `offer`.
Browse has such messages too (browse/donemessage.py).

How: Kioku has aqt.utils.tooltip call aqt.utils._kioku_tooltip, Anki's own, and then fits the label to the screen.
`tooltip` takes _kioku_tooltip's place, and its labels need no fitting (kcToast). Anki's timing, its closeTooltip() and
the globals add-ons read (_tooltipLabel, _tooltipTimer) stay.
"""

from __future__ import annotations

import html
import logging
from collections.abc import Callable
from typing import Any

import aqt
from aqt.qt import QFont, QFontMetrics, QLabel, QPainter, QPoint, QRect, Qt, QTimer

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
LOW = 80  # px: a list that ends this near to its window's bottom has nothing under it but iOS's bar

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
        self.rim(SHADOW)
        self.fade = Fade(self)
        self._cleared = False
        self.changes = False  # one of say()'s
        self.widest = 0  # (its sides don't move in and out with each digit)
        self.button: tuple[int, Callable[[], Any]] | None = None  # offer()'s: how wide it is at the end, what it does

    def rim(self, above: int) -> None:
        """How much there is over the capsule. The other sides have room for the shadow, which begins 3 px above."""
        self.above = above
        # (this and the capsule's padding as the style sheet's: a style sheet sets a label's contents margins itself)
        self.setStyleSheet(
            "QLabel { background: transparent; border: none; font-size: 15px; font-weight: 500; "
            f"color: {menu_palette(self.night)['fg']}; padding: {SHADOW + PAD_Y}px {SHADOW + PAD_X}px; "
            f"padding-top: {above + PAD_Y}px; }}"
        )

    @guard.safe()
    def mousePressEvent(self, evt: Any) -> None:  # noqa: N802
        evt.accept()
        if self.button is None:
            self.hide()

    @guard.safe()
    def mouseReleaseEvent(self, evt: Any) -> None:  # noqa: N802
        """With a button in it: let go on that, it acts; anywhere else the message closes, as every other."""
        if self.button is None:
            return
        evt.accept()
        self.hide()
        wide, act = self.button
        if self.rect().contains(evt.position().toPoint()) and evt.position().x() >= self.width() - wide:
            QTimer.singleShot(0, act)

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
        cut = SHADOW - self.above
        w, h = self.width(), self.height() + cut
        p = QPainter(self)
        radius = min(RADIUS, (h - 2 * SHADOW) / 2)
        p.drawPixmap(0, -cut, menupanel.panel_pixmap(w, h, self.night, self.devicePixelRatioF(), radius))
        p.end()

    def place(self, window: Any, y_offset: int) -> None:
        """Centred on the screen, as wide as its text (wrapped past the screen's width)."""
        area = ((window.screen() if window is not None else None) or self.screen()).availableGeometry()
        safe = menuplace.safe_rect()  # (in landscape the Dynamic Island's side is 59 points deep, and the other too)
        left = max(area.left() + SIDE, safe.left())
        right = min(area.right() + 1 - SIDE, safe.right() + 1)
        rows = _browse_list(window)
        if rows is not None and rows.right() - rows.left() > (right - left) // 3:  # (all but gone beside the sidebar)
            left, right = max(left, rows.left()), min(right, rows.right() + 1)
        if rows is not None:
            self.rim(4)  # (what is over it would take the taps on the last row)
        size, room = self.sizeHint(), right - left + 2 * SHADOW
        if size.width() > room:
            self.setWordWrap(True)
            size.setWidth(room)
            size.setHeight(self.heightForWidth(room))
        if self.changes:
            self.widest = max(self.widest, size.width())
            size.setWidth(self.widest)
        self.resize(size)
        bar = _bottom_bar_top(window)
        if bar is None:
            bar = _tab_bar_top(window)
        if rows is not None:  # (it may stand lower than `area`, which ends above iOS's bar)
            end, last = rows.bottom() + 1, window.mapToGlobal(QPoint(0, window.height())).y()
            last = min(
                last, window.screen().geometry().bottom() + 1
            )  # (its least height can be more than the screen's)
            low = last - SIDE if last - end < LOW else end - ABOVE_BAR
            self.move((left + right - size.width()) // 2, low + SHADOW - size.height())
            return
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


def _browse_list(window: Any) -> QRect | None:
    """Browse's list of cards on the screen."""
    from ..browse.cardontop import open_window

    if window is None or window is aqt.mw or open_window() is not window:
        return None
    view = window.form.tableView
    return QRect(view.mapToGlobal(QPoint(0, 0)), view.size())


# --- in the place of Anki's ---------------------------------------------------------------------


def is_toast(label: Any) -> bool:
    return bool(getattr(label, "kcToast", False))


def tooltip(msg: str, period: int = 3000, parent: Any = None, x_offset: int = 0, y_offset: int = 100) -> None:
    """In the place of aqt.utils._kioku_tooltip, and as it when the setting is off or this fails."""
    from aqt import utils

    if on("ios_toasts"):
        try:
            utils.closeTooltip()
            window = _window(parent)
            if not _undo_says(str(msg), window):
                _show(str(msg), period, window, y_offset)
            return
        except Exception:
            logger.exception("capsule message")
            utils.closeTooltip()
    _anki(msg, period, parent, x_offset, y_offset)


def _undo_says(msg: str, window: Any) -> bool:
    if window is not aqt.mw or getattr(aqt.mw, "state", None) != "review":
        return False
    from ..review import undotoast

    return bool(undotoast.said(msg))


def _window(parent: Any) -> Any:
    try:
        if parent is not None:
            parent.isVisible()
            return parent
    except RuntimeError:  # it has closed
        pass
    return aqt.mw.app.activeWindow() or aqt.mw


def say(msg: str, period: int, y_offset: int = 100) -> None:
    """A message on the main window that changes in place while it shows."""
    from aqt import utils

    up, timer = utils._tooltipLabel, utils._tooltipTimer
    try:
        if not getattr(up, "changes", False) or not up.isVisible() or timer is None:
            raise RuntimeError
        up.setText(msg)
        up.place(aqt.mw, y_offset)
        if up.windowOpacity() < 1.0:  # (coming, or on its way out)
            up.fade.run(up.windowOpacity(), 1.0, FADE_IN_MS)
        timer.start(period)
    except RuntimeError:  # there is none, or it closed as it was tapped
        utils.tooltip(msg, period, aqt.mw, y_offset=y_offset)
        label = utils._tooltipLabel
        if is_toast(label):
            label.changes, label.widest = True, label.width()


def offer(msg: str, button: str, act: Callable[[], Any], period: int, y_offset: int = 100, window: Any = None) -> None:
    """A message on the main window, or on another one, with a button at its end, whichever kind the others are: act()
    at a tap on it."""
    from aqt import utils

    from ..bars import accent

    utils.closeTooltip()
    text = (
        f"{html.escape(msg)}{'&nbsp;' * 4}"
        f'<span style="color: {accent.colour(is_night())}; font-weight: 600">{html.escape(button)}</span>'
    )
    _show(text, period, window or aqt.mw, y_offset)
    label = utils._tooltipLabel
    font = QFont(label.font())
    font.setWeight(QFont.Weight.DemiBold)
    label.button = (SHADOW + PAD_X + QFontMetrics(font).horizontalAdvance(button) + PAD_X // 2, act)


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
