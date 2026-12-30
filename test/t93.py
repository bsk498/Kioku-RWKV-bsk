"""-93: a flick in settings runs out as in the iPhone's own lists (scrolling.coast); the slide between
settings pages moved by iOS (nativeslide.py), with the drawn one where it can't; a page slides in at
its final size. Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t93.py
"""
import ctypes
import logging
import os
import sys
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import ui39  # noqa: E402
from aqt.qt import (QApplication, QColor, QImage, QPointF, QScrollArea, QScroller, Qt,  # noqa: E402
                    QWidget)

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
from kioku.custom.input import scrolling, scrollpaint  # noqa: E402
from kioku.custom.input import flicks
from kioku.custom.settings import nativeslide, tabpages  # noqa: E402
from kioku.custom.ui import slides as ui_slides  # noqa: E402

app = QApplication.instance()
app.processEvents()


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.002)


# --- 1. flicks -----------------------------------------------------------------------------------
PHONE = 6037  # the iPhone 15's points in a metre


def flick(speed, body=40000, coast=True):
    """A finger at speed (the phone's points a second), lifted: how far the list goes on by itself."""
    area, inner = QScrollArea(), QWidget()
    inner.resize(393, body)
    area.setWidget(inner)
    area.resize(393, 740)
    area.show()
    QScroller.grabGesture(area.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    s = QScroller.scroller(area.viewport())
    s.setScrollerProperties(scrolling._properties())
    if coast:
        flicks.coast(area)
        flicks.coast(area)  # (a second time does nothing)
    k = s.pixelPerMeter().y() / PHONE
    t0 = last = time.time()
    y = 700.0
    s.handleInput(QScroller.Input.InputPress, QPointF(100, y), 1000)
    for _ in range(8):
        while time.time() - last < 0.0166:
            app.processEvents()
            time.sleep(0.001)
        now = time.time()
        y -= speed * k * (now - last)
        last = now
        s.handleInput(QScroller.Input.InputMove, QPointF(100, y), 1000 + int((now - t0) * 1000))
    s.handleInput(QScroller.Input.InputRelease, QPointF(100, y), 1001 + int((time.time() - t0) * 1000))
    start, went, end = area.verticalScrollBar().value(), [], time.time() + 4.5
    lifted = time.time()
    while time.time() < end and s.state() != QScroller.State.Inactive:
        app.processEvents()
        time.sleep(0.003)
        went.append((time.time() - lifted, area.verticalScrollBar().value() - start))
    far = went[-1][1] if went else 0
    half = next((t for t, d in went if d >= far / 2), 0)
    return far / k, half, area


for speed in (400, 1000, 3500):
    far, half, _a = flick(speed)
    want = speed * 0.499
    check(f"a flick at {speed} goes the iPhone's distance ({far:.0f}, {want:.0f})", 0.75 < far / want < 1.3, far)
    check(f"... half of it in about 0.35 s ({half:.2f})", 0.2 < half < 0.6, half)
gentle, _h, _a = flick(400, coast=False)
check(f"without it a gentle flick stops short ({gentle:.0f})", gentle < 110, gentle)
far, _h, a = flick(3500, body=1200)
check("a flick past the end stops at the end", a.verticalScrollBar().value() == a.verticalScrollBar().maximum(),
      (a.verticalScrollBar().value(), a.verticalScrollBar().maximum()))

prefs = env.preferences()
app.processEvents()
nav, phone = prefs.kioku_nav, prefs.kioku_phone
nav.warm.todo.clear()


def coasts(page):
    area = tabpages.scroll_area(page)
    return area is not None and area.viewport().property("kcCoast") is True


scrolling.scan(prefs)
check("Settings' first page coasts", coasts(nav.root))
title = "Appearance"
check("a Phone page coasts", coasts(phone.page_for(title).scroll))
nav.open_title("Review")
pump(0.5)
check("one of Anki's pages coasts", coasts(nav.tabs.currentWidget()))
nav.back()
pump(0.5)

soft = phone.page_for(title).scroll.widget()._kc_soft
phone.go(title)
pump(0.5)
bar = phone.page_for(title).scroll.verticalScrollBar()
check("at the top: nothing fades", soft.isHidden())
bar.setValue(60)
app.processEvents()
check("scrolled: the first points fade, a tap goes through", soft.isVisible() and soft.y() == 60 and soft.height() == scrollpaint.FADE
      and soft.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents), soft.geometry())
