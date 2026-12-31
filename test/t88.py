"""-88: the pages behind the capsules (floating.py, with a stand-in for UIKit), the answer bar's one
height (barheight.js), ☰'s long lists (menupanel.py), a look for each bar style (styles.py), pages that
reach the screen's bottom (prefswindow._patch_layout), the timebox, AnkiHub's button.
What UIKit and WebKit do with it can only be seen on a phone. Needs KIOKU_APP and KIOKU_REAL (ui39), and
Playwright for the pages.

    python3 t88.py
"""
import asyncio
import json
import os
import sys
import tempfile
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import screens84 as scr84  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QApplication, QMainWindow, QVBoxLayout, QWidget  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import assets, pages, patch, safestart  # noqa: E402
from kioku.custom.bars import barpages, floatcheck, floating, floatviews  # noqa: E402
from kioku.custom.review import barheight, bottombar  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402
from kioku.custom.settings import styles, tabpages  # noqa: E402
from kioku.custom.system import barmeasure  # noqa: E402

mw = aqt.mw
D = kit.config.DEFAULTS


def fresh(**k):
    kit.config.save({**{x: D[x] for x in (*styles.KEPT, "bar_style", "looks", "style_looks", "page_behind", "card_fade",
                                  "hide_ankihub_link")}, **k})


# --- defaults ---------------------------------------------------------------------------------------------
check("new settings: on, each with a row", all(D[k] is True for k in ("page_behind", "style_looks", "hide_ankihub_link"))
      and all(f'"{k}"' in paths.settings_source() for k in ("page_behind", "style_looks", "hide_ankihub_link")))
check("the card doesn't fade unless asked to", D["card_fade"] is False)
check("the capsule sits low", (D["cap_bottom_padding"], D["cap_bottom_padding_portrait"]) == (6, 16))
check("what a style keeps is all there", all(k in D for k in styles.KEPT), [k for k in styles.KEPT if k not in D])

# --- the pages behind the bars ------------------------------------------------------------------------------


class View:
    """A native view."""

    def __init__(self, name, parent=None, frame=(0, 0, 0, 0)):
        self.name, self.parent, self.frame, self.hidden = name, parent, frame, False


class Fake:
    """floatviews.Native, with plain objects."""

    def __init__(self):
        self.calls, self.lacks, self.insets, self.over, self.down = [], "", None, None, 0.0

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
        self.calls.append("opened " + view.name)
        return [view]

    def clip(self, views):
        self.calls += ["clipped " + v.name for v in views]

    def place(self, view, x, y, w, h):
        view.frame = (x, y, w, h)

    def front(self, parent, view):
        self.calls.append("front " + view.name)

    def adopt(self, parent, view):
        view.parent = parent

    def give_back(self, host, view):
        view.parent, view.frame, view.hidden = host, (0, 0, *self.size(host)), False

    def touchable(self, view):
        return True

    def touched(self, window, web, x, y):
        got = self.over(x, y) if self.over else ""
        return (False, got) if got else (True, "WKContentView")

    def hide(self, view, yes):
        view.hidden = yes

    def able(self, view):
        return self.lacks

    def room(self, view, top, bottom, before):
        self.insets = (top, bottom)

    def keep(self, view, top, bottom):
        return False

    def whole(self, view, before):
        self.insets = None


class Page:
    def __init__(self, web):
        self._web = web


class NativeWeb:
    def __init__(self, view):
        self.webview, self.colour = view, None

    def attach(self, host):
        self.webview.parent = host

    def set_background(self, *c):
        self.colour = c


class Web(QWidget):
    def __init__(self, name, window):
        super().__init__()
        ui39.native(self)
        self.host = View(name + " host", window)
        self.host.widget = self
        self._page = Page(NativeWeb(View(name, self.host)))
        self.js, self.seen = [], None

    def page(self):
        return self._page

    def eval(self, js):  # noqa: A003
        self.js.append(js)

    def evalWithCallback(self, js, cb):  # noqa: N802
        if self.seen is not None:
            cb(self.seen() if callable(self.seen) else self.seen)


