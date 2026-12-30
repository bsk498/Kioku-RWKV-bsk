"""How a flicked Qt view runs out (`coast`), and swipe after swipe without double taps.

The iPhone's lists slow down by the same share every moment (UIScrollView's normal rate, 0.998 a millisecond), so a
flick goes half its speed's distance: 200 points at 400 a second. Qt slows down by the same amount every moment, so the
distance goes with the square of the speed: 64 points at 400 a second, stopped dead after a third of a second, and 4,900
at 3,500. With Qt's OutExpo curve and a deceleration in proportion to the finger's speed (COAST times it, 1/s), Qt's
sums come to iOS's.

On the phone glide.py then moves the view, with the screen's frames.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QEasingCurve,
    QScroller,
    QScrollerProperties,
    QTimer,
)

from ..config import on
from ..core import guard

COAST = 0.0863
COAST_MAX = 1.2  # metres a second at most: 0.6 (scrolling._properties) holds a fast flick back
COAST_REPEAT = 1.5  # a flick while the list still moves (Qt: 3 times the speed)
STILL = 0.001  # metres a second: a list that coasts faster only stops at a touch (Qt: 0.066)
DOUBLE_TAP_MS = 500  # this long after a scroll no two touches make a double tap


# --- no double taps while something moves ---------------------------------------------------------------------------


@dataclass
class _Moving:
    lists: dict[int, Callable[[], bool]] = field(default_factory=dict)  # a key: does it still move?
    interval: int = 0  # the app's double click interval, while ours is in its place
    timer: Any = None


_moving = _Moving()


def moves(key: int, still_does: Callable[[], bool]) -> None:
    """A list moves, until stands(key) or still_does() says no (or fails: the list was closed as it moved).

    A second swipe soon after the first, from the same spot, is a double tap to Qt, which no scroller follows: it
    selects a row and doesn't scroll. So from the first swipe that moves a list until it has been still for a moment
    each is one of its own."""
    _moving.lists[key] = still_does
    if not _moving.interval:
        _moving.interval = QApplication.doubleClickInterval()
        QApplication.setDoubleClickInterval(1)
    _look_later()


def stands(key: int) -> None:
    if _moving.lists.pop(key, None) is not None:
        _look_later()


def _look_later() -> None:
    if _moving.timer is None:
        _moving.timer = QTimer(QApplication.instance())
        _moving.timer.setSingleShot(True)
        _moving.timer.setInterval(DOUBLE_TAP_MS)
        _moving.timer.timeout.connect(_look)
    _moving.timer.start()


@guard.safe(None)
def _look() -> None:
    for key, still_does in list(_moving.lists.items()):
        try:
            if still_does():
                continue
        except RuntimeError:  # closed (its `destroyed` isn't asked, which could end the app: docs/ARCHITECTURE.md)
            pass
        del _moving.lists[key]
    if _moving.lists:
        _look_later()
    elif _moving.interval:
        QApplication.setDoubleClickInterval(_moving.interval)
        _moving.interval = 0


# --- the coasting ---------------------------------------------------------------------------------------------------

_held: dict[int, tuple[Any, ...]] = {}  # a scroller, what signals call for its list, and what has those signals


def hold(scroller: Any, *things: Any) -> None:
    """Kept here while the scroller lives. A function that only a signal holds, of something Qt made by itself, Python's
    garbage collection may clear while Qt goes on calling it: that ends the app as a window closes
    (docs/ARCHITECTURE.md)."""
    from PyQt6 import sip

    for key, kept in list(_held.items()):
        if sip.isdeleted(kept[0]):
            del _held[key]
    _held[id(scroller)] = (*_held.get(id(scroller), (scroller,)), *things)


def coast(area: Any) -> None:
    """area's flicks run out as the iPhone's own lists' do. Needs its scroller. The rate has to be in place when the
    finger lifts, so it follows the finger while it drags."""
    from . import glide

    viewport = area.viewport()
    if viewport is None or viewport.property("kcCoast") or not on("scrolling") or not QScroller.hasScroller(viewport):
        return
    viewport.setProperty("kcCoast", True)
    scroller = QScroller.scroller(viewport)
    metric, state = QScrollerProperties.ScrollMetric, QScroller.State
    p = scroller.scrollerProperties()
    p.setScrollMetric(metric.ScrollingCurve, QEasingCurve(QEasingCurve.Type.OutExpo))
    p.setScrollMetric(metric.MaximumVelocity, COAST_MAX)
    p.setScrollMetric(metric.AcceleratingFlickSpeedupFactor, COAST_REPEAT)
    p.setScrollMetric(metric.DecelerationFactor, COAST * 0.1)
    if isinstance(area, QAbstractItemView):
        p.setScrollMetric(metric.MaximumClickThroughVelocity, STILL)
    scroller.setScrollerProperties(p)

    @guard.safe(None)
    def changed(now: Any) -> None:
        if now == state.Dragging:
            moves(id(scroller), lambda: scroller.state() != state.Inactive)
        elif now == state.Inactive:
            stands(id(scroller))

    def moved(_value: int) -> None:
        try:
            if scroller.state() == state.Dragging:
                v = scroller.velocity()
                p.setScrollMetric(metric.DecelerationFactor, max(0.0005, COAST * max(abs(v.x()), abs(v.y()))))
                scroller.setScrollerProperties(p)
        except RuntimeError:  # the view is being deleted
            pass

    bars = area.verticalScrollBar(), area.horizontalScrollBar()
    hold(scroller, changed, moved, *bars)
    scroller.stateChanged.connect(changed)
    for bar in bars:
        bar.valueChanged.connect(moved)
    glide.attach(area)
