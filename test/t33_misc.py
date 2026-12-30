"""-33's smaller pieces, with the fork's real aqt and PyQt6 (offscreen):
the landscape gate loop on a rubicon-style array, the bottom bar's height
outside review, the space under the bar by orientation, the bottom bar
check, and the one-list-at-a-time menu."""
import logging, sys, types

import paths

paths.fakes(real_aqt=True)
import anki.lang
anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QAction, QApplication, QMenu, QPoint, QTimer, QWidget

app = QApplication.instance() or QApplication([])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
custom.config.DEFAULTS["ios_pages"] = False  # (these are for the bars with buttons in them)
from kioku.custom.core import uikit
from kioku.custom.bars import barpages, deckbar, topbar
from kioku.custom.input import landscape
from kioku.custom.system import barmeasure
from kioku.custom.ui import menus

meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta), state="deckBrowser", app=app)
custom.core.start._backend_ready = True
logs = []
class Keep(logging.Handler):
    def emit(self, record): logs.append(record.getMessage())
logging.getLogger("kioku.custom").addHandler(Keep()); logging.getLogger("kioku.custom").setLevel(logging.INFO)

# --- 1. edge gates: rubicon hands an NSArray over as a list (count is list.count) ----------------
class NSArrayLike(list):
    def objectAtIndex(self, i): return self[i]
class Rec:
    def __init__(self, name, begin=True, end=True, enabled=True):
        self.objc_class = types.SimpleNamespace(name=name); self.v = {"delaysTouchesBegan": begin, "delaysTouchesEnded": end, "isEnabled": enabled}
class View:
    n = 0
    def __init__(self, recs, superview=None):
        View.n += 1; self.ptr = types.SimpleNamespace(value=View.n); self.gestureRecognizers = recs; self.superview = superview; self.rootViewController = None
gate, edge, qt = Rec("_UISystemGestureGateGestureRecognizer"), Rec("UIScreenEdgePanGestureRecognizer", False, False), Rec("QIOSTapRecognizer")
scene_view = View(NSArrayLike([edge]))
window = View(NSArrayLike([gate, gate.__class__("_UISystemGestureGateGestureRecognizer"), qt]), scene_view)
import kioku_platform, kioku_platform.webview as kw
kioku_platform.key_window = lambda: window
kw.prop = lambda obj, name: getattr(obj, name, None)
def send_message(obj, name, *args, restype=None, argtypes=None):
    if name.startswith("set"):
        key = {"setDelaysTouchesBegan:": "delaysTouchesBegan", "setDelaysTouchesEnded:": "delaysTouchesEnded", "setEnabled:": "isEnabled"}[name]
        obj.v[key] = args[0]; return None
    return obj.v[name]
sys.modules["rubicon"] = types.ModuleType("rubicon"); sys.modules["rubicon.objc"] = types.ModuleType("rubicon.objc")
rt = types.ModuleType("rubicon.objc.runtime"); rt.send_message = send_message; sys.modules["rubicon.objc.runtime"] = rt
assert int(len(NSArrayLike([1, 2]))) == 2
try:
    int(NSArrayLike([1]).count)          # what -32 did, in effect
    raise SystemExit("expected a TypeError")
except TypeError:
    pass
real_platform = sys.platform
sys.platform = "ios"
try:
    landscape.undelay_gates()
finally:
    sys.platform = real_platform
assert not gate.v["delaysTouchesBegan"] and not gate.v["delaysTouchesEnded"] and gate.v["isEnabled"]
assert not edge.v["isEnabled"]                      # a screen-edge pan: off
assert qt.v["delaysTouchesBegan"]                   # Qt's own: untouched
line = [l for l in logs if l.startswith("edge gates")][-1]
assert "3 changed" in line and "_UISystemGestureGateGestureRecognizer" in line, line
print("edge gates:", line)

# --- 2. the bottom bar measures itself on the deck list and the overview ----------------------
class Web(QWidget):
    measured = 0
    def adjustHeightToFit(self): Web.measured += 1
    _kc_fit_known = None
web = Web(); web.setFixedHeight(54); web.resize(393, 54)
barmeasure._measure_once(web)
for state, want in (("review", 1), ("review", 1), ("deckBrowser", 2), ("deckBrowser", 3), ("overview", 4), ("review", 5), ("review", 5)):
    if state != aqt.mw.state:
        web._kc_fit_known = None
    aqt.mw.state = state
    web.adjustHeightToFit()
    assert Web.measured == want, (state, Web.measured, want)
    if state == "review":  # the page says its height (barheight.js, -88): not asked again
        web._kc_fit_known = (barmeasure.bottom_page(), 54)
