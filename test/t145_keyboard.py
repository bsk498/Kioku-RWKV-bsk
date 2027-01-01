"""-145: the keyboard and a window's height. Kioku ends a window's contents above the iPhone's keyboard from build 128 on; where
the kit, or Qt, has another way the window keeps its height (windows/keyboardroom.py). iOS's side is a stand-in: Kioku's own
code is told where the keyboard is. On 126, which leaves every window as it is, the same has to be so.

    python3 t145_keyboard.py
"""
import os
import sys
import types

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []


def check(name, ok, *detail):
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else detail), flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402
import web94  # noqa: E402

web94.FakeWeb.motion = "reduce"
b = web94.Bench()
import aqt.forms  # noqa: E402
import browse84  # noqa: E402
import kioku.windows as windows  # noqa: E402
from aqt.addons import ConfigEditor  # noqa: E402
from aqt.qt import QDialog, QHBoxLayout, QLineEdit, QPlainTextEdit, QPoint, QRect, QScrollArea, Qt, QTabWidget, QVBoxLayout, QWidget  # noqa: E402

from kioku.custom.browse import browsetyping as bt  # noqa: E402

env = b.env
HIGH = 336
KEYS = 852 - HIGH
newer = hasattr(windows, "_platform_keyboard")  # (build 128 on: an iPhone's keyboard is looked at)
frame = [None]
windows.sys = types.SimpleNamespace(platform="ios")
windows._platform_keyboard = lambda: frame[0]
windows._available = lambda: QRect(0, 0, 393, 852)


def keyboard(up):
    frame[0] = (0.0, float(KEYS), 393.0, float(HIGH)) if up else None
    windows._manager._relayout_windows()  # (as Kioku is told by UIKit)
    env.settle(8)


def low(w):
    return w.mapToGlobal(QPoint(0, w.height())).y()


# --- what Kioku does, where the kit has nothing of its own ---------------------------------------------------------------
class QWebEngineView(QWidget):  # noqa: N801 (Kioku knows a web view by this name)
    def __init__(self):
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)


def window(filled, tabs=False):
    w = QDialog()
    box = QVBoxLayout(w)
    if tabs:
        page = QWidget()
        QVBoxLayout(page).addWidget(filled)
        strip = QTabWidget()
        strip.addTab(page, "Notes")
        strip.addTab(QWidget(), "More")
        box.addWidget(strip)
    else:
        box.addWidget(filled, 1)
    w.resize(393, 852)
    w.show()
    env.settle(8)
    filled.setFocus()
    env.settle()
    return w


for what, filled, tabs in (("a text box", QPlainTextEdit(), False), ("a page (an editor)", QWebEngineView(), False),
                           ("a page in a tab", QWebEngineView(), True)):
    plain = window(filled, tabs)
    free = low(filled)
    keyboard(True)
    check(f"{what} in a window of another kind is Kioku's: above the keyboard from build 128 on",
          filled.hasFocus() and (low(filled) <= KEYS if newer else low(filled) == free), newer, free, low(filled))
    keyboard(False)
    check("... and back", low(filled) == free, free, low(filled))
    plain.close()


class Row(QWidget):
    """An add-on's, with a parentWidget of its own."""

    def __init__(self, parent):
        super().__init__(parent)
        self.parentWidget = parent
        QHBoxLayout(self).addWidget(QLineEdit())


theirs = QDialog()
area, inside = QScrollArea(), QWidget()
area.setWidgetResizable(True)
area.setWidget(inside)
row = Row(theirs)
QVBoxLayout(inside).addWidget(row)
QVBoxLayout(theirs).addWidget(area)
theirs.show()
env.settle(8)
row.findChild(QLineEdit).setFocus()
env.settle()
try:
    keyboard(True)
    raised = None
except TypeError as e:
    raised = e
check("an add-on's widget that hides Qt's parentWidget: the windows are laid out", raised is None, raised)
keyboard(False)
theirs.close()

# --- Settings ------------------------------------------------------------------------------------------------------------
prefs = b.open()
b.tap("Cards and Review")
was = b.host.web.height()
keyboard(True)
check("Settings keeps its height: its page brings the field into sight", b.host.web.height() == was, was, b.host.web.height())
keyboard(False)
prefs.hide()
env.settle()

# --- a field in a scroll area --------------------------------------------------------------------------------------------
conf = {f"setting_{i}": f"text {i}" for i in range(18)}
aqt.forms.addonconf  # (loads the form; its web view is stubbed next)
ui39.stub_web_views()
over = QDialog()
over.mgr = types.SimpleNamespace(addonConfigDefaults=lambda _n: {}, addonConfigHelp=lambda _n: "",
                                 addon_meta=lambda n: types.SimpleNamespace(human_name=lambda: n))
ed = ConfigEditor(over, "demo", conf)
env.settle(10)
area = ed._kc_form.page.scroll
field = next(f for f in reversed(area.findChildren(QLineEdit)) if f.visibleRegion().boundingRect().height() == f.height())
check("(the last field that is in sight, lower than where the keyboard comes)", low(field) > KEYS, low(field))
field.setFocus()
env.settle()
keyboard(True)
check("an add-on's Config: the field typed in isn't cut off (Qt moves the window to it)",
      field.visibleRegion().boundingRect().height() == field.height(), low(area), low(field))
keyboard(False)
ed._kc_form.finish_typing()
ed.close()
env.settle()

# --- Browse, the card on top ---------------------------------------------------------------------------------------------
browse84._fill(env.mw.col)
br = browse84.opened(env)
bt._open = lambda: br
bt._typing = lambda _b: True
bt._view = lambda _b: "view"
bt._put_back = lambda _v: ""
card = br.form.fieldsArea
top, heights = card.mapToGlobal(QPoint(0, 0)).y(), br.form.splitter.sizes()
check("(the card is on top)", br._kc_parts is not None and top < 300, top)
keyboard(True)
bt.fit(KEYS)
env.settle(8)
check("Browse: the card has all the room above the keyboard", abs(low(card) - card.contentsMargins().bottom() - KEYS) <= 1
      and card.mapToGlobal(QPoint(0, 0)).y() == top, low(card), card.contentsMargins().bottom(), br.form.splitter.sizes())
keyboard(False)
bt.fit(None)
env.settle(8)
check("... and its own again", br.form.splitter.sizes() == heights, heights, br.form.splitter.sizes())

# the list on top, as Anki has it: Kioku's way, and the kit's adds no second gap to it
br._kc_parts, parts = None, br._kc_parts
keyboard(True)
bt.fit(KEYS)
env.settle(8)
check("Browse without it: nothing of the editor under the keyboard, and the room for it made once",
      card.contentsMargins().bottom() == max(0, low(card) - KEYS), low(card), card.contentsMargins().bottom(), br.form.splitter.sizes())
keyboard(False)
bt.fit(None)
env.settle(8)
br._kc_parts = parts
print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
