"""What iOS asks the app's view controller, and what the kit tells UIKit.

- The status bar's text is white over Slate's dark top bar and otherwise follows Anki's theme. A full-screen dialog such
  as Preferences covers the top bar, so with one in front it follows the theme with Slate on too. While the opening
  screen is up it goes by that one.
- iOS holds back touches at the screen's edges until it knows they are no pull-down for Notification Center and no
  swipe home, so buttons there answer late or not at all. Kioku's touches go first at the top and bottom edge in
  landscape and under an iPad's one bar (bars/onebar.py), where no status bar keeps the top bar off the edge
  (`landscape_taps`; input/landscape.py does the rest), and in a review (`edge_first`): iOS's own gestures
  then take a second swipe.
- `keep_screen_on`, and `without_animation` for views the kit draws itself.

UIKit asks now and then (a rotation, a touch at an edge), not per frame, and nothing is overridden until it is needed.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from ctypes import c_long, c_ulong
from typing import Any

from ..config import on
from . import objc
from .state import reviewing, watch_screen

logger = logging.getLogger(__name__)

CONTROLLER = b"QIOSViewController"
UI_STATUS_BAR_STYLE_LIGHT_CONTENT = 1
UI_STATUS_BAR_STYLE_DARK_CONTENT = 3
UI_RECT_EDGE_TOP = 1
UI_RECT_EDGE_BOTTOM = 4

_light_status_bar = False
_opening: bool | None = None  # the opening screen: dark or light, None once it has gone
_defer_edges = False
_edges_logged = False


def native_view(web: Any) -> Any:
    """iOS's web view (a WKWebView) under one of Anki's; None: it has none, or Kioku has it elsewhere."""
    page = web.page() if web is not None else None
    return getattr(getattr(page, "_web", None), "webview", None)


def view_of(widget: Any) -> Any:
    """iOS's view of a widget that has one: a window, a web view's place."""
    from ctypes import c_void_p

    from rubicon.objc import ObjCInstance

    return ObjCInstance(c_void_p(int(widget.winId())))


def put_page(web: Any, host: Any) -> bool:
    """The page of one of Anki's web views into this view of iOS's, as large as that. False: it has none."""
    from kioku_platform.webview import prop

    native = native_view(web)
    if native is None:
        return False
    native.setFrame_(prop(host, "bounds"))
    host.addSubview_(native)  # (and out of the one it was in)
    return True


def unseen_place(window: Any, share: float) -> Any:
    """A see-through view in a window, so much of it wide, in which iOS draws a page before anyone looks at it."""
    from kioku_platform.webview import prop
    from rubicon.objc import CGPoint, CGRect, CGSize, ObjCClass

    host = view_of(window)
    whole = prop(host, "bounds").size
    place = ObjCClass("UIView").alloc().initWithFrame_(CGRect(CGPoint(0, 0), CGSize(whole.width * share, whole.height)))
    place.setAutoresizingMask_(2 | 4 | 16)  # (width and what is right of it in proportion, and height: with the window)
    place.setAlpha_(0.0)
    place.setUserInteractionEnabled_(False)
    host.insertSubview_atIndex_(place, 0)
    return place


def _controller() -> Any:
    import kioku_platform as platform
    from kioku_platform.webview import prop

    return prop(platform.key_window(), "rootViewController")


# --- the status bar's text ------------------------------------------------------------------------------------------


def _status_style(plain: Callable[[], int]) -> int:
    import aqt
    from aqt.qt import QApplication
    from aqt.theme import theme_manager

    if not on("enabled"):
        return plain()
    if _opening is not None:
        return UI_STATUS_BAR_STYLE_LIGHT_CONTENT if _opening else UI_STATUS_BAR_STYLE_DARK_CONTENT
    front = QApplication.activeWindow()
    main_in_front = front is None or front is aqt.mw
    if (_light_status_bar and main_in_front) or theme_manager.night_mode:
        return UI_STATUS_BAR_STYLE_LIGHT_CONTENT
    return UI_STATUS_BAR_STYLE_DARK_CONTENT


def update_status_bar() -> None:
    if sys.platform != "ios":
        return
    try:
        if not objc.override(CONTROLLER, b"preferredStatusBarStyle", c_long, (), _status_style):
            return
        try:
            controller = _controller()
        except RuntimeError:
            return  # no window yet (starting up); it's updated again when one comes to the front
        if controller is not None:
            controller.setNeedsStatusBarAppearanceUpdate()
    except Exception:
        logger.exception("status bar colours")


def set_light_status_bar(light: bool) -> None:
    """Slate on or off (its top bar is dark)."""
    global _light_status_bar
    _light_status_bar = light
    update_status_bar()


def set_opening(dark: bool | None) -> None:
    """The opening screen is up, dark or light, or (None) gone."""
    global _opening
    _opening = dark
    update_status_bar()


# --- touches at the screen's edges ----------------------------------------------------------------------------------


def _landscape() -> bool:
    try:
        from aqt.qt import QGuiApplication

        size = QGuiApplication.primaryScreen().size()
        return size.width() > size.height()
    except Exception:  # (no screen yet)
        return False


def _edges(plain: Callable[[], int]) -> int:
    return plain() | UI_RECT_EDGE_TOP | UI_RECT_EDGE_BOTTOM if _defer_edges else plain()


def update_edges() -> None:
    """After a rotation, another screen of Anki's or a change in the settings."""
    global _defer_edges, _edges_logged
    if sys.platform != "ios":
        return
    from ..bars import onebar

    at_edge = _landscape() or onebar.hides()
    want = on("enabled") and ((on("landscape_taps") and at_edge) or (on("edge_first") and reviewing()))
    if want == _defer_edges:
        return
    try:
        if not objc.override(CONTROLLER, b"preferredScreenEdgesDeferringSystemGestures", c_ulong, (), _edges):
            return
        _defer_edges = want
        controller = _controller()
        if controller is not None:
            controller.setNeedsUpdateOfScreenEdgesDeferringSystemGestures()
        if want and not _edges_logged:
            _edges_logged = True
            logger.info(
                "screen edges: top and bottom ask iOS for a second swipe%s",
                "" if controller is not None else " (no view controller yet)",
            )
    except Exception:
        logger.exception("screen edges")


