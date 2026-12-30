"""-120: typing in Browse (browsetyping.py): Anki's own Browse at an iPhone's size, with a keyboard that comes and goes, and Qt's question
for the text cursor. (The editor's page: t117.py.) iOS's side is a stand-in: which view has the keyboard, and WebKit's scroll.

    python3 t120.py
"""
import os
import sys
import types

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False)
import browse84  # noqa: E402
from aqt.qt import QGuiApplication, QInputMethodQueryEvent, QLineEdit, QPoint, QRect, Qt, QWidget  # noqa: E402
from kioku.custom.browse import browsetyping as bt  # noqa: E402

browse84._fill(env.mw.col)
b = browse84.opened(env)
form, split = b.form, b.form.splitter
area = form.fieldsArea
KEYS = 852 - 336 - 45
page = {"typing": True, "back": 0}
bt._open = lambda: b
bt._typing = lambda _b: page["typing"]
bt._view = lambda _b: "view"
bt._put_back = lambda _v: page.__setitem__("back", page["back"] + 1) or "x"


def low():
    """The lower edge of the editor's page on the screen."""
    w = area.layout().itemAt(0).widget()
    return w.mapToGlobal(QPoint(0, w.height())).y()


def settle():
    for _ in range(4):
        env.settle()


check("the card is on top", b._kc_parts is not None and area.mapToGlobal(QPoint(0, 0)).y() < form.tableView.mapToGlobal(QPoint(0, 0)).y())
for name, share in (("a low card", 25), ("as it comes", 46), ("a high card", 80)):
    total = sum(split.sizes())
    split.setSizes([total * share // 100, total - total * share // 100])
    settle()
    was, end = split.sizes(), low()
    bt.fit(KEYS)
    settle()
    check(f"{name}: with the keyboard the editor ends where it begins", abs(low() - KEYS) <= 1, (end, low(), KEYS))
    check(f"{name}: and starts where it did", split.mapToGlobal(QPoint(0, 0)).y() == b.mapToGlobal(QPoint(0, 0)).y() + split.mapTo(b, QPoint(0, 0)).y())
    bt.fit(KEYS + 45)  # (its row of suggestions goes)
    settle()
    check(f"{name}: another height of it", abs(low() - KEYS - 45) <= 1, low())
    bt.fit(None)
    settle()
    check(f"{name}: as it was once it goes", split.sizes() == was and low() == end, (was, split.sizes(), end, low()))
check("WebKit's own scroll is put back", page["back"] > 0)

bt.fit(KEYS)
settle()
total = sum(split.sizes())
split.setSizes([500, total - 500])
split.splitterMoved.emit(500, 1)  # (a finger on the bar)
settle()
check("moved by hand meanwhile: nothing of the page under the keyboard", abs(low() - KEYS) <= 1, low())
moved = split.sizes()
bt.fit(None)
settle()
check("... and the bar stays where it was put", split.sizes() == moved and area.contentsMargins().bottom() == 0, (moved, split.sizes()))

page["typing"] = False
bt.fit(KEYS)
settle()
check("the search field's keyboard moves nothing", split.sizes() == moved)
page["typing"] = True
bt.fit(KEYS)
settle()
page["typing"] = False
bt.fit(KEYS)
settle()
check("from the page to the search field: as it was", split.sizes() == moved, (moved, split.sizes()))
page["typing"] = True

b._kc_parts, parts = None, b._kc_parts  # (as with the phone on its side: the card to the screen's foot)
bt.fit(KEYS)
settle()
check("without the card on top: a margin, no other heights", split.sizes() == moved and abs(low() - KEYS) <= 1, (low(), split.sizes()))
bt.fit(None)
settle()
check("... and gone with it", area.contentsMargins().bottom() == 0)
b._kc_parts = parts

check("where a keyboard begins", [bt._top_of(516, 336, 852), bt._top_of(852, 336, 852), bt._top_of(300, 200, 852), bt._top_of(0, 0, 852)]
      == [516, None, None, None])

# --- Qt's question --------------------------------------------------------------------------------------------------
ASKED = Qt.InputMethodQuery.ImCursorRectangle


def cursor(w):
    e = QInputMethodQueryEvent(ASKED)
    QGuiApplication.sendEvent(w, e)
    v = e.value(ASKED)
    return QRect(int(v.x()), int(v.y()), int(v.width()), int(v.height()))


table = form.tableView
table.selectRow(3)
check("Qt takes the list's chosen row for a text cursor", cursor(table) == table.visualRect(table.currentIndex()), cursor(table))
no = bt._no_cursor()
no.follow(table)
check("now it has none", cursor(table).isNull(), cursor(table))
plain = QWidget(b)
plain.resize(50, 90)
check("... any other widget: its height", cursor(plain).height() == 90)
no.follow(plain)
check("none either", cursor(plain).isNull())
field = QLineEdit(b)
no.follow(field)
check("a field has its own", not cursor(field).isNull() and cursor(field).height() < 40)
check("what lost the focus is let go", not cursor(table).isNull())
field.deleteLater()
settle()
no.follow(table)
no.follow(types.SimpleNamespace())
check("a widget that is gone, and what is no widget, are no matter", no.at is None)

bt.fit(KEYS)
settle()
form.splitter.saveState = lambda: page.__setitem__("saved", split.sizes()) or type(split).saveState(split)
b._closeWindow()
check("closed with the keyboard up: the heights saved are the ones before it", page.get("saved") == moved, (page.get("saved"), moved))
print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