bar.setValue(0)
check("... and not at the top again", soft.isHidden())
nav.back()
pump(0.5)

# --- 2. a page slides in at its final size ---------------------------------------------------------
news = []
start = ui_slides.Slide.start
ui_slides.Slide.start = lambda self, new: news.append(new.toImage()) or start(self, new)
for name in ("Syncing", "Backups", "Editing", "Advanced", "Appearance"):
    news.clear()
    nav.open_title(name)
    pump(0.45)
    check(f"{name}: the picture that slides in is the page it ends on", news and news[-1] == nav.tabs.grab().toImage())
    nav.back()
    pump(0.4)
ui_slides.Slide.start = start

# --- 3. the iPhone's own slide ---------------------------------------------------------------------


class Fake:
    """Native, noting what it is asked."""

    def __init__(self, broken=""):
        self.log, self.broken = [], broken

    def _note(self, what, *a):
        if what == self.broken:
            raise RuntimeError(what)
        self.log.append((what, *a))

    def cover(self, window, rect, width, bg, old):
        self._note("cover", rect, width, bg, (old.width(), old.height()))
        return {"up": 1}

    def start(self, up, new, edge, forward, ms):
        self._note("start", forward, ms, (new.width(), new.height()), edge.width())

    def remove(self, up):
        self._note("remove")


def slides():
    return [w for w in nav.tabs.findChildren(ui_slides.Slide) if w.isVisible()]


check("not on iOS: the kit draws it", nativeslide.cover(nav.tabs, nav.tabs.grab(), True, QColor("#fff"), 240) is None
      and not nativeslide._s["failed"])
fake = nativeslide._s["native"] = Fake()
nav.open_title("Review")
running = ui_slides.Slide._running
check("on iOS: a cover at once, nothing drawn by the kit", isinstance(running, nativeslide.Cover) and not slides()
      and [e[0] for e in fake.log] == ["cover"], (running, fake.log))
at = nav.tabs.mapTo(prefs, nav.tabs.rect().topLeft())
check("... over the pages, below the title bar", fake.log[0][1] == (at.x(), at.y(), nav.tabs.width(), nav.tabs.height())
      and fake.log[0][2] == prefs.width(), fake.log[0])
check("... the page is already switched", nav.tabs.tabText(nav.tabs.currentIndex()).replace("&", "") == "Review")
pump(0.1)
check("... and moves in once", [e[0] for e in fake.log] == ["cover", "start"] and fake.log[1][1:3] == (True, 240), fake.log)
check("... busy while it does", nav.busy())
pump(0.35)
check("... then it is taken away", [e[0] for e in fake.log] == ["cover", "start", "remove"]
      and ui_slides.Slide._running is None, fake.log)
fake.log.clear()
nav.back()
app.processEvents()
nav.open_title("Editing")  # (before the first is over)
check("another page mid-slide: the first cover goes, one stays",
      [e[0] for e in fake.log if e[0] != "start"] == ["cover", "remove", "cover"], fake.log)
pump(0.5)
check("... and none is left", [e[0] for e in fake.log].count("remove") == 2 and ui_slides.Slide._running is None, fake.log)
fake.log.clear()
nav.back()
pump(0.5)
check("back goes the other way", ("start", False) in [e[:2] for e in fake.log], fake.log)

logging.disable(logging.CRITICAL)
for broken in ("cover", "start", "remove"):
    nativeslide._s.update(native=Fake(broken), failed=False)
    nav.open_title("Review")
    drawn = bool(slides())
    pump(0.5)
    check(f"{broken} fails: the page is shown, nothing is left over it",
          nav.tabs.tabText(nav.tabs.currentIndex()).replace("&", "") == "Review" and not slides()
          and ui_slides.Slide._running is None and nativeslide._s["failed"] and drawn == (broken == "cover"), drawn)
    nav.back()
    check("... and the next is drawn by the kit", len(slides()) == 1)
    pump(0.5)
