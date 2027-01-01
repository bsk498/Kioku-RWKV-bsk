"""-135: backups in Settings (system/backups.py, settings/pages/backups.py, ui/sharesheet.py). Anki's real main window and
engine (main135.py), so that a backup is really made, and one restored through all of Anki's own steps:

- the files: newest first, one that isn't whole left out, their time, size and words;
- an automatic backup that Kioku skipped for want of memory told from one that had nothing new, by Kioku's own code, and
  kept across starts until there is a newer one; the word on one that is days old only with changes as old;
- Settings as the web page and as widgets, in the one list and without it: the group, its pages, found by the search,
  nothing read before it is on the screen, nothing for Undo;
- Restore: only after Yes, from inside Settings, with a review open, while Anki is busy, one at a time; a file that is gone,
  broken or fails half way; then the deck list of the backup, and no automatic sync. The backup is still there afterwards,
  also when the restore failed or Kioku was closed in it;
- iOS's share sheet, by rubicon's own code over fakeobjc.c: the calls, on an iPad where its popover comes from.

What iOS makes of the sheet can only be seen on a phone. Needs KIOKU_APP, KIOKU_REAL, Playwright and gcc.

    python3 t135_backups.py             the whole
    python3 t135_backups.py --sheet     the share sheet alone (the first starts this one)
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:1500], flush=True)
    if not ok:
        FAILS.append(name)


def end():
    print(f"{N[0] - len(FAILS)} of {N[0]} ok", *(["failed:", *FAILS] if FAILS else []), sep="\n  " if FAILS else "\n", flush=True)
    os._exit(1 if FAILS else 0)


# --- iOS's share sheet, in a process of its own: rubicon finds the stand-in for Apple's runtime as it is imported ------
def sheet():
    import ctypes
    import ctypes.util
    import types

    app, work = paths.need_app(), tempfile.mkdtemp(prefix="t135-")
    lib, site = os.path.join(work, "libobjc.so"), os.path.join(work, "site")
    subprocess.run(["gcc", "-O1", "-w", "-shared", "-fPIC", "-o", lib, os.path.join(HERE, "fakeobjc.c"), "-lpthread"], check=True)
    os.makedirs(site)
    for name in os.listdir(os.path.join(app, "app_packages")):
        if name.startswith("rubicon"):
            os.symlink(os.path.join(app, "app_packages", name), f"{site}/{name}")
    find, plain = ctypes.util.find_library, ctypes.CDLL
    apple = ("c", "objc", "Foundation", "WebKit", "UIKit", "CoreFoundation", "QuartzCore", "CoreGraphics", "AVFoundation")
    ctypes.util.find_library = lambda name: lib if name in apple else find(name)

    class CDLL(plain):
        def __init__(self, name, *args, **kwargs):
            super().__init__(lib if "libobjc" in str(name) else name, *args, **kwargs)

    ctypes.CDLL = CDLL
    fake = CDLL(lib)
    fake.fo_presenter.restype, fake.fo_last_shared.restype, fake.fo_popover_at.restype = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_double
    sys.path[:0] = [site, os.path.join(HERE, "env"), os.path.join(paths.REAL, "site")]
    from rubicon.objc import ObjCInstance
    from rubicon.objc.runtime import objc_id

    from kioku.custom.ui import sharesheet

    # Kioku's prop() as it is in its webview.py, whose module wants all of WebKit
    from rubicon.objc.api import ObjCBoundMethod

    def prop(obj, name):
        got = getattr(obj, name)
        return got() if isinstance(got, ObjCBoundMethod) else got

    top = ObjCInstance(objc_id(fake.fo_presenter()))
    parent = types.ModuleType("kioku_platform")
    parent.files = types.SimpleNamespace(_top_view_controller=lambda: top)
    parent.webview = types.SimpleNamespace(prop=prop)
    sys.modules["kioku_platform"] = parent

    path = "/var/mobile/Anki2/User 1/backups/backup-2026-01-02-14.05.00.colpkg"
    check("share: off iOS there is no sheet", sharesheet.show(path) is False and fake.fo_sheet(0) == 0)
    sharesheet._s["native"] = sharesheet.Native()
    shown = sharesheet.show(path)
    check("share: the file's address goes to iOS's sheet, which is presented",
          shown and fake.fo_last_shared().decode() == "file://" + path and fake.fo_sheet(0) == 1, (shown, fake.fo_last_shared()))
    check("share: an iPhone's has no popover to place", fake.fo_sheet(2) == -1)
    check("share: the sheet and what it was given are kept", len(sharesheet._s["shown"]) == 3)
    fake.fo_set_ipad(1)
    shown = sharesheet.show(path)
    at = [fake.fo_popover_at(i) for i in range(4)]
    check("share: an iPad's comes from the middle of the view, without an arrow",
          shown and fake.fo_sheet(1) == 1 and fake.fo_sheet(2) == 0 and at == [196.5, 350.0, 0.0, 0.0], (shown, fake.fo_sheet(1), fake.fo_sheet(2), at))

    def broken():
        raise RuntimeError("no window")

    sharesheet._s["native"].top = broken
    check("share: no window to come over: said, no error", sharesheet.show(path) is False)
    end()


if "--sheet" in sys.argv:
    sheet()

# --- Anki, on a phone as far as its backups go ---------------------------------------------------------------------------
import threading  # noqa: E402
import time  # noqa: E402
import zipfile  # noqa: E402
from unittest import mock  # noqa: E402
from datetime import datetime  # noqa: E402
from functools import partial  # noqa: E402

import ui39  # noqa: E402

theirs = ui39._load_kioku("backups")  # Kioku's own, put in place before the kit as on the phone
sys.modules["kioku"].backups = theirs
_platform, sys.platform = sys.platform, "ios"
theirs.install()
sys.platform = _platform

import main135  # noqa: E402

import aqt  # noqa: E402
import aqt.main  # noqa: E402
from aqt.import_export import importing  # noqa: E402
from aqt.operations import QueryOp  # noqa: E402
from aqt.qt import QLabel, QMessageBox, QPushButton, QTimer  # noqa: E402

from kioku.custom import config  # noqa: E402
from kioku.custom.settings import undo, webprefs  # noqa: E402

try:
    from kioku.custom.system import backups
except ImportError as e:  # (without the change)
    check("backups in Settings", False, e)
    end()
from kioku.custom.ui import sharesheet  # noqa: E402

wait, app = main135.wait, main135.app
T0 = time.time()
at_noon = datetime(2026, 1, 15, 12, 0).timestamp()
stamp = lambda *when: datetime(*when).timestamp()  # noqa: E731
check("words: today, yesterday, this year, another",
      [backups.day(stamp(*w), at_noon) for w in ((2026, 1, 15, 0, 5), (2026, 1, 14, 23, 59), (2026, 1, 3, 9, 7), (2025, 12, 28, 14, 5))]
      == ["Today 12:05 AM", "Yesterday 11:59 PM", "Jan 3 9:07 AM", "Dec 28, 2025 2:05 PM"])
check("words: sizes as iOS has them",
      [backups.size(n) for n in (400, 56_785, 5_940_000, 9_960_000, 59_300_000)] == ["1 KB", "57 KB", "5.9 MB", "10 MB", "59 MB"],
      [backups.size(n) for n in (400, 56_785, 5_940_000, 9_960_000, 59_300_000)])

mw = main135.start({"one_list": True, "rt_placed": True, "browse_behind": False})
FOLDER = mw.pm.backupFolder()


class Box:
    """Whoever answers Anki's questions: what they said, and what was tapped."""

    def __init__(self):
        self.said, self.answers, self.timer = [], [], QTimer()
        self.timer.timeout.connect(self.look)
        self.timer.start(10)

    def look(self):
        w = app.activeModalWidget()
        if isinstance(w, QMessageBox) and w.isVisible():
            self.said.append(w.text())
            yes = w.button(QMessageBox.StandardButton.Yes)
            if yes is None:
                w.button(QMessageBox.StandardButton.Ok).click()
            else:
                (yes if self.answers and self.answers.pop(0) else w.button(QMessageBox.StandardButton.No)).click()

    def take(self):
        got, self.said = self.said, []
        return got


