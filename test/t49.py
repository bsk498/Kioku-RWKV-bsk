"""-49: a quicker theme change, menus that close before their work, the round Back button kept after a tap.
Needs KIOKU_APP.

    python3 t49.py [OUT]
"""
import os
import sys
import time
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t49"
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


os.makedirs(OUT, exist_ok=True)
env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.bars import quicktheme  # noqa: E402
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.input import scrollpaint
from kioku.custom.settings import prefswindow, settings_ui, whatsnew  # noqa: E402
from kioku.custom.ui import controls, menus  # noqa: E402
from aqt.qt import QApplication, QComboBox, QEvent, QLabel, QMenu, QObject, QWidget  # noqa: E402
from aqt.theme import Theme, WidgetStyle, theme_manager  # noqa: E402
import aqt  # noqa: E402
import aqt.main  # noqa: E402

app = QApplication.instance()


def setting(**kw):
    custom.config.settings().update(kw)


def wait(ms):
    QTest.qWait(ms)


# ---- quick theme change -------------------------------------------------------------------------
calls = []
real_set_style = app.setStyle


def spy_style(s):
    calls.append("setStyle")
    return real_set_style(s)


app.setStyle = spy_style
pm = env.mw.pm
pm.set_theme(Theme.DARK)
sheet_before = app.styleSheet()
theme_manager.apply_style()
check("light to dark: Qt's style kept", calls == [], calls)
check("... the night colours applied", theme_manager.night_mode is True and app.styleSheet() != sheet_before)
pm.set_theme(Theme.LIGHT)
theme_manager.apply_style()
check("dark to light: kept too", calls == [] and theme_manager.night_mode is False, calls)
pm.set_widget_style(WidgetStyle.NATIVE)
theme_manager.apply_style()
check("a Style change still makes the new style", calls == ["setStyle"], calls)
pm.set_widget_style(WidgetStyle.ANKI)
theme_manager.apply_style()
calls.clear()
setting(quick_theme=False)
pm.set_theme(Theme.DARK)
theme_manager.apply_style()
check("setting off: Anki's way", calls == ["setStyle"], calls)
pm.set_theme(Theme.LIGHT)
theme_manager.apply_style()
setting(quick_theme=True)
calls.clear()
del app.setStyle
check("setStyle back to Qt's own", "setStyle" not in app.__dict__)

timers = []
fake = types.SimpleNamespace(pm=types.SimpleNamespace(set_theme=lambda t: pm.set_theme(t)),
                             setupStyle=lambda: timers.append("timer"))
aqt.main.AnkiQt.set_theme(fake, Theme.DARK)
check("set_theme: no new repeating timer", timers == [] and theme_manager.night_mode is True, timers)
setting(quick_theme=False)
aqt.main.AnkiQt.set_theme(fake, Theme.LIGHT)
check("... setting off: Anki's setupStyle", timers == ["timer"], timers)
setting(quick_theme=True)
pm.set_theme(Theme.LIGHT)
theme_manager.apply_style()

# follow the system
applied = []
real_apply = theme_manager.apply_style
theme_manager.apply_style = lambda: applied.append(1)
aqt.mw = env.mw
pm.set_theme(Theme.FOLLOW_SYSTEM)
quicktheme._follow()
wait(5)
check("Follow System: iOS's appearance read at once", applied == [1], applied)
from aqt.qt import Qt  # noqa: E402

quicktheme._app_state(Qt.ApplicationState.ApplicationActive)
wait(5)
check("... and when Kioku comes back", applied == [1, 1], applied)
pm.set_theme(Theme.LIGHT)
quicktheme._follow()
wait(5)
check("... not with a fixed theme", applied == [1, 1], applied)
del theme_manager.apply_style
check("apply_style back to the class's", theme_manager.apply_style.__func__ is type(theme_manager).apply_style)

# timing with Preferences open (relative: the same change with the setting off)
prefs = env.preferences()
env.settle()
nav = prefs.kioku_nav
for i in range(1, nav.tabs.count()):
    nav.tabs.setCurrentIndex(i)
    env.settle(2)
nav.open_title("Appearance")
env.settle()


def change(dark):
    pm.set_theme(Theme.DARK if dark else Theme.LIGHT)
    t = time.perf_counter()
    theme_manager.apply_style()
    return time.perf_counter() - t


quick = min(change(True) + change(False) for _ in range(2))
setting(quick_theme=False)
slow = min(change(True) + change(False) for _ in range(2))
setting(quick_theme=True)
print(f"  theme change with Preferences open: {quick / 2 * 1000:.0f} ms (was {slow / 2 * 1000:.0f} ms)")
check("theme change at most 70% of the time", quick < slow * 0.7, (quick, slow))
restyles = []
real_sheet = prefs.setStyleSheet
prefs.setStyleSheet = lambda s: (restyles.append(1), real_sheet(s))
prefswindow.restyle_open()
check("Preferences not restyled when its sheet is the same", restyles == [], restyles)
del prefs.setStyleSheet

