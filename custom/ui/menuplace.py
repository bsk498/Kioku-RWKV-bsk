"""Where a menu goes on the screen: its panel at the place it was opened from, inside the safe area, and a list that
takes a menu's place at the same corner.

A dressed menu's window (menupanel) is SHADOW px larger than its panel on each side. The places here are the panel's.
"""

from __future__ import annotations

import logging
from typing import Any

import aqt
from aqt.qt import QApplication, QPoint, QRect

from .look import ROUND, SHADOW

logger = logging.getLogger(__name__)


def _margin(menu: Any) -> int:
    return SHADOW if menu.property(ROUND) is True else 0


def safe_rect() -> QRect:
    """The screen less iOS's safe-area margins (the Dynamic Island or notch at the top in portrait, at the side in
    landscape; the home indicator), in global coordinates."""
    mw = aqt.mw
    rect = ((mw.screen() if mw is not None else None) or QApplication.primaryScreen()).geometry()
    try:
        m = mw.windowHandle().safeAreaMargins()
        return rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
    except Exception:  # (no window yet)
        return rect


def place(menu: Any, pos: QPoint, align_right: bool = False) -> QPoint:
    """Where to open menu so that its panel starts at pos, or ends there (a choice's menu, 4 px under its value)."""
    margin = _margin(menu)
    if not align_right:
        return QPoint(pos.x() - margin, pos.y() - margin)
    menu.ensurePolished()
    return QPoint(pos.x() - menu.sizeHint().width() + margin, pos.y() - margin + 4)


def corner(menu: Any) -> tuple[QPoint, bool, bool]:
    """(where, right, bottom): the corner of an open menu's panel nearest to what it was opened from, for a list that
    takes its place. A list shorter or narrower than the menu then stays at the button, as iOS's do."""
    inset = _margin(menu)
    panel = menu.geometry().adjusted(inset, inset, -inset, -inset)
    left, top, right, low = panel.left(), panel.top(), panel.right() + 1, panel.bottom() + 1
    source = getattr(menu, "_kc_from", None)
    if source is None:  # (not opened at a point: as it stands on the screen)
        middle, screen = QPoint((left + right) // 2, (top + low) // 2), safe_rect().center()
        source = QPoint(left if middle.x() <= screen.x() else right, top if middle.y() <= screen.y() else low)
    at_right = abs(source.x() - right) < abs(source.x() - left)
    at_bottom = abs(source.y() - low) < abs(source.y() - top)
    return QPoint(right if at_right else left, low if at_bottom else top), at_right, at_bottom


def at_corner(menu: Any, pos: QPoint, right: bool, bottom: bool) -> QPoint:
    """Where to open menu so that this corner of its panel is at pos (corner()). A list with more rows than there is
    room for goes on past the screen's edge from there: keep_safe moves it in."""
    menu.ensurePolished()
    size, inset = menu.sizeHint(), _margin(menu)
    high = min(size.height(), safe_rect().height() + 2 * inset)
    return QPoint(
        pos.x() - size.width() + inset if right else pos.x() - inset,
        pos.y() - high + inset if bottom else pos.y() - inset,
    )


def keep_safe(menu: Any) -> None:
    """An open menu's panel inside the safe area: moved in, and shortened if it is taller than the room (it scrolls).
    The room is its largest height from then on: Qt cuts a list by its own idea of the screen, and lets it grow to its
    whole height again when a row of it changes."""
    try:
        if not menu.isVisible():
            return
        safe, inset = safe_rect(), _margin(menu)
        room = safe.height() + 2 * inset
        if menu.maximumHeight() != room:
            menu.setMaximumHeight(room)
        height = min(menu.sizeHint().height(), room)
        if menu.height() != height:
            menu.resize(menu.width(), height)
        geo = menu.geometry()
        panel = geo.adjusted(inset, inset, -inset, -inset)
        dx = _into(panel.left(), panel.right(), safe.left(), safe.right())
        dy = _into(panel.top(), panel.bottom(), safe.top(), safe.bottom())
        if dx or dy:
            menu.move(geo.x() + dx, geo.y() + dy)
    except Exception:
        logger.exception("menu inside the safe area")


def _into(low: int, high: int, least: int, most: int) -> int:
    """How far to move a span to have it inside another; its start, when it is longer."""
    if low < least:
        return least - low
    return max(most - high, least - low) if high > most else 0


def unclamp(menu: Any, asked: QPoint) -> None:
    """Qt keeps a menu's window on the screen; the shadow's margin may go past its edge, so the panel sits where it was
    asked to (by the ☰ button, not 20 px in from the screen's edge)."""
    try:
        if menu.property(ROUND) is not True or not menu.isVisible():
            return
        at = menu.pos()
        dx, dy = asked.x() - at.x(), asked.y() - at.y()
        if (dx or dy) and abs(dx) <= SHADOW and abs(dy) <= SHADOW:
            menu.move(asked)
    except Exception:
        logger.exception("menu position")
