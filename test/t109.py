"""-109: a window with a drop-down menu, closed, doesn't end the app (scrolling.py, editorpage.py); the touch after the one that
stopped a coasting list counts (glide.py); ☰ upright: Kioku's touches first at the top edge, a swipe from the left edge, and what the log
says of a tap (floating.py, uikit.py, edgeback.py, bartap.py).
"""
import gc
import os
import re
import sys
import time
import traceback
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402
import browse84  # noqa: E402

env = ui39.Env()
import aqt  # noqa: E402
from aqt.qt import (  # noqa: E402
    QApplication, QComboBox, QCoreApplication, QDialog, QEvent, QListWidget, QMenuBar, QMouseEvent, QObject, QPoint, QPointF, QScroller, Qt,
    QTimer, QTreeWidget, QVBoxLayout)
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import pages as kit_pages  # noqa: E402
from kioku.custom.core import uikit  # noqa: E402
from kioku.custom.bars import bartap, floatcheck, floating, topbar  # noqa: E402
from kioku.custom.browse import editorpage  # noqa: E402
from kioku.custom.decks import deckmenu  # noqa: E402
from kioku.custom.input import edgeback, flicks, glide, scrolling, scrollpaint  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)



# --- windows that close -----------------------------------------------------------------------------------------


def lives(what):
    """what() in a process of its own: does that one get through it?"""
    pid = os.fork()
    if not pid:
        try:
            what()
        except BaseException:
            traceback.print_exc()
            os._exit(3)
        os._exit(0)
    return os.waitpid(pid, 0)[1] == 0


def a_window(parent, kind):
    window = QDialog(parent)
    holder = kind(window)
    if kind is not QTreeWidget:
        holder.addItems(map(str, range(200)))
    rows = holder.view() if kind is QComboBox else holder.header() if kind is QTreeWidget else holder
    QVBoxLayout(window).addWidget(holder)
    window.show()
    scrolling.scan(window)
    assert rows.viewport().property("kcCoast")
    return window


def windows(parent, kind):
    """Python clears what nothing holds any more, and only then does Qt take the window away."""
    gc.disable()  # (at its own time otherwise)
    for _ in range(4):
        window = a_window(parent, kind)
        window.close()
        window.deleteLater()
        del window
        gc.collect()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def cleared(show):
    """The functions Python's garbage collection would clear, once show() has shown its windows, while Qt still calls them."""
    from PyQt6 import sip

    gc.collect()
    gc.disable()
    gc.set_debug(gc.DEBUG_SAVEALL)  # (kept in gc.garbage instead)
    try:
        shown = show()
        gc.collect()
        names = set()
        for thing in [o for o in gc.garbage if isinstance(o, QObject) and not sip.isdeleted(o)]:  # (wrappers nobody holds)
            own = [*vars(thing).values(), *vars(type(thing)).values()]
            names |= {f"{f.__qualname__} ({type(thing).__name__})" for f in gc.get_referents(thing)
                      if isinstance(f, types.FunctionType) and not any(f is o for o in own)}
        return names, shown
    finally:
        gc.garbage.clear()
        gc.set_debug(0)
        gc.enable()


forgotten = []


class Native:
    _scripts: list = []

    def set_user_scripts(self, new):
        pass

    def load_url(self, url, headers=None):
        pass

    def close(self):
        pass


def given():
    """An editor's page made ahead, and the page of the editor it went to."""
    ahead = object.__new__(editorpage.Ahead)
    ahead.native, ahead.page = Native(), QObject()
    page = QObject()
    editorpage.give(ahead, page)
    return id(ahead), page


def editor_page():
    gc.disable()
    for _ in range(4):
        _n, page = given()
        page.itself = page
        page.deleteLater()
        del page
        gc.collect()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


for what, kind in (("drop-down menu", QComboBox), ("column header", QTreeWidget), ("list", QListWidget)):
    check(f"a window with a {what}, closed: no crash", lives(lambda: windows(aqt.mw, kind)) and lives(lambda: windows(None, kind)))
