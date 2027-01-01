"""-97: what isn't done again when nothing changed. Anki's profile is written only when it differs from what is
stored and no page is dimmed behind Anki's progress window (battery), the top bar's page is told Sync's colour and
spinner only when they changed, and one look is made for several asked together (newbars), a page takes a theme as
one script, once (slate, corners, tone), an Undo outside a review and a review's end say nothing to pages that are
going (undotoast, topbar), and the bars have their heights as the phone is turned (landscape, barheight.py).
Each with the master switch off: as Anki does it.
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the answer bar's page.

    python3 t97_h.py
"""
import asyncio
import json
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import screens84 as scr  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.main  # noqa: E402
import aqt.toolbar  # noqa: E402
import aqt.webview  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import compat, pagescale, uikit
from kioku.custom.bars import barpages, barstyle, deckbar, pagecolour, tabbar, tone, toplinks
from kioku.custom.decks import deckskin
from kioku.custom.input import landscape
from kioku.custom.review import barheight, bottombar, cardedge, undotoast
from kioku.custom.system import speed
from kioku.custom.system import barmeasure

mw, real_mw = env.mw, aqt.mw
MINE = ("battery", "barpages", "strip", "deckbar", "topbar", "top bar's links", "undo outside", "leaving a review", "landscape", "pagecolour", "tone")
check("everything goes onto Anki's classes", not [p for p in compat.problems if any(m in p for m in MINE)], compat.problems)


class off:
    """The master switch off for a moment."""

    def __enter__(self):
        kit.config.save({"enabled": False})

    def __exit__(self, *_exc):
        kit.config.save({"enabled": True})


class Signal:
    def __init__(self):
        self.to = []

    def connect(self, fn):
        self.to.append(fn)

    def emit(self, *args):
        for fn in list(self.to):
            fn(*args)


def view(cls=object, **more):
    """One of Anki's web views, without Qt behind it: Anki's methods and the kit's, scripts kept."""

    class View(cls):
        def __init__(self):
            self.js, self.colours, self.asked, self.heights = [], [], [], []
            self.loadStarted, self.loadFinished = Signal(), Signal()
            self._domDone, self.mw, self.tall, self.wide = True, aqt.mw, 80, 393
            self.hidden = False  # (sip has no answer for a missing name here)
            self.__dict__.update(more)

        def eval(self, js):
            self.js.append(js)

        def page(self):
            return types.SimpleNamespace(setBackgroundColor=lambda c: self.colours.append(c.name()))

        def height(self):
            return self.tall

        def width(self):
            return self.wide

        def maximumHeight(self):  # noqa: N802
            return self.tall

        def setFixedHeight(self, h):  # noqa: N802
            self.heights.append(h)
            self.tall = h

        def setStyleSheet(self, _css):  # noqa: N802
            pass

        def update(self):
            pass

    return View()


# --- the profile ------------------------------------------------------------------------------------------
# (Kioku saves it four times as the app goes and comes back. Up to -129 the kit compared first: SQLite does that itself)
pm = mw.pm


def saved(times=1):
    """How often the profile's file was written to meanwhile: SQLite's own count, in its first page."""
    def count():
        with open(os.path.join(pm.base, "prefs21.db"), "rb") as f:
            return int.from_bytes(f.read(28)[24:], "big")

    before = count()
    for _ in range(times):
        pm.save()
    return count() - before


pm.profile["kcLong"] = "x" * 20000  # (over several of its pages)
pm.save()
check("the profile, nothing changed: leaving and coming back write nothing", saved(4) == 0)
pm.profile["kcTest"] = "a"
check("... something changed: written, once", saved(4) == 1)

# --- a page behind Anki's progress window -----------------------------------------------------------------
from aqt.progress import ProgressDialog  # noqa: E402
from aqt.qt import QWidget  # noqa: E402


