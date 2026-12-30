"""The review bar is measured once for each page it gets.

Anki asks the bar's page for its height after every load, 50 ms after the bar's show() and whenever something calls
`adjustHeightToFit`, and moves the bar there in steps: each a round trip to the page and a layout of the card's. The
answer bar's page says its height itself as it comes (review/bottombar.py's FIT_JS), so in a review nothing is asked
while that is known. The deck list and a deck's page draw their own buttons into the same web view and are measured
every time.

`bottom_page()` numbers the pages: a height belongs to one of them. Part of speed.py's switch.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import pages
from ..core.patch import around
from ..core.start import after_backend

_page = 0  # the answer bar's pages so far
_tells = False  # the one being loaded says its height itself


def _loading(web_content: Any, _context: Any) -> None:
    global _page, _tells
    from ..review.barheight import FIT_MSG

    _page += 1
    _tells = FIT_MSG in web_content.body


def bottom_page() -> int:
    return _page


def _patch_show() -> None:
    """Loading a page ends with the bar's show(). For that one nothing is asked 50 ms later."""
    from aqt.toolbar import BottomWebView

    from ..review.askonce import instead

    @around(BottomWebView, "show")
    def show(plain: Any, self: Any) -> None:
        global _tells
        tells, _tells = _tells, False
        if not tells or not on("speed"):
            return plain(self)
        with instead(self.mw.progress, "single_shot", lambda *_args, **_kwargs: None):
            plain(self)


def _must_measure(web: Any) -> bool:
    """Whatever the page has said: this isn't its height, or it has to be asked again."""
    import aqt
    from aqt.qt import QWIDGETSIZE_MAX

    return (
        not on("speed")
        or not on("bottombar")
        or getattr(aqt.mw, "state", None) != "review"
        or web.maximumHeight() >= QWIDGETSIZE_MAX
        # Kioku throws away a height it can't believe, and asks again 300 ms later: left out, the bar would keep its old
        # one until the next card
        or getattr(web, "_kioku_retrying", False)
        or getattr(web, "_kioku_stale_tries", 0)
    )


def _measure_once(web: Any) -> None:
    """On the bar itself, not its class: `type(web).adjustHeightToFit(web)` measures in any case (bars/topbar.py)."""
    measure = getattr(type(web), "adjustHeightToFit", None)
    if measure is None or "adjustHeightToFit" in web.__dict__:
        return

    def adjust_height_to_fit() -> None:
        import aqt

        if _must_measure(web):
            return measure(web)
        if getattr(getattr(aqt.mw, "reviewer", None), "_reps", 0) is None:
            return  # a review whose pages aren't made yet (RWKV's queue comes first): this page is the last review's
        page, height = getattr(web, "_kc_fit_known", None) or (None, 0)
        if page != _page:
            if getattr(web, "_domDone", True):
                measure(web)
            return  # (on its way: it says its height as it comes)
        if web.height() != height:
            web.setFixedHeight(height)

    web.adjustHeightToFit = adjust_height_to_fit


def _started() -> None:
    import aqt

    if (web := getattr(aqt.mw, "bottomWeb", None)) is not None:
        _measure_once(web)


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_loading, "ReviewerBottomBar")
    gui_hooks.main_window_did_init.append(_started)
    after_backend("the answer bar's height", _patch_show)
