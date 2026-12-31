"""-135, the deck list. Anki's own two screens over a collection of made-up decks, their pages loaded one after the other in a
browser, as the phone does it: what the pages say goes to Python, what Python sends goes to the page.

- Back on the list (keepplace.py): it opens where it was, from its first frame on, with the deck just left in view; its row lights
  up once; the large title and the top bar say so too. A list that changed meanwhile, a folded deck, a page loaded anew, a start.
- Search Decks and Due Only beside the title (deckfind.py): what is found and in which order, how a search ends, what stays hidden
  as rows and counts come in later, and that a page costs no question of the collection for either.
- RWKV's counts, which come one by one after the list (counting, not_known): no deck comes back or goes for them that shouldn't, no number
  gives way to "…", and the place is kept while rows go over what is in view.
- The finished deck's page offers the next deck (nextdeck.py): which one, and that a tap or the controller goes on to its cards.

Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t135_list.py [OUT]      with OUT, pictures of the finished deck's page
"""
import asyncio
import json
import os
import re
import sys
import traceback
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import screens84 as scr  # noqa: E402
import pages45  # noqa: E402

import aqt  # noqa: E402
import aqt.deckbrowser  # noqa: E402
import aqt.main  # noqa: E402
import aqt.operations  # noqa: E402
import aqt.operations.deck  # noqa: E402
import aqt.overview  # noqa: E402
import aqt.rwkv_scheduler  # noqa: E402
import aqt.webview  # noqa: E402
import anki._backend_generated  # noqa: E402
from anki._backend import RustBackend  # noqa: E402
from aqt import gui_hooks  # noqa: E402

from kioku import custom, webscripts  # noqa: E402
from kioku.custom.bars import accent, pagemoves, tabbar  # noqa: E402
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import deckfacts, deckfind, deckmenu, deckscreen, inplace, keepplace, listscreen, nextdeck  # noqa: E402
from kioku.custom.decks import pagelook, sidebar, sidelist  # noqa: E402
from kioku.custom.decks.deckfacts import facts  # noqa: E402
from kioku.custom.system import lastdeck  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, *more):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *([] if ok else [str(m)[:600] for m in more]), flush=True)
    if not ok:
        FAILS.append(name)


# --- the engine: the fork's calls by name on the stock one (as t97.py) -------------------------------------------------
def table(path):
    out, name = {}, None
    for line in open(path):
        m = re.match(r"\s+def (\w+)_raw\(", line)
        name = m[1] if m else name
        m = re.search(r"_run_command\((\d+), (\d+)", line)
        if m and name:
            out[name] = (int(m[1]), int(m[2]))
    return out


FORK = table(anki._backend_generated.__file__)
STOCK = table(os.path.join(paths.REAL, "wheel", "anki", "_backend_generated.py"))
NAMES, ASKED = {v: k for k, v in FORK.items()}, []
run_command = RustBackend._run_command


def by_name(self, service, method, data):
    name = NAMES.get((service, method))
    ASKED.append(name)
    to = STOCK.get(name)
    return run_command(self, *to, data) if to else b""


class Web(aqt.webview.AnkiWebView):
    """The main web view: what it is sent, in turn."""

    title = "main webview"

    def __init__(self) -> None:  # noqa: D107 (no Qt widget)
        self.did, self._domDone, self._pendingActions = [], True, []

    bundledCSS, bundledScript, standard_css = pages45.Capture.bundledCSS, pages45.Capture.bundledScript, pages45.Capture.standard_css

    def _queueAction(self, name, *args):  # noqa: N802
        if name == "setHtml":
            aqt.webview.AnkiWebView._setHtml(self, *args)
            self.did.append(("load", args[0]))
        elif name == "eval":
            self.did.append(("eval", args[0]))

    def eval(self, js):  # noqa: A003
        self.did.append(("eval", js))

    def evalWithCallback(self, js, cb):  # noqa: N802
        self.did.append(("eval", js))
        if cb:
            cb(None)

    def load_sveltekit_page(self, path):
        inplace.forget()
        self._uses_dynamic_styling = True
        self.did.append(("congrats", path))
        gui_hooks.webview_did_inject_style_into_page(self)

    def __getattribute__(self, name):
        if name in ("show", "setFocus", "set_bridge_command", "set_open_links_externally", "adjustHeightToFit", "setFixedHeight"):
            return lambda *a, **k: None
        return super().__getattribute__(name)


class Bottom:
    """The bottom bar's web view, shut on these screens."""

    _kc_drawn = _kc_closed_bar = True

    def height(self) -> int:
        return 0

    def __getattr__(self, name):
        return lambda *a, **k: None


OPS, LATER, HOLD = [], [], [False]  # Anki's queries; what was put off; HOLD: the queries wait


def finish():
    HOLD[0] = False
    while OPS:
        op = OPS.pop(0)
        op._success(op._op(aqt.mw.col))


def run_op(self, *, initiator=None):
    out = self._op(aqt.mw.col)
    if self._success:
        self._success(out)


env = scr.Screens(False, {"ios_pages": True, "opening": True}).env
mw, col = env.mw, env.mw.col
RustBackend._run_command = by_name
aqt.webview.QWebEngineView.load = lambda self, url: None
aqt.operations.QueryOp.run_in_background = lambda self: OPS.append(self)
aqt.operations.CollectionOp.run_in_background = run_op
mw.web, mw.bottomWeb, mw.baseHTML = Web(), Bottom(), lambda: ""
mw.mediaServer = types.SimpleNamespace(set_page_html=lambda i, html, context: None)
mw.toolbar, mw.serverURL = types.SimpleNamespace(redraw=lambda: None), lambda: "http://127.0.0.1/"
mw.setStateShortcuts, mw.button = lambda *_a: None, aqt.main.AnkiQt.button.__get__(mw)
mw.reviewer = types.SimpleNamespace(run_deck_count_refresh=lambda fn: None, card=None, _v3=None)
mw._selectedDeck = aqt.main.AnkiQt._selectedDeck.__get__(mw)
mw.progress.single_shot = lambda ms, fn, *a: LATER.append(fn) if ms else fn()
mw.deckBrowser, mw.overview = aqt.deckbrowser.DeckBrowser(mw), aqt.overview.Overview(mw)
rwkv, SCOPES = aqt.rwkv_scheduler, []
rwkv.clear_deck_browser_rwkv_count_scores = lambda _mw: None
rwkv.deck_browser_rwkv_count_scope_ids = lambda _mw, _tree: tuple(SCOPES)
rwkv.prepare_current_deck_review_queue_scores = lambda _mw, reason="": True
rwkv.rwkv_state_cache_loading = lambda _mw: False
rwkv.request_rwkv_state_cache_recovery = lambda *_a, **_k: None
pagelook._phone = lambda: True
inplace.view.off, inplace.view.lost, inplace.view.no_heat, deckscreen._Screen.pending = set(), {}, 0, -1
facts.forget()
inplace.forget()

WILL = (deckfacts._state, listscreen._left, pagemoves._state_will_change, keepplace._state, deckfind._state, nextdeck._gone)
DID = (deckmenu._undim, tabbar._state_changed, lastdeck._state)


def move(state):
    """moveToState, as far as these screens go."""
    old = mw.state
    if old == "review" != state:
        deckfacts._review_left()
        mw.reviewer.card = mw.reviewer._v3 = None
    mw.state = state
    for fn in WILL:
        fn(state, old)
    if state == "review":
        mw.web.setHtml("<html><head></head><body>a card</body></html>")
    elif state == "deckBrowser":
        mw.deckBrowser.show()
    elif state == "overview":
        mw.overview.show()
    for fn in DID:
        fn(state, old)


mw.moveToState, mw.onOverview = move, lambda: move("overview")
mw.overview._linkHandler = lambda url: move("review") if url == "study" else None

PRESSED = []


def fake_pad():
    """Kioku's gamepad.py as far as the deck list goes around it; what a controller does."""
    import kioku

    class Actions:
        deck_id = None

        def run(self, action):
            PRESSED.append(action)

    pads = types.SimpleNamespace(actions=Actions())
    pad = types.ModuleType("kioku.gamepad")
    pad.Actions, pad._target_window, pad.instance = Actions, lambda: mw, lambda: pads
    sys.modules["kioku.gamepad"] = kioku.gamepad = pad
    nextdeck._patch_pad()
    return pads.actions


PAD = fake_pad()

# --- decks: forty courses, each with a folded or open part or two; what is due by their names -----------------------------------
IDS, DUE = {}, {}
BASIC = col.models.by_name("Basic")


def deck(name, cards=0, fold=False):
    did = IDS[name] = col.decks.id(name)
    d = col.decks.get(did)
    d["collapsed"] = d["browserCollapsed"] = fold
    col.decks.save(d)
    for i in range(cards):
        note = col.new_note(BASIC)
        note["Front"], note["Back"] = f"{name} {i}", "x"
        col.add_note(note, did)


SUBJECTS = ["Algebra", "Anatomy", "Botany", "Chemistry", "Drawing", "Ecology", "Français", "Geology", "History", "Italian"]
for k in range(40):
    course = f"{SUBJECTS[k % 10]} {k // 10 + 1}"
    deck(course, fold=k % 4 == 3)
    deck(f"{course}::Reading {k + 1}", cards=k % 3)
    deck(f"{course}::Practice", cards=2 if k == 13 else 0)
deck("Medicine", fold=False)
deck("Medicine::Cardiology", cards=3)
deck("Medicine::Renal")
deck("Medicine::Résumé of Cardiology", cards=1)
col.decks.set_current(IDS["Algebra 1"])


def setting(**values):
    mw.pm.meta[custom.config.KEY] = {**mw.pm.meta[custom.config.KEY], **values}


def saved(key):
    return mw.pm.meta[custom.config.KEY].get(key)


# --- the phone ----------------------------------------------------------------------------------------------------------
FRAMES = """window.__sent = []; window.__frames = [];
window.pycmd = window.bridgeCommand = function (m, cb) { window.__sent.push(m); window.__py(m).then(function (r) { if (cb) { cb(r); } }); return false; };
(function look() { var c = document.querySelector("body > center"), e = document.scrollingElement;
  if (c && window.__frames.length < 200) { window.__frames.push([Math.round(e.scrollTop), getComputedStyle(document.body).clipPath === "none" ? 1 : 0]); }
  requestAnimationFrame(look); })();"""
