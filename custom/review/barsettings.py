"""What the settings say about the answer bar: its sizes, its button shapes, and all its page is told (`live_settings`).

Phone › Answer Bar has a row for each size (SIZE_ROWS) and one for three at once (PRESETS). Each bar style has sizes of
its own: Classic's under the setting's name, the capsule's under "cap_" + that name (`size_key`). The page (web/review/
bottombar.css and .js) knows only CSS variables, classes on <html> and a small object of places, so a change is one call
of its kcApply(), without drawing the bar again.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import DEFAULTS, settings
from . import barlayout

logger = logging.getLogger(__name__)

SIZES = {  # setting: its CSS variable
    "button_height": "--kc-btn-h",
    "strip_counts_size": "--kc-scount",
    "timer_size": "--kc-tsize",
    "icon_size": "--kc-icon",
    "icon_inset": "--kc-inset",
    "strip_height": "--kc-strip-h",
    "label_size": "--kc-label",
    "interval_size": "--kc-ivl",
    "button_gap": "--kc-gap",
    "button_radius": "--kc-radius",
    "bottom_padding": "--kc-pad",
    "label_gap": "--kc-lgap",
}
# The sizes with a row of their own: name, least, most
SIZE_ROWS = {
    "Buttons": {"button_height": ("Height", 24, 72), "button_gap": ("Space Between", 0, 16)},
    "Text on the Buttons": {
        "interval_size": ("Interval", 8, 26),
        "label_size": ("Label", 8, 20),
        "label_gap": ("Space Between", 0, 12),
    },
    "Line Above the Buttons": {"strip_height": ("Height", 16, 44), "icon_size": ("Icons", 14, 30)},
    # (beside the switches of what they size)
    "Show": {"strip_counts_size": ("Due Counts Size", 8, 22), "timer_size": ("Timer Size", 8, 22)},
}
CAPSULE_SIZES = tuple(key for rows in SIZE_ROWS.values() for key in rows)
CAPSULE_INSET = {"--kc-inset": "8px"}  # (the capsule's icons, no row)

PRESET_KEYS = ("button_height", "interval_size", "label_size")
PRESETS = {  # what Size sets, by style: capsule, Classic
    "standard": ((40, 16, 12), (28, 16, 10)),
    "large": ((48, 18, 13), (36, 17, 11)),
    "xl": ((57, 20, 14), (45, 18, 12)),
}
PRESET_NAMES = {"standard": "Standard", "large": "Large", "xl": "Extra Large", "custom": "Custom"}

# Button Shape (`button_shape`): a button's corners, those that sit in the capsule's own (upright, on its side) and the
# capsule's around them, so the corners stay even; the last: what Classic's own corners are multiplied by
SHAPES = {"round": (13, 18, 17, 26, 24, 1.0), "medium": (8, 13, 11, 21, 18, 0.6), "square": (4, 8, 6, 16, 13, 0.25)}
SHAPE_NAMES = {"round": "Round", "medium": "Slightly Square", "square": "Square"}
SHAPE_VARS = ("--kc-radius", "--kc-end-n", "--kc-end-w", "--kc-cap-n", "--kc-cap-w")

COLOURS = {"--kc-c1": "color_again", "--kc-c2": "color_hard", "--kc-c3": "color_good", "--kc-c4": "color_easy"}
OTHER_SIDE = {"left": "right", "right": "left"}


def _capsule() -> bool:
    from ..bars import barstyle

    return barstyle.capsule()


def size_key(key: str) -> str:
    """The setting behind a size in the bar style in use."""
    return "cap_" + key if _capsule() else key


def preset_values(name: str) -> dict[str, int]:
    return dict(zip(map(size_key, PRESET_KEYS), PRESETS[name][0 if _capsule() else 1]))


def preset(s: dict[str, Any]) -> str:
    """The Size whose numbers are in use, else "custom"."""
    return next((n for n in PRESETS if all(s.get(k) == v for k, v in preset_values(n).items())), "custom")


# --- what the page is told ------------------------------------------------------------------------------------------


def _number(s: dict[str, Any], key: str) -> int:
    try:
        return int(s[key])
    except (TypeError, ValueError):
        return int(DEFAULTS[key])


def _places(s: dict[str, Any]) -> dict[str, Any]:
    """Where each part goes. The counts and the timer: upright, then on its side; the page picks."""
    places: dict[str, Any] = {
        "edit": s["pos_edit"],
        "more": s["pos_more"],
        "timebox": s["pos_timebox"],
        "counts": [barlayout.where("counts", wide, s) for wide in (False, True)],
        "timer": [barlayout.where("timer", wide, s) for wide in (False, True)],
        "mid": bool(s["buttons_centered"]),
    }
    if s["left_handed"]:
        for key in ("edit", "more"):
            places[key] = OTHER_SIDE.get(places[key], places[key])
    return places


def _classes(s: dict[str, Any], places: dict[str, Any], capsule: bool) -> dict[str, bool]:
    hidden = {
        "kc-hide-edit": places["edit"] == "hidden",
        "kc-hide-more": places["more"] == "hidden",
        "kc-hide-timer": s["pos_timer"] == "hidden",
        "kc-hide-timebox": places["timebox"] == "hidden",
        "kc-hide-counts": not s["strip_counts"],
    }
    return hidden | {
        "kc-no-tbline": not s["timebox_line"],
        "kc-no-labels": not s["show_labels"],
        "kc-wide": bool(s["wide_taps"]),
        "kc-lefty": bool(s["left_handed"]),
        "kc-crisp": bool(s["crisp_counts"]),
        "kc-prog": bool(s["review_progress"]),
        "kc-edges": bool(s["answer_edges"]) and not capsule,
        "kc-no-strip": all(hidden.values()),
    }


def _sizes(s: dict[str, Any], capsule: bool) -> dict[str, int]:
    """The sizes in the bar style in use, none smaller than what stands in it."""
    sizes = {key: _number(s, f"cap_{key}" if capsule and key in CAPSULE_SIZES else key) for key in SIZES}
    # (a line of text's digits are about 3/4 of its size)
    text, between = sizes["interval_size"], 0
    if s["show_labels"]:
        text, between = text + sizes["label_size"], sizes["label_gap"]
    sizes["button_height"] = max(sizes["button_height"], round(text * 0.75) + between + 4)
    sizes["strip_height"] = max(sizes[key] for key in ("strip_height", "icon_size", "strip_counts_size", "timer_size"))
    return sizes


def _variables(s: dict[str, Any], capsule: bool) -> dict[str, str]:
    sizes = _sizes(s, capsule)
    out = {var: f"{sizes[key]}px" for key, var in SIZES.items()}
    shape = SHAPES.get(str(s["button_shape"]), SHAPES["round"])
    if capsule:
        out |= CAPSULE_INSET | {var: f"{px}px" for var, px in zip(SHAPE_VARS, shape)}
    else:
        out["--kc-radius"] = f"{round(sizes['button_radius'] * shape[5])}px"
    try:
        from ..bars import deckbar

        out["--kc-pad"] = f"{deckbar.bottom_space()}px"  # (portrait and landscape have their own)
    except Exception:
        logger.exception("space under the answer bar")
    out["--kc-scount-w"] = "650" if s["strip_counts_bold"] else "400"
    return out | {var: s[key] for var, key in COLOURS.items()}


def live_settings() -> dict[str, Any]:
    """What the page's kcApply() takes: CSS variables, page classes, where things go, whether the timer always shows."""
    s, capsule = settings(), _capsule()
    places = _places(s)
    classes = _classes(s, places, capsule)
    # (something else than the counts stands in the strip: it stays when the counts are the top bar's)
    places["rest"] = not all(classes[f"kc-hide-{part}"] for part in ("edit", "more", "timer", "timebox"))
    return {"vars": _variables(s, capsule), "classes": classes, "place": places, "always": bool(s["always_timer"])}
