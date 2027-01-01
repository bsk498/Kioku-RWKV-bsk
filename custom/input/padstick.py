"""A D-pad that the controller reports as its right stick.

Some small controllers have a D-pad and no sticks, and send it as whichever stick is chosen on them. As the left one it
works: Kioku takes that for the D-pad. The right one only scrolls, up and down. So the D-pad's other two directions did
nothing, and Controls… didn't hear any of the four, because Kioku leaves the right stick out there.

Here such a stick is the D-pad everywhere: in Controls…, while studying, in lists and in menus. What scrolls a card goes
on evenly while it is held, as it did (Kioku's own D-pad moves the card a part of the screen at a time).

A D-pad is known by its values: each direction is there at once, and stays the same until it is let go. A stick passes
through the values between, and is Kioku's again from the first of them on, until a controller connects. The first push
of a controller waits a moment for the next value: a stick pushed fast can be far out at once, and would press a button.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import guard, patch
from . import padzoom

logger = logging.getLogger(__name__)

REST = 0.15  # below this an axis is at rest (iOS's middle isn't always 0)
SAME = 0.02


@dataclass
class _Stick:
    at: tuple[float, float] = (0.0, 0.0)  # the last report
    real: bool | None = None  # a stick, or False: a D-pad. None: it hasn't been pushed yet
    size: float = 0.0  # how far it is pushed now, as a D-pad
    first: tuple[float, float] | None = None  # the first push, as a D-pad's, until it has waited


_s = _Stick()


def _is_stick(x: float, y: float) -> bool:
    from kioku.gamepad import STICK_THRESHOLD

    was, now = _s.at, (x, y)
    between = any(REST < abs(v) < STICK_THRESHOLD for v in now)
    pushed = [[abs(v) > REST for v in at] for at in (was, now)]
    moved = pushed[0] == pushed[1] and any(abs(a - b) > SAME for a, b in zip(was, now, strict=True) if abs(b) > REST)
    return between or (moved and was[0] * x >= 0 and was[1] * y >= 0)


def _told(x: float, y: float) -> None:
    """Once for each controller, in the log: how its right stick is taken, and why."""
    what = "a stick" if _s.real else "a D-pad"
    logger.info("controller: the right stick is %s (%.2f, %.2f after %.2f, %.2f)", what, x, y, *_s.at)


def _press(pads: Any, x: float, y: float) -> None:
    _s.size = max(abs(x), abs(y)) if max(abs(x), abs(y)) > REST else 0.0
    pads.axes("hat", x, y)
    _glide(pads)


@guard.safe(None)
def _land(pads: Any, stick: _Stick) -> None:
    """The first push has waited, or the next value is a D-pad's too."""
    first, stick.first = stick.first, None
    if first is not None and stick is _s:
        _press(pads, *first)


def _let_go(pads: Any) -> None:
    """What was pressed as a D-pad's goes up, before Kioku has the stick again."""
    _s.first = None
    if _s.size:
        _s.size = 0.0
        padzoom.forget("hat")
        pads.axes("hat", 0.0, 0.0)


def _glide(pads: Any) -> None:
    """The card scrolls for as long as a direction that scrolls is held, with Kioku's own timer for the right stick."""
    down, up = (
        any(pads._down(name) and pads.action_for(name) == action for name in padzoom.DIRECTIONS)
        for action in ("scroll-down", "scroll-up")
    )
    speed = 0.0 if pads.capture is not None else (down - up) * _s.size
    pads._scroll_speed = speed
    if not speed:
        pads._scroller.stop()
    elif not pads._scroller.isActive():
        pads._scroller.start()


def install() -> None:
    from aqt.qt import QTimer

    from kioku import gamepad

    @patch.around(gamepad.Gamepads, "axes")
    def axes(plain: Any, self: Any, stick: str, x: float, y: float) -> None:
        if stick != "right" or not on("enabled"):
            if stick == "right":
                _let_go(self)  # (All Changes went off while it was held)
            plain(self, stick, x, y)
            return
        first = False
        if not _s.real and max(abs(x), abs(y)) > REST:
            first = _s.real is None
            _s.real = _is_stick(x, y)
            if first or _s.real:
                _told(x, y)
            if _s.real:
                _let_go(self)
        _s.at = (x, y)
        if _s.real is not False:
            plain(self, stick, x, y)
        elif first:
            _s.first = (x, y)
            QTimer.singleShot(padzoom.LANDS_MS, lambda stick=_s: _land(self, stick))
        else:
            _land(self, _s)  # (let go sooner than it waits: a short tap)
            _press(self, x, y)

    @patch.around(gamepad.Actions, "run")
    def run(plain: Any, self: Any, action: str) -> None:
        if not (action in padzoom.SCROLLING and _s.size and gamepad._target_window() is _main()):
            plain(self, action)  # (else `_glide` scrolls)

    @patch.around(gamepad.Gamepads, "connected")
    def connected(plain: Any, self: Any, ident: str, name: str, is_on: bool) -> None:
        global _s
        if not (is_on and _s.size):  # (a second one connects while it is held: it is still to be let go)
            _s = _Stick()
        plain(self, ident, name, is_on)


def _main() -> Any:
    import aqt

    return aqt.mw
