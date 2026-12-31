"""-91: the review of the whole project. The quiet sync waits and stops (autosync), a clock that counts sleep
(clock), Preferences not kept over a sync (prefskeep), taps in number boxes (nopad), the slider under a scroll
(controls.Slider), text left alone by Smaller Gaps (cardspace), slow deck taps, a deck's sheet and the background's
two themes (pagelook, deckskin), a tap on a cloze (gestures), Session Progress (bottombar), and Remaining Time's
estimate over 400 reviews and its finished sessions. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t91.py
"""
import asyncio
import importlib
import json
import os
import random
import re
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(HERE), "addons"))
import pageparts  # noqa: E402
import paths  # noqa: E402
import sync138  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False, settings={"swipe_grade_asked": True})
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QCursor, QEvent, QMouseEvent, QPoint, QPointF, QSpinBox, Qt, QVBoxLayout, QWidget  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku  # noqa: E402
import kioku.custom as kit  # noqa: E402
from kioku.custom.core import clock  # noqa: E402
from kioku.custom.decks import deckmenu, pagelook  # noqa: E402
from kioku.custom.input import gestures, nopad  # noqa: E402
from kioku.custom.review import bottombar, cardpage, cardspace  # noqa: E402
from kioku.custom.settings import prefskeep  # noqa: E402
from kioku.custom.system import autosync  # noqa: E402

# --- the quiet sync on leaving --------------------------------------------------------------------------------
State = Qt.ApplicationState
calls, held, ops = [], [], []


class Op:
    """aqt's QueryOp, its end given by hand."""

    def __init__(self, *, parent, op, success):
        self.op, self.success = op, success
        ops.append(self)

    def failure(self, fn):
        self.fail = fn
        return self

    def run_in_background(self):
        self.out = self.op(aqt.mw.col)


import aqt.operations  # noqa: E402

real_op, real_mw, real_now = aqt.operations.QueryOp, aqt.mw, clock.now
aqt.operations.QueryOp = Op
out = types.SimpleNamespace(NO_CHANGES=0, required=0, remote_collection_changed=False, host_number=1, new_endpoint="")
aqt.mw = types.SimpleNamespace(
    state="review", can_auto_sync=lambda: True, progress=types.SimpleNamespace(busy=lambda: False), _background_op_count=0,
    media_syncer=types.SimpleNamespace(is_syncing=lambda: False), _refresh_after_sync=None,
    _sync_collection_and_media=lambda after: calls.append("anki"),
    col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: 1), abort_sync=lambda: calls.append("abort"),
                              sync_collection=lambda auth, media: calls.append("quiet") or out),
    pm=types.SimpleNamespace(sync_auth=lambda: "AUTH", set_host_number=lambda n: None, meta=real_mw.pm.meta))
sync138.answers(aqt.mw)  # (-138: it is asked first whether there is anything to sync; there is)
autosync._hold = held.append
autosync.online = lambda: True
check("the wait leaves iOS's 30 seconds room for the sync", 5_000 <= autosync.LEAVE_MS <= 15_000)
autosync.LEAVE_MS = 150


def go():
    autosync._app_state(State.ApplicationInactive)
    autosync._app_state(State.ApplicationSuspended)


def come():
    autosync._app_state(State.ApplicationInactive)
    autosync._app_state(State.ApplicationActive)


go()
check("just left: nothing synced yet, the background time asked for", calls == [] and held == [True], (calls, held))
come()
QTest.qWait(250)
check("back at once: no sync at all, and the background time given back", calls == [] and held == [True, False], (calls, held))
held.clear()
go()
go()
QTest.qWait(250)
check("stayed away: one quiet sync", calls == ["quiet"] and held.count(False) == 0, (calls, held))
come()
check("back while it runs: it is stopped", calls == ["quiet", "abort"], calls)
come()
check("... once", calls == ["quiet", "abort"], calls)
ops[-1].fail(RuntimeError("interrupted"))
QTest.qWait(autosync.SETTLE_MS + 100)
check("... and no other sync follows in the middle of things", calls == ["quiet", "abort"] and held[-1] is False
      and not autosync._state.attention and not autosync._state.running, (calls, autosync._state))
