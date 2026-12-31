"""-134: the arrow of Remaining Time's box, once the box was swiped off from the bottom of the page: at the bottom too, where
the box's lower end was. From higher up it stays level with the box's middle. And what the box does at the screen's side.

    python3 t134.py        (needs KIOKU_APP and KIOKU_REAL)
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import rtaddon  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env()
import aqt  # noqa: E402

from kioku.custom.bars import barstyle, floating  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, *more):  # noqa: ANN001, ANN002
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        FAILS.append(name)


# --- what Python keeps --------------------------------------------------------------------------------
ADDON = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
sys.path.insert(0, os.path.dirname(ADDON))
store: dict = {}
env.mw.addonManager = types.SimpleNamespace(
    getConfig=lambda name: store.get(name), writeConfig=lambda name, conf: store.update({name: conf}),
    addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)})
aqt.mw = None
from rt_rwkv import barplace, config  # noqa: E402

aqt.mw = env.mw
barplace.keep_away("right:100")
now = config.get()
check("the arrow at the bottom is kept: 100", (now["bar_away"], now["bar_away_y"]) == ("right", 100), now["bar_away_y"])
barplace.keep_away("right:400")
check("... and nothing past it", config.get()["bar_away_y"] == 100, config.get()["bar_away_y"])

# --- the kit's word to the page -------------------------------------------------------------------------
barstyle.capsule = lambda: True
rtbox.joins = lambda: True
KIT = rtbox.css()

# --- the page ---------------------------------------------------------------------------------------------
JS = rtaddon.bar_js(ADDON)
CSS = open(os.path.join(ADDON, "web", "bar.css"), encoding="utf-8").read()
ROOMY = open(os.path.join(os.path.dirname(HERE), "custom", "web", "review", "roomy.js"), encoding="utf-8").read()
CONF = {**json.load(open(os.path.join(ADDON, "config.json"), encoding="utf-8")), "bar_snap": True}
HELP = """
window.sent = []; window.pycmd = (m) => { sent.push(m); };
window.show = (conf) => { const now = Date.now() / 1000; rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9,
  done: 96, counts: [12, 3, 148], card_shown_at: now - 4, segments: [[10, 'rev', 3]], pace: 9.4, retention: .91, pred: .88}, conf); };
window.wait = (ms) => new Promise(r => setTimeout(r, ms));
window.fire = (el, type, x, y) => { const e = new Event(type, {bubbles: true, cancelable: true}), p = [{clientX: x, clientY: y}];
  e.touches = type === 'touchend' || type === 'touchcancel' ? [] : p; e.changedTouches = p; el.dispatchEvent(e); };
// from the middle of sel by each step's (dx, dy) in ms, the finger down all the while
window.drag = async (sel, steps) => { const el = document.querySelector(sel), r = el.getBoundingClientRect();
  let x = r.left + r.width / 2, y = r.top + r.height / 2; fire(el, 'touchstart', x, y);
  for (const [dx, dy, ms] of steps) { const n = Math.max(2, Math.round(ms / 16)), x0 = x, y0 = y;
    for (let i = 1; i <= n; i++) { await wait(16); x = x0 + dx * i / n; y = y0 + dy * i / n; fire(el, 'touchmove', x, y); } }
  fire(el, 'touchend', x, y); await wait(450); };
window.state = () => { const e = document.getElementById('rt-bar'), box = (n) => { const r = e.querySelector(n).getBoundingClientRect();
    return {l: r.left, r: r.right, t: r.top, b: r.bottom, mid: (r.top + r.bottom) / 2}; };
  return {away: e.classList.contains('rt-away'), tab: box('.rt-tab'), row: box('.rt-row'), sent: sent.splice(0), h: innerHeight,
          y: rtBar.conf.bar_away_y}; };
