"""-87: a capsule's page fades out under it (motion.py), the page's colour behind it (cardedge.page_view),
Classic's straight bars (pagecolour.py), the answer bar's sizes for each bar style (barsettings.SIZE_ROWS),
the strip behind the status bar (strip.py), Remaining Time's colour and its place in the capsule (rtbox.py).
The largest and smallest sizes on the screen: t85_overlap.py.
Needs KIOKU_APP and KIOKU_REAL (ui39), and Playwright for the pages.

    python3 t87.py [OUT]
"""
import asyncio
import io
import json
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import pageparts  # noqa: E402
import paths  # noqa: E402
from PIL import Image  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import screens84 as scr84  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
from aqt.qt import QColor  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import barstyle, pagecolour  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.decks import deckskin  # noqa: E402
from kioku.custom.review import barsettings, cardedge, roomy  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402
from kioku.custom.settings import apply, migrate  # noqa: E402

mw = env.mw
put = lambda **k: kit.config.save(k)  # noqa: E731
SIZE_KEYS = [k for rows in barsettings.SIZE_ROWS.values() for k in rows]
RESET = {k: kit.config.DEFAULTS[k] for k in (*SIZE_KEYS, *("cap_" + k for k in SIZE_KEYS), "bar_style", "bar_size", "show_labels", "page_tint",
                                      "bar_tint", "rt_look", "rt_tone", "rt_join", "bars_away")}


def fresh(**k):
    put(**{**RESET, **k})


def var(name):
    return int(barsettings.live_settings()["vars"][name][:-2])


# --- the view behind the page -----------------------------------------------------------------
painted = []


class Page:
    def setBackgroundColor(self, colour):  # noqa: N802
        painted.append(colour.name())


saved_web = getattr(mw, "web", None)
mw.web = type("Web", (), {"page": lambda self: Page(), "eval": lambda self, js: None})()
fresh(page_tint="sky")
pageparts.part("DeckBrowser", cardedge)
tint = pagecolour.hex_of(deckskin.page_colour())
check("the deck list: the view behind it has the page's colour", painted == [tint] and tint != "#f5f5f5", (painted, tint))
pageparts.part("Reviewer", cardedge)
check("a card's view is still the card's", len(painted) == 1)
cardedge._s["set"] = (1, 2, 3)
cardedge._state_changed("overview", "review")
check("a review left for the deck's page: that page's colour", painted[-1] == tint, painted)
mw.web = saved_web

# --- sizes --------------------------------------------------------------------------------------
fresh()
check("a row for each size, and a size for each style", all(k in kit.config.DEFAULTS and "cap_" + k in kit.config.DEFAULTS for k in SIZE_KEYS))
check("Capsule as it was in -86", [var(v) for v in ("--kc-btn-h", "--kc-ivl", "--kc-label", "--kc-lgap", "--kc-gap", "--kc-strip-h", "--kc-scount",
                                                   "--kc-tsize", "--kc-icon")] == [40, 16, 12, 4, 5, 30, 16, 14, 20])
fresh(bar_style="classic")
check("Classic as it was in -86", [var(v) for v in ("--kc-btn-h", "--kc-ivl", "--kc-label", "--kc-gap", "--kc-strip-h")] == [28, 16, 10, 2, 24])
fresh(cap_button_height=60, button_height=33)
one = var("--kc-btn-h")
put(bar_style="classic")
check("each style keeps its own", (one, var("--kc-btn-h")) == (60, 33), (one, var("--kc-btn-h")))
for style in ("capsule", "classic"):
    for name in barsettings.PRESETS:
        fresh(bar_style=style)
        put(**barsettings.preset_values(name))
        check(f"{style}, {name}: Size says so", barsettings.preset(kit.config.settings()) == name)
    put(**{barsettings.size_key("label_size"): 19})
    check(f"{style}: a size of one's own is Custom", barsettings.preset(kit.config.settings()) == "custom")
fresh(cap_button_height=24, cap_interval_size=26, cap_label_size=20, cap_label_gap=12, cap_strip_height=16, cap_icon_size=30)
check("a button and the line are never lower than what is on them", var("--kc-btn-h") >= 50 and var("--kc-strip-h") >= 30,
      (var("--kc-btn-h"), var("--kc-strip-h")))

for size, cap, plain in (("large", (48, 18, 13), (41, 17, 11)), ("xl", (57, 20, 14), (50, 18, 12))):
    fresh(bar_size=size, button_height=33)
    migrate.run()
    s = kit.config.settings()
    check(f"-86's {size}: the sizes it had, in both styles", [s["cap_" + k] for k in barsettings.PRESET_KEYS] == list(cap)
          and [s[k] for k in barsettings.PRESET_KEYS] == list(plain) and s["bar_size"] == "standard",
          {k: s[k] for k in SIZE_KEYS})
    migrate.run()
    check(f"-86's {size}: once", kit.config.settings()["button_height"] == plain[0])