folder = tempfile.mkdtemp()
real_documents = safestart.documents_dir
safestart.documents_dir = safestart.documents_dir = lambda: folder
MARK = os.path.join(folder, floatcheck.TRYING)


def start(lacks="", seen=None, clock=0.0):
    """A window with the three web views, as after a start. clock: iOS's own area over the top bar, in points."""
    floating._safe_top = lambda: clock
    for w in QApplication.topLevelWidgets():  # (the windows before this one: another window up puts the look at the taps off)
        w.hide()
    win = QMainWindow()
    win.nview = View("window")
    win.nview.widget = win
    middle = QWidget()
    win.setCentralWidget(middle)
    box = QVBoxLayout(middle)
    box.setContentsMargins(0, int(clock), 0, 0)
    box.setSpacing(0)
    win.toolbarWeb, win.web, win.bottomWeb = (Web(n, win.nview) for n in ("top", "page", "bottom"))
    win.host = win.nview
    for w, h in ((win.toolbarWeb, 60), (win.web, 0), (win.bottomWeb, 90)):
        box.addWidget(w)
        if h:
            w.setFixedHeight(h)
    win.resize(393, 852)
    win.progress, win.pm, win.col, win.state = mw.progress, mw.pm, mw.col, "review"
    win.reviewer = types.SimpleNamespace(web=win.web, state="question")
    win.web.seen = seen
    aqt.mw = win
    vars(floating._s).update({"native": Fake(), "on": False, "broken": "", "good": False, "noted": False, "tries": 0, "key": None,
                        "told": None, "top": 0.0, "pending": False, "settling": False, "missed": 0, "reached": False, "home": False, "stay": False, "waits": 0})
    floating._s.native.lacks = lacks
    win.show()
    env.settle()
    return win, floating._s.native


fresh()
later = []
real_safe_top = floating._safe_top
real_later = floating.later
floating.later = floatcheck.later = lambda ms, what: later.append((ms, what))
win, n = start(seen=lambda: [393 / .85, 702 / .85, 702 / .85, True])
floating.sync()
page, top, bottom = (w._page._web.webview for w in (win.web, win.toolbarWeb, win.bottomWeb))
check("on: the page is as tall as the window, its room between the bars", floating.active() and page.frame[3] == 852
      and n.insets == (60.0, 90.0), (page.frame, n.insets))
check("the bars' pages lie over it, where their Qt views are", top.parent is bottom.parent is win.nview
      and top.frame == (0, 0, 393, 60) and bottom.frame == (0, 762, 393, 90) and n.calls[-1] == "front bottom", (top.frame, bottom.frame))
check("... see-through", win.toolbarWeb._page._web.colour[3] == win.bottomWeb._page._web.colour[3] == 0.0)
check("a try is on file until the page has measured right", os.path.exists(MARK))
[what() for ms, what in later if ms == floating.CHECK_MS]
check("... and then not", floating._s.good and not os.path.exists(MARK))
win.bottomWeb.setFixedHeight(140)
env.settle()
floating.sync()
check("a taller bar: the room follows", n.insets == (60.0, 140.0) and bottom.frame == (0, 712, 393, 140), (n.insets, bottom.frame))
win.bottomWeb.hide()
env.settle()
floating.sync()
check("a bar put away: hidden with its view, the page's room to the end", bottom.hidden and n.insets == (60.0, 0.0), n.insets)
win.bottomWeb.show()
env.settle()
win.bottomWeb._page._web.attach(win.bottomWeb.host)
check("Kioku puts a bar back into its view: it stays over the page", bottom.parent is win.nview and not bottom.hidden)
kit.config.save({"page_behind": False})
floating.refresh()
check("switched off: each page back in its own view, as it was", not floating.active() and page.parent is win.web.host
      and page.frame[3] == win.web.height() and n.insets is None and bottom.parent is win.bottomWeb.host)