def dimmed(win=None):
    """Whether Anki's "something changed behind another window" dims the page now."""
    main.progress, main.web = types.SimpleNamespace(_win=win), view()
    aqt.main.AnkiQt.fade_out_webview(main)
    return len(main.web.js) == 1 and "opacity" in main.web.js[0]


main, browse = QWidget(), QWidget()
waiting, other = ProgressDialog(main), ProgressDialog(browse)
check("another window in front: the page is dimmed", dimmed())
check("a progress window made but not shown yet: dimmed", dimmed(waiting))
waiting.show()
other.show()
check("behind Anki's progress window, which closes by itself: not dimmed", not dimmed(waiting))
check("a progress window over Browse: the page behind both is dimmed", dimmed(other))
check("something else in its place: dimmed", dimmed(types.SimpleNamespace(isVisible=lambda: 1 / 0)))
with off():
    check("the master switch off: dimmed", dimmed(waiting))
waiting.isVisible = lambda: 1 / 0
check("a look at the window that fails: dimmed, as Anki does", dimmed(waiting))
del waiting.isVisible
for w in (waiting, other, main, browse):
    w.hide()

# --- Sync in the top bar ----------------------------------------------------------------------------------
from aqt.toolbar import Toolbar  # noqa: E402

Status = types.SimpleNamespace
top, main, bottom = view(), view(), view()
mw.toolbarWeb, mw.web, mw.bottomWeb, mw.state = top, main, bottom, "review"
bar = Toolbar.__new__(Toolbar)
bar.mw, bar.web, bar.link_handlers = mw, top, {}
mw.toolbar = bar
vars(toplinks._s).update(waits=0, spins=False, page_waits=None, page_spins=None, watched=False, looking=False)
bar.set_sync_status(Status(required=1))
bar.set_sync_status(Status(required=1))
check("no word of a page loaded: Sync's colour each time, as Anki", len(top.js) == 2, top.js)
toplinks._watch_page()
top.js.clear()
for required in (1, 1, 1, 2, 2, 0, 0):
    bar.set_sync_status(Status(required=required))
check("Sync's colour: told when it changes", top.js == ["updateSyncColor(2)", "updateSyncColor(0)"], top.js)
top.js.clear()
for active in (True, True, False, False):
    bar.set_sync_active(active)
check("... and the spinner, each time after the link is told to hold still (synclink.js)", len(top.js) == 4 and "kcSyncTurns(true)" in top.js[0]
      and ".add(" in top.js[1] and "kcSyncTurns(false)" in top.js[2] and ".remove(" in top.js[3], top.js)
bar.set_sync_status(Status(required=1))
bar.set_sync_active(True)
top.js.clear()
top.loadFinished.emit(True)
check("a new page is told both at once (Anki's: neither until something changed)",
      sorted("Color" in js for js in top.js) == [False, False, True] and "updateSyncColor(1)" in top.js, top.js)
bar.set_sync_active(False)
bar.set_sync_status(Status(required=0))
top.js.clear()
top.loadFinished.emit(True)
check("... and nothing when there is nothing to show", top.js == [], top.js)
looks, real_look = [], aqt.toolbar.get_sync_status
aqt.toolbar.get_sync_status = lambda _mw, cb: looks.append(cb)
for _ in range(3):
    bar.update_sync_status()
check("a look isn't made in the middle of what asks for it", looks == [])
env.settle()
check("three looks asked together: one", len(looks) == 1, looks)
bar.update_sync_status()
env.settle()
check("... and the next is a new one", len(looks) == 2, looks)
col, mw.col = mw.col, None
bar.update_sync_status()
env.settle()
mw.col = col
check("the collection closed meanwhile: none", len(looks) == 2, looks)
top.js.clear()
with off():
    for _ in range(2):
        bar.update_sync_status()
        bar.set_sync_status(Status(required=0))
        bar.set_sync_active(False)
check("all off: every look, every script, at once", len(looks) == 4 and len(top.js) == 4, (len(looks), top.js))
aqt.toolbar.get_sync_status = real_look

