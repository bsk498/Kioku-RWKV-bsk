"""What the timer shows, in order: the fields on it first (− takes one off, ≡ moves it), then the rest (+ puts one at
the end)."""

from __future__ import annotations

from aqt.qt import QEvent, QPainter, QPoint, QScrollArea, Qt, QVBoxLayout, QWidget, pyqtSignal

from .. import config
from ..device import TOUCH
from .controls import RoundButton, centred
from .glyphs import paint_glyph
from .palette import Palette, faded
from .rows import Row, Section
from .sizes import GAP, PAD, ROW_H

# each field's name here, and what it shows
FIELD_INFO = {
    "elapsed": ("Elapsed", "Time since this session started"),
    "remaining": ("Time Left", "Estimate to finish today's cards"),
    "eta": ("Finish Time", "Clock time you should be done (ETA)"),
    "total": ("Projected Total", "Elapsed plus time left"),
    "done": ("Cards Done", "Answers this session"),
    "pace": ("Pace", "Average seconds per card"),
    "cpm": ("Cards per Minute", "Cards done over the whole session, breaks included"),
    "retention": ("Retention", "Reviews passed this session"),
    "retention_today": ("Retention Today", "Reviews passed across today's sessions"),
    "goal": ("Daily Goal", "Minutes studied against your goal"),
    "today": ("Studied Today", "Total study time today"),
    "today_cards": ("Answers Today", "Cards answered today"),
    "streak": ("Streak", "Days in a row you've studied"),
    "left": ("Cards Left", "Cards still in the queue"),
    "card": ("This Card", "Time on this card against its prediction"),
    "rwkvp": ("Recall, This Card", "RWKV's chance you remember it (R)"),
    "avgp": ("Average Recall", "Mean R of the cards still to come"),
    "pagain": ("Chance of Again", "RWKV's P(Again) for this card"),
    "pred": ("Predicted Pass", "Chance you pass this card, fitted to your answers"),
    "load": ("Card Load Time", "From your answer to the next card on screen"),
    "refresh": ("Queue Refresh Time", "How long RWKV took to re-sort the queue"),
}


class FieldRow(Row):
    def __init__(self, pal: Palette, editor: FieldsEditor, key: str):
        self.key = key
        title, sub = FIELD_INFO[key]
        self.button = RoundButton(pal)
        self.handle = DragHandle(pal, self, editor)
        super().__init__(title, control=self.handle, sub=sub, icon=self.button)
        self.layout().setContentsMargins(PAD, 6, 6, 6)
        self.button.clicked.connect(lambda _=False: editor.toggle(self))
        self.included = False

    def include(self, on: bool) -> None:
        self.included = on
        self.button.adding = not on
        self.button.setToolTip("Take off the timer" if on else "Show on the timer")
        self.button.update()
        self.handle.setVisible(on)


class DragHandle(QWidget):
    """Three short lines at the right of a field: drag it to move the field.

    A finger's drag comes as touch events, which the handle takes itself: Qt then makes no mouse events of them, so
    the page's swipe scrolling, which follows the mouse, doesn't move the page instead of the field."""

    def __init__(self, pal: Palette, row: FieldRow, editor: FieldsEditor):
        super().__init__()
        self.pal = pal
        self.row = row
        self.editor = editor
        self.setFixedSize(44 if TOUCH else 30, ROW_H - 8)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setToolTip("Drag to change the order")
        self.setAccessibleName("Drag to change the order")
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)

    def event(self, e):
        kind = e.type()
        if kind == QEvent.Type.TouchBegin:
            self.editor.drag_begin(self.row)
        elif kind == QEvent.Type.TouchUpdate:
            if e.points():
                self.editor.drag_move(self.row, e.points()[0].globalPosition().toPoint())
        elif kind in (QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            self.editor.drag_end(self.row)
        else:
            return super().event(e)
        e.accept()
        return True

    def paintEvent(self, e) -> None:
        paint_glyph(QPainter(self), "grip", centred(self, 16), faded(self.pal.sub, 0.85))

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.editor.drag_begin(self.row)
            e.accept()

    def mouseMoveEvent(self, e) -> None:
        if e.buttons() & Qt.MouseButton.LeftButton:
            self.editor.drag_move(self.row, e.globalPosition().toPoint())

    def mouseReleaseEvent(self, e) -> None:
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.editor.drag_end(self.row)


class FieldsEditor(QWidget):
    changed = pyqtSignal()

    def __init__(self, pal: Palette):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(GAP)
        self.on = Section(
            pal, "On the Timer", "Shown left to right, or top to bottom when stacked. Drag ≡ to change the order."
        )
        self.off = Section(pal, "More Fields")
        self.none = Row("Nothing on the timer yet. Add a field below.")
        self.none.title.setObjectName("rtValue")
        self.on.add(self.none)
        v.addWidget(self.on)
        v.addWidget(self.off)
        self.rows = {key: FieldRow(pal, self, key) for key in config.FIELDS}
        self._dragging = False
        self._moved = False
        self.set_value([])

    def _included(self) -> list[FieldRow]:
        return [row for row in self.on.group.rows() if row is not self.none]

    def value(self) -> list[str]:
        return [row.key for row in self._included()]

    def set_value(self, keys: list[str]) -> None:
        for row in self.rows.values():
            self.on.group.take(row)
            self.off.group.take(row)
        for key in keys:
            if key in self.rows:
                self._put(self.rows[key], self.on)
        for key, row in self.rows.items():
            if key not in keys:
                self._put(row, self.off)
        self._tidy()

    def _put(self, row: FieldRow, section: Section, at: int = -1) -> None:
        section.group.add(row, at)
        row.include(section is self.on)

    def _tidy(self) -> None:
        shown = len(self._included())
        self.none.setVisible(not shown)
        self.off.setVisible(shown < len(self.rows))

    def toggle(self, row: FieldRow) -> None:
        if row.included:
            self.on.group.take(row)
            order = list(self.rows)  # back to its usual place among the others
            before = sum(1 for other in self.off.group.rows() if order.index(other.key) < order.index(row.key))
            self._put(row, self.off, before)
        else:
            self.off.group.take(row)
            self._put(row, self.on)
        self._tidy()
        self.changed.emit()

    def drag_begin(self, row: FieldRow) -> None:
        self._dragging, self._moved = True, False
        row.lifted = True
        self.on.group.update()

    def drag_move(self, row: FieldRow, at: QPoint) -> None:
        """at: where the pointer is on the screen."""
        if not self._dragging:
            return
        group, rows = self.on.group, self._included()
        y = group.mapFromGlobal(at).y()
        others = [other for other in rows if other is not row]
        place = next((i for i, other in enumerate(others) if y < other.geometry().center().y()), len(others))
        if place != rows.index(row):
            group.take(row)
            group.add(row, place + 1)  # after the "nothing yet" row
            group.v.activate()
            self._moved = True
        self._keep_in_sight(at)

    def _keep_in_sight(self, at: QPoint) -> None:
        area = self.parentWidget()
        while area is not None and not isinstance(area, QScrollArea):
            area = area.parentWidget()
        if area is not None:
            inside = area.widget().mapFromGlobal(at)
            area.ensureVisible(inside.x(), inside.y(), 0, 36)

    def drag_end(self, row: FieldRow) -> None:
        row.lifted = False
        self.on.group.update()
        if self._dragging and self._moved:
            self.changed.emit()
        self._dragging = False