# ---- menus: close first -------------------------------------------------------------------------
ran, now = [], []
anchor = QWidget()
anchor.resize(100, 40)
anchor.show()
from aqt.qt import QAction, QPoint  # noqa: E402

menus.show(anchor, [("Plain", lambda: ran.append("plain")),
                    ("Choice", lambda: ran.append("choice"), False, lambda: now.append("shown"))], QPoint(10, 10))
env.settle(2)
menu = menus._open[0]
actions = [a for a in menu.actions() if not a.isSeparator()]
actions[1].trigger()
check("a choice shows at once", now == ["shown"], now)
check("... its work waits for the menu to close", ran == [], ran)
wait(menus.CLOSE_MS + 30)
check("... and runs then", ran == ["choice"], ran)

anki_ran = []
act = QAction("Anki's action", anchor)
act.triggered.connect(lambda _c=False: anki_ran.append("anki"))
toggle = QAction("A checkable one", anchor)
toggle.setCheckable(True)
toggle.setChecked(True)
off = QAction("Disabled", anchor)
off.setEnabled(False)
menus.show(anchor, [act, toggle, off], QPoint(10, 10))
env.settle(2)
menu = menus._open[0]
rows = [a for a in menu.actions() if not a.isSeparator()]
check("Anki's actions get stand-in rows", [r.text() for r in rows] == ["Anki's action", "A checkable one", "Disabled"]
      and all(r not in (act, toggle, off) for r in rows))
check("... ticks and disabled rows as before", rows[1].isCheckable() and rows[1].isChecked() and not rows[2].isEnabled())
rows[0].trigger()
check("... the action waits for the menu to close", anki_ran == [], anki_ran)
wait(menus.CLOSE_MS + 30)
check("... then runs", anki_ran == ["anki"], anki_ran)
rows[1].trigger()
wait(menus.CLOSE_MS + 30)
check("... a checkable action toggles once", toggle.isChecked() is False)

# Anki's combo box (Theme): the row shows the choice at once, Anki hears of it later
combo = QComboBox()
combo.addItems(["Follow", "Light", "Dark"])
combo.setCurrentIndex(1)
heard = []
combo.currentIndexChanged.connect(lambda i: heard.append(i))
controls.menu_combo(combo)
combo.show()
combo.showPopup()
env.settle(2)
menu = menus._open[0]
[a for a in menu.actions() if a.text() == "Dark"][0].trigger()
check("combo: the new choice shown at once", combo.currentText() == "Dark")
check("... Anki not told yet", heard == [], heard)
wait(menus.CLOSE_MS + 30)
check("... then told once, with the choice", heard == [2] and combo.currentIndex() == 2, heard)

# a Phone choice row in menu mode
picked = []
row = controls.PickerRow("Where", {"a": "Left", "b": "Right", "c": "Hidden"}, "a", None, lambda k: picked.append(k))
row.show()
row._tapped()
env.settle(2)
menu = menus._open[0]
[a for a in menu.actions() if a.text() == "Right"][0].trigger()
check("row: its value shown at once", row.value() == "b" and row.detail.text() == "Right")
check("... applied once the menu has gone", picked == [], picked)
wait(menus.CLOSE_MS + 30)
check("... then applied", picked == ["b"], picked)

# ---- a fractional scale -------------------------------------------------------------------------
os.environ.pop("QT_SCALE_FACTOR", None)
check("100%: whole pixels", scrollpaint.fractional() is False)
os.environ["QT_SCALE_FACTOR"] = "0.85"
check("85%: not", scrollpaint.fractional() is True)
os.environ.pop("QT_SCALE_FACTOR", None)

prefs.close()
env.settle()
prefs2 = env.preferences()
prefs2.show()
env.settle(10)

# ---- the round Back button keeps its circle -----------------------------------------------------
settings_ui.open_settings()
env.settle()
back = prefs2.kioku_nav.bar.back


def bubble():
    img = prefs2.grab().toImage()
    p = back.mapTo(prefs2, back.rect().center())
    return img.pixelColor(p.x() - 14, p.y()).name()


plain = bubble()
back.setAutoDefault(True)
back.setDefault(True)  # (a state the page's plain-button rules name, as :hover and :focus)
back.style().unpolish(back)
back.style().polish(back)
env.settle()
check("Back keeps its circle in a button state (it lost it after a tap)", bubble() == plain, (plain, bubble()))
back.setDefault(False)
back.setAutoDefault(False)

# ---- settings -----------------------------------------------------------------------------------
phone = prefs2.kioku_phone
phone.go("General")
env.settle()
page = phone._pages["General"]
labels = [lb.text() for lb in page.scroll.widget().findChildren(QLabel)]
check("Quick Theme Change and Whole-Window Redraws always on, no rows (-57)",
      "Quick Theme Change" not in labels and "Whole-Window Redraws" not in labels)
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)  # -49 itself dropped from it in -52
check("defaults on", custom.config.DEFAULTS["quick_theme"] is True)
env.shot(prefs2, "battery-49", OUT)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