AT = """() => { const e = document.scrollingElement, rows = [...document.querySelectorAll("tr.deck")];
  const cur = document.querySelector("tr.deck.current"), r = cur && cur.getClientRects().length ? cur.getBoundingClientRect() : null;
  const tabs = document.getElementById("kc-tabs");
  return {y: Math.round(e.scrollTop), max: e.scrollHeight - e.clientHeight, cur: cur && cur.id, top: r && Math.round(r.top), foot: r && Math.round(r.bottom),
    lit: [...document.querySelectorAll(".kc-lit")].map(x => x.id), mini: document.documentElement.classList.contains("kc-mini"),
    waits: document.documentElement.classList.contains("kc-wait-place"), tabs: tabs && tabs.offsetHeight ? Math.round(tabs.getBoundingClientRect().top) : 0,
    wide: document.scrollingElement.scrollWidth - innerWidth, rows: rows.length, shown: rows.filter(x => x.offsetParent !== null).map(x => x.id)}; }"""


# (WebKit doesn't move a page that is scrolled when something over what is in view goes or comes; Chromium does)
AS_WEBKIT = "<style>* { overflow-anchor: none !important; }</style></head>"
IN_VIEW = """() => [...document.querySelectorAll("tr.deck")].map(r => [r.id, r.getBoundingClientRect()]).filter(([i, b]) => b.height && b.bottom > 0 && b.top < innerHeight)
  .map(([i, b]) => [i, Math.round(b.top), Math.round(b.bottom)])"""


class Phone:
    def __init__(self, ctx):
        self.ctx, self.at, self.n, self.html = ctx, len(mw.web.did), 0, ""

    async def on(self):
        self.pg = await self.ctx.new_page()
        self.errors = []
        self.pg.on("pageerror", lambda e: self.errors.append(str(e)))
        await self.pg.expose_function("__py", self.heard)
        await self.pg.add_init_script(FRAMES)

        async def serve(route):
            await route.fulfill(content_type="text/html; charset=utf-8", body=self.html)

        await self.ctx.route("http://kc.test/**", serve)
        return self

    def heard(self, message):
        """What the page says, to whom Anki would give it."""
        here = mw.deckBrowser if mw.state == "deckBrowser" else mw.overview
        handled, answer = pages._hear((False, None), message, here)
        if not handled and mw.state == "deckBrowser":
            here._linkHandler(message)
        if not HOLD[0]:
            finish()
        return answer

    async def follow(self, wait=60):
        """The page gets what Python sent since."""
        while self.at < len(mw.web.did):
            kind, what = mw.web.did[self.at]
            self.at += 1
            if kind == "eval":
                await self.pg.evaluate("js => { (0, eval)(js); }", what)
                continue
            self.n += 1
            self.html = scr._notch(webscripts.with_viewport(what)).replace("</head>", AS_WEBKIT, 1) if kind == "load" else FINISHED
            await self.pg.goto(f"http://kc.test/{'congrats' if kind == 'congrats' else f'p{self.n}'}")
            mw.web._domDone = True
        await self.pg.wait_for_timeout(wait)
        return await self.pg.evaluate(AT)

    async def to(self, state, wait=60):
        """Another screen, all of it drawn."""
        move(state)
        finish()
        return await self.follow(wait)

    async def scroll(self, y):
        await self.pg.evaluate("y => scrollTo(0, y)", y)
        await self.pg.wait_for_timeout(120)
        return await self.pg.evaluate(AT)

    async def tap(self, sel, wait=60):
        """A tap on what is in view, by its place: Playwright's own scrolls the page first, now and then. A link acts a moment after."""
        x, y = await self.pg.evaluate("s => { const b = document.querySelector(s).getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }", sel)
        if not 0 < y < 890:
            check(f"(a tap on {sel}, which is in view)", False, y)
        await self.pg.touchscreen.tap(x, y)
        await self.pg.wait_for_timeout(160)
        return await self.follow(wait)

    async def sent(self, start=""):
        return [m for m in await self.pg.evaluate("window.__sent") if m.startswith(start)]

    async def finger(self, kind, x=0, y=0):
        """One finger: "start", "move" or "end"."""
        if not hasattr(self, "cdp"):
            self.cdp = await self.ctx.new_cdp_session(self.pg)
        points = [] if kind == "end" else [{"x": x, "y": y}]
        await self.cdp.send("Input.dispatchTouchEvent", {"type": {"start": "touchStart", "move": "touchMove", "end": "touchEnd"}[kind], "touchPoints": points})


FINISHED = """<!doctype html><html><head><meta charset="utf-8"></head><body><div class="container"><div class="col"><div class="congrats">
<h1>Congratulations! You have finished this deck for now.</h1><p>If you wish to study outside of the regular schedule, you can use the
<a href="#">custom study</a> feature.</p></div></div></div></body></html>"""
NO_JUMP = "no frame shows the list anywhere else"


def no_jump(frames, y):
    seen = [f[0] for f in frames if f[1]]
    return bool(seen) and set(seen) == {y}


async def places(ph):
    pg = ph.pg
    # a deck far down, opened and left again
    st = await ph.to("deckBrowser", 200)
    check("(the list is far longer than the screen)", st["max"] > 1500 and st["y"] == 0, st)
    st = await ph.scroll(900)
    tenth = str(IDS["Botany 2"])
    title = await ph.sent("kcnb:title")
    check("(scrolled down: the page's name is in the top bar)", title == ["kcnb:title:1"] and tabbar._s.gone and tabbar._s.list_gone, title)
    top = await pg.evaluate("id => Math.round(document.getElementById(id).getBoundingClientRect().top)", tenth)
    st = await ph.tap(f"tr.deck[id='{tenth}'] a.deck")
    check("(a deck opened)", mw.state == "overview" and not st["cur"] and col.decks.get_current_id() == int(tenth), mw.state)
    HOLD[0] = True
    move("deckBrowser")
    check("back: the top bar keeps the list's name before its page is there", tabbar._s.gone)
    st = await ph.follow(150)
    frames = await pg.evaluate("window.__frames")
    check("... the list is where it was, the deck where it was on the screen", (st["y"], st["cur"], st["top"]) == (900, tenth, top), st, top)
    check("... " + NO_JUMP, no_jump(frames, 900), frames[:12])
    check("... and nothing is told of the title, nor is the tab bar small", await ph.sent("kcnb") == [] and tabbar._s.gone and not st["mini"],
          await ph.sent("kcnb"), st)
    check("... its row is lit for a moment", st["lit"] == [tenth], st)
    nudged = await pg.evaluate("""() => new Promise(function (done) { scrollBy(0, 5);
        setTimeout(function () { var m = document.documentElement.classList.contains("kc-mini"); scrollBy(0, -5); setTimeout(function () { done(m); }, 80); }, 80); })""")
    check("... and the first few points of a scroll from there don't make it small", nudged is False, nudged)
    check("(no controller: nothing is marked for one)", PAD.deck_id is None)
    way = await pg.evaluate("""() => [parseFloat(getComputedStyle(document.querySelector("body > center")).transformOrigin.split(" ")[1]),
      -document.querySelector("body > center").getBoundingClientRect().top, innerHeight]""")
    check("... the page settles around the middle of the screen, not of the list's start", abs(way[0] - (way[1] + way[2] * .38)) < 30, way)
    finish()
    st = await ph.follow(1500)
    check("Anki's own drawing after it: still there, no longer lit", st["y"] == 900 and st["lit"] == [] and inplace.view.missed.get(inplace.LIST, 0) == 0, st)
    st = await ph.scroll(860)
    st = await ph.scroll(820)
    check("scrolled on from there", st["y"] == 820 and not st["mini"], st)

    # any deck in view, opened and left again
    st = await ph.scroll(900)
    seen, moved, clear = await pg.evaluate(IN_VIEW), [], None
    for did, top, foot in seen:
        await ph.scroll(900)
        col.decks.set_current(int(did))
        await ph.to("overview", 0)
        st = await ph.to("deckBrowser", 40)
        if -25 < top and foot < 830 and st["y"] != 900:  # (half of it at least is clear of the screen's top and the tab bar)
            moved.append((did, top, foot, st["y"], st["top"]))
        if top < 870 < foot:
            clear = st["y"], st["top"], st["foot"], st["tabs"]
    check("any deck in view, opened and left: the list is where it was, also with a row at its edge", len(seen) > 15 and not moved, moved)
    check("... one behind the tab bar (come to by Next) is moved clear of it, and no further", clear and clear[2] < clear[3] and 900 < clear[0] < 1000, clear)
    await ph.scroll(820)

    # the page loaded anew while it is on the screen
    setting(pull_sync=False)
    n = len(mw.web.did)
    mw.deckBrowser.refresh()
    finish()
    check("(a setting: a new page)", [k for k, _d in mw.web.did[n:]] == ["load"] and tabbar._s.gone, tabbar._s)
    st = await ph.follow(150)
    check("a page made anew is there too, and lights nothing up", st["y"] == 820 and st["lit"] == [] and no_jump(await pg.evaluate("window.__frames"), 820), st)
    setting(pull_sync=True)

    # what is under the rows comes later: the end of the list
    under = "<div class='rh-container' style='height:420px'><div id='cal-heatmap'></div></div>"
    hook = lambda _b, content: setattr(content, "stats", content.stats + under)  # noqa: E731
    gui_hooks.deck_browser_will_render_content.append(hook)
    mw.deckBrowser.refresh()
    finish()
    st = await ph.follow(700)
    st = await ph.scroll(99999)
    low, last = st["max"], str(IDS["Medicine::Cardiology"])
    await ph.tap(f"tr.deck[id='{last}'] a.deck")
    facts.same = False  # (something was studied: what a script draws waits for Anki's own drawing)
    HOLD[0] = True
    move("deckBrowser")
    bare = "rh-container\" style" not in mw.web.did[-1][1] and "rh-container' style" not in mw.web.did[-1][1]
    st = await ph.follow(100)
    check("the list's end, with the calendar still to come: there all the same", bare and st["y"] == low, bare, st, low)
    finish()
    st = await ph.follow(900)
    check("... and once it is there, with no room left over", st["y"] == low == st["max"] and not await pg.evaluate("!!document.getElementById('kc-room')"), st, low)
    gui_hooks.deck_browser_will_render_content.remove(hook)

    # the list has changed meanwhile
    st = await ph.to("deckBrowser", 100)
    st = await ph.scroll(900)
    top = await pg.evaluate("id => Math.round(document.getElementById(id).getBoundingClientRect().top)", tenth)
    await ph.tap(f"tr.deck[id='{tenth}'] a.deck")
    PAD.deck_id = str(IDS["Medicine"])
    for name in ("Aardvarks", "Abacus", "Acoustics"):
        deck(name)
    deckfacts._anything()  # (a sync)
    st = await ph.to("deckBrowser", 150)
    check("three decks more over it: the deck is where it was on the screen", st["y"] == 1050 and st["top"] == top, st, top)
    check("... with a controller's mark, which Kioku brings into view, on it too", PAD.deck_id == tenth, PAD.deck_id)
    await ph.tap(f"tr.deck[id='{tenth}'] a.deck")
    col.decks.rename(col.decks.get(int(tenth)), "Zoology")
    deckfacts._anything()
    st = await ph.to("deckBrowser", 150)
    check("it is far away now: in view, clear of the bars", st["cur"] == tenth and st["top"] >= 8 and st["foot"] < st["tabs"] and st["y"] > 1500, st)
    col.decks.rename(col.decks.get(int(tenth)), "Botany 2")
    part = str(IDS["Botany 2::Practice"])
    parent = col.decks.get(int(tenth))
    deckfacts._anything()
    parent["collapsed"] = True
    col.decks.save(parent)
    col.decks.set_current(int(part))
    move("overview")
    finish()
    await ph.follow()
    st = await ph.to("deckBrowser", 150)
    box = await pg.evaluate("id => { const r = document.getElementById(id).getBoundingClientRect(); return [r.top, r.bottom]; }", tenth)
    check("a deck in a folded one: that one is in view and lit", st["cur"] is None and st["lit"] == [tenth] and box[0] >= 8 and box[1] < st["tabs"], st, box)
    PAD.deck_id = "1"
    await ph.to("overview")
    await ph.to("deckBrowser", 100)
    check("... and marked for a controller", PAD.deck_id == tenth, PAD.deck_id)
    parent["collapsed"] = False
    col.decks.save(parent)

    # Reduce Motion, and a list that wasn't scrolled
    await pg.emulate_media(reduced_motion="reduce")
    await ph.to("overview")
    st = await ph.to("deckBrowser", 100)
    check("Reduce Motion: the place, and no light", st["y"] > 0 and st["lit"] == [], st)
    await pg.emulate_media(reduced_motion="no-preference")
    await ph.scroll(0)
    await ph.tap(f"tr.deck[id='{IDS['Aardvarks']}'] a.deck")
    st = await ph.to("deckBrowser", 100)
    check("a list that was at its top is there again, with no light", (st["y"], st["lit"]) == (0, []) and not tabbar._s.gone, st)

    # to the top as ever
    await ph.scroll(700)
    setting(in_place=False)
    st = await ph.to("deckBrowser", 100)
    check("Decks asked for on the list itself: a page at its top", st["y"] == 0 and not tabbar._s.gone, st)
    await ph.scroll(700)
    mw.pm.name, was, mw.state = "Someone Else", mw.pm.name, "profileManager"
    col.decks.set_current(IDS["Italian 2"])
    st = await ph.to("deckBrowser", 100)
    check("another profile: at its top", st["y"] == 0, st)
    mw.pm.name = was
    setting(in_place=True)
    await ph.to("overview")
    await ph.to("deckBrowser", 100)
    await ph.scroll(700)
    other = await Phone(await pg.context.browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True)).on()
    keepplace._s.__init__()
    facts.forget()
    inplace.forget()
    col.decks.set_current(IDS["Italian 2"])
    mw.state = "startup"
    st = await other.to("deckBrowser", 100)
    check("Kioku started anew: at its top", st["y"] == 0 and st["lit"] == [], st)
    keepplace._s.__init__()
    facts.forget()
    inplace.forget()
    col.decks.set_current(IDS["Italian 2"])
    move("overview")
    fresh = await Phone(await pg.context.browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True)).on()
    move("deckBrowser")
    finish()
    st = await fresh.follow(150)
    check("... on a deck's page (Open Into the Last Deck): back from there it is in view", st["y"] > 500 and st["top"] >= 8 and st["foot"] < st["tabs"], st)
    for one in (other, fresh):
        check("no script fails in a page", not one.errors, one.errors)
        await one.ctx.close()
    ph.at = len(mw.web.did)