box = Box()
told = []
for name in ("tooltip",):
    setattr(aqt.main, name, lambda text, *_a, **_k: told.append(text))


def add(deck, n=2):
    did = mw.col.decks.id(deck)
    for i in range(n):
        note = mw.col.new_note(mw.col.models.by_name("Basic"))
        note["Front"] = f"{deck} {i}"
        mw.col.add_note(note, did)
    return did


def rest():
    return wait(15, lambda: main135.idle(mw) and app.activeModalWidget() is None) and (wait(0.3) or True)


def made(name, whole=True, age=None):
    """A file beside Anki's own. age: s since it was written (its name says when, if None)."""
    path = os.path.join(FOLDER, name)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("meta", b"x")
        z.writestr("collection.anki21b", b"x" * 5000)
    if not whole:
        with open(path, "r+b") as f:
            f.truncate(3000)
    if age is not None:
        os.utime(path, (time.time() - age,) * 2)
    return path


def empty():
    for name in os.listdir(FOLDER):
        os.remove(os.path.join(FOLDER, name))


def dated(age, whole=True, **more):
    return made(datetime.fromtimestamp(time.time() - age).strftime("backup-%Y-%m-%d-%H.%M.%S.colpkg"), whole, **{"age": age, **more})


# --- the files -----------------------------------------------------------------------------------------------------------
check("no backup yet", backups.found() == (None, 0) and backups.backups() == [] and backups.warning(None) == "")
a, b, c = dated(3600 * 50), dated(3600), dated(60, whole=False)
check("files: newest first, one that isn't whole left out",
      [x.path for x in backups.backups()] == [b, a] and backups.found()[0].path == b and backups.found()[1] == 2, backups.backups())