kit.config.save({"page_behind": True})
floating.refresh()
check("on again", floating.active())
kit.config.save({"bar_style": "classic"})
floating.refresh()
check("Classic: never", not floating.active())
fresh()

win, n = start(lacks="_setObscuredInsets:")
floating.sync()
check("a WebKit without the calls: the pages stay between the bars", not floating.active()
      and floating._s.broken and win.web._page._web.webview.parent is win.web.host)

later.clear()
win, n = start(seen=[462, 1002, 1002, True])  # (the page takes the whole screen as its room)
floating.sync()
for _ in range(6):
    due = [what for ms, what in later if ms == floating.CHECK_MS]
    later.clear()
    [what() for what in due]
check("the page measures wrong three times: given up, everything put back", not floating.active()
      and "measures" in floating._s.broken and win.web._page._web.webview.parent is win.web.host, floating._s.broken)
check("... which is no crash: nothing left on file", not os.path.exists(MARK))

for i in range(floatcheck.MOST_TRIES):  # (starts that ended before the page had measured)
    win, n = start()
    floating.sync()
    check(f"start {i + 1} that never got through: tried", floating.active())
win, n = start()
floating.sync()
check("after two of them: not tried again", not floating.active() and floating._s.broken == floatcheck.NEVER
      and win.web._page._web.webview.parent is win.web.host, floating._s.broken)
with open(MARK, "w", encoding="utf-8") as fh:
    fh.write("an-older-build 2")
win, n = start()
floating.sync()
check("a new build tries again", floating.active())

# -89: ☰ took no tap upright. Whose a tap on each bar is, once the views are at rest


def rest(times=5):
    for _ in range(times):
        due = [what for ms, what in later if ms == floating.SETTLE_MS]
        later.clear()
        [what() for what in due]


later.clear()
floatcheck.got_through()
win, n = start()
floating.sync()
rest()
check("taps reach the bars: nothing changes", floating.active() and floating._s.reached and not floating._s.missed)
later.clear()
win, n = start()
n.over = lambda x, y: "UIOther" if y < 60 else ""
floating.sync()
rest(1)
check("something over the top bar: the bars in front again first", floating.active() and floating._s.missed == 1, floating._s.missed)
rest()
check("... still there: the pages back between the bars, and why", not floating.active() and "top bar goes to UIOther" in floating._s.broken
      and win.toolbarWeb._page._web.webview.parent is win.toolbarWeb.host, floating._s.broken)
later.clear()
win, n = start()
n.over = lambda x, y: "nothing"
floating.sync()
rest()
check("a window that takes no taps at all says nothing about the bars", floating.active() and not floating._s.missed)
check("the bars' views stay out of iOS's area round the clock", not hasattr(floating, "closer"))

# -104 (a log of -101): what lies over everything, and a look taken while another window is up, say nothing about the bars
later.clear()
floatcheck.got_through()
win, n = start()
n.over = lambda x, y: "UIView in UIView"
floating.sync()
rest()
check("a view over the page and the bars alike: nothing changes", floating.active() and not floating._s.missed, floating._s.broken)
later.clear()
floatcheck.got_through()
win, n = start()
n.over = lambda x, y: "UIView" if y < 60 else ""
box = QWidget()
box.show()
floating.sync()
rest(1)
check("the sync box is up: no look at the taps yet", floating.active() and not floating._s.missed and floating._s.waits > 0,
      (floating._s.missed, floating._s.waits))
box.hide()
again = [what for ms, what in later if ms == floatcheck.WAIT_MS]
later.clear()
[what() for what in again]
rest()
check("... once it is gone the look counts", not floating.active() and "UIView" in floating._s.broken, floating._s.broken)

# a view WebKit has in the bar's page (plain UIViews among them) is the bar's page


class Obj:
    def __init__(self, name, parent=None):
        self.objc_class, self.up = types.SimpleNamespace(name=name), parent