"""


async def page(browser, w, h, conf, style="", kit="", cls=""):  # noqa: ANN001
    pg = await browser.new_page(viewport={"width": w, "height": h}, has_touch=True)
    pg.on("pageerror", lambda e: check("no script error", False, str(e)))
    await pg.set_content(f"<html class='{cls}' style='{style}'><head><style>{CSS}</style><style>{kit}</style><style>body{{margin:0}}</style>"
                         "</head><body class=card><div id=qa>Card</div></body></html>")
    await pg.add_script_tag(content=HELP)
    await pg.evaluate(JS)
    await pg.evaluate("(c) => { show(c); sent.length = 0; }", {**CONF, **conf})
    await pg.wait_for_timeout(60)
    return pg


def at(region, height):  # noqa: ANN001
    return {"bar_region": region, "bar_region_landscape": region, "column_vertical": height, "column_vertical_landscape": height}


async def swiped(browser, w, h):  # noqa: ANN001
    size = f"{w}x{h}: "
    # the phone's top inset, and the screen going on behind the answer bar
    style = "--kioku-safe-top:69px;--kc-out-b:100px" if w < h else "--kc-out-b:80px"

    async def off(conf, steps):  # noqa: ANN001
        pg = await page(browser, w, h, conf, style)
        before = await pg.evaluate("state()")
        await pg.evaluate("(s) => drag('.rt-row', s)", steps)
        return pg, before["row"], await pg.evaluate("state()")

    for side, out in (("right", 60), ("left", -60)):
        low = at(f"{side}-column", 95)
        for how, steps in (("flung off", [(out, 0, 90)]), ("flung off a little upwards", [(out, -30, 90)]),
                           ("pushed off slowly", [(1.6 * out, 0, 400)])):
            pg, box, s = await off(low, steps)
            check(f"{size}{side}, at the bottom, {how}: the arrow's lower end is where the box's was",
                  s["away"] and abs(s["tab"]["b"] - box["b"]) < 1 and s["y"] == 100, s, box)
            if how == "flung off":
                check(f"{size}{side}: Python hears it, and where the arrow is drawn",
                      s["sent"][0] == f"rt_rwkv:away:{side}:100" and s["sent"][1:] == [f"rt_rwkv:tab:{round(100 * s['tab']['mid'] / h)}"], s)
                await pg.evaluate("drag('.rt-tab', [[0, 1, 40]])")
                sent = (await pg.evaluate("state()"))["sent"]
                await pg.evaluate("(c) => show(c)", {**CONF, **low, "bar_away_y": 100})
                await pg.wait_for_timeout(260)
                back = await pg.evaluate("state()")
                check(f"{size}{side}: a tap brings the box back to where it was", sent[0].startswith("rt_rwkv:away::")
                      and not back["away"] and all(abs(back["row"][k] - box[k]) < 1.5 for k in "lrtb"), sent, back, box)
            await pg.close()
        pg, box, s = await off(at(f"{side}-column", 50), [(out, 0, 90)])
        check(f"{size}{side}, in the middle: level with the box's middle, as before",
              s["away"] and abs(s["tab"]["mid"] - box["mid"]) < h / 100 + 1 and s["y"] < 95, s, box)
        await pg.close()
        # carried up from the bottom and off the screen there; carried down to the bottom and off
        up = -(h * .45)
        pg, box, s = await off(low, [(0, up, 200), (1.6 * out, 0, 300)])
        check(f"{size}{side}, carried up first: where it was let go", s["away"] and abs(s["tab"]["mid"] - (box["mid"] + up)) < h / 100 + 1, s, box)
        await pg.close()
        down = h / 2 - (box["b"] - box["t"]) / 2 - 8
        pg, box, s = await off(at(f"{side}-column", 50), [(0, down, 200), (1.6 * out, 0, 300)])
        check(f"{size}{side}, carried down to the bottom and off: at the bottom", s["away"] and abs(s["tab"]["b"] - (h - 8)) < 1 and s["y"] == 100, s)
        await pg.close()
    # one line along the bottom
    pg, box, s = await off(at("bottom-right", 50), [(60, 0, 90)])
    check(size + "a line at the bottom: at the bottom", s["away"] and abs(s["tab"]["b"] - box["b"]) < 1, s, box)
    await pg.close()
    # the arrow moved along the edge
    pg = await page(browser, w, h, {**at("right-column", 50), "bar_away": "right", "bar_away_y": 50}, style)
    await pg.evaluate("(h) => drag('.rt-tab', [[0, h, 200]])", h)
    s = await pg.evaluate("state()")
    check(size + "the arrow dragged all the way down: kept as the bottom", s["y"] == 100 and abs(s["tab"]["b"] - (h - 8)) < 1, s)
    await pg.evaluate("drag('.rt-tab', [[0, -40, 120]])")
    s2 = await pg.evaluate("state()")
    check(size + "... and from there it follows the finger at once", abs(s["tab"]["t"] - 40 - s2["tab"]["t"]) < h / 100 + 1, s, s2)
    await pg.close()


async def small(browser):  # noqa: ANN001
    """A thumb's flick goes up a little: also a box that is hardly higher than that stays at the bottom."""
    for name, conf in (("one field", {**at("right-column", 95), "bar_fields": ["left"]}),
                       ("two fields", {**at("right-column", 95), "bar_fields": ["left", "eta"]}), ("a line", at("bottom-right", 50))):
        for up in (20, 40):
            pg = await page(browser, 462, 791, conf, "--kioku-safe-top:69px;--kc-out-b:135px")
            box = (await pg.evaluate("state()"))["row"]
            await pg.evaluate("(up) => drag('.rt-row', [[80, -up, 100]])", up)
            s = await pg.evaluate("state()")
            check(f"{name}, flicked off {up} px upwards: at the bottom", box["b"] - box["t"] < 100 and s["away"] and s["y"] == 100, s, box)
            await pg.close()


