"""The colours and measures of the kit's own windows: iOS 26's, in points (Kioku's interface size scales them like the
rest of the app).

- cards: corner radius 26, 16 from the screen's sides, content 16 in from the card's edges, rows at least 52 tall;
- hairlines between rows: 1 pt, inset 16 at both ends;
- section titles 17 semibold in the secondary text colour; notes under a card 13, 7 below it;
- switch: a 63 x 28 track with a 37 x 24 pill knob; stepper: one 94 x 32 pill;
- menus: a panel of radius 24 whose rows are 44 tall.

Sources: Apple's HIG (colour, toggles, pop-up buttons, steppers, lists), WWDC25 "Build a UIKit app with the new design",
and published measurements of UIKit 26.5.
"""

from __future__ import annotations

SCALE = 3  # pictures are drawn at 3 pixels a point, the iPhone 15's
SWITCH_W, SWITCH_H = 63, 28
KNOB_W, KNOB_H = 37, 24
STEP_W, STEP_H = 94, 32
ROW_H = 52
RADIUS = 26
INSET = 16
# iOS keeps lists to a readable width on wide screens (readableContentGuide: 672 pt at the default text size), 790 px at
# an interface size of 85 %: an iPad's cards stay this wide, centred, instead of running label and switch 900+ px apart
READABLE = 790
NO_LIMIT = 16777215  # Qt's own QWIDGETSIZE_MAX

# A menu's panel: the see-through margin its shadow needs, its corners. Then its rows: a row's text at the least; what
# comes after it (END, or END_ICON where rows have symbols); before it CHECKS where rows have ticks, the tick at TICK.
# Qt adds the tick's own room to such a menu's width though the text doesn't start after it: 26 points more than any row
# needs, which a negative margin after the tick (sheets.menus) takes back.
ROUND = "kcRound"  # a menu's property: True with the panel (menupanel), False without it, None before it was asked
SHADOW = 20
PANEL_RADIUS = 24
LEAST, END, END_ICON = 88, 14, 38
CHECKS, TICK, TICK_WIDE = 32, 10, 15

# iOS 26's grouped-list colours: opaque equivalents of the system's translucent ones, over the card
_DARK = {
    "bg": "#000000",
    "card": "#1c1c1e",
    "sep": "#323235",
    "fg": "#ffffff",
    "sub": "#98989f",
    "faint": "#5b5b60",
    "accent": "#0091ff",
    "pressed": "#3a3a3c",
    "off": "#39393d",
    "on": "#30d158",
    "field": "#2c2c2f",
    "danger": "#ff4245",
    "glass": "#2c2c2e",
    "glass_rim": "#3d3d40",
    "divider": "#5a5a5e",
    "fill": "#1c1c1e",
    "flash": "#0b3a66",
}
_LIGHT = {
    "bg": "#f2f2f7",
    "card": "#ffffff",
    "sep": "#e6e6e8",
    "fg": "#000000",
    "sub": "#8a8a8e",
    "faint": "#c4c4c7",
    "accent": "#0088ff",
    "pressed": "#e3e3e8",
    "off": "#e9e9ea",
    "on": "#34c759",
    "field": "#eeeeef",
    "danger": "#ff383c",
    "glass": "#ffffff",
    "glass_rim": "#e2e2e6",
    "divider": "#c2c2c6",
    "fill": "#e3e3e8",
    "flash": "#d3e7fd",
}
_MENU_DARK = {
    "panel": "#2c2c2e",
    "rim": "#48484c",
    "sep": "#48484a",
    "pressed": "#48484c",
    "fg": "#ffffff",
}
_MENU_LIGHT = {
    "panel": "#ffffff",
    "rim": "#e4e4e8",
    "sep": "#e2e2e6",
    "pressed": "#ebebef",
    "fg": "#1c1c1e",
}


def palette(night: bool) -> dict[str, str]:
    """The colours of pages and cards, in the chosen accent and shade."""
    from ..bars import tone

    return tone.tint(accented(night), night)


def accented(night: bool) -> dict[str, str]:
    """The colours of pages and cards in the chosen accent, without the shade."""
    from ..bars import accent

    colours = _DARK if night else _LIGHT
    chosen = accent.colour(night)
    if chosen == colours["accent"]:
        return dict(colours)
    # a search result's flash: a wash of the accent over the card
    share = 0.32 if night else 0.17
    flash = "#" + "".join(
        f"{round(under * (1 - share) + over * share):02x}" for under, over in zip(_rgb(colours["card"]), _rgb(chosen))
    )
    return {**colours, "accent": chosen, "flash": flash}


def menu_palette(night: bool) -> dict[str, str]:
    """The colours of a menu's panel, in the chosen shade."""
    from ..bars import tone

    return tone.tint(dict(_MENU_DARK if night else _MENU_LIGHT), night)


def _rgb(colour: str) -> tuple[int, ...]:
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))