# --- a theme, once ----------------------------------------------------------------------------------------
from aqt.toolbar import BottomWebView, TopWebView  # noqa: E402
from aqt.webview import AnkiWebView  # noqa: E402

page = view(AnkiWebView)
night = theme_manager.night_mode


def turn(*webs, dark=None):
    if dark is not None:
        theme_manager.night_mode = dark
    for web in webs:
        web.js.clear()
        web.on_theme_did_change()


turn(page, dark=True)
check("a page takes the theme with one script", len(page.js) == 1 and '"dark"' in page.js[0] and "night-mode" in page.js[0], page.js)
turn(page)
check("told again by the second pass: nothing", page.js == [], page.js)
page.loadStarted.emit()
turn(page)
check("a new page since: told", len(page.js) == 1, page.js)
turn(page, dark=False)
check("back to light: told", len(page.js) == 1 and '"light"' in page.js[0], page.js)
page._domDone = False
turn(page)
check("a page still on its way: told", len(page.js) == 1, page.js)
page._domDone = True
with off():
    turn(page)
    first = list(page.js)
    turn(page)
check("all off: Anki's script each time", len(first) == len(page.js) == 1, (first, page.js))

mw.state = "review"
tops = view(TopWebView)
mw.toolbarWeb = tops
turn(tops, dark=True)
one = tops.js[0] if tops.js else ""
check("the top bar's three are one: Anki's two and the bar's colours",
      len(tops.js) == 1 and "bsTheme" in one and 'removeProperty("background")' in one and "--kc-" in one, tops.js)
turn(tops)
check("... once", tops.js == [], tops.js)
colour = pagecolour.page.colour
pagecolour.page.colour = "rgb(1, 2, 3)"
turn(tops)
check("... unless the bar's own colours have changed", len(tops.js) == 1 and "rgb(1, 2, 3)" in tops.js[0], tops.js)
pagecolour.page.colour = colour
bars_ = view(BottomWebView)
mw.bottomWeb = bars_
held, deckbar.held_closed = deckbar.held_closed, lambda web: web is mw.bottomWeb
bars_.colours.clear()
turn(bars_, dark=False)
check("the closed answer bar: its view has the colour for the next page, its page no script",
      bars_.js == [] and len(bars_.colours) >= 1, (bars_.js, bars_.colours))
deckbar.held_closed = held
turn(bars_)
check("... open: its page too", len(bars_.js) == 1, bars_.js)

# the top bar's size
sizes = []
main.asked_js = []
main.evalWithCallback = lambda js, cb: main.asked_js.append(js)
AnkiWebView.resizeEvent, had_resize = lambda self, _e: sizes.append(1), AnkiWebView.__dict__.get("resizeEvent")
mw.web = main
capsule, slate_on = barstyle.capsule, barstyle.coloured
barstyle.capsule, barstyle.coloured = lambda: True, lambda: False
TopWebView.resizeEvent(tops, None)
check("a capsule resized: the card's page isn't asked", sizes == [1] and main.asked_js == [], (sizes, main.asked_js))
barstyle.capsule = lambda: False
TopWebView.resizeEvent(tops, None)
check("... Anki's own bar with the card's background: it is", len(sizes) == 2 and len(main.asked_js) == 1, (sizes, main.asked_js))
barstyle.capsule, barstyle.coloured = capsule, slate_on
if had_resize is not None:
    AnkiWebView.resizeEvent = had_resize
else:
    del AnkiWebView.resizeEvent

# the page's colour around the bars
mw.state, mw.toolbarWeb, mw.bottomWeb, mw.web = "deckBrowser", top, bottom, main
barstyle.capsule = lambda: True
answers, asked = [], []
main.evalWithCallback = lambda js, cb: (asked.append(js), cb(answers[0]))
shots = []
mw.progress.single_shot = lambda ms, fn, *_a: shots.append(fn)


