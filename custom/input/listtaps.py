"""What a touch does in a Qt list that scrolls by drag: a tap selects, a swipe selects nothing, and a press held still
picks the row, or drags the picked cards to a deck (carddrag.py).
"""

from __future__ import annotations

from typing import Any, NamedTuple

from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QEvent,
    QItemSelectionModel,
    QMouseEvent,
    QObject,
    QPointF,
    QScroller,
    Qt,
    QTimer,
)

from ..config import on
from ..core import guard

LONG_PRESS_MS = 450
SLOP = 10
TAP_SLOP = 14  # points: a finger that rolls less is still a tap (a scroll begins there, DragStartDistance)

PRESS, MOVE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove
RELEASE = QEvent.Type.MouseButtonRelease


class _Held(NamedTuple):
    """The press the finger began with."""

    local: Any
    everywhere: Any
    button: Any
    buttons: Any
    modifiers: Any

    def from_here(self, event: Any) -> float:
        """How far the finger is from there."""
        d = event.position() - self.local
        return max(abs(d.x()), abs(d.y()))


class ListTaps(QObject):
    """On a list's viewport. QScroller hands a press over after a moment, before it knows whether the finger will
    scroll. This holds it until the finger lifts: where it came down, the list gets the press and the release, a tap;
    anywhere else, nothing. In a list that allows several selected rows, a press held still toggles the row under the
    finger (Ctrl-click), since a drag no longer selects several."""

    def __init__(self, view: QAbstractItemView) -> None:
        super().__init__(view)
        self.view = view
        self.held: _Held | None = None
        self.fired = False  # the hold picked its row
        self.gone = False  # the finger moved on: nothing of this touch is the list's
        self.replaying = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(LONG_PRESS_MS)
        self.timer.timeout.connect(self._pick)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        kind = event.type()
        if self.replaying:
            return False
        if kind == MOVE:
            return self._moved(event)
        if kind == PRESS:
            return self._pressed(event)
        if kind == RELEASE:
            return self._released(event)
        return False

    def _pressed(self, event: Any) -> bool:
        self.held, self.fired, self.gone = None, False, False
        self.timer.stop()
        if event.button() != Qt.MouseButton.LeftButton or self.view.window().windowType() == Qt.WindowType.Popup:
            return False  # (a drop-down's list picks as the finger moves over it)
        at, everywhere = QPointF(event.position()), QPointF(event.globalPosition())
        self.held = _Held(at, everywhere, event.button(), event.buttons(), event.modifiers())
        mode = QAbstractItemView.SelectionMode
        if on("long_press_select") and self.view.selectionMode() in (mode.ExtendedSelection, mode.MultiSelection):
            self.timer.start()
        return True

    def _moved(self, event: Any) -> bool:
        if self.held is None:
            return self.gone
        far = self.held.from_here(event)
        if self.fired:
            self._carry(event, far)
            return True
        if far > SLOP:
            self.timer.stop()
            if self.view.dragEnabled():  # rows that are moved by dragging them: the view's own from here
                held, self.held = self.held, None
                self._replay(PRESS, held)
                return False
        if far > TAP_SLOP:
            self.held, self.gone = None, True
        return True

    def _carry(self, event: Any, far: float) -> None:
        """The row is picked and the finger moves on: cards on their way to a deck. The view hears nothing of it: a
        press would drop the rows the hold has just picked."""
        from ..browse import carddrag

        pos = event.globalPosition().toPoint()
        if carddrag.active() or (far > SLOP and carddrag.begin(self.view, self._row())):
            carddrag.move(pos)

    def _released(self, event: Any) -> bool:
        self.timer.stop()
        if self.fired:  # the long press was the action
            from ..browse import carddrag

            if carddrag.active():
                carddrag.drop()
            self.fired, self.held = False, None
            return True
        held, self.held = self.held, None
        gone, self.gone = self.gone, False
        if held is None:
            return gone
        if held.from_here(event) <= TAP_SLOP:  # (a scroll that begins: QScroller lets go far away)
            self._replay(PRESS, held)
            self._replay(RELEASE, held)  # on the same row
        return True

    def _replay(self, kind: Any, held: _Held) -> None:
        buttons = Qt.MouseButton.NoButton if kind == RELEASE else held.buttons
        event = QMouseEvent(kind, held.local, held.everywhere, held.button, buttons, held.modifiers)
        self.replaying = True
        try:
            # straight to the view: through QApplication the scroller would take the press again and hold it back
            self.view.viewportEvent(event)
        except (RuntimeError, TypeError):
            QApplication.sendEvent(self.view.viewport(), event)
        finally:
            self.replaying = False

    def _row(self) -> Any:
        assert self.held is not None
        return self.view.indexAt(self.held.local.toPoint())

    def _pick(self) -> None:
        if self.held is None:
            return
        index, model = self._row(), self.view.selectionModel()
        if not index.isValid() or model is None:
            return
        self.fired = True
        flags = QItemSelectionModel.SelectionFlag.Toggle
        if self.view.selectionBehavior() == QAbstractItemView.SelectionBehavior.SelectRows:
            flags |= QItemSelectionModel.SelectionFlag.Rows
        model.select(index, flags)
        # the finger is done: a small move after the hold would still scroll the list, and Qt puts the chosen rows back
        # as they were before the touch when that begins
        QScroller.scroller(self.view.viewport()).stop()
