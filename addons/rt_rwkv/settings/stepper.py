"""A number with iOS's − | + capsule beside it. The number can also be typed."""

from __future__ import annotations

from aqt.qt import (
    QAbstractButton,
    QAbstractSpinBox,
    QFontMetrics,
    QHBoxLayout,
    QPainterPath,
    QRectF,
    QSizePolicy,
    QSpinBox,
    Qt,
    QWidget,
    pyqtSignal,
)

from ..device import TOUCH
from .controls import capsule, centred, font, painter
from .glyphs import paint_glyph
from .palette import Palette, faded
from .sizes import CTRL_H, STEP_W, TEXT


class _Number(QSpinBox):
    """The wheel scrolls the page, not whatever number happens to be under the pointer."""

    def __init__(self, lo: int, hi: int, suffix: str):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setObjectName("rtSpin")
        self.setRange(lo, hi)
        self.setSuffix(suffix)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setFrame(False)

    def wheelEvent(self, e) -> None:
        e.ignore()


class _Half(QAbstractButton):
    """One half of the capsule, − or +. Pressed, it darkens; held, it goes on."""

    def __init__(self, pal: Palette, left: bool):
        super().__init__()
        self.pal = pal
        self.left = left
        self.setFixedSize(STEP_W // 2, CTRL_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("Decrease" if left else "Increase")
        self.setAutoRepeat(True)
        self.setAutoRepeatDelay(350)
        self.setAutoRepeatInterval(60)

    def paintEvent(self, e) -> None:
        p = painter(self)
        w, h = float(self.width()), float(self.height())
        if self.isDown() and self.isEnabled():
            half = QPainterPath()
            half.addRect(QRectF(0, 0, w, h))
            p.fillPath(capsule(QRectF(0 if self.left else -h, 0, w + h, h)).intersected(half), faded(self.pal.fg, 0.12))
        color = self.pal.fg if self.isEnabled() else faded(self.pal.fg, 0.25)
        glyph = "minus" if self.left else "plus"
        paint_glyph(p, glyph, centred(self, 15 if TOUCH else 11), color, 2.0 if TOUCH else 1.8)


class Stepper(QWidget):
    changed = pyqtSignal()

    def __init__(self, pal: Palette, lo: int, hi: int, step: int = 1, suffix: str = ""):
        super().__init__()
        self.pal = pal
        self.step = step
        self.spin = _Number(lo, hi, suffix)
        self.spin.setFixedWidth(QFontMetrics(font(self, TEXT)).horizontalAdvance(f"{hi}{suffix}") + 8)
        self.spin.setFixedHeight(CTRL_H)
        self.minus, self.plus = _Half(pal, True), _Half(pal, False)
        self.minus.clicked.connect(lambda: self._bump(-1))
        self.plus.clicked.connect(lambda: self._bump(1))
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self.spin)
        h.addSpacing(10 if TOUCH else 8)
        h.addWidget(self.minus)
        h.addWidget(self.plus)
        self.setFixedHeight(CTRL_H)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.spin.valueChanged.connect(self._stepped)
        self._ends()

    def _bump(self, way: int) -> None:
        """To the next multiple of the step: 7, with a step of 5, goes to 10 or back to 5."""
        v, s = self.spin.value(), self.step
        self.spin.setValue((v // s + 1) * s if way > 0 else -((-v) // s + 1) * s)

    def _ends(self) -> None:
        self.minus.setEnabled(self.spin.value() > self.spin.minimum())
        self.plus.setEnabled(self.spin.value() < self.spin.maximum())

    def _stepped(self, *_) -> None:
        self._ends()
        self.changed.emit()

    def value(self) -> int:
        return self.spin.value()

    def set_value(self, v: int) -> None:
        self.spin.setValue(int(v))

    def paintEvent(self, e) -> None:
        p = painter(self, 0.5)
        p.fillPath(capsule(QRectF(self.minus.x(), 0, STEP_W, CTRL_H)), self.pal.field)
        tall = CTRL_H * 0.56
        p.fillRect(QRectF(self.plus.x() - 0.5, (CTRL_H - tall) / 2, 1, tall), self.pal.divider)
