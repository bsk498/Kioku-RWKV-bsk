"""-108: a flicked list moves with the screen's frames (glide.py), and the decks pass behind the top bar upright while the taps
on it are watched (bartap.py, floating.py).
"""
import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402
import browse84  # noqa: E402

env = ui39.Env()
import aqt  # noqa: E402
import aqt.browser.sidebar.tree as tree  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QPoint, QScroller, Qt, QTimer  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import bartap, floatcheck, floating, topbar  # noqa: E402
from kioku.custom.input import glide, scrolling  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)




# --- lists ------------------------------------------------------------------------------------------------------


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


class Op:
    def __init__(self, parent, op, success):  # noqa: ANN001
        self.op, self.success = op, success

    def run_in_background(self):
        self.success(self.op(env.mw.col))


tree.QueryOp = Op
glide._state.frames = Frames
col = env.mw.col
for _ in range(20):
    browse84._fill(col)
note = col.get_note(col.find_notes("")[0])
note.tags = [f"Step{a}::Topic_{b:02d}::Sub_{c:02d}" for a in range(3) for b in range(20) for c in range(10)]
col.update_note(note)
b = browse84.opened(env)
side, table = b.sidebar, b.form.tableView
b.showSidebar(True)
env.settle()
side.expandAll()
scrolling.scan(b)
env.settle()
env.settle()
side._on_search = lambda index: None


def finger(view, path, step=8):
    window = view.window().windowHandle()
    at = [view.viewport().mapTo(view.window(), QPoint(60, y)) for y in path]
    left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mousePress(window, left, none, at[0])
    for p in at[1:]:
        QTest.mouseMove(window, p)
        QTest.qWait(step)
    QTest.mouseRelease(window, left, none, at[-1])


def rest(view):
    end = time.time() + 8
    while time.time() < end and (view._kc_glide.going or QScroller.scroller(view.viewport()).state() != QScroller.State.Inactive):
        QTest.qWait(10)


for name, view in (("the sidebar", side), ("the cards", table)):
    bar, at = view.verticalScrollBar(), view.viewport().height() * 2 // 3
    g = getattr(view, "_kc_glide", None)
    check(f"{name}: goes with the screen's frames", g is not None)
    if g is None:
        continue
    view.selectionModel().clear()
    bar.setValue(0)
    finger(view, list(range(at, at - 120, -12)))
    let_go, speed = bar.value(), g.speed[1]
    check(f"{name}: a flick coasts, and Qt's own coasting is over", g.going and speed > 200, speed)
    QTest.qWait(40)
    check("... at once", QScroller.scroller(view.viewport()).state() == QScroller.State.Inactive)
    steps = []
    bar.valueChanged.connect(steps.append)
    begun = time.monotonic()
    rest(view)
    took = time.monotonic() - begun
    bar.valueChanged.disconnect(steps.append)
    want = min(bar.maximum(), let_go + speed / glide.RATE)
    check(f"{name}: as far as an iPhone's list goes", abs(bar.value() - want) < 12, bar.value(), want)
    check("... forwards only, and it ends", steps == sorted(steps) and .5 < took < 5, took)
    gaps = [y - x for x, y in zip(g.frames, g.frames[1:])]
    check("... one step a frame", max(map(lambda s: abs(s * 60 - round(s * 60)), gaps)) < 1e-3 and len(gaps) > 20, len(gaps))
    bar.setValue(0)
    finger(view, list(range(at, at - 120, -12)))
    QTest.qWait(150)
    finger(view, [at, at])
    stopped = bar.value()
    QTest.qWait(250)
    check(f"{name}: a touch stops it and selects nothing", 0 < stopped == bar.value() and not g.going
          and not view.selectionModel().selectedIndexes(), stopped, bar.value())
    finger(view, [at, at])
    QTest.qWait(30)
    check("... the next one selects", len({i.row() for i in view.selectionModel().selectedIndexes()}) == 1)
    QTest.qWait(600)
    bar.setValue(0)
    finger(view, list(range(at, at - 120, -12)))
    one = g.speed[1]
    finger(view, list(range(at, at - 120, -12)))
    check(f"{name}: flick after flick gets faster", g.speed[1] > one * 1.1, one, g.speed[1])
    rest(view)
    bar.setValue(bar.maximum() - 60)
    finger(view, list(range(at, at - 120, -12)))
    rest(view)
    check(f"{name}: stops at its end", bar.value() == bar.maximum() and not g.going)
    bar.setValue(0)
    finger(view, list(range(at, at - 120, -12)))
    QTest.qWait(60)
    bar.setValue(7)
    QTest.qWait(80)
    check(f"{name}: put elsewhere meanwhile, it stays there", bar.value() == 7 and not g.going, bar.value())
