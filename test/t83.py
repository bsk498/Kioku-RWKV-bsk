"""-83: native touches (motion.py): press feedback, card fades, a scroll shadow, a Dark Mode
fade; a firmer haptic tick on Undo (gestures.py). Needs KIOKU_APP and KIOKU_REAL (ui39);
Playwright for the pages.

    python3 t83.py [shots-folder]
"""
import asyncio
import json
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.bars import covers, motion  # noqa: E402
from kioku.custom.input import haptics  # noqa: E402
from kioku.custom.core import assets, pages as kit_pages  # noqa: E402
import paths  # noqa: E402
from kioku.custom.settings import migrate, whatsnew  # noqa: E402

# --- settings ------------------------------------------------------------------------------
keys = ("press_shrink", "scroll_shadow", "theme_fade")
src = paths.settings_source()
check("three switches, on by default, each in Settings (-84: a row together)",
      all(custom.config.DEFAULTS[k] is True and k not in migrate.NO_ROW and f'"{k}"' in src for k in keys))
check("the card's fade: off by default (-88), still a choice", custom.config.DEFAULTS["card_fade"] is False and '"card_fade"' in src)
check("the haptics' rows", '"When a Card Turns"' in src and '"When You Answer or Undo"' in src)
order = custom.core.start.FEATURES
check("motion installed after corners", order.index("bars.motion") == order.index("bars.pagecolour") + 1)
check("Change Notes has -83", any(b.startswith("-83") for b, _ in whatsnew.WHATS_NEW))


# --- what goes into the pages -----------------------------------------------------------------
motion.install()


def made(name):
    cls = type(name, (), {})
    wc = type("WC", (), {"head": "", "body": ""})()
    kit_pages._dress(wc, cls())
    return wc


rev, top, other = made("Reviewer"), made("TopToolbar"), made("Previewer")
check("main pages and bars get the style and the script", "kc-motion-style" in rev.head
      and "kcMotion" in rev.body and "kc-motion-style" in top.head)
check("other pages left alone", other.head == "" and other.body == "")
check("the answer bar's buttons left out (they already shrink)", "button:not(#middle button):active" in assets.load("bars/motion.css"))


# --- apply: the pages shown now follow at once ---------------------------------------------------
class View:
    def __init__(self):
        self.js = []

    def eval(self, js):
        self.js.append(js)


class MW:
    web, toolbarWeb, bottomWeb = View(), View(), View()


saved = aqt.mw
aqt.mw = MW()
motion.apply()
sent = [aqt.mw.web.js, aqt.mw.toolbarWeb.js, aqt.mw.bottomWeb.js]
aqt.mw = saved
check("a flipped switch reaches the page and both bars", all(len(s) == 1 and "kcMotion" in s[0] for s in sent), sent)

# --- Dark Mode fade: only on iOS; off the phone set_theme runs as before ----------------------------
import aqt.main  # noqa: E402

calls = []
real = aqt.main.AnkiQt.set_theme
aqt.main.AnkiQt.set_theme = lambda self, *a, **k: calls.append(a) or "done"
covers.install()
wrapped = aqt.main.AnkiQt.set_theme
covers.install()
check("set_theme wrapped once", aqt.main.AnkiQt.set_theme is wrapped and wrapped._kc_by.startswith("kioku.custom.bars.covers."))
check("off the phone: no cover, set_theme runs and answers as before",
      wrapped(object(), 1) == "done" and calls == [(1,)] and covers._theme is None)
aqt.main.AnkiQt.set_theme = real

# --- haptics ---------------------------------------------------------------------------------
check("Undo ticks (firmer), answers tick (light)", hasattr(haptics, "_undone")
      and "initWithStyle_(style)" in open(haptics.__file__).read())
haptics._undone()  # off the phone: nothing, no error
check("off the phone: no tick, no error", haptics._generators == {})


