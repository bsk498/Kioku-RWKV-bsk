"""The backups in Settings: how the last one went, one made now, one restored or shared (Start and Sync › Backups).

Anki makes backups and restores them; here is only what Settings shows and starts.

- The files are the truth: Anki's folder of the open profile, read while Settings shows it. A file that Kioku was closed
  in the middle of writing isn't a backup, and is left out.
- Skipped: Kioku makes no backup when the collection doesn't fit in the memory that is left (app/kioku/backups.py). It
  prints that and answers as Anki does when nothing has changed. `fits`, which it asks first, tells the two apart, and
  `_due` whether Anki would have made one at all. Kept across starts (`backup_skipped`) until there is a newer backup,
  or until Anki had room for one and saw nothing to back up.
- Restore is the whole of Anki's own Open Backup, as from its profile window: it asks, closes every window, waits for
  what is running, closes the collection, puts the file in its place, opens the profile again, and leaves automatic sync
  off until Kioku starts again. It gets the file from here instead of from the list of files, and its question says what
  will be lost. A file that is gone or can't be a backup never gets that far. One at a time, and the backup outlasts it:
  if the restore fails, or Kioku is closed meanwhile, it can be restored again.
"""

from __future__ import annotations

import logging
import os
import shutil
import sys
import threading
import time
import zipfile
from datetime import datetime
from functools import cache, partial
from typing import Any, NamedTuple

from ..config import save, value
from ..core import guard
from ..core.patch import around
from ..core.start import after_backend, run

logger = logging.getLogger(__name__)

SUFFIX = ".colpkg"
NAME = "backup-%Y-%m-%d-%H.%M.%S.colpkg"  # Anki's, in the phone's time
ZONES = 26 * 3600  # s: as far as a name's time can be from the file's own by a journey
AHEAD = 300  # s: a backup from later than this was made while the phone's clock was wrong
OLD_DAYS = 3  # changes this old without a backup are worth a word
HELD = "kioku-restore"  # the folder of a file that is being restored, beside that of the backups
ASK_AGAIN = 60  # s between two looks into the collection for such changes

GONE = "This backup isn't there any more."
BROKEN = "This backup is damaged and can't be restored."
SKIPPED = (
    "The last automatic backup was skipped, as the collection didn't fit in the memory left. "
    "Restart Kioku, then tap Back Up Now."
)


# --- the files ------------------------------------------------------------------------------------------------------


class Backup(NamedTuple):
    path: str
    made: float
    size: int


def _mw() -> Any:
    import aqt

    return aqt.mw


def folder() -> str:
    """Anki's, of the open profile."""
    return str(_mw().pm.backupFolder())


def _made(name: str, written: float) -> float:
    """When a backup was made: as its file was written, or as its name says where a copy lost that."""
    try:
        named = datetime.strptime(name, NAME).timestamp()
    except ValueError:
        return written
    return written if abs(named - written) < ZONES else named


def _ahead(backup: Backup) -> bool:
    return backup.made > time.time() + AHEAD


@cache
def _whole(path: str, _size: int, _written: int) -> bool:
    """A package is written from its start, with its contents at the end: without those Kioku was closed meanwhile, or
    it is being written now. (Read once for each state of a file.)"""
    return zipfile.is_zipfile(path)


def _files() -> list[tuple[Backup, int]]:
    """(One held for a restore that was called off may stand there alone, _hold.)"""
    out = {}
    for place in (_held(), folder()):
        try:
            for entry in os.scandir(place):
                if entry.name.endswith(SUFFIX) and not entry.name.startswith("."):
                    at = entry.stat()
                    out[entry.name] = Backup(entry.path, _made(entry.name, at.st_mtime), at.st_size), at.st_mtime_ns
        except FileNotFoundError:  # (as ever: nothing is held)
            pass
        except OSError:
            logger.exception("the backups' folder")
    return sorted(out.values(), key=lambda b: b[0].made, reverse=True)


def backups() -> list[Backup]:
    """Newest first."""
    return [backup for backup, written in _files() if _whole(backup.path, backup.size, written)]


def found() -> tuple[Backup | None, int]:
    """The newest backup, and how many there are. (Settings asks each second.)

    One of a time when the phone's clock was ahead would be the newest for weeks: only where there is no other."""
    whole = backups()
    return next((backup for backup in whole if not _ahead(backup)), whole[0] if whole else None), len(whole)


# --- in words -------------------------------------------------------------------------------------------------------


def day(made: float, now: float | None = None) -> str:
    """ "Today 2:05 PM", "Yesterday 2:05 PM", "Dec 28 2:05 PM"."""
    at, today = datetime.fromtimestamp(made), datetime.fromtimestamp(time.time() if now is None else now)
    ago = (today.date() - at.date()).days
    name = {0: "Today", 1: "Yesterday"}.get(ago)
    if name is None:
        name = f"{at:%b} {at.day}" + (f", {at.year}" if at.year != today.year else "")
    return f"{name} {f'{at:%I:%M %p}'.lstrip('0')}"  # (as the clock and the times of Light and Dark)


