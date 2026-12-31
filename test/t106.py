"""-106: a swipe in Browse's lists selects nothing (scrolling.py), its sidebar draws only new rows
(browseside._solid), Kioku's own add-ons are installed as they are opened (openin.py).
(The file that starts Kioku, through iOS's calls: t97_f.py.)"""
import json
import os
import sys
import tempfile
import time
import types
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402
import browse84  # noqa: E402

env = ui39.Env()
import aqt  # noqa: E402
import aqt.browser.sidebar.tree as tree  # noqa: E402
from aqt.addons import InstallOk  # noqa: E402
from aqt.qt import QApplication, QEvent, QListWidget, QObject, QPoint, QPointF, QMouseEvent, QScroller, Qt, QUrl  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import safestart  # noqa: E402
from kioku.custom.input import listtaps, scrolling  # noqa: E402
from kioku.custom.system import openin  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


folder = tempfile.mkdtemp()

# --- Browse's lists under a finger ------------------------------------------------------------------------------


class Op:
    def __init__(self, parent, op, success):  # noqa: ANN001
        self.op, self.success = op, success

    def run_in_background(self):
        self.success(self.op(env.mw.col))


tree.QueryOp = Op
col = env.mw.col
for _ in range(6):
    browse84._fill(col)
note = col.get_note(col.find_notes("")[0])
note.tags = [f"Step{a}::Topic_{b:02d}::Sub_{c:02d}" for a in range(2) for b in range(20) for c in range(8)]
col.update_note(note)
b = browse84.opened(env)
side, table = b.sidebar, b.form.tableView
b.showSidebar(True)
env.settle()
side.expandAll()
scrolling.scan(b)
env.settle()
env.settle()
searched = []
side._on_search = lambda index: searched.append(index.data())
normal = QApplication.doubleClickInterval()


def finger(view, path, step=8, first=0):
    """A finger down at path's first point, along the others, and up at the last (real events through the window)."""
    window = view.window().windowHandle()
    at = [view.viewport().mapTo(view.window(), QPoint(60, y)) for y in path]
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(window, left, none, at[0])
    if first:
        QTest.qWait(first)
    for p in at[1:]:
        QTest.mouseMove(window, p)
        QTest.qWait(step)
    QTest.mouseRelease(window, left, none, at[-1])


def still(view):
    scroller = QScroller.scroller(view.viewport())
    end = time.time() + 6
    while scroller.state() != QScroller.State.Inactive and time.time() < end:
        QTest.qWait(20)


for name, view in (("the sidebar", side), ("the cards", table)):
    bar, at = view.verticalScrollBar(), view.viewport().height() * 2 // 3
    if bar.maximum() < 300:
        view.setFixedHeight(260)
        env.settle()
        at = 200
    view.selectionModel().clear()
    searched.clear()

    def chosen(_view=view):
        return sorted({i.row() for i in _view.selectionModel().selectedIndexes()}), _view.currentIndex().row(), list(searched)

    none = ([], -1, [])
    bar.setValue(0)
    finger(view, [at, at], first=0)
    QTest.qWait(30)
    check(f"{name}: a tap selects its row", len(chosen()[0]) == 1 and chosen()[1] == view.indexAt(QPoint(60, at)).row(), chosen())
    check("... and searches for it", len(searched) == (1 if view is side else 0), searched)
    view.selectionModel().clear()
    searched.clear()
    finger(view, [at, at + 4, at + 7], first=30)
    QTest.qWait(30)
    check(f"{name}: a tap whose finger rolls a little: the row it came down on", chosen()[1] == view.indexAt(QPoint(60, at)).row(), chosen())
    QTest.qWait(600)
    view.selectionModel().clear()
    searched.clear()
    seen = []
    view.selectionModel().selectionChanged.connect(lambda *_a, _seen=seen: _seen.append(1))
    finger(view, list(range(at, at - 90, -1)), step=5, first=200)
    check(f"{name}: a slow swipe scrolls and selects nothing, not even on the way", bar.value() > 20 and chosen() == none and not seen, bar.value(), chosen(), seen)
    still(view)
    bar.setValue(0)
    finger(view, list(range(at, at - 120, -12)))
    check(f"{name}: no two touches of a swipe after a swipe make a double tap", QApplication.doubleClickInterval() == 1)
    before = bar.value()
    finger(view, list(range(at, at - 120, -12)))
    check(f"{name}: a second swipe at once goes on", bar.value() > before and chosen() == none, (before, bar.value(), chosen()))
    scroller = QScroller.scroller(view.viewport())
    while scroller.state() == QScroller.State.Scrolling and abs(scroller.velocity().y()) > 0.02:
        QTest.qWait(5)
    moving, speed = scroller.state() == QScroller.State.Scrolling, scroller.velocity().y()
    finger(view, [at, at])
    QTest.qWait(200)
    check(f"{name}: a touch while it still coasts slowly only stops it", moving and speed > 0 and chosen() == none
          and scroller.state() == QScroller.State.Inactive, (moving, speed, chosen()))
    stopped = bar.value()
    QTest.qWait(200)
    check("... there", bar.value() == stopped and bar.value() < bar.maximum(), (stopped, bar.value()))
    finger(view, [at, at])
    QTest.qWait(30)
    check(f"{name}: and the next tap selects", len(chosen()[0]) == 1, chosen())
    QTest.qWait(700)
    check("... double taps are back", QApplication.doubleClickInterval() == normal, QApplication.doubleClickInterval())
    view.selectionModel().clear()
