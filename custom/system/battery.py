"""Less work of Anki's that nobody sees, and so fewer wake-ups and less heat (`battery`, on; no row).

- Periodic backups: Anki asks every 5 minutes, and with changes reads the whole collection into memory and compresses
  it. They wait during a review and come at most every `backup_hours`. The one when a profile closes, and Create Backup
  in the menu, are as Anki has them.
- The deck list's and overview's 10-minute refresh (the deck tree read and drawn again, add-ons' reads, RWKV's counts)
  isn't made while Kioku is away, where nothing shows it: once it is back, one, unless a sync draws the screen anyway.
- A page isn't dimmed behind Anki's own progress window, which goes by itself: a sync quicker than the half second that
  window stays made the screen flicker.

logfile.py and webserver.py go with the same setting.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on, value
from ..core import clock, guard
from ..core.patch import around
from ..core.start import run
from ..core.state import in_front, watch_front
from . import autosync

logger = logging.getLogger(__name__)


# --- backups --------------------------------------------------------------------------------------------------------

LOOK_AGAIN = 30 * 60  # s after a look that made no backup


class Backups:
    """When the open profile's collection was last backed up, and last looked at for one (clock.now(); 0: not yet).

    The hours count from a backup that was made: a look makes none if nothing changed or Anki's own minimum isn't
    over."""

    made = looked = 0.0
    held = False  # a look fell into a review: made once that is over

    def due(self) -> bool:
        now, hours = clock.now(), max(1, int(value("backup_hours") or 3))
        if self.made and now - self.made < hours * 3600 or self.looked and now - self.looked < LOOK_AGAIN:
            return False
        self.looked = now
        return True


_backups = Backups()


def _patch_backups() -> None:
    from anki.collection import Collection
    from aqt.main import AnkiQt

    @around(AnkiQt, "on_periodic_backup_timer")
    def every_five_minutes(plain: Any, self: Any) -> None:
        if on("battery"):
            _backups.held = self.state == "review"
            if _backups.held or not _backups.due():
                return
        plain(self)

    @around(Collection, "create_backup")
    def create(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        created = plain(self, *args, **kwargs)
        if created:
            _backups.made = clock.now()
        return created


def _review_over(_new: str, old: str) -> None:
    import aqt

    if old == "review" and _backups.held:
        aqt.mw.progress.single_shot(CATCH_UP_MS, aqt.mw.on_periodic_backup_timer)


def _profile_opened() -> None:
    global _backups
    _backups = Backups()


# --- the 10-minute refresh ------------------------------------------------------------------------------------------

CATCH_UP_MS = 1500  # after coming back: autosync's sync (700 ms) starts first, and redraws


class Refreshes:
    held = 0  # while Kioku was away
    syncs = 0  # started so far


_refreshes = Refreshes()


def _patch_refresh() -> None:
    from aqt.main import AnkiQt

    @around(AnkiQt, "onRefreshTimer")
    def refresh(plain: Any, self: Any) -> None:
        if on("battery") and not in_front():
            _refreshes.held += 1
            return
        plain(self)


def _sync_started() -> None:
    _refreshes.syncs += 1


def _catch_up() -> None:
    """Back in front: one refresh for those held while away."""
    import aqt

    mw = aqt.mw
    if not _refreshes.held or mw is None:
        return
    held, syncs = _refreshes.held, _refreshes.syncs
    _refreshes.held = 0

    def later() -> None:
        if _refreshes.syncs != syncs or mw.col is None:
            return  # a sync's refresh draws the screen again
        if autosync.coming():  # (it waits for a busy Anki: its refresh would draw everything a second time)
            mw.progress.single_shot(CATCH_UP_MS, later, False)
            return
        logger.info("deck list refresh: %d held while Kioku was away; one now", held)
        mw.onRefreshTimer()

    mw.progress.single_shot(CATCH_UP_MS, later, False)


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive:
        _catch_up()


# --- dimming --------------------------------------------------------------------------------------------------------


@guard.safe(False)
def _progress_in_front(mw: Any) -> bool:
    from aqt.qt import QWidget

    win = mw.progress._win
    return isinstance(win, QWidget) and win.isVisible() and win.parentWidget() is mw


def _patch_dimming() -> None:
    """Anki dims the page when something changed while another window is in front, until that closes."""
    from aqt.main import AnkiQt

    @around(AnkiQt, "fade_out_webview")
    def dim(plain: Any, self: Any) -> None:
        if not (on("battery") and _progress_in_front(self)):
            plain(self)


def install() -> None:
    """Each part does without the others: a refresh held while away is always made up for."""
    from aqt import gui_hooks

    run("battery (backups)", _patch_backups)
    run("battery (the 10-minute refresh)", _patch_refresh)
    run("battery (dimming)", _patch_dimming)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
    gui_hooks.profile_did_open.append(_profile_opened)
    gui_hooks.state_did_change.append(_review_over)
    gui_hooks.sync_will_start.append(_sync_started)
