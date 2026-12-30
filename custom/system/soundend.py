"""A card's sound: its end is noticed near the end (`sound_end_check`, on; Phone › General › Sound).

Kioku plays card audio with AVFoundation and finds out that a sound has ended by asking the player every 100 ms: 40
wake-ups for a 4-second sound, and Anki's next one (the answer's audio after the question's) starts up to 100 ms late.

Here each check sets the next one for when the sound should end, from its length, position and speed, with Qt's precise
timer: about 5 checks for a 4-second sound, and the next one starts within about 20 ms of the end. Pausing, seeking and
stopping are Kioku's; after a seek the next check is worked out again. Sounds that Kioku plays through a web page
(formats AVFoundation can't open) report their end themselves. Off: every 100 ms.
"""

from __future__ import annotations

import importlib.util
import logging
from operator import attrgetter
from typing import Any

from ..config import on
from ..core import patch
from ..core.start import after_backend

logger = logging.getLogger(__name__)

KEY = "sound_end_check"
KIOKU_MS = 100  # Kioku's interval
MIN_MS = 20
MAX_MS = 1000
SLACK_MS = 10  # past the computed end: the player has stopped by then


def next_ms(duration: float, position: float, rate: float) -> int:
    """Milliseconds until the sound should have ended."""
    if not rate or rate < 0.25:
        rate = 1.0
    left = max(0.0, duration - position) / rate * 1000 + SLACK_MS
    return int(min(MAX_MS, max(MIN_MS, left)))


def _retime(player: Any, prop: Any) -> None:
    """The end check's next interval, for the sound playing now."""
    from aqt.qt import Qt

    timer = getattr(player, "_timer", None)
    if timer is None:
        return
    if not on(KEY):
        if timer.interval() != KIOKU_MS:
            timer.setInterval(KIOKU_MS)
        return
    native = getattr(player, "_player", None)
    if native is None or not timer.isActive():
        return
    try:
        ms = next_ms(float(prop(native, "duration")), float(prop(native, "currentTime")), float(prop(native, "rate")))
    except Exception:
        ms = KIOKU_MS
    if timer.timerType() != Qt.TimerType.PreciseTimer:
        timer.setTimerType(Qt.TimerType.PreciseTimer)
    timer.setInterval(ms)  # restarts it from now


def patch_class(cls: Any, prop: Any) -> None:
    """Kioku's player on AVFoundation (kioku_platform.audio); prop reads a property of an iOS object."""
    # (all of them or none: a check set for a second ahead has to be the one that sets the next)
    attrgetter("play", "toggle_pause", "seek_relative", "_poll")(cls)
    for name in ("play", "toggle_pause", "seek_relative"):

        @patch.around(cls, name)
        def then_retime(plain: Any, self: Any, *args: Any) -> None:
            plain(self, *args)
            _retime(self, prop)

    @patch.around(cls, "_poll")
    def poll(plain: Any, self: Any) -> None:
        playing = getattr(self, "_player", None)
        plain(self)
        # (a sound that ended may have started the next, whose play() has set its check)
        if getattr(self, "_player", None) is playing:
            _retime(self, prop)


def patch_player() -> None:
    """Before the first sound: at the start, or as Card Audio comes on (quietaudio.py)."""
    if importlib.util.find_spec("rubicon") is None:
        return  # (not iOS)
    import kioku_platform.audio as audio

    patch_class(audio.AVFoundationPlayer, audio.prop)
    logger.info("sound end check: near the end (%s)", "on" if on(KEY) else "off")


def _patch() -> None:
    from . import quietaudio

    if not quietaudio.off():
        patch_player()


def install() -> None:
    # kioku_platform.audio imports aqt.sound: once Anki is up, like Kioku itself
    after_backend("soundend", _patch)