calls.clear()
go()
QTest.qWait(250)
ops[-1].fail(RuntimeError("network"))
check("one that failed by itself is still made up for", autosync._state.attention)
autosync._state.attention = False

# the clock
if sys.platform != "win32":
    seen = []
    real_get = time.clock_gettime
    clock.time.clock_gettime = lambda which: seen.append(which) or real_get(which)
    clock.now()
    clock.time.clock_gettime = real_get
    check("time away is read off the clock that counts sleep", seen == [time.CLOCK_MONOTONIC], seen)
ticks = [1000.0]
clock.now = lambda: ticks[0]
aqt.mw.state = "deckBrowser"
calls.clear()
aqt.mw.col.db.scalar = lambda q: 0
autosync._state.left = None
go()
ticks[0] += 6 * 60
come()
QTest.qWait(autosync.SETTLE_MS + 150)
check("back after 6 minutes: Anki's sync", calls == ["anki"], calls)
clock.now = real_now
aqt.operations.QueryOp, aqt.mw = real_op, real_mw

# --- Preferences over a sync ----------------------------------------------------------------------------------
bg = types.ModuleType("kioku.background")
bg.refresh = lambda mw: None
sys.modules["kioku.background"] = kioku.background = bg
first = env.preferences()
first.reject()
env.settle()
aqt.dialogs._dialogs["Preferences"][1] = None
prefskeep.drop()
prefskeep.install()
col = env.mw.col


def prefs():
    p = aqt.dialogs.open("Preferences", env.mw)
    env.settle()
    return p


p = prefs()
p.reject()
env.settle()
check("closed as usual: kept", prefskeep.kept() is p)
p = prefs()
gui_hooks.sync_will_start()
got = col.get_preferences()
got.scheduling.learn_ahead_secs = 3300
col.set_preferences(got)  # (as if it came down)
gui_hooks.sync_did_finish()
p.reject()
env.settle()
check("open during a sync: not kept", prefskeep.kept() is None)
q = prefs()
check("... so the next one shows what came down", q.form.lrnCutoff.value() == 55, q.form.lrnCutoff.value())

# --- the slider -----------------------------------------------------------------------------------------------
tab = q.kioku_phone
kit.config.save({"tone_level": 60, "tone_sun": True})
tab.go("Appearance")
env.settle()
slider = tab.widgets["tone_level"]
slider.set_value(60)
chosen = []
slider.released.connect(chosen.append)


def finger(what, x, y=20.0):
    """What reaches the slider itself (past the page's scroller, which holds a press for a moment)."""
    up = Qt.MouseButton.NoButton if what == QEvent.Type.MouseButtonRelease else Qt.MouseButton.LeftButton
    slider.event(QMouseEvent(what, QPointF(x, y), QPointF(x, y), Qt.MouseButton.LeftButton, up, Qt.KeyboardModifier.NoModifier))


from kioku.custom.settings import painting  # noqa: E402

FAR = -16777215.0  # (where QScroller lets go of what it takes the touch from)
finger(QEvent.Type.MouseButtonPress, slider.width() * .4)
check("(the finger moved the picture)", bool(painting.shade))
finger(QEvent.Type.MouseButtonRelease, FAR, FAR)
env.settle()
check("a scroll that began on Light to Dark: nothing chosen", chosen == [] and slider.value() == 60 and kit.config.value("tone_level") == 60
      and kit.config.value("tone_sun") is True and not painting.shade, (chosen, slider.value(), kit.config.value("tone_level"), kit.config.value("tone_sun")))
finger(QEvent.Type.MouseButtonPress, slider.width() * .5)
finger(QEvent.Type.MouseMove, -30)
finger(QEvent.Type.MouseButtonRelease, -30)
env.settle()
check("a finger that slides off its end still chooses", chosen == [0] and kit.config.value("tone_level") == 0, (chosen, kit.config.value("tone_level")))
q.reject()
env.settle()