bar_web = Obj("WKWebView", Obj("QUIView"))
native = object.__new__(floatviews.Native)
native.Point, native.same, native.prop = lambda x, y: (x, y), lambda a, b: a is b, lambda o, _name: o.up
for hit, want in ((Obj("UIView", Obj("WKContentView", bar_web)), True), (Obj("UIView", Obj("QUIView")), False)):
    got = native.touched(types.SimpleNamespace(hitTest_withEvent_=lambda _p, _e, _hit=hit: _hit), bar_web, 1, 1)
    check(f"a tap that goes to a plain view {'in the bar' if want else 'over it'}: {want}", got[0] is want, got)

# -105 (the phone, -88 and -104: ☰ is dead on the main screen upright while pages pass behind any bar): there, as with the switch off
floatcheck.got_through()
later.clear()
win, n = start(clock=59)
win.state = "deckBrowser"
floating.sync()
page, top, bottom = (w._page._web.webview for w in (win.web, win.toolbarWeb, win.bottomWeb))


def untouched():
    return (not floating.active() and not floating.top_home() and page.parent is win.web.host and top.parent is win.toolbarWeb.host
            and bottom.parent is win.bottomWeb.host and n.insets is None and page.frame[3] == win.web.height())


for w in (win.web, win.toolbarWeb, win.bottomWeb):
    w._page._web.webview.frame = (0, 0, w.width(), w.height())  # (as Kioku made them)
check("a start on the main screen under the clock: nothing is moved, no try is noted", untouched() and not n.calls
      and not os.path.exists(MARK), n.calls)
win.state = "review"
floating._state_changed("review", "deckBrowser")
check("a review: cards behind both bars, up to the phone's top", floating.active() and top.parent is bottom.parent is win.nview
      and n.insets == (119.0, 90.0) and page.frame == (0, -119, 393, 852) and floating._s.clock == (win.nview, 0.0, 393.0, 59), (n.insets, page.frame, floating._s.clock))
for state in ("overview", "deckBrowser"):
    win.state = "review"
    floating._state_changed("review", state)
    was = floating.active()
    win.state = state
    floating._state_changed(state, "review")
    check(f"back to the {state}: every page in its own view", was and untouched() and "'kc-float',false" in win.toolbarWeb.js[-1]
          and not barpages.classes()["kc-float"], (was, win.toolbarWeb.js[-1:]))
    check("... painted, and no try left on file", win.toolbarWeb._page._web.colour[3] == 1.0 and not os.path.exists(MARK))
win.toolbarWeb._page._web.attach(win.toolbarWeb.host)
floating.soon()
floating.refresh()
check("... and it stays so", untouched())
floating._safe_top = lambda: 0.0
win.centralWidget().layout().setContentsMargins(0, 0, 0, 0)
env.settle()
floating.sync()
check("turned on its side: decks behind both bars", floating.active() and top.parent is win.nview and n.insets == (60.0, 90.0)
      and win.toolbarWeb._page._web.colour[3] == 0.0 and "'kc-float',true" in win.toolbarWeb.js[-1])
floating._safe_top = lambda: 59.0
win.centralWidget().layout().setContentsMargins(0, 59, 0, 0)
env.settle()
floating.sync()
check("... and upright again: each in its own view", untouched() and win.toolbarWeb._page._web.colour[3] == 1.0)
win.state = "review"
floating._state_changed("review", "deckBrowser")
later.clear()
n.over = lambda x, y: "UIOther" if y < 119 else ""
floating._s.key, floating._s.settling = None, False
floating.sync()
rest()
check("a review where no tap reaches the top bar: that one back in its own view, the answer bar as it was", floating.active()
      and floating.top_home() and top.parent is win.toolbarWeb.host and bottom.parent is win.nview and not floating._s.broken, floating._s)
floating.stop()
check("off: everything home", page.parent is win.web.host and bottom.parent is win.bottomWeb.host and n.insets is None)
floating._safe_top = real_safe_top
floatcheck.got_through()
floating.later = floatcheck.later = real_later
safestart.documents_dir = safestart.documents_dir = real_documents
vars(floating._s).update({"native": None, "on": False, "broken": "", "good": False, "noted": False})

