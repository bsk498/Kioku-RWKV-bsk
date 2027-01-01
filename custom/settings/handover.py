"""The kit's settings from one device to another, by way of the collection (pages/devices.py: General › Copy to
Another Device).

They are each device's own and are never synced by themselves. `send` leaves a copy of them in the collection's
configuration, which Anki syncs with the next sync; `use` takes the copy on the device it has come to. Only what isn't
as at first is in it (Anki sends the whole configuration with every sync), so what the copy doesn't name goes back to
its default. One copy is kept, the last one sent.

Left as each device has it: what goes by its screen or its hardware, light and dark, RWKV's own, the switch over
everything, and what the kit notes down for itself (`OWN`, `RT_OWN`). So are the top bar and the answer bar (`BARS`),
unless the device that takes the copy has `copy_bars` on: they are always in it. Anki's settings are not the kit's to
carry.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any

from ..config import DEFAULTS, on, settings
from ..core import guard
from . import styles, undo
from .apply import BOTTOM_SPACE, TONE
from .migrate import NO_ROW

logger = logging.getLogger(__name__)

KEY = "kiokuCustomSettings"
OWN = (
    frozenset(NO_ROW)
    | TONE
    | BOTTOM_SPACE
    | {
        "enabled",
        "status_in_bar",  # (these three: an iPad's)
        "side_by_side",
        "card_drag",
        "rwkv_threads",
        "app_icon",
        "profiling",
        "bar_size",
        "copy_bars",
        "due_only",
        "light_before",
        "swipe_grade_asked",
        "previews_folded",
        "empty_bars",
        "card_was",
        "drain_last",
        "backup_skipped",
        "heat_from_addon",
        "rt_placed",
        "rt_built_in",
    }
)
# the bars' look, the answer bar and the top bar, as config.py has them together, and what stands elsewhere in it
_KEYS = list(DEFAULTS)
BARS = frozenset(_KEYS[_KEYS.index("bar_style") : _KEYS.index("ios_pages")]) | {
    "bars_away",
    "rt_join",
    "tools_overlay",
    "tools_position",
}
# Remaining Time's, by its own names: where its box is, and whether it keeps its data here
RT_OWN = frozenset(
    {
        "bar_region",
        "bar_region_landscape",
        "column_vertical",
        "column_vertical_landscape",
        "bar_x",
        "bar_x_landscape",
        "bar_away",
        "bar_away_y",
        "save_data",
    }
)


@dataclass(frozen=True)
class Copy:
    device: str
    at: float
    kit: dict[str, Any]
    rt: dict[str, Any] | None  # None: the add-on wasn't there


def device() -> str:
    from ..decks import sidebar

    return "iPad" if sidebar.tablet() else "iPhone"


def _looks(looks: Any) -> dict[str, Any]:
    """Each bar style's own look (styles.py), without what stays on a device."""
    out = {}
    for style, look in dict(looks or {}).items():
        if isinstance(look, dict):
            out[style] = {k: v for k, v in look.items() if k not in OWN}
            if isinstance(look.get("rt"), dict):
                out[style]["rt"] = {k: v for k, v in look["rt"].items() if k not in RT_OWN}
    return out


def _rt_config() -> tuple[Any, dict[str, Any], dict[str, Any]] | None:
    """(the add-on, its settings, their defaults)"""
    rt = styles._rt()
    return (rt, rt.config.get(), rt.config.DEFAULTS) if rt is not None else None


def package() -> dict[str, Any]:
    now = settings()
    kit = {k: now[k] for k, first in DEFAULTS.items() if k not in OWN and now[k] != first}
    if "looks" in kit:
        kit["looks"] = _looks(kit["looks"])
    found = {"from": device(), "at": int(time.time()), "kit": kit}
    rt = _rt_config()
    if rt is not None:
        _rt, conf, first = rt
        found["rt"] = {k: v for k, v in conf.items() if k in first and k not in RT_OWN and v != first[k]}
    return found


def send() -> bool:
    import aqt

    col = aqt.mw.col
    if col is None:
        return False
    col.set_config(KEY, package())
    return True


@guard.safe(None)
def found() -> Copy | None:
    """The copy in the collection."""
    import aqt

    got = aqt.mw.col.get_config(KEY) if aqt.mw.col is not None else None
    if not isinstance(got, dict) or not isinstance(got.get("kit"), dict):
        return None
    rt = got.get("rt")
    return Copy(
        str(got.get("from") or "?"), float(got.get("at") or 0), got["kit"], rt if isinstance(rt, dict) else None
    )


def _merged(sent: dict[str, Any], first: dict[str, Any], own: frozenset[str]) -> dict[str, Any]:
    """Every setting that is carried: as sent, or as at first. One of a kind this version doesn't know (the other device
    has another) is left at its default."""
    out = {}
    for key, default in first.items():
        if key not in own:
            value = sent.get(key, default)
            out[key] = value if type(value) is type(default) else default
    return json.loads(json.dumps(out))  # (copies: the defaults' own lists stay theirs)


@guard.safe(None)
def _put_rt(values: dict[str, Any]) -> None:
    rt = _rt_config()
    if rt is None:
        return
    addon, conf, _first = rt
    changed = {k: v for k, v in values.items() if k in conf and conf[k] != v}
    if not changed:
        return
    conf.update(changed)
    addon.config.save(conf)
    if addon.addon is not None:
        addon.addon.on_settings_saved(set(changed))
    for nav in undo.shown():  # (its pages in an open Settings have their own copy)
        pages = getattr(nav.remaining_time, "pages", None)
        if pages is not None:
            pages.conf.update(changed)
            pages.refresh()


def use(copy: Copy, phone: Any) -> None:
    """The copy's settings on this device, at once; one change for Undo."""
    now, name = settings(), f"Settings from {copy.device}"
    own = OWN if on("copy_bars") else OWN | BARS
    values = {k: v for k, v in _merged(copy.kit, DEFAULTS, own).items() if now[k] != v}
    old: dict[str, Any] = {}
    rt = _rt_config()
    if rt is not None and copy.rt is not None:
        _addon, conf, first = rt
        theirs = {k: v for k, v in _merged(copy.rt, first, RT_OWN).items() if k in conf and conf[k] != v}
        old = {k: conf[k] for k in theirs}
        _put_rt(theirs)

    def back() -> None:
        _put_rt(old)

    if values:
        with undo.called(name):
            phone.changed_all(values, back if old else None)
    elif old:
        undo.add(name, back, lambda: True, KEY)
    logger.info("%d settings taken from the copy sent by %s", len(values) + len(old), copy.device)