fresh()
prefs = env.preferences()
env.settle()
tab = prefs.kioku_phone
tab.go("Sizes")
env.settle()
rows = tab.widgets
check("the page shows Capsule's", rows["size_button_height"].value() == 40 and rows["bar_preset"].value() == "standard")
rows["size_button_height"]._bump(1)
check("a step: saved for Capsule alone, and Size says Custom", kit.config.settings()["cap_button_height"] == 41
      and kit.config.settings()["button_height"] == 28 and rows["bar_preset"].value() == "custom", rows["bar_preset"].value())
tab.changed("bar_style", "classic")
check("Classic chosen: the page shows Classic's", rows["size_button_height"].value() == 28 and rows["bar_preset"].value() == "standard")
rows["size_label_size"]._bump(1)
check("a step: saved for Classic alone", kit.config.settings()["label_size"] == 11 and kit.config.settings()["cap_label_size"] == 12)
tab.changed("bar_style", "capsule")
check("back to Capsule: its own again", rows["size_button_height"].value() == 41 and rows["size_label_size"].value() == 12)
tab.go("Answer Bar")  # (-88: the counts' and the timer's sizes are beside their switches there)
env.settle()
for key in SIZE_KEYS:
    rows["size_" + key]._bump(1)
check("every row reaches the bar", all(kit.config.settings()["cap_" + k] > kit.config.DEFAULTS["cap_" + k] for k in SIZE_KEYS))
check("Reset Answer Bar covers them", {*SIZE_KEYS, *("cap_" + k for k in SIZE_KEYS)} <= apply.LIVE_BOTTOM)
if OUT:
    env.shot(prefs, "sizes", OUT)

# --- Classic: straight ---------------------------------------------------------------------------
source = "".join(paths.kit_source(name) for name in ("pagecolour", "barpages")) + open(
    os.path.join(os.path.dirname(HERE), "custom", "web", "bars", "barpages.css"), encoding="utf-8").read()
check("nothing draws curved corners on the bars any more", "radial-gradient" not in source and "corners" not in kit.config.DEFAULTS)


# --- the strip behind the status bar -----------------------------------------------------------------
from aqt.qt import QMainWindow, QVBoxLayout, QWidget  # noqa: E402

import aqt  # noqa: E402


class Web(QWidget):
    js, fits = (), 0

    def eval(self, js):  # noqa: A003
        self.js = (*self.js, js)

    def evalWithCallback(self, _js, _cb):  # noqa: N802
        pass

    def page(self):
        return Page()

    def adjustHeightToFit(self):  # noqa: N802
        self.fits += 1


win = QMainWindow()
middle = QWidget()
win.setCentralWidget(middle)
box = QVBoxLayout(middle)
box.setContentsMargins(0, 0, 0, 0)
win.toolbarWeb, win.web, win.bottomWeb = Web(), Web(), Web()
for w in (win.toolbarWeb, win.web, win.bottomWeb):
    box.addWidget(w)
win.resize(390, 800)
win.setContentsMargins(0, 59, 0, 0)
win.progress, win.pm, win.col, win.state = mw.progress, mw.pm, mw.col, "overview"
win.reviewer = type("R", (), {"web": win.web, "state": "question"})()
win.show()
strip = lambda: win.grab().toImage().pixelColor(195, 20).name()  # noqa: E731
aqt.mw = win
fresh(page_tint="sky", bars_away="off")
pagecolour.expect(False)
deck = strip()
win.state = "review"
pageparts.say("kc-cardbg:rgb(208, 207, 205)", pageparts.screen("Reviewer", web=win.web))
check("the strip goes from the deck page's colour to the card's", deck == tint and strip() == "#d0cfcd", (deck, tint, strip()))
pal = win.palette()
pal.setColor(pal.ColorRole.Window, QColor(tint))
win.setPalette(pal)
wrong = strip()
roomy._question()
check("a strip left in another colour: right again with the next question", wrong == tint and strip() == "#d0cfcd", (wrong, strip()))

# --- Remaining Time: its colour, and part of the capsule -------------------------------------------------
fresh()
check("as the bars: dark over a light card, and joined", rtbox.dark(False) and rtbox.fill(False) == barstyle.fill(False) and rtbox.joins())
fresh(rt_tone="light")
check("always light: light over both, joined to a dark bar in its own colour (-88)", not rtbox.dark(False) and not rtbox.dark(True)
      and rtbox.fill(True) == "#ffffff" and rtbox.joins())
fresh(rt_tone="light", bar_tint="theme")
check("... joined to a light one", rtbox.joins())
fresh(rt_tone="dark", bar_tint="theme")
check("always dark: dark over a light card, joined there too", rtbox.dark(False) and rtbox.fill(False) == "#3a3a3f"
      and rtbox.joins())