# --- the answer bar's height ------------------------------------------------------------------------------------
fits = []


class Bar(QWidget):
    hidden = False

    def adjustHeightToFit(self):  # noqa: N802
        fits.append(1)


bar = Bar()
bar.setFixedHeight(80)
bar.resize(393, 80)
win.bottomWeb, win.state = bar, "review"
barheight._said("100:462.4", None)
low = bar.height()
check("the page says its height: the view takes it", 60 < low < 105, low)
barmeasure._measure_once(bar)
bar.setFixedHeight(low + 34)  # (measured with the home indicator's inset, up to -87: the capsule sat high)
bar.adjustHeightToFit()
check("Anki asks for a new measurement: the known height again, no measuring", bar.height() == low and not fits, (bar.height(), fits))
barmeasure._page += 1
bar.adjustHeightToFit()
check("a new page: measured", fits == [1])
win.state = "deckBrowser"
barheight._said("200:462.4", None)
check("outside a review: not the kit's", bar.height() == low)
check("a message of another kind goes on", pages._hear((False, None), "ans", None) == (False, None))
css = assets.load("review/bottombar.css")
check("the space under the capsule doesn't count the home indicator's inset", "--kc-padv: max(3px, var(--kc-pad))" in css)
aqt.mw = mw
win.hide()

# --- a look for each bar style -------------------------------------------------------------------------------------
store = {k: v for k, v in zip(styles.RT_KEPT, ("bottom-center", "bottom-center", 50, 50, 0, 0, 12, 100, True))}
saved = []
rt = types.SimpleNamespace(config=types.SimpleNamespace(get=lambda: dict(store), save=lambda c: store.update(c)),
                           addon=types.SimpleNamespace(on_settings_saved=saved.append))
real_addon, rtbox.addon = rtbox.addon, lambda: rt
fresh(button_shape="square", bar_tint="purple")
kit.config.save(styles.switch("classic"))
s = kit.config.settings()
check("Classic for the first time: starts with the look in use", s["bar_style"] == "classic" and s["button_shape"] == "square")
kit.config.save({"button_shape": "round", "bar_tint": "slate", "counts_at": "right"})
store.update(bar_region="right-column", bar_font_size=15)
kit.config.save(styles.switch("capsule"))
s = kit.config.settings()
check("back to Capsule: its own look", (s["button_shape"], s["bar_tint"], s["counts_at"]) == ("square", "purple", D["counts_at"]),
      (s["button_shape"], s["bar_tint"], s["counts_at"]))
check("... with the Remaining Time box where it was", (store["bar_region"], store["bar_font_size"]) == ("bottom-center", 12)
      and saved and {"bar_region", "bar_font_size"} <= saved[-1], store)
kit.config.save(styles.switch("classic"))
s = kit.config.settings()
check("and Classic's again", (s["button_shape"], s["bar_tint"], s["counts_at"]) == ("round", "slate", "right")
      and store["bar_region"] == "right-column")
check("the same style: nothing to save", styles.switch("classic") == {})
kit.config.save({"style_looks": False})
check("switched off: only the style changes", styles.switch("capsule") == {"bar_style": "capsule"})
rtbox.addon = lambda: None
fresh()
check("without the add-on", styles.switch("classic")["bar_style"] == "classic" and "rt" not in styles.switch("classic")["looks"]["capsule"])
rtbox.addon = real_addon
fresh()

# --- the Remaining Time box ---------------------------------------------------------------------------------------------
check("one line on its own: no wider than the capsules", "max-width: calc(100vw - 2 * var(--kc-join-side))" in rtbox.css())
kit.config.save({"rt_join": False})
check("... and with joining off", "max-width: calc(100vw" in rtbox.css() and "data-kc-join" not in rtbox.css())
fresh()

