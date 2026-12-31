"""-102: the Remaining Time box's arrow is at the very edge of the screen, with the kit's own styles for the box on the page
(rtbox.css), with those of -100 and -101 too (the add-on is installed over them), clear of the round corners and the island."""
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
from aqt.qt import QPointF  # noqa: E402

from kioku.custom.bars import barstyle  # noqa: E402
from kioku.custom.input import touch  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402
from kioku.custom.system import builtin  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


ADDON = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
read = lambda *p: open(os.path.join(ADDON, *p), encoding="utf-8").read()  # noqa: E731
JS, CSS, CONF = rtaddon.bar_js(ADDON), read("web", "bar.css"), json.loads(read("config.json"))
manifest = json.loads(read("manifest.json"))
check("a hand-installed copy is newer than the one in -100 and -101, and stays", manifest["mod"] > 1798230000
      and not builtin._older(manifest, {"mod": 1798230000, "build": "x"}))

barstyle.capsule = lambda: True
rtbox.joins = lambda: True
now = rtbox._capsule_css()
old = now.replace(":not(.rt-col):not(.rt-away)", ":not(.rt-col)")
check("the kit's rules for a strip leave the tab out", old != now and "rt-away" in now)

HELP = """
window.sent = []; window.pycmd = (m) => { sent.push(m); };
window.show = (conf) => { const now = Date.now() / 1000; rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9,
  done: 96, counts: [12, 3, 148], card_shown_at: now - 4, segments: [], pace: 9.4, retention: .91, pred: .88}, conf); };
window.turn = (o) => Object.defineProperty(window, 'orientation', {value: o, configurable: true});
window.tab = () => { const r = document.querySelector('.rt-tab').getBoundingClientRect();
  return {l: r.left, r: innerWidth - r.right, t: r.top, b: r.bottom, w: r.width, h: innerHeight, sent: sent.splice(0)}; };
"""


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        errs = []
        for w, h in ((1002, 462), (1002, 330), (462, 1002)):
            land = w > h
            over, under = (62, 70) if h == 330 else (0, 0)  # the page between the bars, the screen going on behind them
            for kit, css in (("as before", old), ("this kit", now)):
                pg = await browser.new_page(viewport={"width": w, "height": h})
                pg.on("pageerror", lambda e: errs.append(str(e)))
                safe = ("--kioku-safe-left:69px;--kioku-safe-right:69px" if land else "--kioku-safe-top:69px")
                await pg.set_content(f"<html style='{safe};--kc-out-t:{over}px;--kc-out-b:{under}px'><head><style>{CSS}</style>"
                                     f"<style>{css}</style></head><body class=card><div id=qa>Card</div></body></html>")
                await pg.add_script_tag(content=HELP)
                await pg.evaluate(JS)
                for o in ((90, -90) if land else (0,)):
                    for side in ("left", "right"):
                        for at in (5, 40, 50, 60, 77, 95):
                            for join in ("", "line", side):
                                await pg.evaluate("([o, j]) => { turn(o); const d = document.documentElement;"
                                                  " j ? d.setAttribute('data-kc-join', j) : d.removeAttribute('data-kc-join'); }", [o, join])
                                await pg.evaluate("(c) => show(c)", {**CONF, "bar_tuck": True, "bar_away": side, "bar_away_y": at})
                                s = await pg.evaluate("tab()")
                                name = f"{w}x{h} {kit}, turned {o}, {side}, {at} %, joined '{join}': "
                                top, bottom, high = s["t"] + over, s["b"] + over, h + over + under
                                gap = s["l"] if side == "left" else s["r"]
                                island = land and (o == 90) == (side == "left")
                                bad = []
                                if abs(gap) > .5 or not 18 <= s["w"] <= 30:
                                    bad.append("not at the edge")
                                if top < 47.5 or bottom > high - 47.5 or s["t"] < 7.5 or s["b"] > h - 7.5:
                                    bad.append("in a corner")
                                if island and bottom > high / 2 - 74 and top < high / 2 + 74:
                                    bad.append("under the island")
                                if not island and at in (40, 50, 60) and abs((s["t"] + s["b"]) / 2 - h * at / 100) > 1:
                                    bad.append("moved for nothing")
                                if bad:
                                    check(name + ", ".join(bad), False, s)
                await pg.close()
                check(f"{w}x{h}, {kit}: at the edge, clear of corners and island", not failed)
        pg = await browser.new_page(viewport={"width": 1002, "height": 462})
        await pg.set_content(f"<html style='--kioku-safe-left:69px'><head><style>{CSS}</style></head><body><div id=qa></div></body></html>")
        await pg.add_script_tag(content=HELP + "turn(90);")
        await pg.evaluate(JS)
        await pg.evaluate("(c) => { sent.length = 0; show(c); }", {**CONF, "bar_tuck": True, "bar_away": "left", "bar_away_y": 50})
        s = await pg.evaluate("tab()")
        y = round(100 * (s["t"] + s["b"]) / 2 / 462)
        check("moved off the island: Kioku hears where it is, once", s["sent"] == [f"rt_rwkv:tab:{y}"] and abs(y - 50) > 15, s)
        check("no script error", not errs, errs)
        await browser.close()
        return y


y = asyncio.run(main())
rtconf = types.SimpleNamespace(get=lambda: {**CONF, "bar_away": "left", "bar_away_y": 50})
back = []
rt = types.SimpleNamespace(config=rtconf, addon=types.SimpleNamespace(bar=types.SimpleNamespace(hidden=False), _away=back.append, tab_y=y))
aqt.mw = types.SimpleNamespace(state="review", mapToGlobal=lambda p: QPointF(p),
                               web=types.SimpleNamespace(height=lambda: 393, mapFromGlobal=lambda p: p, eval=lambda js: None))
rtbox.addon, touch._front_window = lambda: rt, lambda: None
check("a swipe from the edge there brings the box back", rtbox.pulled_in(4, 393 * y / 100) and back == [""])
check("... and not where it was saved", not rtbox.pulled_in(4, 393 * .5) and back == [""])
del rt.addon.tab_y
check("an older add-on: by what is saved", rtbox.pulled_in(4, 393 * .5))
print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
