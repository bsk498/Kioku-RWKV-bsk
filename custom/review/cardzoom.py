"""A card that was pinched larger ends with the pinch: the next one comes at the page's own size (no setting).

A review is one page from its first card to its last, and iOS keeps a page's zoom as long as the page. So the next card
came as large and as far to the side as the last one was left, and after a pinch of a hundredth already a finger moves
the page: swiping to grade and to show the answer did nothing any more.

From the question to the answer of a card its zoom stays, and so it does when the same card is only drawn again: edited,
flagged, a setting changed. Another card starts at the page's own size, one that Undo brings back too, and so does the
same card once it was answered and comes again. Text Size (cardtext.py) is something else and stays. A card whose
template has a viewport tag of its own is left to it, and the next one without starts at the page's own size again.

The page does it by itself, as the new card comes in (web/review/cardzoom.js), and tells how that went. If it is still
zoomed then, iOS's view of the page is told directly. Neither can be tried without an iPhone's own fingers: the first of
each in a session goes to the log.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from . import onescript

logger = logging.getLogger(__name__)

LOGGED = 3
_pinched = False  # the card on the screen is
_told = {"back": 0, "still": 0}


def _heard(said: str, reviewer: Any) -> None:
    """on, off, or how the way back went: back:1.060:0.850, still:1.060:0.850 (what it was, the page's own)."""
    global _pinched
    how, _, rest = said.partition(":")
    if how in ("on", "off"):
        _pinched = how == "on"
        return
    if how not in _told:
        return
    was, _, own = rest.partition(":")
    _told[how] += 1
    if _told[how] <= LOGGED:
        logger.info(
            "a card pinched to %s of %s: the next one is %s", was, own, "as it was" if how == "still" else "back"
        )
    if how == "still":
        _natively(reviewer.web, float(own))


@guard.safe(None)
def _natively(web: Any, own: float) -> None:
    """iOS's scroll view set back to the page's own scale, unless fingers are at it."""
    from ..bars import floating

    n = floating._native()
    scroll = n.prop(web.page()._web.webview, "scrollView")
    if n.prop(scroll, "isZooming") or n.prop(scroll, "isTracking"):
        logger.info("... and stays so: a finger is on it")
        return
    was = float(n.prop(scroll, "zoomScale"))
    low, high = float(n.prop(scroll, "minimumZoomScale")), float(n.prop(scroll, "maximumZoomScale"))
    to = min(max(own, low), max(low, high))
    if was <= to * 1.005:
        logger.info("... iOS has it at %.3f already", was)
        return
    scroll.setZoomScale_(to)
    at = n.prop(scroll, "contentOffset")
    scroll.setContentOffset_(n.Point(0, float(at.y)))
    if _told["still"] <= LOGGED:
        logger.warning("... set back by iOS's view, from %.3f to %.3f", was, float(n.prop(scroll, "zoomScale")))


@guard.safe(None)
def _answered(reviewer: Any, _card: Any, _ease: int) -> None:
    if _pinched:  # (nothing is sent otherwise)
        onescript.later(reviewer.web, "window.kcPinchEnds && kcPinchEnds();")


def _state(_new: str, _old: str) -> None:
    global _pinched
    _pinched = False  # (another page)


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.body += assets.script("review/cardzoom.js")


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-pinch", _heard, "Reviewer")
    gui_hooks.reviewer_did_answer_card.append(_answered)
    gui_hooks.state_did_change.append(_state)
