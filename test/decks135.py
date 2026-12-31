"""Anki's own two screens, the deck list and a deck's page, over a collection of made-up decks, and a phone whose browser
loads what they draw: what the pages say goes to Python, what Python sends goes to the page. For t135_list.py and
t137_heatmap.py, which take all of it (`from decks135 import *`) after putting this folder on the path.
"""

import asyncio
import json
import os
import re
import sys
import traceback
import types

sys.argv = [sys.argv[0]]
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
from kioku.custom.bars import pagemoves, tabbar  # noqa: E402
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import deckfacts, deckfind, deckmenu, deckscreen, inplace, keepplace, listscreen, nextdeck  # noqa: E402
from kioku.custom.decks import pagelook  # noqa: E402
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
inplace.view.off, inplace.view.lost, deckscreen._Screen.pending = set(), {}, -1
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
        mw._selectedDeck()  # (as main.py's _overviewState)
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
