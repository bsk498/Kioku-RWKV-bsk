"""Menus as iOS 26 draws them (`round_menus`).

- a rounded panel with a soft shadow, clear of the screen's edges, with no frame; a faint rim in the dark;
- a pressed row is a rounded highlight inset from the panel's sides; groups apart by a thin line;
- the chosen row of a choice is ticked at the leading side, a row that opens a list ends in a chevron, and an action
  that has a symbol shows it at the trailing side (symbols.py);
- a list opened from a row starts with the way back: a chevron and that list's name, in semibold;
- it fades in.

How: the menu's window is see-through (WA_TranslucentBackground, set before it is first shown), its style sheet draws no
background (kcRound in web/ui/menus.css), and an event filter paints the panel and its shadow under Qt's rows, one
picture per size and theme, and the symbols and chevrons over them. A tap in the shadow's margin closes the menu, as a
tap outside it does. Menus that Qt opens itself (a text field's own) keep the square look.
"""

from __future__ import annotations

import logging
import math
import sys
from typing import Any

from aqt.qt import (
    QColor,
    QEvent,
    QFontMetrics,
    QIcon,
    QImage,
    QMenu,
    QObject,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QRegion,
    QSize,
    Qt,
    QWidget,
    QWidgetAction,
)

from ..config import on
from ..core import guard
from ..core.state import is_night
from . import symbols
from .fades import Fade, set_opacity
from .look import END, END_ICON, ROUND, SHADOW, menu_palette
from .look import PANEL_RADIUS as RADIUS
from .pictures import pixmap
from .sheets import polish
from .symbols import SIZE as ICON
from .symbols import SWATCH

logger = logging.getLogger(__name__)

FADE_MS = 150
MARGIN = 6  # a row's highlight, from the panel's sides

# The panels kept take at most this much, the least recently used let go first: at the phone's 3 pixels a point a panel
# is as large as its menu's whole window (4.4 MB for ☰'s, 6.9 for a 14-row menu)
CACHE_BYTES = 24_000_000
_panels: dict[tuple, QPixmap] = {}  # (the least recently used first)


def active() -> bool:
    return on("round_menus")


# --- the panel ----------------------------------------------------------------------------------


def _rounded(rect: QRectF, radius: float) -> QPainterPath:
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    return path


def panel_pixmap(w: int, h: int, night: bool, dpr: float, radius: float = RADIUS) -> QPixmap:
    """A see-through window of this size with a panel in it: the shadow, the panel, its rim. Alerts and messages have
    the same one."""
    c = menu_palette(night)
    key = (w, h, night, round(dpr, 3), radius, c["panel"])
    pm = _panels.pop(key, None)
    if pm is None:
        pm = _draw_panel(w, h, night, dpr, radius, c)
    _panels[key] = pm  # (the most recently used last)
    while len(_panels) > 1 and cache_bytes() > CACHE_BYTES:
        del _panels[next(iter(_panels))]
    return pm


