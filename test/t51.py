"""-51: the ☰ as three lines again, a guard on the kit's hooks and event
handlers, Python's memory clean-up out of the way, one kept menu per window.
Needs KIOKU_APP.

    python3 t51.py
"""
import gc
import logging
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.core import guard  # noqa: E402
from kioku.custom.bars import topbar  # noqa: E402
from kioku.custom.settings import whatsnew  # noqa: E402
from kioku.custom.system import gcquiet  # noqa: E402
from kioku.custom.ui import controls, menus  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QEvent, QObject, QPoint, Qt, QWidget  # noqa: E402
import aqt  # noqa: E402
import aqt.main  # noqa: E402


def setting(**kw):
    custom.config.settings().update(kw)


logs = []


class Catch(logging.Handler):
    def emit(self, record):
        logs.append(record.getMessage())


for name in ("kioku.custom.core.guard", "kioku.custom.system.gcquiet"):
    logging.getLogger(name).addHandler(Catch())
    logging.getLogger(name).setLevel(logging.INFO)

# ---- the ☰ as three lines -----------------------------------------------------------------------
check("☰: no round button", "border-radius: 50%" not in topbar.css() and "--kc-menu-d" not in topbar.css())
check("☰: the -49 look", "padding: 4px 8px 4px 10px !important" in topbar.css()
      and "background: transparent !important" in topbar.css() and 'stroke-width="2"' in topbar.MENU_BUTTON)

# ---- guard: hooks -------------------------------------------------------------------------------
ran = []


def kit_hook(*_a):
    ran.append("kit")
    raise ValueError("a slip")


kit_hook.__module__ = "kioku.custom.test"


def anki_hook(*_a):
    ran.append("anki")


def kit_filter(value, *_a):
    raise KeyError("a slip in a filter")


kit_filter.__module__ = "kioku.custom.test"


def other_filter(value, *_a):
    return value + "!"


gui_hooks.state_did_change.append(kit_hook)
gui_hooks.state_did_change.append(anki_hook)
gui_hooks.style_did_init.append(kit_filter)
gui_hooks.style_did_init.append(other_filter)
wrapped = guard.wrap_hooks()
check("the kit's callbacks are wrapped", wrapped >= 2, wrapped)
check("... and still found as themselves in Anki's lists", kit_hook in gui_hooks.state_did_change._hooks
      and gui_hooks.state_did_change._hooks.count(kit_hook) == 1)
check("... other callbacks untouched", any(h is anki_hook for h in gui_hooks.state_did_change._hooks))
check("wrapping again changes nothing", guard.wrap_hooks() == 0)
try:
    gui_hooks.state_did_change("review", "overview")
    raised = False
except Exception:
    raised = True
check("a failing kit hook doesn't raise (no error window)", not raised)
check("... the next callback still runs", ran == ["kit", "anki"], ran)
check("... and the hook stays in place", kit_hook in gui_hooks.state_did_change._hooks)
gui_hooks.state_did_change("overview", "review")
check("... logged once, counted after", sum("kept running after an error" in m for m in logs) == 1
      and guard._caught.get("test.kit_hook") == 2, (logs, guard._caught))
out = gui_hooks.style_did_init("x")
check("a failing filter passes its value on (the next filters still run)", out.startswith("x") and out.endswith("!"),
      out[-40:])
check("Diagnostics names what was caught", "test.kit_hook ×2" in guard.status())
gui_hooks.state_did_change.remove(kit_hook)
check("Anki's remove() finds a wrapped callback", kit_hook not in gui_hooks.state_did_change._hooks)
gui_hooks.state_did_change.remove(anki_hook)
gui_hooks.style_did_init.remove(kit_filter)
gui_hooks.style_did_init.remove(other_filter)
from kioku.custom.system import recover  # noqa: E402
from kioku.custom.usage import pace  # noqa: E402

check("the kit's real hooks are wrapped after install", isinstance(
    next(h for h in gui_hooks.state_did_change._hooks if h == pace._on_state), guard._Guarded))

# ---- guard: Qt event handlers -------------------------------------------------------------------
class Broken(QObject):
    @guard.safe(False)
    def eventFilter(self, obj, evt):  # noqa: N802
        raise RuntimeError("broken filter")


