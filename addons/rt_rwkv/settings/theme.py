"""The panel's style sheet (web/settings.qss), and its following a change of theme while it is open.

One sheet for the whole panel: a sheet on each control makes building the pages slow.
"""

from __future__ import annotations

import re
import weakref
from functools import cache

from ..device import TOUCH
from ..files import web_text
from ..tasks import log
from .palette import Palette, mix
from .sizes import HEAD, SMALL, TEXT

SIZES = {
    "TEXT": TEXT,
    "SMALL": SMALL,
    "HEAD": HEAD,
    "PAGE_TITLE": 26 if TOUCH else 20,
    "LARGE_TITLE": 34 if TOUCH else 22,
    "TITLE_PAD": 4 if TOUCH else 2,
    "KEYS_RADIUS": 10 if TOUCH else 7,
    "KEYS_TEXT": TEXT - 2,
}

_panels: weakref.WeakSet = weakref.WeakSet()  # those that are open


@cache
def _source() -> str:
    return web_text("settings.qss")


def style_sheet(pal: Palette) -> str:
    colours = {name.upper(): getattr(pal, name).name() for name in ("bg", "fg", "sub", "field", "accent", "danger")}
    colours["DIM"] = mix(pal.fg, pal.card, 0.4).name()
    values = {**SIZES, **colours}
    return re.sub(r"__([A-Z_]+?)__", lambda m: str(values[m[1]]), _source())


@cache
def _hook() -> None:
    from aqt import gui_hooks

    gui_hooks.theme_did_change.append(_theme_changed)


def follow(panel) -> None:
    """panel.restyle() at every change of theme, for as long as there is a panel."""
    _panels.add(panel)
    _hook()


def _theme_changed() -> None:
    for panel in list(_panels):
        try:
            panel.restyle()
        except RuntimeError:  # its window has gone
            _panels.discard(panel)
        except Exception as e:
            log("restyling the settings failed:", e)