# --- number boxes ---------------------------------------------------------------------------------------------
host = QWidget(env.mw)
box = QSpinBox()
QVBoxLayout(host).addWidget(box)
host.resize(300, 200)
host.show()
host.activateWindow()
env.settle()
let_go = []
box.clearFocus = lambda: let_go.append(1)
QCursor.setPos(host.mapToGlobal(QPoint(290, 190)))
nopad._focus_changed(None, box)
check("a box focused by its window: no pad", let_go == [1])
QCursor.setPos(box.mapToGlobal(box.rect().center()))
nopad._focus_changed(None, box)
check("a box focused as the finger lifts from it (iOS): the pad stays", let_go == [1])
host.deleteLater()

# --- Smaller Gaps ---------------------------------------------------------------------------------------------
tight = cardspace.tighten


def plain(html):
    return re.sub(r"<span class=kc-gap>(.*?)</span>", r"\1", html, flags=re.S)


shown = tight("Severe acidosis if<br><br>pH < 7.0")
check("a bare < stays in the card", shown.endswith("pH < 7.0") and "kc-gap" in shown, shown)
for eq in (r"\[ a <br><br> b \]", r"\( a <br><br> b \)"):
    shown = tight(f"x<br><br>{eq}<br><br>y")
    check(f"an equation as it was: {eq}", eq in shown and shown.count("kc-gap") == 2, shown)
random.seed(91)
bits = ["<br>", "<br/>", "<", ">", "\\[", "\\]", "\\(", "\\)", "\\", "a ", "&nbsp;", "<b>", "</b>", "<div>", "</div>", "<!--", "-->",
        "<pre>", "</pre>", "< 5", "\n", "<img src='x'>"]
odd = next((x for x in ("".join(random.choices(bits, k=random.randint(1, 14))) for _ in range(20000)) if plain(tight(x)) != x), None)
check("20,000 odd pieces of HTML: nothing lost", odd is None, odd)

# --- Remaining Time -------------------------------------------------------------------------------------------
aqt.mw = None  # (the add-on itself isn't started)
E_, S, TR, H_, T, A_, R_ = (importlib.import_module("rt_rwkv." + m) for m in (
    "estimate", "session", "tracker", "histories", "timefit", "averages", "rwkv"))
aqt.mw = real_mw
now, rows, firsts, ids = time.time(), [], {}, []
for day in range(40):
    at = now - (40 - day) * 86400
    for i in range(150):
        at += 10
        new = random.random() < .12 or not ids
        cid = len(ids) + 1 if new else random.choice(ids)
        if new:
            ids.append(cid)
        ease = 1 if random.random() < .12 else 3
        rid = int(at * 1000) + i
        rows.append((rid, cid, ease, 1 if new else 20, int(1000 * min(60, random.lognormvariate(2.4 if ease == 1 else 2.0, .5))), 0 if new else 1))
        firsts.setdefault(cid, rid)
est = E_.Estimator(types.SimpleNamespace(state="review", col=None), types.SimpleNamespace())
est.trainer.model = T.train_from_revlog(rows, firsts)
hist = {}


def histories(col, cids):
    """Cards of low R were also the slower ones, as they are."""
    for c in cids:
        n = 3 + c % 6
        hist.setdefault(c, (n, n * (est.model.mu + .3 * (0.75 - (c >> 20) / 1000)), c % 4, 5 + c % 90))
    return {c: H_.History(*hist[c]) for c in cids}, {c: (6, 5) for c in cids}


est.histories.read = histories
for count in (300, 600, 1000, 2000):
    ranked = [(r, int(r * 1000) << 20 | k) for k, r in enumerate(sorted(random.uniform(.55, .95) for _ in range(count)))]
    pairs = R_.coming(R_.ranking_of(ranked, None), count, ())
    args = (S.Session(), (0, 0, count), dict(A_.DEFAULT_PRIORS), pairs, None, now, True)
    est.histories.forget_collection()
    got = est._by_model(*args)
    most, H_.MAX_SCORED_CARDS = H_.MAX_SCORED_CARDS, 10 ** 6
    est.histories.forget_collection()
    every = est._by_model(*args)
    H_.MAX_SCORED_CARDS = most
    check(f"{count} reviews: within 4% of scoring every card", abs(got / every - 1) < .04, f"{got / every - 1:+.1%}")
