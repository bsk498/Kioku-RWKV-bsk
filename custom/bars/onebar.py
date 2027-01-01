"""One bar at the top of an iPad (`status_in_bar`; Phone › Top Bar): iOS's status bar goes, and the time, the network
and the battery stand in Kioku's own bar, as they do on an iPhone held sideways, where iOS hides its bar by itself.

iOS asks the app's view controller whether its bar is to be hidden; here the answer is yes while the switch is on, the
top bar has something to show in its place, and Kioku has the whole screen (in a window iOS's bar belongs to all that is
on the screen, and stays). Once it is hidden the pages begin ROOM points below the screen's edge: how much iOS itself
keeps free then is its own affair and differs between iPads, so the view controller is given the difference.

Asked again after a turn, another size, a return to the front and a change of the setting; nothing is timed beyond a
second look after each, as iOS can take a moment.
"""

from __future__ import annotations

import logging
import sys
from ctypes import c_bool
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import guard, objc, uikit
from ..core.state import in_front, watch_front, watch_screen
from . import batteryicon
from .timers import later

logger = logging.getLogger(__name__)

ROOM = 6  # points over the top bar's page
AGAIN_MS = 400


@dataclass
class _Bar:
    native: Any = None
    hides: bool = False  # what iOS is told
    given: float = 0.0  # points the view controller was given at the top


_s = _Bar()


class Native:
    """What is asked of iOS."""

    def __init__(self) -> None:
        import kioku_platform as platform
        from kioku_platform.webview import prop
        from rubicon.objc import ObjCClass
        from rubicon.objc.types import UIEdgeInsets

        self.platform, self.prop, self.Insets, self.Screen = platform, prop, UIEdgeInsets, ObjCClass("UIScreen")

    def whole_screen(self) -> bool:
        window = self.prop(self.platform.key_window(), "bounds").size
        screen = self.prop(self.prop(self.Screen, "mainScreen"), "bounds").size
        return abs(window.width - screen.width) < 1 and abs(window.height - screen.height) < 1

    def listen(self) -> bool:
        return objc.override(uikit.CONTROLLER, b"prefersStatusBarHidden", c_bool, (), _hidden)

    def ask(self) -> None:
        uikit._controller().setNeedsStatusBarAppearanceUpdate()

    def hidden(self) -> bool:
        scene = self.prop(self.platform.key_window(), "windowScene")
        return bool(self.prop(self.prop(scene, "statusBarManager"), "isStatusBarHidden"))

    def own_room(self) -> float:
        """What iOS keeps free at the top by itself (the window's, which has no part of what is given below)."""
        return float(self.prop(self.platform.key_window(), "safeAreaInsets").top)

    def give(self, points: float) -> None:
        uikit._controller().setAdditionalSafeAreaInsets_(self.Insets(points, 0, 0, 0))


def _hidden(plain: Any) -> bool:
    return True if _s.hides else bool(plain())


def possible() -> bool:
    """An iPad: an iPhone keeps its bar upright, where the island is, and has none on its side."""
    from ..decks import sidebar

    return sidebar.tablet()


def wanted() -> bool:
    return on("enabled") and on("status_in_bar") and batteryicon._wanted() and possible()


def hides() -> bool:
    """iOS's bar is away for Kioku's, so Kioku's is at the screen's edge (core/uikit.py, update_edges)."""
    return _s.hides


@guard.safe(None)
def update(*_args: Any) -> None:
    """iOS's bar hidden or back, as it is wanted now."""
    if not in_front():  # (iOS tries an iPad app's other sizes out behind its back, for the pictures of it)
        return
    if _s.native is None:
        if sys.platform != "ios" or not wanted():
            return
        _s.native = Native()
    native = _s.native
    try:
        hide = wanted() and native.whole_screen() and native.listen()
    except RuntimeError:
        return  # no window yet: asked again when one comes to the front
    if hide != _s.hides:
        _s.hides = hide
        native.ask()
        uikit.update_edges()
        logger.info("iOS's status bar: %s", "hidden, its figures are in the top bar" if hide else "as iOS has it")
    _settle()
    later(AGAIN_MS, _settle)


@guard.safe(None)
def _settle() -> None:
    """The room over the bar, and the figures in it, by whether iOS's bar is really away."""
    native = _s.native
    try:
        give = ROOM - native.own_room() if _s.hides and native.hidden() else 0.0
        if give != _s.given:
            _s.given = give
            native.give(give)
    finally:
        batteryicon.update_visibility()


def _start() -> None:
    from aqt.qt import QApplication

    watch_screen(update)
    watch_front(update)
    app = QApplication.instance()
    if app is not None:
        app.focusWindowChanged.connect(update)  # (Kioku in a window of iPadOS's, or whole again)
    update()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
