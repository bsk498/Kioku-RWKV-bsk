"""-127: the bars: what stays of them with the kit off, the status group's ink, two changes of theme close together, the
phone's 24-hour clock, a page's way in, the bars' style changed under a card, a fault while Qt moves its views, an empty
bottom bar's second chance, a sheet's shade; and how often they are asked and told. Chromium for the ink (KC_CHROMIUM:
another one than Playwright's own).
"""
import asyncio
import contextlib
import heapq
import os
import re
import sys
import time
import types

import screens84

scr = screens84.Screens(settings={"bar_style": "capsule", "topbar": True, "page_moves": True, "theme_fade": True})
import aqt  # noqa: E402
import aqt.main  # noqa: E402
import aqt.overview  # noqa: E402
import aqt.qt as qt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import batteryicon, darkmode, floatcheck, floating, pagecolour, phone, strip, tone  # noqa: E402
from kioku.custom.core import uikit  # noqa: E402
from kioku.custom.review import cardedge  # noqa: E402

mw = scr.env.mw
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


class Clock:
    """Qt's one-shot timers on a clock of the test's own."""

    def __init__(self):
        self.now, self.waiting, self.n = 0, [], 0

    def single_shot(self, ms, fn, *_more):
        self.n += 1
        heapq.heappush(self.waiting, (self.now + ms, self.n, fn))

    def run(self, until):
        while self.waiting and self.waiting[0][0] <= until:
            self.now, _n, fn = heapq.heappop(self.waiting)
            fn()
        self.now = until


@contextlib.contextmanager
def clock():
    ours, qts, ankis = Clock(), qt.QTimer.singleShot, mw.progress.single_shot
    qt.QTimer.singleShot = staticmethod(ours.single_shot)
    mw.progress.single_shot = ours.single_shot
    try:
        yield ours
    finally:
        qt.QTimer.singleShot, mw.progress.single_shot = qts, ankis


@contextlib.contextmanager
def iphone(**classes):
    """sys.platform says iOS, and rubicon has these classes."""
    names = ("rubicon", "rubicon.objc", "kioku_platform.webview")
    was, platform = {n: sys.modules.get(n) for n in names}, sys.platform
    objc = types.ModuleType("rubicon.objc")
    objc.at, objc.ObjCInstance = str, lambda _pointer: classes["view"]
    objc.ObjCClass = lambda name: classes.get(name) or Anything()
    webview = types.ModuleType("kioku_platform.webview")
    webview.prop = lambda of, name: True if name == "isStatusBarHidden" else getattr(of, name, None)
    sys.modules.update({"rubicon": types.ModuleType("rubicon"), "rubicon.objc": objc, "kioku_platform.webview": webview})
    sys.platform = "ios"
    try:
        yield
    finally:
        sys.platform = platform
        for name, module in was.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module


class Anything:
    def __getattr__(self, _name):
        return lambda *_a: Anything()


# --- the kit off -----------------------------------------------------------------------------------------------------
top = scr.top()
check("the top bar has the kit's style", "--kc-" in top)
kit.config.save({"enabled": False})
off_top, off_low = scr.top(usage=""), scr.answer_bar()
kit.config.save({"enabled": True})
for name, html in (("top", off_top), ("answer", off_low)):
    left = sorted(set(re.findall(r"--?kc-[\w-]+", html)))
    check(f"the kit off: nothing of it in the {name} bar's page", left == [], left)


# --- Dark Mode, and back again before the first change's time is up --------------------------------------------------
class Shot(Anything):
    layer = Anything()

    def __init__(self, window):
        self.window = window

    def removeFromSuperview(self):  # noqa: N802
        self.window.over.remove(self)


class Window:
    def __init__(self):
        self.over = []

    def snapshotViewAfterScreenUpdates_(self, _after):  # noqa: N802
        return Shot(self)

    def addSubview_(self, view):  # noqa: N802
        self.over.append(view)


