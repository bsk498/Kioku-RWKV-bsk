"""Whether the pages behind the bars came out right (floating.py), on this phone and this iOS.

Three looks, none of them while nothing changes: before the first try, whether an earlier one ended the app
(`tries_left`); after it, once, whether the page measures the room it was given (`check`); and whenever the bars have
come to rest in a new place, whether taps still reach them (`settle`).
"""

from __future__ import annotations

import logging
import os
from typing import Any

from ..core import guard
from . import floating
from .timers import later

logger = logging.getLogger(__name__)

WAIT_MS, MOST_WAITS = 2000, 15  # the look at the taps waits this long, so often, for other windows to close
MOST_MISSED = 3  # taps a bar may lose


# --- a try that ends the app ------------------------------------------------------------------------------

# Should WebKit's calls ever end the app (nothing here can catch that), the next starts must not do the same: a file
# says a try is under way until the page has measured right, and after two that never got there the pages stay between
# the bars, until a new build or the switch is turned off and on.
TRYING = ".kc-floating-trying"
MOST_TRIES = 2
NEVER = "Kioku ended at this step before"


def _marker() -> str:
    from ..core import safestart

    return os.path.join(safestart.documents_dir(), TRYING)


def tries_left() -> bool:
    """Counts this try. False: it never got through before."""
    from .. import VERSION

    try:
        with open(_marker(), encoding="utf-8") as fh:
            build, times = (fh.read().split() + ["", "0"])[:2]
    except (OSError, ValueError):
        build, times = "", "0"
    count = int(times) if build == VERSION and times.isdigit() else 0
    if count >= MOST_TRIES:
        return False
    try:
        with open(_marker(), "w", encoding="utf-8") as fh:
            fh.write(f"{VERSION} {count + 1}")
    except OSError:
        logger.exception("the try can't be noted")
    return True


def got_through() -> None:
    try:
        os.remove(_marker())
    except OSError:
        pass


# --- does the page have its room? ------------------------------------------------------------------


@guard.safe(None)
def check() -> None:
    """Once: does the page measure the room between the bars? (WebKit's own calls, which it could take another way in
    a later iOS.)"""
    views = floating._views()
    if not floating._s.on or floating._s.good or views is None:
        return
    key = floating._s.key

    def got(seen: Any) -> None:
        if not floating._s.on or floating._s.good:
            return
        if key != floating._s.key or not isinstance(seen, (list, tuple)) or len(seen) < 4 or not seen[3]:
            _check_again()
            return
        wide, inner, layout = (float(v or 0) for v in seen[:3])
        _x, _y, w, h = key[2]
        want = h / w * wide
        logger.info("pages behind the bars: room %.0f x %.0f, page %.0f x %.0f, layout %.0f", w, h, wide, inner, layout)
        if want > 0 and abs(inner - want) < 0.04 * want + 2 and abs(layout - want) < 0.04 * want + 2:
            floating._s.good = True
            got_through()
        else:
            _check_again(f"the page measures {wide:.0f} x {inner:.0f} (layout {layout:.0f}), not {want:.0f} high")

    views[0].evalWithCallback(
        "[innerWidth,innerHeight,document.documentElement.clientHeight,document.readyState==='complete']", got
    )


def _check_again(why: str = "") -> None:
    floating._s.tries += 1
    if why and floating._s.tries >= 3:
        floating._give_up(why)
    elif floating._s.tries < 12:
        floating._s.key = None
        floating.sync()  # (and with it another check)


# --- do the bars get their taps? ----------------------------------------------------------------------------


@guard.safe(None)
def settle() -> None:
    floating._s.settling = False
    views = floating._views()
    if floating._s.on and views is not None:
        floating._native().keep(floating._web(views[0]).webview, *floating._s.insets)
        _touch(views)


def covered(window: Any) -> bool:
    """Another window is up (the opening screen, the sync box, a dialog, Browse): it may take the taps."""
    from aqt.qt import QApplication, Qt

    passing = (Qt.WindowType.ToolTip, Qt.WindowType.Desktop)
    return any(
        w is not window and w.isVisible() and w.windowType() not in passing for w in QApplication.topLevelWidgets()
    )


@guard.safe(None)
def _touch(views: Any) -> None:
    """Once the views are at rest in a new place."""
    from aqt.qt import QApplication

    n = floating._native()
    window = n.parent(n.host(views[0]))
    if window is None or QApplication.activePopupWidget() is not None:
        return
    if covered(views[0].window()):
        floating._s.waits += 1
        if floating._s.waits <= MOST_WAITS:
            later(WAIT_MS, settle)
        return  # (else the bars' next new place brings the next look)
    floating._s.waits = 0
    x, y, w, h = floating._frame(n, views[0])
    middle = n.touched(window, floating._web(views[0]).webview, x + w / 2, y + h / 2)[1]
    if middle == "nothing":
        return  # (the window itself takes no taps now)
    seen: list[str] = []
    for bar in views[1:]:
        lost = _taken(n, window, bar, bar is views[1], middle, seen)
        if lost:
            _missed(bar is views[1], lost)
            return
    if seen and (floating._s.missed or not floating._s.reached):
        logger.info("taps reach the bars (%s)", ", ".join(seen))
    floating._s.missed, floating._s.reached = 0, floating._s.reached or bool(seen)


def _taken(n: Any, window: Any, bar: Any, is_top: bool, middle: str, seen: list[str]) -> str:
    """What takes this bar's taps, "" where that is the bar (or nothing can be said)."""
    web = floating._web(bar).webview
    x, y, w, h = floating._frame(n, bar)  # (where its web view is, or is laid)
    if not bar.isVisible() or h < 20 or not n.touchable(web):
        return ""
    if is_top and floating._s.home:
        return ""  # (in its own view, as with the switch off: nothing to put back)
    for part in (0.1, 0.5):
        good, what = n.touched(window, web, x + w * part, y + h / 2)
        seen.append(what)
        if good or what == middle:  # (what lies over the page too says nothing about the bar)
            continue
        if is_top and floating._s.watch and floating._decks_upright():
            logger.info("a tap on the top bar goes to %s; bartap.py has them", what)
            return ""
        return what
    return ""


def _missed(is_top: bool, what: str) -> None:
    name = "top bar" if is_top else "answer bar"
    floating._s.missed += 1
    logger.warning("a tap on the %s goes to %s (%d)", name, what, floating._s.missed)
    if floating._s.missed < MOST_MISSED:
        floating._s.key = None
        floating.sync()  # (the bars in front again, and with it another look)
    elif is_top and floating._safe_top() > floating.CLOCK and not floating._s.home:
        floating._s.stay, floating._s.missed, floating._s.key = True, 0, None
        floating.sync()  # (the top bar back in its own view, the answer bar as it is)
    else:
        floating._give_up(f"a tap on the {name} goes to {what}")
