"""-110: a closed bar is gone (floating.py). Qt hides iOS's view of a widget closed to no height and leaves it as large as it
was; one made closed has iOS's own 160 points, at the top left. The bars' web views, which are out of those views while pages pass behind
them, went by that size: the answer bar stayed on the deck list after a review, and after a start it lay over ☰ and took its taps.
"""
import os
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QMainWindow, QVBoxLayout, QWidget  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import safestart  # noqa: E402
from kioku.custom.bars import floatcheck, floating  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)



CLOCK, TOP, BOTTOM, WIDE, HIGH = 59, 35, 74, 393, 793  # (the bars' view starts below the clock)


class View:
    def __init__(self, name, parent=None, widget=None):
        self.name, self.parent, self.widget, self.frame, self.hidden = name, parent, widget, (0, 0, 0, 0), False


class IOS:
    """floatviews.Native on Qt's own native windows, and who gets a touch."""

    def __init__(self, window):
        self.window, self.down, self.front_ones, self.insets, self.asked = window, float(CLOCK), [], None, []

    def host(self, widget):
        return widget.host

    def parent(self, view):
        return view.parent

    def same(self, a, b):
        return a is b

    def frame(self, view):
        return view.frame if view.widget is None else ui39.native_frame(view.widget)

    def size(self, view):
        return self.frame(view)[2:]

    def rise(self, _view):
        return self.down

    def open_up(self, _view):
        return []

    def clip(self, _views):
        pass

    def place(self, view, *frame):
        view.frame = frame

    def front(self, _parent, view):
        self.front_ones = [v for v in self.front_ones if v is not view] + [view]

    def adopt(self, parent, view):
        view.parent = parent

    def give_back(self, host, view):
        view.parent, view.frame, view.hidden = host, (0, 0, *self.size(host)), False

    def touchable(self, _view):
        return True

    def at(self, x, y):
        for v in reversed(self.front_ones):
            place, shown = self.frame(v), not v.hidden if v.widget is None else v.widget.windowHandle().isVisible()
            if v.parent is self.window and shown and place[0] <= x < place[0] + place[2] and place[1] <= y < place[1] + place[3]:
                return v
        return None

    def touched(self, _window, web, x, y):
        v = self.at(x, y)
        self.asked.append(web.name)
        return v is web, "nothing" if v is None else f"UIView in {v.name}"

    def hide(self, view, yes):
        view.hidden = bool(yes)

    def able(self, _view):
        return ""

    def room(self, _view, top, bottom, _before):
        self.insets = (top, bottom)

    def keep(self, *_a):
        return False

    def whole(self, *_a):
        self.insets = None


class Web(QWidget):
    taken = 0  # the height Qt takes over from iOS for a moment, past the widget's own maximum

    def height(self):
        return self.taken or super().height()

    def __init__(self, name, window):
        super().__init__()
        ui39.native(self)
        self.host = View(name + "'s own view", window, self)
        web = types.SimpleNamespace(webview=View(name, self.host), attach=lambda h: None, set_background=lambda *c: None)
        self._page = types.SimpleNamespace(_web=web, setBackgroundColor=lambda c: None)

    def page(self):
        return self._page

    def eval(self, js):  # noqa: A003
        pass

    def evalWithCallback(self, js, cb):  # noqa: N802
        pass


safestart.documents_dir = safestart.documents_dir = lambda _f=tempfile.mkdtemp(): _f
later = []
floating.later = floatcheck.later = lambda ms, what: later.append((ms, what))
floating._safe_top = lambda: float(CLOCK)
win, middle = QMainWindow(), QWidget()
ui39.native(middle)
win.setCentralWidget(middle)
box = QVBoxLayout(middle)
box.setContentsMargins(0, 0, 0, 0)
box.setSpacing(0)
win.host = View("the bars' view", None, middle)
win.toolbarWeb, win.web, win.bottomWeb = (Web(n, win.host) for n in ("top bar", "page", "answer bar"))
for w in (win.toolbarWeb, win.web, win.bottomWeb):
    box.addWidget(w)
win.toolbarWeb.setFixedHeight(TOP)
win.bottomWeb.setFixedHeight(0)  # (the deck list's: the kit closes it as Kioku starts)
win.resize(WIDE, HIGH)
win.progress, win.pm, win.col, win.state = env.mw.progress, env.mw.pm, env.mw.col, "deckBrowser"
win.reviewer = types.SimpleNamespace(web=win.web, state="question")
for w in aqt.qt.QApplication.topLevelWidgets():
    w.hide()