bar = table.verticalScrollBar()
bar.setValue(0)
finger(table, [100, 100])
finger(table, [140, 140], first=listtaps.LONG_PRESS_MS + 250)
rows = {i.row() for i in table.selectionModel().selectedIndexes()}
check("the cards: a hold takes a row, and that alone", len(rows) == 1, rows)  # (the open one came along until -138)
finger(table, [100, 100], first=listtaps.LONG_PRESS_MS + 250)
rows = {i.row() for i in table.selectionModel().selectedIndexes()}
check("... and another one adds its own", len(rows) == 2, rows)
kit.config.save({"long_press_select": False})
finger(table, [180, 180], first=listtaps.LONG_PRESS_MS + 250)
QTest.qWait(30)
rows = {i.row() for i in table.selectionModel().selectedIndexes()}
check("... with its switch off it is a tap", rows == {table.indexAt(QPoint(60, 180)).row()}, rows)
finger(table, list(range(180, 120, -1)), step=4, first=200)
check("... and a swipe still selects nothing", rows == {i.row() for i in table.selectionModel().selectedIndexes()})
kit.config.save({"long_press_select": True})

# a list that fits: nothing scrolls, and a swipe on it is no tap either
short = QListWidget()
short.addItems(["one", "two", "three"])
short.resize(200, 300)
short.show()
QTest.qWaitForWindowExposed(short)
scrolling.enable(short)
finger(short, [10, 14, 20, 30, 44])
QTest.qWait(30)
check("a list with nothing to scroll: a swipe over it selects nothing", not short.selectedItems(), [i.text() for i in short.selectedItems()])
finger(short, [10, 10])
QTest.qWait(30)
check("... a tap does", [i.text() for i in short.selectedItems()] == ["one"])
short.setWindowFlags(Qt.WindowType.Popup)
short.show()
held = [f for f in short.viewport().children() + short.children() if type(f).__name__ == "ListTaps"][0]
press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(9, 9), QPointF(9, 9), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
check("a drop-down's list gets its touches as they come", held.eventFilter(short.viewport(), press) is False)
short.close()

# --- the sidebar draws only new rows -----------------------------------------------------------------------------
side.setMaximumHeight(16777215)
side.setMinimumHeight(0)
env.settle()
bar, rows = side.verticalScrollBar(), side.viewport()


class Drawn(QObject):
    tall = 0

    def eventFilter(self, _obj, evt):  # noqa: N802
        if evt.type() == QEvent.Type.Paint:
            self.tall += evt.rect().height()
        return False


drawn = Drawn()
rows.installEventFilter(drawn)
bar.setValue(100)
QApplication.processEvents()
drawn.tall = 0
for i in range(1, 21):
    bar.setValue(100 + 9 * i)
    QApplication.processEvents()
