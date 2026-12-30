"""How the bars look: one style and one colour for the top bar, the answer bar and the tab bar (Phone › Appearance ›
Bars).

- `bar_style`: "capsule": the top bar and the answer bar each float as one capsule that holds all of its parts, and
  what is around them is the page's (the card's) own colour, up behind the status bar. The deck list's links sit in a
  third capsule at the bottom (tabbar.py). "classic": the flat bars from edge to edge, links at the top.
- `bar_tint`: Dark Gray, Slate, Midnight, Black or Match Theme, in both styles and in light and dark. A capsule's
  colour is mixed with a little of the page behind it.

barpages.py gives them to the bars' pages; each bar's own rules are in topbar.py, review/bottombar.py and tabbar.py.
"""

from __future__ import annotations

from functools import lru_cache

from ..config import on, value

STYLES = {"capsule": "Capsule", "classic": "Classic"}
# name, over a light page, over a dark one
TINTS = {
    "gray": ("Dark Gray", "#3a3a3f", "#48484d"),
    "slate": ("Slate", "", ""),  # (slate_color)
    "midnight": ("Midnight", "#222c47", "#33426a"),
    "black": ("Black", "#141416", "#0b0b0c"),
    "theme": ("Match Theme", "#ffffff", "#3e3e42"),
}
CHOICES = {key: names[0] for key, names in TINTS.items()}
SLATE = "#2b313b"  # `slate_color` when it isn't a colour

SIDE, SIDE_WIDE = 12, 40  # px from a capsule to the screen's side: upright, and past the round corners in landscape
# On its side a phone's round corners (55 to 62 points) would cut the top capsule's ends: 40 px from the side and 6
# from the top leave 3 to 5 points between them.
TOP_WIDE = 6
WIDE_SIDE = (
    f"max(16px, min({SIDE_WIDE}px, calc(var(--kioku-safe-left, 0px) * 1000), "
    "calc(var(--kioku-safe-right, 0px) * 1000)))"
)


def capsule() -> bool:
    return on("topbar") and on("bottombar") and value("bar_style") != "classic"


def tint() -> str:
    got = value("bar_tint")
    return got if got in TINTS else "gray"


def coloured() -> bool:
    """The bars have a dark colour of their own, whatever the theme."""
    return on("enabled") and tint() != "theme"


def styled() -> bool:
    """The bars look other than Anki draws them: a colour of their own, or capsules."""
    return coloured() or capsule()


def own_slate() -> str:
    """The Slate choice itself, #rrggbb."""
    from aqt.qt import QColor

    c = QColor(str(value("slate_color") or ""))
    return c.name() if c.isValid() else SLATE


def fill(night: bool, name: str | None = None) -> str:
    """The bars' colour over a light or a dark page, #rrggbb."""
    name = name or tint()
    if name == "slate":
        return shade(own_slate(), 0.07) if night else own_slate()
    return TINTS[name][2 if night else 1]


@lru_cache(maxsize=64)
def shade(colour: str, amount: float) -> str:
    """colour lightened (amount > 0) or darkened (< 0), as #rrggbb."""
    from aqt.qt import QColor

    c = QColor(colour)
    if not c.isValid():
        c = QColor(SLATE)
    h, s, lightness, a = c.getHslF()
    return QColor.fromHslF(h, s, min(1.0, max(0.0, lightness + amount)), a).name()


def hex_rgb(r: int, g: int, b: int) -> str:
    return f"#{r:02x}{g:02x}{b:02x}"
