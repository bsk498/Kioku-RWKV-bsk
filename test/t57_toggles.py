"""-57: the review ⋯ menu stays open while a switch is flipped; other rows close it.
python3 test/t57_toggles.py custom   (PyQt6, offscreen)"""
import os, sys, types
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
kit = os.path.abspath(sys.argv[1])
from PyQt6 import QtCore, QtGui, QtWidgets
aqt = types.ModuleType("aqt"); aqt.mw = None
qt = types.ModuleType("aqt.qt")
for m in (QtCore, QtGui, QtWidgets):
    qt.__dict__.update({k: getattr(m, k) for k in dir(m) if not k.startswith("_")})
sys.modules.update({"aqt": aqt, "aqt.qt": qt})
sys.path.insert(0, os.path.dirname(kit))
import importlib
custom = importlib.import_module(os.path.basename(kit))
state = {"keep_toggles": True}
custom.config.settings = lambda: {**custom.config.DEFAULTS, **state}
mm = importlib.import_module(os.path.basename(kit) + ".review.moremenu")
mt = importlib.import_module(os.path.basename(kit) + ".ui.menutouch")
app = QtWidgets.QApplication([])
ok = total = 0
def check(name, cond):
    global ok, total
    total += 1; ok += bool(cond); print(("ok   " if cond else "FAIL ") + name)
def release(menu, action):
    pos = menu.actionGeometry(action).center()
    menu.setActiveAction(action)
    mv = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, QtCore.QPointF(pos), QtCore.QPointF(menu.mapToGlobal(pos)),
                           QtCore.Qt.MouseButton.NoButton, QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(menu, mv)
    pr = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseButtonPress, QtCore.QPointF(pos), QtCore.QPointF(menu.mapToGlobal(pos)),
                           QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(menu, pr)
    ev = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseButtonRelease, QtCore.QPointF(pos), QtCore.QPointF(menu.mapToGlobal(pos)),
                           QtCore.Qt.MouseButton.LeftButton, QtCore.Qt.MouseButton.NoButton, QtCore.Qt.KeyboardModifier.NoModifier)
    QtWidgets.QApplication.sendEvent(menu, ev); app.processEvents()
def make():
    menu = QtWidgets.QMenu()
    ran = []
    sw = menu.addAction("Auto Advance"); sw.setCheckable(True); sw.triggered.connect(lambda c: ran.append(("sw", c)))
    info = menu.addAction("Card Info"); info.triggered.connect(lambda: ran.append(("info",)))
    sub = QtWidgets.QMenu("Flag", menu); f = sub.addAction("Red"); f.setCheckable(True); menu.addMenu(sub)
    mm.keep_toggles_open(menu, lambda: ran.append(("refresh",)))
    mt.attach(menu)  # (what QMenu.popup does in the app)
    menu.popup(QtCore.QPoint(10, 10)); app.processEvents()
    return menu, sw, info, ran
menu, sw, info, ran = make()
check("menu shown", menu.isVisible())
release(menu, sw)
check("switch ran once, checked", ran[:1] == [("sw", True)] and sw.isChecked())
check("menu still open after a switch", menu.isVisible())
release(menu, sw)
check("switch flips back, menu open", sw.isChecked() is False and menu.isVisible())
QtCore.QTimer.singleShot(1300, app.quit); app.exec()
check("refresh ran while open", ("refresh",) in ran)
release(menu, info)
check("a non-switch row closes the menu as before", not menu.isVisible() and ("info",) in ran)
state["keep_toggles"] = False
menu, sw, info, ran = make()
release(menu, sw)
check("setting off: a switch closes the menu (Qt's own)", not menu.isVisible())
print(f"{ok}/{total}")
sys.exit(0 if ok == total else 1)
