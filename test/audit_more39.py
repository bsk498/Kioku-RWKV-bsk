"""The other screens -39 changes, in the phone-sized stand-in: a choice's
menu, Tools › Add-ons, an add-on's Config (form and JSON), an add-on's own
settings window, a window with Kioku's title bar and a right button, a
message box. Saves images and checks a few things.

    python3 audit_more39.py OUT [light|dark]
"""
import json, os, sys, types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39
from aqt.qt import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                    QGroupBox, QLabel, QMenu, QPushButton, QRect, QSpinBox, QTabWidget, QVBoxLayout,
                    QWidget)

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/more39"
night = (sys.argv[2] if len(sys.argv) > 2 else "light") == "dark"
tag = "dark" if night else "light"
env = ui39.Env(night=night)
os.makedirs(out, exist_ok=True)
checks = []


def grab_menu(name):
    env.settle()
    menus = [w for w in QApplication.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()]
    assert menus, "no menu open"
    m = menus[-1]
    img = m.grab().toImage()
    img.save(os.path.join(out, f"{tag}-{name}.png"))
    info = {"checks": m.property("kcChecks"), "rows": [a.text() for a in m.actions()]}
    m.close()
    env.settle()
    return info


# 1. a choice's menu (Phone › Gestures › Swipe Left), from Preferences
prefs = env.preferences()
nav = prefs.kioku_nav
phone = prefs.kioku_phone
phone.go("Gestures")
env.settle()
from kioku.custom.ui import controls

rows = [r for r in nav.tabs.currentWidget().findChildren(controls.PickerRow) if r.isVisible()]
print("pickers:", [(r.title, len(r.options), r.menu_mode) for r in rows])
swipe = [r for r in rows if r.menu_mode]
swipe[0].click()
menu = grab_menu("menu-choice")
checks.append(("choice menu ticked rows", menu["checks"] is True))
print("menu rows:", menu["rows"])
env.shot(prefs, f"{tag}-gestures", out)
prefs.close()
env.settle()

# 2. Tools › Add-ons with a few add-ons
import aqt.addons

base = env.mw.pm.addonFolder()
samples = {
    "1771074083": ({"name": "Review Heatmap"}, {"colors": "lime", "limdate": 0, "limhist": 0}),  # (its row says that it is built in)
    "rt_rwkv": ({"name": "rt_rwkv — Remaining Time"}, {
        "show_panel": True, "panel_opacity": 0.85, "refresh_seconds": 30, "label": "Time left",
        "colors": {"good": "#34c759", "late": "#ff383c", "dim": False}, "decks": ["All"]}),
    "1923741581": ({"name": "Zoom for Anki"}, None),
    "1322529746": ({"name": "AnkiHub", "disabled": True}, None),
}
for folder, (meta, conf) in samples.items():
    os.makedirs(os.path.join(base, folder), exist_ok=True)
    with open(os.path.join(base, folder, "__init__.py"), "w") as f:
        f.write("")
    with open(os.path.join(base, folder, "meta.json"), "w") as f:
        json.dump(meta, f)
    if conf is not None:
        with open(os.path.join(base, folder, "config.json"), "w") as f:
            json.dump(conf, f)
import aqt.forms

aqt.forms.addonconf  # loads the form module, then its web view is stubbed
ui39.stub_web_views()
mgr = aqt.addons.AddonManager(env.mw)
env.mw.addonManager = mgr
dlg = aqt.addons.AddonsDialog(mgr)
env.settle()
env.shot(dlg, f"{tag}-addons", out)
switches = [c for c in dlg.findChildren(QCheckBox) if c.isVisible()]
checks.append(("add-ons: a switch per add-on", len(switches) == len(samples)))
checks.append(("add-ons: AnkiHub's switch off", not [c for c in switches if "AnkiHub" in c.accessibleName()][0].isChecked()))
# toggle Zoom for Anki off through its switch: Anki's handler runs
zoom = [c for c in switches if "Zoom" in c.accessibleName()][0]
zoom.click()
env.settle()
checks.append(("add-ons: switch turned it off in Anki", not mgr.addon_meta("1923741581").enabled))
env.shot(dlg, f"{tag}-addons-after-toggle", out)
# the actions menu of rt_rwkv
row = [b for b in dlg.findChildren(QPushButton, "kcNav") if b.isVisible()
       and any("rt_rwkv" in l.text() for l in b.findChildren(QLabel))][0]