FOUND = """() => [...document.querySelectorAll("#kc-found a.kc-hit")].map(a => [a.querySelector("b").textContent, (a.querySelector("small") || {}).textContent || "",
  ...[...a.children].slice(1).map(s => s.textContent)])"""
SAYS = "() => [...document.querySelectorAll('#kc-found p')].map(e => e.textContent)"


async def finds(ph):
    pg = ph.pg
    keepplace._s.__init__()
    move("overview")
    st = await ph.to("deckBrowser", 200)
    folded = str(IDS["Chemistry 1::Reading 4"])
    ASKED.clear()
    mw.deckBrowser.refresh()
    finish()
    await ph.follow()
    check("the page is drawn with no word of the search", not await ph.sent("kcfind") and "Reading 4" not in mw.web.did[-1][1])
    check("(a folded deck has no row)", folded not in st["shown"])
    await ph.scroll(0)
    head = await pg.evaluate("""() => { const b = s => document.querySelector(s).getBoundingClientRect(), t = b("#kc-large"), d = b("#kc-due-only"), g = b("#kc-seek");
      return {line: [t, d, g].map(r => Math.round(r.top + r.height / 2)), gaps: [d.left - t.right, g.left - d.right], end: b("#kc-today").right - g.right,
        over: b("#kc-today").top - g.bottom, h: [d.height * .85, g.height * .85], field: document.getElementById("kc-find").getClientRects().length,
        hit: [-3, 43].map(x => document.elementFromPoint(g.left + x, g.top + 3).id)}; }""")
    check("Due Only and the glass stand beside the title, over the list's end, 44 points high; there is no field", max(head["line"]) - min(head["line"]) <= 4
          and min(head["gaps"]) >= 0 and head["end"] == 0 and head["over"] >= 0 and min(head["h"]) >= 44 and head["field"] == 0 and head["hit"] == ["kc-seek"] * 2, head)
    before = await pg.evaluate("document.querySelector('table.kc-decks').getBoundingClientRect().top")
    await ph.tap("#kc-seek", 350)
    st = await pg.evaluate("[document.querySelector('table.kc-decks').getBoundingClientRect().top, document.activeElement.tagName]")
    check("the glass tapped: the field is there with the cursor in it, and the list stays where it is", st == [before, "INPUT"], st, before)
    await ph.tap("#kc-cancel", 300)
    st = await pg.evaluate("[document.querySelector('table.kc-decks').getBoundingClientRect().top, document.activeElement.tagName, document.getElementById('kc-find').getClientRects().length]")
    check("... and Cancel takes it away again", st == [before, "BODY", 0], st, before)
    glass = await pg.evaluate("(() => { const r = document.getElementById('kc-seek').getBoundingClientRect(); return [r.left + 20, r.top + 26]; })()")
    for _ in range(2):
        await pg.touchscreen.tap(*glass)
        await pg.wait_for_timeout(90)
    await pg.wait_for_timeout(400)
    st = await pg.evaluate("[document.documentElement.classList.contains('kc-finding'), document.activeElement.tagName]")
    check("... a double tap on the glass opens it, though Cancel comes to stand there", st == [True, "INPUT"], st)
    for _ in range(2):
        await pg.touchscreen.tap(*glass)
        await pg.wait_for_timeout(90)
    await pg.wait_for_timeout(400)
    st = await pg.evaluate("[document.documentElement.classList.contains('kc-finding'), document.activeElement.tagName]")
    check("... and one on Cancel closes it", st[0] is False and st[1] != "INPUT", st)
    await pg.evaluate("window.__sent = []")
    await ph.scroll(30)
    ASKED.clear()
    n = len(mw.web.did)
    await ph.tap("#kc-seek", 350)
    view = await pg.evaluate("document.querySelector('meta[name=viewport]').content")
    check("tapped: the names come once, from the tree at hand", await ph.sent("kcfind") == ["kcfind:decks"] and not ASKED and len(mw.web.did) == n
          and deckfind.searching(), await ph.sent("kcfind"), ASKED)
    check("... the page may not be zoomed, which iOS does for small text", "maximum-scale=1" in view and "user-scalable=no" in view, view)
    look = """() => { const on = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
      return [on("#kc-large"), on("#kc-tabs"), on("#kc-due-only"), on("#kc-find"), on("#kc-today"), on("table.kc-decks"), on("#kc-found")]; }"""
    check("... the title and the links go, the list stays until something is typed", await pg.evaluate(look) == [False, False, False, True, True, True, False], await pg.evaluate(look))
    check("... which Python doesn't take for a list scrolled down", not tabbar._s.list_gone)
    await pg.keyboard.type("CARDIO")
    got = await pg.evaluate(FOUND)
    check("typed: names that start so first, with their parents and counts", got == [["Cardiology", "Medicine", "3", "0", "0"], ["Résumé of Cardiology", "Medicine", "1", "0", "0"]], got)
    heads = await pg.evaluate("""() => { const at = e => Math.round(e.getBoundingClientRect().right), spans = q => [...document.querySelectorAll(q)];
      return [spans(".kc-hits-names span").map(e => e.textContent), spans("table.kc-decks th").slice(0, 4).map(e => e.textContent.trim()),
        spans(".kc-hits-names span").slice(1).map(at), spans("a.kc-hit").map(a => [...a.children].slice(1).map(at))]; }""")
    check("... under the list's own column names, each over its numbers", heads[0] == heads[1] and all(heads[0]) and all(row == heads[2] for row in heads[3]), heads)
    check("... in the list's place, no wider than the screen", await pg.evaluate(look) == [False, False, False, True, False, False, True]
          and (await pg.evaluate(AT))["wide"] <= 0, await pg.evaluate(look))
    colours = await pg.evaluate("""() => { const c = e => getComputedStyle(e).color, a = document.querySelector("a.kc-hit").children, r = document.querySelector("tr.deck span.new-count");
      return [c(a[1]) === c(r), a[2].className]; }""")
    check("... the counts in the list's colours, zeros as there", colours == [True, "zero-count"], colours)

    async def typed(text):
        await pg.evaluate("t => { const i = document.querySelector('#kc-find input'); i.value = t; i.dispatchEvent(new Event('input')); }", text)
        return await pg.evaluate(FOUND)

    check("... words in any order, of the parents too, without their accents", [g[:2] for g in await typed("medic resume")] == [["Résumé of Cardiology", "Medicine"]]
          and [g[0] for g in await typed("1 francais reading")] == ["Reading 7", "Reading 17"], await typed("1 francais reading"))
    check("... a deck in a folded one", (await typed("reading 4"))[0][:2] == ["Reading 4", "Chemistry 1"], await typed("reading 4"))
    got = await typed("reading 4")
    check("... the name itself, then names that start so, then the others", [g[0] for g in got][:2] == ["Reading 4", "Reading 14"] or got[0][0] == "Reading 4"
          and got[1][0] == "Reading 40", [g[0] for g in got][:6])
    order = [g[0] for g in await typed("medicine")]
    check("... the others in the list's order", order == ["Medicine", "Cardiology", "Renal", "Résumé of Cardiology"], order)
    got = await typed("reading")
    more = await pg.evaluate(SAYS)
    names = [d.name for d in col.decks.all_names_and_ids()]
    rest = sum("reading" in n.lower() for n in names) - 40
    check("... forty at most, and how many more there are", len(got) == 40 and more == ([f"{rest} more decks"] if rest else []), len(got), more, rest)
    got = await typed("practice algebra 1") + await typed("a")
    more = await pg.evaluate(SAYS)
    check("... said in one line", len(more) == 1 and re.fullmatch(r"\d+ more decks", more[0]), more)
    await typed("xylophone")
    check("... nothing found: one line", await pg.evaluate(FOUND) == [] and await pg.evaluate(SAYS) == ["No Results"], await pg.evaluate(SAYS))
    said = await pg.evaluate("document.getElementById('kc-said').textContent")
    await pg.wait_for_timeout(800)
    heard = await pg.evaluate("(e => [e.textContent, e.getClientRects().length])(document.getElementById('kc-said'))")
    check("... VoiceOver hears it once the typing has paused, from a line that is in the page then", said != "No results" and heard == ["No results", 1], said, heard)

    # RWKV's counts
    SCOPES[:] = [IDS["Chemistry 1"], IDS["Medicine"]]
    mw.deckBrowser.refresh()
    finish()
    kinds = [k for k, _d in mw.web.did[ph.at:]]
    check("(the list changes under it in place)", "load" not in kinds, kinds, inplace.view)
    await ph.follow(250)
    got = await typed("reading 4")
    check("a count RWKV still works out is … there too", got[0][2:] == ["0", "0", "…"], got[:1])
    got = await typed("cardiology")
    check("... or the last number, where the list's row keeps it", got[0][4] == "0", got[:1])
    tree = mw.deckBrowser._render_data.tree
    col.decks.find_deck_in_tree(tree, IDS["Chemistry 1::Reading 4"]).review_count = 12
    await typed("reading 4")
    ASKED.clear()
    mw.deckBrowser._update_rwkv_deck_counts(IDS["Chemistry 1"], tree)
    await ph.follow(150)
    got = await pg.evaluate(FOUND)
    check("... and the new one as it comes, while the words stand there", got[0][2:] == ["0", "0", "12"] and "deck_tree" not in ASKED, got[:1], ASKED)
    SCOPES.clear()

    # how it ends
    await pg.tap("#kc-clear")
    value = await pg.evaluate("[document.querySelector('#kc-find input').value, document.activeElement.tagName]")
    check("✕ clears, and the keyboard stays", value == ["", "INPUT"] and (await pg.evaluate(look))[5], value)
    await typed("cardio")
    await ph.tap("#kc-cancel", 300)
    after = await pg.evaluate(AT)
    check("Cancel: the list where it was, the links back, nothing typed", after["y"] == 30 and await pg.evaluate(look) == [True, True, True, False, True, True, False]
          and await pg.evaluate("document.querySelector('#kc-find input').value") == "" and not deckfind.searching(), after, await pg.evaluate(look))
    await pg.wait_for_timeout(600)
    said = await pg.evaluate("document.getElementById('kc-said').textContent")
    check("... and VoiceOver is not told of it any more", said == "", said)

    async def begin(text="cardio"):
        await ph.scroll(0)
        await ph.tap("#kc-seek", 300)
        return await typed(text) if text else None

    async def over():
        return not await pg.evaluate("document.documentElement.classList.contains('kc-finding')")

    await begin()
    await pg.wait_for_timeout(700)
    await pg.evaluate("document.activeElement.blur()")
    await pg.wait_for_timeout(80)
    check("the keyboard's own Done ends it", await over())
    await begin()
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(500)
    check("Search on the keyboard lowers it, what was found stays", not await over() and await pg.evaluate("document.activeElement.tagName") == "BODY"
          and len(await pg.evaluate(FOUND)) == 2)
    await pg.focus("#kc-find input")
    await ph.finger("start", 200, 420)
    for y in (410, 395, 370, 340):
        await ph.finger("move", 200, y)
    await ph.finger("end")
    await pg.wait_for_timeout(500)
    check("... so does a finger that moves what was found", not await over() and await pg.evaluate("document.activeElement.tagName") == "BODY")
    await ph.finger("start", 200, 300)
    for y in range(310, 420, 10):
        await ph.finger("move", 200, y)
    pull = await pg.evaluate("(document.getElementById('kc-pull') || {style: {opacity: 0}}).style.opacity")
    await ph.finger("end")
    await pg.wait_for_timeout(80)
    check("pulled down it ends, and nothing is synced", await over() and float(pull or 0) == 0 and "kcsync" not in await ph.sent(), pull)
    await begin("")
    await pg.keyboard.press("Escape")
    check("Escape ends it", await over())
    await begin("")
    await ph.finger("start", 200, 700)
    for y in range(690, 400, -20):
        await ph.finger("move", 200, y)
        await pg.evaluate("y => scrollTo(0, y)", 690 - y)  # (a finger sent this way moves nothing by itself)
    await ph.finger("end")
    rows = "() => [...document.querySelectorAll('tr.deck')].slice(9, 12).map(r => Math.round(r.getBoundingClientRect().top))"
    await pg.wait_for_timeout(120)
    before = await pg.evaluate(rows)
    check("(it did move)", await pg.evaluate("scrollY") > 100)
    await pg.wait_for_timeout(700)
    check("nothing typed, and the list moved with a finger: over, with the list under it where it is", await over() and await pg.evaluate(rows) == before,
          await over(), before, await pg.evaluate(rows))
    check("... the top bar keeps the list's name, also on the way back from a deck", tabbar._s.gone and tabbar._s.list_gone, tabbar._s)

    # a deck that is found
    await ph.scroll(25)
    await ph.tap("#kc-seek", 300)
    await typed("chemistry 1 reading")
    n = len(mw.web.did)
    HOLD[0] = False
    await ph.tap("a.kc-hit")
    check("a deck that was found opens as its row would", mw.state == "overview" and col.decks.get_current_id() == int(folded)
          and [k for k, _d in mw.web.did[n : n + 1]] == ["congrats"], mw.state, [k for k, _d in mw.web.did[n:]])
    st = await ph.to("deckBrowser", 200)
    row = await pg.evaluate("id => { const r = document.getElementById(id).getBoundingClientRect(); return [r.top, r.bottom]; }", str(IDS["Chemistry 1"]))
    check("... and back from there the list is as before the search, with the deck it is in in view", not st["waits"] and row[0] >= 8 and row[1] < st["tabs"]
          and await pg.evaluate(look) == [True, True, True, False, True, True, False], st, row)
    check("no script fails in a page", not ph.errors, ph.errors)

    # a page as narrow as Text Size makes it at most
    was = pg.viewport_size
    await pg.set_viewport_size({"width": 196, "height": 430})
    await pg.evaluate("document.getElementById('kc-seek').click()")
    await pg.wait_for_timeout(300)
    await pg.keyboard.type("reading")
    fits = await pg.evaluate("""() => { const i = document.querySelector("#kc-find input"), c = document.createElement("canvas").getContext("2d");
      c.font = getComputedStyle(i).font; return [Math.round(i.getBoundingClientRect().width), Math.round(c.measureText(i.value).width), document.documentElement.scrollWidth]; }""")
    check("the largest text there is: what is typed can be read, nothing is wider than the page", fits[0] >= fits[1] + 2 and fits[2] == 196, fits)
    await ph.tap("#kc-cancel", 400)
    await ph.scroll(0)
    glass = await pg.evaluate("(() => { const r = document.getElementById('kc-seek').getBoundingClientRect(); return [r.left + 20, r.top + 26]; })()")
    for _ in range(2):
        await pg.touchscreen.tap(*glass)
        await pg.wait_for_timeout(120)
    await pg.wait_for_timeout(900)
    st = await pg.evaluate("[document.documentElement.classList.contains('kc-finding'), document.activeElement.tagName]")
    check("... a double tap on the glass, which is lower there, opens the search and leaves it open", st == [True, "INPUT"], st)
    await ph.tap("#kc-cancel", 400)
    await pg.set_viewport_size(was)
    await pg.wait_for_timeout(400)

    # how long the typing takes with every deck there is
    slow = await pg.evaluate("""async () => { const i = document.querySelector("#kc-find input"), out = [];
      document.getElementById("kc-seek").click(); await new Promise(r => setTimeout(r, 200));
      for (const t of ["r", "re", "rea", "read", "reading 1", "zz"]) { i.value = t; const a = performance.now(); i.dispatchEvent(new Event("input"));
        document.body.offsetHeight; out.push(Math.round((performance.now() - a) * 10) / 10); }
      await new Promise(r => setTimeout(r, 400)); document.getElementById("kc-cancel").click(); return out; }""")
    print("     (ms from a letter to the page laid out, " + str(len(names)) + " decks)", slow)
    await ph.follow()