# --- Settings ---------------------------------------------------------------------------------------------------------------
import kioku.windows as windows  # noqa: E402

prefs = env.preferences()
env.settle()
nav, tab = prefs.kioku_nav, prefs.kioku_phone
tab.go("Answer Bar")
env.settle()
row = tab.widgets["timebox_minutes"]
row._bump(1)
env.settle()
check("Timebox: a step sets Anki's own row and the collection", mw.col.conf["timeLim"] == row.value() * 60 > 0
      and prefs.form.timeLimit.value() == row.value(), (row.value(), mw.col.conf["timeLim"]))
prefs.form.timeLimit.setValue(25)
check("... and Anki's row sets it", row.value() == 25)
prefs.form.timeLimit.setValue(0)
mw.col.conf["timeLim"] = 0
check("the timer's and the counts' sizes are on Answer Bar", {"size_timer_size", "size_strip_counts_size"} <= set(tab.widgets))
page = nav.tabs.currentWidget()
tabpages.end_room(page, 0)


def room_end():
    from aqt.qt import QScrollArea

    area = page if isinstance(page, QScrollArea) else page.findChild(QScrollArea)
    return area.widget().layout().contentsMargins().bottom()


own = room_end()
tabpages.end_room(page, 34)
tabpages.end_room(page, 34)
check("a page leaves the home indicator's room at its end, once", room_end() == own + 34, (own, room_end()))
tabpages.end_room(page, 0)
check("... and none on its side", room_end() == own)
around = [by for what, by in patch.points() if what == "WindowManager._layout"]
check("the window layout is Kioku's, wrapped once by Settings", sum("prefswindow" in by for by in around) == 1, around)
prefs.close()

# --- ☰'s long lists ------------------------------------------------------------------------------------------------------------
source = paths.kit_source("topbar")
check("Change Notes isn't in ☰", "Change Notes" not in source.split("def show_menus")[1], "")


# --- the pages -------------------------------------------------------------------------------------------------------------------
async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        s = scr84.Screens(False, {})
        ctx, pg = await scr84.open_frame(browser, s.frame(s.top("review"), s.card(), s.answer_bar(), 120), 1)
        f, b = scr84.frame_of(pg, "page"), scr84.frame_of(pg, "bottom")
        link = '<a class="ankihub-view-note" id="ah" href="https://app.ankihub.net/decks/notes/1">View Note on AnkiHub</a><a id="other" href="https://example.com">x</a>'
        await f.evaluate(f"_showQuestion({json.dumps(scr84.QUESTION + link)}, '', 'card card1 mobile', 'question:1:1')")
        await pg.wait_for_timeout(150)
        seen = "(id => { const e = document.getElementById(id); return e ? getComputedStyle(e).display : 'none'; })"
        got = [await f.evaluate(seen, x) for x in ("ah", "other")]
        check("AnkiHub's button is out of the page, other links are not", got[0] == "none" != got[1], got)
        await f.evaluate("document.getElementById('kc-ankihub-link').textContent = ''")
        check("... and back with the switch", await f.evaluate(seen, "ah") != "none")

        async def said():
            return [m for w, m in await pg.evaluate("window.__sent") if str(m).startswith("kcansh:")]

        await b.evaluate(f"showQuestion({json.dumps(scr84.pages45.QUESTION)}, 60)")
        await pg.wait_for_timeout(200)
        first = await said()
        tall = await b.evaluate("document.documentElement.offsetHeight")
        check("the bar says its height", first and first[-1].split(":")[1] == str(tall), (first, tall))
        await pg.wait_for_timeout(400)
        check("... once while nothing changes", len(await said()) == len(first), await said())
        await b.evaluate("document.documentElement.style.setProperty('--kc-pad', '27px')")
        await pg.wait_for_timeout(200)
        now = await b.evaluate("document.documentElement.offsetHeight")
        check("... and again when it does", now > tall and (await said())[-1].split(":")[1] == str(now), (now, await said()))
        await ctx.close()
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