async def lowest(browser):  # noqa: ANN001
    """As low as the settings keep it, a short box ends a little higher on a tall page."""
    for up in (0, 20, 40):
        conf = {**at("right-column", 95), "bar_fields": ["left"]}
        pg = await page(browser, 518, 1085, conf, "--kioku-safe-top:69px;--kc-out-b:40px")
        box = (await pg.evaluate("state()"))["row"]
        await pg.evaluate("(up) => drag('.rt-row', [[80, -up, 100]])", up)
        s = await pg.evaluate("state()")
        check(f"a line's height, {1085 - box['b']:.0f} px over a tall page's end, flicked off {up} px upwards: at the bottom", s["away"] and s["y"] == 100, s, box)
        await pg.close()


async def island(browser):  # noqa: ANN001
    """On its side, the Dynamic Island at the arrow's side, a tall answer bar: no room for the arrow under the island."""
    sides = "--kioku-safe-left:69px;--kioku-safe-right:69px;"
    for side, out in (("right", 80), ("left", -80)):
        for name, under in (("the usual answer bar", 73), ("Extra Large", 90), ("the counts above", 101)):
            h = 462 - 51 - under
            pg = await page(browser, 1002, h, at(f"{side}-column", 95), f"{sides}--kc-out-t:51px;--kc-out-b:{under}px")
            await pg.evaluate("(s) => { window.kcSide = s; }", side)
            await pg.evaluate("(out) => drag('.rt-row', [[out, 0, 90]])", out)
            s = await pg.evaluate("state()")
            check(f"the island at the {side}, {name}: at the bottom, not at the top", s["away"] and s["y"] == 100 and abs(s["tab"]["b"] - (h - 8)) < 1, s)
            # a tap that slips doesn't send it to the top, nor does a look upwards; far enough up it goes
            for what, steps in (("slips 9 px down", [(0, 9, 40)]), ("goes up 40 px and back", [(0, -40, 100), (0, 40, 100)]), ("slips 9 px up", [(0, -9, 40)])):
                await pg.evaluate("(s) => drag('.rt-tab', s)", steps)
                s = await pg.evaluate("state()")
                near = 10 if what == "slips 9 px up" else 1
                check(f"... a finger on it {what}: still there", s["away"] and s["tab"]["b"] > h - 8 - near and (near > 1 or s["y"] == 100), s)
            await pg.evaluate("(h) => drag('.rt-tab', [[0, -.7 * h, 150]])", h)
            top = await pg.evaluate("state()")
            await pg.evaluate("([y0, y1]) => drag('.rt-tab', [[0, y1 - y0, 200]])", [top["tab"]["mid"], h - 36])
            s = await pg.evaluate("state()")
            check("... dragged up it goes above the island, and down again to the bottom", top["tab"]["b"] < h / 2 and s["y"] == 100 and abs(s["tab"]["b"] - (h - 8)) < 1, top, s)
            await pg.set_viewport_size({"width": 462, "height": 791})
            await pg.wait_for_timeout(500)
            s = await pg.evaluate("state()")
            check("... and turned upright too", s["y"] == 100 and abs(s["tab"]["b"] - 783) < 1, s)
            await pg.close()
        # higher up it still keeps clear of the island
        pg = await page(browser, 1002, 338, {**at(f"{side}-column", 50), "bar_away": side, "bar_away_y": 50}, f"{sides}--kc-out-t:51px;--kc-out-b:73px")
        s = await pg.evaluate("(s) => { window.kcSide = s; rtBar.replace(); return state(); }", side)
        check(f"the island at the {side}, in the middle: clear of it, as before", s["tab"]["b"] < 180 - 63 or s["tab"]["t"] > 180 + 63, s)
        await pg.close()
        # part of the answer bar it stands 40 px in, on a wide page: a flick takes it off there too
        other = "left" if side == "right" else "right"
        pg = await page(browser, 1002, 338, at(f"{side}-column", 95), f"{sides}--kc-out-t:51px;--kc-out-b:73px", KIT, "kc-float")
        box = await pg.evaluate("([side, other]) => { window.kcSide = other; document.documentElement.setAttribute('data-kc-join', side);"
                                " rtBar.replace(); return state(); }", [side, other])
        await pg.evaluate("(out) => drag('.rt-row', [[out, 0, 90]])", out)
        s = await pg.evaluate("state()")
        check(f"joined at the {side}, {min(box['row']['l'], 1002 - box['row']['r']):.0f} px in: a flick takes it off", s["away"] and s["y"] == 100, s, box)
        await pg.close()
        # and as one line all along the answer bar, where it starts on a phone on its side
        for turned in (side, other):
            pg = await page(browser, 1002, 338, at("bottom-center", 50), f"{sides}--kc-out-t:51px;--kc-out-b:73px", KIT, "kc-float")
            box = await pg.evaluate("(turned) => { window.kcSide = turned; document.documentElement.setAttribute('data-kc-join', 'line');"
                                    " rtBar.replace(); return state(); }", turned)
            await pg.evaluate("(out) => drag('.rt-row', [[out, 0, 90]])", out)
            s = await pg.evaluate("state()")
            check(f"one line from {box['row']['l']:.0f} to {box['row']['r']:.0f}, flicked to the {side}, the island at the {turned}: off, and at the bottom",
                  s["away"] and s["y"] == 100, s, box)
            await pg.close()