logging.disable(logging.NOTSET)

# --- 4. Native's own calls, on a stand-in for Objective-C ------------------------------------------
calls = []


class Obj:
    def __init__(self, kind):
        self.kind, self.bag = kind, {}

    def __getattr__(self, name):
        if name in ("layer", "blackColor", "CGColor"):  # (as Rubicon: a plain getter is a method)
            return lambda: self.__dict__.setdefault("_" + name, Obj(name))
        if name == "bounds":
            return types.SimpleNamespace(size=types.SimpleNamespace(width=393.0, height=852.0))

        def call(*a):
            calls.append((self, name, a))
            if name == "setValue_forKey_":
                self.bag[a[1]] = a[0]
            return Obj(f"{self.kind}.{name}")

        return call


images = []


def cg_image(w, h, bits, depth, stride, _space, info, _provider, *_a):
    images.append((w, h, bits, depth, stride, info))
    return 77


native = nativeslide.Native.__new__(nativeslide.Native)
nativeslide.without_animation = lambda make: make()
native.prop = lambda o, n: (lambda v: v() if callable(v) else v)(getattr(o, n))
native.Class, native.Instance, native.id, native.ctypes = Obj, lambda _p: Obj("window"), lambda v: v, ctypes
native.rect = lambda *a: a
released = []
native.send = lambda layer, sel, ref, **_k: calls.append((layer, sel, (ref,)))
native.cf = types.SimpleNamespace(CFDataCreate=lambda _a, p, n: 5, CFRelease=released.append)
native.cg = types.SimpleNamespace(CGDataProviderCreateWithCFData=lambda _d: 6, CGColorSpaceCreateDeviceRGB=lambda: 7,
                                  CGImageCreate=cg_image)
picture = QImage(1179, 2220, QImage.Format.Format_RGB32)
up = native.cover(types.SimpleNamespace(winId=lambda: 1), (0, 100, 462, 870), 462, (1, 1, 1), picture)
frame = next(a[0] for _o, n, a in calls if n == "initWithFrame_")
check("in iOS's points where Qt's differ (interface size)", [round(v) for v in frame] == [0, 85, 393, 740], frame)
check("a picture: 8 bits, 4 bytes, BGRA premultiplied", images == [(1179, 2220, 8, 32, 1179 * 4, 0x2002)], images)
check("... everything made for it let go", sorted(released) == [5, 6, 7, 77], released)
for forward in (True, False):
    calls.clear()
    native.start(up, picture, nativeslide.edge_picture(), forward, 240)
    anims = [o.bag for o, n, a in calls if n == "setValue_forKey_" and a[1] == "removedOnCompletion"]
    w = up["w"]
    under, dim, over = [(round(b["fromValue"], 2), round(b["toValue"], 2)) for b in anims]
    want = ((0, round(-0.3 * w, 2)), (0, 0.1), (w, 0)) if forward else ((round(-0.3 * w, 2), 0), (0.1, 0), (0, w))
    check(f"{'forward' if forward else 'back'}: the page underneath drifts, dims, the other moves across",
          (under, dim, over) == want and all(b["duration"] == 0.24 and b["fillMode"] == "forwards" for b in anims),
          (under, dim, over))
    order = [a[1] for o, n, a in calls if n == "insertSublayer_atIndex_"]
    check("... stacked in that order", order == ([1, 1, 0] if forward else [0, 1, 0]), order)
strip = nativeslide.edge_picture()
check("the edge's shadow gets darker towards the page", strip.pixelColor(0, 0).alpha() < strip.pixelColor(11, 0).alpha() <= 30)

print(f"\n{N[0] - len(FAILS)}/{N[0]} passed" + (f"; FAILED: {FAILS}" if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
