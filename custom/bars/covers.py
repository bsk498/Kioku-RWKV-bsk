"""Changes of the whole screen that fade (iOS only).

- Dark Mode, a theme (`theme_fade`): UIKit's own picture of the screen as it was lies over everything, web views too,
  while Anki restyles, and fades out once the pages have redrawn (`fading`).
- A window that filled the screen and closes (`page_moves`): the same picture, fading over what is behind it. iOS
  shows its next frame only once Kioku has nothing more to do, so the picture is of the screen as it still is.
- A window that opens (`page_moves`) fades in by its own opacity; no picture is taken.

The fades are Core Animation's: one call, drawn by iOS while Python and Qt are busy with the change itself.
"""

from __future__ import annotations

import contextlib
import functools
import logging
import sys
import time
from collections.abc import Iterator
from typing import Any

from ..config import on
from ..core import guard, patch, uikit
from .timers import later

logger = logging.getLogger(__name__)

THEME_WAIT_MS, THEME_FADE_MS = 450, 300  # the pages redraw under the picture
THEME_CAP_MS = 2500  # it never stays longer
CLOSE_MS, OPEN_MS = 130, 140


def ios_window() -> Any:
    """iOS's window that Kioku's main window is in."""
    from ctypes import c_void_p

    import aqt
    from rubicon.objc import ObjCInstance

    window = ObjCInstance(c_void_p(int(aqt.mw.winId()))).window
    if callable(window) and not hasattr(window, "addSubview_"):  # (rubicon: a property or a method)
        window = window()
    return window


def fade_away(view: Any, ms: int, curve: str = "linear") -> None:
    """The view is see-through from now on, and iOS draws the way there."""
    from kioku_platform.webview import prop
    from rubicon.objc import ObjCClass

    anim = ObjCClass("CABasicAnimation").animationWithKeyPath_("opacity")
    timing = ObjCClass("CAMediaTimingFunction").functionWithName_(curve)
    for name, to in (("fromValue", 1.0), ("toValue", 0.0), ("duration", ms / 1000), ("timingFunction", timing)):
        anim.setValue_forKey_(to, name)
    uikit.without_animation(lambda: view.setAlpha_(0.0))
    prop(view, "layer").addAnimation_forKey_(anim, "opacity")


class Picture:
    """The screen as it is now, over itself, until it has faded or is dropped (the tests have their own)."""

    def __init__(self) -> None:
        window = ios_window()
        self.view = window.snapshotViewAfterScreenUpdates_(False) if window is not None else None
        if self.view is not None:
            self.view.setUserInteractionEnabled_(False)
            window.addSubview_(self.view)

    @guard.safe(None)
    def fade(self, ms: int, curve: str = "linear") -> None:
        later(ms + 60, self.drop)
        if self.view is not None:
            fade_away(self.view, ms, curve)

    @guard.safe(None)
    def drop(self) -> None:
        global _theme
        view, self.view = self.view, None
        if view is not None:
            view.removeFromSuperview()
        if _theme is self:
            _theme = None


_theme: Any = None  # the picture that covers a change of theme, while it is up


@guard.safe(None)
def take() -> Any:
    """A Picture; None where there is no iOS."""
    return Picture() if sys.platform == "ios" else None


# --- the theme ------------------------------------------------------------------------------------------


@contextlib.contextmanager
def fading() -> Iterator[None]:
    """What is done inside changes the screen's colours: the screen as it was lies over it and fades. Inside another
    one, or with its picture still up, that one serves."""
    global _theme
    picture = None
    if _theme is None and on("theme_fade"):
        picture = _theme = take()
    try:
        yield
    finally:
        if picture is not None:
            later(THEME_WAIT_MS, lambda: picture.fade(THEME_FADE_MS, "easeInEaseOut"))
            later(THEME_CAP_MS, picture.drop)


# --- windows --------------------------------------------------------------------------------------------------


def _fades_windows() -> bool:
    return sys.platform == "ios" and on("page_moves")


@guard.safe(None)
def leave_picture() -> None:
    if on("page_moves") and _theme is None:
        picture = take()
        if picture is not None:
            picture.fade(CLOSE_MS)


class Closing:
    """Watches a window that fills the screen for its closing."""

    def __init__(self, window: Any) -> None:
        self.filter = _closing_filter()(window)
        window.installEventFilter(self.filter)


@functools.cache
def _closing_filter() -> Any:
    from aqt.qt import QEvent, QObject

    class Filter(QObject):
        def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
            if evt.type() == QEvent.Type.Hide and not evt.spontaneous():
                leave_picture()
            return False

    return Filter


@guard.safe(None)
def fade_window(window: Any) -> None:
    """A window that just opened fades in."""
    now = time.monotonic()
    if not _fades_windows() or now - getattr(window, "_kc_faded", -9.0) < 0.5:
        return  # (Qt can show one window twice in a row)
    from aqt.qt import QEasingCurve, QPropertyAnimation

    from ..ui.fades import set_opacity

    window._kc_faded = now
    window.setWindowOpacity(0.0)
    anim = QPropertyAnimation(window, b"windowOpacity", window)
    anim.setDuration(OPEN_MS)
    anim.setStartValue(0.15)
    anim.setEndValue(1.0)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    anim.start(QPropertyAnimation.DeletionPolicy.DeleteWhenStopped)

    later(OPEN_MS + 150, lambda: set_opacity(window, 1.0))  # (never left see-through)


def install() -> None:
    from aqt.main import AnkiQt

    @patch.around(AnkiQt, "set_theme")
    def set_theme(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        with fading():
            return plain(self, *args, **kwargs)