row.click()
grab_menu("addons-actions")

# 3. rt_rwkv's Config: the form, then JSON
dlg.form.addonList.setCurrentRow([a.dir_name for a in dlg.addons].index("rt_rwkv"))
dlg._onAddonSelectionChanged()
editors = []
orig = aqt.addons.ConfigEditor.__init__
dlg.onConfig()
env.settle()
ed = [w for w in QApplication.topLevelWidgets() if isinstance(w, aqt.addons.ConfigEditor) and w.isVisible()][0]
env.shot(ed, f"{tag}-config-form", out)
form = ed._kc_form
# change a switch and a number through the form: the editor's JSON follows
sw = [c for c in ed.findChildren(QCheckBox) if c.isVisible()][0]
sw.click()
spins = [s for s in ed.findChildren(QSpinBox) if s.isVisible()]
spins[0].stepBy(5)
env.settle()
conf = json.loads(ed.form.editor.toPlainText())
checks.append(("config: switch wrote the JSON", conf["show_panel"] is False))
checks.append(("config: stepper wrote the JSON", conf["refresh_seconds"] == 35))
ed._kc_show_json(True)
env.settle()
env.shot(ed, f"{tag}-config-json", out)
ed.accept()  # Anki's own save
env.settle()
saved = mgr.getConfig("rt_rwkv")
checks.append(("config: saved by Anki", saved["show_panel"] is False and saved["refresh_seconds"] == 35))
dlg.reject()
env.settle()

# 4. an add-on's own settings window (class from an add-on module)
mod = types.ModuleType("rt_rwkv.settings")
sys.modules["rt_rwkv.settings"] = mod
exec('''
from aqt.qt import *
class Settings(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("rt_rwkv Settings")
        outer = QVBoxLayout(self)
        tabs = QTabWidget()
        page = QWidget(); v = QVBoxLayout(page)
        g = QGroupBox("Panel"); f = QFormLayout(g)
        f.addRow("Opacity (%)", QSpinBox()); f.addRow(QCheckBox("Show the floating panel"))
        c = QComboBox(); c.addItems(["Top left", "Top right", "Bottom"]); f.addRow("Position", c)
        v.addWidget(g)
        g2 = QGroupBox("Estimate"); f2 = QFormLayout(g2)
        f2.addRow(QCheckBox("Use RWKV-P for review time")); s = QSpinBox(); s.setSuffix(" s"); f2.addRow("Refresh every", s)
        v.addWidget(g2); v.addStretch(1)
        tabs.addTab(page, "General")
        p2 = QWidget(); QVBoxLayout(p2).addWidget(QLabel("Advanced options"))
        tabs.addTab(p2, "Advanced")
        outer.addWidget(tabs)
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel |
                              QDialogButtonBox.StandardButton.RestoreDefaults)
        bb.rejected.connect(self.reject)
        outer.addWidget(bb)
''', mod.__dict__)
win = mod.Settings(env.mw)
win.show()
env.settle()
env.shot(win, f"{tag}-addon-window", out)
checks.append(("add-on window styled", bool(win.property("kcAddonLook"))))
win.close()

# 5. a window with Kioku's title bar and a right-hand button (as Browse's Sidebar)
import kioku.windows as kw

plain = QDialog(env.mw)
plain.setWindowTitle("Browse")
QVBoxLayout(plain).addWidget(QLabel("(the browser)"))
plain.show()
env.settle()
bar = plain.findChild(kw.TitleBar, kw.BAR_PROPERTY)
if bar is not None:
    bar.add_action("Sidebar", lambda: None)
env.settle()
img = env.shot(plain, f"{tag}-titlebar", out)
found = ui39.lines(img, QRect(0, 60, ui39.W, 90))
checks.append(("no rule under the title bar", not [l for l in found if l[0] == "h" and l[3] > 200]))
checks.append(("bar height 52", bar is not None and bar.height() == 52))
plain.close()

for name, ok in checks:
    print(("ok  " if ok else "FAIL"), name)
print("lines in title bar:", found[:10])
assert all(ok for _n, ok in checks)
print("audit_more39: ok")
