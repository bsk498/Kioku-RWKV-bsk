"""Sync when Kioku leaves the screen and when it comes back (`auto_sync`, on; Phone › Start and Sync; iOS).

Anki syncs by itself as a profile opens and closes. On a phone Kioku is almost never closed: it goes to the background
and comes back, and reviews would reach AnkiWeb, and other devices' reviews the phone, only when Sync is tapped. With
Anki's own "Automatically sync on profile open/close" on and an AnkiWeb login (mw.can_auto_sync(): Anki may sync without
being asked):

- Away for LEAVE_MS: if AnkiWeb lacks something, a quiet sync of the cards sends it. An ordinary one only; a full sync
  that AnkiWeb asks for is asked about when back. Kioku's background task gives it the time.
- Back after AWAY_S (or when the quiet sync brought other devices' changes, or couldn't finish): Anki's own sync, the
  one behind the Sync button, which also asks before a full sync and refreshes the screens and RWKV's state. During a
  review it waits until that ends; while Anki is busy, up to BUSY_TRIES * BUSY_MS, then for the next return.

Nothing when offline. No sync starts with Kioku in the background but the quiet one: Anki's would leave its alerts there
and its retries would wake the phone. Any sync that starts is the one when back: what was asked before it is dropped.
"""

from __future__ import annotations

import functools
import logging
import sys
from typing import Any

from ..config import on
from ..core import clock, guard
from ..core.state import watch_front

logger = logging.getLogger(__name__)

AWAY_S = 5 * 60
LEAVE_MS = 10_000  # (iOS gives a background task about 30 s)
SETTLE_MS = 700  # after coming back: the screen redraws first
BUSY_MS = 1500
BUSY_TRIES = 20
COMING_S = 60  # a sync asked for longer ago than this is no longer waited for


class State:
    """(A plain class: making a dataclass takes 0.5 ms of every start.)"""

    front: bool = True  # Kioku is the active app, by the last state iOS gave
    left: float | None = None  # when it left the screen (clock.now(): the phone's sleep counts)
    soon: Any = None  # the timer of a quiet sync that hasn't begun
    running: bool = False  # the quiet sync is
    stopped: bool = False  # ... and was stopped, as Kioku came back
    attention: bool = False  # it couldn't do everything: sync when back
    waiting: bool = False  # back during a review: sync when that ends
    queued: float | None = None  # when the sync when back was asked for, until it starts or is dropped
    attempt: int = 0  # goes up with each return and each sync: what was asked for before is dropped


_state = State()


def _mw() -> Any:
    import aqt

    return aqt.mw


@guard.safe(False)
def wanted(mw: Any) -> bool:
    return bool(mw is not None and mw.col is not None and on("auto_sync") and mw.can_auto_sync())


@guard.safe(True)
def busy(mw: Any) -> bool:
    return bool(
        _state.running or mw.progress.busy() or getattr(mw, "_background_op_count", 0) or mw.media_syncer.is_syncing()
    )


@guard.safe(True)
def online() -> bool:
    """False only when iOS says there is no connection."""
    if sys.platform != "ios":
        return True
    from ..bars import phone

    return phone.network() is not None or phone.no_network_source()


def local_changes(col: Any) -> bool:
    """Changed since the last sync, as Anki's own sync status asks it."""
    return bool(col.db.scalar("select mod > ls from col"))


@guard.safe(None)
def _hold(hold: bool) -> None:
    """Kioku's background task: more time after leaving the screen. A hold of its own, so that a sync that is still
    running keeps its time."""
    try:
        from kioku import ankiwebsync

        ankiwebsync.hold("kc-leave", hold)
    except Exception:  # (an update moved it: the task itself)
        import kioku_platform

        kioku_platform.ankiweb_sync_running(hold)


# --- leaving --------------------------------------------------------------------------------------------------------


@guard.safe(False)
def _ready(mw: Any) -> bool:
    """There is something to send, and nothing in the way of it."""
    return wanted(mw) and not busy(mw) and online() and local_changes(mw.col)


@guard.safe(None)
def left() -> None:
    """Kioku left the screen: the quiet sync, LEAVE_MS from now.

    Not at once: any sync of Anki's empties its undo history, so a glance at another app right after a wrong answer
    would leave nothing to undo, and coming back while it runs meets a collection that is held until AnkiWeb has
    answered."""
    from aqt.qt import QTimer

    if _state.left is None:
        _state.left = clock.now()
    mw = _mw()
    if _state.soon is not None or _state.running or not wanted(mw) or not online():
        return
    # busy (an answer being saved, a backup): _quiet_sync looks again. Asking the collection now would wait for the work
    if not busy(mw) and not local_changes(mw.col):
        return
    _hold(True)
    _state.soon = QTimer()
    _state.soon.setSingleShot(True)
    _state.soon.timeout.connect(_quiet_sync)
    _state.soon.start(LEAVE_MS)


def _not_yet() -> None:
    """The quiet sync that hasn't begun is called off."""
    timer, _state.soon = _state.soon, None
    if timer is not None:
        timer.stop()
        _hold(False)


def _stop_quiet() -> None:
    """Back while the quiet sync runs: stopped, as Anki's own Abort does it, so that the screen answers. What it was
    sending goes up with the next one."""
    if not _state.running or _state.stopped:
        return
    _state.stopped = True
    try:
        _mw().col.abort_sync()
    except Exception:
        _state.stopped = False  # (it ends by itself; a failure is then made up for)
        logger.exception("stopping the sync on leaving")