fractional, scrollpaint.fractional = scrollpaint.fractional, lambda: True  # (as on the phone: repaint_when_still)
names, shown = cleared(lambda: [a_window(aqt.mw, kind) for kind in (QComboBox, QTreeWidget, QListWidget)])
check("nothing Qt still calls is left to Python's clearing: these windows, open", not names, names)
for window in shown:
    window.close()
    window.deleteLater()
del window, shown
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
scrollpaint.fractional = fractional
server, aqt.mw.mediaServer = getattr(aqt.mw, "mediaServer", None), types.SimpleNamespace(clear_page_html=forgotten.append)
check("an editor given the page made ahead: the same", lives(editor_page))
number, page = given()
gc.collect()
check("... its text is there for a reload until it closes", not forgotten)
page.deleteLater()
QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
check("... and forgotten once after", forgotten == [number] and not getattr(editorpage, "_given", {1}), forgotten)
aqt.mw.mediaServer = server
held = []
for where in ("custom", "addons"):
    for base, _dirs, names in os.walk(os.path.join(ROOT, where)):
        for n in names:
            if n.endswith(".py"):
                with open(os.path.join(base, n), encoding="utf8") as f:
                    held += [f"{n}: {x}" for x in re.findall(r"destroyed\.connect\(\s*(?:lambda|partial).*", f.read())]
check("no function that only `destroyed` holds", not held, held)

# --- lists that coast -------------------------------------------------------------------------------------------


class Frames:
    """A screen of 60 frames a second."""

    def __init__(self, call):
        self.timer = QTimer(env.mw)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(4)
        self.timer.timeout.connect(self.tick)
        self.call, self.n = call, 0

    def now(self):
        return time.monotonic()

    def run(self, yes):
        self.n = int(self.now() * 60)
        (self.timer.start if yes else self.timer.stop)()

    def tick(self):
        n = int(self.now() * 60)
        if n != self.n:
            self.n = n
            self.call((n + 1) / 60)


glide._state.frames = Frames
for _ in range(12):
    browse84._fill(env.mw.col)


def browse():
    window = browse84.opened(env)
    scrolling.scan(window)
    env.settle()
    env.settle()
    return window


names, b = cleared(browse)
check("... and Browse", not names, names)
check("... what is held for a list goes with it", len(getattr(scrolling, "_held", ())) < 12, len(getattr(scrolling, "_held", ())))
cards = b.form.tableView
usual, last = QApplication.doubleClickInterval(), {"at": 0.0, "pos": QPoint(-99, -99)}
left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


def finger(view, path, step=6):
    """A touch along path. Two on one spot within Qt's double-click interval are a double click, as on the phone (QTest avoids that)."""
    window = view.window().windowHandle()
    at = [view.viewport().mapTo(view.window(), QPoint(60, y)) for y in path]
    now, twice = time.monotonic(), QApplication.doubleClickInterval() / 1000
    if now - last["at"] < twice and (at[0] - last["pos"]).manhattanLength() < 10:
        spot = QPointF(at[0])
        QApplication.sendEvent(window, QMouseEvent(QEvent.Type.MouseButtonDblClick, spot, QPointF(window.mapToGlobal(at[0])), left, left, none))
    else:
        QTest.mousePress(window, left, none, at[0])
    last.update(at=now, pos=at[0])
    for p in at[1:]:
        QTest.mouseMove(window, p)
        QTest.qWait(step)
    QTest.mouseRelease(window, left, none, at[-1])


def flick(view):
    at = view.viewport().height() * 2 // 3
    view.selectionModel().clear()
    view.verticalScrollBar().setValue(0)
    finger(view, list(range(at, at - 160, -20)))
    return at


def rest():
    end = time.time() + 8
    while time.time() < end and (cards._kc_glide.going or QApplication.doubleClickInterval() != usual):
        QTest.qWait(20)


