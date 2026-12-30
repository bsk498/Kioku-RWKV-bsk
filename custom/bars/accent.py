"""The accent colour (`accent`; Phone › Appearance › Accent Color).

One colour for everything that can be tapped or is switched on: Study Now, the tab bar's current tab, links and values
in Settings, alerts' default button, the Undo capsule. Each choice is a pair (light, dark) of iOS 26's system colours,
so it reads on both. What has a meaning of its own keeps its colour: the answer buttons, due counts, switches' green,
red for deleting.
"""

from __future__ import annotations

from ..config import settings

BLUE = ("#0088ff", "#0091ff")
COLOURS = {
    "blue": ("Blue", *BLUE),
    "indigo": ("Indigo", "#6155f5", "#6d7cff"),
    "purple": ("Purple", "#cb30e0", "#db34f2"),
    "pink": ("Pink", "#ff2d55", "#ff375f"),
    "red": ("Red", "#ff383c", "#ff4245"),
    "orange": ("Orange", "#e8730c", "#ff9230"),  # (iOS's #ff8d28 is too light under white text)
    "green": ("Green", "#1f9d49", "#30d158"),
    "teal": ("Teal", "#0092a3", "#00d2e0"),
    "graphite": ("Graphite", "#5b5b61", "#a1a1a8"),
}


def name() -> str:
    try:
        s = settings()
        got = str(s.get("accent") or "blue")
        return got if s.get("enabled") and got in COLOURS else "blue"
    except Exception:
        return "blue"


def colour(night: bool) -> str:
    return COLOURS[name()][2 if night else 1]


def _rgb(colour_: str) -> str:
    return ", ".join(str(int(colour_[i : i + 2], 16)) for i in (1, 3, 5))


def paint(text: str) -> str:
    """A page's style with iOS's blue (as the kit writes it) in the chosen colour."""
    if name() == "blue":
        return text
    light, dark = colour(False), colour(True)
    for old, new in ((BLUE[0], light), (BLUE[1], dark)):
        text = text.replace(old, new).replace(f"rgba({_rgb(old)},", f"rgba({_rgb(new)},")
    return text
