"""Is there anything to sync? Asked before a sync that nobody tapped: the one at the start (startsync.py) and the one
when Kioku is back (autosync.py).

Anki's own sync puts its window over everything, holds the collection for as long as AnkiWeb takes to answer, and ends
in a message and a redraw, also when nothing is new on either side. The question behind Sync's dot, Anki's own
Collection.sync_status, asks AnkiWeb the same in one request and does none of that. So it goes first, in the background,
and the sync follows only when it has something to do:

- NOTHING to send or to fetch. `nothing_new` does what the sync would have done besides: the media sync, quietly, if
  that is on in Anki, and Sync's dot.
- SOMETHING: changes here or there, a full sync, a login that has run out, a message with which AnkiWeb refuses the
  sync. All of these are for Anki's own sync to do and to say. (Any other message of AnkiWeb's isn't in the answer: it
  comes with the next sync.)
- FAILED: no connection, or no answer in time.
- REACHED: AnkiWeb answers, and something is changed here, so Anki's engine can't be asked what is there. Only for one
  who wants to know that before Anki's own sync puts its window, and maybe its warning, over the screen (`reach`).

What is changed here while the question is out, as by a tap on another deck, doesn't make something of nothing: it goes
as everything does that is changed after a sync, with the quiet one on leaving or the one at closing.

Anki's engine asks AnkiWeb only if nothing has changed here, and for five minutes after it last heard from it (a sync,
or this question) it answers from memory. That memory belongs to the engine, not to a profile. So what was changed
before the question is looked at here, and whoever asks sees to it that the memory is older: startsync.py asks only for
the first profile of a run, autosync.py waits.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..core import guard

logger = logging.getLogger(__name__)

NOTHING, SOMETHING, FAILED, REACHED = "nothing", "something", "failed", "reached"
ANKIWEB = "https://sync.ankiweb.net/"  # where Anki's engine goes until it is told another address
DOT_MS = 3000  # from an answer to a look that is surely later than Anki's own at the start


def local_changes(col: Any) -> bool:
    """Changed since the last sync, as Anki's own sync status asks it."""
    return bool(col.db.scalar("select mod > ls from col"))


def ask(mw: Any, said: Callable[[str, Any], None], patience: int = 0, reach: bool = False) -> None:
    """said(NOTHING, SOMETHING, FAILED or REACHED; Anki's status, if AnkiWeb gave one), on the main thread; never if the
    collection was closed meanwhile. If something changed here: SOMETHING at once, or with `reach` REACHED once AnkiWeb
    answers. patience: seconds for a connection that stands still (0: as many as Anki's own sync waits)."""
    col, auth = mw.col, mw.pm.sync_auth()
    if auth is None:
        said(FAILED, None)
        return
    changed = local_changes(col)
    if changed and not reach:
        said(SOMETHING, None)
        return
    if patience:
        auth.io_timeout_secs = min(auth.io_timeout_secs or patience, patience)

    def answered(future: Any) -> None:
        if mw.col is col:
            said(*_heard(mw, future))

    def question() -> Any:
        return _reach(auth) if changed else col.sync_status(auth)

    # (not one of the collection's tasks: they wait for each other, and this one waits for the network)
    mw.taskman.run_in_background(question, answered, uses_collection=False)


def _reach(auth: Any) -> None:
    """Any answer will do, an error too: that is for Anki's own sync to say. Nothing of the account is sent."""
    from anki.httpclient import HttpClient

    with HttpClient() as client:
        client.timeout = auth.io_timeout_secs or client.timeout
        client.get(auth.endpoint or ANKIWEB).close()


def _heard(mw: Any, future: Any) -> tuple[str, Any]:
    from anki.errors import SyncError

    try:
        status = future.result()
    except SyncError as e:
        logger.info("asked whether there is anything to sync: %s", e)
        return SOMETHING, None
    except Exception as e:
        logger.info("asked whether there is anything to sync, no answer: %s", " ".join(str(e).split()))
        return FAILED, None
    if status is None:
        return REACHED, None
    if status.new_endpoint:
        mw.pm.set_current_sync_url(status.new_endpoint)
    return (NOTHING if status.required == status.NO_CHANGES else SOMETHING), status


def nothing_new(mw: Any, status: Any) -> None:
    """What Anki's sync does besides when there is nothing to send or to fetch."""
    if local_changes(mw.col):
        _look_again(mw)
    else:
        show(mw, status)
    _media(mw)


@guard.safe(None)
def _look_again(mw: Any) -> None:
    """There is something to send by now. Anki's own look for the dot, as old as this question, may still say that there
    isn't. It looks again after that, which costs no request."""
    mw.progress.single_shot(DOT_MS, lambda: mw.toolbar.update_sync_status())


@guard.safe(None)
def show(mw: Any, status: Any) -> None:
    """Sync's dot, from an answer that came another way than Anki's own look."""
    mw.toolbar.set_sync_status(status)


@guard.safe(None)
def _media(mw: Any) -> None:
    """(Nothing if pictures and sounds aren't synced in Anki; what fails is tried again by Kioku, without a window.)"""
    if not mw.media_syncer.is_syncing():
        mw.media_syncer.start(is_periodic_sync=True)