check("the test's touches: two on one spot are a double click", usual > 100)
for n, wait in enumerate((200, 700)):
    at = flick(cards)
    QTest.qWait(wait)
    check(f"{wait} ms after a flick the list still coasts, and no two touches are a double tap",
          cards._kc_glide.going and QApplication.doubleClickInterval() == 1, cards._kc_glide.going, QApplication.doubleClickInterval())
    finger(cards, [at, at])
    QTest.qWait(80)
    check("... a touch stops it and is nothing else", not cards._kc_glide.going and not cards._kc_glide.caught
          and not cards.selectionModel().selectedIndexes(), cards._kc_glide.caught)
    if n:
        finger(cards, [at, at])
        QTest.qWait(60)
        check("... the next one, at once and on the same spot, picks the row", len({i.row() for i in cards.selectionModel().selectedIndexes()}) == 1)
    else:
        stopped = cards.verticalScrollBar().value()
        finger(cards, list(range(at, at - 160, -20)))
        check("... the next one, at once and on the same spot, scrolls", cards.verticalScrollBar().value() > stopped + 80,
              cards.verticalScrollBar().value() - stopped)
    rest()
    check("... and at rest a double tap is one again", QApplication.doubleClickInterval() == usual, QApplication.doubleClickInterval())

window = QDialog()
rows = QListWidget(window)
rows.addItems(map(str, range(400)))
rows.resize(300, 400)
window.resize(300, 400)
window.show()
env.settle()
scrolling.scan(window)
spot = QPoint(60, 300)
QTest.mousePress(window.windowHandle(), left, none, spot)
for y in range(290, 180, -10):
    QTest.mouseMove(window.windowHandle(), QPoint(60, y))
    QTest.qWait(4)
dragging = QScroller.scroller(rows.viewport()).state() == QScroller.State.Dragging and QApplication.doubleClickInterval() == 1
QTest.mouseRelease(window.windowHandle(), left, none, QPoint(60, 180))
window.close()
window.deleteLater()
del rows, window
rest()
check("a list closed as it moves: double taps come back by themselves", dragging and QApplication.doubleClickInterval() == usual
      and not flicks._moving.lists, dragging, QApplication.doubleClickInterval())
b.close()
env.settle()

# --- ☰ upright --------------------------------------------------------------------------------------------------
kept = {k: getattr(floating._s, k) for k in ("on", "home", "native", "noted", "watch", "broken")}
state, top, covered, way = aqt.mw.state, floating._safe_top, floatcheck.covered, uikit._landscape
floating._safe_top, floatcheck.covered, uikit._landscape = lambda: 59, lambda _w: False, lambda: False
kit.config.save({"page_behind": True, "bar_style": "capsule", "edge_first": True, "edge_back": True, "topbar": True})
answers, asked = {}, []


def override(_cls, selector, _answers, _takes, func):
    answers[selector] = func
    return True


ios = {"sys": types.SimpleNamespace(platform="ios"), "objc": types.SimpleNamespace(override=override),
       "_controller": lambda: types.SimpleNamespace(setNeedsUpdateOfScreenEdgesDeferringSystemGestures=lambda: asked.append(1))}
real = {k: getattr(uikit, k) for k in ios}
vars(uikit).update(ios)
TOP, BOTTOM = uikit.UI_RECT_EDGE_TOP, uikit.UI_RECT_EDGE_BOTTOM


def edges(iphones_own=0):
    uikit.update_edges()
    func = answers.get(b"preferredScreenEdgesDeferringSystemGestures")
    return func(lambda: iphones_own) if func else 0


aqt.mw.state = "deckBrowser"
vars(floating._s).update(on=True, home=False, watch=True, broken="")
check("the decks pass behind the bar: iOS's swipes as usual (-110)", edges() == 0)
aqt.mw.state = "review"
check("in a review Kioku's touches go first at both ends", edges() == TOP | BOTTOM and edges(8) == TOP | BOTTOM | 8, edges())
kit.config.save({"edge_first": False})
check("... Kioku First at the Screen Edges off: as usual", edges() == 0)
kit.config.save({"edge_first": True})
edges()
aqt.mw.state = "overview"
check("a deck's page as the decks", edges() == 0 and edges(8) == 8, edges())
n = len(asked)
uikit.update_edges()
check("... and iOS is asked again only when it changes", len(asked) == n == 4, asked)
uikit._landscape = lambda: True
floating._safe_top = lambda: 0
check("in landscape at both ends, as before", edges() == TOP | BOTTOM)
uikit._landscape = lambda: False
floating._safe_top = lambda: 59
aqt.mw.state = "deckBrowser"

