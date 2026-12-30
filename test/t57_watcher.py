"""-57: eventfilter.py takes Kioku 0.2.14's review-redraw watcher into its one
app-wide event filter.

Kioku 0.2.14 (issue #41) adds kioku.reviewredraw._Watcher, a Python event
filter on the application made at main_window_did_init as a child of the main
window and kept nowhere else. Left installed, it runs in Python for every Qt
event in the app; it only acts on Hide.

Runs Kioku's real reviewredraw.py (from the app or Kioku's repo) under real
PyQt6 offscreen, with stand-ins for aqt, kioku.webengine and kioku.windows.

    python3 t57_watcher.py <kit custom/ folder> <folder holding reviewredraw.py>

Checks: the watcher is found and merged; it no longer sees other events; a
Hide still reaches it and the held card redraw still runs; the merge is
idempotent; turning speed off puts the watcher back; without the watcher
(build 19 and older) the others merge as before.
"""

from __future__ import annotations

import functools
import os
import shutil
import sys
import tempfile
import textwrap

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

KIT = os.path.abspath(sys.argv[1])
KIOKU_SRC = os.path.abspath(sys.argv[2])
WITH_WATCHER = "--no-watcher" not in sys.argv

root = tempfile.mkdtemp(prefix="t57_")
pkg = os.path.join(root, "aqt")
os.makedirs(pkg)
with open(os.path.join(pkg, "__init__.py"), "w") as f:
    f.write("mw = None\nfrom . import gui_hooks\n")
with open(os.path.join(pkg, "gui_hooks.py"), "w") as f:
    f.write(textwrap.dedent("""
        main_window_did_init = []
        profile_did_open = []
        state_did_change = []
        webview_will_set_content = []
    """))
with open(os.path.join(pkg, "qt.py"), "w") as f:
    f.write("from PyQt6.QtCore import *\nfrom PyQt6.QtWidgets import *\nfrom PyQt6 import sip\n")
with open(os.path.join(pkg, "reviewer.py"), "w") as f:
    f.write(textwrap.dedent("""
        import enum

        class RefreshNeeded(enum.Enum):
            NOTE_TEXT = 1
            QUEUES = 2

        class Reviewer:
            def __init__(self, mw):
                self.mw = mw
                self._refresh_needed = None
                self.redraws = 0

            def refresh_if_needed(self):
                if self._refresh_needed is not None:
                    self.redraws += 1
                    self._refresh_needed = None

            def op_executed(self, changes, handler, focused):
                return focused
    """))
kio = os.path.join(root, "kioku")
os.makedirs(kio)
open(os.path.join(kio, "__init__.py"), "w").close()
with open(os.path.join(kio, "windows.py"), "w") as f:
    f.write('OWN_MARGINS = "kioku_own_margins"\n_manager = None\n')
with open(os.path.join(kio, "webengine.py"), "w") as f:
    f.write(textwrap.dedent("""
        from aqt.qt import QEvent, QObject

        class _PopupWatcher(QObject):
            seen = 0

            def eventFilter(self, obj, event):
                if event is not None and event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
                    type(self).seen += 1
                return False

        _window_order = None
        _popup_watcher = None

        def front_window():
            return None
    """))
if WITH_WATCHER:
    shutil.copy(os.path.join(KIOKU_SRC, "reviewredraw.py"), kio)
shutil.copytree(KIT, os.path.join(kio, "custom"), ignore=shutil.ignore_patterns("__pycache__"))
sys.path.insert(0, root)

from aqt.qt import QApplication, QEvent, QMainWindow, QTimer, QWidget  # noqa: E402

import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.reviewer import RefreshNeeded, Reviewer  # noqa: E402

app = QApplication([])
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(("ok  " if ok else "FAIL"), name, detail)


class FakePM:
    meta: dict = {}


class FakeMW(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.pm = FakePM()
        self.state = "deckBrowser"
        self.reviewer = Reviewer(self)


import kioku.webengine as webengine  # noqa: E402

webengine._popup_watcher = webengine._PopupWatcher(app)
app.installEventFilter(webengine._popup_watcher)

calls = {"all": 0, "hide": 0}
if WITH_WATCHER:
    from kioku import reviewredraw

    original = reviewredraw._Watcher.eventFilter

    @functools.wraps(original)
    def counted(self, obj, evt):  # type: ignore[no-untyped-def]
        calls["all"] += 1
        if evt is not None and evt.type() == QEvent.Type.Hide:
            calls["hide"] += 1
        return original(self, obj, evt)

    reviewredraw._Watcher.eventFilter = counted
    reviewredraw.apply()

mw = FakeMW()
aqt.mw = mw
for hook in list(gui_hooks.main_window_did_init):
    hook()

from kioku.custom.system import eventfilter  # noqa: E402


def churn(n: int = 400) -> None:
    """Events of types none of the filters handle."""
    w = QWidget()
    for _ in range(n):
        app.sendEvent(w, QEvent(QEvent.Type.User))
    w.deleteLater()


def settle() -> None:
    for _ in range(5):
        app.processEvents()


if WITH_WATCHER:
    churn()
    before = calls["all"]
    check("watcher installed by Kioku runs for every event", before >= 400, f"{before} calls")

eventfilter.apply()
names = [type(o).__name__ for o in eventfilter._one.taken]
if WITH_WATCHER:
    check("watcher found and merged", "_Watcher" in names, str(names))
    check("Kioku's popup watcher merged too", "_PopupWatcher" in names, str(names))

    calls["all"] = 0
    churn()
    check("merged watcher sees no other events", calls["all"] == 0, f"{calls['all']} calls")

    # the held redraw: a full-screen window over the review, then closed
    mw.state = "review"
    mw.show()
    cover = QWidget()
    cover.setProperty("kioku_own_margins", True)
    cover.show()
    settle()
    mw.reviewer._refresh_needed = RefreshNeeded.NOTE_TEXT
    mw.reviewer.refresh_if_needed()
    check("redraw held while the window covers the review", mw.reviewer.redraws == 0)
    calls["hide"] = 0
    cover.hide()
    settle()
    check("Hide reaches the merged watcher", calls["hide"] >= 1, f"{calls['hide']} Hide calls")
    check("card redrawn once the window closed", mw.reviewer.redraws == 1,
          f"{mw.reviewer.redraws} redraws")

    eventfilter.apply()
    eventfilter.apply()
    once = [type(o).__name__ for o in eventfilter._one.taken].count("_Watcher")
    check("merge is idempotent", once == 1, f"{once} entries")
    hide_routes = eventfilter._one.routes.get(QEvent.Type.Hide, [])
    watchers = [h for h in hide_routes if type(getattr(h, "__self__", None)).__name__ == "_Watcher"]
    check("one Hide route for the watcher", len(watchers) == 1, f"{len(watchers)}")

    eventfilter._give_back(app)
    calls["all"] = 0
    churn()
    check("speed off: Kioku's watcher back as it was", calls["all"] >= 400, f"{calls['all']} calls")
    eventfilter.apply()
    calls["all"] = 0
    churn()
    check("speed on again: merged again", calls["all"] == 0, f"{calls['all']} calls")
else:
    check("no watcher (build 19 and older): nothing extra found", "_Watcher" not in names, str(names))
    check("no watcher: popup watcher still merged", "_PopupWatcher" in names, str(names))

failed = [r for r in results if not r[1]]
print(f"t57_watcher: {len(results) - len(failed)}/{len(results)} passed"
      + ("" if WITH_WATCHER else " (without the watcher)"))
shutil.rmtree(root, ignore_errors=True)
sys.exit(1 if failed else 0)
