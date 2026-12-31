"""The background and the spacing of the deck list and deck pages (Phone › Appearance, Phone › Decks).

- `page_tint` (Background Color): the page in a tint of one colour, with a soft light of the same colour behind the
  cards. From a palette, the accent's, plain, or one that goes with the time of day. Painted once a page; the bars have
  the page's colour before it is on screen (pagecolour.expect).
- `page_depth` (Background Strength): how deep that colour is, and how much of it the cards let through. (Plain: how
  deep the grey is.)
- `density`: Compact, Standard or Roomy rows, in the deck list, a deck's page and Settings.
- `crisp_counts`: the due counts in stronger colours.
"""

from __future__ import annotations

import logging
import time
from typing import NamedTuple

from ..config import on, value
from ..core import assets, guard
from ..core.state import is_night
from . import covers

logger = logging.getLogger(__name__)

DENSITY = {"compact": "Compact", "standard": "Standard", "roomy": "Roomy"}
ROWS = {"compact": (42, 42, 46), "standard": (50, 48, 52), "roomy": (60, 56, 60)}  # deck list, a deck's page, Settings
ARROW = 22  # the deck list's arrow (web/decks/decklist.css)
TILES = {
    "compact": "8px 0 7px",
    "roomy": "16px 0 15px",
}  # over and under the counts of the Today card and a deck's page

TINTS = {  # name, the colour; the page is a tint of it with a soft light of the same colour behind the cards
    "sky": ("Sky", (64, 156, 255)),
    "mint": ("Mint", (38, 196, 168)),
    "sage": ("Sage", (126, 172, 116)),
    "sand": ("Sand", (212, 172, 100)),
    "peach": ("Peach", (255, 146, 96)),
    "rose": ("Rose", (255, 104, 142)),
    "lavender": ("Lavender", (150, 122, 255)),
    "slate": ("Slate", (92, 116, 152)),
    "graphite": ("Graphite", (124, 124, 132)),
}
OTHER_TINTS = {"accent": "Match Accent", "plain": "Plain", "day": "Time of Day"}
# "day": from this hour on
DAY = ((5, (255, 176, 122)), (10, (96, 178, 255)), (16, (255, 130, 130)), (20, (118, 116, 255)))
DEPTHS = {"soft": "Soft", "medium": "Medium", "deep": "Deep"}


class Shade(NamedTuple):
    """How a theme's page is painted at one strength."""

    under: tuple[int, int, int]  # the theme's own grey under the colour
    part: float  # how much of the colour is in it
    glow: tuple[float, float]  # the two lights behind the cards
    card: tuple[int, int, int, float]  # the cards over them, and how much of the page they cover
    inks: dict[str, str] = {}  # what reads on those cards: small text, zeros and ⋯, the counts; none: Anki's own
    links: int = 0  # so much of the accent is in a link, the rest black (%); 0: the accent itself


def _inks(subtle: str, faint: str, new: str, learn: str, review: str) -> dict[str, str]:
    return {
        "fg-subtle": subtle,
        "fg-faint": faint,
        "state-new": new,
        "state-learn": learn,
        "state-review": review,
    }


ON_MEDIUM = _inks("#4c4d54", "#7b7d86", "#0050c8", "#b9151c", "#0a6129")
ON_DEEP = _inks("#3a3b42", "#63656e", "#0046b4", "#a10d14", "#07561f")
ON_SOFT_DARK = {"fg-subtle": "#b8b9c1", "fg-faint": "#86878f", "state-learn": "#ff8d87"}
ON_DARK = {"fg-subtle": "#a6a7af", "fg-faint": "#74757e", "state-learn": "#ff7b74"}
# (strength, dark)
SHADES = {
    ("soft", False): Shade((246, 246, 248), 0.075, (0.20, 0.15), (255, 255, 255, 0.80)),
    ("soft", True): Shade((38, 38, 41), 0.10, (0.13, 0.10), (72, 72, 78, 0.58), ON_SOFT_DARK),
    ("medium", False): Shade((226, 229, 236), 0.20, (0.34, 0.26), (255, 255, 255, 0.62), ON_MEDIUM, 49),
    ("medium", True): Shade((16, 16, 19), 0.09, (0.13, 0.09), (48, 48, 54, 0.60), ON_DARK),
    ("deep", False): Shade((178, 186, 202), 0.22, (0.30, 0.24), (255, 255, 255, 0.50), ON_DEEP, 37),
    ("deep", True): Shade((0, 0, 0), 0.03, (0.07, 0.05), (44, 44, 49, 0.62), ON_DARK),
}


# --- spacing --------------------------------------------------------------------------------------------


def density() -> str:
    got = str(value("density") or "standard")
    return got if on("enabled") and got in ROWS else "standard"


