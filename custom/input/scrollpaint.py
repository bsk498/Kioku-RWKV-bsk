"""How a Qt view that scrolls is painted: only what moved in (`solid`), its top edge faded out (`soft_top`), and nothing
left behind at a size that isn't whole pixels (`repaint_when_still`).
"""

from __future__ import annotations

import os
from typing import Any

from aqt.qt import (
    QAbstractScrollArea,
    QColor,
    QEvent,
    QGuiApplication,
    QLinearGradient,
    QObject,
    QPainter,
    QScroller,
    Qt,
    QWidget,
)

from ..core import guard
from ..core.state import is_night
from . import flicks

FADE = 18  # points


def _page_colour() -> QColor:
    from ..ui import look

    return QColor(look.palette(is_night())["bg"])


def fractional() -> bool:
    """Whether Qt draws at a size that isn't whole screen pixels (Kioku's interface size, or the screen's own scale).
    There Qt on iOS rounds the area it clears and the area it draws again differently, which can leave a line one pixel
    thick at the edge of a partial redraw."""
    try:
        scale = float(os.environ.get("QT_SCALE_FACTOR") or 1)
    except ValueError:
        scale = 1.0
    if abs(scale - round(scale)) > 1e-3:
        return True
    screen = QGuiApplication.primaryScreen()
    ratio = screen.devicePixelRatio() if screen is not None else 1.0
    return abs(ratio - round(ratio)) > 1e-3


# --- only what moved in ---------------------------------------------------------------------------------------------


class _Solid(QObject):
    """Fills a page's body with the page's colour, and keeps it marked as filling itself: Qt's style sheets take the
    mark away each time they style it, and Qt fills nothing under a marked widget."""

    @guard.safe(False)
    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Paint:
            p = QPainter(obj)
            p.fillRect(event.rect(), _page_colour())
            p.end()
        elif kind in (QEvent.Type.StyleChange, QEvent.Type.Polish, QEvent.Type.Show):
            obj.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        return False


_solid: _Solid | None = None


def solid(body: QWidget) -> None:
    """A page that scrolls by moving what is already drawn. Its background is one colour, but Qt doesn't count a style
    sheet's background as solid, so each step of a scroll drew every row again (40 to 50 of them, 4 to 6 ms here at one
    pixel a point); marked, only the strip that comes into view is drawn (under 1 ms). Not at a fractional scale, where
    moved pixels don't land on the screen's."""
    global _solid
    if fractional() or body.property("kcSolid"):
        return
    if _solid is None:
        _solid = _Solid()
    body.setProperty("kcSolid", True)
    body.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
    body.installEventFilter(_solid)


def not_solid(body: QWidget) -> None:
    """solid() taken back."""
    if body.property("kcSolid"):
        body.removeEventFilter(_solid)
        body.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, False)
        body.setProperty("kcSolid", None)


# --- the top edge ---------------------------------------------------------------------------------------------------


class _SoftTop(QWidget):
    """The page's colour over the top of its scrolling part, thinning out downwards."""

    def __init__(self, area: QAbstractScrollArea, body: QWidget) -> None:
        super().__init__(body)
        self.setObjectName("kcSoftTop")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.bar, self.body = area.verticalScrollBar(), body
        self.hide()
        self.bar.valueChanged.connect(self.follow)

    def follow(self, value: int) -> None:
        try:
            if value > 0:
                self.setGeometry(0, value, self.body.width(), min(FADE, value))
                if self.isHidden():
                    self.show()
                    self.raise_()
            elif not self.isHidden():
                self.hide()
        except RuntimeError:  # the page is being deleted
            pass

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        colour = _page_colour()
        fade = QLinearGradient(0, 0, 0, self.height())
        fade.setColorAt(0, colour)
        colour.setAlpha(0)
        fade.setColorAt(1, colour)
        p = QPainter(self)
        p.fillRect(self.rect(), fade)
        p.end()


def soft_top(area: QAbstractScrollArea, body: QWidget) -> None:
    """A card scrolled part of the way under the title, or under a page's preview, fades out there, as iOS 26's lists
    do: cut off flat it was a bar with square corners. The fade is a part of the page, moved along as it scrolls; laid
    over the page instead, it made Qt draw every row again at each step."""
    if not body.property("kcSoft"):
        body.setProperty("kcSoft", True)
        body._kc_soft = _SoftTop(area, body)  # type: ignore[attr-defined]


# --- nothing left behind --------------------------------------------------------------------------------------------


def repaint_when_still(area: QAbstractScrollArea) -> None:
    """When a scroll ends, the window is painted once more, which clears what a partial repaint left behind. Only at a
    fractional scale: at whole pixels Qt leaves nothing, and the whole window would be drawn for that."""
    if not fractional():
        return
    viewport = area.viewport()
    if viewport is None or viewport.property("kcRepaint") or not QScroller.hasScroller(viewport):
        return
    viewport.setProperty("kcRepaint", True)
    scroller = QScroller.scroller(viewport)

    def changed(state: Any) -> None:
        if state == QScroller.State.Inactive:
            try:
                viewport.window().update()
            except RuntimeError:  # the view is being deleted
                pass

    flicks.hold(scroller, changed)
    scroller.stateChanged.connect(changed)