aqt.mw = win
kit.config.save({"page_behind": True, "bar_style": "capsule"})
n = IOS(win.host)
vars(floating._s).update(native=n, on=False, broken="", good=False, noted=False, key=None, told=None, top=0.0, home=False, stay=False, watch=True,
                   reached=False, missed=0)
win.show()
env.settle()
bar, view = win.bottomWeb, win.bottomWeb.windowHandle()
answers, top_bar, page = (w._page._web.webview for w in (win.bottomWeb, win.toolbarWeb, win.web))
MENU = (20, TOP / 2)  # ☰


def settle():
    env.settle()
    for _ in range(3):
        due = [what for ms, what in later if ms in (0, floating.SETTLE_MS)]
        later.clear()
        [what() for what in due]


# --- a start -----------------------------------------------------------------------------------------------------
view.setGeometry(0, 0, 100, 160)  # iOS's, for a view made with no size
bar.taken = 160
env.settle()
floating.sync()
check("a start: the answer bar's view as iOS makes it, over ☰", ui39.native_frame(bar) == (0, 0, 100, 160) and floating.active(), ui39.native_frame(bar))
check("... its page isn't there, though Qt has it as high as that for a moment", bar.height() == 160 and n.at(*MENU) is top_bar and answers.hidden,
      (bar.height(), n.at(*MENU).name, answers.frame, answers.hidden))
bar.taken = 0  # (Kioku's webengine._keep_size_limits)
settle()
check("... nor once Kioku has closed it again, which iOS's view doesn't show", bar.height() == 0 and ui39.native_frame(bar)[3] == 160
      and not view.isVisible() and n.at(*MENU) is top_bar and answers.hidden, (bar.height(), ui39.native_frame(bar), n.at(*MENU).name))
check("the decks end at the screen's end", n.insets == (CLOCK + TOP, 0.0) and n.at(200, HIGH - 20) in (page, win.web.host), n.insets)
check("taps are only tried on the bar that is there", "top bar" in n.asked and "answer bar" not in n.asked and not floating._s.missed, n.asked)

# --- a review, and back to the decks ------------------------------------------------------------------------------
floating._start()  # (its filter: a bar that opens or closes)


def opened():
    return (not answers.hidden and tuple(answers.frame) == (0, HIGH - BOTTOM, WIDE, BOTTOM) and n.at(200, HIGH - 20) is answers
            and n.at(*MENU) is top_bar and n.insets == (CLOCK + TOP, BOTTOM))


def closed():
    return answers.hidden and n.at(200, HIGH - 20) is not answers and n.at(*MENU) is top_bar


for turn in ("the first", "the second"):
    was, win.state = win.state, "review"
    bar.setFixedHeight(BOTTOM)
    floating._state_changed("review", was)
    settle()
    check(f"{turn} review: the answer bar at the foot", opened(), answers.frame, answers.hidden, n.insets)
    win.state = "deckBrowser" if turn == "the first" else "overview"
    floating._state_changed(win.state, "review")
    bar.setFixedHeight(0)
    check(f"... back to the {win.state}: gone as Qt closes it", closed() and not bar.height(), answers.frame, answers.hidden)
    settle()
    check("... and it stays gone, though iOS's view of it is as large as before", closed() and ui39.native_frame(bar)[3] == BOTTOM
          and n.insets == (CLOCK + TOP, 0.0), ui39.native_frame(bar), answers.frame, answers.hidden, n.insets)
check("a closed bar's page keeps its size, for what loads there before the next review", tuple(answers.frame)[2:] == (WIDE, BOTTOM), answers.frame)

# --- on its side ---------------------------------------------------------------------------------------------------
floating._safe_top, n.down = lambda: 0.0, 0.0
win.state = "deckBrowser"
win.resize(852, 393)
settle()
floating.sync()
check("the phone on its side: gone there too", floating.active() and closed(), answers.frame, answers.hidden)
win.state = "review"
bar.setFixedHeight(BOTTOM)
settle()
check("... and there in a review", not answers.hidden and tuple(answers.frame) == (0, 393 - BOTTOM, 852, BOTTOM), answers.frame)
bar.setFixedHeight(1)  # (roomy.py folds a bar to this)
settle()
check("a folded bar: hidden, one point high", answers.hidden and answers.frame[3] == 1, answers.frame, answers.hidden)
kit.config.save({"page_behind": False})
bar.setFixedHeight(0)
floating.refresh()
check("the switch off: each page in its own view, which Qt hides", not floating.active() and answers.parent is bar.host and not answers.hidden
      and not view.isVisible())

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
