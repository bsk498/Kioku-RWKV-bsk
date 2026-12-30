"""A page that scrolls: a column of groups, in the middle once the window is wider than the column."""

from __future__ import annotations

from aqt.qt import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QScroller,
    QScrollerProperties,
    Qt,
    QVBoxLayout,
    QWidget,
)

from ..device import TOUCH
from ..kit import kit
from .palette import Palette
from .rows import Section
from .sizes import GAP, HEAD_TOP, MAX_W, PAD


def scroll_plainly(area: QScrollArea, body: QWidget) -> None:
    """The area scrolls body up and down, with nothing of its own drawn."""
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.viewport().setObjectName("rtViewport")
    body.setObjectName("rtPage")
    area.setWidget(body)
    if TOUCH:
        _swipe(area)


def _swipe(area: QScrollArea) -> None:
    """A finger's swipe scrolls it, with momentum and no bar at the side. Kioku's kit does this for the views it finds
    when a window opens; these are made later."""
    area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setProperty("kcTouchScroll", True)  # the kit then leaves it alone
    viewport = area.viewport()
    QScroller.grabGesture(viewport, QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    metric = QScrollerProperties.ScrollMetric
    still = QScrollerProperties.OvershootPolicy.OvershootAlwaysOff
    properties = QScrollerProperties()
    for name, value in (
        (metric.MousePressEventDelay, 0.12),  # a tap still reaches the row
        (metric.DragStartDistance, 0.002),
        (metric.DecelerationFactor, 0.2),
        (metric.MaximumVelocity, 0.6),
        (metric.AxisLockThreshold, 0.6),
        (metric.VerticalOvershootPolicy, still),
        (metric.HorizontalOvershootPolicy, still),
    ):
        properties.setScrollMetric(name, value)
    QScroller.scroller(viewport).setScrollerProperties(properties)
    kit("coast", area)  # a flick runs out as in the iPhone's own lists


class Page(QScrollArea):
    def __init__(self, pal: Palette, title: str, large: bool = False):
        """large: the list of pages, whose name is in large type, as on the first screen of iOS's settings."""
        super().__init__()
        self.pal = pal
        self.large = large
        self.first: Section | None = None
        body = QWidget()
        across = QHBoxLayout(body)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        column = QWidget()
        column.setMaximumWidth(MAX_W + 48)
        across.addStretch(1)
        across.addWidget(column, 1000)
        across.addStretch(1)
        self.column = QVBoxLayout(column)
        self.column.setSpacing(GAP)
        self.title = QLabel(title)
        self.title.setObjectName("rtLargeTitle" if large else "rtPageTitle")
        self.column.addWidget(self.title)
        scroll_plainly(self, body)

    def section(self, header: str = "", note: str = "") -> Section:
        section = Section(self.pal, header, note)
        self.column.addWidget(section)
        self.first = self.first or section
        return section

    def finish(self, wide: bool) -> None:
        """Once everything is on it."""
        self.column.addStretch(1)
        self.set_wide(wide)

    def set_wide(self, wide: bool) -> None:
        """wide: beside the list of pages, with its name on it; else under a header that says it."""
        narrow = not wide and not self.large
        self.title.setVisible(not narrow)
        if wide:
            self.column.setContentsMargins(24, 18, 24, 28)
        else:
            side = 16 if TOUCH else 12
            # a page's first group starts 16 px under the header on a phone, as on Kioku's settings pages
            top = 4 if self.large else (16 if TOUCH else 10)
            self.column.setContentsMargins(side, top, side, 28)
        if self.first is not None and self.first.header is not None:
            self.first.header.setContentsMargins(PAD, 10 if TOUCH and narrow else HEAD_TOP, PAD, 7)