def _safe_margins() -> tuple[int, int]:
    """Left and right safe-area insets (the notch in landscape), in points."""
    import aqt

    try:
        handle = aqt.mw.windowHandle() if aqt.mw is not None else None
        if handle is not None and hasattr(handle, "safeAreaMargins"):
            m = handle.safeAreaMargins()
            return m.left(), m.right()
    except Exception:
        pass
    return 0, 0


# --- the rest -------------------------------------------------------------------------------------------------------


def without_animation(make: Callable[[], Any]) -> Any:
    """make(), without the short fade iOS gives by itself to what changes in a layer."""
    from rubicon.objc import ObjCClass

    move = ObjCClass("CATransaction")
    move.begin()
    try:
        move.setDisableActions_(True)
        return make()
    finally:
        move.commit()


def keep_screen_on(keep: bool) -> bool:
    """While True and Kioku is in front, iOS doesn't dim or lock the screen by itself. False: it couldn't be set."""
    if sys.platform != "ios":
        return False
    try:
        from rubicon.objc import ObjCClass

        ObjCClass("UIApplication").sharedApplication.setIdleTimerDisabled_(bool(keep))
        return True
    except Exception:
        logger.exception("keeping the screen on")
        return False


def _start() -> None:
    from aqt.qt import QApplication

    watch_screen(lambda _geometry: update_edges())
    app = QApplication.instance()
    if app is not None:
        # a dialog opened or closed: what is behind the status bar changed
        app.focusWindowChanged.connect(lambda _window: update_status_bar())
    update_edges()
    update_status_bar()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