opened, pressed, there = [], [], [True]
real_menus, topbar.show_menus, real_bar = topbar.show_menus, lambda: opened.append(1), aqt.mw.toolbarWeb
aqt.mw.toolbarWeb = types.SimpleNamespace(eval=pressed.append, width=lambda: 393,
                                          evalWithCallback=lambda js, then: (pressed.append(js), then(there[0])))
W, H = 393.0, 35.0
TopToolbar = type("TopToolbar", (), {})


def log():
    return ui39.LOG.getvalue()


def tap(x, says=None):
    bartap.began(x, 17, W, H)
    bartap.tapped(x, 17, W, H, lambda: "UIView 0,0 393x35")
    if says:
        bartap._message((False, None), says, TopToolbar())
    QTest.qWait(330)


tap(20, "kcmenu")
check("a tap the bar's page hears: the log says so, once", log().count("a tap on the top bar reaches its page") == 1 and bartap._s.told)
tap(200, "decks")
check("... and not again", log().count("a tap on the top bar reaches its page") == 1)
QTest.qWait(200)
check("☰'s menu isn't up after its tap: that too", log().count("☰'s menu isn't up") == 1)
there[0] = False
tap(200)
check("a tap between two buttons isn't one that was lost", bartap._s.missed == 0 and "didn't reach its page" not in log())
there[0] = True
tap(200)
check("one on a button is: pressed, and noted", bartap._s.missed == 1 and len(pressed) == 2
      and "didn't reach its page; there: UIView 0,0 393x35" in log(), bartap._s)
tap(20)
check("☰'s: opened from here", opened == [1] and bartap._s.missed == 2, bartap._s)
check("the finger's own click, only late, counts before Kioku's", "kcHit" in bartap.PRESS_JS and "isTrusted" in bartap.HIT_JS)
content = types.SimpleNamespace(head="", body="")
kit_pages._dress(content, TopToolbar())
kit_pages._dress(content, types.SimpleNamespace())
check("... which the bar's page keeps", content.head.count("kcHit") == 1)
tap(20)
lost, handled = bartap._s.missed, bartap._message((False, None), "kcmenu", TopToolbar())
check("☰ opened from here, and its page hears the tap after all: one menu, and no tap was lost", lost == 3 and handled == (True, None)
      and bartap._s.missed == 0 and "did hear that tap, only late" in log(), lost, handled, bartap._s)
aqt.mw.toolbarWeb, topbar.show_menus = real_bar, real_menus
vars(uikit).update(real)

floating._s.on = False
from kioku.custom.input import touch  # noqa: E402

aqt.mw.form.menubar, aqt.mw.toolbarWeb = QMenuBar(aqt.mw), types.SimpleNamespace(mapToGlobal=aqt.mw.mapToGlobal, height=lambda: 41)
front, touch._front_window = touch._front_window, lambda: None
edgeback._swiped(120, 4, 400)
menu = QApplication.activePopupWidget()
check("a swipe from the left edge on the deck list: ☰'s menu, Settings on top", menu is not None and menu.actions()[0].text().startswith("Settings"), menu)
check("... with a menu open, nothing", edgeback.go_back() == "")
menu.close()
QTest.qWait(50)
deckmenu._s["dim"] = 1
check("... nor with a deck's own sheet open", edgeback.go_back() == "" and QApplication.activePopupWidget() is None)
deckmenu._s["dim"] = 0
kit.config.save({"topbar": False})
check("... nor without the kit's top bar", edgeback.go_back() == "")
kit.config.save({"topbar": True})
moved = []
real_move, aqt.mw.moveToState = aqt.mw.moveToState, moved.append
for where, want in (("overview", "deckBrowser"), ("review", "overview")):
    aqt.mw.state = where
    edgeback.go_back()
    check(f"from {where}: back, as before", moved[-1:] == [want], moved)
aqt.mw.moveToState, touch._front_window, aqt.mw.toolbarWeb = real_move, front, real_bar
aqt.mw.state, floating._safe_top, floatcheck.covered, uikit._landscape = state, top, covered, way
vars(floating._s).update(kept)

print("FAILED:" if failed else "all good", failed or "")
sys.stdout.flush()
os._exit(1 if failed else 0)
