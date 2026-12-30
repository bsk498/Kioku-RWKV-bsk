"""-70 independent review, the top bar and pages group: what it found and fixed.

- the readout's drop-down open while the theme changes (the phone's appearance): it is closed
  before it is deleted, so its 2 s readings stop; a drop-down that went while open stops them
  at the next reading (usagepop);
- Live Usage's grid lines: one row of pixels each, at 1x and 3x, ending at the graph's edges
  (usagepage);
- Dark Mode off back to Slate: one save of the settings, not three (slate);
- the deck list's and overview's bottom bar with the iOS page look: not opened again by Anki's
  own measuring of the answer bar's page after a review, with Reduce Motion on or off, nor by an
  opening animation left running; still sized as Anki does in a review or without the look
  (topbar);
- that closed bar's page is not drawn again over another (topbar);
- the readout's and drop-down's readings carry the memory, so Live Usage's Memory graph covers
  the same minutes as its CPU graph; the first CPU reading after a pause is not the average over
  the pause (monitor);
- the overview's title in iOS's large-title size, as Preferences' (pagelook).

    python3 t70_audit_topbar_pages.py
"""
import sys
import time
import types

sys.argv = [sys.argv[0]]
import ui39  # noqa: E402

env = ui39.Env(night=False, settings={"ios_pages": True, "usage_bar": ""})

import aqt  # noqa: E402
from aqt.qt import QApplication, QColor, QImage, QPoint, QRectF, QRegion, QTimer, QWidget  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.bars import barpages, barstyle, darkmode, deckbar, topbar  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.ui import graph, sheets  # noqa: E402
from kioku.custom.usage import charts, choices, figures, monitor as mon, readings, usagepage, usagepop  # noqa: E402