def due_rows():
    """The rows that have something to do, by Anki's own counts, and their parents."""
    keep, tree = [], mw.deckBrowser._render_data.tree

    def look(node):
        here = bool(node.new_count or node.learn_count or node.review_count or node.deck_id in mw.deckBrowser._rwkv_pending_deck_ids)
        mine = len(keep)
        below = [look(child) for child in node.children]
        if here or any(below):
            keep.insert(mine, str(node.deck_id))
        if node.collapsed:
            del keep[mine + (1 if here or any(below) else 0):]
        return here or any(below)

    for top in tree.children:
        look(top)
    return keep


def without(tree, did=None):
    """No cards due in one deck and those in it, or in any."""
    def none(node):
        node.new_count = node.learn_count = node.review_count = 0
        for child in node.children:
            none(child)

    node = tree if did is None else col.decks.find_deck_in_tree(tree, did)
    if node is not None:  # (a deck's own page asks for the decks in it only)
        none(node)
    return tree


async def due_only(ph):
    pg = ph.pg
    await ph.to("deckBrowser", 200)
    st = await ph.scroll(0)
    every, totals = st["shown"], await pg.evaluate("document.getElementById('kc-today').textContent")
    n = len(mw.web.did)
    st = await ph.tap("#kc-due-only", 100)
    state = "() => [document.getElementById('kc-due-only').getAttribute('aria-pressed'), document.getElementById('kc-due-only').textContent]"
    check("Due Only: only decks with something to do, and the decks they are in", st["shown"] == due_rows() and len(st["shown"]) < len(every) - 20,
          len(st["shown"]), len(due_rows()), len(every))
    check("... at once: nothing is loaded or counted for it", {k for k, d in mw.web.did[n:] if "kcStays" not in d} == set() and saved("due_only") is True, saved("due_only"))
    check("... it says that it is on", await pg.evaluate(state) == ["true", "Due Only"], await pg.evaluate(state))
    worn = await pg.evaluate("""() => { const e = document.getElementById("kc-due-only"); return [getComputedStyle(e).color, getComputedStyle(e, "::before").backgroundColor]; }""")
    asked = "rgb({}, {}, {})".format(*(int(accent.fill(False)[i:i + 2], 16) for i in (1, 3, 5)))
    check("... in white on the accent that white can be read on", worn == ["rgb(255, 255, 255)", asked], worn, asked)
    check("... Today stays as it was", await pg.evaluate("document.getElementById('kc-today').textContent") == totals)
    first = await pg.evaluate("""() => { const rows = [...document.querySelectorAll("tr.deck")].filter(r => r.offsetParent);
      return rows.map(r => getComputedStyle(r.cells[0]).backgroundImage === "none").reduce((a, x, i) => x ? a.concat(i) : a, []); }""")
    check("... and the first row that is left has no line over it", first == [0], first)

    # rows and counts that come in later
    move("overview")
    finish()
    await ph.follow()
    HOLD[0] = True
    move("deckBrowser")
    page = mw.web.did[-1][1]
    st = await ph.follow(120)
    check("back on the list: on from its first frame", "kc-now-due" in page and st["shown"] == due_rows() and await pg.evaluate(state) == ["true", "Due Only"], st["shown"][:5])
    finish()
    st = await ph.follow()
    deck("Biology", cards=2)
    deck("Biology::Cells")
    deck("Biology::Plants", cards=1)
    mw.deckBrowser.refresh()
    finish()
    kinds = [k for k, _d in mw.web.did[ph.at:]]
    await ph.pg.evaluate("window.__idle = []; new MutationObserver(m => m.forEach(x => x.addedNodes.forEach(r => r.id && window.__idle.push([r.id, r.classList.contains('kc-idle')])))).observe(document.querySelector('table.kc-decks tbody'), {childList: true})")
    st = await ph.follow()
    check("decks put in later: those with nothing are hidden as they come", kinds == ["eval"] and st["shown"] == due_rows() and str(IDS["Biology::Cells"]) not in st["shown"]
          and str(IDS["Biology::Plants"]) in st["shown"], kinds, st["shown"][:6])
    came = dict(await pg.evaluate("window.__idle"))
    check("... before they are drawn", came.get(str(IDS["Biology::Cells"])) is True, came)
    renal, cells = IDS["Medicine::Renal"], IDS["Biology::Cells"]
    SCOPES[:] = [renal]
    facts.counted(col, facts.tops)
    mw.deckBrowser._rwkv_pending_deck_ids = {renal}
    inplace.forget()
    mw.deckBrowser.refresh()
    finish()
    st = await ph.follow(120)
    check("a deck that shows … stays", str(renal) in st["shown"] and st["shown"] == due_rows(), st["shown"][-4:])
    SCOPES.clear()
    tree = mw.deckBrowser._render_data.tree
    mw.deckBrowser._update_rwkv_deck_counts(renal, tree)
    st = await ph.follow(350)
    check("... until its count is in and there is nothing", str(renal) not in st["shown"] and st["shown"] == due_rows(), st["shown"][-4:])
    col.decks.find_deck_in_tree(tree, cells).review_count = 5
    mw.deckBrowser._render_rwkv_deck_counts()
    st = await ph.follow(350)
    check("... and one whose count comes in with something is there", str(cells) in st["shown"] and st["shown"] == due_rows(), st["shown"][:6])

    # folds
    med = IDS["Medicine"]
    aqt.deckbrowser.set_deck_collapsed = lambda **k: types.SimpleNamespace(run_in_background=lambda initiator=None: None)
    mw.deckBrowser._collapse(med)
    st = await ph.follow()
    check("a deck folded: its decks go, it stays", str(med) in st["shown"] and str(IDS["Medicine::Cardiology"]) not in st["shown"] and st["shown"] == due_rows(), st["shown"][-3:])
    mw.deckBrowser._collapse(med)
    st = await ph.follow()
    check("... and opened again: those with something to do", str(IDS["Medicine::Cardiology"]) in st["shown"] and str(renal) not in st["shown"], st["shown"][-4:])
    node = col.decks.find_deck_in_tree(mw.deckBrowser._render_data.tree, med)
    node.new_count = node.learn_count = node.review_count = 0  # (its own limit is used up)
    mw.deckBrowser._collapse(med)
    st = await ph.follow()
    check("a folded deck whose limit is used up, with something due in it: it stays", str(med) in st["shown"], st["shown"][-3:])
    mw.deckBrowser._collapse(med)
    st = await ph.follow()
    check("... and opened, over the decks in it", st["shown"][-3:] == [str(med), str(IDS["Medicine::Cardiology"]), str(IDS["Medicine::Résumé of Cardiology"])], st["shown"][-3:])
    mw.deckBrowser.refresh()
    finish()
    await ph.follow()

    # what else goes by the rows
    pad = re.search(r'DECK_SCRIPT = r"""(.*?)"""', open(os.path.join(paths.APP, "app", "kioku", "gamepad.py")).read(), re.S)[1]
    went, at = [], None
    for how in ("show", "down", "down", "down"):
        at = await pg.evaluate("js => (0, eval)(js)", pad % (json.dumps(at), json.dumps(how)))
        went.append(at)
    shown = (await pg.evaluate(AT))["shown"]
    check("the controller goes from row to row, past the hidden ones", went[1:] == shown[shown.index(went[0]) + 1:][:3], went, shown[:5])
    await ph.scroll(0)
    await pg.evaluate(deckmenu.load_js())
    child = str(IDS["Biology::Plants"])
    await pg.evaluate("document.querySelector('tr.deck').classList.contains('kc-idle')")
    way = await pg.evaluate("""id => { kcDeckDrag("begin", document.getElementById(id)); const r = document.getElementById(id).getBoundingClientRect(), first = document.querySelector("tr.deck:not(.kc-idle)").getBoundingClientRect();
      kcDeckDrag("move", 200, r.top); const t = document.getElementById("kd-top").getBoundingClientRect(); const out = [document.querySelector("tr.deck").classList.contains("kc-idle"), Math.round(first.top - t.bottom), t.width > 300];
      kcDeckDrag("cancel"); return out; }""", child)
    check("a deck carried: the main list's place is over the first row in view, not over a hidden one", way == [True, 1, True], way)

    # the deck just left has nothing more to do
    await ph.scroll(600)
    third = (await pg.evaluate(AT))
    in_view = "() => [...document.querySelectorAll('tr.deck')].filter(r => r.offsetParent && r.getBoundingClientRect().bottom > 0).map(r => [r.id, Math.round(r.getBoundingClientRect().top)])"
    seen = await pg.evaluate(in_view)
    gone = next(i for i, t in seen if t > 200 and not col.decks.find_deck_in_tree(mw.deckBrowser._render_data.tree, int(i)).children)
    await ph.tap(f"tr.deck[id='{gone}'] a.deck")
    facts.answers, PAD.deck_id = {int(gone): [9, 0, 0]}, "1"
    HOLD[0] = True
    move("deckBrowser")
    st = await ph.follow(150)
    now = dict(await pg.evaluate(in_view))
    first = next([t, now[i]] for i, t in seen if i in now)
    check("the deck just finished has gone: the first of those in view that is still there is where it was", gone not in st["shown"] and st["lit"] == []
          and first[0] == first[1] and st["y"] > 400, st["y"], third["y"], first)
    below = next((i for i, t in seen[[i for i, t in seen].index(gone) + 1:] if i in st["shown"]), None)
    check("... and the next one is marked for a controller", below and PAD.deck_id == below, PAD.deck_id, below)
    y = st["y"]
    for how in ("show", "down"):
        PAD.deck_id = str(await pg.evaluate("js => (0, eval)(js)", pad % (json.dumps(PAD.deck_id), json.dumps(how))))
    check("... which goes on from there, not from the list's top", PAD.deck_id == st["shown"][st["shown"].index(below) + 1]
          and abs(await pg.evaluate("scrollY") - y) < 100, PAD.deck_id, await pg.evaluate("scrollY"), y)
    finish()
    await ph.follow()

    # Create Deck
    HOLD[0], before = False, len((await pg.evaluate(AT))["shown"])
    aqt.operations.deck.getOnlyText = lambda *_a, **_k: "Zz My New Deck"
    mw.deckBrowser._on_create()
    mw.deckBrowser.refresh()
    finish()
    st = await ph.follow(300)
    new = str(col.decks.id_for_name("Zz My New Deck"))
    check("a deck created with Due Only on is there, though it is empty", new in st["shown"] and len(st["shown"]) == before + 1, new in st["shown"], before, len(st["shown"]))
    await ph.to("overview")
    st = await ph.to("deckBrowser", 200)
    check("... until the list is next opened", new not in st["shown"] and st["shown"] == due_rows(), len(st["shown"]), len(due_rows()))
    db, bio = mw.deckBrowser, IDS["Biology"]
    if not col.decks.find_deck_in_tree(db._render_data.tree, bio).collapsed:
        db._collapse(bio)
    parent = col.decks.get(bio)
    parent["collapsed"] = True
    col.decks.save(parent)
    real_tree = type(col.sched).deck_due_tree
    type(col.sched).deck_due_tree = lambda self, *a: without(real_tree(self, *a), bio)
    for name, row in (("Zz Another::Stroke", "Zz Another"), ("Biology::New One", "Biology")):  # (Anki folds a parent that it creates)
        aqt.operations.deck.getOnlyText = lambda *_a, name=name, **_k: name
        db._on_create()
        db.refresh()
        finish()
        st = await ph.follow(300)
        check(f"one created in {row}, a folded deck with nothing due: that one's row says that it is there", str(col.decks.id_for_name(row)) in st["shown"], name, st["shown"][-4:])
    type(col.sched).deck_due_tree = real_tree
    parent["collapsed"] = False
    col.decks.save(parent)
    col.decks.remove([int(new), *(col.decks.id_for_name(n) for n in ("Zz Another", "Biology::New One"))])
    mw.deckBrowser.refresh()
    finish()
    await ph.follow()

    # an iPad's list beside the cards
    tree = mw.deckBrowser._render_data.tree
    current = IDS["Medicine::Renal"]
    names = [str(r["id"]) for r in sidebar._rows(tree, deckfind.kept(mw.deckBrowser, tree, current))]
    here = {str(current), *(str(p["id"]) for p in col.decks.parents(current))}
    side = sidelist.Decks(lambda *_a: None)
    side.resize(300, 400)
    side.show()
    bar = side.verticalScrollBar()
    side.fill(sidebar._rows(tree), current)
    env.settle()
    seen = side.viewport().rect().intersects(side.visualItemRect(side.item([r["id"] for r in sidebar._rows(tree)].index(current))))
    bar.setValue(0)
    side.fill(sidebar._rows(tree), current)
    check("an iPad's list beside the cards comes with the current deck in view, and then stays where it was put", seen and bar.value() == 0 < bar.maximum(), seen, bar.value())
    side.close()
    check("... it keeps to Due Only, with the current deck and its parents", set(names) == set(due_rows()) | here and here - set(due_rows()),
          len(names), len(due_rows()), here)

    # nothing at all, and all of them again
    await ph.scroll(0)
    facts.answers = {}
    zero = """() => { document.querySelectorAll("tr.deck span[id$='-count']").forEach(e => { e.textContent = "0"; e.className = "zero-count"; }); }"""
    await pg.evaluate(zero)
    await pg.wait_for_timeout(400)
    said = await pg.evaluate("() => { const e = document.getElementById('kc-none'); return [e.getClientRects().length > 0, e.innerText.replace(/\\s+/g, ' ').trim(), document.querySelector('table.kc-decks').getClientRects().length, e.querySelector('a').offsetHeight * .85]; }")
    check("nothing due anywhere: one line says so, with the way out", said[:3] == [True, "Nothing due Show All", 0] and said[3] >= 44, said)
    st = await ph.tap("#kc-none a", 100)
    check("Show All: every deck again, and it stays off", len(st["shown"]) >= len(every) and saved("due_only") is False and await pg.evaluate(state) == ["false", "Due Only"],
          len(st["shown"]), saved("due_only"))
    check("... with no mark left on a row", await pg.evaluate("document.querySelectorAll('.kc-idle, .kc-first').length") == 0)

    # switched off by Reset All, and on again by an undo of it: the page is the one that was there
    from kioku.custom.settings import apply

    check("(the deck list is drawn again for it)", "decks.pagelook.redraw" in {step.run for step in apply.wanted({"due_only"})})
    for on in (True, False):
        setting(due_only=on)
        n = len(mw.web.did)
        db.refresh()
        finish()
        st = await ph.follow(200)
        check(f"Due Only {'on' if on else 'off'} from elsewhere: so is its button, and the rows go by it", {k for k, _ in mw.web.did[n:]} == {"eval"}
              and await pg.evaluate(state) == ["true" if on else "false", "Due Only"] and (len(st["shown"]) >= len(every)) is not on, len(st["shown"]), len(every))

    # without them, and without a title to stand beside
    setting(due_only=True, deck_search=False)
    inplace.forget()
    st = await ph.to("deckBrowser", 120)
    left = await pg.evaluate("!!document.querySelector('#kc-head, #kc-find, #kc-none, #kc-found')")
    check("both hidden in Settings: none of it in the page, and every deck there", not left and len(st["shown"]) >= len(every)
          and deckfind.kept(mw.deckBrowser, tree, current) is None, left, len(st["shown"]))
    setting(due_only=False, deck_search=True, bar_style="classic")
    inplace.forget()
    await ph.to("overview")
    st = await ph.to("deckBrowser", 120)
    await ph.scroll(0)
    where = "() => ['kc-due-only', 'kc-seek', 'kc-today'].map(i => Math.round(document.getElementById(i).getBoundingClientRect().top))"
    at = await pg.evaluate(where)
    classic = not await pg.evaluate("!!document.getElementById('kc-large')")
    await ph.tap("#kc-seek", 300)
    typing = await pg.evaluate("document.activeElement.tagName")
    await ph.tap("#kc-cancel", 300)
    st = await ph.tap("#kc-due-only", 100)
    check("the classic bars, a page with no title: both have a line over Today, and work", classic and at[0] == at[1] and at[0] + 52 <= at[2] and typing == "INPUT"
          and st["shown"] == due_rows() and saved("due_only") is True, classic, at, typing, len(st["shown"]))
    setting(due_only=False, bar_style="capsule")
    inplace.forget()
    check("no script fails in a page", not ph.errors, ph.errors)


