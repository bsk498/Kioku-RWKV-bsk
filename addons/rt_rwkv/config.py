"""The add-on's settings: Anki's own store for it (config.json has the defaults, config.md says what each does), with
the defaults for what is missing and nothing out of bounds, so the rest of the add-on needn't check.
"""

from __future__ import annotations

import json
import os
import re

from .files import HERE
from .tasks import log

FIELDS = (  # in the settings' order
    "elapsed",
    "remaining",
    "eta",
    "total",
    "done",
    "pace",
    "cpm",
    "retention",
    "retention_today",
    "goal",
    "today",
    "today_cards",
    "streak",
    "left",
    "card",
    "rwkvp",
    "avgp",
    "pagain",
    "pred",
    "load",
    "refresh",
)

REGIONS = (
    "bottom-right",
    "bottom-left",
    "bottom-center",
    "top-right",
    "top-left",
    "top-center",
    "left-column",
    "center-column",
    "right-column",
    "free-column",  # where it was dropped (bar_x, bar_x_landscape and the side's height)
)

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
COLOR_KEYS = (
    "label_color",
    "value_color",
    "prog_pass_color",
    "prog_again_color",
    "prog_learn_color",
    "prog_new_color",
    "prog_track_color",
    "prog_solid_color",
)

HOME_BUTTONS = {
    "dashboard": "Dashboard",
    "newsession": "Reset session",
    "days": "Daily charts",
    "accuracy": "Model accuracy",
    "settings": "Settings",
}
HOME_POSITIONS = ("below", "bottom-right", "bottom-left", "top-right")

with open(os.path.join(HERE, "config.json"), encoding="utf-8") as _f:
    DEFAULTS = json.load(_f)

_LIMITS = {
    "bar_font_size": (9, 28),
    "bar_opacity": (20, 100),
    "idle_new_session_minutes": (0, 1440),
    "column_vertical": (5, 95),
    "column_vertical_landscape": (5, 95),
    "bar_x": (0, 100),
    "bar_x_landscape": (0, 100),
    "bar_away_y": (5, 100),  # (100: as far down as the arrow goes)
    "daily_goal_minutes": (0, 1440),
    "break_reminder_minutes": (0, 600),
}
# (the values it can have, what counts for any other)
_CHOICES = {
    "bar_region": (REGIONS, DEFAULTS["bar_region"]),
    "bar_region_landscape": (REGIONS, ""),  # landscape has its own place once one was dropped there
    "bar_away": (("left", "right"), ""),
    "prog_style": (("answers", "solid"), DEFAULTS["prog_style"]),
    "home_button_style": (("icons", "labels"), DEFAULTS["home_button_style"]),
    "home_button_position": (HOME_POSITIONS, DEFAULTS["home_button_position"]),
}

_cache: dict | None = None  # what get() worked out last, until save()


def get() -> dict:
    """All settings, each with a value the add-on can use."""
    global _cache
    if _cache is None:
        conf = dict(DEFAULTS)
        try:
            conf.update(_saved())
        except Exception as e:
            log("the settings could not be read:", e)
        _cache = _checked(conf)
    return {k: list(v) if isinstance(v, list) else v for k, v in _cache.items()}


def save(conf: dict) -> None:
    global _cache
    _cache = None
    _manager().writeConfig(__name__, {k: conf.get(k, v) for k, v in DEFAULTS.items()})


def change(**settings) -> None:
    save({**get(), **settings})


def _manager():
    from aqt import mw

    return mw.addonManager


def _saved() -> dict:
    """The saved settings, those of earlier versions as today's. Keys that are gone are left out."""
    manager = _manager()
    saved = manager.getConfig(__name__) or {}
    conf = {k: v for k, v in saved.items() if k in DEFAULTS}
    if "bar_region" not in saved and saved.get("bar_position") == "top":
        conf["bar_region"] = "top-right"
    # The stack's height was one number for both ways of holding the screen: until a landscape height has been
    # saved, it is the height already chosen. getConfig() fills in the defaults, so this looks at what the
    # add-on's own saved settings hold.
    try:
        own = manager.addonMeta(manager.addonFromModule(__name__)).get("config") or {}
    except Exception:
        own = saved
    if "column_vertical_landscape" not in own:
        conf["column_vertical_landscape"] = conf.get("column_vertical", DEFAULTS["column_vertical"])
    return conf


def _checked(conf: dict) -> dict:
    conf["bar_fields"] = [f for f in conf["bar_fields"] or [] if f in FIELDS]
    items = conf["home_button_items"]
    if not isinstance(items, list):
        items = DEFAULTS["home_button_items"]
    conf["home_button_items"] = [k for k in items if k in HOME_BUTTONS]
    for key, (known, otherwise) in _CHOICES.items():
        if conf[key] not in known:
            conf[key] = otherwise
    for key in COLOR_KEYS:
        if not (isinstance(conf[key], str) and _HEX.match(conf[key])):
            conf[key] = ""
    for key, (lowest, highest) in _LIMITS.items():
        try:
            conf[key] = min(highest, max(lowest, int(conf[key])))
        except (TypeError, ValueError):
            conf[key] = DEFAULTS[key]
    return conf
