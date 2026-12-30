"""-130: Anki's windows and menus are put together once. A menu taller than the screen draws its list once, a row's change
draws it again; Browse's sidebar has no page before Browse is there (browse/sidetree.py); Choose Deck asks once for the
height of its rows. Browse's View has no Full Screen. Needs KIOKU_APP and KIOKU_REAL.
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


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else more), flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import browse84  # noqa: E402
from aqt.browser.browser import Browser  # noqa: E402
from kioku.custom import config  # noqa: E402
from kioku.custom.browse import sidepage  # noqa: E402
from kioku.custom.system import nofullscreen  # noqa: E402
from kioku.custom.ui import menupanel, menus  # noqa: E402
from PyQt6.QtCore import QEvent, QObject, QPoint  # noqa: E402
from PyQt6.QtGui import QAction  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication, QWidget  # noqa: E402

mw = env.mw


class Web(QWidget):
    """The sidebar's page, for what its maker asks of it (WebEngine doesn't start here)."""

    def __init__(self, parent=None, title=""):
        super().__init__(parent)

    def page(self):
        return types.SimpleNamespace(setBackgroundColor=lambda _c: None)

    def __getattr__(self, name):
        if name in ("set_bridge_command", "setZoomFactor", "setHtml", "eval", "cleanup"):
            return lambda *_a: None
        raise AttributeError(name)


sidepage.AnkiWebView = Web

# --- a menu taller than the screen --------------------------------------------------------------------
drawn, whole_list = [], menupanel.whole_list


def counted(menu):
    drawn.append((menu.width(), len(menu.actions())))
    return whole_list(menu)


menupanel.whole_list = counted
for _ in range(2):
    drawn.clear()
    menus.show(mw, [(f"Row {i}", lambda: None) for i in range(60)], QPoint(370, 100), title="Long")
    QTest.qWait(80)
    menu = menus._open[0]
    touch = menu._kc_touch
    check("a long list is drawn once as it opens", len(drawn) == 1 and touch.tall, drawn)
    menu.actions()[-1].setText("Another name")
    QTest.qWait(40)
    check("... again when a row changes", len(drawn) == 2, drawn)
    touch.scroll_to(200)
    menu.resize(menu.width(), menu.height() - 100)
    QTest.qWait(40)
    check("... not for another height, and it stays where it was scrolled to", len(drawn) == 2 and touch.tall and touch.offset == 200, drawn, touch.offset)
    menu.removeAction(menu.actions()[-1])
    QTest.qWait(40)
    check("... again when a row goes", len(drawn) == 3 and len(touch.rows) == len([a for a in menu.actions() if a.isVisible()]), drawn)
    menu.close()
    QTest.qWait(40)
menupanel.whole_list = whole_list

# --- Browse's sidebar ---------------------------------------------------------------------------------
sidepage.possible = lambda: True
now, made = {"in": False}, []
page_make, browser_init = sidepage.Page._make, Browser.__init__


def make(self):
    made.append((now["in"], self.view.browser.isVisible()))
    page_make(self)


def init(self, *args, **kwargs):
    now["in"] = True
    try:
        browser_init(self, *args, **kwargs)
    finally:
        now["in"] = False


sidepage.Page._make, Browser.__init__ = make, init
browse84._fill(mw.col)
for name, leave_open in (("the first opening", True), ("closed with its sidebar open", True), ("closed with it shut", False)):
    made.clear()
    browser = browse84.opened(env)
    check(f"Browse, {name}: no page for the sidebar as it opens", made == [], made)
    if name == "closed with its sidebar open":  # a tap on the sidebar's button before the page's time
        browser.showSidebar(True)
        QTest.qWait(50)
        check("... at once when the sidebar is opened", made == [(False, True)], made)
    QTest.qWait(900)
    check("... made once, with Browse there", made == [(False, True)], made)
    if name == "the first opening":
        row = browser.form.actionFullScreen
        check("Browse › View has no Full Screen, by its key neither", not row.isVisible() and not row.isEnabled())
        kept_window, aqt.dialogs._dialogs["Browser"][1] = aqt.dialogs._dialogs["Browser"][1], browser
        if getattr(mw.form, "actionFullScreen", None) is None:
            mw.form.actionFullScreen = QAction(mw)  # (the stand-in's menus don't have it)
        config.save({"enabled": False})
        nofullscreen.apply()
        check("... All Changes off: it is back in an open Browse", row.isVisible() and row.isEnabled())
        config.save({"enabled": True})
        nofullscreen.apply()
        check("... and on again: gone", not row.isVisible() and not row.isEnabled())
        aqt.dialogs._dialogs["Browser"][1] = kept_window
    browser.showSidebar(leave_open)
    QTest.qWait(300)
    browser.close()
    env.settle()
    QTest.qWait(100)
sidepage.Page._make, Browser.__init__ = page_make, browser_init

# --- Choose Deck, with many decks --------------------------------------------------------------------
from aqt.studydeck import StudyDeck  # noqa: E402
from kioku.custom.windows import rowlist  # noqa: E402

for i in range(400):
    mw.col.decks.id(f"Many::Deck {i:03}")
asked = [0]


class Styled(QObject):
    """How often Qt styles a widget again."""

    def __init__(self):
        super().__init__()
        self.count, self.which = 0, set()

    def eventFilter(self, obj, evt):  # noqa: N802
        if evt.type() == QEvent.Type.StyleChange and isinstance(obj, QWidget):
            self.count += 1
            self.which.add(id(obj))
        return False


hint = rowlist._Names.sizeHint


def size_hint(self, *args):
    asked[0] += 1
    return hint(self, *args)


rowlist._Names.sizeHint = size_hint
window = StudyDeck(mw, title="Choose Deck", accept="Choose", parent=mw, geomKey="selectDeck", callback=lambda _r: None)
QTest.qWait(150)
many = window.form.list.count()
check("Choose Deck: its rows are measured once or twice, not four times", many >= 400 and 0 < asked[0] < 2 * many, asked, many)
heights = {window.form.list.item(i).text().count("::") > 0: window.form.list.sizeHintForRow(i) for i in range(many)}
check("... a subdeck's row is as tall as its two lines need", heights == {False: rowlist.ROW, True: rowlist.ROW_TWO}, heights)
window.form.filter.setText("399")
window.form.filter.textEdited.emit("399")  # (as typed)
QTest.qWait(50)
check("... and the search works", window.form.list.count() == 1 and "399" in window.form.list.item(0).text(),
      [window.form.list.item(i).text() for i in range(min(4, window.form.list.count()))])
window.reject()
QTest.qWait(50)
for name in ("Many::Deck 180", "Many::Deck 399"):
    window = StudyDeck(mw, title="Choose Deck", accept="Choose", current=name, parent=mw, geomKey="selectDeck", callback=lambda _r: None)
    QTest.qWait(100)
    names = window.form.list
    at = names.visualItemRect(names.currentItem())
    check(f"the deck in use is in sight ({name})", names.currentItem().text() == name and at.top() >= 0 and at.bottom() <= names.viewport().height(),
          names.currentItem().text(), at, names.viewport().height())
    window.reject()
    QTest.qWait(50)
rowlist._Names.sizeHint = hint

from aqt.filtered_deck import FilteredDeckConfigDialog  # noqa: E402

styled = Styled()
QApplication.instance().installEventFilter(styled)
dialog = FilteredDeckConfigDialog(mw)
QTest.qWait(200)
QApplication.instance().removeEventFilter(styled)
print(f"     Filtered Deck: {styled.count} stylings of {len(styled.which)} widgets")
check("Filtered Deck: its widgets aren't styled eight times each", 0 < styled.count < 6.5 * len(styled.which), styled.count, len(styled.which))
dialog.close()

print("all passed" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