copy = made("backup-2024-02-03-04.05.06.colpkg", age=10)
check("files: a copy that lost its time has its name's", backups.backups()[-1] == (copy, stamp(2024, 2, 3, 4, 5, 6), os.path.getsize(copy)), backups.backups())
dated(7200, whole=False)
check("files: as many as the list has, with a broken one among them", backups.found()[1] == len(backups.backups()) == 3, backups.found())
os.rename(copy, os.path.join(FOLDER, "mine.colpkg"))
check("files: one of another name by its own time", os.path.basename(backups.backups()[0].path) == "mine.colpkg")
abroad = time.strftime("backup-%Y-%m-%d-%H.%M.%S.colpkg", time.localtime(time.time() + 7 * 3600))
check("files: one made in another time zone isn't in the future", backups._made(abroad, 1.0 * int(time.time())) <= time.time())
empty()
ahead = dated(-20 * 86400)
config.save({"backup_skipped": {"profile": mw.pm.name, "at": time.time()}})
check("files: the only one, of a time when the clock was ahead: shown, and no reason to keep quiet",
      backups.found()[0].path == ahead and backups.warning(backups.found()[0]) == backups.SKIPPED, backups.warning(backups.found()[0]))
b = dated(3600)
check("files: ... and not the last one once there is another", backups.found()[0].path == b and backups.found()[1] == 2
      and backups.warning(backups.found()[0]) == backups.SKIPPED, backups.found())
config.save({"backup_skipped": None})
empty()

# --- how the last one went -----------------------------------------------------------------------------------------------
add("Botany")
mw.on_periodic_backup_timer()
rest()
first, _n = backups.found()
check("an automatic backup by Anki's own engine is found", first is not None and backups.warning(first) == "" and config.value("backup_skipped") is None, first)


def automatic():
    from kioku.custom.system import battery

    battery._profile_opened()  # (its hours are over)
    mw.on_periodic_backup_timer()
    rest()


automatic()
check("nothing new since: not a skipped one", backups.found()[1] == 1 and config.value("backup_skipped") is None, config.value("backup_skipped"))
room, theirs.available_memory = theirs.available_memory, lambda: 1000
automatic()
check("... nor without memory for it", config.value("backup_skipped") is None, config.value("backup_skipped"))
time.sleep(1.1)
add("Geology")
automatic()
check("changed, no memory, but the last one is minutes old: Anki would have made none", config.value("backup_skipped") is None, config.value("backup_skipped"))


def older_by(hours):
    """Anki's half an hour between two is over, and more."""
    for name in os.listdir(FOLDER):
        path = os.path.join(FOLDER, name)
        os.utime(path, (os.stat(path).st_mtime - hours * 3600,) * 2)


older_by(1)
first = backups.found()[0]
automatic()
kept = config.value("backup_skipped")
check("no memory for it: said so, from Anki's own thread", kept is not None and kept["profile"] == mw.pm.name
      and backups.warning(first) == backups.SKIPPED and backups.found()[1] == 1, kept)
before = config.revision
automatic()
check("skipped again: nothing more to write down", config.revision == before and config.value("backup_skipped") == kept)
mw.pm.db.commit()
stored = mw.pm._unpickle(mw.pm.db.scalar("select data from profiles where name = '_global'"))[config.KEY]
check("... and it is still known after a start", stored.get("backup_skipped") == kept, stored.get("backup_skipped"))
check("another profile's is its own", (config.save({"backup_skipped": {**kept, "profile": "Else"}}), backups.warning(first))[1] == "")
config.save({"backup_skipped": kept})
backups.make()
rest()
check("Back Up Now without memory: why, in Kioku's words", any("Not enough memory" in t for t in box.take()) and backups.found()[1] == 1)
theirs.available_memory = room
told.clear()
backups.make()
rest()
second, count = backups.found()
check("Back Up Now: made, said by Anki, and the word is gone",
      count == 2 and second.made > first.made and told == ["Backup created."] and backups.warning(second) == "" and config.value("backup_skipped") is None,
      (count, told, config.value("backup_skipped")))
backups.make()
rest()
check("... with nothing new: said too", told[1:] == ["No changes since latest backup."] and backups.found()[1] == 2, told)
config.save({"backup_skipped": {**kept, "at": time.time() + 1}})
backups.make()
rest()
check("... which a word on a skipped one doesn't outlive", config.value("backup_skipped") is None, config.value("backup_skipped"))
config.save({"backup_skipped": {**kept, "profile": "Else"}})
backups.make()
rest()
check("... but another profile's does", config.value("backup_skipped") == {**kept, "profile": "Else"}, config.value("backup_skipped"))
config.save({"backup_skipped": None})

