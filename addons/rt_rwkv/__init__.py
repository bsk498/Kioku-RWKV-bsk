"""Remaining Time (rt_rwkv): how long is left of today's cards, for the RWKV fork of Anki and for Anki itself.

- On the card: a bar with the time left, the ETA, pace, retention, RWKV's R and more, and a progress strip.
- The estimate: a time model of each answer, trained daily on your review log, with RWKV's R of every review card
  still in the queue (estimate.py).
- Tools → Remaining Time: a dashboard (session, days, hours, speed, accuracy, RWKV) and the settings.
- The overview says about how long the deck will take, and the deck list has buttons for the dashboard.

This file is what others see of it: the running add-on, and the names other code calls. hooks.py starts it.
"""

from __future__ import annotations

from .hooks import Addon

try:
    from aqt import mw
except ImportError:  # imported outside Anki
    mw = None

addon: Addon | None = None
if mw is not None:
    addon = Addon(mw)
    addon.install()

# Another settings screen that has these settings too (Kioku's Preferences on a phone) sets this: a function that opens
# them there and returns True. Settings… then goes there.
settings_opener = None


def settings_pages(*_args) -> None:
    """Opens the settings. (Kioku's kit knows the add-on by this name.)"""
    if addon:
        addon.open_settings()


# --- for other add-ons, and the original Remaining Time where it was changed to use this one's model ---


def estimate() -> dict | None:
    return addon.est.snapshot() if addon else None


def estimate_cached(max_age: float = 1.5) -> dict | None:
    return addon.est.snapshot(max_age) if addon else None


def model():
    return addon.est.trainer.model if addon else None


def load_model():
    return addon.est.trainer.load() if addon else None


def retrain(force: bool = False, on_done=None) -> None:
    if addon:
        addon.est.trainer.retrain(force=force, on_done=on_done)
