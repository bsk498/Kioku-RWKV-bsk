"""Capsule and Classic each keep their own look (`style_looks`).

`switch()` is what a change of Appearance › Style saves: the look in use is put away under the style that is left
(`looks`), and the one the other style had comes back. A style chosen for the first time starts with the look in use.
The answer bar's sizes need nothing here: each style has its own keys (review/barsettings.SIZE_ROWS). What isn't the
look (gestures, light and dark, text size, card fonts, sync) is shared, as is everything with `style_looks` off.

The Remaining Time box is part of the look: where it sits and its size are the add-on's own settings, kept and put back
with the rest.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..config import DEFAULTS, on, settings
from ..core import guard

KEPT = (
    # Appearance
    "bar_tint",
    "page_behind",
    "page_tint",
    "page_depth",
    "deck_covers",
    "cover_style",
    "accent",
    "density",
    # the top bar
    "top_height",
    "top_text",
    "battery_icon",
    "battery_percent",
    "battery_size",
    "status_in_bar",
    "status_time",
    "status_ampm",
    "status_network",
    "usage_pill",
    "bars_away",
    # the answer bar
    "counts_at",
    "timer_at",
    "counts_at_side",
    "timer_at_side",
    "buttons_centered",
    "button_shape",
    "pos_edit",
    "pos_more",
    "pos_timer",
    "pos_timebox",
    "timebox_line",
    "always_timer",
    "strip_counts",
    "show_labels",
    "strip_counts_bold",
    "review_progress",
    "answer_edges",
    "color_again",
    "color_hard",
    "color_good",
    "color_easy",
    "tools_overlay",
    "tools_position",
    # the Remaining Time box
    "rt_look",
    "rt_tone",
    "rt_join",
    "rt_button",
)
# the add-on's settings, by its own names
RT_KEPT = (
    "bar_region",
    "bar_region_landscape",
    "column_vertical",
    "column_vertical_landscape",
    "bar_x",
    "bar_x_landscape",
    "bar_font_size",
    "bar_opacity",
    "bar_progress",
)


@guard.safe(None)
def _rt() -> Any:
    from ..rwkv import rtbox

    rt = rtbox.addon()
    return rt if callable(getattr(getattr(rt, "config", None), "get", None)) else None


@guard.safe({})
def _rt_look(rt: Any) -> dict[str, Any]:
    conf = rt.config.get() if rt is not None else {}
    return {k: conf[k] for k in RT_KEPT if k in conf}


@guard.safe(None)
def _rt_back(rt: Any, kept: dict[str, Any]) -> None:
    if rt is None or not kept:
        return
    conf = rt.config.get()
    changed = {k: v for k, v in kept.items() if k in RT_KEPT and k in conf and conf[k] != v}
    if not changed:
        return
    conf.update(changed)
    rt.config.save(conf)
    if rt.addon is not None:
        rt.addon.on_settings_saved(set(changed))


def box_back() -> Callable[[], None]:
    """Puts the Remaining Time box back to how it is now (for Undo: `switch` gives it the other style's look)."""
    rt = _rt()
    kept = _rt_look(rt)
    return lambda: _rt_back(rt, kept)


def switch(new: str) -> dict[str, Any]:
    """The settings to save for the bar style new, only those that change."""
    now = settings()
    old = str(now.get("bar_style") or "capsule")
    if new == old:
        return {}
    if not on("style_looks"):
        return {"bar_style": new}
    looks = {k: dict(v) for k, v in dict(now.get("looks") or {}).items() if isinstance(v, dict)}
    rt = _rt()
    looks[old] = {k: now.get(k) for k in KEPT}
    kept_rt = _rt_look(rt)
    if kept_rt:
        looks[old]["rt"] = kept_rt
    back = looks.get(new) or {}
    _rt_back(rt, back.get("rt") or {})
    values = {k: back[k] for k in KEPT if k in back and k in DEFAULTS and back[k] != now.get(k)}
    return {**values, "bar_style": new, "looks": looks}
