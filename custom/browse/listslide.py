"""How far the columns of Browse's list are moved sideways (browselist.py): the list's own bar across, whose range is
what doesn't fit. The first column stays.

Qt moves that bar for reasons of its own as well: to a chosen card's first column after each tap, and a step at a time
while a finger that goes up or down isn't quite straight. Here only a swipe across moves it, and a swipe goes one way,
up and down or sideways, until the finger lifts.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QEvent, QObject, QPointF, QRectF, QScroller, QSizeF

from ..core import guard
from .listplaces import LEFT, RIGHT


class Slide(QObject):
    def __init__(self, fit: Any) -> None:
        super().__init__(fit.view)
        self.fit, self.view, self.port = fit, fit.view, fit.view.viewport()
        self.across, self.down = fit.view.horizontalScrollBar(), fit.view.verticalScrollBar()
        self.x = 0
        self.mine = self.asking = False
        self.way = ""  # "x" or "y", from a swipe's first step
        self.scroller: Any = None
        self.port.installEventFilter(self)
        self.across.valueChanged.connect(self.moved)
        self.across.rangeChanged.connect(self.ranged)

    def on(self) -> bool:
        return bool(self.fit.listed and self.fit.places.over)

    # --- moved by the kit -------------------------------------------------------------------------------------------

    def go(self, x: int) -> None:
        x = max(0, min(int(x), self.fit.places.over))
        if x != self.x:
            self.x = x
            self.shown()
        if self.across.value() != min(x, self.across.maximum()):
            self.across.setValue(x)  # (as far as it goes yet: Qt learns of wider columns later, then `ranged`)

    def shown(self) -> None:
        self.port.update()  # (Qt has moved what was drawn, the first column with it)
        self.fit.line.names.update()

    def sees(self, column: Any) -> bool:
        return self.x <= column.x - LEFT and column.x + column.wide <= self.x + self.port.width()

    def show(self, column: Any) -> None:
        """This column whole in sight."""
        wide = self.port.width()
        if column.x < self.x + LEFT:
            self.go(column.x - LEFT)
        elif column.x + column.wide + RIGHT > self.x + wide:
            self.go(column.x + column.wide + RIGHT - wide)

    # --- what Qt does with the bar ---------------------------------------------------------------------------------

    @guard.safe(None)
    def moved(self, value: int) -> None:
        if not self.fit.listed:
            return
        if self.mine or self.way == "x" and self.glides():
            self.x = value
            self.shown()
            return
        stays = min(self.x, self.across.maximum())
        if value != stays:
            self.across.setValue(stays)
            self.shown()

    @guard.safe(None)
    def ranged(self, _least: int, _most: int) -> None:
        if self.fit.listed:
            self.go(self.x)

    # --- a finger --------------------------------------------------------------------------------------------------

    @guard.safe(None)
    def turned(self, state: Any) -> None:
        if state == QScroller.State.Pressed and self.way and self.on():  # (a finger on a list that still coasts)
            self.way = ""
            self.ask()
        elif state == QScroller.State.Inactive and not self.glides():  # (glide.py stops Qt's and goes on by itself)
            self.way = ""

    def glides(self) -> bool:
        glide = getattr(self.view, "_kc_glide", None)
        return glide is not None and glide.going

    def ask(self) -> None:
        """The scroller learns anew where it may go."""
        self.asking = True
        try:
            self.scroller.resendPrepareEvent()
        finally:
            self.asking = False

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.Paint:
            self.fit.list_rows.begin()
        elif kind == QEvent.Type.Resize:
            self.fit.later()
        elif kind == QEvent.Type.ScrollPrepare and self.on():
            self._prepare(evt)
            return True
        elif kind == QEvent.Type.Scroll and self.on() and self.scroller is not None:
            self._scroll(evt)
            return True
        return False

    def _prepare(self, evt: Any) -> None:
        """Where a swipe may go: anywhere at first, then only the way it began."""
        if self.scroller is None:
            self.scroller = QScroller.scroller(self.port)
            self.scroller.stateChanged.connect(self.turned)
        if not self.asking:
            self.way = ""
        x, y = self.across.value(), self.down.value()
        evt.setViewportSize(QSizeF(self.port.size()))
        evt.setContentPos(QPointF(x, y))
        left, wide = (x, 0) if self.way == "y" else (0, self.across.maximum())
        top, high = (y, 0) if self.way == "x" else (0, self.down.maximum())
        evt.setContentPosRange(QRectF(left, top, wide, high))
        evt.accept()

    def _scroll(self, evt: Any) -> None:
        to = evt.contentPos()
        x, y = to.x() - self.across.value(), to.y() - self.down.value()
        begins = not self.way and self.scroller.state() == QScroller.State.Dragging and (x or y)
        if begins:
            self.way = "x" if abs(x) > abs(y) else "y"
        self.mine = True
        try:
            if self.way == "x":
                self.across.setValue(round(to.x()))
            else:
                self.down.setValue(round(to.y()))
        finally:
            self.mine = False
        if begins:
            self.ask()
        evt.accept()
