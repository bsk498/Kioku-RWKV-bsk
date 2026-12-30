"""No full screen: the kit's bars leave the card its room, and reviews hide them by themselves if asked (Cards and
Review › Hide in Reviews).

Anki's row for it leaves ☰ › View and Browse's own View, with its shortcut. Kioku also adds a script to every page, for
the swipe that leaves full screen: that goes too. A window that was in full screen as Kioku last ended comes back out of
it, or there would be no way out. All Changes off gives Kioku's own back.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import guard

logger = logging.getLogger(__name__)

_swipe: list[bool] = []  # whether Kioku itself wants its swipe (not on an iPad)


@guard.safe(None)
def apply() -> None:
    import aqt

    gone = on("enabled")
    if not _row(aqt.mw, gone):
        return
    _row(aqt.dialogs._dialogs["Browser"][1], gone)
    own = sys.modules.get("kioku.fullscreen")
    if hasattr(own, "SWIPE"):
        if not _swipe:
            _swipe.append(bool(own.SWIPE))
        own.SWIPE = _swipe[0] and not gone
    if gone:
        _leave(aqt.mw)


def _row(window: Any, gone: bool) -> bool:
    """A window's row for it, away or back. False: it has none."""
    action = getattr(getattr(window, "form", None), "actionFullScreen", None)
    if action is None:
        return False
    action.setVisible(not gone)
    action.setEnabled(not gone)
    return True


@guard.safe(None)
def _browse(browser: Any) -> None:
    if on("enabled"):
        _row(browser, True)


def _leave(mw: Any) -> None:
    from aqt.qt import Qt

    full = Qt.WindowState.WindowFullScreen
    if not (mw.fullscreen or mw.windowState() & full):
        return
    logger.info("the main window was in full screen: out of it")
    mw.fullscreen = False
    mw.setWindowState(mw.windowState() & ~full)
    mw.show_menubar()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.browser_menus_did_init.append(_browse)
    gui_hooks.main_window_did_init.append(apply)
    gui_hooks.profile_did_open.append(apply)  # (Anki has put its window where it was)