async def not_known(ph):
    """What Due Only says and leaves while RWKV hasn't said what is due."""
    pg, db = ph.pg, mw.deckBrowser
    SCOPES.clear()
    deckfacts._anything()
    setting(due_only=True)
    await ph.to("overview")
    await ph.to("deckBrowser", 200)
    # RWKV counts a list with nothing due by the last counts: the next morning, or after a sync
    real_tree, none = type(col.sched).deck_due_tree, "() => [...document.getElementById('kc-none').innerText.split(/\\s*\\n\\s*/), document.querySelector('#kc-today b').textContent]"
    type(col.sched).deck_due_tree = lambda self, *a: without(real_tree(self, *a))
    deckfacts._anything()
    db.refresh()
    finish()
    st = await ph.follow(300)
    check("nothing due anywhere: said, with a way to the others", not st["shown"] and await pg.evaluate(none) == ["Nothing due", "Show All", "All Caught Up"], await pg.evaluate(none))
    SCOPES[:] = [IDS["Medicine"]]
    deckfacts._anything()
    db.refresh()
    finish()
    st = await ph.follow(300)
    check("... but not while RWKV counts", bool(st["shown"]) or await pg.evaluate(none) == ["Counting…", "Show All", "…"], st["shown"], await pg.evaluate(none))
    tree = col.sched.deck_due_tree()
    db._update_rwkv_deck_counts(IDS["Medicine"], tree)
    db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)
    st = await ph.follow(350)
    check("... and again once its counts are in", not st["shown"] and await pg.evaluate(none) == ["Nothing due", "Show All", "All Caught Up"], st["shown"], await pg.evaluate(none))
    await ph.to("overview")
    HOLD[0] = True
    move("deckBrowser")
    said = []
    for step in (lambda: None, finish):  # (from the last counts, then Anki's drawing)
        step()
        await ph.follow(300)
        said.append(await pg.evaluate(none))
    check("back from a deck, RWKV counts again: its last counts still say so, nothing flickers", bool(db._rwkv_pending_deck_ids)
          and said == [["Nothing due", "Show All", "All Caught Up"]] * 2, said)
    deckfacts._anything()  # (a sync)
    db.refresh()
    finish()
    await ph.follow(200)
    st = await ph.tap("#kc-none a", 100)
    check("Show All while it counts: Today waits as well", len(st["shown"]) > 100 and (await pg.evaluate(none))[-1] == "…", await pg.evaluate(none))
    db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)
    await ph.follow(350)
    check("... until the counts are in", (await pg.evaluate(none))[-1] == "All Caught Up", await pg.evaluate(none))
    deckfacts.facts.settled -= 5 * 3600  # (the next morning)
    db.refresh()
    finish()
    await ph.follow(200)
    check("... and the next morning", (await pg.evaluate(none))[-1] == "…", await pg.evaluate(none))
    await ph.tap("#kc-due-only", 100)

    # tapped just as RWKV's last count comes in: what that sends the page arrives after the tap
    db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)
    await ph.tap("#kc-due-only", 0)
    st = await ph.follow(350)
    look = "() => [document.documentElement.classList.contains('kc-due-only'), document.getElementById('kc-due-only').getAttribute('aria-pressed')]"
    check("Due Only tapped off as the last count comes in: it is off", saved("due_only") is False and await pg.evaluate(look) == [False, "false"]
          and len(st["shown"]) > 100, await pg.evaluate(look), len(st["shown"]))
    await ph.tap("#kc-due-only", 100)
    type(col.sched).deck_due_tree = real_tree

    # a deck that RWKV can't count, its row says "?"
    med, renal = IDS["Medicine"], IDS["Medicine::Renal"]
    parent = col.decks.get(med)
    parent["collapsed"] = True
    col.decks.save(parent)
    SCOPES[:] = [renal]
    type(col.sched).deck_due_tree = lambda self, *a: without(real_tree(self, *a), med)
    deckfacts._anything()
    db.refresh()
    finish()
    db._mark_rwkv_scope_unavailable(renal, "error")
    db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)
    st = await ph.follow(350)
    check("a deck that shows ? in a folded one: that one stays", str(med) in st["shown"], st["shown"][-3:])

    # tapped on while RWKV counts again: its row still has the last number, a zero, and what was in it was looked at long ago
    deckfind._rows.inside = {med: False}
    setting(due_only=False)
    SCOPES[:] = [med]
    await ph.to("overview")
    await ph.to("deckBrowser", 200)
    tree = col.sched.deck_due_tree()
    col.decks.find_deck_in_tree(tree, renal).review_count = 4
    db._update_rwkv_deck_counts(med, tree)
    db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)
    await ph.follow(350)
    await ph.to("overview")
    await ph.to("deckBrowser", 200)
    row = await pg.evaluate("id => document.getElementById('deck-' + id + '-review-count').textContent", str(med))
    await ph.scroll(0)
    st = await ph.tap("#kc-due-only", 100)
    check("Due Only tapped on while RWKV counts a folded deck again: it stays", row == "0" and str(med) in st["shown"] and saved("due_only") is True, row, st["shown"][-3:])
    parent["collapsed"] = False
    col.decks.save(parent)
    type(col.sched).deck_due_tree = real_tree
    SCOPES.clear()
    deckfacts._anything()
    setting(due_only=False)
    inplace.view.missed.clear()  # (Anki's counts differed from those known each time here: nothing is held against that)
    inplace.view.off.clear()
    inplace.forget()


