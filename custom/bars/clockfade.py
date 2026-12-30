"""A card that passes behind the clock thins out there, so the time and the battery stay readable.

floating.py lets a review's card run on behind the top bar and iOS's clock. WebKit shows nothing fixed outside the
page's room, so the fade is a view of iOS's own over the page: solid at the top, clear at the bar, in the card's
colour. With a sheet's shade over the window it is solid all the way down, in the shaded colour.

Drawn when the strip (strip.py), the card's colour or the pages' places (floating.py) change.
"""

from __future__ import annotations

import sys
from typing import Any

from ..core import guard

SOLID, CLEAR_FROM, THIN = 0.35, 0.65, 0.7  # solid down to here; from here on it goes from THIN to nothing
ROWS = 20
_s: dict[str, Any] = {"native": None, "key": None}


def cover(at: float) -> float:
    """How much of the card is covered, `at` from the top (0) to the bar (1)."""
    if at <= SOLID:
        return 1.0
    if at <= CLEAR_FROM:
        return 1.0 - (1.0 - THIN) * (at - SOLID) / (CLEAR_FROM - SOLID)
    return max(0.0, THIN * (1.0 - at) / (1.0 - CLEAR_FROM))


class Native:
    """The Objective-C side, in points (the tests have their own): one solid view, and rows that thin out."""

    def __init__(self) -> None:
        from kioku_platform import webview
        from rubicon.objc import CGPoint, CGRect, CGSize, ObjCClass

        self.w, self.Point, self.Rect, self.Size = webview, CGPoint, CGRect, CGSize
        kind = ObjCClass("UIView")
        self.view, *self.rows = (kind.alloc().initWithFrame_(self._rect(0, 0, 0, 0)) for _ in range(ROWS + 2))
        self.view.setUserInteractionEnabled_(False)
        for row in self.rows:
            self.view.addSubview_(row)
        # what they have: a bar that opens or closes asks three or four times, mostly with the same
        self.at: tuple[float, float, float] | None = None
        self.rgb: tuple[int, int, int] | None = None
        self.solid: bool | None = None

    def _rect(self, x: float, y: float, w: float, h: float) -> Any:
        return self.Rect(self.Point(x, y), self.Size(w, h))

    def show(self, place: tuple, rgb: tuple[int, int, int], solid: bool) -> None:
        """place: (the view the page is in, top, width, height), floating's."""
        parent, top, width, height = place
        if not self.w.same(self.w.prop(self.view, "superview"), parent):
            self.view.removeFromSuperview()
            parent.addSubview_(self.view)
        parent.bringSubviewToFront_(self.view)
        first = height * SOLID
        step = (height - first) / ROWS
        if self.at != (top, width, height):
            self.at = (top, width, height)
            self.view.setFrame_(self._rect(0, top, width, height))
            for i, row in enumerate(self.rows):
                row.setFrame_(self._rect(0, first + (i - 1) * step if i else 0, width, step if i else first))
        if self.rgb != rgb:
            self.rgb = rgb
            colour = self.w.UIColor.colorWithRed_green_blue_alpha_(*(c / 255 for c in rgb), 1.0)
            for row in self.rows:
                row.setBackgroundColor_(colour)
        if self.solid != solid:
            self.solid = solid
            for i, row in enumerate(self.rows):  # (how far down a row is, in parts of the height: always the same)
                row.setAlpha_(1.0 if solid or not i else cover((first + (i - 0.5) * step) / height))
        self.view.setHidden_(False)

    def hide(self) -> None:
        self.view.setHidden_(True)
        self.view.removeFromSuperview()


def possible() -> bool:
    return sys.platform == "ios" or _s["native"] is not None


def _colour(mw: Any) -> tuple[tuple[int, int, int], bool]:
    """And: is it solid?"""
    from aqt.qt import QPalette

    from . import strip

    c = strip.card_colour() or mw.palette().color(QPalette.ColorRole.Window)
    return (c.red(), c.green(), c.blue()), bool(strip._s.dim)


@guard.safe(None)
def draw() -> None:
    """The fade as it should be now; a comparison while it is."""
    import aqt

    from . import floating

    place = floating._s.clock if possible() and aqt.mw is not None else None
    if place is None:
        if _s["key"] is not None:
            _s["key"] = None
            _s["native"].hide()
        return
    key = (floating._s.key, place[1:], *_colour(aqt.mw))
    if key == _s["key"]:
        return
    if _s["native"] is None:
        _s["native"] = Native()
    _s["native"].show(place, *key[2:])
    _s["key"] = key
