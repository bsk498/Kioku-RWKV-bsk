"""Settings saved by an earlier version of the kit, brought up to this one.

`run` goes through STEPS once per start, as Anki's window is up. A step looks for what it is about among what is stored
and saves the change, so each does its work once.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import DEFAULTS, KEY, save, settings, stored_settings

logger = logging.getLogger(__name__)

# Switches without a row go back to their defaults, or one would stay off with no way to turn it on. They are on for
# everyone (each fixes something, or makes it faster), and settings so that a fault can be narrowed down.
NO_ROW = (
    "opening",
    "speed",
    "quick_limit_label",
    "warm_pages",
    "quiet_gc",
    "quick_theme",
    "sound_end_check",
    "late_deck_counts",
    "rwkv_keep_state",
    "history_reads",
    "recover_pages",
    "landscape_taps",
    "fast_touch",
    "pad_presses_once",
    "card_edge",
    "settings_search",
    "no_auto_pad",
    "scrolling",
    "scroll_to_top",
    "battery",
    "wide_taps",
    "zoom_menu",
    "long_press_select",
    "tone_on",
    "crisp_counts",
    "more_condense",
    "card_ahead",
    "window_process",
    "editor_ahead",
    "quiet_saves",
)
# (no rows either, but what was set stays: icon_inset, button_radius, strip_counts_bold, answer_edges, pos_edit,
# battery_size, tone_night, slate_color, bar_size)


# an old switch -> the place it is now
PLACES = {
    "strip_edit": "pos_edit",
    "strip_more": "pos_more",
    "strip_timer": "pos_timer",
    "strip_timebox": "pos_timebox",
}


def _places(stored: dict[str, Any]) -> None:
    """The answer bar's items had a switch each; now each has a place."""
    if any(k in stored for k in PLACES):
        hidden = {place: "hidden" for item, place in PLACES.items() if stored.get(item) is False}
        _put({**{k: v for k, v in stored.items() if k not in PLACES}, **hidden})


def _pad_turned(stored: dict[str, Any]) -> None:
    """A controller was held with A at the top unless said otherwise, up to -132. Where that was so it stays; new
    installs begin upright. What tells them apart is the bars' style, which every start saves (the next step)."""
    if "pad_turned" not in stored:
        save({"pad_turned": "bar_style" in stored})


def _bar_styles(stored: dict[str, Any]) -> None:
    """From before Capsule and Classic. A stored Slate color is not carried over: the bars start dark gray."""
    if stored and "bar_style" not in stored:
        moved: dict[str, Any] = {"bar_style": "capsule", "tools_overlay": True}
        if stored.get("day_glow") is False:
            moved["page_tint"] = "plain"
        save(moved)


def _timer_place(stored: dict[str, Any]) -> None:
    """The timer's place was one for both ways round, and in the setting that says now whether there is a timer."""
    place = stored.get("pos_timer")
    if place in ("left", "right"):
        save({"pos_timer": "counts", **{k: place for k in ("timer_at", "timer_at_side") if not stored.get(k)}})


def _haptics(stored: dict[str, Any]) -> None:
    """One switch became three: off stays off."""
    if stored.get("feedback_ticks") is False and "grade_tick" not in stored:
        save({"grade_tick": False, "flip_tick": False})


def _no_row(stored: dict[str, Any]) -> None:
    if all(stored.get(k, DEFAULTS[k]) == DEFAULTS[k] for k in NO_ROW):
        return
    save({k: DEFAULTS[k] for k in NO_ROW})
    # two of them were read earlier in this start, as the window came up: the scrollers' feel and the log levels
    try:
        import aqt

        from ..input import scrolling
        from ..system import logfile

        scrolling.set_defaults()
        if aqt.mw is not None:
            scrolling.scan(aqt.mw)
        logfile.apply_log_levels()
    except Exception:
        logger.exception("switches with no row back on")


def _bar_size(stored: dict[str, Any]) -> None:
    """Button Size was one choice. Now each size has a row: Capsule's own get what the choice stood for, and Classic's,
    which it was added to, keep what they looked like."""
    name = stored.get("bar_size")
    if name not in ("large", "xl"):
        return
    from ..review import barsettings

    cap, plain = barsettings.PRESETS[name]
    now = settings()
    more = [a - b for a, b in zip(plain, barsettings.PRESETS["standard"][1])]
    save(
        {
            "bar_size": "standard",
            **{"cap_" + k: v for k, v in zip(barsettings.PRESET_KEYS, cap)},
            **{k: int(now[k]) + d for k, d in zip(barsettings.PRESET_KEYS, more)},
        }
    )


def _usage_pairs(stored: dict[str, Any]) -> None:
    """A pair of figures for the top bar is two figures now."""
    from ..usage import choices

    if two := choices.split_pairs(stored):
        save(two)


def _efficiency_cores(stored: dict[str, Any]) -> None:
    if "efficiency_cores" in stored:
        _put({k: v for k, v in stored.items() if k != "efficiency_cores"})


def _put(values: dict[str, Any]) -> None:
    """values are all that is stored."""
    import aqt

    aqt.mw.pm.meta[KEY] = values
    save({})


STEPS: tuple[Callable[[dict[str, Any]], None], ...] = (
    _places,  # (before the next ones, whose save forgets the old keys)
    _pad_turned,  # (before _bar_styles, which it goes by)
    _bar_styles,
    _timer_place,
    _haptics,
    _no_row,
    _bar_size,
    _usage_pairs,
    _efficiency_cores,
)


def run() -> None:
    for step in STEPS:
        step(stored_settings())