async def counting(ph):
    """Every deck is RWKV's."""
    pg = ph.pg
    setting(due_only=True)
    deckfacts._anything()
    move("overview")
    SCOPES[:] = [d.deck_id for d in col.sched.deck_due_tree().children]
    db = mw.deckBrowser
    names = {str(did): name for name, did in IDS.items()}

    def counts_in(change=lambda tree: None):
        """RWKV's, one deck after the other. Each time the decks are counted anew, which `change` does what RWKV would to."""
        for scope in SCOPES:
            tree = col.sched.deck_due_tree()
            change(tree)
            db._update_rwkv_deck_counts(scope, tree)
        db._finish_rwkv_count_refresh(db._rwkv_count_generation, clear_pending=True)

    st = await ph.to("deckBrowser", 200)
    rows = st["rows"]
    check("(all of them show … at first)", len(st["shown"]) == rows > 100, len(st["shown"]), rows)
    counts_in()
    st = await ph.follow(300)
    due = due_rows()
    check("RWKV's counts are in: a folded deck with nothing due goes too", st["shown"] == due and len(due) < rows - 20, len(st["shown"]), len(due))

    # back from a deck: the page from the last counts, Anki's own drawing, RWKV's counts
    async def way_back(change=lambda tree: None):
        out, now = [], """() => [document.getElementById("kc-today").innerText.replace(/\\s+/g, " ").trim(),
          [...document.querySelectorAll("tr.deck span[id$='-review-count']")].filter(e => e.textContent === "\u2026").length]"""
        await ph.to("overview")
        HOLD[0] = True
        move("deckBrowser")
        for step in (lambda: None, finish, lambda: counts_in(change)):
            step()
            st = await ph.follow(300)
            out.append((st["shown"], await pg.evaluate(now)))
        return out

    way = await way_back()
    check("back from a deck: no deck comes back into the list while RWKV counts, or after it", [shown for shown, _ in way] == [due] * 3, [len(w[0]) for w in way], len(due))
    check("... and no number gives way to … meanwhile, in the rows and in Today", len({w[1][0] for w in way}) == 1 and {w[1][1] for w in way} == {0}, [w[1] for w in way])
    setting(due_only=False)
    way = await way_back()
    check("... nor with Due Only off", len({w[1][0] for w in way}) == 1 and {w[1][1] for w in way} == {0} and {len(w[0]) for w in way} == {rows}, [w[1] for w in way])

    # what a row of zeros doesn't say
    folded, inside = IDS["Ecology 2"], IDS["Ecology 2::Practice"]  # (nothing is in it)
    setting(due_only=True)

    def used_up(tree):
        """Due in the folded one's deck; its own limit is used up."""
        col.decks.find_deck_in_tree(tree, inside).review_count = 4

    await ph.to("overview")
    await ph.to("deckBrowser", 100)
    counts_in(used_up)
    st = await ph.follow(300)
    check("a folded deck of zeros comes into the list once RWKV finds something due in it", str(folded) in st["shown"] and len(st["shown"]) == len(due) + 1, len(st["shown"]), len(due))
    way = await way_back(used_up)
    check("... and stays all the way back from a deck", all(str(folded) in w[0] and len(w[0]) == len(due) + 1 for w in way), [len(w[0]) for w in way])
    counts_in()
    st = await ph.follow(300)
    check("... until that is done", st["shown"] == due, len(st["shown"]), len(due))
    setting(due_only=False)
    await ph.to("overview")
    await ph.to("deckBrowser", 100)
    counts_in(used_up)
    await ph.follow()
    await ph.scroll(0)
    st = await ph.tap("#kc-due-only", 100)
    check("Due Only tapped on: it is there", str(folded) in st["shown"] and len(st["shown"]) == len(due) + 1, len(st["shown"]), len(due))
    counts_in()
    await ph.follow(300)

    # the place, while rows go over what is in view
    async def back_after_a_sync(on=0):
        """A deck in the middle of the screen opened, a sync, and back: every deck shows … until RWKV's counts are in."""
        await ph.scroll(600)
        st = await ph.scroll(700)
        seen = await pg.evaluate(IN_VIEW)
        did, top = next((i, t) for i, t, _f in seen if t > 300 and "::" in names[i])
        await ph.tap(f"tr.deck[id='{did}'] a.deck")
        deckfacts._anything()
        st = await ph.to("deckBrowser", 100)
        if on:
            await ph.scroll(st["y"] + on)
        return did, top, st, await pg.evaluate(IN_VIEW)

    did, top, st, _seen = await back_after_a_sync()
    check("back after a sync: every deck is there, the one just left where it was", len(st["shown"]) == rows and (st["cur"], st["top"]) == (did, top), len(st["shown"]), st["top"], top)
    await pg.evaluate("window.__tops = []; new MutationObserver(() => { const r = document.querySelector('tr.deck.current').getBoundingClientRect(); window.__tops.push(Math.round(r.top)); })"
                      ".observe(document.querySelector('table.kc-decks'), {subtree: true, attributes: true, attributeFilter: ['class']})")
    counts_in()
    now = await ph.follow(400)
    check("... RWKV's counts are in and the idle decks go: it is there still", now["shown"] == due and now["top"] == top and now["y"] < st["y"] - 300, now["top"], top, now["y"], st["y"])
    tops = await pg.evaluate("window.__tops")
    check("... at every moment of it", tops and set(tops) == {top}, tops[:12])
    check("... and the tab bar takes none of it for a scroll", not now["mini"] and st["mini"] == now["mini"], st["mini"], now["mini"])
    did, top, st, seen = await back_after_a_sync(700)
    counts_in()
    now = dict((i, t) for i, t, _f in await ph.follow(400) and await pg.evaluate(IN_VIEW))
    first = next(([t, now.get(i)] for i, t, _f in seen if i in due), None)
    check("... scrolled on meanwhile: the first of those in view that stays is where it was", first and first[0] == first[1], first)
    col.decks.set_current(IDS["Algebra 1"])
    SCOPES.clear()
    deckfacts._anything()
    move("overview")
    await ph.to("deckBrowser", 100)
    await ph.scroll(900)
    seen, tree = await pg.evaluate(IN_VIEW), db._render_data.tree
    for name in ("Aaa", "Aab"):  # (a sync while the list is on the screen: two decks more over it, one of them with cards)
        deck(name, cards=1 if name == "Aab" else 0)
    db.refresh()
    finish()
    kinds = [k for k, _d in mw.web.did[ph.at:]]
    await ph.follow(300)
    check("decks put in over it, one of them hidden: what is in view stays there", kinds[0] == "eval" and await pg.evaluate(IN_VIEW) == seen, kinds, seen[:2], (await pg.evaluate(IN_VIEW))[:2])
    first = seen[1][0]
    away = col.decks.get(int(first))
    col.decks.rename(away, "Zzz")
    db.refresh()
    finish()
    await ph.follow(300)
    now = await pg.evaluate(IN_VIEW)
    check("... and doesn't go with a deck in view that was moved far away", abs(await pg.evaluate("scrollY") - 950) <= 50 and first not in [i for i, _t, _f in now], await pg.evaluate("scrollY"), now[:2])
    col.decks.rename(away, names[first])
    col.decks.remove([IDS["Aaa"], IDS["Aab"]])
    setting(due_only=False)
    deckfacts._anything()
    move("overview")
    await ph.follow()
    check("no script fails in a page", not ph.errors, ph.errors)