FAILS: list[str] = []
N = [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def setting(**values):
    custom.config.save(values)


aqt.mw = env.mw
mon.in_front = lambda: True  # Kioku in front (the offscreen application isn't "active")
real_shown = choices.shown
choices.shown = lambda: ()  # the readout off: only what is on screen takes readings
m = mon.monitor


def fast_timer():
    t = m._timers.get("fast")
    return bool(t is not None and t.isActive()), (t.interval() if t is not None else None)


# --- 1. the readout's drop-down and a theme change --------------------------------------------
menu = usagepop.DropDown(env.mw)
usagepop._menu[0] = menu
menu.popup(QPoint(10, 60))
QTest.qWait(150)
check("drop-down open: watched, 2 s readings", m.watchers == 1 and fast_timer() == (True, mon.FAST_MS),
      (m.watchers, fast_timer()))
usagepop.theme_changed()  # the phone's appearance changed with it open
QTest.qWait(100)
QApplication.sendPostedEvents(None, 0)
QTest.qWait(50)
check("theme changed with the drop-down open: its readings stop (they ran every 2 s for good)",
      m.watchers == 0 and not fast_timer()[0] and usagepop._menu[0] is None, (m.watchers, fast_timer()))

# a drop-down that went while open, without closing (anything but theme_changed)
from aqt.qt import sip  # noqa: E402

menu = usagepop.DropDown(env.mw)
menu.popup(QPoint(10, 60))
QTest.qWait(150)
watching = m.watchers
sip.delete(menu)
QApplication.sendPostedEvents(None, 0)
m._fast_tick()
check("a drop-down gone while open: the next reading drops it and the 2 s readings stop",
      watching == 1 and m.watchers == 0 and not fast_timer()[0], (watching, m.watchers, fast_timer()))
for listener in list(m.watching):
    m.unwatch(listener)


# --- 2. Live Usage's grid lines ---------------------------------------------------------------
def render(chart, dpr):
    w, h = chart.width(), chart.height()
    img = QImage(int(w * dpr), int(h * dpr), QImage.Format.Format_ARGB32)
    img.setDevicePixelRatio(dpr)
    _pal, surface, grid = graph.surface(chart.panel)
    img.fill(QColor(surface))
    chart.render(img, QPoint(), QRegion(), QWidget.RenderFlag.DrawChildren)  # on the card's colour
    return img, QColor(surface).rgb() & 0xFFFFFF, QColor(grid).rgb() & 0xFFFFFF


def rows_at(img, x, y0, y1, surface):
    """The rows (device pixels) between y0 and y1 that are not the surface, with their colours."""
    return [(y, img.pixel(x, y) & 0xFFFFFF) for y in range(y0, y1) if img.pixel(x, y) & 0xFFFFFF != surface]


page = QWidget()
page.resize(430, 400)
empty = charts.Chart("Memory", "purple", lambda: [], figures.mb, 200, 180)
empty.setParent(page)
empty.resize(430, graph.CHART_H + 34)
top_y, bottom_y = 32, 32 + graph.CHART_H - 6  # the area's top and bottom (paintEvent)
for dpr in (1, 3):
    img, surface, grid = render(empty, dpr)
    x = int(60 * dpr)
    found = {name: rows_at(img, x, int((y - 3) * dpr), int((y + 3) * dpr), surface)
             for name, y in (("top", top_y), ("bottom", bottom_y))}
    crisp = all(len(rows) == dpr and all(c == grid for _y, c in rows) for rows in found.values())
    check(f"Live Usage at {dpr}x: each grid line {dpr} row{'s' if dpr > 1 else ''} in the line's own colour "
          "(it was a pale band over two)", crisp, (hex(grid), found))
    left = int(empty.inset * dpr) - 1  # the pixel column just left of the graph
    y = found["top"][0][0] if found["top"] else int(top_y * dpr)
    check(f"Live Usage at {dpr}x: the lines end at the graph's edges", img.pixel(left, y) & 0xFFFFFF == surface,
          hex(img.pixel(left, y) & 0xFFFFFF))

# with a line drawn (the right half of the span), the middle line too
now = time.time()
half = [(now - 90 + i * 2, 30.0 + (i % 5)) for i in range(45)]
drawn = charts.Chart("CPU", "accent", lambda: half, figures.pct, 50, 180)
drawn.setParent(page)
drawn.resize(430, graph.CHART_H + 34)
img, surface, grid = render(drawn, 1)
mid = rows_at(img, 40, top_y + 40, top_y + 50, surface)
check("Live Usage: the middle line one row, where no line is drawn over it", len(mid) == 1 and mid[0][1] == grid,
      (hex(grid), mid))


# --- 3. Dark Mode off, back to Slate: one save -----------------------------------------------
from aqt.theme import Theme  # noqa: E402

commits = [0]
db = env.mw.pm.db
real_commit = db.commit
db.commit = lambda *a, **k: (commits.__setitem__(0, commits[0] + 1), real_commit(*a, **k))[1]
themes = []
env.mw.pm.set_theme(Theme.DARK)
env.mw.set_theme = lambda t: (themes.append(t), env.mw.pm.set_theme(t))
bars = []
real_redraw = barpages.redraw_bars
barpages.redraw_bars = lambda: bars.append(1)
real_show_first = darkmode.show_first
darkmode.show_first = lambda night: None  # (the bars' pages: none here)
setting(bar_tint="slate", light_before={"slate": True, "theme": Theme.LIGHT.value})
commits[0] = 0
darkmode.set_dark(False)
darkmode.finish_pending()
check("Dark Mode off, back to Slate: one save (three up to -70)", commits[0] == 1, commits[0])
check("... Slate kept, nothing left remembered, Anki's theme Light",
      barstyle.coloured() and custom.config.settings()["light_before"] is None and themes == [Theme.LIGHT],
      (barstyle.coloured(), custom.config.settings()["light_before"], themes, bars))
setting(bar_tint="theme", light_before={ "theme": Theme.LIGHT.value})
env.mw.pm.set_theme(Theme.DARK)
commits[0] = 0
darkmode.set_dark(False)
darkmode.finish_pending()
check("Dark Mode off, back to plain Light: one save, as before", commits[0] == 1 and not barstyle.coloured(), commits[0])
db.commit = real_commit
barpages.redraw_bars, darkmode.show_first = real_redraw, real_show_first
env.mw.pm.set_theme(Theme.LIGHT)
setting(bar_tint="slate", light_before=None)


# --- 4. the deck list's and overview's bar held closed ----------------------------------------
from aqt.toolbar import BottomWebView  # noqa: E402

PAGE_H = 92  # the answer bar's page, still in the bar as the overview comes


class Bar(QWidget):
    """The bottom bar's web view: its page answers a measure a few ms later, as WebKit does."""

    mw = env.mw
    page_h = PAGE_H
    _onHeight = BottomWebView._onHeight
    animate_height = BottomWebView.animate_height

    def evalWithCallback(self, js, cb):
        QTimer.singleShot(8, lambda: cb(self.page_h))

    def eval(self, js):
        pass

    def adjustHeightToFit(self):  # (Anki's)
        self.evalWithCallback("document.documentElement.offsetHeight", self._onHeight)


def leave_review(reduce_motion, wait_ms, animate_first=False):
    """AnkiQt.moveToState("overview") from the review, as it runs: _reviewCleanup shows the bar
    (state still "review": its page measured 50 ms later and the bar animated to it), the state,
    the overview, the bar measured, then state_did_change. The bar's heights from then on."""
    env.mw.pm.reduce_motion = lambda: reduce_motion
    bar = Bar()
    bar.setFixedHeight(PAGE_H)
    env.mw.bottomWeb = bar
    env.mw.state = "review"
    if animate_first:  # an opening animation under way in the review (Reduce Motion off)
        bar.setFixedHeight(10)
        bar.animate_height(PAGE_H)
        QTest.qWait(40)

    def cb(height):
        if height is not None:
            bar.animate_height(height)

    QTimer.singleShot(50, lambda: bar.evalWithCallback("document.documentElement.offsetHeight", cb))
    env.mw.state = "overview"
    bar.adjustHeightToFit()
    deckbar._state_changed("overview", "review")
    heights = []
    t0 = time.monotonic()
    timer = QTimer()
    timer.timeout.connect(lambda: heights.append((round((time.monotonic() - t0) * 1000), bar.height())))
    timer.start(5)
    QTest.qWait(wait_ms)
    timer.stop()
    return bar, [h for h in heights if h[1] > 0]


_bar, opened = leave_review(True, 400)
check("review → overview (Reduce Motion on): the answer bar never shows again under the overview",
      not opened, (opened[:1], opened[-1:], len(opened)))
_bar, opened = leave_review(False, 900)
check("review → overview (Reduce Motion off): nor through its opening animation", not opened,
      (opened[:1], opened[-1:], len(opened)))
_bar, opened = leave_review(False, 600, animate_first=True)
check("an opening animation still running from the review: stopped, not ending open", not opened,
      (opened[:1], opened[-1:], len(opened)))

bar = Bar()
env.mw.bottomWeb = bar
env.mw.state = "review"
bar._onHeight(PAGE_H)
check("in a review the bar takes its page's height", bar.height() == PAGE_H, bar.height())
env.mw.state = "overview"
bar.setFixedHeight(0)
bar._onHeight(PAGE_H)
check("on the overview with the iOS look: held closed", bar.height() == 0, bar.height())
setting(ios_pages=False)
bar._onHeight(PAGE_H)
check("... without the look: Anki's own height", bar.height() == PAGE_H, bar.height())
setting(ios_pages=True)
other = Bar()
other.setFixedHeight(0)
other._onHeight(PAGE_H)
check("another web view of the class: untouched", other.height() == PAGE_H, other.height())


# --- 5. the closed bar's page not drawn again -------------------------------------------------
from aqt.deckbrowser import DeckBrowserBottomBar  # noqa: E402
from aqt.overview import OverviewBottomBar  # noqa: E402
from aqt.reviewer import ReviewerBottomBar  # noqa: E402
from aqt.toolbar import BottomBar  # noqa: E402


class FakeBottom(BottomWebView):
    """The bottom web view: what BottomBar.draw asks of it, its page's head from the kit."""

    _kc_drawn = False  # (a Qt object that was never made can't be asked for what it hasn't)

    def __init__(self):  # (no web engine here)
        self.loads, self.heads, self.handler, self.h, self.measured, self.ran = 0, [], None, 0, 0, []

    def eval(self, js):
        self.ran.append(js)

    def height(self):
        return self.h

    def setFixedHeight(self, h):
        self.h = h

    def set_bridge_command(self, func, context):
        self.handler = func

    def stdHtml(self, body, css=None, js=None, head="", context=None, default_css=True):
        self.loads += 1
        self.heads.append(barpages.extra_head(self, context))  # as slate's stdHtml adds it

    def adjustHeightToFit(self):
        self.measured += 1


web = FakeBottom()
env.mw.bottomWeb = web
bottom = BottomBar.__new__(BottomBar)
bottom.mw, bottom.web, bottom.link_handlers = env.mw, web, {}
bottom._linkHandler = lambda url: None
ov, decks, rev = (OverviewBottomBar.__new__(OverviewBottomBar), DeckBrowserBottomBar.__new__(DeckBrowserBottomBar),
                  ReviewerBottomBar.__new__(ReviewerBottomBar))
env.mw.state = "review"
web.stdHtml("answer bar", context=rev)
env.mw.state = "overview"
first, second = (lambda url: "first"), (lambda url: "second")
bottom.draw(buf="<button>Options</button>", web_context=ov, link_handler=first)
closed = lambda: web.__dict__.get("_kc_closed_bar")  # noqa: E731  (the page's marker, as extra_head set it)
check("overview after a review: its closed bar drawn once", web.loads == 2 and deckbar.CLOSE_JS in web.heads[-1]
      and closed() is True, (web.loads, closed()))
bottom.draw(buf="<button>Options</button>", web_context=ov, link_handler=second)
check("the overview drawn again (RWKV's counts in): the closed bar not drawn again, its links' handler set",
      web.loads == 2 and web.handler is second and web.h == 0, (web.loads, web.handler))
env.mw.state = "deckBrowser"
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=first)
check("... nor on the deck list", web.loads == 2 and web.handler is first, web.loads)
env.mw.state = "review"
web.stdHtml("answer bar", context=rev)
env.mw.state = "deckBrowser"
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=second)
check("... nor over the answer bar's page after another review (-95), whose clock stops",
      web.loads == 3 and web.handler is second and web.h == 0 and any("kcRest" in js for js in web.ran), web.loads)
