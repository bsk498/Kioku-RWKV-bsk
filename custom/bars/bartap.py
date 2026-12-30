"""Taps on the top bar while decks pass behind it, upright.

A net: iOS once gave a view left over ☰ the bar's taps (floatviews.py clears those). A tap recognizer on iOS's window,
above every view in it, sees each tap that starts on the bar. If the bar's page sends nothing within WAIT_MS, the
button under the finger is pressed from here (☰ opens its menu directly) and kioku.log has the views at that place,
from the one hit outward.

floating.py passes the decks behind the bars upright only while this watch is on (`floating._s.watch`). Touches on the
bar that end neither as a tap nor with a word from its page, LOST in a row, put the main screen back between the bars
for that run.

kioku.log also says whether the bar's page gets its taps, which gestures had begun if not, and whether ☰'s menu is up
a moment after its tap.
"""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, pages
from ..core.state import reviewing
from .timers import later

logger = logging.getLogger(__name__)

WAIT_MS = 250  # the page's own click comes within a few ms of the finger's lift
AGAIN_MS = 60  # ... and once it has failed to, there's no point in waiting that long
MENU_MS = 400  # by then ☰'s menu is up
GONE_MS = 1500  # a touch this old was a tap, a swipe or a long press, or it was taken away
LOST = 3
MENU_PART = 56  # px from the left: ☰'s
TRIES = 40
QUIET = ("kctoph:", "kc-turned:")  # what the bar's page says by itself


@dataclass
class _Watch:
    kept: list[Any] = field(default_factory=list)  # the recognizer and its target
    tries: int = 0  # to put it on iOS's window
    heard: float = 0.0  # when the bar's page last said something
    ended: float = 0.0  # when a tap last ended there
    lost: int = 0  # touches in a row that went nowhere
    missed: int = 0  # taps in a row that the page didn't hear of
    opened: float = 0.0  # when ☰'s menu was opened from here
    told: bool = False  # the log has that a tap reached the bar's page
    gone: int = 0  # times ☰'s menu wasn't up after its tap


_s = _Watch()

# the button at a place given in parts of the bar (true: there is one, and no finger's own click came first, only late);
# ☰ has more room than its lines
PRESS_JS = """(function(x,y){if(performance.now()-(window.kcHit||-9999)<1500){return false}
var e=document.elementFromPoint(x*innerWidth,y*innerHeight);
e=e&&e.closest('a,button,[onclick],[role=button]');if(e){e.click()}return !!e})(%.4f,%.4f);"""
HIT_JS = "addEventListener('click',function(e){if(e.isTrusted){window.kcHit=performance.now()}},true);"


def _here() -> bool:
    """The decks or a deck's page upright, passing behind the bars, with nothing over them."""
    import aqt
    from aqt.qt import QApplication

    from . import floatcheck, floating

    return bool(
        floating.active()
        and not reviewing()
        and floating._safe_top() > floating.CLOCK
        and QApplication.activePopupWidget() is None
        and not floatcheck.covered(aqt.mw)
    )


# --- what happens to a touch ----------------------------------------------------------------------------


@guard.safe(False)
def began(x: float, y: float, w: float, h: float) -> bool:
    """A finger comes down at x, y of the bar (w by h points), before any view has it. Is it one to watch?"""
    if not (0 <= x <= w and 0 <= y <= h) or h < 20 or not _here():
        return False
    at = time.monotonic()
    later(GONE_MS, lambda: _gone(at))
    return True


@guard.safe(None)
def _gone(at: float) -> None:
    if _s.heard >= at or _s.ended >= at:
        _s.lost = 0
        return
    _s.lost += 1
    logger.warning("a touch on the top bar went nowhere (%d)", _s.lost)
    if _s.lost >= LOST:
        from . import floating

        logger.warning("the main screen stays between the bars")
        floating._s.watch = False
        floating.sync()


@guard.safe(None)
def tapped(x: float, y: float, w: float, h: float, hit: Any) -> None:
    """A tap ended there. hit() names the views at that place."""
    at = _s.ended = time.monotonic()
    later(AGAIN_MS if _s.missed else WAIT_MS, lambda: _look(at, x, y, w, h, hit))


@guard.safe(None)
def _look(at: float, x: float, y: float, w: float, h: float, hit: Any) -> None:
    import aqt

    from . import topbar

    if _s.heard >= at - 0.1:  # (its page may have been quicker than the recognizer)
        _s.missed = 0
        if not _s.told:
            _s.told = True
            logger.info("a tap on the top bar reaches its page")
        return
    if not _here():
        return
    bar, there = aqt.mw.toolbarWeb, hit() if _s.missed < 3 else ""
    if x * bar.width() / max(1.0, w) < MENU_PART:
        _miss(x, y, w, h, there)
        _s.opened = time.monotonic()
        topbar.show_menus()
    else:  # (between the buttons there is nothing to press, and its page has nothing to say)
        bar.evalWithCallback(PRESS_JS % (x / w, y / h), lambda button: _miss(x, y, w, h, there) if button else None)


@guard.safe(None)
def _miss(x: float, y: float, w: float, h: float, there: str) -> None:
    """A button was under the finger, and the bar's page didn't hear of it."""
    _s.missed += 1
    if there:
        logger.warning(
            "a tap on the top bar at %.0f, %.0f of %.0f x %.0f didn't reach its page; there: %s", x, y, w, h, there
        )