print("bottom bar height: measured on every deck list and overview draw, once per page while studying")

# --- 3. space under the bar: portrait and landscape have their own -----------------------------
meta[custom.config.KEY] = {"bottom_padding": 4, "bar_style": "classic"}
uikit._landscape = lambda: False
assert deckbar.bottom_space() == custom.config.DEFAULTS["bottom_padding_portrait"] == 18
uikit._landscape = lambda: True
assert deckbar.bottom_space() == 4
from kioku.custom.review import bottombar
from kioku.custom.review import barsettings
assert barsettings.live_settings()["vars"]["--kc-pad"] == "4px" if "vars" in barsettings.live_settings() else True
uikit._landscape = lambda: False
css = deckbar.head(types.SimpleNamespace(), None)
assert "var(--kc-pad, 18px)" in css
print("space under the bar: 18 px in portrait (new), the 4 px kept in landscape")

# --- 4. the bottom bar check (-34 probe: buttons, with a size, in view, page, view, why, closed) ---
class Db:
    def execute(self, *a): pass
    def commit(self): pass
aqt.mw.pm.db, aqt.mw.pm._pickle = Db(), (lambda meta: b"")
class BarWeb:
    def __init__(self, answers, height): self.answers, self.h, self.fit, self.hidden, self.js = list(answers), height, 0, False, []
    def height(self): return self.h
    def setFixedHeight(self, h): self.h = h
    def eval(self, js): self.js.append(js)
    def evalWithCallback(self, js, cb):
        a = self.answers.pop(0) if self.answers else None
        if a is not None: cb(a)
    def adjustHeightToFit(self): self.fit += 1
drawn = []
def run(answers, height, state="deckBrowser", keep=False):
    del logs[:]; del drawn[:]
    if not keep:
        deckbar._s.nothing, deckbar._s.said = set(), set()
    w = BarWeb(answers, height)
    aqt.mw = types.SimpleNamespace(pm=aqt.mw.pm, state=state, app=app, bottomWeb=w,
        deckBrowser=types.SimpleNamespace(_drawButtons=lambda: drawn.append("deck list")),
        overview=types.SimpleNamespace(_renderBottom=lambda: drawn.append("overview")))
    deckbar.CHECK_MS, deckbar.ANSWER_MS = 10, 60
    deckbar._state_changed(state, "review")
    end = [False]; QTimer.singleShot(250, lambda: end.__setitem__(0, True))
    while not end[0]: app.processEvents()
    return w
FINE, NONE = [3, 3, 3, 54, 54, "", 0], [0, 0, 0, 4, 54, "", 0]
w = run([FINE], 54)
assert not drawn and w.fit == 0 and logs == ["bottom bar (deck list): 3 buttons, 54 px"], logs
w = run([[3, 3, 0, 60, 3, "", 0]], 3)             # buttons with a size, out of view: the page's height
assert w.h == 60 and w.fit == 0 and logs == ["bottom bar (deck list): 3 px for a 60 px page (check); set to 60 px"], logs
w = run([[3, 3, 0, 60, 3, "", 0]], 3, keep=True)  # (-41) the same wrong height next visit: set again, no new line
assert w.h == 60 and logs == [], logs
w = run([[3, 3, 3, 73, 89, "", 0]], 89, "overview")  # (-41) a bar left too tall (the review bar's height)
assert w.h == 73 and "89 px for a 73 px page" in logs[0], logs
w = run([NONE, FINE], 54)                         # no buttons at all: drawn again, then fine
assert drawn == ["deck list"] and "no buttons in its page" in logs[0] and "3 buttons" in logs[1], logs
w = run([NONE, NONE], 54, "overview")
assert drawn == ["overview"] and "left as it is" in logs[1], logs
w = run([None, [2, 2, 2, 54, 54, "", 0]], 54, "overview")  # a page that never answers
assert drawn == ["overview"] and "didn't answer" in logs[0], logs
# the phone on -33: three buttons, none with a size, the page as tall as its padding
HIDDEN = [3, 0, 0, 24, 24, "display: none on center#outer", 0]
w = run([HIDDEN], 24)
assert logs == ["bottom bar (deck list): its 3 buttons are hidden (display: none on center#outer); the bar is closed"], logs
assert w.h == 0 and w.fit == 0 and "kc-bar-empty" in w.js[0] and deckbar._empty_bars() == {"deck list"}
from aqt.deckbrowser import DeckBrowserBottomBar
from aqt.overview import OverviewBottomBar
from aqt.toolbar import BottomWebView
class FakeBottom(BottomWebView):
    def __init__(self): pass
