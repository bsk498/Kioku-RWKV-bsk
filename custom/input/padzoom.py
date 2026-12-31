"""The D-pad makes a card larger and smaller: while studying, → is a step more of Text Size, ← a step less, as the ⋯
menu's Larger Text and Smaller Text are (review/cardtext.py). On the question and on the answer; held down it goes on.

Kioku's gamepad has no such action, so two are added to its list. Controls… shows them beside the scroll ones and can
change them, and Restore Defaults has them. Which two directions they are on is padbindings.zoom_beside's: the ones
that don't scroll.

The left stick comes as the same directions. Pushed up or down to scroll, it nearly always leans to a side as well: it
zooms only when it is pushed sideways at least CLEARLY times as far as up or down. A controller that reports its D-pad
as a stick has the other axis at 0. And a D-pad's ↑ under a thumb that rolls onto → scrolls on: while a direction that
scrolls is down, one that zooms does nothing until it is let go. A thumb that lands on both closes either of them first,
so one that zooms waits LANDS_MS for the other before it acts; let go sooner, it acts then. A stick that goes to a side
first and then up or down only scrolls too.

With All Changes off as Kioku starts, the two actions aren't there. Kioku drops an action it doesn't know as it reads
its settings, so it would lose their buttons the next time it saves: they are written along with the rest then.
"""

from __future__ import annotations

import dataclasses
import logging
from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.state import reviewing
from . import padturn

logger = logging.getLogger(__name__)

IN, OUT = "kc-zoom-in", "kc-zoom-out"
LABELS = {IN: "Zoom in (larger text)", OUT: "Zoom out (smaller text)"}
BUTTONS = {IN: "Right", OUT: "Left"}  # as Restore Defaults has them (↑ and ↓ scroll there)
SCROLLING = ("scroll-up", "scroll-down")
ACROSS, ALONG = ("Right", "Left"), ("Up", "Down")  # two directions that zoom in and out, or scroll up and down
DIRECTIONS = (*ALONG, *ACROSS)
CLEARLY = 2.0
LANDS_MS = 40

_waiting: set[tuple[str, str]] = set()  # (source, direction): went down while the card scrolled, and is still down
_landing: dict[tuple[str, str], object] = {}  # the same: that press, not passed on yet


# --- the two actions ------------------------------------------------------------------------------------------------


def known() -> bool:
    from kioku import gamepad

    return IN in gamepad.ACTION_BY_ID


@guard.safe(None)
def register() -> None:
    """Before anything reads what is saved: Kioku drops what isn't in its list."""
    from kioku import gamepad

    if not on("enabled") or known():
        return
    gamepad.REPEATING.update(LABELS)
    ids = [action.id for action in gamepad.ACTIONS]
    at = ids.index(SCROLLING[-1]) + 1 if SCROLLING[-1] in ids else len(ids)
    ours = [gamepad.Action(action, label, (gamepad.REVIEW,)) for action, label in LABELS.items()]
    gamepad.ACTIONS[at:at] = ours
    gamepad.ACTION_BY_ID.update({action.id: action for action in ours})


def _kept(gamepad: Any, meta: Any, settings: Any) -> dict[str, list[str]]:
    """The buttons that are saved for actions this Kioku doesn't know, but for those with another job since."""
    saved = (meta or {}).get(gamepad.META_KEY)
    saved = saved.get(gamepad.REVIEW) if isinstance(saved, dict) else None
    if known() or not isinstance(saved, dict):
        return {}
    return {
        action: [item for item in map(str, saved[action]) if settings.owner(gamepad.REVIEW, item) is None]
        for action in LABELS
        if isinstance(saved.get(action), list)
    }


@guard.safe("")
def told() -> str:
    """What the D-pad does while studying, for Settings; "" where Controls… has it some other way. In words: an arrow is
    the controller's own there, which is another direction for one held turned (padturn.py)."""
    from kioku import gamepad

    pads = gamepad.instance()
    if pads is None or not known():
        return ""

    def do(names: tuple[str, str], actions: tuple[str, ...]) -> bool:
        sides = (gamepad.QUESTION, gamepad.ANSWER)
        return all(pads.settings.action_for(gamepad.REVIEW, n, s) == a for n, a in zip(names, actions) for s in sides)

    for scroll, zoom in ((ALONG, ACROSS), (ACROSS, ALONG)):
        if do(scroll, SCROLLING) and do(zoom, tuple(LABELS)):
            up, down, larger, smaller = (name.lower() for name in (*scroll, *zoom))
            return (
                f"While you study, {up} and {down} on the D-pad scroll the card, and {larger} and {smaller} make its "
                "text larger and smaller, as you hold it. "
            )
    return ""


