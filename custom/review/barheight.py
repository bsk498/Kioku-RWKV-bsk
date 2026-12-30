"""How tall the two bars are: as their pages say, and the way round the phone was before.

The answer bar's page says its height by itself, at every change (web/review/barheight.js, in its page; "kcansh:" + the
height, a colon and the width it is laid out for). `system/speed.py` then doesn't ask for it any more. The top bar's
page does the same (bars/topbar.py) and passes `told` as well.

As the phone is turned, a bar's page first answers for the width it had before, then for the new one with its parts
still in their old places: up to four heights, and the card laid out again for each. So an answer for the old width
doesn't count (`told`), and a way round that was seen before has its heights at once (`turned`, from
input/landscape.py). The page still says what it needs, and that stands.
"""

from __future__ import annotations

from typing import Any

from ..core import assets, guard, pages

MESSAGE = "kcansh"
FIT_MSG = MESSAGE + ":"  # (speed.py looks for it in a page, to know that this one says its height)
LEAST, MOST = 8, 400  # Qt px: a page that says less has nothing in it yet, one that says more isn't the bar's

_seen: dict[tuple[bool, str, str | None, int], int] = {}  # a bar, the screen, the card's side and the width: the height


def script() -> str:
    return assets.load("review/barheight.js")


def _here(web: Any, width: int) -> tuple[bool, str, str | None, int]:
    import aqt

    mw = aqt.mw
    state = getattr(mw, "state", "")
    side = getattr(getattr(mw, "reviewer", None), "state", None) if state == "review" else None
    return web is getattr(mw, "bottomWeb", None), state, side, width


@guard.safe(True)
def told(web: Any, inner: float, height: int) -> bool:
    """A bar's page, `inner` px wide, needs this height. False: it hasn't got the bar's new width yet."""
    from ..core import pagescale

    width, before = int(web.width()), getattr(web, "_kc_told", None)
    turning = before is not None and inner > 0 and before[1] == inner and before[0] != width
    if turning and abs(width / inner / max(0.1, float(pagescale.ratio())) - 1) > 0.08:
        return False
    web._kc_told = (width, inner)
    _seen[_here(web, width)] = height
    return True


def _set_answer_bar(web: Any, height: int) -> None:
    from ..system import barmeasure

    web._kc_fit_known = (barmeasure.bottom_page(), height)
    if getattr(web, "hidden", False):
        web._kc_full = height  # (folded away, roomy.py: what it comes back with)
    elif web.height() != height:
        web.setFixedHeight(height)


def _said(size: str, _context: Any) -> None:
    """The answer bar's page: its height and its width."""
    import aqt

    from ..core import pagescale
    from . import firstcard

    mw = aqt.mw
    if mw is None or mw.state != "review":
        return
    web = mw.bottomWeb
    css, _, inner = size.partition(":")
    wide = float(inner or 0)
    height = pagescale.page_to_qt(int(float(css)), wide, web)
    if LEAST < height < MOST:
        firstcard.arrived()
        if told(web, wide, height):
            _set_answer_bar(web, height)


@guard.safe(None)
def turned(width: int) -> None:
    """The phone was turned, its screen is this wide now: the heights the bars had here before."""
    import aqt

    mw = aqt.mw
    for web in (mw.toolbarWeb, mw.bottomWeb):
        height = _seen.get(_here(web, width))
        if height is None or web.height() < LEAST or getattr(web, "hidden", False):
            continue  # (not seen yet, or the bar is away)
        if web is mw.bottomWeb:
            _set_answer_bar(web, height)
        else:
            web._onHeight(height)


def install() -> None:
    pages.listen(MESSAGE, _said)