def look(state="deckBrowser", says="rgb(9, 9, 9)", seen="rgb(9, 9, 9)"):
    """The look at the page a moment after a screen or theme change: how often it was asked."""
    mw.state = state
    answers[:] = [says]
    pagecolour.page.colour = pagecolour.page.told = seen
    asked.clear()
    pagecolour.refresh()
    for fn in shots:
        fn()
    shots.clear()
    return len(asked)


pagecolour.page.right.clear()
check("the page's colour: asked the first time", look() == 1)
check("... not again on the same screen, in the same theme and colour", look() == 0)
check("... another screen: asked", look("overview") == 1 and look("overview") == 0)
theme_manager.night_mode = True
check("... another theme: asked", look() == 1 and look() == 0)
theme_manager.night_mode = False
got = look(says="rgb(7, 7, 7)", seen="rgb(8, 8, 8)")
check("... another colour: asked, and the bars get what it says", got == 1 and pagecolour.page.colour == "rgb(7, 7, 7)", pagecolour.page)
check("a wrong guess is never taken for right", look(says="rgb(7, 7, 7)", seen="rgb(8, 8, 8)") == 1)
real_card = cardedge.active
cardedge.active = lambda: True
check("a card says its colour itself: not asked", look("review", seen="rgb(6, 6, 6)", says="rgb(6, 6, 6)") == 0)
cardedge.active = lambda: False
check("... with that off: asked", look("review", seen="rgb(6, 6, 6)", says="rgb(6, 6, 6)") == 1)
cardedge.active = real_card
with off():
    barstyle.capsule = capsule
    check("all off: Anki's own bars, which have no colour of the page's to ask for", look("overview", says="rgb(5, 5, 5)") == 0)
    barstyle.capsule = lambda: True
mw.state = "overview"
pagecolour.page.colour = ""
context = type("Overview", (), {})()
pagecolour._page_content(types.SimpleNamespace(head="", body=""), context)
check("a deck's page: the bar has its colour as it comes", pagecolour.page.colour == deckskin.page_colour(), pagecolour.page)
top.js.clear()
bottom.js.clear()
mw.state = "deckBrowser"
pagecolour.set_page("rgb(20, 30, 40)")
check("a colour for the bars: not for one that is closed", len(top.js) == 1 and bottom.js == [], (top.js, bottom.js))
deck_colour, deckskin.page_colour = deckskin.page_colour, lambda: "rgb(40, 50, 60)"
top.js.clear()
pagecolour.theme_turned()
check("the accent or the pages' tint changed in Settings: the bar is told", len(top.js) == 1 and "40, 50, 60" in top.js[0], top.js)
deckskin.page_colour = lambda: "rgb(4, 5, 6)"
top.js.clear()
pagecolour.turning()
check("a change of theme: it comes with the bar's own script for it", top.js == [] and "rgb(4, 5, 6)" in barpages.look_js(True), top.js)
deckskin.page_colour = lambda: "rgb(5, 6, 7)"
pagecolour.theme_turned()
check("... and settings tell it again after that", len(top.js) == 1 and "rgb(5, 6, 7)" in top.js[0], top.js)
deckskin.page_colour = deck_colour
barstyle.capsule = capsule

# the shade over the pages
pushed = []
real_current, real_active = tone.current, tone.active
mw.web = main
main.js.clear()
top.js.clear()
bottom.js.clear()
tone._s["shown"] = None
tone.active, tone.current = lambda: True, lambda *_a, **_k: None
tone.push()
check("no shade before or after a theme change: no script", main.js == top.js == bottom.js == [], (main.js, top.js))
tone._s.update(own=False, waiting=False)
real_level, tone.level = tone.level, lambda: -1
tone._theme_changed()
check("... nor when Dark Mode is turned by hand", main.js == top.js == bottom.js == [], (main.js, top.js))
tone.level = real_level
tone._s["shown"] = "x"
tone.push()
check("a shade that goes: the pages are told", bool(main.js), main.js)
tone._s["shown"] = None
tone.current = lambda *_a, **_k: (1, 2, 3, .5)
tone._page_content(types.SimpleNamespace(head="", body=""), None)
check("a page made with another shade than the rest have: the next push tells them all", tone._s["shown"] == "?", tone._s)
tone._s["shown"] = None
tone.active, tone.current = real_active, real_current