async def round_it(browser):  # noqa: ANN001
    """What else is at the bottom of the page, or calls the box back."""
    low = at("left-column", 95)
    # both bars away: a tap near the page's end brings them back, but not one on the arrow
    pg = await page(browser, 462, 961, {**low, "bar_away": "left", "bar_away_y": 100}, "--kioku-safe-top:69px;--kc-out-b:40px", KIT, "kc-float")
    await pg.add_script_tag(content=ROOMY)
    await pg.evaluate("kcBars({top: true, bottom: true, mode: 'both'}); sent.length = 0;")
    await pg.touchscreen.tap(200, 940)
    check("both bars away: a tap at the bottom brings them back", await pg.evaluate("sent.splice(0)") == ["kc-bars:peek"])
    for part in (.15, .5, .85):
        await pg.evaluate("(c) => { if (rtBar.tab) { rtBar.tab.kept = null; } show(c); sent.length = 0; }", {**CONF, **low, "bar_away": "left", "bar_away_y": 100})
        tab = (await pg.evaluate("state()"))["tab"]
        await pg.touchscreen.tap(8, tab["t"] + part * (tab["b"] - tab["t"]))
        await pg.wait_for_timeout(60)
        sent = await pg.evaluate("sent.splice(0)")
        check(f"... one on the arrow brings back the box alone ({part:.0%} down it)", len(sent) == 1 and sent[0].startswith("rt_rwkv:away::"), sent, tab)
    await pg.close()
    # Bar Style or Pages Behind the Capsules changed with the card on the screen
    pg = await page(browser, 462, 791, {**low, "bar_away": "left", "bar_away_y": 100}, "--kioku-safe-top:69px", KIT, "kc-float")
    await pg.evaluate(floating._page_js((True, 76, 135, 462, False)))
    first = (await pg.evaluate("rtBar.replace(), state()"))["tab"]
    await pg.evaluate(floating._page_js((False, 0, 0, 1, False)))
    then = (await pg.evaluate("rtBar.replace(), state()"))["tab"]
    check("the page ends at the answer bar from now on: the arrow stays at the bottom", abs(first["b"] - 783) < 1 and abs(then["b"] - 783) < 1, first, then)
    await pg.close()
    # swiped off, and at once back by Kioku's swipe from the left edge
    pg = await page(browser, 462, 791, low, "--kioku-safe-top:69px;--kc-out-b:135px")
    await pg.evaluate("drag('.rt-row', [[-80, 0, 90]])")
    late = await pg.evaluate("(c) => { show(c); return state(); }", {**CONF, **low})
    check("an update made before it went off doesn't bring it back", late["away"], late)
    words: list = []
    rt = types.SimpleNamespace(config=types.SimpleNamespace(get=lambda: {**CONF, "bar_away": "left", "bar_away_y": 100}),
                               addon=types.SimpleNamespace(bar=types.SimpleNamespace(hidden=False), tab_y=95, _away=words.append))
    from PyQt6.QtCore import QPointF

    from kioku.custom.input import touch

    keep = rtbox.addon, touch._front_window, aqt.mw
    rtbox.addon, touch._front_window = lambda: rt, lambda: None
    aqt.mw = types.SimpleNamespace(state="review", mapToGlobal=lambda p: QPointF(p), web=types.SimpleNamespace(
        height=lambda: 672, mapFromGlobal=lambda p: p, eval=words.append))
    took = rtbox.pulled_in(4, 650)
    rtbox.addon, touch._front_window, aqt.mw = keep
    check("the swipe from the edge: told to the page, then to the add-on", took and len(words) == 2 and words[1] == "", words)
    await pg.evaluate(words[0] if words else "0")
    now = await pg.evaluate("(c) => { show(c); return state(); }", {**CONF, **low})
    check("... and the box is back", not now["away"], now)
    await pg.close()