DAY = 86400
empty()
dated(5 * DAY)
old = backups.found()[0]
log = "insert into revlog values (?, 1, -1, 3, 1, 1, 2500, 1000, 0)"
backups._changes = backups._Changes()
check("five days old, changed only now: nothing to say yet", backups.warning(old) == "")
mw.col.db.execute(log, int((time.time() - 4 * DAY) * 1000))
check("... looked into once a minute", backups.warning(old) == "")
backups._changes = backups._Changes()
check("reviews of four days ago without a backup: said", backups.warning(old) == "No backup for 5 days, although there were changes.",
      backups.warning(old))
mw.col.db.execute("update revlog set usn = 5")
backups._changes = backups._Changes()
check("... another device's, that a sync has just brought: not", backups.warning(old) == "", backups.warning(old))
mw.col.db.execute("delete from revlog")
changed = int((time.time() - 3.5 * DAY) * 1000)
mw.col.db.execute("update col set mod = ?", changed)
backups._changes = backups._Changes()
check("... or any other change as old", backups.warning(old) != "")
mw.col.db.execute("update col set ls = ?", changed)
backups._changes = backups._Changes()
check("... but AnkiWeb's, just downloaded", backups.warning(old) == "", backups.warning(old))
mw.col.db.execute("update col set ls = 0")
backups._changes = backups._Changes()
mw._background_op_count += 1
asked, first_row = [], mw.col.db.first
mw.col.db.first = lambda *a, **k: asked.append(a) or first_row(*a, **k)
check("while Anki is busy its collection isn't asked", backups.warning(old) == "" and not asked, asked)
mw._background_op_count -= 1
empty()
dated(DAY)
backups.warning(backups.found()[0])
check("... nor for a backup of yesterday", not asked, asked)
mw.col.db.first = first_row
empty()

for i in range(60):
    dated(DAY * i + 5)
backups._whole.cache_clear()
started = time.perf_counter()
backups.found()
once = time.perf_counter() - started
started = time.perf_counter()
backups.backups()
whole = time.perf_counter() - started
print(f"     60 files: a look at the group {once * 1000:.2f} ms, the list {whole * 1000:.2f} ms")
check("60 backups: a look takes no time worth a thread", once < 0.02 and whole < 0.06, (once, whole))
empty()

# --- Settings ------------------------------------------------------------------------------------------------------------
backups.make()
rest()
first = backups.found()[0]
older_by(1)
time.sleep(1.1)
add("Zoology")
backups.make()
rest()
older_by(1)
first = backups.backups()[-1]
reads, plain_files = [], backups._files
backups._files = lambda: reads.append(1) or plain_files()
GROUP = ["Last Backup", "Back Up Now", "Back Up Every", "Restore or Share"]


def close():
    prefs = aqt.dialogs._dialogs["Preferences"][1]
    if prefs is not None:
        prefs.close()
    rest()


import web94  # noqa: E402

web94.FakeWeb.motion = "reduce"


class Page:
    """Settings as the web page, in Anki's real window."""

    def __init__(self):
        main135.stand_in(web94.FakeWeb)
        webprefs._s.update(test=True, failed="", host=None)
        webprefs.make()
        self.pump()

    def pump(self, seconds=0.12):
        def step():
            host = webprefs._s["host"]
            if host is not None and host.alive():
                host.web.pump()

        end_ = time.monotonic() + seconds
        while time.monotonic() < end_:
            step()
            wait(0.01)

    def open(self):
        mw.onPrefs()
        self.pump(0.3)
        self.prefs = aqt.dialogs._dialogs["Preferences"][1]
        return self

    @property
    def view(self):
        return webprefs._s["host"].web.view

    def top(self):
        return self.view.locator(".pg:not(.off)").last

    def row(self, name):
        return self.top().locator(".row", has=self.view.get_by_text(name, exact=True)).first

    def tap(self, name, seconds=0.2):
        self.row(name).tap()
        self.pump(seconds)

    def texts(self):
        return self.top().inner_text()


web = Page().open()
nav = web.prefs.kioku_nav
nav.search.index()
check("Settings open and searched: the folder isn't read", not reads, len(reads))
found = nav.search.entries
from kioku.custom.settings import settingsearch  # noqa: E402

for word, row in (("backup", "Last Backup"), ("restore", "Restore or Share"), ("share", "Restore or Share"), ("back up now", "Back Up Now")):
    hits = [e.title for e in settingsearch.matches(found, word)]
    check(f"search: {word}", row in hits, hits)
