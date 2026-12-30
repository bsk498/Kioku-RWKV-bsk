"""The page Settings is drawn on: its style, its script and the first look of both. webprefs.py says what is on it.

One web view for all of Settings. Each settings page is a layer of its own that iOS scrolls. Going to a page slides its
layer in, which iOS does by itself too, so nothing is drawn or laid out while a list scrolls or a page slides. A choice
opens iOS's own menu (a <select> over the row), a number and a name bring up the iPhone's keyboard, a color its picker.

Python sends the page as rows (webreader.Reader) and the script puts them on the screen. Sent again, only what differs
changes, so a switch still slides over and a list stays where it was scrolled to. What a finger does goes back as
{n, id, do, v}. A row the finger has changed since keeps showing that until Python has answered it (n), so quick taps on
+ never step back.
"""

from __future__ import annotations

from typing import Any

from ..core import assets
from ..core.state import is_night
from ..ui import fit, textsize
from ..ui.look import INSET, palette

VIEWPORT = "width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no, viewport-fit=cover"


def _mask(paths: str, w: float, h: float, width: float) -> str:
    svg = (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {w} {h}' fill='none' stroke='black' "
        f"stroke-width='{width}' stroke-linecap='round' stroke-linejoin='round'>{paths}</svg>"
    )
    return 'url("data:image/svg+xml,' + svg.replace("#", "%23").replace("<", "%3C").replace(">", "%3E") + '")'


MASKS = {
    "m-chev": _mask("<path d='M1.6 1.6 6.6 7 1.6 12.4'/>", 8.5, 14, 2.1),
    "m-ud": _mask("<path d='M1.5 6 5 2.4 8.5 6M1.5 10 5 13.6 8.5 10'/>", 10, 16, 1.8),
    "m-tick": _mask("<path d='M1.6 7 5.6 11 13.4 1.8'/>", 15, 13, 2.2),
    "m-fold": _mask("<path d='M1.8 6.2 11 1.8 20.2 6.2'/>", 22, 8, 2.4),
    "m-find": _mask("<circle cx='7' cy='7' r='5.2'/><path d='M11 11 15.4 15.4'/>", 17, 17, 1.8),
}


def ground() -> Any:
    """The color behind the page."""
    from aqt.qt import QColor

    return QColor(palette(is_night())["bg"])


def look(low: int = 0) -> dict[str, str]:
    """The style's colors and sizes, now. low: px of the home indicator's band, left free at a page's end."""
    night = is_night()
    out = dict(palette(night))
    out["ring"] = "rgba(255,255,255,.28)" if night else "rgba(0,0,0,.12)"
    for size in (13, 15, 17, 34):
        out[f"t{size}"] = f"{textsize.px(size)}px"
    wide = fit.column() + 2 * INSET
    out["col"] = "none" if wide > 100_000 else f"{wide}px"
    out["low"] = f"{low}px"
    return out


def html() -> str:
    """The page, with its look, so that the first frame is already right."""
    values = "".join(f"--{k}:{v};" for k, v in {**MASKS, **look()}.items())
    style = assets.load("settings/page.css")
    script = "\n".join(
        (
            assets.load("settings/base.js"),
            assets.load("settings/controls.js"),
            assets.load("settings/rows.js"),
            assets.load("settings/blocks.js"),
            assets.load("settings/pages.js"),
        )
    )
    return (
        f"<!doctype html><html><head><meta charset=utf-8><meta name=viewport content='{VIEWPORT}'>"
        f"<style>:root{{{values}}}{style}</style></head><body><div id=stack></div>"
        f"<script>(function () {{\n'use strict';\n{script}\n}})();</script></body></html>"
    )
