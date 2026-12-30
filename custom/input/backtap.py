"""Back answers the first tap.

- A window's title bar: its whole left end is Back's, not only the chevron's own 44 px, a little of the strip above it
  as well, and so is a lift up to SLOP away.
- The swipe back from the screen's edge (edgeback.py): a tap that starts at the very edge and slides a few points begins
  a swipe, which takes the touch away from the chevron and is then too short to go back. `edge_tap()` treats it as the
  tap it was (☰ in the main window too).
"""

from __future__ import annotations

from functools import cache
from typing import Any

from ..core import guard

ZONE = 84  # px from the left the bar gives to Back
ABOVE = 16  # px over the bar, under the status bar
SLOP = 40  # px a finger may slide before it isn't a tap


@cache
def _class() -> Any:
    from aqt.qt import QEvent, QObject, Qt

    kinds, left_button = QEvent.Type, Qt.MouseButton.LeftButton
    presses = (kinds.MouseButtonPress, kinds.MouseButtonDblClick)

    class BackTap(QObject):
        """On a title bar, its Back button and its window."""

        def __init__(self, bar: Any, button: Any) -> None:
            super().__init__(bar)
            self.bar, self.button = bar, button
            self.start: Any = None  # where the finger came down, while it is Back's

        def on_zone(self, x: float, y: float) -> bool:
            """(x, y), in the bar's own coordinates, is Back's."""
            left = self.button.x()
            end = max(ZONE + max(0, left - 8), left + self.button.width())
            beside = getattr(self.bar, "_kc_left", None)  # (Browse's sidebar button, navbar.to_left)
            return -ABOVE <= y < self.bar.height() and x < (end if beside is None else min(end, beside.x() - 2))

        def usable(self) -> bool:
            return self.button.isVisible() and self.button.isEnabled() and self.bar.isVisible()

        def near(self, event: Any) -> bool:
            d = event.globalPosition() - self.start
            return abs(d.x()) <= SLOP and abs(d.y()) <= SLOP

        @guard.safe(False)
        def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
            kind = event.type()
            if kind in presses:
                return self.pressed(obj, event)
            if self.start is None:
                return False
            if kind == kinds.MouseMove:
                self.button.setDown(self.near(event))
                return True
            if kind == kinds.MouseButtonRelease:
                tapped = self.near(event)
                self.start = None
                self.button.setDown(False)
                if tapped and self.usable():
                    self.button.clicked.emit(False)
                return True
            return False

        def pressed(self, obj: Any, event: Any) -> bool:
            if event.button() != left_button or not self.usable():
                return False
            at = event.globalPosition()
            here = self.bar.mapFromGlobal(at)
            if obj is not self.button and not self.on_zone(here.x(), here.y()):
                self.start = None
                return False
            self.start = at
            self.button.setDown(True)
            event.accept()
            return True

    return BackTap


@guard.safe(None)
def attach(bar: Any, button: Any) -> None:
    """Once a bar; a second call only follows a button that changed."""
    made = getattr(bar, "_kc_back_tap", None)
    if made is not None:
        if made.button is not button:
            made.button = button
            button.installEventFilter(made)
        return
    made = bar._kc_back_tap = _class()(bar, button)
    for widget in (bar, button, bar.window()):
        widget.installEventFilter(made)


def edge_tap(x: float, y: float) -> str:
    """A tap the edge swipe took, at (x, y) in the main window's points: what it did."""
    import aqt
    from aqt.qt import QPointF, QWidget

    from ..bars import topbar
    from ..ui import nativeprompt
    from . import touch

    if nativeprompt.up():
        return ""
    mw = aqt.mw
    front = touch._front_window()
    at = mw.mapToGlobal(QPointF(x, y))
    if front is not None and front is not mw:
        for bar in front.findChildren(QWidget, "kiokuTitleBar"):
            made = getattr(bar, "_kc_back_tap", None)
            here = bar.mapFromGlobal(at)
            if made is not None and made.usable() and made.on_zone(here.x(), here.y()):
                made.button.clicked.emit(False)
                return "back"
        return ""
    top = getattr(mw, "toolbarWeb", None)
    if top is not None and top.isVisible() and top.height() > 8:
        here = top.mapFromGlobal(at)
        if -4 <= here.y() < top.height() + 4 and here.x() < 56:
            topbar.show_menus()
            return "menu"
    return ""
