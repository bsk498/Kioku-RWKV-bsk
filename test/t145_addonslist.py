"""-145: Tools › Add-ons with Anki fork build 128, whose window has a table in place of the list and gives its first column
all the room. The kit's page kept only the left half of the screen, and each opening said that "an add-on" had asked for the
old list. With one add-on switched, a tap on another left both chosen, so a switch or Delete went to the two of them. Both
builds have to come out the same here.

    KIOKU_APP=… KIOKU_REAL=… python3 t145_addonslist.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time

sys.argv = [sys.argv[0], tempfile.mkdtemp(), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (sets up the stand-in, makes nothing with "none")

env, mw = ui43.env, ui43.mw
import aqt  # noqa: E402
import aqt.addons  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QAbstractItemView, QApplication, QCheckBox, QMessageBox, QPushButton  # noqa: E402

FAILS, N = [], [0]


def check(what, ok, got=None):  # noqa: ANN001
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + what + ("" if ok or got is None else f"  {got!r}"[:600]), flush=True)
    if not ok:
        FAILS.append(what)


def pump(seconds: float = 0.3) -> None:
    env.settle()
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
    env.settle()


base = mw.pm.addonFolder()
ADDONS = (("1771074083", "Review Heatmap", False), ("1322529746", "AnkiHub", True), ("1463041493", "Batch Editing", False))
for folder, name, off in ADDONS:
    os.makedirs(os.path.join(base, folder), exist_ok=True)
    open(os.path.join(base, folder, "__init__.py"), "w").close()
    with open(os.path.join(base, folder, "meta.json"), "w") as f:
        json.dump({"name": name, **({"disabled": True} if off else {})}, f)
ui43.ui39.stub_web_views()
manager = aqt.addons.AddonManager(mw)
manager.fetch_missing_dates = lambda addons: None  # (build 128 asks AnkiWeb for dates as the window opens)
mw.addonManager = manager
said = []
aqt.addons.show_info = lambda text, *a, **k: said.append(text)
packs = ui43.ui39._load_kioku("packs")  # (Kioku asks for the old list before the kit's turn comes, as on the phone)
gui_hooks.addons_dialog_will_show._hooks.insert(0, packs._on_addons_dialog)
dialog = aqt.addons.AddonsDialog(manager)
pump()

boxes = [w for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible()]
check("the window opens without a message", not said and not boxes, said or boxes)
page = next(w for w in dialog.children() if getattr(w, "layout", None) and w.isWidgetType() and w.findChildren(QCheckBox))
check("the page is as wide as the window", page.width() == dialog.width(), (page.width(), dialog.width()))
buttons = [b for b in dialog.findChildren(QPushButton) if b.isVisible() and b.objectName().startswith("kc")]
right = max(b.mapTo(dialog, b.rect().topRight()).x() for b in buttons)
check("no row goes past the window's edge", right < dialog.width(), (right, dialog.width()))
showing = [type(w).__name__ for w in dialog.findChildren(QAbstractItemView) if w.isVisible()]
check("none of Anki's own lists shows beside it", not showing, showing)


def rows() -> dict:
    """The rows by name: their switches, in the order on the page."""
    found = {}
    for switch in dialog.findChildren(QCheckBox):
        if switch.isVisible() and switch.accessibleName().endswith(" on"):
            found[switch.accessibleName()[: -len(" on")]] = switch
    return found


check("a row for each add-on, its switch as the add-on is", {n: s.isChecked() for n, s in rows().items()} ==
      {name: not off for _f, name, off in ADDONS}, {n: s.isChecked() for n, s in rows().items()})
for folder, name, _off in ADDONS:
    was = {f: manager.isEnabled(f) for f, _n, _o in ADDONS}
    rows()[name].click()
    pump(0.1)
    now = {f: manager.isEnabled(f) for f, _n, _o in ADDONS}
    check(f"the switch of {name} changes that one and no other", now == {**was, folder: not was[folder]}, (was, now))
    check("... and the page shows it", {f: rows()[n].isChecked() for f, n, _o in ADDONS} == now)
check("... and the page is still as wide", dialog.width() == max(
    w.width() for w in dialog.children() if w.isWidgetType() and w.isVisible() and w.findChildren(QCheckBox)))
opened = []
dialog.onConfig = lambda: opened.append(dialog.selectedAddons())
import kioku.custom.ui.menus as menus  # noqa: E402

menus_show, shown = menus.show, []
menus.show = lambda row, items, *a, **k: shown.append(items)
rows()["Batch Editing"].parentWidget().click()  # (the newest page: the ones before go a moment later)
pump(0.1)
menus.show = menus_show
check("a tap on a row chooses its add-on for Anki's own buttons", dialog.selectedAddons() == ["1463041493"] and len(shown) == 1,
      (dialog.selectedAddons(), len(shown)))
check("still no message", not said, said)
dialog.reject()
pump()

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed" + (f"; FAILED: {FAILS}" if FAILS else ""), flush=True)
os._exit(1 if FAILS else 0)
