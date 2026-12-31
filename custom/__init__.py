"""The phone kit for Kioku, the iOS app that runs Anki with RWKV.

Kioku runs it from two lines in kioku/__main__.py, `custom.before_anki()` and, right after its own patches,
`custom.apply()`. patch_ipa.py puts this package and those lines into a Kioku IPA and checks that every place patched
here still exists. Nothing in Kioku or Anki is edited: a feature adds hooks or wraps one function, and does what Anki
does when it is off or can't find its place.

    config      settings: defaults, what is stored, on(feature)
    api         what an add-on may ask of the kit
    core        starting, the guard, checks after an update, and what everything else stands on
    system      the app itself: speed, battery, sync, audio, files, add-ons that come with it
    review      a card on the screen: the answer bar, the wait between cards, the card's look
    decks       the deck list and a deck's page
    bars        the top bar, its status and colours, and how the screen moves
    input       fingers, scrolling, the edge swipe, game controllers
    ui          the iOS look: lists, title bars, menus, short messages, text size
    windows     Anki's own windows, alerts and add-ons' settings in that look
    browse      Browse and the editor
    settings    Preferences
    usage       Live Usage, profiling, the pace of a review
    rwkv        what Kioku shows of RWKV and of Remaining Time (never how RWKV works)
    web         the style and script the pages get

docs/ARCHITECTURE.md says how these fit together, how to add a feature and how to take in a new Kioku.
"""

from __future__ import annotations

import logging

from . import config as config  # (kioku.custom.config is there as soon as the package is)

VERSION = "2026.12.31-138"


def before_anki(documents: str) -> None:
    """Kioku's very first step, before anything of Anki or protobuf is imported."""
    from .core import start

    start.before_anki(documents)


def apply() -> None:
    """After Kioku's own patches."""
    from .core import start

    logging.getLogger(__name__).info("kioku.custom %s", VERSION)
    start.apply()
