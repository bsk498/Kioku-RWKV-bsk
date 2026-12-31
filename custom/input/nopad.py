"""No number pad until a number field is tapped (`no_auto_pad`; no row of its own: off only with All Phone Changes).

Anki's dialogs put the focus in their first number box when they open (Custom Study's spin box, Set Due Date, a deck's
limits…); on a phone the focus brings up the keyboard, which covers half the window before anything was asked for. When
the focus lands in a number box that wasn't tapped, it is taken away again, so the pad stays down. A tap on the box
still focuses it and brings the pad up. Text fields (a deck's name, a search) are left as they are: typing is what
they're for.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard

SLOP = 6  # px around the box that still count as on it


def _number_box(widget: Any) -> Any:
    """The spin box a focus widget belongs to (its line edit, or itself)."""
    from aqt.qt import QAbstractSpinBox, QObject

    for w in (widget, QObject.parent(widget)):  # (an add-on's own `parent` may hide it)
        if isinstance(w, QAbstractSpinBox):
            return w
    return None


def _tapped(box: Any) -> bool:
    """The focus came from a finger on the box: one down, or one just lifted from it. iOS's Qt gives the focus as the
    finger lifts (QStyleHints.setFocusOnTouchRelease), when no button is down any more."""
    from aqt.qt import QApplication, QCursor, Qt

    if QApplication.mouseButtons() != Qt.MouseButton.NoButton:
        return True
    # where Qt last had the finger: the press before this focus, wherever on the box it was
    at = box.mapFromGlobal(QCursor.pos())
    return box.rect().adjusted(-SLOP, -SLOP, SLOP, SLOP).contains(at)


@guard.safe(None)
def _focus_changed(_old: Any, new: Any) -> None:
    if new is None or not on("no_auto_pad"):
        return
    from aqt.qt import QGuiApplication

    box = _number_box(new)
    if box is None or _tapped(box):
        return
    new.clearFocus()
    pad = QGuiApplication.inputMethod()
    if pad is not None:
        pad.hide()


def _start() -> None:
    from aqt.qt import QApplication

    app: Any = QApplication.instance()
    if app is not None:
        app.focusChanged.connect(_focus_changed)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
