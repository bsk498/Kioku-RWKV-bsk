"""-107, from a recording of a review upright: a card passes behind the top bar and shows above it, up to the clock,
where iOS's own view thins it out (floating.py, clockfade.py). The bars' view starts below the clock, as on the phone.
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QMainWindow, QPalette, QVBoxLayout, QWidget  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import assets, safestart  # noqa: E402
from kioku.custom.bars import floatcheck, floating, strip  # noqa: E402
from kioku.custom.review import cardedge  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


from kioku.custom.bars import clockfade  # noqa: E402

CLOCK, TOP, BOTTOM = 59, 35, 74


class View:
    def __init__(self, name, parent=None):
        self.name, self.parent, self.frame, self.hidden, self.clips = name, parent, (0, 0, 0, 0), False, False


class Fake:
    """floatviews.Native with plain objects: the bars' view `down` points below the top of iOS's window."""

    down = float(CLOCK)
    insets = None

    def host(self, widget):
        return widget.host

    def parent(self, view):
        return view.parent

    def same(self, a, b):
        return a is b

    def frame(self, view):
        w = getattr(view, "widget", None)
        return view.frame if w is None else ui39.native_frame(w)

    def size(self, view):
        return self.frame(view)[2:]

    def rise(self, view):
        return self.down

    def open_up(self, view):
        got = [view] if view.clips else []
        view.clips = False
        return got

    def clip(self, views):
        for v in views:
            v.clips = True

    def place(self, view, *frame):
        view.frame = frame

    def front(self, parent, view):
        pass

    def adopt(self, parent, view):
        view.parent = parent

    def give_back(self, host, view):
        view.parent, view.frame, view.hidden = host, (0, 0, *self.size(host)), False

    def touchable(self, view):
        return True

    def touched(self, *a):
        return True, "WKContentView"

    def hide(self, view, yes):
        view.hidden = yes

    def able(self, view):
        return ""

    def room(self, view, top, bottom, before):
        self.insets = (top, bottom)

    def keep(self, *a):
        return False

    def whole(self, view, before):
        self.insets = None


class Fade:
    def __init__(self):
        self.shown, self.count = None, 0

    def show(self, place, rgb, solid):
        self.shown, self.count = (place[1:], rgb, solid), self.count + 1
        self.within = place[0]

    def hide(self):
        self.shown = None


class Web(QWidget):
    def __init__(self, name, window):
        super().__init__()
        ui39.native(self)
        self.host = View(name + " host", window)
        self.host.widget = self
        web = types.SimpleNamespace(webview=View(name, self.host), attach=lambda h: None, set_background=lambda *c: None)
        self._page = types.SimpleNamespace(_web=web, setBackgroundColor=lambda c: None)
        self.js = []

    def page(self):
        return self._page

    def eval(self, js):  # noqa: A003
        self.js.append(js)

    def evalWithCallback(self, js, cb):  # noqa: N802
        pass


safestart.documents_dir = lambda _f=tempfile.mkdtemp(): _f
floating.later = floatcheck.later = lambda ms, what: None
floating._safe_top = lambda: float(CLOCK)
win = QMainWindow()
middle = QWidget()
ui39.native(middle)
win.setCentralWidget(middle)
box = QVBoxLayout(middle)
box.setContentsMargins(0, 0, 0, 0)
box.setSpacing(0)
win.host = View("the bars' view")
win.host.widget, win.host.clips = middle, True
win.toolbarWeb, win.web, win.bottomWeb = (Web(n, win.host) for n in ("top", "page", "bottom"))
for w, h in ((win.toolbarWeb, TOP), (win.web, 0), (win.bottomWeb, BOTTOM)):
    box.addWidget(w)
    if h:
        w.setFixedHeight(h)
win.setContentsMargins(0, CLOCK, 0, 0)
win.resize(393, 852)
win.progress, win.pm, win.col, win.state = env.mw.progress, env.mw.pm, env.mw.col, "review"
win.reviewer = types.SimpleNamespace(web=win.web, state="question")
aqt.mw = win
kit.config.save({"page_behind": True, "bar_style": "capsule"})
vars(floating._s).update(native=Fake(), on=False, broken="", good=False, noted=False, key=None, told=None, top=0.0, home=False, stay=False)
fade = clockfade._s["native"] = Fade()
win.show()
env.settle()
CARD, DARK = (208, 207, 205), (30, 32, 36)
cardedge._s["set"] = None
cardedge.set_view(win.web, CARD)
floating.sync()
n, page = floating._s.native, win.web._page._web.webview
top_of_view = CLOCK + TOP + page.frame[1]  # (its Qt view's place on the screen, and its own in that)
check("a review upright: the page starts at the phone's top, not at the bar", floating.active() and top_of_view == 0, page.frame)
check("... and ends at its bottom", page.frame[3] == 852, page.frame)
check("... its room still between the bars", n.insets == (CLOCK + TOP, BOTTOM), n.insets)
check("... the bars' view lets it out", not win.host.clips)
check("the bars where they were", win.toolbarWeb._page._web.webview.frame == (0, 0, 393, TOP), win.toolbarWeb._page._web.webview.frame)
check("the page is told how far it reaches", f'"--kc-out-t", {float(CLOCK + TOP)} * k' in win.web.js[-1], win.web.js[-1])
check("behind the clock it thins out, in the card's colour, down to the bar and no further", fade.shown == ((-CLOCK, 393, CLOCK), CARD, False)
      and fade.within is win.host, fade.shown)
check("nothing fades below the bar", "::before" not in assets.load("bars/floating.css") and "gradient" not in assets.load("bars/floating.css"))
count = fade.count
floating.sync()
strip.refresh_window()
check("nothing is sent while nothing changes", fade.count == count, fade.count - count)
cardedge.set_view(win.web, DARK)
check("a dark card: dark there at once", fade.shown and fade.shown[1] == DARK, fade.shown)
strip.dim(.26)
painted = win.palette().color(QPalette.ColorRole.Window).getRgb()[:3]
check("a sheet's shade: solid, in the shaded colour", fade.shown and fade.shown[2] is True and fade.shown[1] == painted, fade.shown, painted)
strip.dim(0)
check("... and back", fade.shown and fade.shown[1:] == (DARK, False), fade.shown)
win.state = "deckBrowser"
floating.sync()
check("the main screen: as with the switch off, nothing over the clock", not floating.active() and fade.shown is None and page.parent is win.web.host
      and page.frame[1] == 0 and n.insets is None, (page.frame, fade.shown))
check("... and the bars' view clips again", win.host.clips)
win.state = "review"
floating.sync()
check("the next review: there again", floating.active() and fade.shown is not None and page.frame[1] == -(CLOCK + TOP), page.frame)
floating._s.stay = True
floating._s.key = None
floating.sync()
check("a top bar in its own view: the page ends below it, no fade", fade.shown is None and page.frame[1] == 0, page.frame)
floating._s.stay = False
floating._safe_top = lambda: 0.0
n.down = 0.0
win.setContentsMargins(0, 0, 0, 0)
win.resize(852, 393)
env.settle()
floating.sync()
check("on its side, no clock over the bar: no fade, behind both bars", fade.shown is None and n.insets == (TOP, BOTTOM) and page.frame[1] == -TOP, page.frame)
kit.config.save({"page_behind": False})
floating.refresh()
check("the switch off: every page in its own view", not floating.active() and page.frame[1] == 0 and fade.shown is None)

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