# the card's colour behind the page
main.js.clear()
cardedge._s["set"] = "rgb(1, 2, 3)"
cardedge._state_changed("deckBrowser", "review")
check("a review left: the card's page, which goes, isn't told to forget its colour", main.js == [] and cardedge._s["set"] is None, main.js)
cardedge._s["set"] = "rgb(1, 2, 3)"
cardedge._state_changed("profileManager", "review")
check("... where it stays: told", len(main.js) == 1 and "kcCardBg" in main.js[0], main.js)

# --- Undo outside a review --------------------------------------------------------------------------------
rev = Reviewer.__new__(Reviewer)
card_page, answer_page = view(), view()
rev.mw, rev.web, rev.bottom = mw, card_page, types.SimpleNamespace(web=answer_page)
rev._clear_auto_advance_timers = lambda: None
nothing = types.SimpleNamespace(study_queues=False)


def undo(state, after=None):
    card_page.js.clear()
    answer_page.js.clear()
    mw.state = state
    rev.begin_undo()
    pending = rev._undo_operation_pending
    mw.state = after or state
    rev.finish_undo(nothing)
    return len(card_page.js), len(answer_page.js), pending, rev._undo_operation_pending, rev._review_actions_blocked


check("Undo on the deck list: no script for the card's pages, Anki's own state as ever",
      undo("deckBrowser") == (0, 0, True, False, False), undo("deckBrowser"))
check("... on a deck's page too", undo("overview")[:2] == (0, 0))
check("... in a review: taps held, then let go", undo("review") == (2, 2, True, False, False), undo("review"))
check("... a review begun meanwhile: let go there", undo("deckBrowser", "review")[:2] == (1, 1), undo("deckBrowser", "review"))
with off():
    check("all off: Anki's four scripts", undo("deckBrowser")[:2] == (2, 2))
check("nothing of it stays on the reviewer", "_set_qa_interaction_enabled" not in rev.__dict__)

# the Undo capsule put away
mw.state, mw.reviewer = "review", rev
card_page.js.clear()
undotoast._up = False
undotoast._hide()
check("no capsule shown: the page isn't told to put it away", card_page.js == [], card_page.js)
undotoast._answered(rev, types.SimpleNamespace(id=1), 3)
undotoast._hide()
undotoast._hide()
check("one shown: told once, however long ago it was", [("Hide" in js) for js in card_page.js] == [False, True], card_page.js)

# --- the end of a review ----------------------------------------------------------------------------------
over = view(TopWebView)
mw.state = "review"
mw.toolbarWeb, low = over, view(BottomWebView)
mw.bottomWeb = low
done = types.SimpleNamespace(
    reviewer=types.SimpleNamespace(auto_advance_enabled=True, ended=[]), toolbarWeb=view(), bottomWeb=view())
for name in ("elevate", "show"):
    setattr(done.toolbarWeb, name, lambda n=name: done.reviewer.ended.append(n))
done.bottomWeb.show = lambda: done.reviewer.ended.append("bar")


def cleanup():
    done.reviewer._set_qa_interaction_enabled(True)
    done.reviewer._set_bottom_transition_active(False)
    done.reviewer.ended.append("cleaned")


taps = []
done.reviewer.cleanup = cleanup
done.reviewer._set_qa_interaction_enabled = done.reviewer._set_bottom_transition_active = taps.append


def leave(to):
    taps.clear()
    done.reviewer.ended.clear()
    aqt.main.AnkiQt._reviewCleanup(done, to)
    return len(taps), done.reviewer.ended[:]


