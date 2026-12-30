"""Drag to scroll in every Qt list, table, tree and text view (`scrolling`; Phone › Gestures).

Web pages (cards, the deck list, deck options) are native iOS web views and scroll with a finger by themselves. Qt's own
views don't: Kioku gives drag scrolling to tab pages and to tall dialogs it wraps, and leaves lists, tables, trees and
text boxes to their scroll bars (the Browser's card list and sidebar, add-on lists, an add-on's own scroll areas).

Each scrollable Qt view gets a QScroller when its window comes to the front: a drag scrolls and runs out as iOS's lists
do (flicks.py, and glide.py on the phone), a tap still selects (listtaps.py), and what is drawn meanwhile is as little
as can be (scrollpaint.py). The fat desktop scroll bars go, or become thin position indicators.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QAbstractScrollArea,
    QApplication,
    QObject,
    QScroller,
    QScrollerProperties,
    Qt,
    QTableView,
    QWidget,
    QWindow,
)

from ..config import on
from ..core import guard
from .flicks import coast
from .listtaps import ListTaps
from .scrollpaint import repaint_when_still

DONE = "kcTouchScroll"
OPT_OUT = "kioku_no_touch_scroll"  # for add-ons: a view that handles drags itself

THIN_BARS = """
QScrollBar:vertical { width: 5px; background: transparent; margin: 2px 1px; }
QScrollBar:horizontal { height: 5px; background: transparent; margin: 1px 2px; }
QScrollBar::handle { background: rgba(128, 128, 128, 0.55); border-radius: 2px; }
QScrollBar::handle:vertical { min-height: 28px; }
QScrollBar::handle:horizontal { min-width: 28px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: none; background: none; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
"""


# --- the feel -------------------------------------------------------------------------------------------------------


def _properties() -> QScrollerProperties:
    p = QScrollerProperties()
    metric, overshoot = QScrollerProperties.ScrollMetric, QScrollerProperties.OvershootPolicy
    # seconds: a press reaches the view after this long without a drag (a tap selects)
    p.setScrollMetric(metric.MousePressEventDelay, 0.12)
    # metres: with 2 mm a quick tap whose finger rolled a little was taken for a drag and did nothing, and at 3 mm a
    # finger notices the wait before the list begins to move
    p.setScrollMetric(metric.DragStartDistance, 0.0022)
    p.setScrollMetric(metric.DecelerationFactor, 0.2)
    p.setScrollMetric(metric.MaximumVelocity, 0.6)
    p.setScrollMetric(metric.AxisLockThreshold, 0.6)
    # no bounce: Qt overshoots by moving the whole viewport by fractions of a point, which on the phone's 3x screen
    # leaves rows of unpainted pixels (black hairlines under the title bar and below a page's end)
    p.setScrollMetric(metric.VerticalOvershootPolicy, overshoot.OvershootAlwaysOff)
    p.setScrollMetric(metric.HorizontalOvershootPolicy, overshoot.OvershootAlwaysOff)
    return p


def set_defaults() -> None:
    """The same feel for every scroller made from now on. Qt's defaults, which Kioku's Preferences pages would have,
    hold a press 0.25 s and need a 5 mm drag before scrolling."""
    if on("scrolling"):
        QScrollerProperties.setDefaultScrollerProperties(_properties())
    else:
        QScrollerProperties.unsetDefaultScrollerProperties()


# --- one view -------------------------------------------------------------------------------------------------------


def _is_web_view(w: QObject) -> bool:
    return any(c.__name__ == "QWebEngineView" for c in type(w).__mro__)


def _wanted(area: QAbstractScrollArea) -> bool:
    if area.property(DONE) or area.property(OPT_OUT) or area.objectName() == "kiokuTabStrip":  # (Kioku's own swipes)
        return False
    viewport = area.viewport()
    if viewport is None or QScroller.hasScroller(viewport):
        return False
    parent = area.parentWidget()
    while parent is not None:
        if _is_web_view(parent):
            return False
        parent = parent.parentWidget()
    return True


def enable(area: QAbstractScrollArea) -> None:
    area.setProperty(DONE, True)
    viewport = area.viewport()
    if isinstance(area, QAbstractItemView):
        area.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        area.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        # dragging rows (to reorder) would fight the scrolling
        if area.dragDropMode() == QAbstractItemView.DragDropMode.InternalMove:
            area.setProperty(OPT_OUT, True)
            return
        viewport.installEventFilter(ListTaps(area))
    QScroller.grabGesture(viewport, QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    scroller = QScroller.scroller(viewport)
    if scroller is not None:
        scroller.setScrollerProperties(_properties())
    coast(area)
    hide_bars(area)


def hide_bars(area: QAbstractScrollArea) -> None:
    """A view that scrolls by swipe shows no bar at its side, as Kioku's own pages do. A table of data (the browser's
    cards and notes) keeps a thin one: it shows where in a long list you are, and a drag on it moves through thousands
    of rows at once."""
    if isinstance(area, QTableView):
        for bar in (area.verticalScrollBar(), area.horizontalScrollBar()):
            if bar is not None and not bar.styleSheet():
                bar.setStyleSheet(THIN_BARS)
        return
    off = Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    area.setVerticalScrollBarPolicy(off)
    area.setHorizontalScrollBarPolicy(off)


# --- every view -----------------------------------------------------------------------------------------------------


@guard.safe(None)
def _look_at(area: QAbstractScrollArea) -> None:
    if _wanted(area):
        enable(area)
    coast(area)  # (Kioku's own scrollers too)
    repaint_when_still(area)


def scan(root: QWidget) -> None:
    """Give every scrollable view in a window (shown or not yet) drag scrolling. Views made later in a window that is
    already in front are found the next time a window comes to the front."""
    if not on("scrolling"):
        return
    try:
        areas = root.findChildren(QAbstractScrollArea)
    except RuntimeError:  # the window is being deleted
        return
    if isinstance(root, QAbstractScrollArea):
        areas.append(root)
    for area in areas:
        _look_at(area)


def _window_activated(window: QWindow | None) -> None:
    """A window came to the front (opened, or back from a dialog)."""
    if window is not None:
        for widget in QApplication.topLevelWidgets():
            if widget.windowHandle() is window:
                scan(widget)
                return


def _start() -> None:
    """Not an application-wide event filter, which would run Python for every Qt event (paints, timers, touches):
    windows are scanned when they come to the front, which is when their views exist."""
    import aqt

    set_defaults()
    app: Any = QApplication.instance()
    if app is not None:
        app.focusWindowChanged.connect(_window_activated)
        if aqt.mw is not None:
            scan(aqt.mw)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