check("search: Anki's own rows about backups too", {"Daily Backups", "Weekly Backups", "Monthly Backups"} <= {e.title for e in found})
web.tap("Sync and Backups", 0.4)
rows = [t.strip() for t in web.top().locator(".row .t").all_inner_texts()]
i = rows.index("Last Backup") if "Last Backup" in rows else 0
check("the web page: the group's rows, Anki's numbers under them", rows[i:i + 4] == GROUP and "Daily Backups" in rows[i + 4:], rows)
last = web.row("Last Backup").inner_text()
newest = backups.found()[0]
check("... the last one's time and size", f"{backups.day(newest.made)}, {backups.size(newest.size)}" in last and web.row("Restore or Share").inner_text().split()[-1] == "2", last)
check("... no longer sent to File › Switch Profile", "Switch Profile" not in web.texts() and "choose Restore or Share above" in web.texts())
check("... where they live", "deleted with the app" in web.texts())
high = [r.bounding_box()["height"] for r in [web.row(n) for n in GROUP]]
check("... rows a finger can hit", min(high) >= 44, high)
theirs.available_memory = lambda: 1000
time.sleep(1.1)
add("Virology")
automatic()
web.pump(1.4)
red = web.view.evaluate("e => getComputedStyle(e).color", web.row("Last Backup").locator(".v").element_handle())
why = web.top().locator(".note.bad")
accent = web.view.evaluate("e => getComputedStyle(e).color", why.first.element_handle()) if why.count() else None
check("skipped while it is looked at: in red, with why under it", red == accent and backups.SKIPPED in web.texts(), (red, accent, web.texts()[-900:]))
theirs.available_memory = room
told.clear()
web.tap("Back Up Now", 1.6)
rest()
web.pump(1.3)
check("Back Up Now on the page: made, the red gone, the count up", told == ["Backup created."] and backups.SKIPPED not in web.texts()
      and web.row("Restore or Share").inner_text().split()[-1] == "3", (told, web.row("Restore or Share").inner_text()))
check("... and Undo knows nothing of it", undo.newest() is None, undo.newest())
web.tap("Restore or Share")
listed = [t.split("\n") for t in web.top().locator(".row").all_inner_texts()]
check("the list: newest first, each with its size", [r[0] for r in listed] == [backups.day(x.made) for x in backups.backups()] and all("KB" in r[-1] or "MB" in r[-1] for r in listed), listed)

shared = []


class Sheet:
    def show(self, path, night):
        shared.append((path, night))
        return "sheet"


sharesheet._s["native"] = Sheet()
web.top().locator(".row").last.tap()
web.pump(0.3)
check("a backup's own page: Share, and Restore… in red with what is lost",
      ["Share" in web.texts(), "Restore…" in web.texts(), "will be lost" in web.texts()] == [True] * 3 and web.top().locator(".row.act.danger").count() == 1, web.texts())
web.tap("Share")
check("Share: that file", shared == [(first.path, False)], shared)
os.rename(first.path, first.path + "x")
web.tap("Share")
web.pump(0.3)
check("... that is gone by now: said", len(shared) == 1 and box.take() == [backups.GONE])
web.tap("Restore…")
web.pump(0.3)
check("Restore… of a file that is gone: said, nothing asked", box.take() == [backups.GONE] and mw.col is not None)
os.rename(first.path + "x", first.path)

# --- restoring, from inside Settings ---------------------------------------------------------------------------------------
decks = lambda: {d.name for d in mw.col.decks.all_names_and_ids()} - {"Default"}  # noqa: E731
check("before: every deck", decks() == {"Botany", "Geology", "Zoology", "Virology"}, decks())
box.answers = [False]
web.tap("Restore…")
web.pump(0.4)
said = box.take()
check("Restore…: Anki's question, and what is lost", len(said) == 1 and os.path.basename(first.path) in said[0] and "earlier backup" in said[0]
      and "Any changes you have made on this device since " + backups.day(first.made).replace("Today", "today").replace("Yesterday", "yesterday") + " will be lost." in said[0], said)
check("... No: nothing happens, Settings stays", web.prefs.isVisible() and decks() == {"Botany", "Geology", "Zoology", "Virology"} and not backups._chosen.path)
box.answers = [False, False]
restore_row = web.row("Restore…")
restore_row.tap()
restore_row.tap()
web.pump(0.6)
check("... tapped twice: one question", len(box.said) == 1, len(box.said))
box.take()
kept_after = backups.backups()
opened = []
aqt.gui_hooks.profile_did_open.append(lambda: opened.append(1))
box.answers = [True]
web.tap("Restore…")
came = wait(15, lambda: opened and main135.idle(mw))
rest()
said = box.take()
check("... Yes: the collection of the backup, at the deck list", came and decks() == {"Botany", "Geology"} and mw.state == "deckBrowser" and mw.isVisible(), (came, decks(), mw.state))
check("... which shows its decks only", "Geology" in mw.web.html and "Zoology" not in mw.web.html and "Virology" not in mw.web.html)
check("... Settings closed on the way", aqt.dialogs._dialogs["Preferences"][1] is None and not [w for w in app.topLevelWidgets() if w.isVisible() and w is not mw],
      [w for w in app.topLevelWidgets() if w.isVisible()])
check("... Anki said that automatic sync is off, and it is", len(said) == 2 and "syncing" in said[1] and mw.restoring_backup and not mw._can_sync_unattended(), said)
check("... the next sync asks which side to keep", mw.col.schema_changed())
check("... no backup is touched", {b.path for b in kept_after} <= {b.path for b in backups.backups()}, len(backups.backups()))
from kioku.custom.decks.deckfacts import facts  # noqa: E402