@guard.safe(None)
def _quiet_sync() -> None:
    from aqt.operations import QueryOp

    _state.soon = None  # (the background time asked for as Kioku left goes on)
    mw = _mw()
    auth = mw.pm.sync_auth() if not _state.front and _ready(mw) else None
    if auth is None:
        _hold(False)
        return
    attempt = _state.attempt
    done = functools.partial(_quiet_done, mw, clock.now(), attempt)
    sync = QueryOp(parent=mw, op=lambda col: col.sync_collection(auth, False), success=done)
    sync.failure(functools.partial(_quiet_failed, attempt))
    _state.running, _state.stopped = True, False
    sync.run_in_background()


def _quiet_done(mw: Any, started: float, attempt: int, out: Any) -> None:
    _state.running = False
    _hold(False)
    _keep_address(mw, out)
    if out.required != out.NO_CHANGES:
        logger.info("sync on leaving: AnkiWeb asks for a full sync; asking when back")
        _state.attention = True
    elif getattr(out, "remote_collection_changed", False):  # other devices' changes: refresh (and RWKV) when back
        _state.attention = True
        _prefs_came()
    logger.info("sync on leaving: sent in %d ms", (clock.now() - started) * 1000)
    _ended_while_back(attempt)


# (each by itself: whatever happens in these two, what the sync found is followed up)
@guard.safe(None)
def _keep_address(mw: Any, out: Any) -> None:
    mw.pm.set_host_number(out.host_number)
    if out.new_endpoint:
        mw.pm.set_current_sync_url(out.new_endpoint)


@guard.safe(None)
def _prefs_came() -> None:
    from ..settings import prefskeep

    prefskeep.changed()  # (this sync tells no hook of Anki's)


def _quiet_failed(attempt: int, error: Exception) -> None:
    _state.running = False
    _hold(False)
    if _state.stopped:
        logger.info("sync on leaving: stopped, Kioku is back")
        return
    logger.warning("sync on leaving failed: %s", error)
    _state.attention = True
    _ended_while_back(attempt)


def _ended_while_back(attempt: int) -> None:
    """The quiet sync ended with Kioku in front again. A return soon after leaving asks for nothing, so if the quiet
    sync then leaves something to do, the sync follows now, unless a later return or sync has it in hand."""
    if _state.attention and _state.front and attempt == _state.attempt:
        _queue("the sync on leaving brought changes")


# --- coming back ----------------------------------------------------------------------------------------------------


def back() -> None:
    since, _state.left = _state.left, None
    if since is None:
        return
    away = clock.now() - since
    if away >= AWAY_S or _state.attention:
        _queue(f"back after {away / 60:.0f} min")


def _queue(why: str) -> None:
    """The sync, SETTLE_MS from now, in place of one that was asked for earlier."""
    _state.attempt += 1
    _state.queued = clock.now()
    _try_in(SETTLE_MS, why, 0)


def _try_in(ms: int, why: str, tries: int) -> None:
    from aqt.qt import QTimer

    QTimer.singleShot(ms, functools.partial(_sync_now, why, tries, _state.attempt))


def coming() -> bool:
    """A sync when back is on its way. Its refresh draws the screens, so battery's catch-up refresh waits for it rather
    than drawing the deck list, and RWKV's counts, first."""
    return _state.queued is not None and clock.now() - _state.queued < COMING_S


@guard.safe(None)
def _sync_now(why: str, tries: int = 0, attempt: int | None = None) -> None:
    if attempt not in (None, _state.attempt):
        return
    queued, _state.queued = _state.queued, None
    mw = _mw()
    if not wanted(mw) or not online():
        return
    if not _state.front:
        logger.info("sync (%s): Kioku left again; when it's back", why)
        _state.attention = True
    elif busy(mw) and (_state.running or tries < BUSY_TRIES):
        # (after a while away Anki's overdue timers start just then: a media sync, a backup, the deck list's read)
        _state.queued = queued or clock.now()
        _try_in(BUSY_MS, why, tries + 1)
    elif busy(mw):
        logger.info("sync (%s): Anki stayed busy; when Kioku is next back", why)
        _state.attention = True
    elif mw.state == "review":
        _state.waiting = True
    else:
        logger.info("sync: %s", why)
        _sync_started()
        mw._sync_collection_and_media(mw._refresh_after_sync)


def _sync_started() -> None:
    """Any sync of Anki's own (Sync, pull to sync, this module's)."""
    _state.attempt += 1
    _state.queued = None
    _state.attention = _state.waiting = False


def _state_changed(new: str, old: str) -> None:
    if _state.waiting and old == "review" and new != "review":
        _queue("after the review")


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    _state.front = state == Qt.ApplicationState.ApplicationActive
    if _state.front:
        _not_yet()
        _stop_quiet()
        back()
    elif state == Qt.ApplicationState.ApplicationSuspended:
        left()  # in the background: iOS suspends Kioku in about 5 s unless a task holds it
    elif _state.left is None:
        _state.left = clock.now()


def install() -> None:
    from aqt import gui_hooks

    if sys.platform != "ios" and not getattr(sys, "_kc_autosync_test", False):
        return  # (Android has Kioku's own switchsync; a desktop, Anki's sync on open and close)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
    gui_hooks.state_did_change.append(_state_changed)
    if hasattr(gui_hooks, "sync_will_start"):  # (without it a sync tapped while one waits can be followed by it)
        gui_hooks.sync_will_start.append(_sync_started)