a, _ = H_.sample_cards(pairs)
b, _ = H_.sample_cards(R_.coming(R_.ranking_of(ranked[1:], pairs.ranking), count, ()))
check("the next answer reads hardly any new histories", len({c for c, _p in b} - {c for c, _p in a}) <= 1)

folder = tempfile.mkdtemp()
P_ = importlib.import_module("rt_rwkv.predictions")
TR.CURRENT_FILE, S.HISTORY_FILE, P_.PREDICTIONS_FILE = (os.path.join(folder, n) for n in ("c.json", "h.json", "p.json"))
cards = [types.SimpleNamespace(id=i, type=2, queue=2, timer_started=now, current_deck_id=lambda: 1, time_limit=lambda: 60000) for i in range(4)]


def session(leave_early):
    tr = TR.Tracker(lambda: 60, lambda c: .9)
    for i, card in enumerate(cards):
        tr.on_show_question(card)
        if leave_early and i == 3:
            break
        tr.loads.pressed()
        tr.on_answer(card, 3)
    tr.left_review()
    return tr


tr = session(True)
check("left with a card still to go: Partial", tr.session.summary()["finished"] is False)
tr = session(False)
check("the last card answered: Finished", tr.session.summary()["finished"] is True)
back = S.session_from_dict(json.loads(json.dumps(S.session_to_dict(tr.session))))
check("... also after a restart", back.finished is True)
tr.on_show_question(cards[0])
check("another card shown: not finished any more", tr.session.summary()["finished"] is False)

# --- the pages ------------------------------------------------------------------------------------------------
import screens84  # noqa: E402

LOOK = """() => { const c = e => getComputedStyle(e), n = s => c(document.querySelector(s)).color;
  return [c(document.documentElement).backgroundColor, n('a.deck')]; }"""


def lum(rgb):
    return sum(float(v) * w for v, w in zip(re.findall(r"[\d.]+", rgb)[:3], (.3, .59, .11)))


async def decks(p):
    pagelook._phone = lambda: True
    scr = screens84.Screens(False)
    browser = await paths.launch(p)
    ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("deckBrowser", ""), scr.decks()), 1)
    await pg.wait_for_timeout(300)
    f = screens84.frame_of(pg, "page")
    cdp = await ctx.new_cdp_session(pg)
    await f.evaluate("js => { (0, eval)(js); }", deckmenu.load_js())

    async def touch(kind, x=0.0, y=0.0):
        await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})

    async def sent():
        return [str(m) for _w, m in await pg.evaluate("window.__sent.splice(0)")]

    row = (await f.query_selector_all("tr.deck"))[0]
    did, at = await row.get_attribute("id"), await row.bounding_box()
    x, y = at["x"] + 150, at["y"] + at["height"] / 2
    for hold in (100, 370):
        await sent()
        await pg.wait_for_timeout(450)
        await touch("touchStart", x, y)
        await pg.wait_for_timeout(hold)
        await touch("touchEnd")
        await pg.wait_for_timeout(150)
        got = await sent()
        # (a slow machine can take longer than the 160 ms to the menu)
        check(f"a deck pressed for {hold} ms opens", f"open:{did}" in got or f"kcdk:hold:{did}" in got, got)
    await pg.wait_for_timeout(450)
    await touch("touchStart", x, y)
    await pg.wait_for_timeout(700)
    await touch("touchEnd")
    await pg.wait_for_timeout(150)
    got = await sent()
    check("held on: its menu, and the deck doesn't open", f"kcdk:hold:{did}" in got and f"open:{did}" not in got, got)

    async def pull(x, y, far):
        await sent()
        await touch("touchStart", x, y)
        for k in range(1, 11):
            await touch("touchMove", x, y + far * k / 10)
            await pg.wait_for_timeout(20)
        await touch("touchEnd")
        await pg.wait_for_timeout(200)
        return [m for m in await sent() if m == "kcsync"]

    await f.evaluate("d => kcDeck(d)", {"did": did, "how": "sheet", "name": "X", "counts": "", "cover": "",
                                       "rows": [{"text": "Rename", "group": "", "icon": "rename", "danger": False}]})
    await pg.wait_for_timeout(600)
    top = await pg.evaluate("document.querySelector('iframe[name=page]').getBoundingClientRect().top")
    sx, sy = await f.evaluate("(() => { const r = document.getElementById('kd-sheet').getBoundingClientRect(); return [r.left + r.width / 2, r.top + 30]; })()")
    got = await pull(sx, sy + top, 200)
    check("a deck's sheet dragged closed: no sync", got == [], got)
    await f.evaluate("(() => { const o = document.getElementById('kd-over'); if (o) o.remove(); })()")
    got = await pull(x, y, 200)
    check("the list pulled down: a sync, as before", got == ["kcsync"], got)

    page, text = await f.evaluate(LOOK)
    check("the deck list, light", lum(page) > 200 and lum(text) < 60, (page, text))
    await f.evaluate("() => { document.documentElement.classList.add('night-mode'); document.body.classList.add('night_mode', 'nightMode'); }")
    await pg.wait_for_timeout(300)
    page, text = await f.evaluate(LOOK)
    check("turned dark with the list on screen: dark under white", lum(page) < 70 and lum(text) > 180, (page, text))
    await browser.close()


