"""What VoiceOver says and the screen shows without words (`voiceover`).

A deck's row is one sentence ("Cardiology, 12 new, 3 learning, 148 due"), the answer buttons have their names also when
those are hidden ("Good, 4 days"), a deck's ⋯ is its options. Browse says how many cards are chosen. The rows of
Settings name their switches whatever this is set to.

It costs nothing while VoiceOver is off: iOS says whether it is on, and only then do the pages get the few lines that
keep the names up to date (web/ui/decknames.js, answernames.js).
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import assets, pages

logger = logging.getLogger(__name__)


def reading() -> bool:
    """VoiceOver is on, and so is the switch."""
    if sys.platform != "ios" or not on("voiceover"):
        return False
    try:
        import ctypes

        asked = ctypes.CDLL(None).UIAccessibilityIsVoiceOverRunning
        asked.restype = ctypes.c_bool
        return bool(asked())
    except Exception:
        logger.info("VoiceOver's state unavailable", exc_info=True)
        return False


def say(text: str) -> None:
    """Said once by VoiceOver: what has changed elsewhere on the screen than where the finger was."""
    if not reading():
        return
    try:
        import ctypes

        from rubicon.objc import ns_from_py

        uikit = ctypes.CDLL(None)
        post = uikit.UIAccessibilityPostNotification
        post.restype, post.argtypes = None, [ctypes.c_uint32, ctypes.c_void_p]
        post(ctypes.c_uint32.in_dll(uikit, "UIAccessibilityAnnouncementNotification"), ns_from_py(text).ptr)
    except Exception:
        logger.info("VoiceOver wasn't told", exc_info=True)


def _deck_list(content: Any, _context: Any) -> None:
    if reading():
        content.body += assets.script("ui/decknames.js")


def _answer_buttons(content: Any, _context: Any) -> None:
    if reading():
        from ..review import undotoast

        names = {str(ease): word for ease, word in undotoast.words().items() if isinstance(ease, int)}
        content.body += assets.script("ui/answernames.js", NAMES=names)


def install() -> None:
    pages.dress(_deck_list, "DeckBrowser")
    pages.dress(_answer_buttons, "ReviewerBottomBar")
