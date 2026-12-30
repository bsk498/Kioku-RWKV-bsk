"""-69: iOS 26 alerts (alerts.py: the sync/progress window, message boxes,
questions, the dimmed backdrop), RWKV and Remaining Time in Preferences
(rwkvprefs.py) and the add-on's own settings, the settings tidy (cards:
a notes-only group has no header; hidden loose rows leave no gap).
Needs KIOKU_APP (ui39); the add-on from ../addons.

    python3 t69.py
"""
import os
import sys
import time
import types

sys.argv = [sys.argv[0]]
os.environ["RT_RWKV_TOUCH"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.utils as utils  # noqa: E402
from aqt.qt import QApplication, QGroupBox, QMessageBox, QPushButton, Qt, QTimer  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.windows import alertpanel, alerts, dimming  # noqa: E402


def pump(seconds=0.3):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


def scrim_on():
    s = dimming._scrim
    return s is not None and s.isVisible()


W = ui39.W

# --- the progress window (sync's "Checking…")
check("alerts on by default", alerts.active())
from aqt.progress import ProgressDialog  # noqa: E402

d = ProgressDialog(env.mw)
d.form.progressBar.setMinimum(0)
d.form.progressBar.setMaximum(0)
d.form.label.setText("Checking…")
d.setWindowTitle("Checking…")
d.setWindowModality(Qt.WindowModality.ApplicationModal)
d.show()
pump()
check("progress is an alert", bool(d.property(alertpanel.ALERT)))
check("progress see-through", d.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
check("progress has a full-width Cancel", getattr(d, "_kc_alert", None) is not None
      and d._kc_alert.cancel.width() >= alertpanel.panel_width(W) - 2 * alertpanel.PAD - 2, d._kc_alert)
check("progress: spinner, no bar", not d.form.progressBar.isVisible())
check("progress: label = title is hidden", not d.form.label.isVisible())
check("progress centred", abs(d.geometry().center().x() - W // 2) <= 2, d.geometry())
check("progress dims the screen", scrim_on())
d.form.progressBar.setMaximum(100)
d.form.progressBar.setValue(40)
d.form.label.setText("Uploaded 1.2 MB of 3.0 MB")
pump(0.25)
check("progress: a count shows the bar", d.form.progressBar.isVisible() and d.form.label.isVisible())
d.cancel()
pump(0.5)
check("backdrop gone with the progress", not scrim_on())

# --- message boxes
seen = {}


def later(name, then=None):
    def shot():
        for w in QApplication.topLevelWidgets():
            if isinstance(w, QMessageBox) and w.isVisible():
                buttons = [b for b in w.findChildren(QPushButton) if b.isVisible()]
                seen[name] = dict(alert=bool(w.property(alertpanel.ALERT)), icon=w.icon(), geo=w.geometry(),
                                  buttons=[b.geometry() for b in buttons], scrim=scrim_on(),
                                  translucent=w.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
                w.done(0)
    QTimer.singleShot(120, shot)


later("info")
utils.showInfo("Sync complete. 12 cards were updated on AnkiWeb.", parent=env.mw)
later("ask")
utils.askUser("Delete 3 notes?", parent=env.mw, defaultno=True)
later("three")
try:
    utils.askUserDialog("Which one should be kept?", ["Upload to AnkiWeb", "Download from AnkiWeb", "Cancel"],
                        parent=env.mw).run()
except AssertionError:
    pass  # closed by the test with done(0): Anki's run() expects a button
later("static")
utils.QMessageBox.question(env.mw, "Anki", "Discard changes?")
pump(0.4)

info = seen.get("info", {})
check("info: an alert", info.get("alert"), info)
check("info: no desktop icon", info.get("icon") == QMessageBox.Icon.NoIcon, info.get("icon"))
check("info: iOS width and centred", info and info["geo"].width() == alertpanel.panel_width(W) + 2 * alertpanel.SHADOW
      and abs(info["geo"].center().x() - W // 2) <= 2, info.get("geo"))
check("info: see-through with the backdrop", info.get("translucent") and info.get("scrim"), info)
ask = seen.get("ask", {})
b = ask.get("buttons", [])
check("Yes / No side by side", len(b) == 2 and b[0].y() == b[1].y() and abs(b[0].width() - b[1].width()) <= 1, b)
three = seen.get("three", {})
b = three.get("buttons", [])
check("three buttons stacked", len(b) == 3 and len({r.y() for r in b}) == 3, b)
check("QMessageBox.question (static) is dressed too", seen.get("static", {}).get("alert"), seen.get("static"))
check("aqt.utils' QMessageBox is the alert box", issubclass(utils.QMessageBox, QMessageBox)
      and utils.QMessageBox is not QMessageBox)
pump(0.5)
check("no backdrop left", not scrim_on())

# switched off: Anki's own box
custom.config.save({"ios_alerts": False})
box = QMessageBox(env.mw)
check("off: not dressed", not alerts.dress(box) and not box.property(alertpanel.ALERT))
box.deleteLater()
custom.config.save({"ios_alerts": True})

# --- RWKV and Remaining Time in Preferences
store, saved = {}, []


class AM:
    def getConfig(self, name):
        return store.get(name)

    def writeConfig(self, name, conf):
        store[name] = conf
        saved.append(name)

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": store.get(d + ".config")}


env.mw.addonManager = AM()
sys.path.insert(0, os.path.join(HERE, "..", "addons"))
mw = aqt.mw
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: None)
opened = []
env.mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: opened.append("rwkv"))
from kioku.custom.rwkv import rwkvprefs  # noqa: E402

check("Remaining Time found", rwkvprefs.remaining_time() is rt_rwkv)
prefs = env.preferences()
nav = prefs.kioku_nav
from aqt.qt import QLabel  # noqa: E402

root_text = [w.text() for w in nav.tabs.widget(0).findChildren(QLabel)]
check("root: RWKV and Remaining Time rows", "RWKV" in root_text and "Remaining Time" in root_text, root_text)
rwkvprefs._open_status(nav)
pump()
check("RWKV row opens RWKV's page (-98; the fork's window up to -97)", prefs.windowTitle() == "RWKV" and opened == [], (prefs.windowTitle(), opened))
from kioku.custom.rwkv import rwkvlive  # noqa: E402

rwkvlive.open_theirs()
check("... whose last row opens that window", opened == ["rwkv"], opened)
nav.back()
pump()
pages = nav.remaining_time
pages.open()
pump()
check("Remaining Time list opens", prefs.windowTitle() == "Remaining Time" or nav.tabs.currentIndex() > 0,
      (prefs.windowTitle(), nav.tabs.currentIndex()))
nav.back()
pump()

# --- the add-on's own settings, in its dashboard
import rtaddon  # noqa: E402

window, panel = rtaddon.settings_window()
pump(0.1)
n = len(panel.pages)
check("six pages listed", n == 6, n)
titles, names = [], [w.text() for w in panel.list.findChildren(QLabel) if w.objectName() == "rtTitle"][:n]
for i, name in enumerate(names):
    panel.open_page(i)
    pump(0.1)
    page = panel.stack.currentWidget()
    titles.append(panel.header.title.text())
    over = [w for w in page.findChildren(QPushButton) + page.findChildren(QLabel)
            if w.isVisible() and w.mapTo(page, w.rect().topRight()).x() > page.width() + 1]
    check(f"page {name} fits the screen", not over, [(type(w).__name__, w.objectName()) for w in over[:3]])
    panel.header.back.emit()
    pump(0.1)
check("pages titled", titles == names, (titles, names))
# a switch saves
from aqt.qt import QAbstractButton  # noqa: E402

timer = panel.page(0)
switches = [w for w in timer.findChildren(QAbstractButton) if type(w).__name__ == "Switch"]
if switches:
    switches[0].click()
    pump(0.6)
check("a switch saves the add-on's settings", bool(saved), saved)
window.close()
pump()
rwkvprefs._hand_over()
check("add-on's Settings… opens Preferences", rt_rwkv.settings_opener is rwkvprefs.open_remaining_time)

# --- tidy: Backups' "Note" has no header over its text
titles = [g.title() for g in prefs.findChildren(QGroupBox) if g.property("kcEmpty")]
check("notes-only groups have no header", all(not t for t in titles), titles)
prefs.close()
pump()

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