async def main() -> None:
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        await asyncio.gather(*(swiped(browser, w, h) for w, h in ((462, 700), (462, 860), (1002, 330))))
        await asyncio.gather(small(browser), lowest(browser), island(browser), round_it(browser))
        # kept as the bottom, it is the bottom of a page of any height, a computer's or a tablet's too
        for h in (500, 900, 1300):
            pg = await page(browser, 964, h, {**at("right-column", 95), "bar_away": "right", "bar_away_y": 100})
            s = await pg.evaluate("state()")
            check(f"a page {h} high: 8 px from its end", abs(s["tab"]["b"] - (h - 8)) < 1, s)
            await pg.close()
        # part of the answer bar's capsule, at the bottom
        pg = await page(browser, 462, 700, at("right-column", 95), "--kioku-safe-top:69px;--kc-out-b:100px", KIT, "kc-float")
        await pg.evaluate("document.documentElement.setAttribute('data-kc-join', 'right')")
        box = (await pg.evaluate("state()"))["row"]
        await pg.evaluate("drag('.rt-row', [[60, 0, 90]])")
        s = await pg.evaluate("state()")
        check("joined to the answer bar: at the bottom too", box["b"] > 699 and s["away"] and s["y"] == 100 and abs(s["tab"]["b"] - 692) < 1, s, box)
        await pg.close()
        # the pages end at the answer bar (Bar Style › Classic): the screen's round corner isn't theirs
        pg = await page(browser, 462, 700, {**at("right-column", 95), "bar_away": "right", "bar_away_y": 100}, "--kioku-safe-top:69px", KIT)
        s = await pg.evaluate("state()")
        check("a page that ends at the answer bar: at the bottom too", abs(s["tab"]["b"] - 692) < 1, s)
        await pg.close()
        await browser.close()


asyncio.run(main())
print(f"{len(FAILS)} of {N[0]} failed: {FAILS}" if FAILS else f"{N[0]} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