finger(table, list(range(300, 180, -12)))
b.close()
env.settle()
QTest.qWait(200)
check("closed while it coasts: no fault", not glide._state.broken)

# --- the top bar ------------------------------------------------------------------------------------------------
kept = {k: getattr(floating._s, k) for k in ("on", "native", "noted", "watch", "broken")}
state, views, top, covered = aqt.mw.state, floating._views, floating._safe_top, floatcheck.covered
calls, opened, pressed = [], [], []
floating._safe_top = lambda: 59
floatcheck.covered = lambda _w: False
floating._views = lambda: calls.append("placed") or None
kit.config.save({"page_behind": True, "bar_style": "capsule"})
vars(floating._s).update(native=types.SimpleNamespace(), broken="", noted=False, on=False)
real_stop, floating.stop = floating.stop, lambda: (calls.append("stopped"), vars(floating._s).update(on=False))
aqt.mw.state = "deckBrowser"
for watch, was_on, want in ((False, True, "stopped"), (True, True, "placed"), (True, False, "placed")):
    calls.clear()
    vars(floating._s).update(watch=watch, on=was_on, key=None)
    floating.sync()
    check(f"the decks upright, {'watched' if watch else 'not watched'}: {want}", calls[:1] == [want], calls)

real_menus, topbar.show_menus = topbar.show_menus, lambda: opened.append(1)
real_bar = aqt.mw.toolbarWeb
bar = types.SimpleNamespace(eval=pressed.append, evalWithCallback=lambda js, then: (pressed.append(js), then(True)), width=lambda: 393)
aqt.mw.toolbarWeb = bar
if bartap._message not in gui_hooks.webview_did_receive_js_message._hooks:
    gui_hooks.webview_did_receive_js_message.append(bartap._message)
W, H = 393.0, 35.0


class TopToolbar:
    pass


def says(what):
    return gui_hooks.webview_did_receive_js_message((False, None), what, TopToolbar())


def tap(x, page=None, late=0):
    """A tap at x; its page answers (after `late` ms) or not."""
    opened.clear(), pressed.clear()
    floating._s.on = True
    took = bartap.began(x, 17, W, H)
    bartap.tapped(x, 17, W, H, lambda: "UIView 0,0 393x35")
    got = []
    if page:
        QTimer.singleShot(late, lambda: got.append(says(page)))
    QTest.qWait(max(350, late + 150))
    return took, len(opened), len(pressed), got


check("a tap its page hears: left alone", tap(20, "kcmenu", 5) == (True, 0, 0, [(False, None)]))
check("☰ that takes no tap: opened from here", tap(20) == (True, 1, 0, []))
check("... and what its page says by itself is no answer", tap(20, "kctoph:35:393", 1)[:3] == (True, 1, 0))
check("... its page was only late: not opened twice", tap(20, "kcmenu", 300)[1:] == (1, 0, [(True, None)]))
check("... from then on its page is waited for again", bartap._s.missed == 0)
check("another button: pressed in its page", tap(W * .6)[1:3] == (0, 1) and "elementFromPoint" in pressed[0])
check("a touch below the bar isn't watched", not bartap.began(20, 50, W, H))
aqt.mw.state = "review"
check("nor one in a review", not bartap.began(20, 17, W, H))
aqt.mw.state = "deckBrowser"
QTest.qWait(1600)  # (the touches so far)
bartap.GONE_MS = 40
vars(bartap._s).update(lost=0, heard=0.0, ended=0.0)
vars(floating._s).update(on=True, watch=True)
calls.clear()
for n in range(bartap.LOST):
    check("touches that go nowhere: still behind the bar", floating._s.watch)
    bartap.began(20, 17, W, H)
    QTest.qWait(80)
check("... three in a row: the decks end at the bar again", not floating._s.watch and calls[:1] == ["stopped"], calls)
aqt.mw.toolbarWeb, topbar.show_menus, floating.stop = real_bar, real_menus, real_stop
aqt.mw.state, floating._views, floating._safe_top, floatcheck.covered = state, views, top, covered
vars(floating._s).update(kept)

print("FAILED:" if failed else "all good", failed or "")
sys.stdout.flush()
os._exit(1 if failed else 0)
