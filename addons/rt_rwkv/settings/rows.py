"""The groups of rows a page is made of.

A row that keeps a setting has value(), set_value() and the signal changed (after a value the person gave it).
"""

from __future__ import annotations

from aqt.qt import (
    QBrush,
    QHBoxLayout,
    QLabel,
    QPainter,
    QPen,
    QRectF,
    Qt,
    QVBoxLayout,
    QWidget,
    pyqtSignal,
)

from ..device import TOUCH
from .controls import KeyFocus, Segmented, Switch, capsule
from .palette import Palette, mix
from .sizes import HEAD_TOP, PAD, RADIUS, ROW_H
from .stepper import Stepper


def restyled(widget: QWidget) -> None:
    """The style sheet applied again, after a name or a property its rules look at has changed."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


class Row(KeyFocus, QWidget):
    """One line of a group: an optional icon, a name with an optional second line under it, and a control at the right.
    A clickable row is pressed as a whole."""

    clicked = pyqtSignal()

    def __init__(
        self,
        title: str = "",
        control: QWidget | None = None,
        sub: str = "",
        icon: QWidget | None = None,
        clickable: bool = False,
    ):
        super().__init__()
        self.pressed = False
        self.lifted = False  # while it is dragged
        self.clickable = clickable
        self.control = control
        self.inset = PAD  # where the hairline under it starts
        h = QHBoxLayout(self)
        h.setContentsMargins(PAD, 6, PAD, 6)
        h.setSpacing(12 if TOUCH else 10)
        if icon is not None:
            h.addWidget(icon, 0, Qt.AlignmentFlag.AlignVCenter)
            self.inset += icon.width() + h.spacing()
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(2 if TOUCH else 1)
        self.title = QLabel(title)
        self.title.setObjectName("rtTitle")
        self.title.setWordWrap(TOUCH)  # or a long name makes the page wider than a phone's screen
        text.addStretch(1)
        text.addWidget(self.title)
        if sub:
            below = QLabel(sub)
            below.setObjectName("rtSub")
            below.setWordWrap(True)
            text.addWidget(below)
        text.addStretch(1)
        h.addLayout(text, 1)
        if control is not None:
            h.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setMinimumHeight(ROW_H)
        if clickable:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def _press(self, on: bool) -> None:
        self.pressed = on
        self._focus_changed()

    def _focus_changed(self) -> None:
        if self.parentWidget() is not None:
            self.parentWidget().update()  # the group paints what is behind the row

    def mousePressEvent(self, e) -> None:
        if self.clickable and e.button() == Qt.MouseButton.LeftButton:
            self._press(True)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseReleaseEvent(self, e) -> None:
        if self.clickable and self.pressed:
            self._press(False)
            if self.rect().contains(e.position().toPoint()):
                self.clicked.emit()
            e.accept()
        else:
            super().mouseReleaseEvent(e)

    def keyPressEvent(self, e) -> None:
        if self.clickable and e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
        else:
            super().keyPressEvent(e)


class SwitchRow(Row):
    changed = pyqtSignal()

    def __init__(self, pal: Palette, title: str, icon: QWidget | None = None):
        self.switch = Switch(pal)
        self.switch.setAccessibleName(title)
        super().__init__(title, control=self.switch, icon=icon)
        self.switch.toggled.connect(self.changed)

    def value(self) -> bool:
        return self.switch.isChecked()

    def set_value(self, on) -> None:
        self.switch.setChecked(bool(on))


class StepperRow(Row):
    changed = pyqtSignal()

    def __init__(self, pal: Palette, title: str, lo: int, hi: int, step: int = 1, suffix: str = ""):
        stepper = Stepper(pal, lo, hi, step, suffix)
        super().__init__(title, control=stepper)
        self.value, self.set_value = stepper.value, stepper.set_value
        stepper.changed.connect(self.changed)


class SegmentedRow(Row):
    changed = pyqtSignal()

    def __init__(self, pal: Palette, title: str, options: list[tuple[str, str]]):
        segments = Segmented(pal, options)
        super().__init__(title, control=segments)
        self.value, self.set_value = segments.value, segments.set_value
        segments.changed.connect(self.changed)


class Group(QWidget):
    """A rounded card of rows, with a hairline between one row and the next that starts where the row's text does."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.v.setSpacing(0)

    def add(self, row: Row, at: int = -1) -> Row:
        self.v.insertWidget(at, row)
        self.update()
        return row

    def take(self, row: Row) -> None:
        self.v.removeWidget(row)
        self.update()

    def rows(self) -> list[Row]:
        return [self.v.itemAt(i).widget() for i in range(self.v.count())]

    def shown(self) -> list[Row]:
        return [row for row in self.rows() if not row.isHidden()]

    def _behind(self, row: Row):
        if row.lifted:
            return self.pal.lift
        if row.pressed:
            return self.pal.pressed
        if row.clickable and row.ring():
            return mix(self.pal.accent, self.pal.card, 0.10)
        return None

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # a single short row is a card with half-circle ends on the phone, as iOS 26 draws it
        radius = min(RADIUS, self.height() / 2)
        card = capsule(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius)
        p.fillPath(card, self.pal.card)
        p.save()
        p.setClipPath(card)
        hair = max(0.5, 1.0 / max(1.0, self.devicePixelRatioF()))
        rows = self.shown()
        for row in rows:
            place = QRectF(row.geometry())
            behind = self._behind(row)
            if behind is not None:
                p.fillRect(place, QBrush(behind))
            if row is not rows[-1]:
                line = QRectF(
                    place.left() + row.inset, place.bottom() + 1 - hair, place.width() - row.inset - PAD, hair
                )
                p.fillRect(line, self.pal.sep)
        p.restore()
        if not TOUCH:  # a computer's grouped boxes keep a faint outline
            p.setPen(QPen(self.pal.line, 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(card)


class Section(QWidget):
    """A group with a small grey heading above it and a note below, both optional."""

    def __init__(self, pal: Palette, header: str = "", note: str = ""):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.header = None
        if header:
            self.header = QLabel(header)
            self.header.setObjectName("rtHeader")
            self.header.setContentsMargins(PAD, HEAD_TOP, PAD, 7)
            v.addWidget(self.header)
        self.group = Group(pal)
        v.addWidget(self.group)
        self.note = QLabel(note)
        self.note.setObjectName("rtNote")
        self.note.setWordWrap(True)
        self.note.setContentsMargins(PAD, 7, PAD, 0)
        # In the layout before it is shown or hidden: a widget shown while it has no parent is a window of its own, and
        # Kioku fits a window to the phone's screen, with a title bar.
        v.addWidget(self.note)
        self.note.setVisible(bool(note))

    def add(self, row: Row) -> Row:
        return self.group.add(row)

    def set_note(self, text: str, warn: bool = False) -> None:
        self.note.setText(text)
        self.note.setProperty("warn", warn)
        restyled(self.note)
        self.note.setVisible(bool(text))