check("... nor does the kit keep the old collection", facts.col in (None, mw.col), facts.col)
check("... nothing for Undo", undo.newest() is None, undo.newest())
web.open()
web.tap("Sync and Backups", 0.4)
check("Settings again: the group as it is now", backups.day(backups.found()[0].made) in web.row("Last Backup").inner_text())
close()

# with a card on the screen, and while something of Anki's runs
older = backups.found()[0]
did = add("Physics")
mw.col.decks.set_current(did)
mw.moveToState("review")
wait(1)
check("a review is open", mw.state == "review" and mw.reviewer.card is not None)
opened.clear()
box.answers = [True]
going, hold = [], threading.Event()
QueryOp(parent=mw, op=lambda _col: hold.wait(8), success=going.append).run_in_background()  # (a sync counts as this does)
backups.restore_soon(older)
wait(1.2)
check("while Anki is busy it waits", mw.col is not None and not opened and len(box.said) == 2, (mw.col, opened, box.said))
backups.restore_soon(backups.backups()[-1])
wait(0.5)
check("... and another isn't asked about meanwhile", len(box.said) == 2, box.said)
hold.set()
came = wait(15, lambda: opened and main135.idle(mw))
rest()
box.take()
check("... then the backup, out of the review at the deck list", came and "Physics" not in decks() and mw.state == "deckBrowser" and mw.reviewer.card is None
      and "Physics" not in mw.web.html, (came, decks(), mw.state))
add("Physics", 1)
mw.col.decks.set_current(mw.col.decks.id("Physics"))
mw.moveToState("review")
wait(0.6)
check("... and reviews go on as ever", mw.state == "review" and mw.reviewer.card is not None and mw.reviewer.card.note()["Front"] == "Physics 0")
mw.moveToState("deckBrowser")
rest()

# an old one, which Anki tidies away with the backup it makes as the collection closes
oldest = dated(3000 * DAY)
shutil.copyfile(older.path, oldest)
os.utime(oldest, (time.time() - 3000 * DAY,) * 2)
add("Optics")
mw.restoring_backup = False  # (as after a start: it is off until then)
limits = mw.col.get_preferences()
limits.backups.daily = limits.backups.weekly = limits.backups.monthly = limits.backups.minimum_interval_mins = 0
mw.col.set_preferences(limits)
opened.clear()
box.answers = [True]
put_in_place = importing.import_collection_package_op


tidied = []


def slowly(mw_, path, success, fails=False):  # (Anki's backup is done before the file is read, as it may be on a phone)
    mw.backend.await_backup_completion()
    tidied.append(not os.path.exists(oldest))
    if not fails:
        return put_in_place(mw_, path, success)

    def full(_col):
        raise OSError("No space left on device")

    return QueryOp(parent=mw_, op=full, success=success)


def restored(path, fails):
    """What was said on the way."""
    opened.clear()
    box.answers = [True]
    with mock.patch.object(importing, "import_collection_package_op", partial(slowly, fails=fails)):
        backups.restore(next(b for b in backups.backups() if b.path == path))
        came = wait(15, lambda: opened and main135.idle(mw))
    rest()
    wait(3, lambda: not os.path.exists(backups._held()))
    return box.take() if came else None


now = decks()
box.answers = [True]
with mock.patch.object(mw, "closeAllWindows"):  # (a note half written in Add, and Keep Editing)
    backups.restore(next(b for b in backups.backups() if b.path == oldest))
check("confirmed and then called off: nothing has happened", len(box.take()) == 2 and decks() == now and os.path.exists(oldest))
wait(0.1)  # (Anki's next window would be the closed one's)
box.answers = [False]
with mock.patch.object(mw.media_syncer, "is_syncing", return_value=True):  # (which can go on for minutes)
    backups.restore(next(b for b in backups.backups() if b.path == oldest))
check("... and Restore… asks again, also while pictures and audio are synced", len(box.take()) == 1 and decks() == now)
wait(0.1)
listed = [os.path.basename(b.path) for b in backups.backups()]
box.answers = [True]
with mock.patch("os.link", side_effect=OSError("no second names here")), mock.patch.object(mw, "closeAllWindows"):
    backups.restore(next(b for b in backups.backups() if b.path == oldest))
box.take()
check("... called off where a file can't have a second name: it is still in Settings' list", [os.path.basename(b.path) for b in backups.backups()] == listed, listed)
wait(0.1)
box.answers = [False]
backups.restore(next(b for b in backups.backups() if os.path.basename(b.path) == os.path.basename(oldest)))
asked = len(box.take()) == 1
wait(3, lambda: not os.path.exists(backups._held()))
check("... from where it is asked about again, and No puts it in its place", asked and os.path.exists(oldest) and not os.path.exists(backups._held()))
wait(0.1)
said = restored(oldest, fails=True)
check("... and Restore… asks again", said and "Replace" in said[0], said)
check("no space for it, after Anki has tidied it away: said, the collection is as it was", tidied == [True] and said and "No space" in said[-1]
      and "Optics" in now and decks() == now, (tidied, said, decks()))