@guard.safe(None)
def _menu_up() -> None:
    from aqt.qt import QApplication

    if QApplication.activePopupWidget() is None and _s.gone < 3:  # (a row picked at once, or it closed by itself)
        _s.gone += 1
        logger.info("☰'s menu isn't up %d ms after its tap", MENU_MS)


def _message(handled: tuple, message: str, context: Any) -> tuple:
    if type(context).__name__ == "TopToolbar" and not message.startswith(QUIET):
        now = _s.heard = time.monotonic()
        if message == "kcmenu":
            later(MENU_MS, _menu_up)
            if now - _s.opened < 1.0:
                _s.opened, _s.missed = 0.0, 0
                logger.info("the top bar's page did hear that tap, only late")
                return (True, None)  # (the menu is open)
    return handled


def _page(web_content: Any, _context: Any) -> None:
    web_content.head += f"<script>{HIT_JS}</script>"


# --- iOS's side -----------------------------------------------------------------------------------------


def _bar_place(thing: Any) -> tuple[float, float, float, float]:
    """Where a touch or a recognizer is in the top bar's own view, and that view's size."""
    import aqt

    from . import floating

    n = floating._native()
    host = n.host(aqt.mw.toolbarWeb)
    at = thing.locationInView_(host)
    return (float(at.x), float(at.y), *n.size(host))


@guard.safe("?")
def _views_at(window: Any, point: Any) -> str:
    """The view iOS gives a touch there, and what it is in, with their frames."""
    from . import floating

    n = floating._native()
    names, view = [], window.hitTest_withEvent_(point, None)
    while view is not None and len(names) < 12:
        x, y, w, h = n.frame(view)
        names.append(f"{view.objc_class.name} {x:.0f},{y:.0f} {w:.0f}x{h:.0f}")
        view = n.parent(view)
    return " in ".join(names) or "nothing"


@guard.safe("")
def _begun(window: Any, point: Any) -> str:
    """The gestures that have begun with this tap at that place, ours aside: one of them may keep it from the bar's
    page."""
    from ..input import landscape
    from . import floating

    n, own = floating._native(), {landscape._ptr(one) for one in _s.kept}
    names, view = [], window.hitTest_withEvent_(point, None)
    while view is not None and len(names) < 12:
        for one in landscape._each(n.prop(view, "gestureRecognizers") or ()):
            if int(n.prop(one, "state")) in (1, 2, 3) and landscape._ptr(one) not in own:  # (began, changed, ended)
                names.append(landscape._class_name(one))
        view = n.parent(view)
    return "; gestures: " + ", ".join(names) if names else ""


def _objc_class() -> Any:
    from rubicon.objc import NSObject, objc_method

    class KCBarTap(NSObject):
        """Its recognizer's target and delegate."""

        @objc_method
        def gestureRecognizer_shouldReceiveTouch_(self, recognizer, touch) -> bool:  # type: ignore[no-untyped-def]  # noqa: N802
            try:
                return began(*_bar_place(touch))
            except Exception:
                logger.exception("a touch on the top bar")
                return False

        @objc_method
        def gestureRecognizer_shouldRecognizeSimultaneouslyWithGestureRecognizer_(self, one, other) -> bool:  # type: ignore[no-untyped-def]  # noqa: N802
            return True  # (it takes nothing from anybody)

        @objc_method
        def tapped_(self, recognizer) -> None:  # type: ignore[no-untyped-def]
            try:
                window = recognizer.view() if callable(recognizer.view) else recognizer.view
                place, point = _bar_place(recognizer), recognizer.locationInView_(window)
                begun = "" if _s.told else _begun(window, point)  # (they are over a moment later)
            except Exception:
                logger.exception("a tap on the top bar")
                return
            later(0, lambda: tapped(*place, lambda: _views_at(window, point) + begun))

    return KCBarTap


def _attach() -> bool:
    """The recognizer on iOS's window. False: there is no window yet."""
    import aqt
    from rubicon.objc import SEL, ObjCClass

    from . import floating

    n = floating._native()
    window = n.prop(n.host(aqt.mw), "window")
    if window is None:
        return False
    target = _objc_class().alloc().init()
    recognizer = ObjCClass("UITapGestureRecognizer").alloc().initWithTarget_action_(target, SEL("tapped:"))
    recognizer.setDelegate_(target)
    recognizer.setCancelsTouchesInView_(False)
    recognizer.setDelaysTouchesBegan_(False)
    recognizer.setDelaysTouchesEnded_(False)
    window.addGestureRecognizer_(recognizer)
    _s.kept = [target, recognizer]
    return True


@guard.safe(None)
def _start() -> None:
    from . import floating

    if sys.platform != "ios" or _s.kept or not on("enabled"):
        return
    if _attach():
        logger.info("taps on the top bar are watched")
        floating._s.watch = True
        floating.soon()
        return
    _s.tries += 1
    if _s.tries < TRIES:
        later(250, _start)


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page, "TopToolbar")
    gui_hooks.webview_did_receive_js_message.append(_message)  # (everything the bar's page says)
    gui_hooks.main_window_did_init.append(_start)