check("20 steps of 9 points: 180 points of rows are drawn, not 20 whole lists", bar.value() == 280 and 0 < drawn.tall <= 200, (bar.value(), drawn.tall, rows.height()))
window = side.window()


def on_screen():
    return window.screen().grabWindow(window.winId()).toImage()


still(table)  # (a swipe above left it coasting)
moved = on_screen()
window.repaint()
QApplication.processEvents()
check("... and what stands there is what a fresh drawing gives", moved == on_screen())
side._setup_style()
env.settle()
check("... also after a new style sheet", rows.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent))
b.close()
env.settle()

# --- files opened with Kioku -------------------------------------------------------------------------------------
mw = env.mw
told, to_anki, installed = [], [], []
mw.onAppMsg = to_anki.append
mw.progress.busy = lambda: False
mw.state = "deckBrowser"


class Manager:
    def install(self, path, manifest=None, force_enable=False):
        installed.append((os.path.basename(path), force_enable))
        return InstallOk(name="Remaining Time", conflicts=set(), compatible=True)


mw.addonManager = Manager()
import aqt.utils  # noqa: E402

aqt.utils.showInfo = lambda text, **_k: told.append(text)


def package(name, where, title="x.ankiaddon"):
    path = os.path.join(where, title)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("manifest.json", json.dumps({"package": name, "name": name}))
        z.writestr("__init__.py", "")
    return path


away = tempfile.mkdtemp()
ours, other = package("rt_rwkv", away, "Remaining_Time.ankiaddon"), package("somebody_elses", away, "tool.ankiaddon")
app_class, app = aqt.AnkiApp, QApplication.instance()


def opened(path):
    """As iOS hands a file to Qt while Kioku runs: a FileOpen event for the application."""
    return app_class.event(app, types.SimpleNamespace(type=lambda: QEvent.Type.FileOpen, url=lambda: QUrl.fromLocalFile(path)))


check("Kioku's own add-on, opened: installed at once, no question", opened(ours) and installed == [("Remaining_Time.ankiaddon", True)] and not to_anki, (installed, to_anki))
check("... and it says what is left to do", len(told) == 1 and "Close Kioku fully and open it again" in told[0], told)
check("... the file itself stays where it is", os.path.exists(ours))
check("somebody else's: Anki asks, as before", opened(other) and [os.path.basename(p) for p in to_anki] == ["tool.ankiaddon"] and len(installed) == 1, (installed, to_anki))
mw.addonManager = types.SimpleNamespace(install=lambda *a, **k: types.SimpleNamespace(errmsg="zip"))
openin._last = ("", 0.0)
opened(ours)
check("one that can't be installed: Anki's own way, with its message", len(to_anki) == 2 and len(told) == 1, to_anki)
mw.addonManager = Manager()
bad = os.path.join(away, "broken.ankiaddon")
open(bad, "w").write("no zip")
check("a broken file is not ours", openin.own_package(bad) == "" and openin.own_package(os.path.join(away, "gone.ankiaddon")) == "")

safestart.documents_dir = safestart.documents_dir = lambda: away
box = os.path.join(away, "Inbox")
os.makedirs(box)
installed.clear()
openin._last = ("", 0.0)
fresh, picture = package("rt_rwkv", box, "Remaining.ankiaddon"), os.path.join(box, "photo.png")
open(picture, "w").write("x")
real_fresh = openin.FRESH
openin.FRESH = -1
openin._inbox()
check("the Inbox: an old file is left alone", not installed and os.path.exists(fresh))
openin.FRESH = real_fresh
openin._inbox()
check("... a fresh one is opened, and cleared away", installed == [("Remaining.ankiaddon", True)] and not os.path.exists(fresh) and os.path.exists(picture), installed)
openin._last = ("", 0.0)
openin._inbox()
check("... once", len(installed) == 1)
kit.config.save({"open_in": False})
package("rt_rwkv", box, "Again.ankiaddon")
openin._inbox()
check("the switch off: nothing", len(installed) == 1)
kit.config.save({"open_in": True})

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
