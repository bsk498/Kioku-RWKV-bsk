"""What many modules ask: is it dark, is Kioku in front, is motion reduced, is a review on the screen, what does Anki
call this."""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)


def is_night() -> bool:
    """Whether Anki is dark now."""
    try:
        from aqt.theme import theme_manager

        return bool(theme_manager.night_mode)
    except Exception:
        return False


def in_front() -> bool:
    """Whether Kioku is the app in front (also when Qt can't say)."""
    try:
        from aqt.qt import QGuiApplication, Qt

        return QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive
    except Exception:
        return True


def reduce_motion() -> bool:
    """iOS's Reduce Motion is on. (The pages ask it of themselves.)"""
    if sys.platform != "ios":
        return False
    try:
        import ctypes

        asked = ctypes.CDLL(None).UIAccessibilityIsReduceMotionEnabled
        asked.restype = ctypes.c_bool
        return bool(asked())
    except Exception:
        logger.info("Reduce Motion's state unavailable", exc_info=True)
        return False


def watch_front(changed: Callable[[Any], None]) -> None:
    """changed(state) whenever Kioku comes to the front or leaves it.

    A function or a lambda: Qt keeps those. An object's method only while something else keeps the object."""
    from aqt.qt import QGuiApplication

    app = QGuiApplication.instance()
    if app is not None:
        app.applicationStateChanged.connect(changed)


_screen: Any = None
_turned: list[Callable[[Any], Any]] = []


def watch_screen(turned: Callable[[Any], Any]) -> None:
    """turned(geometry) whenever the phone is turned or its screen gets another size, in the order they asked.

    The screen is Qt's own object: once Python's garbage collection has taken its wrapper, nothing connected to it in
    Python is called any more. So it is kept here, and one function is connected for all."""
    global _screen
    from aqt.qt import QGuiApplication

    if _screen is None:
        _screen = QGuiApplication.primaryScreen()
        if _screen is None:
            return
        _screen.geometryChanged.connect(_tell_turned)
    if turned not in _turned:
        _turned.append(turned)


def _tell_turned(geometry: Any) -> None:
    for turned in _turned:
        try:
            turned(geometry)
        except Exception:  # (one that fails doesn't keep it from the others)
            logger.exception("%s, after the screen turned", getattr(turned, "__module__", turned))


def reviewing() -> bool:
    import aqt

    return getattr(aqt.mw, "state", "") == "review"


def unmarked(text: str) -> str:
    """A menu's or button's text without the & before its shortcut's letter (&& is a real one)."""
    return text.replace("&&", "\0").replace("&", "").replace("\0", "&")


def anki_text(name: str, fallback: str) -> str:
    """Anki's own word in its language, without a menu's &."""
    try:
        from aqt.utils import tr

        return unmarked(str(getattr(tr, name)()))
    except Exception:
        return fallback