def size(count: int) -> str:
    """As iOS has it: a MB is a million bytes."""
    if count < 1_000_000:
        return f"{max(1, round(count / 1000))} KB"
    return f"{count / 1e6:.1f} MB" if count < 9_950_000 else f"{count / 1e6:.0f} MB"


# --- how the last one went ------------------------------------------------------------------------------------------


def _noted() -> dict[str, Any] | None:
    """What is written down of a skipped one, if it was this profile's."""
    kept = value("backup_skipped")
    return kept if isinstance(kept, dict) and kept.get("profile") == _mw().pm.name else None


def _skipped(newest: Backup | None) -> bool:
    kept = _noted()
    if kept is None:
        return False
    return newest is None or _ahead(newest) or float(kept.get("at") or 0) > newest.made


class _Changes:
    """The last look into the collection: for which backup, when, and what it found."""

    of = at = 0.0
    old = False


_changes = _Changes()


def _behind(newest: Backup, now: float) -> bool:
    """There are changes since this backup that were made OLD_DAYS ago or earlier.

    Changes alone mean nothing: after a week without Kioku there is one with the first card, and the next automatic
    backup has it. Nor do another device's, days old as a sync brings them: only what AnkiWeb lacks counts (as in
    autosync.local_changes; for a review, that no sync has given it a number yet, -1). Asked only when the backup is
    that old, once a minute, and not while Anki is busy, whose collection would have to be waited for."""
    from . import autosync

    limit = now - OLD_DAYS * 86400
    if newest.made > limit:
        return False
    mw = _mw()
    if _changes.of == newest.made and now - _changes.at < ASK_AGAIN or mw.col is None or autosync.busy(mw):
        return _changes.old and _changes.of == newest.made
    changed, review = mw.col.db.first(
        "select iif(mod > ls, mod, 0), (select min(id) from revlog where id > ? and usn = -1) from col",
        int(newest.made * 1000),
    )
    old = newest.made * 1000 < changed < limit * 1000 or review is not None and review < limit * 1000
    _changes.of, _changes.at, _changes.old = newest.made, now, old
    return old


def warning(newest: Backup | None) -> str:
    """Why the last backup needs a look; "": it doesn't."""
    if _skipped(newest):
        return SKIPPED
    now = time.time()
    if newest is not None and _behind(newest, now):
        return f"No backup for {int((now - newest.made) // 86400)} days, although there were changes."
    return ""


class _Asked(threading.local):
    """Of the backup this thread is making: Kioku found no room for it."""

    no_room = False


_asked = _Asked()


@guard.safe(True)
def _due(col: Any) -> bool:
    """Anki would have made one. It looks only after Kioku, and makes none if nothing has changed or the last one is
    recent."""
    newest = found()[0]
    if newest is None or _ahead(newest):
        return True
    recent = col.get_preferences().backups.minimum_interval_mins * 60
    return time.time() - newest.made >= recent and col.db.scalar("select mod from col") > newest.made * 1000


def _note_skipped() -> None:
    if not _skipped(found()[0]):  # (each half hour the same: written down once)
        save({"backup_skipped": {"profile": _mw().pm.name, "at": time.time()}})


def _note_well() -> None:
    if _noted() is not None:
        save({"backup_skipped": None})


def _on_main(step: Any) -> None:
    """Backups are made on a thread of Anki's, but the last one of a profile that closes."""
    if threading.current_thread() is threading.main_thread():
        guard.safe(None)(step)()
    else:
        _mw().taskman.run_on_main(guard.safe(None)(step))