JS = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web", "js")
CALLS = "<script>window.msgs = []; window.pycmd = m => msgs.push(m);</script>"


def read(*name):
    with open(os.path.join(JS, *name), encoding="utf-8") as file:
        return file.read()


async def review(p):
    browser = await paths.launch(p)
    pg = await browser.new_page(viewport={"width": 393, "height": 120})
    mw = types.SimpleNamespace(col=types.SimpleNamespace(conf={"timeLim": 0}))
    bar = bottombar.bottom_html(types.SimpleNamespace(mw=mw, card=None))
    await pg.set_content(f"<!doctype html><html><body>{CALLS}<script>{read('vendor', 'jquery.min.js')}</script>"
                         f"<script>{read('reviewer-bottom.js')}</script>{bar}</body></html>")

    async def left(counts):
        """The part of the line that shows, as a question comes with these counts."""
        spans = " + ".join(f"<span class={c}-count>{n}</span>" for c, n in zip(("new", "learn", "review"), counts))
        middle = f"<table><tr><td><button id=ansbut>Show Answer<span class=stattxt>{spans}</span></button></td></tr></table>"
        await pg.evaluate("m => showQuestion(m, 60)", middle)
        said = await pg.evaluate("document.querySelector('#kc-prog i').style.transform")
        return 100 + float(re.search(r"-?[\d.]+", said).group())

    line = [await left(c) for c in ((0, 3, 100), (0, 3, "…"), (0, 3, 50), (0, 0, 0))]
    check("Session Progress stays where it was while RWKV counts", line[1] == line[0] < 1, line)
    check("... and goes on with the number", 45 < line[2] < 55 and line[3] == 100, line)

    ctx = await browser.new_context(viewport={"width": 393, "height": 700}, has_touch=True, is_mobile=True)
    import aqt.reviewer

    wc = pageparts.part(aqt.reviewer.Reviewer.__new__(aqt.reviewer.Reviewer), cardpage, gestures)
    for name, style, want in (("Anki's [...]", "", ["kc-gesture:tap-question"]), ("a cloze made to be tapped", "cursor: pointer", [])):
        page = await ctx.new_page()
        await page.set_content(f"<!doctype html><html><head><meta name=viewport content='width=device-width'>{wc.head}</head><body class=card>{CALLS}"
                               f"<div id=qa><p>Treat with <span id=z class=cloze data-cloze='x' style='{style}'>[...]</span> now</p></div>"
                               f"<script>function _showQuestion() {{}} function _showAnswer() {{}}</script>{wc.body}</body></html>")
        await page.locator("#z").tap()
        await page.wait_for_timeout(150)
        got = [m for m in await page.evaluate("msgs") if "gesture" in m]
        check(f"a tap on {name}: {'shows the answer' if want else 'the card its own'}", got == want, got)
    await browser.close()


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        await asyncio.gather(decks(p), review(p))


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
