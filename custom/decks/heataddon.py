"""Review Heatmap, the add-on whose place the heat map took (heatmap.py).

Its settings are taken over once, unless something was chosen here first. While the app's own is shown on either screen
the add-on isn't loaded as Kioku starts, so there aren't two, and its row in Add-ons says that it can go. With both
switched off, or All Changes, it loads as anywhere, from the next start on.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import DEFAULTS, on, save, value
from ..core import guard, patch
from ..core.start import after_backend

logger = logging.getLogger(__name__)

NAMES = ("1771074083", "review_heatmap")  # AnkiWeb's, and the one from a file
COLOURS = {"lime": "green", "olive": "green", "ice": "blue", "magenta": "pink", "flame": "orange"}

KEYS = ("heat_color", "heat_span", "heat_left_out", "heat_list", "heat_deck", "heat_figures")


def replaced(name: str) -> bool:
    return name in NAMES and (on("heat_list") or on("heat_deck"))


def still_here() -> bool:
    """It was loaded as Kioku started, and stays until the next start."""
    return any(name in sys.modules for name in NAMES)


def taken_over(theirs: Any, profiles: Any) -> dict[str, Any]:
    """The add-on's settings as the kit's. It has one part in the collection, one in the profile."""
    theirs = theirs if isinstance(theirs, dict) else {}
    profiles = profiles if isinstance(profiles, dict) else {}
    shown = profiles.get("display") or {}
    got: dict[str, Any] = {
        "heat_color": COLOURS.get(theirs.get("colors")),
        "heat_span": {"year": "year", "months": "half"}.get(theirs.get("mode")),
        "heat_left_out": [int(did) for did in theirs.get("limdecks") or []] or None,
        "heat_list": shown.get("deckbrowser"),
        "heat_deck": shown.get("overview"),
        "heat_figures": profiles.get("statsvis"),
    }
    return {key: new for key, new in got.items() if new is not None}


@guard.safe(None)
def _take_over(col: Any) -> None:
    import aqt

    if value("heat_from_addon") or any(value(key) != DEFAULTS[key] for key in KEYS):
        return
    got = taken_over(col.get_config("heatmap"), aqt.mw.pm.profile.get("heatmap"))
    if got:  # (else they may come yet, with a new phone's first sync)
        save({**got, "heat_from_addon": True})
        logger.info("heat map: Review Heatmap's settings taken over: %s", ", ".join(sorted(got)))


def _patch() -> None:
    from aqt.addons import AddonManager

    @patch.around(AddonManager, "loadAddons")
    def load(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        """(Anki asks for all of them, and imports those that are on)"""
        every = self.all_addon_meta

        def but_that() -> Any:
            return (addon for addon in every() if not replaced(addon.dir_name))

        self.all_addon_meta = but_that
        try:
            return plain(self, *args, **kwargs)
        finally:
            del self.all_addon_meta


def install() -> None:
    from aqt import gui_hooks

    after_backend("Review Heatmap's place", _patch)
    gui_hooks.collection_did_load.append(_take_over)
