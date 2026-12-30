"""A game controller held turned, a quarter to the left, so that A is at the top (`pad_turned`; Settings › Gestures ›
Gamepad).

What is → on the controller is at the top then, and ← at the bottom. Here every direction becomes the one it is in the
hand, before Kioku looks up what it does: in reviews, lists, menus and Controls… alike, for the D-pad, the left stick
(Kioku takes it for the D-pad) and the right one, which scrolls. The buttons' own names stay, and nothing that is saved
changes.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import patch

IN_HAND = {"Right": "Up", "Down": "Right", "Left": "Down", "Up": "Left"}  # on the controller: as it is held

_down: dict[tuple[str, str], str] = {}  # (source, on the controller): what it went down as


def in_hand(name: str) -> str:
    return IN_HAND.get(name, name) if on("pad_turned") else name


def install() -> None:
    from kioku import gamepad

    @patch.around(gamepad.Gamepads, "button")
    def button(plain: Any, self: Any, name: str, pressed: bool, source: str = "button") -> None:
        # (it comes up as what it went down as, also if the switch was changed meanwhile: else it would stay held. A
        # stick tells of all four each time: one that wasn't down has nothing to let go)
        key = (source, name)
        held = _down.setdefault(key, in_hand(name)) if pressed else _down.pop(key, None)
        if held is not None:
            plain(self, held, pressed, source)

    @patch.around(gamepad.Gamepads, "axes")
    def axes(plain: Any, self: Any, stick: str, x: float, y: float) -> None:
        if stick == "right" and on("pad_turned"):  # (the left one comes to `button` as directions)
            x, y = y, -x
        plain(self, stick, x, y)
