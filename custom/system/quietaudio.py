"""Kioku leaves the phone's audio alone (`card_audio`, off; Phone › Cards › Card Audio).

Kioku's card sound player asks iOS for the "playback" audio session as it is made, and turns it on, at every start; iOS
then stops whatever else is playing, for a player that has nothing to play. Here nothing touches the session at the
start. With Card Audio on it is turned on as a card's sound (or speech) starts, in a way that lets other audio go on,
quieter, under it, and turned off REST_MS after the last one, which brings the other audio back to its volume.

Card Audio off:
- the sound and speech players aren't made, and AVFoundation isn't loaded: less to do at the start;
- nothing plays: not by itself, not from a replay, not from a page's own <audio> or <video>;
- the play buttons on cards and the ⋯ menu's Audio rows are gone. The notes keep their sounds.
On again: at once, no restart.
"""

from __future__ import annotations

import functools
import logging
import sys
from collections.abc import Callable
from operator import attrgetter
from typing import Any

from ..config import on
from ..core import assets, guard, pages, patch
from ..core.start import after_backend
from ..core.state import reviewing
from . import recover, soundend

logger = logging.getLogger(__name__)

MIX_QUIETER = 2  # AVAudioSessionCategoryOptionDuckOthers (mixes with the others, lowering them)
TELL_OTHERS = 1  # AVAudioSessionSetActiveOptionNotifyOthersOnDeactivation
REST_MS = 500

_make: Callable[[], None] | None = None  # makes Anki's players, asked for at the start and not done yet
_playing = False  # the audio session is on


def off() -> bool:
    """No audio from Kioku (the kit's main switch off: Kioku's own way)."""
    return on("enabled") and not on("card_audio")


# --- the audio session ----------------------------------------------------------------------------------------------


def _session() -> Any:
    from kioku_platform.webview import prop
    from rubicon.objc import ObjCClass

    return prop(ObjCClass("AVAudioSession"), "sharedInstance")


def _patch_session() -> None:
    """The player doesn't take the phone's audio as it is made."""
    import kioku_platform.audio as audio

    @patch.around(audio, "_activate_session")
    def activate(plain: Any) -> None:
        if not on("enabled"):
            plain()


@guard.safe(None)
def _will_play(_tag: Any) -> None:
    global _playing
    if sys.platform != "ios" or not on("enabled") or _make is not None:
        return
    from rubicon.objc import at

    session = _session()
    # (heard with the ring switch on silent, as Kioku's own is)
    session.setCategory_withOptions_error_(at("AVAudioSessionCategoryPlayback"), MIX_QUIETER, None)
    session.setActive_error_(True, None)
    _playing = True


def _did_end(_player: Any) -> None:
    from aqt.qt import QTimer

    if _playing:
        QTimer.singleShot(REST_MS, _rest)


@guard.safe(None)
def _rest() -> None:
    global _playing
    import aqt.sound

    if _playing and aqt.sound.av_player.current_player is None:
        _playing = False
        _session().setActive_withOptions_error_(False, TELL_OTHERS, None)


# --- the players ----------------------------------------------------------------------------------------------------


def _make_players() -> None:
    global _make
    if _make is None:
        return
    try:
        if sys.platform == "ios":
            _patch_session()
        soundend.patch_player()
    except Exception:
        logger.exception("card audio: Kioku's player")
    make, _make = _make, None
    make()


def _patch() -> None:
    import aqt.sound
    from anki.sound import strip_av_refs
    from aqt import gui_hooks

    player = aqt.sound.AVPlayer
    # (all of them or none: else a sound would play without the session, or a card show buttons that do nothing)
    attrgetter("setup_audio", "cleanup_audio", "av_refs_to_play_icons")(aqt.sound)
    attrgetter("play_tags", "append_tags", "insert_file")(player)

    @patch.around(aqt.sound, "setup_audio")
    def setup_audio(plain: Any, *args: Any) -> None:
        global _make
        _make = functools.partial(plain, *args)
        if off():
            logger.info("card audio off: no players made")
        else:
            _make_players()

    @patch.around(aqt.sound, "cleanup_audio")
    def cleanup_audio(plain: Any) -> None:
        global _make
        _make = None
        plain()

    @patch.around(aqt.sound, "av_refs_to_play_icons")
    def play_buttons(plain: Any, text: str) -> str:
        return strip_av_refs(text) if off() else plain(text)

    @patch.around(player, "play_tags")
    def play_tags(plain: Any, self: Any, tags: Any) -> None:
        if off():
            self.stop_and_clear_queue()
        else:
            plain(self, tags)

    for name in ("append_tags", "insert_file"):

        @patch.around(player, name)
        def add(plain: Any, self: Any, sound: Any) -> None:
            if not off():
                plain(self, sound)

    gui_hooks.av_player_will_play.append(_will_play)
    gui_hooks.av_player_did_end_playing.append(_did_end)


def _silence(web_content: Any, _reviewer: Any) -> None:
    if off():
        web_content.head += assets.script("system/quietaudio.js")


@guard.safe(None)
def apply() -> None:
    """The switch flipped."""
    import aqt
    import aqt.sound

    if off():
        aqt.sound.av_player.stop_and_clear_queue()
    else:
        _make_players()
    if not reviewing():
        return
    # the page with or without its own sounds, and the card with or without its buttons
    reviewer = aqt.mw.reviewer
    if reviewer.card is None or reviewer.state not in ("question", "answer"):
        reviewer._reps = None  # between cards: Reviewer.nextCard makes both pages afresh
        return
    reviewer._initWeb()
    reviewer.card.load()
    recover.draw_side(reviewer)


def install() -> None:
    pages.dress(_silence, "Reviewer")
    after_backend("card audio", _patch)
