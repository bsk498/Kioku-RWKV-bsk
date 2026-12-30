"""-128: Browse's sidebar shows its rows from the first moment (sidepage.py: the page is drawn unseen before the sidebar opens,
and Anki's list stands in until then), and a name too long for an alert's button is written smaller (alertpanel.py).

The page runs in Chromium (web94.FakeWeb), which is told what iOS does: nothing is drawn of a page that is in no window.
(The D-pad: t116.py.)
"""
import os
import sys
import types

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.webview  # noqa: E402
import aqt.browser.sidebar.tree as tree  # noqa: E402
import browse84  # noqa: E402
import web94  # noqa: E402
from aqt.qt import QDir, QFont, QFontMetrics, QLabel, QMessageBox, QPoint, QPushButton, Qt, QTimer  # noqa: E402
from aqt.browser.sidebar.toolbar import SidebarTool  # noqa: E402
from aqt.utils import ask_user_dialog  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.browse import sidelook, sidepage, sidetree  # noqa: E402
from kioku.custom.core import uikit  # noqa: E402
from kioku.custom.rwkv import rwkvnow, rwkvpop  # noqa: E402
from kioku.custom.ui import textsize  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- an alert's buttons -----------------------------------------------------------------------------------------------


def written(button):
    """How wide its name is drawn, in points, and the button."""
    image = button.grab().toImage()
    share, y = image.width() / button.width(), range(image.height() // 4, image.height() * 3 // 4)
    ground = image.pixelColor(image.width() // 2, image.height() // 8)

    def inked(x):
        return any(abs(image.pixelColor(x, at).lightness() - ground.lightness()) > 60 for at in y)

    columns = [x for x in range(int(8 * share), int(image.width() - 8 * share)) if inked(x)]
    return (columns[-1] - columns[0] + 1) / share if columns else 0


def whole(button):
    """How wide it is when nothing is cut off."""
    font = QFont(button.font())
    if button.isDefault():
        font.setWeight(QFont.Weight.DemiBold)
    return QFontMetrics(font).tightBoundingRect(button.text()).width()


def alert(names, default=0):
    box = ask_user_dialog("The RWKV model has changed. Build its state from review history now?", callback=lambda _i: None,
                          buttons=[*names, QMessageBox.StandardButton.Cancel], default_button=default, parent=env.mw, title="RWKV State Cache")
    env.settle(8)
    return box, {b.text(): b for b in box.findChildren(QPushButton) if b.isVisible()}


BOTH, FSRS = "Build State + Calibration Data", "Build Deck Now in FSRS Order"
for name, default in ((BOTH, 0), (BOTH, 1), (FSRS, 0), (FSRS, 1)):
    box, buttons = alert(["Build State Only", name], default)
    got = {text: (round(written(b)), whole(b), b.font().pixelSize()) for text, b in buttons.items()}
    check(f"\"{name}\"{' (the blue one)' if default else ''} is all there", got[name][0] >= got[name][1] - 1.5, got)
    check("... and the short names are as large as ever", got["Build State Only"][2] == got["Cancel"][2] == 17, got)
    box.hide()
    env.settle(2)
LONGEST = "Build the State and All of Its Calibration Data Now"
box, buttons = alert(["Build State Only", LONGEST])
check("a name no size would fit doesn't become too small to read", buttons[LONGEST].font().pixelSize() == 12, buttons[LONGEST].font().pixelSize())
check("... and the buttons are equally wide", len({b.width() for b in buttons.values()}) == 1, [b.width() for b in buttons.values()])
box.hide()
env.settle(2)

# at another Text Size (a style sheet's sizes are scaled once, not twice)
textsize._wrap_qt()
for textsize.FACTOR[0], sizes in ((0.85, (14, 14)), (1.235, (21, 16))):
    box, buttons = alert(["Build State Only", BOTH])
    got = {text: (round(written(b)), whole(b), b.font().pixelSize()) for text, b in buttons.items()}
    check(f"Text Size {textsize.FACTOR[0]:.0%}: the names fit, and only a long one is smaller",
          got[BOTH][0] >= got[BOTH][1] - 3 and got["Cancel"][2] == sizes[0] and got[BOTH][2] >= sizes[1], got)
    box.hide()
    env.settle(2)
textsize.FACTOR[0] = 1.0

# --- iOS's part of it: a stand-in for each class, with only what iOS has -------------------------------------------------
if hasattr(uikit, "unseen_place"):
    from collections import namedtuple

    rubicon = open(os.path.join(os.environ["KIOKU_APP"], "app_packages", "rubicon", "objc", "__init__.py"), encoding="utf8").read()
    Point, Size, Rect = namedtuple("Point", "x y"), namedtuple("Size", "width height"), namedtuple("Rect", "origin size")

    class View:
        def __init__(self, w=0, h=0):
            self.bounds, self.frame, self.over, self.alpha, self.touch, self.mask = Rect(Point(0, 0), Size(w, h)), None, [], 1, True, 0
            self.parent = None

        def alloc(self):
            return View()

        def initWithFrame_(self, frame):  # noqa: N802
            self.bounds = self.frame = frame
            return self

        def setFrame_(self, frame):  # noqa: N802
            self.frame = frame

        def setAlpha_(self, alpha):  # noqa: N802
            self.alpha = alpha

        def setUserInteractionEnabled_(self, on):  # noqa: N802
            self.touch = on

        def setAutoresizingMask_(self, mask):  # noqa: N802
            self.mask = mask

        def addSubview_(self, view):  # noqa: N802
            self.insertSubview_atIndex_(view, len(self.over))

        def insertSubview_atIndex_(self, view, at):  # noqa: N802
            if view.parent is not None:
                view.parent.over.remove(view)
            view.parent = self
            self.over.insert(at, view)

    window, shown, bar, page_view = View(400, 800), View(300, 600), View(), View()
    window.addSubview_(bar)
    views = {1: window, 2: shown}
    objc, webview = types.ModuleType("rubicon.objc"), types.ModuleType("kioku_platform.webview")
    objc.CGPoint, objc.CGSize, objc.CGRect = Point, Size, Rect
    objc.ObjCClass, objc.ObjCInstance = lambda _name: View(), lambda pointer: views[pointer.value]
    webview.prop = getattr
    was = {name: sys.modules.get(name) for name in ("rubicon", "rubicon.objc", "kioku_platform.webview")}
    sys.modules.update({"rubicon": types.ModuleType("rubicon"), "rubicon.objc": objc, "kioku_platform.webview": webview})
    widget = lambda number: types.SimpleNamespace(winId=lambda: number)  # noqa: E731
    web = types.SimpleNamespace(page=lambda: types.SimpleNamespace(_web=types.SimpleNamespace(webview=page_view)))
    place = uikit.unseen_place(widget(1), 0.8)
    uikit.put_page(web, place)
    check("the unseen view: at the back of the window, see-through, untouchable, as wide as asked", window.over == [place, bar] and place.alpha == 0
          and not place.touch and place.frame.size == Size(320, 800), (window.over, place.alpha, place.touch, place.frame))
    check("... it follows the window, and the page is in it", place.mask == 2 | 4 | 16 and place.over == [page_view] and page_view.frame == place.bounds)
    uikit.put_page(web, uikit.view_of(widget(2)))
    check("the page goes from there into the sidebar", place.over == [] and shown.over == [page_view] and page_view.frame == shown.bounds)
    check("a web view without one of iOS's: nothing happens", uikit.put_page(None, place) is False)
    check("rubicon has all of these names", all(name in rubicon for name in ("CGPoint", "CGRect", "CGSize", "ObjCClass", "ObjCInstance")))
    for name, module in was.items():
        if module is None:
            del sys.modules[name]
        else:
            sys.modules[name] = module

# --- Browse's sidebar -------------------------------------------------------------------------------------------------
sidetree.AHEAD_MS = 60000  # (the test says when)
AWAY = """window.__away = true; Object.defineProperty(document, "hidden", { get: () => window.__away, configurable: true });"""


class Op:
    """QueryOp, at once."""

    def __init__(self, parent, op, success):
        self.op, self.success = op, success

    def run_in_background(self):
        self.success(self.op(env.mw.col))


tree.QueryOp = Op


class Web(web94.FakeWeb):
    """A page that is in no window until iOS puts it in one."""

    never = False  # it doesn't get to draw
    place = None

    def setHtml(self, html):  # noqa: N802
        super().setHtml(html)
        self.view.evaluate(AWAY)

    def cleanup(self):
        Web.gone = True

    def into(self, place):
        self.place = place
        if not Web.never:
            self.view.evaluate("""() => { window.__away = false; document.dispatchEvent(new Event("visibilitychange")); }""")

    def showEvent(self, _evt):  # noqa: N802
        QTimer.singleShot(0, lambda: self.into(self))  # (Kioku's webengine: a turn later)


class Place:
    """The see-through view."""

    there: list = []

    def __init__(self, share):
        self.share = share
        Place.there.append(self)

    def removeFromSuperview(self):  # noqa: N802
        Place.there.remove(self)


aqt.webview.AnkiWebView = sidepage.AnkiWebView = Web
sidepage.possible, sidepage.sys = lambda: True, types.SimpleNamespace(platform="ios")
uikit.unseen_place = lambda _window, share: Place(share)
uikit.put_page = lambda web, host: web.into(host)
uikit.view_of = lambda widget: widget
QDir.addSearchPath("icons", os.path.join(os.environ["KIOKU_APP"], "app_packages", "_aqt", "data", "qt", "icons"))
browse84._fill(env.mw.col)


def settle(n=4):
    for _ in range(n):
        env.settle()
        for w in Web.made:
            w.view.wait_for_timeout(40)  # (two frames)
            w.pump()
    env.settle()


def browse():
    b = browse84.opened(env)
    b.centralWidget().setMinimumWidth(1)  # (Kioku's own, on a phone)
    b.showSidebar(False)
    env.mw.toolbarWeb = None  # (strip.py asks for all that is around it)
    for less in (40, 0):  # (laid out once as it is now)
        b.resize(ui39.W, ui39.H - less)
        settle()
    return b, b.sidebar, b.sidebar._kc_sidebar.page


def open_it(b):
    b.showSidebar(True)
    b.resizeDocks([b.sidebarDockWidget], [int(ui39.W * 0.8)], Qt.Orientation.Horizontal)


def seen(side, page):
    """What there is to see: Anki's list, with rows, or the page, drawn."""
    rows = side.model() is not None and side.model().rowCount() > 0
    drawn = page.web is not None and page.web.isVisible() and page.drawn and page.web.place is page.web
    return "list" if side.isVisible() and rows else "page" if drawn else "nothing"


def shut(b):
    b.close()
    env.settle()
    while Web.made:
        Web.made.pop().context.close()


# (-127 had no such state: its page counts as drawn as soon as it shows)
if not hasattr(sidepage, "DRAWN_MS"):
    sidepage.Page.drawn = True

# made before the sidebar opens, as it is when Browse has been open for a second
b, side, page = browse()
side._kc_sidebar.before()
check("before the sidebar opens, the page is in Browse's window, unseen", page.web.place in Place.there and not page.web.isVisible(), page.web.place)
check("... as wide as the sidebar will be", Place.there and abs(Place.there[0].share - 0.8) < 0.01, [p.share for p in Place.there])
settle()
check("... and gets drawn there", page.drawn and page.web.place in Place.there)
open_it(b)
check("the sidebar opens: the drawn page is there in the same moment", seen(side, page) == "page", seen(side, page), page.web.place)
check("... and the unseen view is gone", not Place.there, Place.there)
settle()
check("... it stays", seen(side, page) == "page" and not side.isVisible() and not page.web.errors, page.web.errors)
b.showSidebar(False)
env.settle()
open_it(b)
check("opened again: at once", seen(side, page) == "page")

# iOS ends the page's process while the sidebar is open
Web.never = True
page.web.setHtml(sidelook.html(page.had, ""))
page.told('kcs:{"do": "ready", "id": 0, "v": null}')
check("the page starts anew: Anki's list until it is drawn", seen(side, page) == "list", seen(side, page))
Web.never = False
page.web.into(page.web.place)
settle()
check("... then the page", seen(side, page) == "page", seen(side, page))
shut(b)
check("closed: nothing of it stays in the window", not Place.there, Place.there)

# opened before the page is made
b, side, page = browse()
open_it(b)
check("opened at once: Anki's list, with its rows", seen(side, page) == "list", seen(side, page))
QTest.qWait(1)
check("... a moment later too", seen(side, page) == "list", seen(side, page))
side.setFocus()
settle()
check("... and the page once it is drawn", seen(side, page) == "page" and not side.isVisible(), seen(side, page))
check("... without the keyboard coming up", b.focusWidget() is not side.searchBar, b.focusWidget())
shut(b)

# it is never said to be drawn
Web.never = True
b, side, page = browse()
open_it(b)
settle()
check("a page that doesn't say it is drawn: the list at first", seen(side, page) == "list", seen(side, page))
QTest.qWait(getattr(sidepage, "DRAWN_MS", 0) + 100)
check("... and the page all the same after a moment", page.web.isVisible() and not side.isVisible())
shut(b)

# the sidebar's Select tool, while the page starts
b, side, page = browse()
open_it(b)
side.tool = SidebarTool.SELECT
settle()
for _ in range(sidepage.TRIES + 2):
    page.silent()
check("Select while the page starts: Anki's list, and the page isn't given up", side.isVisible() and not page.failed and not sidepage.failed, sidepage.failed)
side.tool = SidebarTool.SEARCH
Web.never = False
page.web.into(page.web.place)
settle()
check("... it is there for the other tool", seen(side, page) == "page", seen(side, page))

# iOS has ended its process, and it doesn't come back at once
page.silent()
check("one answer missing: nothing changes on the screen", seen(side, page) == "page", seen(side, page))
page.silent()
check("no answer again: Anki's list meanwhile", seen(side, page) == "list" and not page.failed, seen(side, page))
settle()
QTest.qWait(getattr(sidepage, "DRAWN_MS", 0) + 100)
check("... and the page once it answers again", seen(side, page) == "page", seen(side, page))
shut(b)

# it fails
b, side, page = browse()
side._kc_sidebar.before()
settle()
page.fail("a test")
open_it(b)
env.settle()
check("a page that fails: Anki's list, and nothing of the page stays", seen(side, page) == "list" and not Place.there, seen(side, page), Place.there)
shut(b)

# --- other names and figures without the room they need --------------------------------------------------------------
# RWKV's drop-down: opened while RWKV was ready, again while its state is built (a second line above the figures)
env.mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: None, monitor=types.SimpleNamespace(current=("ready", ""), folder=None))
rwkvnow.model = lambda: "Big (instant)"


def figures(state):
    env.mw.rwkv_dashboard.monitor.current = (state, "")
    menu = rwkvpop._ready()
    menu.popup(QPoint(20, 60))
    env.settle(6)
    cells = [(c.height(), c.heightForWidth(c.width())) for c in menu.findChildren(QLabel, "kcPopTile") if c.isVisible()]
    high = menu.height()
    menu.hide()
    env.settle(2)
    return cells, high


ready, busy, again = figures("ready"), figures("loading"), figures("ready")
check("RWKV's drop-down: its figures are whole", ready[0] and all(has >= needs for has, needs in ready[0]), ready)
check("... also under a status of two lines", busy[1] > ready[1] and all(has >= needs for has, needs in busy[0]), ready, busy)
check("... and it is as high as before after that", again == ready, ready, again)

# Remaining Time's dashboard, the phone on its side: "Show all" in a half-width card
sys.path.insert(0, os.path.join(HERE, "..", "addons"))
os.environ["RT_RWKV_TOUCH"] = "1"
mw, aqt.mw = aqt.mw, None  # (only its pages: the add-on itself doesn't start)
from rt_rwkv.dashboard import page as dashboard, parts  # noqa: E402

aqt.mw = mw

buttons = parts.button('Show All', 'a'), parts.button('Reset', 'b')
card = parts.card("Past Sessions", "", tools=f'<span class="acts">{"".join(buttons)}</span>') + f'<div class="card">{parts.top("9,400 answers since Dec 28, 11:58 PM", *buttons)}</div>'
for width, name in ((1002, "on its side"), (462, "upright"), (246, "with iOS's largest text")):
    side = 69 if width > 700 else 0
    pg = web94.browser().new_page(viewport={"width": width, "height": 462})
    pg.set_content(f"<style>body{{font:15px Inter,sans-serif;margin:0}}{dashboard.styles()}</style><main style='--kioku-safe-left:{side}px;--kioku-safe-right:{side}px'>"
                   f"<div class=grid2><div class=card></div><div>{card}</div></div></main>")
    got = pg.evaluate("""() => [...document.querySelectorAll('.btn')].map(b => { const g = document.createRange(), r = b.getBoundingClientRect();
        g.selectNodeContents(b); return [b.textContent, g.getClientRects().length, r.right <= b.closest('.card').getBoundingClientRect().right]; })""")
    check(f"the dashboard {name}: each button's name on one line, in its card", got and all(lines == 1 and inside for _n, lines, inside in got), got)
    pg.close()

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
