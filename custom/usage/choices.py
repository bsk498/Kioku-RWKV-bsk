"""What the top bar's readout can show, and what is chosen (`usage_bar`, `usage_bar_2`, `usage_bar_3`, `usage_every`,
`usage_pill`): up to three figures, how often they are read, and whether they stand in a capsule."""

from __future__ import annotations

from typing import Any

from ..config import on, value

BAR_CHOICES = {
    "": "None",
    "cpu": "CPU",
    "mem": "Memory",
    "heat": "Heat",
    "level": "Battery Level",
    "drain": "Battery Use",
    "left": "Battery Time Left",
    "cards": "Cards Done Today",  # (these three: bars/todaypill.py)
    "correct": "% Correct Today",
    "minutes": "Minutes Studied Today",
}
BAR_KEYS = {"usage_bar": "First", "usage_bar_2": "Second", "usage_bar_3": "Third"}
PAIRS = {  # one setting of an earlier version that stood for two figures
    "both": ("cpu", "drain"),
    "level_drain": ("level", "drain"),
    "cpu_mem": ("cpu", "mem"),
    "cards_correct": ("cards", "correct"),
}
BATTERY_FIGURES = {"drain", "level", "left"}
EVERY = {
    "1": "Every Second",
    "2": "Every 2 Seconds",
    "5": "Every 5 Seconds",
    "10": "Every 10 Seconds",
    "30": "Every 30 Seconds",
}


def shown() -> tuple[str, ...]:
    """The readout's figures, in order; none without the kit's top bar."""
    if not on("topbar"):
        return ()
    out: list[str] = []
    for key in BAR_KEYS:
        chosen = str(value(key) or "")
        out += [name for name in PAIRS.get(chosen, (chosen,)) if name and name in BAR_CHOICES and name not in out]
    return tuple(out[: len(BAR_KEYS)])


def timed() -> bool:
    """The readout shows something that is read again and again (what was studied today is not)."""
    from ..bars import todaypill

    return bool(set(shown()) - set(todaypill.MODES))


def offered(key: str) -> dict[str, str]:
    """What one of the three can be: not what another one shows."""
    taken = {value(k) for k in BAR_KEYS if k != key} - {"", value(key)}
    return {name: words for name, words in BAR_CHOICES.items() if name not in taken}


def split_pairs(stored: dict[str, Any]) -> dict[str, str]:
    """A stored pair as the two figures it stood for."""
    pair = PAIRS.get(str(stored.get("usage_bar") or ""))
    return {} if pair is None else {"usage_bar": pair[0], "usage_bar_2": pair[1]}


def every_ms() -> int:
    """How often the readout is read (Phone › Top Bar › Refresh)."""
    chosen = str(value("usage_every") or "")
    return int(chosen if chosen in EVERY else "5") * 1000


def pill() -> bool:
    return on("usage_pill")
