"""A tap on the status bar scrolls the page to its top (`scroll_to_top`).

iOS does this only when exactly one scroll view on the screen asks for it. Every web view asks by default, and Kioku
shows three at once (top bar, page, bottom bar) plus any an add-on keeps, so the tap did nothing. Now only the page of
the window in front asks: the card or the deck list in the main window, the largest page in any other window (Browse,
Stats).
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import guard, uikit
from . import touch

logger = logging.getLogger(__name__)

_told: tuple[Any, ...] | None = None  # the switch, the page that asks, all web views: what iOS has now
_pending = False


def _page_of(window: Any) -> Any:
    """The native web view whose page the tap should scroll."""
    import aqt

    if window is aqt.mw or window is None:
        return uikit.native_view(getattr(aqt.mw, "web", None))
    from aqt.qt import QWidget

    from kioku import webengine

    best, area = None, 0
    for view in window.findChildren(QWidget):
        if not isinstance(view, webengine.QWebEngineView):
            continue
        try:
            size = view.width() * view.height() if view.isVisible() else 0
        except RuntimeError:  # deleted
            continue
        if size > area and (native := uikit.native_view(view)) is not None:
            best, area = native, size
    return best


@guard.safe(None)
def update() -> None:
    """scrollsToTop on for one page only; set again only when the page in front or the set of web views changed."""
    global _told, _pending
    _pending = False
    import aqt

    if sys.platform != "ios" or aqt.mw is None:
        return
    from kioku_platform import webview as wk

    views = [view.webview for view in wk._views.values()]
    wanted = on("scroll_to_top")
    target = _page_of(touch._front_window()) if wanted else None
    asks = target.ptr.value if target is not None else 0
    now = (wanted, asks, tuple(sorted(native.ptr.value for native in views)))
    if now == _told:
        return
    if _told is None and wanted:
        logger.info("status bar tap: scrolls one page of %d web views", len(views))
    _told = now
    for native in views:
        try:
            # off: as WebKit makes them (every one asks)
            wk.prop(native, "scrollView").setScrollsToTop_(native.ptr.value == asks if wanted else True)
        except Exception:
            logger.exception("status bar tap")


def later(*_args: Any) -> None:
    """After a window or screen change has settled (several arrive together)."""
    global _pending
    if sys.platform != "ios" or _pending:
        return
    from aqt.qt import QTimer

    _pending = True
    QTimer.singleShot(0, update)


def _watch_windows() -> None:
    from aqt.qt import QApplication

    app: Any = QApplication.instance()
    if app is not None:
        app.focusWindowChanged.connect(later)
    later()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_watch_windows)
    gui_hooks.profile_did_open.append(later)
    gui_hooks.state_did_change.append(later)
