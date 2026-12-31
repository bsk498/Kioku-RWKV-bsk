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
- That sync puts a window over everything. So unless it is known that there is something to sync, that is asked first
  (syncask.py), and with nothing new nothing is seen. The question goes out at once, before a tap can change anything
  here, but not while Anki's engine would answer from memory: the quiet sync was MEMORY_S ago then, and what is changed
  here in the meantime goes with the next one, which fetches too.
- No answer, or no connection: again for as long as a busy Anki is waited for, then at the next return, and no warning,
  since nobody asked for a sync. If something is changed here before there is an answer, Anki's engine no longer asks
  AnkiWeb what it has. The sync then comes as soon as AnkiWeb answers at all: the cards that are studied now may have
  been done on another device.
- A review opened since Kioku is in front, by someone who couldn't know yet: if AnkiWeb then has something and nothing
  is answered yet, the sync doesn't wait for its end. Its cards may be done already on another device.

No sync starts with Kioku in the background but the quiet one: Anki's would leave its alerts there and its retries would
wake the phone. Any sync that starts is the one when back: what was asked before it is dropped.
"""

from __future__ import annotations

import functools
import logging
import sys
from typing import Any

from ..config import on
from ..core import clock, guard, patch
from ..core.start import run
from ..core.state import watch_front
from . import syncask
from .syncask import local_changes

logger = logging.getLogger(__name__)

AWAY_S = 5 * 60
LEAVE_MS = 10_000  # (iOS gives a background task about 30 s)
SETTLE_MS = 700  # from coming back to the sync's window: the screen redraws first
BUSY_MS = 1500
BUSY_TRIES = 20
AGAIN_MS = 5000  # after a question that had no answer
OFFLINE_MS = 1000  # ... or wasn't sent: iOS says that there is no connection, as for a moment when the phone wakes up
COMING_S = 60  # a sync asked for longer ago than this is no longer waited for
MEMORY_S = 302  # Anki's engine answers from memory whether there is anything to sync: for 300 s, and a little


class State:
    """(A plain class: making a dataclass takes 0.5 ms of every start.)"""

    front: bool = True  # Kioku is the active app, by the last state iOS gave
    left: float | None = None  # when it left the screen (clock.now(): the phone's sleep counts)
    soon: Any = None  # the timer of a quiet sync that hasn't begun
    running: bool = False  # the quiet sync is
    stopped: bool = False  # ... and was stopped, as Kioku came back
    attention: bool = False  # it couldn't do everything: sync when back
    known: bool = False  # there is something to sync, or came down and isn't shown yet: no need to ask
    there: bool = False  # ... and it is AnkiWeb that has something, or may have
    looked: bool = False  # AnkiWeb answered lately, nothing changed here: what is since goes with the sync on leaving
    missed: bool = False  # AnkiWeb didn't answer, and nothing is known to be new: no sync before it does
    tried: tuple[str, bool] | None = None  # one that began after that is running: what it is for, and its `start`
    lost: tuple[str, bool] | None = None  # ... and there was no connection again
    heard: float = -MEMORY_S  # when AnkiWeb last answered: a sync, or whether there is one
    start: bool = False  # the sync that is due is the start's (startsync.py): not this setting's to hold back
    waiting: bool = False  # back during a review: sync when that ends
    untouched: bool = False  # a review opened since Kioku is in front, and no card of it has been answered
    deck: int = 0  # the one of a review that a sync has begun over
    queued: float | None = None  # when the sync when back was asked for, until it starts or is dropped
    since: float = 0.0  # when it was first asked for, on this return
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


def in_front() -> bool:
    return _state.front


def heard() -> None:
    """AnkiWeb has answered: Anki's engine doesn't ask it again for MEMORY_S."""
    _state.heard, _state.missed = clock.now(), False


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
    heard()
    _hold(False)
    _keep_address(mw, out)
    if out.required != out.NO_CHANGES:
        logger.info("sync on leaving: AnkiWeb asks for a full sync; asking when back")
        _state.attention = _state.known = True
    elif getattr(out, "remote_collection_changed", False):  # other devices' changes: refresh (and RWKV) when back
        _state.attention = _state.known = True
        _prefs_came()
    else:
        syncask.show(mw, out)  # (what waited to be sent is there)
        _state.attention = _state.attention and _state.known  # (a whole sync: a question left open has its answer)
    if getattr(out, "server_message", ""):
        _state.known = True  # (Anki's own sync gets it again and shows it: at the next return after a while)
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
    _state.attention, _state.looked = True, False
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
    if away >= AWAY_S or not wanted(_mw()):  # (not wanted: no quiet sync, so the start's has to send it)
        _state.looked = False
    if away >= AWAY_S or _state.attention:
        _queue(f"back after {away / 60:.0f} min")


def take_over(why: str, known: bool, there: bool) -> None:
    """The start's sync, which had to wait or had no answer (startsync.py): it is due as one when back is.
    known: there is something to sync; there: AnkiWeb said so."""
    _state.start, _state.missed = True, not known
    _state.known, _state.there = _state.known or known, there
    _queue(why, None if known else _pause())


def _queue(why: str, ms: int | None = None) -> None:
    """The sync, or first its question, in place of one that was asked for earlier."""
    _state.attempt += 1
    _state.queued = _state.since = clock.now()
    if ms is None and not _state.known:
        _sync_now(why, 0, _state.attempt)  # (not a moment later: Anki's overdue timers would keep it waiting)
    else:
        _try_in(SETTLE_MS if ms is None else ms, why, 0)


def _try_in(ms: int, why: str, tries: int) -> None:
    from aqt.qt import QTimer

    QTimer.singleShot(ms, functools.partial(_sync_now, why, tries, _state.attempt))


def coming() -> bool:
    """A sync when back is on its way. Its refresh draws the screens, so battery's catch-up refresh waits for it rather
    than drawing the deck list, and RWKV's counts, first."""
    return _state.queued is not None and clock.now() - _state.queued < COMING_S


