"""The quiet sign that Browse is still looking for cards (browseopen.py): a thin line along the list's top with a short
piece that goes to and fro. Quick searches never show it. With iOS's Reduce Motion the line stands still."""

from __future__ import annotations

import sys
from typing import Any

from aqt.qt import QColor, QEasingCurve, QPainter, QRectF, Qt, QTimer, QVariantAnimation, QWidget

from ..core import guard
from ..core.state import is_night

SOON = 300  # ms
HIGH = 2  # points
PIECE = 0.3  # of the width
THERE_AND_BACK = 1800  # ms


def _still() -> bool:
    if sys.platform != "ios":
        return False
    import ctypes

    asked = ctypes.CDLL(None).UIAccessibilityIsReduceMotionEnabled
    asked.restype = ctypes.c_bool
    return bool(asked())


class Sign(QWidget):
    def __init__(self, view: Any) -> None:
        super().__init__(view)
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName("Searching")
        self.at: float | None = None  # where the piece is, 0 to 1; None: the whole line
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(SOON)
        self.timer.timeout.connect(self.come)
        self.moves = QVariantAnimation(self)
        self.moves.setDuration(THERE_AND_BACK)
        self.moves.setKeyValues([(0.0, 0.0), (0.5, 1.0), (1.0, 0.0)])
        self.moves.setEasingCurve(QEasingCurve.Type.Linear)
        self.moves.setLoopCount(-1)
        self.moves.valueChanged.connect(self.move_piece)
        self.hide()

    def soon(self) -> None:
        """(One search after another: from the first one on.)"""
        if self.isHidden() and not self.timer.isActive():
            self.timer.start()

    def gone(self) -> None:
        self.timer.stop()
        self.moves.stop()
        self.hide()

    @guard.safe(None)
    def come(self) -> None:
        at = self.view.viewport().geometry()
        self.setGeometry(at.x(), at.y(), at.width(), HIGH)
        self.at = None if _still() else 0.0
        self.raise_()
        self.show()
        if self.at is not None:
            self.moves.start()

    @guard.safe(None)
    def move_piece(self, value: Any) -> None:
        self.at = float(value)
        self.update()

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        from ..ui import look

        c = look.palette(is_night())
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(c["sep"] if self.at is not None else c["accent"]))
        if self.at is not None:
            wide = self.width() * PIECE
            p.fillRect(QRectF(self.at * (self.width() - wide), 0, wide, self.height()), QColor(c["accent"]))
        p.end()
