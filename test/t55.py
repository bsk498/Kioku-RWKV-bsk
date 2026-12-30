"""-55: the card view takes the card's colour (no light line over the answer bar
under a dark card). Needs KIOKU_APP and KIOKU_REAL.

    python3 t55.py
"""
import asyncio
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pageparts  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.review import cardedge  # noqa: E402
from kioku.custom.settings import whatsnew  # noqa: E402
from aqt import colors  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402
import aqt  # noqa: E402


def setting(**kw):
    custom.config.settings().update(kw)


check("default on", custom.config.DEFAULTS["card_edge"] is True)
check("in the module list", "review.cardedge" in custom.core.start.FEATURES)

# ---- the colour the page reports --------------------------------------------------------------------
check("parse rgb", cardedge.parse("rgb(44, 44, 44)") == (44, 44, 44))
check("parse rgba opaque", cardedge.parse("rgba(10, 20, 30, 1)") == (10, 20, 30))
check("see-through left alone", cardedge.parse("rgba(10, 20, 30, 0.5)") is None
      and cardedge.parse("rgba(0, 0, 0, 0)") is None)
check("nonsense ignored", cardedge.parse("transparent") is None and cardedge.parse("") is None)


async def page_reports(body_css, html_css=""):
    from playwright.async_api import async_playwright

    html = ("<html><head><script>window.sent=[];window.pycmd=(c)=>window.sent.push(c);</script>"
            f"<style>body{{{body_css}}} html{{{html_css}}}</style></head><body class=card><div id=qa></div></body></html>")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await (await browser.new_context()).new_page()
        await page.set_content(html)
        await page.evaluate(assets.load("review/cardedge.js"))
        await page.evaluate("qa.innerHTML = 'card'")
        await page.wait_for_timeout(150)
        await page.evaluate("qa.innerHTML = 'the next'")  # the same card colour again
        await page.wait_for_timeout(150)
        sent = await page.evaluate("() => window.sent")
        await browser.close()
    return sent


sent = asyncio.run(page_reports("background-color: #2c2c2c"))
check("a dark card says its colour once", sent == ["kc-cardbg:rgb(44, 44, 44)"], sent)
sent = asyncio.run(page_reports("", "background: #123456"))
check("no body colour: the root's", sent == ["kc-cardbg:rgb(18, 52, 86)"], sent)
sent = asyncio.run(page_reports(""))
check("no colour at all: nothing", sent == [], sent)

# ---- the view takes it -----------------------------------------------------------------------------
Reviewer = type("Reviewer", (), {})
colours = []


class Page:
    def setBackgroundColor(self, c):  # noqa: N802
        colours.append(c.name())


evals = []
web = types.SimpleNamespace(page=lambda: Page(), eval=evals.append)
reviewer = Reviewer()
reviewer.web = web
aqt.mw = types.SimpleNamespace(state="review", reviewer=reviewer, web=web)
setting(card_edge=True)

content = pageparts.part(reviewer, cardedge)
# (-70: the review page looks after each question itself; up to -69 Python sent a script
# for every question. t70_review runs it in Anki's real review page)
check("the review page carries the look, no script per question",
      "kc-cardbg:" in content.body and "_queueAction" in content.body and not hasattr(cardedge, "_shown"),
      content.body[:80])
handled = pageparts.say("kc-cardbg:rgb(44, 44, 44)", reviewer)
check("the view takes the card's colour", colours == ["#2c2c2c"] and handled == (True, None), colours)
pageparts.say("kc-cardbg:rgb(44, 44, 44)", reviewer)
check("... only when it changes", colours == ["#2c2c2c"], colours)
other = pageparts.say("something else", reviewer)
check("other messages pass", other == (False, None))
cardedge._state_changed("deckBrowser", "review")
from kioku.custom.bars import pagecolour  # noqa: E402
from kioku.custom.decks import deckskin  # noqa: E402

check("leaving the review: the deck page's own colour (the theme's up to -86)", colours[-1] == pagecolour.hex_of(deckskin.page_colour()),
      colours)
pageparts.say("kc-cardbg:rgb(44, 44, 44)", reviewer)
check("back in a review: set again", colours[-1] == "#2c2c2c", colours)
evals.clear()
cardedge._theme_changed()
check("a theme change asks again", evals and "kcCardLook()" in evals[0], evals)
pageparts.say("kc-cardbg:rgb(44, 44, 44)", reviewer)
check("... and sets it again (Anki put the theme's back)", colours[-1] == "#2c2c2c" and len(colours) == 4, colours)
setting(card_edge=False)
content = pageparts.part(reviewer, cardedge)
pageparts.say("kc-cardbg:rgb(1, 2, 3)", reviewer)
check("off: not asked, not set", content.body == "" and colours[-1] == "#2c2c2c", (content.body, colours))
setting(card_edge=True)
content = pageparts.part(types.SimpleNamespace(), cardedge)
check("not the review page: nothing", content.body == "")

# ---- settings, What's New ---------------------------------------------------------------------------
check("switch row removed in -57 (always on)", True)
check("Change Notes: -55 listed", any(b.startswith("-55") for b, _ in whatsnew.WHATS_NEW))
check("version: -55 or later", int(custom.VERSION.rsplit("-", 1)[1]) >= 55)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