def _density_css(kind: str) -> str:
    chosen = density()
    if chosen == "standard":
        return ""
    row, line, _settings = ROWS[chosen]
    if kind != "DeckBrowser":
        return f":root {{ --kc-line: {line}px; --kc-tiles: {TILES[chosen]}; }}"
    if chosen == "compact":
        text, cover = "16px", "width: 25px; height: 25px; border-radius: 7px; font-size: 13px;"
    else:
        text, cover = "18px", "width: 34px; height: 34px; border-radius: 10px; font-size: 18px;"
    return (
        f":root {{ --kc-reach: {(row - ARROW) // 2}px; }}"
        f" html body tr.deck td {{ height: {row}px; }} a.deck {{ font-size: {text}; }}"
        f" #kc-today {{ padding: {TILES[chosen]}; }} .kc-cover {{ {cover} }}"
    )


@guard.safe(None)
def apply_density() -> None:
    """Settings' rows (each page takes it as it is built)."""
    from ..ui import look

    look.ROW_H = ROWS[density()][2]


# --- the colour behind the cards -----------------------------------------------------------------------------


def tint_rgb(key: str | None = None, hour: int | None = None, night: bool | None = None) -> tuple[int, int, int] | None:
    """The background's colour before it is lightened or darkened; None: no colour (Plain; ground() says what its page
    is)."""
    key = key or str(value("page_tint") or "accent")
    if key in TINTS:
        return TINTS[key][1]
    if key == "day":
        hour = time.localtime().tm_hour if hour is None else hour
        return next((c for h, c in reversed(DAY) if hour >= h), DAY[-1][1])
    if key == "accent":
        from ..bars import accent

        c = accent.colour(is_night() if night is None else night)
        return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
    return None


def shade(night: bool) -> Shade:
    depth = str(value("page_depth"))
    return SHADES[(depth if depth in DEPTHS else "medium", night)]


def base_rgb(rgb: tuple[int, int, int], night: bool) -> tuple[int, int, int]:
    """The page under the light: a part of the colour in the theme's own grey."""
    s = shade(night)
    return tuple(round(u + (c - u) * s.part) for u, c in zip(s.under, rgb))  # type: ignore[return-value]


def ground(night: bool, key: str | None = None) -> tuple[int, int, int] | None:
    """The deck pages' own colour. None: Anki's page as it is (Plain at its softest, or the kit's look for them off)."""
    if not on("ios_pages"):
        return None
    rgb, s = tint_rgb(key, night=night), shade(night)
    if rgb is not None:
        return base_rgb(rgb, night)
    return (round(sum(s.under) / 3),) * 3 if s is not SHADES["soft", night] else None  # type: ignore[return-value]


def inks(night: bool) -> dict[str, str]:
    """The colours of what is written on the cards, where they aren't Anki's (as on its own page, ground)."""
    return shade(night).inks if ground(night) else {}


def _text(s: Shade) -> str:
    out = "".join(f"--{name}: {ink}; " for name, ink in s.inks.items())
    if s.links:
        link = f"color-mix(in srgb, var(--kc-accent) {s.links}%, #000)"
        out += f"--kc-act: {link}; --kc-act-on: var(--kc-card); --fg-link: var(--kc-act);"
    return out


def _css(rgb: tuple[int, int, int], alpha: str = "") -> str:
    colour = ", ".join(map(str, rgb))
    return f"rgba({colour}, {alpha})" if alpha else f"rgb({colour})"


def glow_css(key: str | None = None) -> str:
    colours = {}
    for theme, night in (("", False), ("N", True)):
        base, rgb, s = ground(night, key), tint_rgb(key, night=night), shade(night)
        if base is None:
            return ""
        colours[theme + "BASE"] = _css(base)
        lights = (_css(rgb, f"{light:.2f}") if rgb is not None else "transparent" for light in s.glow)
        colours[theme + "G1"], colours[theme + "G2"] = lights
        colours[theme + "CARD"] = _css(s.card[:3], f"{s.card[3]:.2f}")
        colours[theme + "TEXT"] = _text(s)
    return assets.load("decks/glow.css", **colours)


def page_colour() -> str:
    """The deck list's and deck pages' own colour, "rgb(r, g, b)", known before they are drawn."""
    colour = ground(is_night())
    if colour is None:
        from ..bars import pagecolour

        return pagecolour._canvas()
    return _css(colour)


def page_css(kind: str) -> str:
    """What the settings add to the deck list's or a deck's page's style (pagelook asks)."""
    css = ""
    try:
        css += covers.page_css(kind) + _density_css(kind)
        if on("crisp_counts"):
            css += assets.load("decks/counts.css")
        css += glow_css()
    except Exception:
        logger.exception("deck pages' look")
    return css


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(apply_density)