@guard.safe(False)
def _due(mw: Any) -> bool:
    return wanted(mw) or bool(_state.start and mw is not None and mw.col is not None and mw.can_auto_sync())


@guard.safe(None)
def _sync_now(why: str, tries: int = 0, attempt: int | None = None) -> None:
    if attempt not in (None, _state.attempt):
        return
    queued, _state.queued = _state.queued, None
    mw = _mw()
    if not _due(mw):
        return
    held = busy(mw) or (_state.known and mw.state == "review" and _untouched(mw) and _settling(mw.reviewer))
    if not _state.front:
        logger.info("sync (%s): Kioku left again; when it's back", why)
        _state.attention = True
    elif held and (_state.running or tries < BUSY_TRIES):
        # (after a while away Anki's overdue timers start just then: a media sync, a backup, the deck list's read)
        _state.queued = queued or clock.now()
        _try_in(BUSY_MS, why, tries + 1)
    elif held:
        logger.info("sync (%s): Anki stayed busy; when Kioku is next back", why)
        _state.attention = True
    elif mw.state == "review" and not (_untouched(mw) and (_state.there or not _state.known)):
        _state.waiting = True
    elif not _state.known:
        _ask(mw, why, queued)
    elif not online():
        _no_answer(why)
    else:
        logger.info("sync: %s", why)
        tried = (why, _state.start) if _state.missed else None
        _sync_started()
        if mw.state == "review":
            _over_review(mw)
        else:
            mw._sync_collection_and_media(mw._refresh_after_sync)
        _state.tried = tried  # (not before: Anki's own word that a sync starts comes in between)


def _ask(mw: Any, why: str, queued: float | None) -> None:
    """Whether there is anything to sync."""
    changed = local_changes(mw.col)
    memory = MEMORY_S - (clock.now() - _state.heard)
    if changed and _state.looked:
        logger.info("sync (%s): changed here since; with the one on leaving", why)
        _state.attention = not wanted(mw)  # (there is none on leaving: the start's at the next return)
    elif not online():
        _no_answer(why)
    elif changed and not _state.missed:
        _something(why)
    elif memory > 0 and not changed:
        _state.looked = True
        _try_in(int(memory * 1000), why, 0)
    else:
        _state.queued = queued or clock.now()  # (on its way until the answer is there)
        syncask.ask(mw, functools.partial(_answered, mw, why, _state.attempt), reach=True)


def _answered(mw: Any, why: str, attempt: int, answer: str, status: Any) -> None:
    if attempt != _state.attempt:
        return  # a later return, or a sync, has it in hand
    _state.queued = None
    if status is not None:
        heard()
    if answer in (syncask.SOMETHING, syncask.REACHED):
        _state.there = answer == syncask.REACHED or status is not None
        _something(why)
    elif answer == syncask.NOTHING:
        logger.info("sync (%s): nothing new", why)
        _state.attention = _state.waiting = _state.start = False
        syncask.nothing_new(mw, status)
    else:
        _no_answer(why)


def _something(why: str) -> None:
    """There is something to sync. (A review or a window may have opened, or Kioku left, since that was asked.)"""
    _state.known, _state.queued = True, clock.now()
    _try_in(max(0, SETTLE_MS - int((clock.now() - _state.since) * 1000)), why, 0)


def _pause() -> int:
    return AGAIN_MS if online() else OFFLINE_MS


def _no_answer(why: str) -> None:
    _state.looked, _state.missed = False, _state.missed or not _state.known
    if (clock.now() - _state.since) * 1000 < BUSY_TRIES * BUSY_MS:  # (a phone that wakes up may not be online yet)
        _try_in(_pause(), why, 0)
    else:
        logger.info("sync (%s): AnkiWeb can't be reached; when Kioku is next back", why)
        _state.attention = True