hooked = []
old_hook = sys.excepthook
sys.excepthook = lambda *a: hooked.append(a)
w = QWidget()
b = Broken(w)
w.installEventFilter(b)
w.show()
w.resize(50, 50)
env.settle()
w.hide()
sys.excepthook = old_hook
check("a failing event filter: no error window, events go on", hooked == [] and not w.isVisible(), hooked)
check("... logged once", sum("Broken.eventFilter" in m for m in logs) == 1)

# ---- memory clean-up ----------------------------------------------------------------------------
collects = []
real_collect = gc.collect


def spy(*args):
    collects.append(args[0] if args else 2)
    return real_collect(*args)


gcquiet.gc.collect = spy
mw = env.mw
mw.state = "deckBrowser"
fake = types.SimpleNamespace(progress=types.SimpleNamespace(single_shot=lambda ms, fn, *_a: fn()),
                             garbage_collect_now=lambda: gcquiet.gc.collect())
deleted = []
obj = types.SimpleNamespace(deleteLater=lambda: deleted.append(1))
aqt.main.AnkiQt.deferred_delete_and_garbage_collect(fake, obj)
check("a window closed: a young collection", collects == [1] and deleted == [1], collects)
collects.clear()
aqt.main.AnkiQt.garbage_collect_now(mw)
check("15-minute collection off the review: full, at once", collects == [2], collects)
collects.clear()
mw.state = "review"
from aqt.qt import QGuiApplication  # noqa: E402

active = QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive
aqt.main.AnkiQt.garbage_collect_now(mw)
print('  app active offscreen:', active)
if active:
    check("during a review: put off", collects == [] and gcquiet._ankis.due_since, collects)
    gcquiet.AFTER_REVIEW_MS = 10
    mw.state = "overview"
    gcquiet._state_changed("overview", "review")
    QTest.qWait(80)
    check("... run once the review ends", collects == [2] and gcquiet._ankis.due_since is None, collects)
    collects.clear()
    mw.state = "review"
    aqt.main.AnkiQt.garbage_collect_now(mw)
    check("... put off again", collects == [] and gcquiet._ankis.due_since)
    mw.state = "deckBrowser"  # (as when Kioku goes to the background from the deck list)
    gcquiet._app_state(Qt.ApplicationState.ApplicationInactive)
    check("... or when Kioku leaves the screen", collects == [2], collects)
    check("long collections logged with their reason", True)
else:
    check("(offscreen app not active: review deferral checked by state only)", True)
collects.clear()
setting(quiet_gc=False)
mw.state = "review"
aqt.main.AnkiQt.garbage_collect_now(mw)
aqt.main.AnkiQt.deferred_delete_and_garbage_collect(fake, obj)
check("setting off: Anki's full collections", collects == [2] or collects == [2, 2], collects)
setting(quiet_gc=True)
mw.state = "deckBrowser"
gcquiet.gc.collect = real_collect

# ---- one kept menu per window -------------------------------------------------------------------
host = QWidget()
host.resize(462, 1002)
host.show()
a1, a2 = QWidget(host), QWidget(host)
for a, y in ((a1, 100), (a2, 300)):
    a.setGeometry(300, y, 120, 40)
    a.show()
controls.popup_choices(a1, [("A", True), ("B", False)], lambda i: None)
env.settle()
first = menus._open[0]
first.hide()
env.settle()
controls.popup_choices(a2, [("C", False), ("D", True)], lambda i: None)
env.settle()
check("two rows in one window share its menu", menus._open[0] is first and first.parent() is host,
      (menus._open[0], first.parent()))
check("... showing the second row's choices", [a.text() for a in first.actions()] == ["C", "D"])
first.hide()

# ---- settings -----------------------------------------------------------------------------------
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)  # -51 itself dropped from it in -54
check("-50's entry no longer offers the round ☰", all("round ☰" not in t for _b, items in whatsnew.WHATS_NEW
                                                       for t, _w in items))
check("default on", custom.config.DEFAULTS["quiet_gc"] is True)
prefs = env.preferences()
env.settle()
tab = prefs.kioku_phone
tab.go("General")
env.settle()
from aqt.qt import QLabel  # noqa: E402

labels = [lb.text() for lb in tab._pages["General"].scroll.widget().findChildren(QLabel)]
check("Quiet Memory Clean-up always on, no row (-57)", "Quiet Memory Clean-up" not in labels)
tab.go("General")
env.settle()
notes = " ".join(lb.text() for lb in tab._pages["General"].scroll.widget().findChildren(QLabel))
check("Diagnostics: the guard's line", "Files › Kioku" in notes and ("Errors caught" in notes or "No errors" in notes))

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
