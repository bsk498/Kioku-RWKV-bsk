"""-123: what the review of the whole kit found (CHANGELOG.md, -123): the opening screen, the add-ons' windows, Battery Use after a time
away, the spare Settings page. (Browse's part is t123_browse.py, the review limit's t41.py, the answer buttons' with Profiling on t70_energy.py.)

    KIOKU_APP=… KIOKU_REAL=… python3 t123.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, KIT]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.addons  # noqa: E402
import aqt.forms  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QCheckBox, QDialogButtonBox, QLineEdit, QSpinBox, Qt, QTimer  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.usage import monitor as M, readings  # noqa: E402
from kioku.custom.bars import batteryicon  # noqa: E402
from kioku.custom.bars import phone
from kioku.custom.settings import webprefs  # noqa: E402
from kioku.custom.system import opening, openingscreen  # noqa: E402

mw = env.mw


def wait(ms):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.004)


# --- the opening screen: the chosen icon -------------------------------------------------------------------------------------------
# (laid out as in the app: Kioku's folder has no __init__.py there, so it has no __file__ either)
top = tempfile.mkdtemp()
try:
    app = os.path.join(top, "Kioku.app", "app", "kioku")
    os.makedirs(app)
    shutil.copytree(os.path.join(KIT, "custom"), os.path.join(app, "custom"), ignore=shutil.ignore_patterns("__pycache__"))
    for name in os.listdir(os.path.join(KIT, "appicons")):
        shutil.copy(os.path.join(KIT, "appicons", name), os.path.join(top, "Kioku.app"))
    out = subprocess.run([sys.executable, "-c", """
import sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import kioku
from kioku.custom.system import appicon, opening
import os
print(getattr(kioku, "__file__", None), all(os.path.isfile(opening._bundle_file(appicon.picture(n))) for n in ("anki", "anki_dark", "kioku_dark")))
""", os.path.join(top, "Kioku.app", "app"), os.path.join(os.environ["KIOKU_REAL"], "site")], capture_output=True, text=True,
                         env={**os.environ, "QT_QPA_PLATFORM": "offscreen", "PYTHONDONTWRITEBYTECODE": "1"})
    check("the opening screen finds the chosen icon's picture in the app as it is on the phone", out.stdout.split() == ["None", "True"],
          (out.stdout, out.stderr[-600:]))
finally:
    shutil.rmtree(top, ignore_errors=True)

# --- the opening screen: the sync at the start ----------------------------------------------------------------------------------------
from aqt.progress import ProgressManager  # noqa: E402

check("Anki's progress window is patched", getattr(ProgressManager._showWin, "__wrapped__", None) is not None)
mw.inMainThread = lambda: True


def start(sync_ms, pages_ms):
    """A start with a sync that takes sync_ms; its pages are done after pages_ms. What was seen, in ms since the screen came."""
    mw.web, mw.toolbarWeb = types.SimpleNamespace(_domDone=False), types.SimpleNamespace(_domDone=False)
    seen, manager = {}, ProgressManager(mw)
    manager._set_busy_cursor = manager._restore_cursor = lambda: None
    w = opening.show()
    t0 = time.monotonic()
    opening._state("deckBrowser", "startup")
    manager.start(immediate=True, label="Syncing", parent=mw)

    def done():
        mw.web._domDone = mw.toolbarWeb._domDone = True

    QTimer.singleShot(pages_ms, done)
    QTimer.singleShot(sync_ms, manager.finish)
    while time.monotonic() - t0 < max(sync_ms, pages_ms, openingscreen.MIN_MS) / 1000 + 1.6:
        QApplication.processEvents()
        time.sleep(0.004)
        now = (time.monotonic() - t0) * 1000
        box = manager._win is not None and manager._win.isVisible()
        if opening._screen is None:
            seen.setdefault("gone", now)
        elif box:
            seen["over"] = now  # (the box while the screen is up)
        if box:
            seen.setdefault("box", now)
        elif "box" in seen:
            seen.setdefault("closed", now)
    seen["why"] = w.reason
    return seen


seen = start(2600, 500)
check("a sync at the start leaves the opening screen up until the pages are done", seen["why"] == "ready" and seen["gone"] > 500, seen)
check("...and its box comes once that has gone, for as long as the sync goes on", "over" not in seen and seen["gone"] - 5 <= seen.get("box", 0)
      < seen["gone"] + 150 and "closed" in seen, seen)
check("...the screen goes soon after the pages, not at 2 s", seen["gone"] < 1700, seen)
seen = start(300, 500)
check("a sync that is over first shows no box", "box" not in seen and seen["why"] == "ready", seen)
mw.show()
mw.activateWindow()
wait(50)
manager = ProgressManager(mw)
manager._set_busy_cursor = manager._restore_cursor = lambda: None
manager.start(immediate=True, label="Syncing", parent=mw)
wait(250)
check("later on, a sync's box comes at once, as before", manager._win is not None and manager._win.isVisible())
manager.finish()
wait(700)
del mw.web, mw.toolbarWeb

# --- Add-ons ----------------------------------------------------------------------------------------------------------------------------
aqt.forms.addonconf
ui39.stub_web_views()
folder = mw.pm.addonFolder()
DEFAULTS = {"show": True, "tint": True, "size": 12, "name": "default"}


def addon(name, title, config=None, own=None):
    path = os.path.join(folder, name)
    os.makedirs(path, exist_ok=True)
    open(os.path.join(path, "__init__.py"), "w").close()
    with open(os.path.join(path, "meta.json"), "w") as f:
        json.dump({"name": title, **({"config": own} if own else {})}, f)
    with open(os.path.join(path, "config.json"), "w") as f:
        json.dump(config or {"a": True}, f)


for i in range(22):
    addon(f"100000{i:02d}", f"Add-on {i:02d}")
mgr = mw.addonManager = aqt.addons.AddonManager(mw)
dialog = aqt.addons.AddonsDialog(mgr)
env.settle()
page = lambda: dialog._kc_addons.page.scroll  # noqa: E731
bar = page().verticalScrollBar()
check("22 add-ons need scrolling", bar.maximum() > 300, bar.maximum())
bar.setValue(300)
before = page()
next(c for c in before.findChildren(QCheckBox) if c.accessibleName().startswith("Add-on 09")).click()
now = page().verticalScrollBar().value()
env.settle()
check("Add-ons: a switch leaves the list where it was", page() is not before and now == page().verticalScrollBar().value() == 300,
      (now, page().verticalScrollBar().value()))
dialog.close()
env.settle()


def config(typed="", no_focus=False):
    """Restore Defaults in an add-on's form, with something typed in a field or not: what the form shows, and what is there after
    one more switch and Save."""
    addon("1000001", "Sample", DEFAULTS, {"show": False, "tint": True, "size": 40, "name": "mine"})
    dialog = aqt.addons.AddonsDialog(mgr)
    env.settle()
    at = next(i for i, a in enumerate(dialog.addons) if a.dir_name == "1000001")
    dialog.form.addonList.setCurrentRow(at)
    dialog._onAddonSelectionChanged()
    dialog.onConfig()
    env.settle()
    editor = next(w for w in QApplication.topLevelWidgets() if isinstance(w, aqt.addons.ConfigEditor) and w.isVisible())
    shown = lambda kind: editor._kc_form.page.scroll.findChildren(kind)  # noqa: E731
    if typed:
        field = next(e for e in shown(QLineEdit) if e.objectName() != "qt_spinbox_lineedit")
        editor.activateWindow()
        field.setFocus()
        env.settle()
        QTest.keyClicks(field, typed)
    button = editor.form.buttonBox.button(QDialogButtonBox.StandardButton.RestoreDefaults)
    if no_focus:
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    QTest.mouseClick(button, Qt.MouseButton.LeftButton)
    env.settle()
    form = [c.isChecked() for c in shown(QCheckBox)], [s.value() for s in shown(QSpinBox)]
    text = json.loads(editor.form.editor.toPlainText())
    shown(QCheckBox)[1].click()
    env.settle()
    editor.accept()
    env.settle()
    dialog.close()
    env.settle()
    return form, text, mgr.getConfig("1000001")


form, text, kept = config()
check("Restore Defaults: the form shows them", form == ([True, True], [12]), form)
check("...and one more switch keeps the others", kept == {**DEFAULTS, "tint": False} or kept == {**DEFAULTS, "show": False}, kept)
form, text, kept = config("X", True)
check("...also with something just typed in a field", text == DEFAULTS and kept["size"] == 12 and kept["name"] == "default", (text, kept))

# --- Battery Use: the time in front ------------------------------------------------------------------------------------------------------------
m = M.monitor


def used(*parts):
    """parts: (minutes in front, % an hour) or ("away", minutes, the level's change in %)."""
    t, level, points = 0, 0.9, []
    for p in parts:
        if p[0] == "away":
            t, level = t + p[1], level + p[2] / 100
            continue
        for _ in range(p[0]):
            points.append((t, level))
            t, level = t + 1, level - p[1] / 6000
    m.fast.clear()
    m.minutes.clear()
    for at, level in points:
        m.minutes.append(readings.Sample(time.time() - (points[-1][0] - at) * 60, 5, 200, round(level, 2), False, False, 0))
    return m.drain_per_hour()


near = lambda v: v is not None and 16 <= v <= 23  # noqa: E731  (the level has whole per cents)
check("Battery Use: 20 % an hour reads so", near(used((40, 20))), used((40, 20)))
got = used((20, 20), ("away", 360, -6), (15, 20))
check("...after six hours away as well", near(got), got)
got = used((20, 20), ("away", 120, 30), (30, 20))
check("...and after a charge while away", near(got), got)
for name, parts in {"fifteen minutes away": ((30, 20), ("away", 15, -0.5), (25, 20)), "a charge while away": ((30, 20), ("away", 15, 10), (25, 20)),
                    "short spells": ((10, 20), ("away", 5, 0), (10, 20), ("away", 5, 3), (10, 20), ("away", 4, -1), (10, 20))}.items():
    used(*parts)
    line = [v for _t, v in m.drain_series()][-parts[-1][0]:]
    check(f"...the graph says the same: {name}", all(v is not None and 14 <= v <= 26 for v in line), line)
# with a figure in the pill that reads no battery itself (CPU): the readings each 5 s take the level kept from the last minute
level = [0.80]
reading, phone.battery = phone.battery, lambda *_a: (level[0], 1, False)
kept = readings.sys, readings.memory_mb, readings.thermal
readings.sys, readings.memory_mb, readings.thermal = types.SimpleNamespace(platform="ios"), lambda: 200.0, lambda: 0
m.fast.clear()
m.minutes.clear()
readings.forget_battery()
m.sample("minute")
m.sample("fast")
was = m.fast[-1].level
level[0] = 0.70  # (six hours later)
m.restart(True)
m.sample("fast")
first = m.fast[-1].level
m.sample("minute")
check("back after a time away: no reading says the level from before it", was == 0.8 and first in (None, 0.7) and m.minutes[-1].level == 0.7,
      (was, first, m.minutes[-1].level))
phone.battery = reading
readings.sys, readings.memory_mb, readings.thermal = kept
m.fast.clear()
m.minutes.clear()

# --- the spare Settings page ----------------------------------------------------------------------------------------------------------------------
made, timers = [], []
make = webprefs.make
webprefs._s.update(test=True, host=None)
webprefs.make = lambda *a: made.append(1)
import aqt.qt  # noqa: E402

shot = aqt.qt.QTimer.singleShot


class Timer(aqt.qt.QTimer):
    @staticmethod
    def singleShot(ms, fn):  # noqa: N802
        timers.append(ms)
        shot(30, fn)


aqt.qt.QTimer = Timer
webprefs.install()  # (once more, with the timer above)
opened = gui_hooks.profile_did_open._hooks[-1]
changed = gui_hooks.state_did_change._hooks[-1]
mw.state = "review"
opened()
wait(400)
check("a review five seconds after the start: no page made in it, and no timer again and again", not made and len(timers) == 1, (made, timers))
mw.state = "deckBrowser"
changed("deckBrowser", "review")
wait(150)
check("...the page is made once the review is over", len(made) == 1 and len(timers) == 2, (made, timers))
mw.state = "review"
changed("review", "deckBrowser")
mw.state = "deckBrowser"
changed("deckBrowser", "review")
wait(100)
check("...and that was that", len(made) == 1 and len(timers) == 2, (made, timers))
aqt.qt.QTimer = Timer.__mro__[1]
webprefs.make = make
webprefs._s.update(test=False)

bad = [line for line in ui39.LOG.getvalue().splitlines() if line.startswith("ERROR") and "toast" not in line]
check("no errors in the log", not bad, bad[:5])
print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