web.loads = 2
setting(ios_pages=False)
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=first)
check("without the iOS look: drawn, as Anki does", web.loads == 3 and closed() is False, (web.loads, closed()))
setting(ios_pages=True)
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=first)
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=first)
check("the look on again: closed, nothing drawn for it (-95)", web.loads == 3 and web.h == 0, web.loads)
setting(enabled=False)
bottom.draw(buf="<button>Create Deck</button>", web_context=decks, link_handler=first)
check("the kit off: drawn, as Anki does", web.loads == 4, web.loads)
setting(enabled=True)
env.mw.state = "review"
web.stdHtml("answer bar", context=rev)
env.mw.state = "overview"
bottom.draw(buf="<button>Options</button>", web_context=ov, link_handler=first)
check("back from the next review: only the review's own page was loaded (-95)", web.loads == 5 and web.h == 0, web.loads)


# --- 6. the readings ------------------------------------------------------------------------
reads: dict[str, int] = {}


def counted(key, result):
    def read(*_a, **_k):
        reads[key] = reads.get(key, 0) + 1
        return result
    return read


saved = mon.time, {k: getattr(readings, k) for k in ("memory_mb", "thermal", "cpu_seconds")}
clock, cpu = [1000.0], [50.0]
mon.time = types.SimpleNamespace(monotonic=lambda: clock[0], time=lambda: clock[0])
readings.cpu_seconds = lambda: cpu[0]
readings.memory_mb = counted("memory", 300.0)
readings.thermal = counted("heat", 0)
try:
    mm = mon.Monitor()
    mm.schedule = lambda: None
    choices.shown = lambda: ("cpu",)
    mm.restart(True)
    for _ in range(36):  # three minutes of the readout
        clock[0] += 5
        cpu[0] += 0.1
        mm.sample("fast")
    mem = [v for _t, v in charts.series(list(mm.fast), "mem") if v is not None]
    cpus = [v for _t, v in charts.series(list(mm.fast), "cpu") if v is not None]
    check("readout on: its readings carry the memory, Live Usage's Memory graph as long as its CPU graph "
          "(it said \"Collecting…\")", len(mem) == len(cpus) == 36, (len(mem), len(cpus)))
    check("... and no heat (Live Usage's alone)", reads.get("heat", 0) == 0, reads)
    chart = charts.Chart("Memory", "purple", lambda: charts.series(list(mm.fast), "mem"), figures.mb,
                            200, 180)
    chart.resize(430, graph.CHART_H + 34)
    area = QRectF(chart.inset, 32, 430 - 2 * chart.inset, graph.CHART_H - 6)
    runs = chart.segments(charts.series(list(mm.fast), "mem"), area, 400, clock[0])
    check("... drawn across the graph", len(runs) == 1 and runs[0][0].x() <= area.left() + 12,
          [(len(r), r[0].x()) for r in runs])

    # the readout off, then Live Usage opened ten minutes later: the CPU from now
    choices.shown = lambda: ()
    clock[0] += 600
    cpu[0] += 60  # 10 % of a core over the ten minutes (RWKV's scoring), idle now
    listener = lambda: None  # noqa: E731
    mm.watch(listener, details=True)
    first = mm.fast[-1]
    check("Live Usage opened after a pause: its first reading has no CPU figure over the pause "
          "(it drew the ten minutes' 10 % as now)", first.cpu is None and first.mem == 300.0, first.cpu)
    clock[0] += 2
    cpu[0] += 0.02
    after = mm.sample("fast")
    check("... the next one is the last 2 s", after.cpu is not None and abs(after.cpu - 1.0) < 0.01, after.cpu)
    mm.unwatch(listener)
    clock[0] += 300
    cpu[0] += 30
    mm.watch(listener)  # the drop-down: no reading at once
    clock[0] += 2
    cpu[0] += 0.02
    tick = mm.sample("fast")
    check("the drop-down opened after a pause: its first figure is its first 2 s", tick.cpu is not None
          and abs(tick.cpu - 1.0) < 0.01, tick.cpu)
    mm.unwatch(listener)
    # with the readout on (its timer running), the count goes on
    choices.shown = lambda: ("cpu",)
    mm._run("fast", 5000, lambda: None)
    clock[0] += 5
    cpu[0] += 0.5
    mm.sample("fast")
    clock[0] += 2
    cpu[0] += 0.04
    mm.watch(listener, details=True)
    check("Live Usage opened with the readout on: the CPU since its last reading", mm.fast[-1].cpu is not None
          and abs(mm.fast[-1].cpu - 2.0) < 0.01, mm.fast[-1].cpu)
    mm.unwatch(listener)
    mm._run("fast", 0, None)
finally:
    mon.time = saved[0]
    for k, v in saved[1].items():
        setattr(readings, k, v)
    choices.shown = real_shown


# --- 7. the overview's title ------------------------------------------------------------------
css = assets.load("decks/deckpage.css")
title = css.split("center > h3 {", 1)[1].split("}", 1)[0] if css else ""
large = "QLabel#kcLargeTitle { font-size: 34px" in sheets.page(False)
# -76 (the deck's name smaller at first): 28 px, iOS's Title 1;
# Preferences' large title stays 34
check("the overview's title 28 px since -76 (Title 1; Preferences' large title still 34)",
      "font-size: 28px" in title and large, title)

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