def _patch_making() -> None:
    from anki.collection import Collection

    @around(Collection, "create_backup")
    def create(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        _asked.no_room = False
        created = plain(self, *args, **kwargs)
        if created or not _asked.no_room:
            _on_main(_note_well)
        elif _due(self):
            _on_main(_note_skipped)
        return created


def _patch_room() -> None:
    try:
        from kioku import backups as theirs
    except ImportError:
        if sys.platform == "ios":
            raise
        return  # (Kioku leaves nothing out elsewhere)

    @around(theirs, "fits")
    def fits(plain: Any, *args: Any, **kwargs: Any) -> Any:
        room = plain(*args, **kwargs)
        _asked.no_room = not room
        return room


# --- making one, restoring one, giving one away ---------------------------------------------------------------------


def make() -> None:
    """Anki's Create Backup: it says itself when it is done, that nothing has changed, or why it failed."""
    if _mw().col is not None:
        _mw().on_create_backup_now()


class _Chosen:
    """The backup that Anki's Open Backup is told of, until it has asked for it and about it."""

    path = since = ""
    asking = False  # from the tap until Anki has begun, or was told No
    yes = False  # until the profile is open again


_chosen = _Chosen()


def _held() -> str:
    return os.path.join(os.path.dirname(folder()), HELD)


def _hold(path: str) -> str:
    """The file under a second name: as the collection closes Anki makes a backup and tidies the oldest ones away, maybe
    this one, before it reads it."""
    held = os.path.join(_held(), os.path.basename(path))
    try:
        os.makedirs(_held(), exist_ok=True)
        try:
            os.link(path, held)
        except OSError:  # (no second names here: out of Anki's way until _let_go)
            os.replace(path, held)
        return held
    except OSError:
        logger.exception("holding a backup")
        return path


def _opened() -> None:
    """The profile is open again. (At a start too: Kioku may have been closed in between.)"""
    _chosen.yes = False
    _give_back()


def _give_back() -> None:
    """Not at once: the backup that Anki made as the collection closed may still be written, and the old ones are tidied
    away after that."""
    if os.path.isdir(_held()):
        mw = _mw()
        done = guard.safe(None)(lambda _done: _let_go())
        mw.taskman.run_in_background(mw.backend.await_backup_completion, done, uses_collection=False)


def _let_go() -> None:
    """If Anki has tidied the file away, the held one is the last of it, and goes back to its place: the restore may
    have failed."""
    if _chosen.asking or _chosen.yes:  # (another one already)
        return
    try:
        for name in os.listdir(_held()):
            place = os.path.join(folder(), name)
            if not os.path.exists(place):
                os.replace(os.path.join(_held(), name), place)
        shutil.rmtree(_held())
    except FileNotFoundError:  # (as ever: nothing is held)
        pass
    except OSError:
        logger.exception("letting go of a backup")


def _patch_restoring() -> None:
    import aqt.main

    @around(aqt.main, "getFile")
    def file(plain: Any, *args: Any, **kwargs: Any) -> Any:
        path, _chosen.path = _chosen.path, ""
        return kwargs["cb"](path) if path else plain(*args, **kwargs)

    @around(aqt.main, "askUser")
    def ask(plain: Any, text: str, *args: Any, **kwargs: Any) -> Any:
        since, _chosen.since = _chosen.since, ""
        if not since:
            return plain(text, *args, **kwargs)
        text += f"\n\nAny changes you have made on this device since {since} will be lost."
        _chosen.yes = bool(plain(text, *args, **kwargs))
        return _chosen.yes


def unusable(path: str) -> str:
    """Why a file can't be restored; "": it can."""
    if not os.path.isfile(path):
        return GONE
    try:
        with zipfile.ZipFile(path) as package:
            names = set(package.namelist())
    except (OSError, zipfile.BadZipFile):
        return BROKEN
    return "" if names & {"collection.anki21b", "collection.anki21", "collection.anki2"} else BROKEN


def _now_at(backup: Backup) -> str:
    """Where the file is: given back since Settings listed it, or held."""
    name = os.path.basename(backup.path)
    places = (backup.path, os.path.join(folder(), name), os.path.join(_held(), name))
    return next((path for path in places if os.path.isfile(path)), backup.path)


def _warn(text: str) -> None:
    from aqt.utils import showWarning

    showWarning(text, title="Backups")


def _restoring(mw: Any) -> bool:
    """Said Yes to, and Anki is at it or waits for what is running. (`yes` alone would say so for good: a note half
    written in Add can call it all off.)"""
    return _chosen.yes and bool(not mw.isEnabled() or mw.progress.busy() or getattr(mw, "_background_op_count", 0))


def restore(backup: Backup) -> None:
    """Asks first. (Called from a timer, not from a row of Settings, which closes meanwhile.)

    Not a second one before the first is done: a double tap comes here while the question is open, and after Yes Anki
    waits for what is running."""
    mw = _mw()
    if mw.col is None or _chosen.asking or _restoring(mw):
        return
    _chosen.asking, _chosen.yes = True, False
    try:
        path = _now_at(backup)
        why = unusable(path)
        if why:
            _warn(why)
            return
        _chosen.since = day(backup.made).replace("Today", "today").replace("Yesterday", "yesterday")
        _chosen.path = _hold(path)
        mw.onOpenBackup()
    finally:
        _chosen.path = _chosen.since = ""
        _chosen.asking = False
        if not _chosen.yes:
            _give_back()


def restore_soon(backup: Backup) -> None:
    from aqt.qt import QTimer

    QTimer.singleShot(0, partial(restore, backup))


def share(backup: Backup) -> None:
    """iOS's share sheet with the file."""
    from ..ui import sharesheet

    path = _now_at(backup)
    if not os.path.isfile(path):
        _warn(GONE)
    elif not sharesheet.show(path):
        inside = " › ".join(os.path.dirname(path).split(os.sep)[-3:])
        _warn(f"The share sheet didn't open. Backups are also in the Files app, in Kioku › {inside}.")


def install() -> None:
    """(Each part does without the others.)"""
    run("backups (skipped ones)", _patch_making)
    run("backups (why one is skipped)", _patch_room)
    after_backend("backups (restoring one)", _patch_restoring)
    from aqt import gui_hooks

    gui_hooks.profile_did_open.append(_opened)