# --- which deck is next --------------------------------------------------------------------------------------------------
def tree_of(*decks):
    """Anki's tree of decks given as (name, new, learning, due[, "f" for a filtered one]), their own cards only; ids 1, 2, …"""
    from anki.decks import DeckTreeNode

    root, by, ids = DeckTreeNode(), {}, {}
    for did, (name, *n) in enumerate(decks, 1):
        up, _, own = name.rpartition("::")
        node = (by[up] if up else root).children.add()
        node.deck_id, node.name, node.filtered = did, own, n[3:] == ["f"]
        by[name], ids[name] = node, did
        while name:
            for field, k in zip(("new_count", "learn_count", "review_count"), n):
                setattr(by[name], field, getattr(by[name], field) + k)
            name = name.rpartition("::")[0]
    return root, ids


def after(finished, *decks, answers=None, done=()):
    root, ids = tree_of(*decks)
    counts = deckfacts.counts_after(root, answers or {}, {ids[d]: (0, 0, 0) for d in (finished, *done)})
    node = nextdeck.choose(root, ids[finished], counts)
    return None if node is None else next(name for name, did in ids.items() if did == node.deck_id)


def next_one():
    course = [("A", 0, 0, 0), ("A::1", 0, 0, 4), ("A::2", 0, 0, 0), ("A::3", 1, 0, 0), ("B", 0, 0, 2), ("C", 0, 1, 0)]
    check("next: the deck beside it, further down", after("A::2", *course) == "A::3", after("A::2", *course))
    check("... then the ones beside it from the first", after("A::3", *course) == "A::1", after("A::3", *course))
    check("... then on down the list", after("A::2", *course, done=("A::1", "A::3")) == "B", after("A::2", *course, done=("A::1", "A::3")))
    check("... then from its top", after("C", *course) == "A", after("C", *course))
    check("... a finished deck isn't offered again, whatever its row says", after("B", *course, done=("C",)) == "A" and after("C", ("B", 0, 0, 2), ("C", 0, 1, 0), done=("B",)) is None)
    check("... nothing due anywhere: none", after("A", ("A", 0, 0, 0), ("B", 0, 0, 0)) is None)
    deep = [("A", 0, 0, 3), ("B", 0, 0, 0), ("B::1", 0, 0, 0), ("B::1::x", 0, 0, 0), ("B::1::y", 2, 0, 5), ("C", 0, 0, 1)]
    check("... a deck whose cards are all in one deck in it: that one", after("A", *deep) == "B::1::y", after("A", *deep))
    deep[1] = ("B", 0, 0, 1)
    check("... one with cards of its own: itself", after("A", *deep) == "B", after("A", *deep))
    course = [("A", 0, 0, 1), ("A::1", 0, 0, 0), ("A::2", 0, 0, 3), ("B", 0, 0, 0)]
    check("... the deck it is in has the same cards: the deck beside it", after("A::1", *course) == "A::2")
    check("... which comes last, for cards of its own", after("A::1", *course, done=("A::2",)) == "A" and after("A::2", ("A", 0, 0, 0), *course[1:]) is None,
          after("A::1", *course, done=("A::2",)))
    check("... never one in the finished deck", after("A", ("A", 0, 0, 0), ("A::1", 0, 0, 7), ("B", 0, 0, 1)) == "B")
    odd = [("A", 0, 0, 0), ("B", 0, 0, 0), ("B::Cram", 0, 0, 9, "f"), ("Cram", 0, 0, 9, "f"), ("D", 0, 0, 1)]
    check("... a filtered deck only when nothing else is due", after("A", *odd) == "D" and after("D", *odd) == "B::Cram" and after("A", *odd, done=("D",)) == "B::Cram",
          after("A", *odd), after("D", *odd))
    check("... cards answered since the list was counted are taken off", after("A", ("A", 0, 0, 0), ("B", 0, 0, 2), ("C", 0, 0, 1), answers={2: [0, 0, 2]}) == "C")
    root, _ids = tree_of(("A", 1, 2, 3), ("A::1", 1, 0, 0))
    was = root.SerializeToString()
    deckfacts.counts_after(root, {1: [1, 1, 1]}, {})
    check("... with the tree left as it is", root.SerializeToString() == was)
    check("its words are the held deck's", nextdeck.words([12, 3, 148]) == "12 new · 3 learning · 148 due" and nextdeck.words([0, 0, 24]) == "24 due" and nextdeck.words(None) == "")