def _sync_started() -> None:
    """Any sync of Anki's own (Sync, pull to sync, this module's)."""
    _state.attempt += 1
    _state.queued, _state.deck, _state.tried, _state.lost = None, 0, None, None
    _state.attention = _state.waiting = _state.known = _state.there = _state.looked = _state.start = False
    _state.missed = False


def _sync_finished() -> None:
    """... has ended, before Anki draws the screen anew."""
    lost, _state.lost, _state.tried = _state.lost, None, None
    if lost is None:
        heard()
    else:
        why, _state.start = lost
        _no_answer(why)
    deck, _state.deck = _state.deck, 0
    if deck:
        _keep_deck(_mw(), deck)


# --- a review that has just opened ----------------------------------------------------------------------------------


@guard.safe(False)
def _untouched(mw: Any) -> bool:
    """Nothing answered in it yet, and no window over it (Edit): the sync may interrupt it."""
    from aqt.utils import current_window

    return _state.untouched and current_window() in (None, mw)


def _settling(reviewer: Any) -> bool:
    """It has no card yet, or RWKV sorts for it: in steps between which Anki isn't busy, and after the last one the
    main thread asks for the card. A sync that begins before that would make the whole app stand still."""
    return reviewer.card is None or bool(getattr(reviewer, "_rwkv_queue_refresh_in_flight", False))


def _over_review(mw: Any) -> None:
    """The sync, over a review. Its card may be done on another device: until the right one is drawn nothing on it
    works, as after a grade. Anki draws that once its window has the focus again, which on a phone may not come: so it
    is asked to when all is over, RWKV's own step after a sync too."""
    from ..review.between import inert

    def over() -> None:
        mw._refresh_after_sync()
        mw.progress.single_shot(0, functools.partial(_draw, mw))

    deck = int(mw.col.decks.get_current_id())  # (not after: the engine is busy with the sync until it is over)
    mw._sync_collection_and_media(over)
    _state.deck = deck
    if mw.reviewer.card is not None:
        inert(mw.reviewer)


@guard.safe(None)
def _draw(mw: Any) -> None:
    if mw.state == "review":
        mw.reviewer.refresh_if_needed()  # (nothing if it has been drawn)


@guard.safe(None)
def _keep_deck(mw: Any, deck: int) -> None:
    """The deck that is open comes with a sync too, if another device was the last to open one: not under a review. If
    the review's own deck was deleted there: the deck list."""
    if mw.state != "review" or mw.col.decks.get_current_id() == deck:
        return
    if mw.col.decks.name_if_exists(deck):
        mw.col.decks.set_current(deck)
    else:
        mw.moveToState("deckBrowser")


def _card_answered(*_args: Any) -> None:
    _state.untouched = False


def _state_changed(new: str, old: str) -> None:
    if new == "review" and old != "review":
        _state.untouched = True
    if _state.waiting and old == "review" and new != "review":
        _queue("after the review")


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    _state.front = state == Qt.ApplicationState.ApplicationActive
    if _state.front:
        _not_yet()
        _stop_quiet()
        back()
        return
    _state.untouched = False  # (the review that is open as Kioku is left is one to come back to)
    if state == Qt.ApplicationState.ApplicationSuspended:
        left()  # in the background: iOS suspends Kioku in about 5 s unless a task holds it
    elif _state.left is None:
        _state.left = clock.now()


def _no_warning() -> None:
    """Anki's own sync ends in an error window if there is no connection. Not one that began without anything known to
    be new: AnkiWeb is asked again then."""
    import aqt.sync
    from anki.errors import NetworkError
    from aqt import gui_hooks

    def transfer(_col: Any) -> None:  # (a full sync, which the user has chosen: what comes of that is always said)
        _state.tried = None

    gui_hooks.collection_will_temporarily_close.append(transfer)

    @patch.around(aqt.sync, "handle_sync_error")
    def sync_error(plain: Any, mw: Any, err: Exception) -> None:
        if _state.tried is not None and isinstance(err, NetworkError):
            logger.info("sync (%s): the connection is gone again", _state.tried[0])
            _state.lost = _state.tried
        else:
            plain(mw, err)


def install() -> None:
    from aqt import gui_hooks

    run("a sync nobody tapped, without a warning", _no_warning)
    # (everywhere: the start's sync can be handed over too)
    gui_hooks.state_did_change.append(_state_changed)
    if hasattr(gui_hooks, "sync_will_start"):  # (without it a sync tapped while one waits can be followed by it)
        gui_hooks.sync_will_start.append(_sync_started)
        gui_hooks.sync_did_finish.append(_sync_finished)
    gui_hooks.reviewer_did_answer_card.append(_card_answered)
    if sys.platform != "ios" and not getattr(sys, "_kc_autosync_test", False):
        return  # (Android has Kioku's own switchsync; a desktop, Anki's sync on open and close)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
