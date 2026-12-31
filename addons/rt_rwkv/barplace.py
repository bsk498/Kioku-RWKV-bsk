"""Where the bar on the card was put with a finger or the mouse, kept in the settings. The page (web/bar.js) says it
when the bar is dropped, pinched to a size, or swiped off the screen.
"""

from __future__ import annotations

import json

from . import config
from .tasks import log


def _between(lowest: int, value, highest: int) -> int:
    return max(lowest, min(highest, int(value)))


def keep_size(value: str) -> None:
    """The size in px."""
    try:
        size = _between(9, value, 28)
    except ValueError:
        return
    config.change(bar_font_size=size)


def keep_away(value: str) -> str:
    """Swiped off the screen ("left:40": the side, and its tab's height in %, 100 at the bottom) or called back
    (":40"). Returns the side, "" for back."""
    side, _, y = value.partition(":")
    changes: dict = {"bar_away": side if side in ("left", "right") else ""}
    try:
        changes["bar_away_y"] = _between(5, y, 100)
    except ValueError:
        pass
    config.change(**changes)
    return changes["bar_away"]


def keep_place(value: str) -> None:
    """Dropped: the region it snapped to, its height and how far across, for the way the screen is held."""
    try:
        place = json.loads(value)
        region, height = str(place["region"]), _between(0, place["vpos"], 100)
        across = None if place.get("x") is None else _between(0, place["x"], 100)
    except Exception as e:
        log("the bar's place wasn't understood:", e)
        return
    if region not in config.REGIONS:
        return
    landscape = bool(place.get("land"))
    changes: dict = {}
    if across is not None:
        changes["bar_x_landscape" if landscape else "bar_x"] = across
    if landscape:
        changes.update(bar_region_landscape=region, column_vertical_landscape=height)
    else:
        changes.update(bar_region=region, column_vertical=height)
        # landscape takes portrait's place, its height too, until it has one of its own
        if config.get()["bar_region_landscape"] not in config.REGIONS:
            changes["column_vertical_landscape"] = height
    config.change(**changes)