check("a review left for the deck list: all of Anki's clean-up, no word to pages that go",
      leave("deckBrowser") == (0, ["cleaned", "elevate", "show", "bar"]), leave("deckBrowser"))
check("... for anything else: as ever", leave("profileManager")[0] == 2, leave("profileManager"))
check("... another card: nothing", leave("review") == (0, []))
with off():
    check("... all off: as Anki", leave("deckBrowser")[0] == 2)
check("... and the reviewer's own steps are back", done.reviewer._set_qa_interaction_enabled.__self__ is taps)

over.hidden = False
aqt.toolbar.ToolbarWebView.show, real_show = lambda self: setattr(self, "hidden", False), aqt.toolbar.ToolbarWebView.__dict__.get("show")
aqt.toolbar.ToolbarWebView.hide, real_hide = lambda self: setattr(self, "hidden", True), aqt.toolbar.ToolbarWebView.__dict__.get("hide")
over.js.clear()
over.show()
check("the top bar wasn't hidden by Anki: its page isn't told to show", over.js == [], over.js)
over.hide()
over.show()
over.show()
check("... hidden by Anki's Hide Top Bar: told, once", [("add(" in js) for js in over.js] == [True, False], over.js)
with off():
    over.js.clear()
    over.show()
    check("... all off: each time", len(over.js) == 1)
for name, was in (("show", real_show), ("hide", real_hide)):
    if was is None:
        delattr(aqt.toolbar.ToolbarWebView, name)
    else:
        setattr(aqt.toolbar.ToolbarWebView, name, was)

asked_low = []
real_ask = AnkiWebView._queueAction
AnkiWebView._queueAction = lambda self, _name, js, _cb: asked_low.append(js)
deckbar.held_closed = lambda web: True
low.evalWithCallback(deckbar.ASK_HEIGHT, print)
check("the closed bar isn't asked its height: it is 0", asked_low == [] and low.tall == 0, (asked_low, low.tall))
low.evalWithCallback("1 + 1", print)
deckbar.held_closed = lambda web: False
low.evalWithCallback(deckbar.ASK_HEIGHT, print)
check("... anything else is, and an open one", asked_low == ["1 + 1", deckbar.ASK_HEIGHT], asked_low)
AnkiWebView._queueAction = real_ask
deckbar.held_closed = held

mw.state = "deckBrowser"
vars(tabbar._s).update(name="Heart", gone=True, told=None)
mw.toolbarWeb = view()
tabbar.active, real_nb = lambda: True, tabbar.active
tabbar._state_changed("deckBrowser", "review")
tabbar._name(tabbar._title("DeckBrowser"))
check("back on the deck list: the bar's name in one go", len(mw.toolbarWeb.js) == 1 and "Heart" not in mw.toolbarWeb.js[0], mw.toolbarWeb.js)
tabbar._s.gone = True
tabbar._state_changed("deckBrowser", "deckBrowser")
check("... the list drawn again over itself: its small title stays", tabbar._s.gone is True)
tabbar.active = real_nb

# --- the phone turned -------------------------------------------------------------------------------------
UP, SIDE = (393, 462.0), (852, 1002.0)  # the view, its page
ratio, pagescale.RATIO[0] = pagescale.RATIO[0], .85
barheight._seen.clear()
mw.state = "review"
mw.reviewer.state = "question"
low, high = view(), view()
mw.bottomWeb, mw.toolbarWeb = low, high
high._onHeight = high.setFixedHeight


def says(height, inner):
    barheight._said(f"{height}:{inner:g}", None)
    return low.tall


