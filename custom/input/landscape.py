"""Taps near the screen's edges reach the app at once (`landscape_taps`), and what a turn of the phone sets off.

Near its edges iOS watches each touch for its own swipes (Notification Center, Control Center, the home indicator). In
landscape it hides the status bar, so the top bar sits right at an edge, and the answer bar sits near the other one both
ways round. UIKit's system-gesture gates, on the key window and the views above it, hold a touch's start back until iOS
has ruled a swipe out: a button saw the tap late, or as a long press, or not at all when the finger moved a little.
`undelay_gates` lets them pass touches on at once; the system's swipes still work. Set again after each turn and each
return to the front, when UIKit may add gates afresh; what was found is logged ("edge gates: ...").

(In landscape the edges also ask for a second swipe before iOS takes over: core/uikit.py.)
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Iterator
from typing import Any

from ..config import on
from ..core import guard, uikit
from ..core.state import watch_front, watch_screen

logger = logging.getLogger(__name__)

# UIKit's own recognizers, by their classes' names: gates, system gestures, screen-edge pans. (The kit's own swipe from
# the edge has none of these in its name: edgeback.py)
SYSTEM_NAMES = ("Gate", "SystemGesture", "ScreenEdgePan", "_UI")

_was_landscape = False
_gates_logged = False


# --- reading UIKit --------------------------------------------------------------------------------------------------


def _each(array: Any) -> list[Any]:
    """The members of an NSArray. (rubicon hands one over as a Python sequence, whose .count is the list's method
    count(value), not the number of members.)"""
    try:
        return list(array)
    except TypeError:
        return [array.objectAtIndex(i) for i in range(len(array))]


def _class_name(obj: Any) -> str:
    try:
        return str(obj.objc_class.name)
    except Exception:
        from kioku_platform.webview import prop

        return str(prop(obj, "className"))


def _ptr(obj: Any) -> int:
    try:
        return int(obj.ptr.value)
    except Exception:
        return id(obj)


def _views(window: Any) -> list[Any]:
    """The key window, every view above it (where UIKit's gates live) and the root view controller's view."""
    from kioku_platform.webview import prop

    out: dict[int, Any] = {}
    view: Any = window
    for _ in range(8):
        if view is None:
            break
        out.setdefault(view.ptr.value, view)
        view = prop(view, "superview")
    controller = prop(window, "rootViewController")
    root = prop(controller, "view") if controller is not None else None
    if root is not None:
        out.setdefault(root.ptr.value, root)
    return list(out.values())


# --- system-gesture gates -------------------------------------------------------------------------------------------


def _recognizers() -> Iterator[Any]:
    import kioku_platform as platform
    from kioku_platform.webview import prop

    for view in _views(platform.key_window()):
        yield from _each(prop(view, "gestureRecognizers") or ())


def _let_through(recognizer: Any, name: str) -> bool:
    """It stops holding touches back; UIKit's screen-edge pans are switched off. False: nothing was left to change."""
    import ctypes

    from rubicon.objc.runtime import send_message

    def turned_off(getter: str, setter: str) -> bool:
        if not send_message(recognizer, getter, restype=ctypes.c_bool, argtypes=[]):
            return False
        send_message(recognizer, setter, False, restype=None, argtypes=[ctypes.c_bool])
        return True

    began = turned_off("delaysTouchesBegan", "setDelaysTouchesBegan:")
    ended = turned_off("delaysTouchesEnded", "setDelaysTouchesEnded:")
    pan = "ScreenEdgePan" in name and turned_off("isEnabled", "setEnabled:")
    return began or ended or pan


@guard.safe(None)
def undelay_gates() -> None:
    """UIKit's own recognizers near the edges pass touches on at once. Qt's, WebKit's and the kit's are left alone, and
    none stops cancelling touches."""
    global _gates_logged
    if sys.platform != "ios" or not on("landscape_taps"):
        return
    seen, changed = set(), 0
    for recognizer in _recognizers():
        name = _class_name(recognizer)
        seen.add(name)
        if any(part in name for part in SYSTEM_NAMES):
            changed += _let_through(recognizer, name)
    if changed or not _gates_logged:
        found = ", ".join(sorted(seen)) or "none found"
        logger.info("edge gates: %s; %d changed to pass touches at once", found, changed)
        _gates_logged = True


# --- the phone turned -----------------------------------------------------------------------------------------------


def _rotated(width: int = 0) -> None:
    global _was_landscape

    now = uikit._landscape()
    if now == _was_landscape:
        return
    _was_landscape = now
    if on("enabled") and width:
        from ..review import barheight

        barheight.turned(width)
    undelay_gates()
    try:
        from ..bars import deckbar

        deckbar.push_bottom_space()
    except Exception:
        logger.exception("space under the bar after a rotation")


def _turned(rect: Any) -> None:
    _rotated(rect.width())


def _front(state: Any) -> None:
    from aqt.qt import Qt, QTimer

    if state == Qt.ApplicationState.ApplicationActive:
        QTimer.singleShot(400, undelay_gates)


def _start() -> None:
    global _was_landscape
    import aqt

    _was_landscape = uikit._landscape()
    watch_screen(_turned)
    if aqt.mw is not None:  # (the gates appear once the window is on screen)
        aqt.mw.progress.single_shot(1500, undelay_gates, False)
    watch_front(_front)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
