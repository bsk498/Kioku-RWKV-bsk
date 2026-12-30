"""Where the due counts and the card's timer go (Phone › Answer Bar › Layout).

Upright and on its side each have places of their own: above the buttons, at their left, at their right, and for the
counts the top bar. `where` says which. The answer bar's page is told both ways round and picks itself, so turning the
phone needs nothing from Python (web/review/bottombar.js); topcounts.py writes the counts into the top bar, and
arranger.py is the settings' picture they are dragged in.
"""

from __future__ import annotations

from typing import Any

from ..config import settings

PLACES = {"top": "Top Bar", "above": "Above the Buttons", "left": "Left", "right": "Right"}
ITEMS = {"counts": "Due Counts", "timer": "Card Timer"}
WIDE = 640  # page px: from here the capsule is one row (web/review/bottombar.css)


def places(item: str) -> dict[str, str]:
    return {k: v for k, v in PLACES.items() if k != "top" or item == "counts"}


def key(item: str, wide: bool) -> str:
    """The setting that holds it."""
    return f"{item}_at_side" if wide else f"{item}_at"


def where(item: str, wide: bool, s: dict[str, Any] | None = None) -> str:
    """The place of "counts" or "timer". One never chosen ("") is the bar style's own: a capsule on its side has the
    counts at the left and the timer at the right, so the buttons are centred."""
    s = settings() if s is None else s
    got = str(s.get(key(item, wide)) or "")
    if got in places(item):
        return got
    if item == "timer" and s.get("pos_timer") in ("left", "right"):  # (chosen when the timer had one place for both)
        return str(s["pos_timer"])
    from ..bars import barstyle

    if wide and barstyle.capsule():
        return "left" if item == "counts" else "right"
    return "above"


def is_wide() -> bool:
    """The bars' pages are as wide as the one-row bar needs (a phone on its side, an iPad)."""
    import aqt

    from ..core import pagescale

    try:
        bar = getattr(aqt.mw, "bottomWeb", None) or aqt.mw
        return bar.width() / max(0.3, float(pagescale.ratio())) >= WIDE
    except Exception:
        return False


def refresh() -> None:
    """After a setting changed or the phone turned."""
    from . import roomy, topcounts

    topcounts.refresh()
    roomy.update()  # (a top bar with the counts in it stays during a review)