# --- the pages, drawn -------------------------------------------------------------------------
async def pages():
    import paths
    from playwright.async_api import async_playwright

    script = assets.load("bars/motion.js", CONFIG={"press": True, "fade": True, "shadow": True})
    fake = """<script>
var queued = [];
window._queueAction = function (f) { queued.push(f); };
window._showQuestion = function (q) { queued.push(function () { document.getElementById('qa').innerHTML = q; }); };
window._showAnswer = function (a) { queued.push(function () { document.getElementById('qa').innerHTML = a; }); };
async function run() { while (queued.length) { queued.shift()(); await null; } }  // (a step each, as Anki's)
</script>"""
    out = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 393, "height": 600})
        pg = await ctx.new_page()
        await pg.set_content(f"<html><head><style>{assets.load("bars/motion.css")}</style></head><body style='margin:0'>"
                             f"<div id=qa></div><button id=b>Go</button><div id=middle><button id=m>Good</button></div>"
                             f"<div style='height:3000px'></div>{fake}<script>{script}</script></body></html>")
        out["classes"] = await pg.evaluate("document.documentElement.className")
        await pg.evaluate("_showQuestion('<p id=q>Q</p>'); run()")
        out["q"] = await pg.evaluate("document.getElementById('qa').className")
        await pg.evaluate("_showAnswer('<div><p id=q>Q</p><hr id=answer><p id=a1>A</p></div><p id=a2>B</p>'); run()")
        out["a"] = await pg.evaluate("[...document.querySelectorAll('#qa, #q, #a1, #a2')].map(e => e.className)")
        await pg.wait_for_timeout(400)
        out["opacity"] = await pg.evaluate("getComputedStyle(document.getElementById('a1')).opacity")
        cdp = await ctx.new_cdp_session(pg)
        await cdp.send("DOM.enable")
        await cdp.send("CSS.enable")
        doc = await cdp.send("DOM.getDocument")
        for sel in ("#b", "#m"):
            node = await cdp.send("DOM.querySelector", {"nodeId": doc["root"]["nodeId"], "selector": sel})
            await cdp.send("CSS.forcePseudoState", {"nodeId": node["nodeId"], "forcedPseudoClasses": ["active"]})
        out["scale"] = await pg.evaluate("[getComputedStyle(document.getElementById('b')).scale,"
                                         " getComputedStyle(document.getElementById('m')).scale]")
        out["top"] = await pg.evaluate("[document.documentElement.classList.contains('kc-scrolled'),"
                                       " !!document.getElementById('kc-scroll-shadow')]")
        await pg.evaluate("window.scrollTo(0, 400)")
        await pg.wait_for_timeout(350)
        out["down"] = await pg.evaluate("[document.documentElement.classList.contains('kc-scrolled'),"
                                        " getComputedStyle(document.getElementById('kc-scroll-shadow')).opacity]")
        if OUT:
            await pg.screenshot(path=os.path.join(OUT, "motion-scrolled.png"))
        await pg.evaluate("window.scrollTo(0, 0)")
        await pg.wait_for_timeout(350)
        out["back"] = await pg.evaluate("document.documentElement.classList.contains('kc-scrolled')")
        await pg.evaluate("kcMotion({press: false, fade: false, shadow: false})")
        out["off"] = await pg.evaluate("document.documentElement.className")
        await pg.evaluate("_showQuestion('<p>Q2</p>'); run()")
        out["off_q"] = await pg.evaluate("document.getElementById('qa').className")
        await browser.close()
    return out


r = asyncio.run(pages())
check("the switches become classes on the page", all(c in r["classes"] for c in ("kc-m-press", "kc-m-fade", "kc-m-shadow")), r["classes"])
check("a new card fades in", "kc-fade-in" in r["q"], r["q"])
check("the answer side: only what's under the answer line fades (the question doesn't blink)",
      r["a"] == ["", "", "kc-fade-in", "kc-fade-in"], r["a"])
check("the fade ends fully shown", r["opacity"] == "1", r["opacity"])
check("a pressed button shrinks; the answer bar's own are left as they were",
      r["scale"][0] == "0.96" and r["scale"][1] == "none", r["scale"])
check("at the top: no shadow, nothing added", r["top"] == [False, False], r["top"])
check("scrolled: the shadow shows", r["down"] == [True, "1"], r["down"])
check("back at the top: gone", r["back"] is False)
check("switched off: the classes go, no fade", r["off"] in ("", "kc-m-a") and "kc-fade-in" not in r["off_q"], (r["off"], r["off_q"]))

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
