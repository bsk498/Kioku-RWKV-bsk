"""Figures that can start over: after Reset a tab's charts count only what came since. Nothing is deleted, so Show All
brings the rest back. The times are in user_files/resets.json."""

from __future__ import annotations

import time

from ..files import read_json, save_json, user_file
from ..formats import esc, when
from .parts import button

RESETS_FILE = user_file("resets.json")
# what starts over -> the tab it is on: everything logged with the answers, and the past sessions
TAB_OF = {"calibration": "rwkv", "sessions": "accuracy"}
LOADS = "load"  # what the load times had for themselves before -131: still kept to, until Show All


def _times() -> dict:
    kept = read_json(RESETS_FILE)
    return kept if isinstance(kept, dict) else {}


def reset(what: str) -> None:
    save_json(RESETS_FILE, {**_times(), what: time.time()})


def show_all(what: str) -> None:
    gone = (what, LOADS) if what == "calibration" else (what,)
    save_json(RESETS_FILE, {k: v for k, v in _times().items() if k not in gone})


def since(what: str) -> float:
    """When it was last reset, 0 when it shows everything."""
    try:
        return float(_times().get(what) or 0)
    except (TypeError, ValueError):
        return 0.0


def said(what: str, h24: bool) -> str:
    """HTML, "" when it shows everything."""
    at = since(what)
    return f"since {esc(when(at, h24))}" if at else ""


def buttons(what: str) -> list[str]:
    """Reset and, once reset, Show All."""
    again = button(
        "Reset", f"rt:resetgraph:{what}", "Count from now. What came before is kept: Show All brings it back."
    )
    some_left_out = since(what) or (what == "calibration" and since(LOADS))
    return [button("Show All", f"rt:unreset:{what}", "Count everything again"), again] if some_left_out else [again]
