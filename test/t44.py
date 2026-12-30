"""-44: menus scroll by swipe (no More… paging, no columns wider than the phone),
swipe views show no bar at the side, and the overlap audit's fixes. Needs
KIOKU_APP and KIOKU_REAL (the -43 stand-in).

    python3 t44.py
"""
import os
import sys

sys.argv = [sys.argv[0], os.environ.get("T44_OUT", "/tmp/t44"), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402

from aqt.qt import (QAction, QApplication, QEvent, QListWidget, QMenu, QMouseEvent, QPoint, QPointF,  # noqa: E402
                    QScroller, QStandardItemModel, Qt, QTableView, QWidget)
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.ui import menus, sheets  # noqa: E402

env = ui43.env
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


def mouse(menu, kind, y, x=60, held=True):
    button = Qt.MouseButton.LeftButton
    ev = QMouseEvent(kind, QPointF(x, y), QPointF(menu.mapToGlobal(QPoint(x, int(y)))), button,
                     button if held else Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(menu, ev)


def first_row(menu):
    a = menu._kc_touch.row_at(60, 60)  # (-85: a long list is moved as a picture; menutouch.py knows its rows)
    return a.text() if a else None


menus._wrap_menus()
host = QWidget()
host.resize(ui43.ui39.W, ui43.ui39.H)
host.show()
env.settle()
screen = QApplication.primaryScreen().availableGeometry()

# ---- an Anki menu longer than the screen ---------------------------------------------------
picked = []
long_menu = QMenu(host)
for i in range(40):
    long_menu.addAction(f"Column {i}", lambda i=i: picked.append(i))
long_menu.popup(QPoint(10, 40))
env.settle(8)
check("long menu: one column, inside the phone's width", long_menu.width() < screen.width(),
      long_menu.geometry())
check("long menu: follows the finger", long_menu._kc_touch.tall)
top = first_row(long_menu)
mouse(long_menu, QEvent.Type.MouseButtonPress, 600)
for y in range(600, 400, -10):  # finger up 200 px: about four rows
    mouse(long_menu, QEvent.Type.MouseMove, y)
env.settle()
after = first_row(long_menu)
mouse(long_menu, QEvent.Type.MouseButtonRelease, 400)
env.settle()
check("drag up scrolls to later rows", top != after and int(after.split()[1]) > int(top.split()[1]),
      (top, after))
check("the lift after a drag picks nothing", picked == [] and long_menu.isVisible(), picked)
mouse(long_menu, QEvent.Type.MouseButtonPress, 300)
for y in range(300, 460, 10):  # and back down
    mouse(long_menu, QEvent.Type.MouseMove, y)
mouse(long_menu, QEvent.Type.MouseButtonRelease, 460)
env.settle()
check("drag down scrolls back", int(first_row(long_menu).split()[1]) < int(after.split()[1]), first_row(long_menu))
from PyQt6.QtTest import QTest  # noqa: E402

QTest.qWait(900)  # (its flick ends: a touch while it moves only stops it)
target = long_menu._kc_touch.row_at(60, 300)
mouse(long_menu, QEvent.Type.MouseButtonPress, 300)
mouse(long_menu, QEvent.Type.MouseButtonRelease, 300, held=False)
env.settle()
check("a tap still picks its row", picked == [int(target.text().split()[1])], (picked, target.text()))
long_menu.close()

# flick: the list carries on after the lift
flick = QMenu(host)
for i in range(60):
    flick.addAction(f"Row {i}")
flick.popup(QPoint(10, 40))
env.settle(8)
mouse(flick, QEvent.Type.MouseButtonPress, 700)
for y in range(700, 420, -40):  # a frame apart, as a finger's moves come
    mouse(flick, QEvent.Type.MouseMove, y)
    QTest.qWait(16)
lifted = first_row(flick)
mouse(flick, QEvent.Type.MouseButtonRelease, 420)
QTest.qWait(400)
check("a flick carries on after the lift", int(first_row(flick).split()[1]) > int(lifted.split()[1]),
      (lifted, first_row(flick)))
flick.close()

# ---- Anki's menu with rows to tick: iOS's tick, not check boxes ---------------------------------
cols = QMenu(host)
for i, name in enumerate(("Sort Field", "Question", "Deck", "Due")):
    a = cols.addAction(name)
    a.setCheckable(True)
    a.setChecked(i in (0, 2))
cols.popup(QPoint(10, 40))
env.settle(6)
check("checkable rows get the kit's leading tick", cols.property("kcChecks") is True)
cols.close()
plain = QMenu(host)
plain.addAction("Rename")
plain.popup(QPoint(10, 40))
env.settle(4)
check("a menu with nothing to tick keeps its plain rows", plain.property("kcChecks") is None)
plain.close()

# ---- a short menu: nothing added ----------------------------------------------------------
short = QMenu(host)
for i in range(5):
    short.addAction(f"Item {i}")
short.popup(QPoint(10, 40))
env.settle(6)
check("short menu: nothing to scroll", not short._kc_touch.tall)
short.close()

# ---- the kit's ☰ list: one scrolling list, no More row -------------------------------------
rows = [(f"Tool {i}", lambda: None) for i in range(30)]
menus.show(host, rows, QPoint(6, 40))
env.settle(8)
m = menus._open[0]
texts = [a.text() for a in m.actions() if not a.isSeparator()]
check("☰: all rows in one list", texts == [f"Tool {i}" for i in range(30)], texts[-3:])
check("☰: no More row", not any(t.startswith("More…") for t in texts))  # (-70: menus.MORE gone)
check("☰: follows the finger", m._kc_touch.tall)
m.close()
env.settle()

# ---- swipe views: no bar at the side -------------------------------------------------------
lst = QListWidget()
lst.addItems([f"row {i}" for i in range(80)])
scrolling.enable(lst)
check("list: swipe, no bar", QScroller.hasScroller(lst.viewport())
      and lst.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
table = QTableView()
table.setModel(QStandardItemModel(200, 4))
scrolling.enable(table)
check("browser table: swipe and a thin bar to drag through long lists",
      QScroller.hasScroller(table.viewport()) and table.verticalScrollBarPolicy() != Qt.ScrollBarPolicy.ScrollBarAlwaysOff
      and "5px" in table.verticalScrollBar().styleSheet())

# ---- layout: Anki's windows with nothing on top of anything, no text cut short ----------------
from aqt.qt import QDialog  # noqa: E402
from overlaps import issues  # noqa: E402

QDialog.exec = lambda self: self.show()
for name in ("custom-study", "study-deck", "export", "models", "fields", "browser", "addcards", "filtered",
             "find-replace", "taglimit", "reposition"):
    w = ui43.NAMES[name]()
    w.show()
    env.settle(10)
    found = issues(w)
    check(f"{name}: no overlaps or cut-off text", not found, found[:4])
    w.close()
    env.settle()

check("menus may scroll (one column, not several)", "menu-scrollable: 1" in sheets.menus(False))

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)  # (no Qt teardown: the web engine can crash on the way out)