check("the answer bar's page says its height", says(102, UP[1]) == 87, low.tall)
landscape._was_landscape = False
real_way = uikit._landscape
uikit._landscape = lambda: True
real_gates, landscape.undelay_gates = landscape.undelay_gates, lambda: None
real_space, deckbar.push_bottom_space = deckbar.push_bottom_space, lambda: None
high.tall = 35
barheight.told(high, UP[1], 35)
low.heights.clear()
landscape._rotated(SIDE[0])
low.wide = high.wide = SIDE[0]
check("turned the first time: the bars stay until their pages say", low.heights == [] and high.tall == 35, low.heights)
check("... an answer for the width it had doesn't count (up to -96 the bar jumped to 177 px)", says(96, UP[1]) == 87, low.tall)
check("... the one for its own does", says(64, SIDE[1]) == 54, low.tall)
barheight.told(high, SIDE[1], 40)
high.tall = 40
uikit._landscape = lambda: False
landscape._rotated(UP[0])
check("back upright: both bars at once, before their pages are laid out", (low.tall, high.tall) == (87, 35), (low.tall, high.tall))
check("... and Anki's asking doesn't undo it", low._kc_fit_known == (barmeasure.bottom_page(), 87), low._kc_fit_known)
low.wide = high.wide = UP[0]
check("... what the page says then stands", says(73, SIDE[1]) == 87 and says(104, UP[1]) == 88, low.tall)
low.hidden = True
low.tall = 1
uikit._landscape = lambda: True
landscape._rotated(SIDE[0])
check("a bar folded away stays away", low.tall == 1 and high.tall == 40, (low.tall, high.tall))
low.hidden, low.tall = False, 87
uikit._landscape = lambda: False
with off():
    landscape._rotated(UP[0])
check("all off: nothing is set", high.tall == 40, high.tall)
fresh = view()
check("a view not laid out yet (Qt's 100 px): its first and its next answer both count",
      barheight.told(types.SimpleNamespace(width=lambda: 100), 462.0, 20) and bool(barheight.told(fresh, 393.0, 60)))
early = types.SimpleNamespace(width=lambda: 100)
barheight.told(early, 462.0, 22)
early.width = lambda: 393
check("... also for the same page width", barheight.told(early, 462.0, 87))
uikit._landscape, landscape.undelay_gates, deckbar.push_bottom_space = real_way, real_gates, real_space
pagescale.RATIO[0] = ratio
theme_manager.night_mode = night
aqt.mw = real_mw


# --- the answer bar's page --------------------------------------------------------------------------------
async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        s = scr.Screens(False, {})
        ctx = await browser.new_context(viewport={"width": 462, "height": 104})
        pg = await ctx.new_page()
        await pg.add_init_script("window.__sent = []; window.pycmd = m => { window.__sent.push(m); };")
        html = s.answer_bar()
        await pg.route("http://bar.test/", lambda r: r.fulfill(body=html, content_type="text/html"))
        await pg.goto("http://bar.test/")

        async def said():
            return [m for m in await pg.evaluate("window.__sent") if str(m).startswith("kcansh:")]

        await pg.evaluate(f"showQuestion({json.dumps(scr.pages45.QUESTION)}, 60)")
        await pg.wait_for_timeout(300)
        up = (await said())[-1]
        for name, size in (("on its side", (1002, 104)), ("upright again", (462, 104))):
            await pg.evaluate("window.__sent.length = 0")
            await pg.set_viewport_size({"width": size[0], "height": size[1]})
            await pg.wait_for_timeout(400)
            got, tall = await said(), await pg.evaluate("document.documentElement.offsetHeight")
            check(f"{name}: the page's word is its height once its parts are in place, from the first",
                  bool(got) and {m.split(":")[1] for m in got} == {str(tall)}, (got, tall))
        check("... and upright it is what it was", got[-1] == up, (got, up))
        ticks = """() => { const real = window.setInterval; window.__made = 0;
          window.setInterval = (...a) => { window.__made++; return real(...a); }; }"""
        await pg.evaluate(ticks)
        await pg.evaluate("kcRest(); document.dispatchEvent(new Event('visibilitychange'))")
        check("a review that is over: its clock doesn't start again with the app back in front",
              await pg.evaluate("window.__made") == 0, await pg.evaluate("window.__made"))
        await ctx.close()
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
