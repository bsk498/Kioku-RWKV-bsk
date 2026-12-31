"""What a touch does in a Qt list that scrolls by drag: a tap selects, a swipe selects nothing, and a press held still
picks the row, or drags the picked cards to a deck (carddrag.py). In Browse's list of cards a hold begins a choice of
several, and the taps after it add rows or take them away (browse/choosing.py, which such a view has as _kc_choosing).
There two quick taps are two taps, and a finger that is down as a new list comes has touched nothing.
"""

from __future__ import annotations

import contextlib
import time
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
LATE = 0.3  # s in which a press that QScroller held back has come (MousePressEventDelay, and some)

PRESS, MOVE = QEvent.Type.MouseButtonPress, QEvent.Type.MouseMove
RELEASE = QEvent.Type.MouseButtonRelease
AGAIN = QEvent.Type.MouseButtonDblClick  # (what Qt makes of the second of two presses soon after each other)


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
        self.until = 0.0  # a press that comes before this was made on the list from before
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(LONG_PRESS_MS)
        self.timer.timeout.connect(self._pick)
        if getattr(view, "_kc_choosing", None) is not None:
            view.model().modelReset.connect(self._anew)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        kind = event.type()
        if self.replaying:
            return False
        if kind == MOVE:
            return self._moved(event)
        if kind == PRESS or (kind == AGAIN and self._chooses()):
            return self._pressed(event)
        if kind == RELEASE:
            return self._released(event)
        return False

    def _chooses(self) -> bool:
        choosing = getattr(self.view, "_kc_choosing", None)
        return choosing is not None and choosing.on

    @guard.safe(None)
    def _anew(self) -> None:
        """Another card is under the finger than the one it was put on."""
        if self.fired or self.gone or not QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            return
        self.timer.stop()
        if self.held is None:  # (QScroller still has the press)
            self.until = time.monotonic() + LATE
        else:
            self.held, self.gone = None, True

    def _pressed(self, event: Any) -> bool:
        late, self.until = time.monotonic() < self.until, 0.0
        self.held, self.fired, self.gone = None, False, late
        self.timer.stop()
        if late:
            return True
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
            self._tap(held)
        return True

    def _tap(self, held: _Held) -> None:
        choosing = getattr(self.view, "_kc_choosing", None)
        if choosing is not None:
            held = held._replace(modifiers=choosing.keys(held.modifiers))
        with choosing.choice() if choosing is not None else contextlib.nullcontext():
            self._replay(PRESS, held)
            self._replay(RELEASE, held)  # on the same row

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
        choosing = getattr(self.view, "_kc_choosing", None)
        if choosing is not None:
            choosing.hold(index)
        else:
            self._toggle(model, index)
        # the finger is done: a small move after the hold would still scroll the list, and Qt puts the chosen rows back
        # as they were before the touch when that begins
        QScroller.scroller(self.view.viewport()).stop()

    def _toggle(self, model: Any, index: Any) -> None:
        flags = QItemSelectionModel.SelectionFlag.Toggle
        if self.view.selectionBehavior() == QAbstractItemView.SelectionBehavior.SelectRows:
            flags |= QItemSelectionModel.SelectionFlag.Rows
        model.select(index, flags)