def _draw_panel(w: int, h: int, night: bool, dpr: float, radius: float, c: dict[str, str]) -> QPixmap:
    pm = QPixmap(max(1, math.ceil(w * dpr)), max(1, math.ceil(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    panel = QRectF(SHADOW, SHADOW, w - 2 * SHADOW, h - 2 * SHADOW)
    p.drawImage(QRectF(0, 0, w, h), _shadow(w, h, panel, 0.42 if night else 0.13, radius))
    p.setBrush(QColor(c["panel"]))
    p.drawPath(_rounded(panel, radius))
    p.setPen(QPen(QColor(c["rim"]), 1.0 if night else 1.0 / dpr))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(_rounded(panel.adjusted(0.5, 0.5, -0.5, -0.5), radius - 0.5))
    p.end()
    return pm


def cache_bytes() -> int:
    """What the kept panels hold (device pixels, 32-bit)."""
    return sum(pm.width() * pm.height() * 4 for pm in _panels.values())


def _shadow(w: int, h: int, panel: QRectF, strength: float, radius: float) -> QImage:
    """A soft shadow a little lower than the panel: its shape drawn at a seventh of the size and scaled up smoothly, a
    blur for the cost of one small picture."""
    k = 7.0
    small = QImage(max(1, math.ceil(w / k)), max(1, math.ceil(h / k)), QImage.Format.Format_ARGB32_Premultiplied)
    small.fill(Qt.GlobalColor.transparent)
    p = QPainter(small)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(1 / k, 1 / k)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, round(255 * strength)))
    p.drawPath(_rounded(panel.adjusted(2, 5, -2, 7), radius))
    p.end()
    return small.scaled(
        QSize(w * 2, h * 2), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


def panel_rect(menu: QWidget) -> QRect:
    return QRect(SHADOW, SHADOW, menu.width() - 2 * SHADOW, menu.height() - 2 * SHADOW)


# --- what Qt doesn't draw in a row --------------------------------------------------------------


def opens_list(action: Any) -> bool:
    """A row that opens a list in place of the menu (menus.show's "File\t›")."""
    return "\t›" in action.text()


def swatch(menu: QMenu, action: Any, pair: tuple[str, str]) -> None:
    """A square of the colour at the row's end, where symbols go."""
    action.setProperty("kcSwatch", " ".join(pair))
    if active():
        menu.setProperty("kcIcons", True)
        return
    pm = QPixmap(SWATCH * 3, SWATCH * 3)  # (a menu of Qt's own look: before the text)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.scale(3, 3)
    symbols.draw_swatch(p, " ".join(pair), 0, 0)
    p.end()
    pm.setDevicePixelRatio(3)
    action.setIcon(QIcon(pm))


def mark_rows(menu: QMenu) -> None:
    """Give each row its symbol, by what it says; the menu keeps room for them."""
    if menu.property(ROUND) is not True:
        return
    for action in menu.actions():
        if action.isSeparator() or action.menu() is not None or opens_list(action):
            continue
        name = symbols.for_row(action.text())
        if name:
            action.setProperty("kcSymbol", name)
            menu.setProperty("kcIcons", True)


def _extras(menu: QMenu) -> list[Any]:
    """The rows with a symbol or a chevron."""
    return [
        a
        for a in menu.actions()
        if a.isVisible() and (a.property("kcSymbol") or a.property("kcBack") or a.property("kcSwatch") or opens_list(a))
    ]


def _draw_extras(p: QPainter, menu: QMenu, extras: list[Any], night: bool) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    fg = QColor(menu_palette(night)["fg"])
    faint = QColor(fg)
    faint.setAlphaF(0.3)
    right = menu.width() - SHADOW - MARGIN - 12 - ICON
    for a in extras:
        r = menu.actionGeometry(a)
        if r.isEmpty() or r.bottom() < SHADOW or r.top() > menu.height() - SHADOW:
            continue
        colour, middle = fg if a.isEnabled() else faint, r.center().y() + 0.5
        if a.property("kcBack"):
            symbols.draw_back(p, r.left() + 14, middle, colour)
        elif opens_list(a):
            _list_chevron(p, menu, a, r, night)
        elif a.property("kcSwatch"):
            symbols.draw_swatch(p, str(a.property("kcSwatch")), right + (ICON - SWATCH) / 2, middle - SWATCH / 2)
        else:
            symbols.draw(p, str(a.property("kcSymbol")), right, middle - ICON / 2, colour)


def _list_chevron(p: QPainter, menu: QMenu, action: Any, r: QRect, night: bool) -> None:
    """The chevron a submenu's row has, where Qt puts QMenu::right-arrow: the row's margin and 14 px from the panel's
    side, 8 wide. The row's own "›" (its shortcut text, at the end of the text area) is covered."""
    c = menu_palette(night)
    side = r.right() + 1 - MARGIN
    end = side - (END_ICON if menu.property("kcIcons") else END)
    w = QFontMetrics(menu.font()).horizontalAdvance("›")
    held = menu.activeAction() is action and action.isEnabled()
    p.fillRect(QRectF(end - w - 3, r.top() + 5, w + 6, r.height() - 10), QColor(c["pressed" if held else "panel"]))
    if not action.isEnabled():
        p.setOpacity(0.4)
    p.drawPixmap(QPointF(side - 14 - 8, r.center().y() - 6), pixmap("submenu", night))
    p.setOpacity(1.0)


# --- a list taller than the screen (menutouch.py moves it) --------------------------------------


def whole_list(menu: QMenu) -> tuple[QPixmap, list[tuple[QRect, Any]]] | None:
    """(menu's rows drawn at their full height on nothing, [(rect, action)]), or None when a row holds a widget. Drawn
    from a second QMenu with the same actions that never gets a window."""
    actions = menu.actions()
    if any(isinstance(a, QWidgetAction) for a in actions):
        return None
    twin = QMenu(menu.parentWidget())
    try:
        twin.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        for name in (ROUND, "kcChecks", "kcIcons"):
            twin.setProperty(name, menu.property(name))
        twin.setFont(menu.font())
        twin.addActions(actions)
        twin.ensurePolished()
        twin.setMinimumWidth(menu.width())
        twin.resize(menu.width(), twin.sizeHint().height())
        dpr = menu.devicePixelRatioF()
        out = QPixmap(int(twin.width() * dpr), int(twin.height() * dpr))
        out.setDevicePixelRatio(dpr)
        out.fill(Qt.GlobalColor.transparent)
        p = QPainter(out)
        twin.render(p, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
        _draw_extras(p, twin, _extras(twin), is_night())
        p.end()
        return out, [(twin.actionGeometry(a), a) for a in actions if a.isVisible()]
    finally:
        for a in actions:
            twin.removeAction(a)
        twin.deleteLater()


def paint_list(menu: QMenu, content: QPixmap, rows: list[Any], offset: float, held: Any, most: float) -> None:
    """The panel, and the part of a long list now in it: offset down it, of at most most."""
    night = is_night()
    room = panel_rect(menu)
    p = QPainter(menu)
    p.drawPixmap(0, 0, panel_pixmap(menu.width(), menu.height(), night, menu.devicePixelRatioF()))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setClipPath(_rounded(QRectF(room).adjusted(1, 1, -1, -1), RADIUS - 1))
    p.setPen(Qt.PenStyle.NoPen)
    for rect, action in rows:
        if held is not None and action is held:
            p.setBrush(QColor(menu_palette(night)["pressed"]))
            p.drawRoundedRect(QRectF(rect).translated(0, -offset).adjusted(MARGIN, 0, -MARGIN, 0), 12, 12)
    dpr = content.devicePixelRatio()
    p.drawPixmap(QPointF(0, -round(offset * dpr) / dpr), content)
    if most > 0:  # where in the list this is
        track = room.height() - 2 * RADIUS
        size = max(28.0, track * room.height() / (room.height() + most))
        at = room.top() + RADIUS + (track - size) * min(max(offset / most, 0.0), 1.0)
        p.setBrush(QColor(255, 255, 255, 90) if night else QColor(0, 0, 0, 70))
        p.drawRoundedRect(QRectF(room.right() - 5.5, at, 3, size), 1.5, 1.5)
    p.end()


# --- dressing a menu ----------------------------------------------------------------------------


class _Panel(QObject):
    """Paints the panel under a menu's rows and its symbols over them."""

    failed = False  # (an error here would come again with every repaint: logged once)

    @guard.safe(False)
    def eventFilter(self, menu: Any, evt: Any) -> bool:  # noqa: N802
        kind = None if evt is None else evt.type()
        if kind == QEvent.Type.Paint:
            try:
                return self._paint(menu, evt)
            except Exception:
                if not _Panel.failed:
                    _Panel.failed = True
                    logger.exception("menu panel (logged once)")
        elif kind == QEvent.Type.Show and not menu.property("kcClearLayer"):
            menu.setProperty("kcClearLayer", True)
            clear_layer(menu)
        elif kind == QEvent.Type.MouseButtonPress and not panel_rect(menu).contains(evt.position().toPoint()):
            menu.hide()  # a tap in the shadow's margin: outside the menu, as it looks
            return True
        return False

    def _paint(self, menu: Any, evt: Any) -> bool:
        night = is_night()
        p = QPainter(menu)
        p.drawPixmap(0, 0, panel_pixmap(menu.width(), menu.height(), night, menu.devicePixelRatioF()))
        p.end()
        extras = _extras(menu)
        if not extras:
            return False  # Qt draws the rows on the panel
        try:
            QMenu.paintEvent(menu, evt)
        except Exception:  # a menu Qt made itself: no symbols
            return False
        p = QPainter(menu)
        p.setClipRect(panel_rect(menu))
        _draw_extras(p, menu, extras, night)
        p.end()
        return True


def dress(menu: Any) -> None:
    """The panel for menu, if it hasn't been shown yet: its window must be see-through from the start."""
    if menu is None or menu.property(ROUND) is not None:
        return
    try:
        if not active() or menu.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
            menu.setProperty(ROUND, False)
            return
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        menu.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
        menu.setProperty(ROUND, True)
        menu._kc_panel = _Panel(menu)
        menu.installEventFilter(menu._kc_panel)
        mark_rows(menu)
        if menu.testAttribute(Qt.WidgetAttribute.WA_WState_Polished):
            polish(menu)
        menu.aboutToShow.connect(lambda m=menu: _fade_in(m))
    except Exception:
        logger.exception("menu panel")


def clear_layer(window: Any) -> None:
    """iOS: the window's view and its Metal layer not opaque, so the corners and the shadow's margin show what is under
    it. (Qt asks for a see-through layer when the window has an alpha channel, as a WA_TranslucentBackground window has;
    an opaque one would show those pixels black.)"""
    if sys.platform != "ios":
        return
    try:
        from ctypes import c_void_p

        from rubicon.objc import ObjCClass, ObjCInstance

        view = ObjCInstance(c_void_p(int(window.winId())))
        view.setOpaque_(False)
        view.setBackgroundColor_(ObjCClass("UIColor").clearColor)
        view.layer.setOpaque_(False)
    except Exception:
        logger.exception("menu: a see-through layer")


def _fade_in(menu: Any) -> None:
    """A menu fades in as it opens, but a list that takes a menu's place, or Back to that menu, is there at once."""
    try:
        fade = getattr(menu, "_kc_fade", None)
        if menu.property("kcNoFadeOnce"):
            menu.setProperty("kcNoFadeOnce", False)
            if fade is not None:
                fade.stop()
            menu.setWindowOpacity(1.0)
            return
        if fade is None:
            fade = menu._kc_fade = Fade(menu)
        fade.run(0.0, 1.0, FADE_MS)
    except Exception:
        logger.exception("menu fade")
        set_opacity(menu, 1.0)
