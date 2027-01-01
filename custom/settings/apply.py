"""Making changed settings visible at once.

    apply_change({"bar_style"})

`STEPS` is the whole of it: which function shows which settings, in the order they run. The function is a module's own
(`"bars.topbar.redraw"`), imported when a setting of its is first changed. Each runs once per change however many
settings ask for it, and one that fails is logged and doesn't keep the others from running.

A setting that no step names needs none: it is asked where it is used, at the next card, page or window.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Iterable, Set
from typing import NamedTuple

from ..config import value

logger = logging.getLogger(__name__)

KIT = __package__.rpartition(".")[0]  # kioku.custom

GRADE_COLORS = frozenset({"color_again", "color_hard", "color_good", "color_easy"})
# what the answer bar's page shows and can take while it is on the screen
LIVE_BOTTOM = GRADE_COLORS | {
    "bottombar",
    "wide_taps",
    "button_height",
    "bottom_padding",
    "bottom_padding_portrait",
    "strip_counts",
    "always_timer",
    "pos_edit",
    "pos_more",
    "pos_timer",
    "pos_timebox",
    "timebox_line",
    "strip_counts_size",
    "timer_size",
    "icon_size",
    "icon_inset",
    "strip_height",
    "label_size",
    "interval_size",
    "button_gap",
    "button_radius",
    "show_labels",
    "strip_counts_bold",
    "label_gap",
    "answer_edges",
    "review_progress",
    "crisp_counts",
    "left_handed",
    "tools_overlay",
    "tools_position",
    "button_shape",
    "buttons_centered",
    "counts_at",
    "timer_at",
    "counts_at_side",
    "timer_at_side",
    "cap_button_height",
    "cap_button_gap",
    "cap_interval_size",
    "cap_label_size",
    "cap_label_gap",
    "cap_strip_height",
    "cap_strip_counts_size",
    "cap_timer_size",
    "cap_icon_size",
}
BOTTOM_SPACE = frozenset(
    {"bottom_padding", "bottom_padding_portrait", "cap_bottom_padding", "cap_bottom_padding_portrait"}
)
COUNTS_PLACE = frozenset({"strip_counts", "counts_at", "counts_at_side"})  # they can be the top bar's (barlayout.py)
LIVE_TOP = frozenset(
    {
        "topbar",
        "battery_icon",
        "battery_percent",
        "usage_bar",
        "usage_bar_2",
        "usage_bar_3",
        "usage_pill",
        "usage_every",
    }
)
LIVE_BATTERY = frozenset({"battery_size", "status_time", "status_ampm", "status_network"})
CAPSULES = frozenset({"bar_style", "topbar", "bottombar"})  # whether the bars are capsules at all (barstyle.capsule)
BARS_LOOK = CAPSULES | {"bar_tint", "slate_color"}
COLORS = frozenset({"accent", "page_tint", "page_depth"})
LIVE_GESTURES = frozenset(
    {
        "taps",
        "tap_question",
        "tap_left",
        "tap_center",
        "tap_right",
        "swipes",
        "swipe_left",
        "swipe_right",
        "swipe_grade",
        "edge_back",
        "tools_overlay",
        "tools_position",
    }
)
# what a review's bar is made with, which a change of its style doesn't reach: it is made again as Settings closes
BAR_ANEW = LIVE_BOTTOM | {"enabled", "voiceover"}
TONE = frozenset({"tone_on", "tone_sun", "tone_night", "tone_level"})
DECK_PAGES = frozenset(
    {
        "deck_covers",
        "covers",
        "cover_style",
        "density",
        "deck_swipe",
        "deck_hold",
        "deck_sheet",
        "deck_drag",
        "deck_search",
        "due_only",  # (Reset All, and an undo of it: else it is tapped on the page itself)
        "crisp_counts",
        "page_moves",
        "ios_pages",
        "today_card",
        "heat_list",
        "heat_deck",
        "heat_figures",
        "heat_color",
        "heat_span",
        "heat_due",
        "heat_left_out",
        "pull_sync",
        "voiceover",
    }
)


class Step(NamedTuple):
    run: str  # the function that shows them, from the kit's package on
    keys: Set[str] = frozenset()  # the settings it shows
    within: str = ""  # a step whose work includes this one's: with that one, this one is left out
    alone: bool = False  # not when All Changes is switched, only for its own settings


STEPS = (
    Step("bars.barpages.redraw_bars", BARS_LOOK),
    Step("bars.pagecolour.refresh", BARS_LOOK),
    Step("bars.deckbar.push_bottom_space", BOTTOM_SPACE),  # (the deck list's and overview's bar too)
    Step("review.bottombar.push_live", LIVE_BOTTOM | BARS_LOOK, within="bars.deckbar.push_bottom_space"),
    Step("review.barlayout.refresh", COUNTS_PLACE | BARS_LOOK),
    Step("settings.apply.screen_awake", {"keep_awake", "awake_review"}),
    Step("usage.monitor.apply", LIVE_TOP),  # (before the bar is drawn: it has the figures)
    Step("bars.topbar.redraw", LIVE_TOP | BARS_LOOK | COLORS | {"ios_pages", "pad_sign"}),
    Step("bars.topbar.push_height", {"top_height", "top_text"}, within="bars.topbar.redraw"),
    Step("bars.batteryicon.apply", LIVE_TOP),
    Step("bars.onebar.update", LIVE_BATTERY | {"topbar", "battery_icon", "status_in_bar"}),
    Step("bars.batteryicon.refresh", LIVE_BATTERY, within="bars.topbar.redraw"),
    Step("bars.pagecolour.theme_turned", COLORS, within="bars.pagecolour.refresh"),
    Step("input.landscape.undelay_gates"),
    Step("decks.deckskin.apply_density", {"density"}),
    Step("rwkv.rtbox.refresh", BARS_LOOK | {"rt_look", "rt_tone", "rt_join", "rt_button"}),
    Step("review.roomy.push_room", BARS_LOOK),
    Step("decks.pagelook.redraw", DECK_PAGES | BARS_LOOK | COLORS),
    Step("review.roomy.update", {"bars_away"}),
    Step("review.swipegrade.apply", GRADE_COLORS | {"swipe_grade"}),  # (its badge has the buttons' colors)
    Step("review.cardhold.apply", {"card_hold"}),
    Step("core.uikit.update_edges", {"edge_first"}),
    Step("decks.sidebar.update", {"side_by_side"}),
    Step("browse.cardontop.refresh", {"card_on_top"}),
    Step("bars.tabbar._tell_top", {"top_profile"}),
    Step("review.cardstyle.apply_font", {"card_font", "card_tilt"}),
    Step("review.cardstyle.apply_tilt", {"card_font", "card_tilt"}),
    Step("bars.tone.sun_again", {"tone_sun"}, alone=True),
    Step("bars.tone.apply", TONE),
    Step("settings.prefswindow.restyle_open", TONE | {"accent"}),
    Step("system.quietaudio.apply", {"card_audio"}),
    Step("system.appicon.apply", {"app_icon"}, alone=True),  # (iOS shows a message each time)
    Step("settings.apply.cores", {"rwkv_threads"}, alone=True),  # (a file the next start reads)
    Step("ui.navbar.apply_setting", {"navbar"}),
    Step("review.cardtext.apply", {"card_zoom"}),
    Step("decks.pagetext.apply", {"decks_text"}),
    Step("system.logfile.apply_log_levels", {"profiling"}),
    Step("system.speed.apply"),
    Step("system.nofullscreen.apply"),
    Step("usage.profiling.apply", {"profiling"}),
    Step("input.gestures.push_config", LIVE_GESTURES),
    Step("bars.motion.apply", CAPSULES | {"press_shrink", "card_fade", "card_anim", "scroll_shadow"}),
    Step("review.cardspace.apply", {"tight_cards"}),
    Step("bars.motion.apply_ankihub", {"hide_ankihub_link"}),
    Step("bars.floating.refresh", CAPSULES | {"page_behind"}),
    Step("input.edgeback.apply", {"edge_back"}),
    Step("input.touch.apply"),  # (the tap on the status bar too)
    Step("input.scrolling.set_defaults"),
)


def wanted(keys: Iterable[str]) -> list[Step]:
    """The steps these settings need. "enabled", the switch over all of them, needs them all."""
    keys = set(keys)
    everything = "enabled" in keys
    found = [s for s in STEPS if keys & s.keys or everything and not s.alone]
    names = {s.run for s in found}
    return [s for s in found if s.within not in names]


def apply_change(keys: Iterable[str]) -> None:
    """Make changed settings visible now."""
    for step in wanted(keys):
        module, _, name = step.run.rpartition(".")
        try:
            getattr(importlib.import_module(f"{KIT}.{module}"), name)()
        except Exception:
            logger.exception("applying %s", step.run)


def screen_awake() -> None:
    from ..review import awake

    awake.apply(force=True)


def cores() -> None:
    from ..rwkv import rwkvcores

    rwkvcores.set_threads(int(value("rwkv_threads") or 0))
