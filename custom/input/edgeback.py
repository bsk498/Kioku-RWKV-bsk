"""Swipe from the left edge to go back, as in every iOS app (`edge_back`; Phone › Gestures › Swipe From the Edge to Go
Back).

iOS's own UIScreenEdgePanGestureRecognizer on Kioku's window, so it works over Qt's widgets and over the web pages
alike, and doesn't fight drag-to-scroll: it begins only for a touch that starts at the screen's left edge. A swipe that
goes at least EDGE_MIN points to the right does what Back does where you are:

- a window with Kioku's title bar (Preferences and its pages, Browse, Add, Card Info, add-on windows…): its Back button,
  so Preferences goes back one page and closes from its main list;
- the main window: a deck's page → deck list; review → the deck's page (the card's own sideways swipes keep their
  actions, only a swipe from the very edge is taken here); the deck list → ☰'s menu, as there is nothing before it.
"""

from __future__ import annotations

import logging
import sys
from functools import cache
from typing import Any

from ..config import on
from ..core import guard

logger = logging.getLogger(__name__)

KEY = "edge_back"
EDGE_MIN = 60  # points to the right before it counts
TAP_MAX = 40  # points a tap may slide (backtap.py)
UIRectEdgeLeft = 1 << 1
STATE_ENDED = 3
TRIES = 20  # 0.5 s apart: the window is there well before 10 s

_kept: list[Any] = []  # the recognizer's target and the recognizer, alive for the session


# --- back -----------------------------------------------------------------------------------------------------------


def go_back() -> str:
    """Back from where the person is. Returns what was done (for the log and tests)."""
    import aqt
    from aqt.qt import QApplication, QPushButton, QWidget

    from ..bars import topbar
    from ..decks import deckmenu
    from ..ui import nativeprompt
    from . import touch

    if nativeprompt.up():
        return ""
    mw = aqt.mw
    front = touch._front_window()
    if front is not None and front is not mw:
        for bar in front.findChildren(QWidget, "kiokuTitleBar"):
            button = next((b for b in bar.findChildren(QPushButton) if b.isVisible()), None)
            if bar.isVisible() and button is not None:
                button.click()
                return "title bar back"
        return ""
    state = getattr(mw, "state", "")
    if state == "overview":
        mw.moveToState("deckBrowser")
        return "deck list"
    if state == "review":
        mw.moveToState("overview")
        return "overview"
    under_menu = deckmenu._s["dim"] or QApplication.activePopupWidget() is not None  # (a deck's own sheet, or a menu)
    if state == "deckBrowser" and on("topbar") and not under_menu:
        topbar.show_menus()
        return "menu"
    return ""


@guard.safe(None)
def _swiped(dx: float, x: float = -1.0, y: float = -1.0) -> None:
    """dx: how far to the right it went; (x, y): where the finger came down."""
    from ..rwkv import rtbox
    from . import backtap

    if not on(KEY):
        return
    if dx < EDGE_MIN:
        if x >= 0 and abs(dx) < TAP_MAX:
            backtap.edge_tap(x, y)  # a tap on Back or ☰ that slid a little
        return
    if rtbox.pulled_in(x, y):  # the swipe pulled Remaining Time's box in from the left edge
        return
    what = go_back()
    if what:
        logger.debug("edge swipe: %s", what)


# --- the recognizer -------------------------------------------------------------------------------------------------


@cache
def _objc_classes() -> tuple[Any, Any]:
    """The swipe's target and recognizer classes (made once: rubicon refuses a second class of the same name)."""
    from aqt.qt import QTimer
    from rubicon.objc import NSObject, ObjCClass, objc_method

    class KCEdgeBackTarget(NSObject):
        @objc_method
        def swiped_(self, recognizer) -> None:  # type: ignore[no-untyped-def]
            try:
                if int(recognizer.state) != STATE_ENDED:
                    return
                view = recognizer.view
                moved = recognizer.translationInView_(view)
                at = recognizer.locationInView_(view)
                dx = float(moved.x)
                x, y = float(at.x) - dx, float(at.y) - float(moved.y)
            except Exception:
                logger.exception("edge swipe")
                return
            QTimer.singleShot(0, lambda: _swiped(dx, max(0.0, x), y))  # Qt's work outside UIKit's callback

    # A subclass, for its name: landscape.undelay_gates switches off every recognizer of the window's whose class name
    # has one of landscape.SYSTEM_NAMES in it (UIKit's, watching the edges)
    class KCBackSwipe(ObjCClass("UIScreenEdgePanGestureRecognizer")):  # type: ignore[misc]
        pass

    return KCEdgeBackTarget, KCBackSwipe


@guard.safe(None)
def _start(tries: int = TRIES) -> None:
    if sys.platform != "ios" or _kept:
        return
    from ctypes import c_void_p

    import aqt
    from aqt.qt import QTimer
    from rubicon.objc import SEL, ObjCInstance

    # rubicon hands UIView's `window` over as a bound method, not the window: called here, as Kioku's own prop() does
    window = ObjCInstance(c_void_p(int(aqt.mw.winId()))).window
    if callable(window) and not hasattr(window, "addGestureRecognizer_"):
        window = window()
    if window is None:
        if tries > 1:
            QTimer.singleShot(500, lambda: _start(tries - 1))
        else:
            logger.info("edge swipe back: Kioku's window never came")
        return
    target_class, recognizer_class = _objc_classes()
    target = target_class.alloc().init()
    recognizer = recognizer_class.alloc().initWithTarget_action_(target, SEL("swiped:"))
    recognizer.setEdges_(UIRectEdgeLeft)
    recognizer.setDelaysTouchesEnded_(False)  # a tap near the edge arrives at once; a swipe still cancels it
    recognizer.setEnabled_(on(KEY))
    window.addGestureRecognizer_(recognizer)
    _kept[:] = [target, recognizer]
    logger.info("edge swipe back: on Kioku's window")


@guard.safe(None)
def apply() -> None:
    """The switch flipped (or All Phone Changes): the recognizer itself goes off with it. Left on and ignored, it would
    still take every touch that starts at the left edge from the card (UIKit cancels the touch underneath when an edge
    pan begins)."""
    if _kept:
        _kept[1].setEnabled_(on(KEY))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
