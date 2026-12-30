"""A finger on a menu: the first tap always runs its row, and a long list follows the finger.

- Taps. Qt closes a menu without running the row when a press lands within about 10 px of the press before it (on a
  desktop, the click that opened the menu). A list that takes a menu's place has its Back row right where the last tap
  was, so every second tap in one place would be lost. The menu's presses are handled here instead, and the row is run
  through Qt's own Return key, so QMenu.exec() still returns it.
- Long lists. A list taller than the screen is drawn once, whole, and moved under the finger to the pixel, with a flick
  that slows down and a soft stop at the ends. (Qt's own scrolling goes by whole rows, each step laid out and drawn
  again.) A menu in Anki's own look (`round_menus` off) keeps Qt's, turned by the drag.
- A swipe to the right goes back to the list before.

One event filter a menu, made as it first opens (`attach`, from menus' wrapper). Rows that leave the menu open
(switches, text size) are asked first: `stay_open(menu, function)`.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QApplication,
    QEvent,
    QKeyEvent,
    QObject,
    QPoint,
    QPointF,
    QRect,
    Qt,
    QTimer,
    QWheelEvent,
)

from ..core import guard
from . import menupanel, menuplace
from .look import ROUND, SHADOW

SLOP = 8  # px before a press in a long list is a scroll
BACK_START, BACK_GO = 24, 60  # px to the right: a swipe back begins, counts
FRICTION = 3.2  # a flick's speed falls by e this many times a second
FRAME_MS = 8
STOP = 14  # px a second: the flick has ended
ROW = 44  # px for one step of a mouse wheel


def stay_open(menu: Any, takes: Callable[[Any], bool]) -> None:
    """takes(action) runs a tapped row that leaves menu open, and says whether it did. A menu that is filled again gives
    the same function of its new filling: it takes the place of the last one."""
    kept = getattr(menu, "_kc_stay", None)
    if kept is None:
        kept = menu._kc_stay = []
    name = getattr(takes, "__qualname__", None)
    kept[:] = [t for t in kept if name is None or getattr(t, "__qualname__", None) != name] + [takes]


@guard.safe()
def attach(menu: Any) -> None:
    """menu is about to open, dressed already. The filter installed last is asked first, so it goes in again at each
    opening, after the panel's: asked before it, the panel's would draw a long list in its first place at every frame,
    whatever the finger did."""
    touch = getattr(menu, "_kc_touch", None)
    if touch is None:
        touch = menu._kc_touch = Touch(menu)
        menu.aboutToHide.connect(touch.closed)
    menu.removeEventFilter(touch)
    menu.installEventFilter(touch)
    touch.opened()


@guard.safe()
def back(menu: Any, func: Callable[[], Any] | None) -> None:
    """What a swipe to the right runs (None: no list before this one)."""
    menu._kc_back = func


class Touch(QObject):
    """The finger on one menu."""

    PRESSES = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick)
    CHANGES = (
        QEvent.Type.ActionChanged,
        QEvent.Type.ActionAdded,
        QEvent.Type.ActionRemoved,
        QEvent.Type.Resize,
    )

    def __init__(self, menu: Any) -> None:
        super().__init__(menu)
        self.menu = menu
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(FRAME_MS)
        self.timer.timeout.connect(self.coast)
        self.asked = False  # (a look at the list is on its way)
        self.reset()
        menu.hovered.connect(self.keyed)

    def reset(self) -> None:
        self.tall = False  # taller than the screen: drawn and moved here
        self.rowwise = False  # taller than the screen in Anki's own menu look: Qt scrolls it, by rows
        self.content: Any = None  # the whole list, drawn once
        self.drawn = 0  # the menu's width as it was drawn; 0 when a row has changed since
        self.rows: list[Any] = []  # (rect in the whole list, action)
        self.offset = self.speed = self.then = 0.0  # (then: when the flick last moved it)
        self.down = self.scrolling = self.swiping = False
        self.held: Any = None
        self.x0 = self.y0 = self.last = 0.0
        self.samples: list[tuple[float, float]] = []  # (when, y) of the last tenth of a second

    # opening and closing ------------------------------------------------------------------------

    def opened(self) -> None:
        self.reset()
        self.soon()

    def soon(self) -> None:
        if not self.asked:
            self.asked = True
            QTimer.singleShot(0, self.measure)

    def closed(self) -> None:
        self.timer.stop()
        self.reset()

    @guard.safe()
    def measure(self) -> None:
        """On screen, and again when a row or the size changes: inside the screen, and is the list taller than its
        panel?"""
        self.asked = False
        menu = self.menu
        if not menu.isVisible():
            return
        if menu.property(ROUND) is not True:
            self.rowwise = menu.sizeHint().height() > menu.height() + 1
            return
        menuplace.keep_safe(menu)
        if menu.sizeHint().height() > menu.height() + 1:
            if self.content is None or self.drawn != menu.width():  # (not for a new height, which keep_safe gives it)
                self.drawn = menu.width()
                self.content, self.rows = menupanel.whole_list(menu) or (None, [])
            self.tall = self.content is not None
            if self.tall:
                menu.setActiveAction(None)
                if not self.down and not self.timer.isActive():
                    self.offset = min(max(0.0, self.offset), self.most())
                menu.update()
        elif self.tall:
            self.tall, self.content, self.rows, self.offset = False, None, [], 0.0
            menu.update()

    # where things are ---------------------------------------------------------------------------

    def room(self) -> QRect:
        """Where rows can be touched."""
        return menupanel.panel_rect(self.menu) if self.menu.property(ROUND) is True else self.menu.rect()

    def most(self) -> float:
        """The furthest the list scrolls."""
        if not self.rows:
            return 0.0
        whole = self.content.height() / self.content.devicePixelRatio() - 2 * SHADOW
        return max(0.0, whole - self.room().height())

    def row_at(self, x: float, y: float) -> Any:
        """The row under the finger, if it can be tapped."""
        at = QPoint(int(x), int(y))
        if not self.tall:
            action = self.menu.actionAt(at)
        elif self.room().contains(at):
            down = QPoint(int(x), int(y + self.offset))
            action = next((a for rect, a in self.rows if rect.contains(down)), None)
        else:
            action = None
        return action if action is not None and not action.isSeparator() and action.isEnabled() else None

    def hold(self, action: Any) -> None:
        """This row pressed, or none."""
        if action is self.held:
            return
        self.held = action
        if self.tall:
            self.menu.update()
        else:
            self.menu.setActiveAction(action)

    @guard.safe()
    def keyed(self, action: Any) -> None:
        """A row chosen with the controller or a keyboard, in a list drawn here: shown so, and brought into view."""
        rect = next((r for r, a in self.rows if a is action), None) if self.tall and not self.down else None
        if rect is not None:
            room = self.room()
            self.held = action
            self.scroll_to(min(max(self.offset, rect.bottom() - room.bottom()), rect.top() - room.top()))

    # the finger ---------------------------------------------------------------------------------

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.Paint:
            if self.tall:
                menupanel.paint_list(self.menu, self.content, self.rows, self.offset, self.held, self.most())
            return self.tall
        if kind in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonRelease):
            if not self.down:  # (a finger that was down as the menu opened; kcHeld: it opened it, and picks nothing)
                return bool(self.menu.property("kcHeld"))
            at = evt.position()
            (self.moved if kind == QEvent.Type.MouseMove else self.lifted)(at.x(), at.y())
            return True
        if kind in self.PRESSES:
            at = evt.position()
            if not self.room().contains(at.toPoint()):
                return False  # outside: the menu closes
            self.menu.setProperty("kcHeld", None)
            self.pressed(at.x(), at.y())
            return True
        if kind == QEvent.Type.Wheel and self.tall:
            self.scroll_to(self.offset - evt.angleDelta().y() / 120 * ROW)
            return True
        if kind in self.CHANGES:
            if kind != QEvent.Type.Resize:
                self.drawn = 0
            self.soon()
        return False

    def pressed(self, x: float, y: float) -> None:
        moving = self.timer.isActive()
        self.timer.stop()
        self.down, self.scrolling, self.swiping = True, moving, False
        self.x0, self.y0, self.last = x, y, y
        self.samples = [(time.monotonic(), y)]
        if not moving:  # (a finger that stops a flick picks nothing)
            self.hold(self.row_at(x, y))

    def moved(self, x: float, y: float) -> None:
        dx, dy = x - self.x0, y - self.y0
        if self.swiping:
            return
        can_go_back = getattr(self.menu, "_kc_back", None) is not None
        if can_go_back and not self.scrolling and dx >= BACK_START and dx > 2 * abs(dy):
            self.swiping = True
            self.hold(None)
        elif self.rowwise:
            self.by_rows(y)
        elif not self.tall:
            self.hold(self.row_at(x, y))
        elif self.scrolling:
            self.follow(y)
        elif abs(dy) >= max(SLOP, abs(dx)):
            self.scrolling = True
            self.last = y
            self.hold(None)

    def follow(self, y: float) -> None:
        """The list under the finger; past an end it gives less."""
        now = time.monotonic()
        self.samples = [s for s in self.samples if now - s[0] < 0.1] + [(now, y)]
        step, self.last = self.last - y, y
        over = self.offset < 0 or self.offset > self.most()
        self.offset += step * (0.4 if over else 1.0)
        self.menu.update()

    def by_rows(self, y: float) -> None:
        """Qt's own scrolling of a long menu, turned by the drag."""
        if not self.scrolling:
            if abs(y - self.y0) < SLOP:
                return
            self.scrolling = True
            self.hold(None)
        row = max(20, self.menu.actionGeometry(self.menu.actions()[0]).height())
        steps = int((self.last - y) / row)
        self.last -= steps * row
        at = QPointF(self.menu.rect().center())
        for _ in range(abs(steps)):
            QApplication.sendEvent(
                self.menu,
                QWheelEvent(
                    at,
                    QPointF(self.menu.mapToGlobal(at.toPoint())),
                    QPoint(),
                    QPoint(0, -120 if steps > 0 else 120),
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                    Qt.ScrollPhase.NoScrollPhase,
                    False,
                ),
            )

    def lifted(self, x: float, y: float) -> None:
        self.down = False
        if self.scrolling:
            self.scrolling = False
            if not self.rowwise:
                self.flick()
        elif self.swiping:
            self.swiping = False
            func = getattr(self.menu, "_kc_back", None)
            if x - self.x0 >= BACK_GO and func is not None:
                self.menu.close()
                QTimer.singleShot(0, func)
        else:
            action = self.row_at(x, y)
            self.hold(None if self.tall else action)
            if action is not None:
                self.run(action)

    def run(self, action: Any) -> None:
        """A tapped row: one that leaves the menu open, or through the Return key."""
        menu = self.menu
        for takes in getattr(menu, "_kc_stay", ()):
            if takes(action):
                self.hold(None)
                menu.update()
                return
        menu.setActiveAction(action)
        for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if kind == QEvent.Type.KeyPress or menu.isVisible():
                QApplication.sendEvent(menu, QKeyEvent(kind, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))

    # scrolling on -------------------------------------------------------------------------------

    def scroll_to(self, offset: float) -> None:
        self.offset = min(max(0.0, offset), self.most())
        self.menu.update()

    def flick(self) -> None:
        """The finger is up: the list goes on at its speed, or back from past an end."""
        first, final = self.samples[0], self.samples[-1]
        took, since = final[0] - first[0], time.monotonic() - final[0]
        self.speed = (first[1] - final[1]) / took if took > 0.004 and since < 0.08 else 0.0
        if abs(self.speed) > STOP or not 0 <= self.offset <= self.most():
            self.then = time.monotonic()
            self.timer.start()
        else:
            self.menu.update()  # (the scroll mark goes)

    @guard.safe()
    def coast(self) -> None:
        now = time.monotonic()
        dt, self.then = min(0.05, now - self.then), now
        end = min(max(0.0, self.offset), self.most())
        if self.offset != end:  # past an end: back to it
            self.speed *= math.exp(-30 * dt)
            self.offset = end + (self.offset + self.speed * dt - end) * math.exp(-14 * dt)
            if abs(self.offset - end) < 0.5:
                self.offset, self.speed = end, 0.0
        else:
            self.speed *= math.exp(-FRICTION * dt)
            self.offset += self.speed * dt
        if abs(self.speed) < STOP and 0 <= self.offset <= self.most():
            self.speed = 0.0
            self.timer.stop()
        self.menu.update()
