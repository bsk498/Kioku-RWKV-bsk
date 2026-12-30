"""Shorter paths from a finger to a page (`fast_touch`; no row of its own: off only with All Phone Changes).

1. Kioku's page prelude (kioku.webscripts.PRELUDE, in every page) listens for pointerdown on the window to remember
   where a tap landed. The listener isn't passive (WebKit makes touchstart and touchmove on the window passive by
   default, not pointer events), so every page has a touch handler that could cancel, and WebKit holds back its native
   gestures (scrolling, link taps) until the page's JavaScript has seen each touch: a busy page makes taps and scrolls
   wait. It never cancels, so it is made passive, in the text, before any page exists.
2. iOS's web view applies :active styles (the pressed look of buttons and links) only when the element or <body> has a
   touchstart handler: each of Anki's pages gets an empty passive one. And touch-action: manipulation on Anki's own
   pages: WebKit then fires a tap at once at any zoom, instead of waiting ~350 ms for a possible double-tap after a
   pinch, or whenever Kioku's interface size isn't 100 % (it drops width=device-width, which turns WebKit's fast taps
   off). Pinch zoom works on.
3. The top bar and the bottom bar are native scroll views that never scroll: a tap that moved a few points became a pan,
   which cancelled the tap. Their scrolling, bouncing and delayed content touches are off; long presses pop up no copy
   menu and no selection loupe on them.

A tap on the status bar is statustap.py's; scrolling in Qt lists is scrolling.py's; landscape's edges are
landscape.py's.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import pages, uikit

logger = logging.getLogger(__name__)

PAGE_CSS = (
    "<style id=kc-touch>html { touch-action: manipulation; }</style>"
    "<script>(function(){function on(){document.body.addEventListener('touchstart',"
    "function(){},{passive:true});}if(document.body){on();}else{"
    "document.addEventListener('DOMContentLoaded',on);}})();</script>"
)
BAR_CSS = (
    "<style id=kc-touch-bar>html, body { -webkit-touch-callout: none; -webkit-user-select: none; "
    "user-select: none; }</style>"
)
PAGES = ("DeckBrowser", "Overview", "Reviewer")  # (the editor and add-on pages keep double-tap)
BARS = (
    "Toolbar",
    "BottomBar",
    "TopToolbar",
    "BottomToolbar",
    "DeckBrowserBottomBar",
    "OverviewBottomBar",
    "ReviewerBottomBar",
)

_PRELUDE_OLD = """                native.send("tap", JSON.stringify({x: x / w, y: y / h}));
            }
        } catch (e) {}
    }, true);"""
_PRELUDE_NEW = _PRELUDE_OLD.replace("}, true);", "}, {capture: true, passive: true});")

_prelude_original: str | None = None
_stilled: set[int] = set()  # the bars' web views whose scrolling is off


def enabled() -> bool:
    return on("fast_touch")


# --- the prelude's listener -----------------------------------------------------------------------------------------


def patch_prelude() -> bool:
    """Before any web view loads a page. False if Kioku's text changed."""
    global _prelude_original
    from kioku import webscripts

    text = webscripts.PRELUDE
    if _PRELUDE_NEW in text:
        return True
    if _PRELUDE_OLD not in text:
        return False
    _prelude_original = text
    webscripts.PRELUDE = text.replace(_PRELUDE_OLD, _PRELUDE_NEW, 1)
    return True


def restore_prelude() -> None:
    global _prelude_original
    if _prelude_original is not None:
        from kioku import webscripts

        webscripts.PRELUDE = _prelude_original
        _prelude_original = None


# --- Anki's pages and bars ------------------------------------------------------------------------------------------


def _page(content: Any, _context: Any) -> None:
    if enabled():
        content.head += PAGE_CSS


def _bar(content: Any, _context: Any) -> None:
    if enabled():
        content.head += PAGE_CSS + BAR_CSS


def still_bars() -> None:
    """The bars' scroll views: no scrolling, no bounce, touches at once."""
    if sys.platform != "ios" or not enabled():
        return
    import aqt
    from kioku_platform.webview import prop

    before = len(_stilled)
    for web in (getattr(aqt.mw, "toolbarWeb", None), getattr(aqt.mw, "bottomWeb", None)):
        native = uikit.native_view(web)
        if native is None or native.ptr.value in _stilled:
            continue
        try:
            scroll = prop(native, "scrollView")
            scroll.setScrollEnabled_(False)
            scroll.setBounces_(False)
            scroll.setDelaysContentTouches_(False)
            _stilled.add(native.ptr.value)
        except Exception:
            logger.exception("bar scroll view")
    if len(_stilled) > before:
        logger.info("bars: scrolling off on %d web views", len(_stilled))


# --- the window in front --------------------------------------------------------------------------------------------


def _front_window() -> Any:
    """Kioku's window in front (Qt's active one, or the main window, if Kioku can't say)."""
    import aqt

    try:
        from kioku import webengine

        front = webengine._window_order.front()
    except Exception:
        front = None
    if front is None:
        from aqt.qt import QApplication

        front = QApplication.activeWindow()
    return front if front is not None else aqt.mw


def apply() -> None:
    """After the switch changed (pages: from their next drawing), and the status bar tap's."""
    from . import statustap

    if enabled():
        patch_prelude()
        still_bars()
    else:
        restore_prelude()
    statustap.later()


def install() -> None:
    from aqt import gui_hooks

    if enabled() and not patch_prelude():
        logger.warning("Kioku's page prelude changed: its tap listener left as it is")
    pages.dress(_page, *PAGES)
    pages.dress(_bar, *BARS)
    gui_hooks.main_window_did_init.append(still_bars)
    gui_hooks.profile_did_open.append(still_bars)