check("... and the backup is in its place again", oldest in [b.path for b in backups.backups()] and not os.path.exists(backups._held()), os.listdir(FOLDER))
if not os.path.exists(oldest):  # (without the change: for what follows)
    shutil.copyfile(older.path, oldest)
    os.utime(oldest, (time.time() - 3000 * DAY,) * 2)
mw.restoring_backup = False
add("Genetics")
said = restored(oldest, fails=False)
check("one that Anki tidies away meanwhile is restored all the same", tidied == [True, True] and decks() == {"Botany", "Geology", "Zoology", "Virology"}
      and said and len(said) == 2, (tidied, decks(), said))
check("... and is still there to restore again, nothing else left behind", os.path.exists(oldest) and not os.path.exists(backups._held()), os.listdir(FOLDER))


def again():
    """The profile closed and opened, without a backup, as at a start."""
    opened.clear()
    mw.restoring_backup = True
    mw.unloadProfile(mw.loadProfile)
    wait(15, lambda: opened and main135.idle(mw))
    rest()
    mw.restoring_backup = True


if not os.path.exists(oldest):
    shutil.copyfile(older.path, oldest)
backups._hold(oldest)
if os.path.exists(oldest):
    os.remove(oldest)
again()
wait(3, lambda: not os.path.exists(backups._held()))
check("Kioku closed in the middle, the file tidied away: back in its place at the next start", os.path.exists(oldest) and not os.path.exists(backups._held()))
if not os.path.exists(oldest):
    shutil.copyfile(older.path, oldest)
backups._hold(oldest)
again()
wait(3, lambda: not os.path.exists(backups._held()))
check("... and one that is still there stays, once", os.path.exists(oldest) and not os.path.exists(backups._held()))
if not os.path.exists(oldest):
    shutil.copyfile(older.path, oldest)
backups._hold(oldest)
written, wait_for_it = threading.Event(), mw.backend.await_backup_completion


thinning, thinned = threading.Lock(), []


def late():  # (a large collection: Anki's backup is still written as the profile opens, and thins the old ones then)
    written.wait(8)
    with thinning:  # (that one backup thins them once, however many wait for it)
        if not thinned:
            thinned.append(True)
            os.remove(oldest)
    wait_for_it()


with mock.patch.object(mw.backend, "await_backup_completion", late, create=True):
    getattr(backups, "_opened", backups._let_go)()
    wait(0.4)
    check("Anki still writes its backup as the profile opens: the held one is kept until then", os.path.exists(backups._held()))
    box.answers = [False]
    backups.restore(next(b for b in backups.backups() if b.path != oldest))
    wait(0.4)
    check("... also when another one is asked about meanwhile", len(box.take()) == 1 and os.path.exists(os.path.join(backups._held(), os.path.basename(oldest))))
    written.set()
    wait(3, lambda: not os.path.exists(backups._held()))
check("... and is the last of it, back in its place", os.path.exists(oldest) and not os.path.exists(backups._held()))
if not os.path.exists(oldest):
    shutil.copyfile(older.path, oldest)
with mock.patch("os.link", side_effect=OSError("no second names here")):
    box.answers = [False]
    backups.restore(next(b for b in backups.backups() if b.path == oldest))
wait(3, lambda: not os.path.exists(backups._held()))
check("... also where a file can't have a second name", len(box.take()) == 1 and os.path.exists(oldest) and not os.path.exists(backups._held()))
box.answers = [False]
backups.restore(backups.Backup(os.path.join(backups._held(), os.path.basename(oldest)), time.time(), 1))
wait(3, lambda: not os.path.exists(backups._held()))
said = box.take()
check("one that Settings listed where it was held, and that is back since: asked about", len(said) == 1 and "Replace" in said[0] and os.path.exists(oldest), said)
os.remove(oldest)
add("Physics", 1)

# files that don't do
now = decks()
bad = [dated(30, whole=False), made("empty.colpkg")]
with zipfile.ZipFile(bad[1], "w") as z:
    z.writestr("notes.txt", b"x")
for path, what in zip(bad, ("cut short", "without a collection")):
    backups.restore(backups.Backup(path, time.time(), 1))
    said = box.take()
    wait(0.1)  # (Anki's next window would be the closed one's)
    check(f"a file {what}: said, nothing asked", said == [backups.BROKEN] and decks() == now, (said, decks(), now))
opened.clear()
looks_whole = dated(20)  # (a package in form, with rubbish for a collection)
box.answers = [True]
backups.restore(backups.Backup(looks_whole, time.time(), 1))
came = wait(15, lambda: opened and main135.idle(mw))
rest()
said = box.take()
check("one that fails half way: said, and the collection is as it was", came and len(said) == 3 and decks() == now and mw.state == "deckBrowser" and mw.col.db.scalar("pragma integrity_check") == "ok", (came, said, decks()))
with mock.patch("aqt.utils.QFileDialog") as dialog:
    dialog.return_value.exec.return_value = False
    mw.onOpenBackup()
    check("Anki's own Open Backup still asks for its file", dialog.called and not box.take() and decks() == now)