for off in ({"rt_join": False}, {"bar_style": "classic"}, {"rt_look": "panel"}):
    fresh(**off)
    check(f"not joined with {off}", not rtbox.joins() and "data-kc-join" not in rtbox.css())
fresh(rt_look="panel")
check("the add-on's own card, as the theme: no colours of the kit's", rtbox.css() == rtbox.PAGE_ENDS)
fresh(rt_look="panel", rt_tone="dark")
check("... always dark: its card and its text", "#2c2c2e" in rtbox.css() and "#f5f5f7" in rtbox.css())
fresh()
win.bottomWeb.js, win.bottomWeb.fits = (), 0
for say in ("right", "right", "", "nonsense"):
    rtbox._told(say, None)
check("the bar hears of a join once, and is measured again", len(win.bottomWeb.js) == 2 and win.bottomWeb.fits == 2
      and "'kc-join-right',true" in win.bottomWeb.js[0] and "'kc-join',false" in win.bottomWeb.js[1], win.bottomWeb.js)
aqt.mw = mw
win.hide()

check("the card nearer to the capsules, as Anki has it in Classic", roomy._room() == assets.load("review/cardroom.css"))
fresh(bar_style="classic")
check("... nothing in Classic", roomy._room() == "")
fresh()

# a phone on its side: the capsules inside the screen's round corners (points; 55 on an iPhone 15, 62 on the largest)
Z = .85
for radius in (55, 62):
    x, y, half = barstyle.SIDE_WIDE * Z, barstyle.TOP_WIDE * Z, 37 * Z / 2
    reach = ((radius - x - half) ** 2 + (radius - y - half) ** 2) ** .5 + half
    check(f"on its side: the top capsule's end at least 3 points inside a corner of {radius}", radius - reach >= 3, radius - reach)


# --- the pages ---------------------------------------------------------------------------------------
LOOK = """() => { const s = document.getElementById('kc-scroll-shadow'), c = s && getComputedStyle(s);
  const a = getComputedStyle(document.body, '::after');
  return {op: c ? c.opacity : '', bg: c ? c.backgroundColor : '', img: c ? c.backgroundImage : '', h: c ? c.height : '', z: c ? c.zIndex : '',
          under: a.content !== 'none' ? a.backgroundColor : '', page: getComputedStyle(document.body).backgroundColor,
          canvas: getComputedStyle(document.documentElement).backgroundColor}; }"""


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for theme in ("light", "dark", "classic"):
            night, base = scr84.THEMES[theme]
            s = scr84.Screens(night, dict(base))
            ctx, pg = await scr84.open_frame(browser, s.frame(s.top("deckBrowser"), s.decks()), 1)
            f, t = scr84.frame_of(pg, "page"), scr84.frame_of(pg, "top")
            await f.evaluate("document.body.style.minHeight = '1500px'")
            rest = await f.evaluate(LOOK)
            check(f"{theme} decks: nothing over the page at its top", rest["op"] in ("", "0"), rest)
            await f.evaluate("window.scrollTo(0, 150)")
            await pg.wait_for_timeout(350)
            got = await f.evaluate(LOOK)
            if theme == "classic":
                check("classic decks, scrolled: the shadow", got["op"] == "1" and "gradient" in got["img"] and got["h"] == "8px", got)
                check("classic: no corners on the bar", await t.evaluate("!document.getElementById('kc-corners')"))
            else:
                check(f"{theme} decks, scrolled: they fade into the page's own colour, no shadow",
                      got["op"] == "1" and got["img"].startswith(f"linear-gradient({got['canvas']}") and got["h"] == "26px", got)
                gap = await t.evaluate("(() => { const h = document.querySelector('.header').getBoundingClientRect(); return document.documentElement.offsetHeight - h.bottom; })()")
                edge = await t.evaluate("getComputedStyle(document.querySelector('.header')).boxShadow")
                reach = max((float(a[1][:-2]) + float(a[2][:-2]) for a in (x.strip().split(") ")[1].split() for x in edge.split(", rgb") if "inset" not in x)
                             for a in [["", a[1], a[2]]]), default=0)
                check(f"{theme}: the capsule's shadow ends before its page does", reach <= gap, (reach, gap, edge))
            await ctx.close()

            s = scr84.Screens(night, dict(base))
            ctx, pg = await scr84.open_frame(browser, s.frame(s.top("review"), s.card(), s.answer_bar(), 120), 2 if OUT else 1)
            f, b = scr84.frame_of(pg, "page"), scr84.frame_of(pg, "bottom")

            async def card(style):
                q = style + scr84.QUESTION
                a = style + scr84.ANSWER + "<p>More on this card.</p>" * 40
                cls = "card card1 mobile" + (" nightMode night_mode" if night else "")
                await f.evaluate(f"_showQuestion({json.dumps(q)}, {json.dumps(a)}, {json.dumps(cls)}, 'question:1:1')")
                await pg.wait_for_timeout(200)
                await f.evaluate(f"_showAnswer({json.dumps(a)}, null, 'answer:1:1')")
                await pg.wait_for_timeout(200)
                await f.evaluate("window.scrollTo(0, 260)")
                await pg.wait_for_timeout(350)
                return await f.evaluate(LOOK)

            got = await card("<style>.card { background-color: rgb(250, 240, 220) !important; }</style>")
            if theme == "classic":
                check("classic card: the shadow, nothing at the bottom", got["op"] == "1" and got["h"] == "8px" and got["under"] == "", got)
            else:
                check(f"{theme} card, scrolled: its own colour under the top capsule, nothing above the answer bar (-88)",
                      got["op"] == "1" and got["img"].startswith("linear-gradient(rgb(250, 240, 220)") and got["under"] == "", got)
                check(f"{theme} card: the round ⋯ and Remaining Time are over the fade", int(got["z"]) < 2147483000)
                if OUT:
                    await scr84.settle(pg)
                    await pg.screenshot(path=os.path.join(OUT, f"card-{theme}.png"))
                got = await card("<style>.card { background: linear-gradient(red, blue) !important; }</style>")
                check(f"{theme} card with a picture behind it: nothing painted over it",
                      got["img"].startswith("linear-gradient(rgba(0, 0, 0, 0)") and got["under"] == "", got)
            await ctx.close()
        await browser.close()