# --- what they do ---------------------------------------------------------------------------------------------------


def _zoom(action: str) -> None:
    from ..review import cardtext

    cardtext.step(cardtext.STEP if action == IN else -cardtext.STEP)


def _zooms(pads: Any, name: str) -> bool:
    return name in DIRECTIONS and pads.action_for(name) in LABELS


def _scrolls_on(pads: Any, name: str) -> bool:
    """name, which would zoom, goes down while a direction that scrolls is held."""
    held = [other for other in DIRECTIONS if other != name and pads._down(other)] if name in DIRECTIONS else []
    return bool(held) and _zooms(pads, name) and any(pads.action_for(o) in SCROLLING for o in held)


def _without_lean(pads: Any, x: float, y: float) -> tuple[float, float]:
    """The left stick, but for a push to a side that is no clear one and would zoom."""
    from kioku.gamepad import STICK_THRESHOLD

    def leans(name: str, this: float, other: float) -> bool:
        if not STICK_THRESHOLD <= abs(this) < CLEARLY * abs(other):
            return False  # (nearly always: then nothing is looked up)
        return pads.action_for(padturn.in_hand(name)) in LABELS

    across, along = leans("Right" if x > 0 else "Left", x, y), leans("Down" if y > 0 else "Up", y, x)
    return 0.0 if across else x, 0.0 if along else y


def install() -> None:
    from aqt import gui_hooks
    from aqt.qt import QTimer

    from kioku import gamepad

    @patch.around(gamepad.Actions, "run")
    def run(plain: Any, self: Any, action: str) -> None:
        if action not in LABELS:
            plain(self, action)
        elif on("enabled") and reviewing():
            _zoom(action)

    @patch.around(gamepad.Gamepads, "button")
    def button(plain: Any, self: Any, name: str, pressed: bool, source: str = "button") -> None:
        # (inside padturn's: the names are as the controller is held)
        key = (source, name)

        @guard.safe(None)
        def landed(press: object) -> None:
            if _landing.get(key) is press:  # (else let go since, or the card scrolls)
                del _landing[key]
                plain(self, name, True, source)

        if not pressed:
            _waiting.discard(key)
            if _landing.pop(key, None):  # (a short tap)
                plain(self, name, True, source)
            plain(self, name, False, source)
            return
        if key in _waiting or key in _landing:
            return
        if _scrolls_on(self, name):
            _waiting.add(key)
            return
        if not self._down(name) and _zooms(self, name):
            _landing[key] = press = object()
            QTimer.singleShot(LANDS_MS, lambda: landed(press))
            return
        plain(self, name, True, source)
        for other in [k for k in _landing if _scrolls_on(self, k[1])]:
            del _landing[other]
            _waiting.add(other)

    @patch.around(gamepad.Gamepads, "connected")
    def connected(plain: Any, self: Any, ident: str, name: str, is_on: bool) -> None:
        if not is_on:  # (what was held on it never comes up)
            _landing.clear()
            _waiting.clear()
        plain(self, ident, name, is_on)

    @patch.around(gamepad.Gamepads, "axes")
    def axes(plain: Any, self: Any, stick: str, x: float, y: float) -> None:
        if stick in ("left", "hat"):
            upright = _without_lean(self, x, y)
            if upright != (x, y):  # (a side that turned out to be a lean wasn't tapped: it isn't to act as it goes)
                for key in [k for k in _landing if k[0] == stick]:
                    del _landing[key]
            x, y = upright
        plain(self, stick, x, y)

    @patch.around(gamepad, "save_settings")
    def save_settings(plain: Any, pm: Any, settings: Any) -> None:
        kept = _kept(gamepad, pm.meta, settings)
        if kept:
            review = {**settings.bindings.get(gamepad.REVIEW, {}), **kept}
            settings = dataclasses.replace(settings, bindings={**settings.bindings, gamepad.REVIEW: review})
        plain(pm, settings)

    # (last: where an update moved one of these, the actions aren't there either)
    gui_hooks.main_window_did_init.append(register)