for path in (*bad, looks_whole):
    os.remove(path)

# --- by its widgets, in Kioku's tabs too -----------------------------------------------------------------------------------
webprefs._s.update(test=False, host=None)
main135.stand_in(ui39.WebStub)
config.save({"web_settings": False})
reads.clear()
mw.onPrefs()
wait(0.4)
prefs = aqt.dialogs._dialogs["Preferences"][1]
check("widgets: Settings opens without a look at the folder", prefs is not None and not reads, reads)
prefs.kioku_phone.go("Start and Sync")
wait(0.8)
body = prefs.kioku_nav.tabs.currentWidget()
labels = [w.text() for w in body.findChildren(QLabel) if w.isVisible()] + [w.text() for w in body.findChildren(QPushButton) if w.isVisible()]
newest = backups.found()[0]
check("widgets: the same group, filled", f"{backups.day(newest.made)}, {backups.size(newest.size)}" in labels and set(GROUP) <= set(labels), labels)
go_on = next(w for w in body.findChildren(QPushButton) if (w.accessibleName() or "").startswith("Restore or Share"))
check("widgets: what VoiceOver says of its last row", go_on.accessibleName() == f"Restore or Share, {len(backups.backups())}", go_on.accessibleName())
go_on.click()
wait(0.8)
listed = prefs.kioku_nav.tabs.currentWidget()
buttons = [w for w in listed.findChildren(QPushButton) if w.isVisible()]
check("widgets: the list", [w.accessibleName() for w in buttons] == [f"{backups.day(b.made)}, {backups.size(b.size)}" for b in backups.backups()], [w.accessibleName() for w in buttons])
prefs.kioku_nav.search.entries = None
found = [e.title for e in prefs.kioku_nav.search.index()]
check("widgets: ... which the search leaves out", "Last Backup" in found and not [t for t in found if re.match(r"(Today|Yesterday) \d", t)], found)
buttons[0].click()
wait(0.8)
page = prefs.kioku_nav.tabs.currentWidget()
actions = {w.text(): w for w in page.findChildren(QPushButton) if w.isVisible()}
check("widgets: a backup's page", list(actions) == ["Share", "Restore…"] and actions["Restore…"].property("kcDanger") is True, list(actions))
shared.clear()
actions["Share"].click()
check("widgets: Share", [p for p, _n in shared] == [backups.backups()[0].path])
check("left: the group looks no more", (reads.clear(), wait(1.3), reads)[2] == [], len(reads))
close()
config.save({"one_list": False})
mw.onPrefs()
wait(0.3)
prefs = aqt.dialogs._dialogs["Preferences"][1]
texts = [w.text() for w in prefs.findChildren(QLabel)]
check("without the one list: Anki's page says where they are", "To restore or share a backup, go to Phone › Start and Sync." in texts)
prefs.kioku_phone.go("Start and Sync")
wait(0.6)
shown = prefs.kioku_nav.tabs.currentWidget()
check("... and there they are", set(GROUP) <= {w.text() for w in shown.findChildren(QLabel) + shown.findChildren(QPushButton)})
close()
config.save({"ankimobile": False})
mw.onPrefs()
wait(0.3)
prefs = aqt.dialogs._dialogs["Preferences"][1]
tab = prefs.kioku_phone
check("Kioku's tabs: the rows are on Phone", tab.nav is None and set(GROUP) <= {w.text() for w in tab.scroll.findChildren(QLabel) + tab.scroll.findChildren(QPushButton)})
prefs.form.tabWidget.setCurrentWidget(tab.scroll)
wait(0.5)
check("... and filled there", f"{backups.day(newest.made)}, {backups.size(newest.size)}" in [w.text() for w in tab.scroll.findChildren(QLabel)])
from kioku.custom.ui import menus  # noqa: E402

lists, plain_show = [], menus.show
menus.show = lambda parent, items, pos, **k: lists.append(items)
next(w for w in tab.scroll.findChildren(QPushButton) if (w.accessibleName() or "").startswith("Restore or Share")).click()
menus.show = plain_show
check("... where Restore or Share is a menu", len(lists) == 1 and [d[0] for d in lists[0][0][1]] == ["Share", "Restore…"], lists)
close()

# the share sheet that doesn't come
sharesheet._s["native"] = None
backups.share(backups.found()[0])
check("no share sheet: where the file is", ["Files app" in t and "backups" in t for t in box.take()] == [True])

ran = subprocess.run([sys.executable, os.path.abspath(__file__), "--sheet"], capture_output=True, text=True)
print(ran.stdout, end="")
check("iOS's share sheet, over the stand-in for Apple's runtime", ran.returncode == 0 and "ok   share" in ran.stdout, ran.stderr[-1500:])
web94.stop()
end()
