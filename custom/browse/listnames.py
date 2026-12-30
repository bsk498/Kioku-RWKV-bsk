"""The names of the columns over Browse's list (browselist.py), each where its values are.

A tap on one sorts by it, a hold asks which columns there are, and a finger that moves takes the columns sideways."""

from __future__ import annotations

from typing import Any

from aqt.qt import QColor, QPainter, QPoint, QRect, QRectF, Qt, QTimer, QWidget

from ..core import guard
from ..core.state import is_night
from ..ui import look, menus, textsize
from .listplaces import LEFT, RIGHT
from .listsort import choices, sort_by

HEAD = 28  # the names' line
HOLD_MS, SLOP = 450, 14


class Names(QWidget):
    def __init__(self, fit: Any) -> None:
        super().__init__()
        self.fit = fit
        self.setFixedHeight(textsize.px(HEAD))
        self.setAccessibleName("Columns")
        self.pressed: tuple[float, int] | None = None  # (where the finger came down, the columns' place then)
        self.moving = False
        self.wait = QTimer(self)
        self.wait.setSingleShot(True)
        self.wait.setInterval(HOLD_MS)
        self.wait.timeout.connect(self.held)

    def left(self) -> int:
        return self.fit.view.viewport().x()

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        places = self.fit.places
        c = look.palette(is_night())
        p = QPainter(self)
        p.fillRect(QRectF(LEFT, self.height() - 1, self.width() - LEFT - RIGHT, 1), QColor(c["sep"]))
        p.setFont(places.fonts[2])
        wide = self.fit.view.viewport().width()
        p.setClipRect(QRect(self.left() + LEFT - 4, 0, wide - LEFT + 4, self.height()))
        shift = self.fit.slide.x - self.left()
        for column in places.columns:
            p.setPen(QColor(c["accent" if column.sorted else "sub"]))
            text = places.sizes[2].elidedText(column.name, Qt.TextElideMode.ElideRight, column.wide)
            p.drawText(QRect(column.x - shift, 0, column.wide, self.height() - 2), column.side, text)
        p.end()

    @guard.safe(None)
    def mousePressEvent(self, evt: Any) -> None:  # noqa: N802
        self.pressed, self.moving = (evt.position().x(), self.fit.slide.x), False
        self.wait.start()

    @guard.safe(None)
    def mouseMoveEvent(self, evt: Any) -> None:  # noqa: N802
        if self.pressed is None:
            return
        by = evt.position().x() - self.pressed[0]
        if not self.moving and abs(by) > SLOP:
            self.moving = True
            self.wait.stop()
            self.pressed = (evt.position().x(), self.fit.slide.x)
        elif self.moving:
            self.fit.slide.go(self.pressed[1] - round(by))

    @guard.safe(None)
    def mouseReleaseEvent(self, evt: Any) -> None:  # noqa: N802
        pressed, self.pressed = self.pressed, None
        self.wait.stop()
        near = self.rect().adjusted(0, -SLOP, 0, SLOP)
        if pressed is None or self.moving or not near.contains(evt.position().toPoint()):
            return
        column = self.fit.places.hit(int(evt.position().x()) - self.left() + self.fit.slide.x)
        if column is not None:
            sort_by(self.fit.browser, column.key)

    @guard.safe(None)
    def held(self) -> None:
        self.pressed = None
        menus.show(self, choices(self.fit.browser), self.mapToGlobal(QPoint(LEFT, self.height())))
        if menus._open:
            # (menutouch.py: this finger picks nothing, however it trembles)
            menus._open[0].setProperty("kcHeld", True)
