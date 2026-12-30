"""-126, menus, title bars and alerts: a window's kept menu follows Menus and Alerts when it is
switched; a title bar's title and buttons after Windows is switched off and on again; a progress
window whose dressing fails still has a Cancel; an open alert follows a theme change with the shade
in use; the history check's own read is the answer when the kept one was wrong. Needs KIOKU_APP and
KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t126_menus.py
"""
import os
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0], os.environ.get("T126M_OUT") or tempfile.mkdtemp(prefix="t126m-"), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (the stand-in with Anki's windows and a collection; makes nothing with "none")

import aqt.utils as utils  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.progress import ProgressDialog  # noqa: E402
from aqt.qt import QApplication, QDialog, QDialogButtonBox, QLabel, QPoint, Qt, QVBoxLayout  # noqa: E402

import kioku.custom as custom  # noqa: E402
import kioku.windows as windows  # noqa: E402
from kioku.custom.system import history  # noqa: E402
from kioku.custom.ui import barbuttons, look as ui_look, menus, navbar  # noqa: E402
from kioku.custom.windows import alertpanel, progressbox  # noqa: E402

env, mw, col = ui43.env, ui43.mw, ui43.mw.col
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok " if ok else "FAIL ") + name + ("" if ok else f" {detail}"))
    if not ok:
        FAILS.append(name)


def pump(seconds=0.3):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


menus._wrap_menus()  # (what main_window_did_init does in the app)
mw._kc_menu = mw.toolbarWeb = mw.kioku_nav = None  # (the stand-in answers any other name with a mock)
mw.web = mw.bottomWeb = types.SimpleNamespace(  # (tone.py's shade)
    eval=lambda js: None, page=lambda: types.SimpleNamespace(setBackgroundColor=lambda colour: None))

# --- a window's kept menu, Menus and Alerts switched ------------------------------------------------------
host = QDialog()
host.setGeometry(0, 0, 393, 852)
host.show()
pump()


def open_menu():
    menus.show(host, [("One", lambda: None), ("Two", lambda: None)], QPoint(40, 200))
    pump(0.1)
    m = menus._open[0]
    look = m.property(ui_look.ROUND), m.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    m.hide()
    pump(0.1)
    return m, look


first, look = open_menu()
again, _look = open_menu()
check("a window's menu is kept between openings", again is first and look == (True, True), look)
custom.config.save({"round_menus": False})
_m, look = open_menu()
check("Menus and Alerts off: the window's next menu is the square one", look == (False, False), look)
custom.config.save({"round_menus": True})
_m, look = open_menu()
check("... and on again: the rounded one", look == (True, True), look)
host.close()

# --- a title bar, Windows switched off and on -------------------------------------------------------------
d = QDialog()
d.setWindowTitle("Browse (1 of 30 cards selected) and a good deal more than fits in the bar")
QVBoxLayout(d).addWidget(QLabel("(rows)"))
d.show()
pump()
bar = d.findChild(windows.TitleBar, windows.BAR_PROPERTY)
button = bar.add_action("Save", lambda: None)
pump()


def widths():
    """The label's width changes, as when the window turns or a button comes."""
    bar._right.setFixedWidth(bar._right.width() + 12)
    pump(0.1)
    return bar._title.text()


check("Windows on: a long title is cut to the bar, Save is a capsule", bar._title.text() != d.windowTitle()
      and button.property(barbuttons.CAPSULE) is True and button.maximumHeight() == 42, bar._title.text())
custom.config.save({"navbar": False})
navbar.apply_setting()
pump(0.1)
check("Windows off: the whole title, Kioku's own", bar._title.text() == d.windowTitle(), bar._title.text())
check("... Save is no capsule", not button.property(barbuttons.CAPSULE) and button.maximumHeight() > 1000,
      (button.property(barbuttons.CAPSULE), button.maximumHeight()))
d.setWindowTitle("Review")
pump(0.1)
got = widths()
check("... a new title stays when the bar's room changes (it went back to the old one)", got == "Review", got)
custom.config.save({"navbar": True})
navbar.apply_setting()
got = bar._title.text(), widths()
check("Windows on again: still the new title", got == ("Review", "Review"), got)
check("... Save is a capsule again", button.property(barbuttons.CAPSULE) is True and button.maximumHeight() == 42)
d.close()

# --- a progress window whose dressing fails ---------------------------------------------------------------
real_sync = progressbox.ProgressAlert.sync


def broken(w):
    raise AttributeError("form.label")


progressbox.ProgressAlert.sync = broken
try:
    pw = ProgressDialog(mw)
    pw.setWindowModality(Qt.WindowModality.ApplicationModal)
    pw.show()
    pump(0.6)
    cancels = [b for box in pw.findChildren(QDialogButtonBox) for b in box.buttons() if b.isVisible()]
    check("a progress window that couldn't be dressed: one Cancel (it had none)",
          pw.property(alertpanel.ALERT) is False and len(cancels) == 1, (pw.property(alertpanel.ALERT), len(cancels)))
    if cancels:
        cancels[0].click()
        check("... which asks the work to stop", pw.wantCancel is True)
    pw.hide()
finally:
    progressbox.ProgressAlert.sync = real_sync

# --- an alert on the screen while the theme changes, the shade in use ----------------------------------------
custom.config.save({"tone_level": 40})
env.theme(False)
box = utils.MessageBox("Sync complete.", parent=mw)  # (opens itself)
other = utils.MessageBox("Choose a key", parent=mw)
pump()
other.setStyleSheet(other.styleSheet() + "\nQLabel { color: red; }")
pump()
light, own = box.styleSheet(), other.styleSheet()
check("the alert is dressed, in the shade's colours", light == alertpanel.style_sheet(False), light[:80])
for level, night in ((80, True), (40, False)):
    custom.config.save({"tone_level": level})
    env.theme(night)
    gui_hooks.theme_did_change()
    pump()
    now = box.styleSheet()
    check(f"theme to {'dark' if night else 'light'} with the shade: the open alert's text and buttons follow",
          now == alertpanel.style_sheet(night) and (now != light) == night)
check("... a sheet with more in it is left alone", other.styleSheet() == own)
box.done(0)
other.done(0)
custom.config.save({"tone_level": -1})

# --- the history check: its own full read is the answer ------------------------------------------------------
SQL = ("SELECT CAST(STRFTIME('%s', id / 1000 - 14400, 'unixepoch', 'localtime', 'start of day') AS int) "
       "AS day, COUNT() FROM revlog GROUP BY day ORDER BY day")


def read(db, sql, *args, first_row_only=False):
    return col._backend.db_query(sql, list(args), first_row_only)


for i in range(30):
    col.db.execute("insert or ignore into revlog values (?, 1, 0, 3, 1, 1, 2500, 5000, 1)", 1700000000000 + i * 40000000)
custom.config.save({"profiling": True, "history_reads": True})
kept = history.History()
history.KEEP_S = 0.0
right = [list(r) for r in read(None, SQL)]
kept.answer(None, SQL, read)
check("the heatmap's read is kept", len(kept.entries) == 1 and len(right) > 5, len(right))
next(iter(kept.entries.values())).rows[0][1] += 1  # a kept answer gone wrong
kept.checked = False
rows = kept.answer(None, SQL, read)
check("a kept answer the check proves wrong: switched off, and the right rows given",
      kept.off and [list(r) for r in rows] == right, rows[:2])

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)  # (no Qt teardown: the web engine can crash on the way out)