def wait(seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        qt.QApplication.processEvents()
        time.sleep(.005)


window = Window()
someone = types.SimpleNamespace(pm=types.SimpleNamespace(set_theme=lambda _t: None), setupStyle=lambda: None)
kit.config.save({"quick_theme": False})  # (Anki's own way: the window's style is not what this is about)
with iphone(view=types.SimpleNamespace(window=window)):
    aqt.main.AnkiQt.set_theme(someone, 1)
    check("a change of theme: the screen as it was over it", len(window.over) == 1, window.over)
    wait(2.3)
    check("... which has faded", window.over == [], window.over)
    aqt.main.AnkiQt.set_theme(someone, 0)
    second = window.over[:]
    wait(.35)
    check("back again 2.3 s later: its own picture stays, though the first's time is up now",
          len(second) == 1 and window.over == second, (second, window.over))
    wait(1.2)
    check("... and is gone in the end", window.over == [], window.over)
kit.config.save({"quick_theme": True})


# --- the phone's clock changed to 24 hours while Kioku is away ------------------------------------------------------
class Page:
    """A bar's web view: the scripts it is sent."""

    def __init__(self, answers=()):
        self.js, self.answers, self.tall = [], answers, 40

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *_a, **_k: None

    def eval(self, js):
        self.js.append(js)

    def evalWithCallback(self, js, cb):  # noqa: N802
        self.js.append(js)
        cb(self.answers)

    def height(self):
        return self.tall

    def setFixedHeight(self, tall):  # noqa: N802
        self.tall = tall


times = types.SimpleNamespace(tm_hour=21, tm_min=41)
own_time, format_ = time.localtime, ["h a"]
formats = types.SimpleNamespace(dateFormatFromTemplate_options_locale_=lambda *_a: format_[0])
kit.config.save({"status_time": True, "status_ampm": True, "status_network": False, "battery_icon": False})
bars = mw.toolbarWeb, mw.bottomWeb = Page(), Page()
back = qt.Qt.ApplicationState.ApplicationActive
time.localtime = lambda *_a: times
try:
    with iphone(NSDateFormatter=formats, view=None):
        mw.state, tray = "review", []
        gui_hooks.top_toolbar_will_set_right_tray_content(tray, mw.toolbar)
        check("on its side the bar has the time, as the phone's clock is set", "9:41" in tray[-1] and "PM" in tray[-1], tray)
        format_[0], times.tm_min = "HH", 42
        batteryicon._on_app_state(back)
        check("the phone set to 24 hours, then back in Kioku: so has the bar", "21:42" in bars[0].js[-1], bars[0].js)
finally:
    time.localtime = own_time
real, reads = phone.battery, []
phone.battery = lambda: reads.append(1) or (.87, 1, False)
kit.config.save({"battery_icon": True})
mw.state = "deckBrowser"  # (iOS's status bar is up there: the group is in the page, hidden)
gui_hooks.top_toolbar_will_set_right_tray_content(tray := [], mw.toolbar)
batteryicon.refresh()
check("hidden, it takes no reading of the battery", reads == [] and "kc-status hidden" in tray[-1], (reads, tray))
phone.battery = real

# --- a page's way in ------------------------------------------------------------------------------------------------
aqt.overview.Overview.web = Page()  # (its own view, with the page that goes)
gui_hooks.state_will_change("overview", "deckBrowser")
check("a deck opened: its page grows out of the list", 'id="kc-move"' in scr.overview())
check("... drawn again: at once", 'id="kc-move"' not in scr.overview())
kit.config.save({"page_moves": False})
gui_hooks.state_will_change("overview", "deckBrowser")
plain = scr.overview()
kit.config.save({"page_moves": True})
check("opened with Animations off, which are then turned on: drawn again, its page doesn't come in a second time",
      'id="kc-move"' not in plain and 'id="kc-move"' not in scr.overview())

# --- Classic and back to Capsule under a card ------------------------------------------------------------------------
own_web = mw.__dict__.get("web")
mw.state, mw.web, mw.toolbarWeb, mw.bottomWeb = "review", Page("rgb(40, 42, 44)"), Page(), Page()
kit.config.save({"bar_style": "capsule"})
with clock() as at:
    pagecolour.card_colour((250, 249, 248))
    kit.config.save({"bar_style": "classic"})
    pagecolour.refresh()
    pagecolour.card_colour((40, 42, 44))  # (the next card is a dark one, or the theme has turned)
    kit.config.save({"bar_style": "capsule"})
    pagecolour.refresh()
    at.run(1000)
    check("capsules again under another card: they float on this one's colour, not the last they saw",
          "rgb(40, 42, 44)" in "".join(mw.bottomWeb.js), (pagecolour.page, mw.bottomWeb.js))
    asked = len(mw.web.js)
    pagecolour.refresh()
    at.run(2000)
    check("... and the page isn't asked again", len(mw.web.js) == asked, mw.web.js)
mw.web = own_web

# --- pages behind the bars: a fault while Qt moves its views ---------------------------------------------------------
looks, real_sync, faults = [], floating._sync, 1


def look():
    looks.append(floating._s.key)
    if len(looks) <= faults:
        raise RuntimeError("no page just now")


floating._sync, stops, got_through = look, floating.stop, floatcheck.got_through
floating.stop, floatcheck.got_through = lambda: setattr(floating._s, "on", False), lambda: None
with clock() as at:
    floating._s.on, floating._s.key = True, ("where they were",)
    floating.soon()
    at.run(10)
    check("a fault in the middle of Qt's change: looked at anew right after, and the pages stay",
          looks == [("where they were",), None] and floating._s.on and not floating._s.broken, (looks, floating._s))
    looks.clear()
    faults = 9
    floating.soon()
    at.run(20)
    check("... one that stays puts them back between the bars",
          not floating._s.on and floating._s.broken == "a fault", floating._s)
floating._sync, floating.stop, floatcheck.got_through = real_sync, stops, got_through
floating._s.on, floating._s.key, floating._s.broken = False, None, ""

# --- the shade, with a hook that an Anki to come may not have --------------------------------------------------------
used = [h._hooks for h in (
    gui_hooks.theme_did_change, gui_hooks.reviewer_did_show_question, gui_hooks.main_window_did_init)]
kept, late = [hooks[:] for hooks in used], gui_hooks.webview_did_inject_style_into_page
del gui_hooks.webview_did_inject_style_into_page
try:
    tone.install()
    told = [len(hooks) - len(was) for hooks, was in zip(used, kept)]
except AttributeError as e:
    told = e
finally:
    gui_hooks.webview_did_inject_style_into_page = late
    for hooks, was in zip(used, kept):
        hooks[:] = was
check("without the hook for pages loaded by address the slider's shade still follows theme, card and sun",
      told == [1, 1, 1], told)

# --- a bottom bar without its buttons -------------------------------------------------------------------------------
drawn = []
mw.deckBrowser = types.SimpleNamespace(_drawButtons=lambda: drawn.append("decks"), refresh=lambda: None)
mw.overview = types.SimpleNamespace(_renderBottom=lambda: drawn.append("deck"), refresh=lambda: None)
kit.config.save({"ios_pages": False, "bar_style": "classic"})
mw.toolbarWeb, mw.bottomWeb = Page(), Page([0, 0, 0, 40, 40, "", False, 393])


def shown(new, old):
    drawn.clear()
    mw.state = new
    with clock() as at:
        gui_hooks.state_did_change(new, old)
        at.run(20_000)
    return drawn[:]


check("the deck list's bar has come without its buttons: drawn again, once", shown("deckBrowser", "overview") == ["decks"], drawn)
check("... not at every visit", shown("deckBrowser", "overview") == [], drawn)
check("a deck's page has a bar of its own: that one too", shown("overview", "deckBrowser") == ["deck"], drawn)
kit.config.save({"ios_pages": True, "bar_style": "capsule"})
mw.state, heights = "deckBrowser", []
mw.bottomWeb.height, mw.bottomWeb.setFixedHeight = lambda: 34, heights.append
with clock() as at:
    gui_hooks.state_did_change("deckBrowser", "overview")
    heights.clear()
    at.run(900)
    first = len(heights)
    at.run(20_000)
check("a bar with nothing in it that iOS opened again is closed, and looked at once more, later",
      heights == [0, 0] and first == 1, (first, heights))

# --- a sheet over the page ------------------------------------------------------------------------------------------
role = qt.QPalette.ColorRole.Window
mw.state, mw.toolbarWeb = "deckBrowser", None
strip.refresh_window()
plain = mw.palette().color(role).getRgb()[:3]
strip.dim(.26)
shaded = mw.palette().color(role).getRgb()[:3]
strip.refresh_window()  # (a card's colour, the evening's shade, a setting: all come this way)
check("the strip behind the clock is as dark as the page under a sheet, and stays so when it is drawn anew",
      shaded == tuple(int(v * .74) for v in plain) and mw.palette().color(role).getRgb()[:3] == shaded, (plain, shaded))
strip.dim(0)
check("... and back", mw.palette().color(role).getRgb()[:3] == plain)
margins, mw.toolbarWeb = mw.contentsMargins(), None
mw.setContentsMargins(0, 59, 0, 0)
tops, mw.update = [], lambda *rect: tops.append(rect)
with clock() as at:
    for step in (.1, .2, .26, .1):
        strip.dim(step)
    at.run(2000)
    in_steps = len(tops)
    strip.dim(0)
    at.run(4000)
    strip.refresh_window()
    at.run(6000)
del mw.update
mw.setContentsMargins(margins)
check("a new colour of the strip is painted twice more, as iOS can keep the frame before; not each step of a sheet's shade",
      in_steps == 0 and tops == [(0, 0, mw.width(), 59)] * 2, (in_steps, tops))
sets, mw.setPalette = [], lambda palette: sets.append(palette)
strip.refresh_window()
strip.refresh_window()
del mw.setPalette
check("asked again with nothing changed: the window isn't given its colour again (Qt tells every widget in it)", sets == [], len(sets))


# --- Dark Mode with a light card on the screen ----------------------------------------------------------------------
class OverStrip:
    """iOS's view behind the clock: the colours it is given."""

    def __init__(self):
        self.shown = []

    def show(self, _window, _height, rgb):
        self.shown.append(rgb)


CARD, clocks = (208, 207, 205), []
mw.state, mw.web, mw.toolbarWeb, mw.bottomWeb = "review", Page(), None, None
mw.show()
strip._s.native = over = OverStrip()
set_clock, uikit.set_light_status_bar = uikit.set_light_status_bar, lambda on: (clocks.append(on), setattr(uikit, "_light_status_bar", on))
pagecolour.card_colour(CARD)
cardedge.set_view(types.SimpleNamespace(page=Anything), CARD)
check("a light card: behind the clock its colour, the clock in black", over.shown[-1:] == [CARD] and not uikit._light_status_bar, over.shown)
darkmode.show_first(True)
check("Dark Mode: the strip is dark with the pages, and the clock white", max(over.shown[-1]) < 90 and uikit._light_status_bar,
      over.shown, clocks)
theme_manager.night_mode = True  # (Qt's part, 0.12 s later)
del over.shown[:], clocks[:]
gui_hooks.theme_did_change()
at_once, clock_then = over.shown[:], clocks[:]
wait(.05)
check("... and it stays dark until the card has said its new colour: no flash of the old one", CARD not in at_once + over.shown
      and False not in clock_then + clocks, at_once, over.shown, clock_then, clocks)
theme_manager.night_mode = False
gui_hooks.theme_did_change()
wait(.05)
uikit.set_light_status_bar, strip._s.native, strip._s.key = set_clock, None, None
mw.hide()


# --- the group's ink --------------------------------------------------------------------------------------------------
async def ink():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get("KC_CHROMIUM"))
        mw.state = "review"
        times.tm_min = 41
        time.localtime = lambda *_a: times
        try:
            html = scr.top("review", usage="")
            page = await browser.new_page(viewport={"width": 852, "height": 60})
            await page.set_content(html.replace("</head>", "<style>#kc-menu { color: rgb(120, 60, 20) !important; }</style></head>"))
            await page.wait_for_timeout(300)
            ask = "(() => { const e = document.getElementById('kc-status'); return [getComputedStyle(e).color, e.textContent]; })()"
            before = await page.evaluate(ask)
            mw.toolbarWeb, times.tm_min = Page(), 42
            batteryicon.refresh()
            for js in mw.toolbarWeb.js:
                await page.evaluate(js)
            await page.wait_for_timeout(100)
            after = await page.evaluate(ask)
        finally:
            time.localtime = own_time
        check("the time has the ink of the bar's other words", before[0].startswith("rgba(120, 60, 20") or before[0] == "rgb(120, 60, 20)", before)
        check("... and keeps it when the minute turns", after[0] == before[0] and "42" in after[1], (before, after))
        await browser.close()


asyncio.run(ink())

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