aqt.mw.pm.meta[custom.config.KEY] = dict(aqt.mw.pm.meta[custom.config.KEY], slate=False)
head = barpages.extra_head(FakeBottom(), DeckBrowserBottomBar.__new__(DeckBrowserBottomBar))
assert deckbar.CLOSE_JS in head and "html.kc-bar-empty { padding-bottom: 0 !important; }" in head
assert deckbar.CLOSE_JS not in barpages.extra_head(FakeBottom(), OverviewBottomBar.__new__(OverviewBottomBar))
w = run([[3, 0, 0, 0, 0, "display: none on center#outer", 1]], 83, keep=True)   # the next visit: closed at once, no line
assert w.h == 0 and logs == [] and w.js == [], (w.h, logs, w.js)
w = run([[3, 3, 3, 50, 0, "", 1]], 0, keep=True)  # the add-on no longer hides them
assert logs == ["bottom bar (deck list): its buttons show again; the bar is open"] and w.fit == 1 and deckbar._empty_bars() == set(), logs
print("bottom bar check: fine / cut off / none / no answer / hidden: closed, remembered, reopened")

# --- 5. ☰: one list at a time -----------------------------------------------------------------
host = QWidget(); host.resize(393, 852)
ran = []
def make_menu(title, n, sub=None):
    m = QMenu(title, host)
    for i in range(n):
        a = m.addAction(f"{title} {i}"); a.triggered.connect(lambda _=False, t=f"{title} {i}": ran.append(t))
        if i == 1: a.setCheckable(True); a.setChecked(True); a.setShortcut("Ctrl+K")
        if i == 2: m.addSeparator()
    if sub is not None: m.addMenu(sub)
    return m
addon = make_menu("Add-on", 3)
tools, file_ = make_menu("&Tools", 24, addon), make_menu("&File", 4)
hidden = file_.addAction("hidden"); hidden.setVisible(False)
top = [("Phone Layout…", lambda: ran.append("layout")), None, file_.menuAction(), tools.menuAction()]
texts = lambda: [a.text() if not a.isSeparator() else "—" for a in menus._open[0].actions()]
def tap(text):
    a = next(a for a in menus._open[0].actions() if a.text() == text)
    menus._open[0].hide(); a.trigger()
    for _ in range(5): app.processEvents()
    from PyQt6.QtTest import QTest
    QTest.qWait(menus.CLOSE_MS + 20)  # (-49: a row's work runs once the menu has gone)
menus.show(host, top, QPoint(6, 40)); app.processEvents()
assert texts() == ["Phone Layout…", "—", "File\t›", "Tools\t›"], texts()
tap("File\t›")
# (-50: a list starts with its own name, not "‹  Back")
# (-70: without the desktop's shortcut letter: "&File 0" drew File 0 with its F underlined)
assert texts() == ["File", "—", "File 0", "File 1", "File 2", "—", "File 3"], texts()
assert menus._open[0].actions()[3].isChecked() and not menus._open[0].actions()[3].isShortcutVisibleInContextMenu()
tap("File 3"); assert ran == ["&File 3"]
menus.show(host, top, QPoint(6, 40)); tap("Tools\t›")
first = texts()
# since -44 a long list is one list that scrolls by swipe (no More row)
assert first[0] == "Tools" and "More…\t›" not in first, first  # (-70: menus.MORE gone with the More row)
seen = [t for t in first if t.startswith("Tools ")]
assert seen == [f"Tools {i}" for i in range(24)], seen
assert texts()[-1] == "Add-on\t›"
tap("Add-on\t›"); assert texts() == ["Add-on", "—", "Add-on 0", "Add-on 1", "Add-on 2"], texts()
tap("Add-on"); assert texts()[-1] == "Add-on\t›"          # back to the list it came from
print("menu: Phone Layout + Anki's menus; a submenu replaces the list under Back; 24 rows in one list")
print("t33_misc: ok")