async def on_and_on(ph):
    pg = ph.pg
    keepplace._s.__init__()
    move("overview")
    st = await ph.to("deckBrowser", 100)
    mw.overview._show_finished = None
    ids = {n: IDS[n] for n in ("Medicine", "Medicine::Cardiology", "Medicine::Renal", "Medicine::Résumé of Cardiology")}

    async def finished(name, wait=80):
        """A review of that deck ends with its last card."""
        col.decks.set_current(IDS[name])
        facts.deck = col.decks.get(IDS[name])
        old, mw.state = mw.state, "overview"
        nextdeck._gone()
        LATER.clear()
        mw.overview._show_finished_screen()
        return await ph.follow(wait)

    button = """() => { const b = document.getElementById("kc-next"); if (!b) { return null; } const r = b.getBoundingClientRect(), a = document.querySelector(".kc-actions"), p = document.querySelector(".congrats").getBoundingClientRect();
      return {text: [...b.children].map(e => e.textContent), says: b.getAttribute("aria-label"), h: b.querySelector("b").getBoundingClientRect().height * .85, filled: getComputedStyle(b).backgroundColor, over: !a || r.bottom <= a.getBoundingClientRect().top, under: r.top >= p.bottom,
        left: r.left, right: innerWidth - r.right}; }"""
    ASKED.clear()
    await finished("Medicine::Renal")
    b = await pg.evaluate(button)
    check("the finished deck's page offers the next one with what is due there", b and b["text"] == ["Next: Résumé of Cardiology", "1 new"], b)
    check("... under the news and over the links, 44 points high", b and b["under"] and b["over"] and b["h"] >= 44 and abs(b["left"] - b["right"]) < 1, b)
    check("... the numbers under the button, not in small white letters on it", b["filled"] == "rgba(0, 0, 0, 0)", b)
    check("... and no deck is counted for it", "deck_tree" not in ASKED and not OPS, ASKED)
    kept, facts.answers = facts.answers, {ids["Medicine::Résumé of Cardiology"]: [1, 0, 0]}
    known = deckfacts.look_at_counts(mw.deckBrowser)
    check("... nor is a card due that was answered since", known[1][ids["Medicine::Résumé of Cardiology"]] == [0, 0, 0] and facts.answers != {})
    facts.answers = kept
    await pg.wait_for_timeout(50)
    HOLD[0] = False
    n = len(mw.web.did)
    await pg.tap("#kc-next")
    await pg.wait_for_timeout(60)
    check("tapped: that deck's page", mw.state == "overview" and col.decks.get_current_id() == ids["Medicine::Résumé of Cardiology"], mw.state)
    check("... which goes on to its cards the way Open Into the Last Deck's Cards does", len(LATER) == 1 and LATER[0] is lastdeck._cards, LATER)
    LATER.pop()()
    check("... through Study Now's own way in", mw.state == "review")
    await ph.follow()
    LATER.clear()
    await ph.to("deckBrowser", 60)
    await ph.to("overview", 60)
    check("a deck opened later stays on its page", not LATER and mw.state == "overview", LATER)

    # until RWKV has scored the deck its queue has only what is due by date
    counts, type(col.sched).counts = type(col.sched).counts, lambda self, card=None: (0, 0, 0)
    try:
        mw.state = "overview"
        nextdeck.go(ids["Medicine::Cardiology"])
        LATER.pop()()
        check("its queue still empty: into the review all the same, which waits for RWKV, as after Study Now", mw.state == "review", mw.state)
        mw.state = "overview"
        LATER.clear()
        nextdeck.go(ids["Medicine::Cardiology"])
        facts.finished.add(ids["Medicine::Cardiology"])  # (as its finished page says, nextdeck.for_page)
        LATER.pop()()
        check("... but not if its page has turned out to be a finished deck's", mw.state == "overview", mw.state)
        facts.finished.discard(ids["Medicine::Cardiology"])
        lastdeck._study = True
        move("overview")
        LATER.pop()()
        check("... and a start on the last deck's cards stays on its page when there are none", mw.state == "overview", mw.state)
    finally:
        type(col.sched).counts = counts
    finish()
    await ph.follow()
    LATER.clear()
    await ph.to("deckBrowser", 60)

    await finished("Medicine::Résumé of Cardiology")
    b = await pg.evaluate(button)
    check("that one done too: the next, and not the one finished before", b and b["text"][0] == "Next: Cardiology", b)
    PAD.run("select")
    check("the controller's select takes it", not PRESSED and col.decks.get_current_id() == ids["Medicine::Cardiology"] and LATER, PRESSED, LATER)
    LATER.clear()
    PAD.run("select")
    check("... once: then it is Kioku's again", PRESSED == ["select"], PRESSED)
    await finished("Medicine::Cardiology")
    b = await pg.evaluate(button)
    check("and on from there: neither of the two again, though the list still has cards in them", (b or {"text": [""]})["text"][0].startswith("Next: Reading"), b)
    await ph.to("deckBrowser", 60)
    PAD.run("select")
    check("... and on the list", PRESSED == ["select"] * 2, PRESSED)

    mw.deckBrowser._rwkv_pending_deck_ids = {ids["Medicine::Cardiology"]}
    await finished("Medicine::Renal")
    facts.finished.clear()
    await finished("Medicine")
    first = (await pg.evaluate(button))["text"][0]
    facts.finished = {ids["Medicine::Résumé of Cardiology"]}
    await finished("Medicine::Renal")
    b = await pg.evaluate(button)
    check("a count that is still …: no number", b and b["text"] == ["Next: Cardiology"] and b["h"] >= 44, b, first)
    mw.deckBrowser._rwkv_pending_deck_ids = set()

    # the list was never drawn, or a sync came
    deckfacts._anything()
    facts.finished = {ids["Medicine::Résumé of Cardiology"]}
    HOLD[0] = True
    await finished("Medicine::Renal")
    b = await pg.evaluate(button)
    check("no counts to go by: no button yet, the decks are counted behind it", b is None and len(OPS) == 1, b, len(OPS))
    finish()
    await ph.follow()
    b = await pg.evaluate(button)
    check("... then it is there, with no number", b and b["text"] == ["Next: Cardiology"] and nextdeck.SHOWN[0] == ids["Medicine::Cardiology"], b)
    HOLD[0] = True
    await finished("Medicine::Renal")
    move("deckBrowser")
    n = len(mw.web.did)
    finish()
    check("... not over a page that came meanwhile", not [d for k, d in mw.web.did[n:] if "kc-next" in d and "kcnext" in d and k == "eval"] and not nextdeck.SHOWN[0])
    await ph.follow()

    setting(next_deck=False)
    await finished("Medicine::Renal")
    check("Next Deck When Finished off: none", await pg.evaluate(button) is None and not nextdeck.SHOWN[0])
    setting(next_deck=True)
    await ph.to("deckBrowser")
    counts = {n.deck_id for n in nextdeck._all(mw.deckBrowser._render_data.tree)}
    facts.finished = counts - {0}
    await finished("Medicine::Renal")
    check("nothing due anywhere: none", await pg.evaluate(button) is None and not OPS)
    facts.finished = set()
    long = "Medicine::A Very Long Name of a Deck That Goes On and On Past the Edge of the Screen & <b>More</b>"
    deck(long, cards=2)
    await ph.to("deckBrowser")
    facts.finished = {ids[n] for n in ids if "::" in n}
    await finished("Medicine::Renal")
    b = await pg.evaluate(button)
    st = await pg.evaluate(AT)
    check("a long name ends in …, and is words, not markup", b and b["text"][0].endswith("& <b>More</b>") and b["h"] < 60 and st["wide"] <= 0, b, st)
    check("no script fails in a page", not ph.errors, ph.errors)
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        await pg.screenshot(path=os.path.join(OUT, "finished-long.png"))


async def main():
    from playwright.async_api import async_playwright

    next_one()
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True, device_scale_factor=1)
        ph = await Phone(ctx).on()
        only = os.environ.get("PART", "")
        for part in (places, finds, due_only, not_known, counting, on_and_on):
            if not only or part.__name__ == only:
                mw.state = "startup" if part is places else mw.state
                await part(ph)
        await browser.close()


try:
    asyncio.run(main())
except Exception:  # (or the browser would keep it from ending)
    traceback.print_exc()
    FAILS.append("crash")
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