async def joined():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for size in ((462, 1002, 69), (1002, 462, 0)):
            scr84.W, scr84.H, scr84.SAFE_TOP = size
            s = scr84.Screens(False, {})
            ctx, pg = await scr84.open_frame(browser, s.frame(s.top("review"), s.card(), s.answer_bar(), 120), 1)
            f, b = scr84.frame_of(pg, "page"), scr84.frame_of(pg, "bottom")
            await f.evaluate(f"_showQuestion({json.dumps(scr84.QUESTION)}, '', 'card card1 mobile', 'question:1:1')")
            await b.evaluate(f"showQuestion({json.dumps(scr84.pages45.QUESTION)}, 60)")
            for region, at, want in (("bottom-center", 50, "line"), ("right-column", 95, "right"), ("left-column", 95, "left"),
                                     ("right-column", 50, ""), ("top-center", 50, "")):
                scr84.RT.clear()
                scr84.RT.update(bar_region=region, bar_region_landscape=region, column_vertical=at, column_vertical_landscape=at)
                await f.evaluate("window.rtBar && rtBar.hide()")
                await scr84.remaining_time(f)
                await pg.wait_for_timeout(200)
                got = await f.evaluate("document.documentElement.getAttribute('data-kc-join') || ''")
                name = f"{'on its side' if size[0] > size[1] else 'upright'}, {region} {at}"
                check(f"{name}: joined at {want or 'nothing'}", got == want, got)
                if not want:
                    continue
                r = await f.evaluate("(() => { const r = document.querySelector('.rt-row').getBoundingClientRect(); return [r.left, r.right, innerHeight - r.bottom]; })()")
                c = await b.evaluate("(() => { const r = document.getElementById('kc-bar').getBoundingClientRect(); return [r.left, r.right, r.top]; })()")
                ends = abs(r[0] - c[0]) < 1 if want == "left" else abs(r[1] - c[1]) < 1 if want == "right" else abs(r[0] - c[0]) < 1 and abs(r[1] - c[1]) < 1
                check(f"{name}: flush with the capsule, no gap", ends and abs(r[2]) < .6 and abs(c[2]) < .6, (r, c))
                if want == "right":
                    shot = Image.open(io.BytesIO(await pg.screenshot())).convert("RGB")
                    seam = round(await pg.evaluate("document.querySelector('iframe[name=bottom]').getBoundingClientRect().top"))
                    column = [shot.getpixel((round(r[1]) - 6, y)) for y in range(seam - 6, seam + 6)]
                    check(f"{name}: one colour across the seam", max(max(c) - min(c) for c in zip(*column)) <= 2, column)
            await f.evaluate("rtBar.update && document.querySelector('.rt-bar').classList.add('rt-hidden')")
            await pg.wait_for_timeout(100)
            check("a hidden box joins nothing", not await f.evaluate("document.documentElement.hasAttribute('data-kc-join')"))
            await ctx.close()
        await browser.close()
    scr84.RT.clear()


asyncio.run(pages())
asyncio.run(joined())
print(f"{N[0] - len(FAILS)}/{N[0]} passed")
sys.exit(1 if FAILS else 0)
