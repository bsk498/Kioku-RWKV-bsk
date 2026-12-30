"""-96: the deck list's table has a name of its own (no `:has` over the whole table), a count written again with
the value it has touches nothing, the rows' chevron and ⋯ are pictures, no mask lies over a page
that scrolls, and the top bar doesn't measure links it isn't showing. Needs KIOKU_APP and KIOKU_REAL (ui39);
Playwright (WebKit, else Chromium).

    python3 t96.py
"""
import asyncio
import os
import re
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import screens84 as scr  # noqa: E402

from kioku import webscripts  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.decks import tablename  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


# --- the table's name ----------------------------------------------------------------------------------
def named(body):
    web = types.SimpleNamespace(body=body)
    return tablename.give(web), web.body


LIST = "<center>\n<table cellspacing=0 cellpadding=3>\n<tr class='deck'><td class=decktd colspan=5>A</td></tr></table></center>"
ok, body = named(LIST)
check("the decks' table is named", ok and "<table class=kc-decks cellspacing=0" in body, body)
ok, body = named("<table id=note><tr><td>an add-on's</td></tr></table>" + LIST)
check("... not an add-on's table before it", ok and body.count("kc-decks") == 1 and "<table id=note>" in body, body)
ok, body = named(LIST.replace("<table ", "<table class=other "))
check("... and a table a newer Anki gave a class of its own is left as it is", not ok and "kc-decks" not in body, body)

for night in (False, True):
    text = scr.Screens(night, dict(scr.THEMES["dark" if night else "light"][1])).decks()
    check(f"{'dark' if night else 'light'} page: its table named, nothing asked with :has(.decktd)",
          "class=kc-decks" in text and "table.kc-decks" in text and ":has(.decktd)" not in "".join(
              re.findall(r"<style.*?</style>", text, re.S)), [text[max(0, m.start() - 90):m.end()] for m in re.finditer(r":has\(.decktd", text)])

give = tablename.give
tablename.give = lambda web: False
s = scr.Screens(False, dict(scr.THEMES["light"][1]))
unnamed, overview = s.decks(), s.overview()
tablename.give = give
check("a list that can't be named keeps its look the old way", "table:has(.decktd)" in unnamed and "table.kc-decks {" not in unnamed)
check("Kioku's own style is left alone there, and on a deck's page", all(webscripts.PHONE_CSS in x for x in (unnamed, overview)))
rules = tablename._by_name(webscripts.PHONE_CSS)
check("... and by name it has the same rules", rules.count("{") == webscripts.PHONE_CSS.count("{") and ".decktd)" not in rules
      and "html:root { overflow-x: hidden" in rules and "table:not(.kc-decks):not(table.kc-decks table)" in rules, rules[:900])

check("no mask over a page that scrolls", not any("mask" in re.sub(r"/\*.*?\*/", "", css, flags=re.S)
                                                   for css in (assets.load("decks/glow.css", **dict.fromkeys(("BASE", "CARD", "TEXT", "G1", "G2", "NBASE", "NCARD", "NTEXT", "NG1", "NG2"), "red")), assets.load("bars/motion.css"), assets.load("bars/floating.css"))))

# the fork's own update (deckbrowser._render_rwkv_deck_counts): every deck's three counts and its limit, each time
UPDATE = """(change) => { const spans = [...document.querySelectorAll("[id^='deck-']")]; let first = true;
  for (const e of spans) {
    let v = e.textContent;
    if (change && first && e.id.endsWith("-review-count")) { v = change; first = false; }
    if (e.id.endsWith("-count")) { e.textContent = /^[0-9]+$/.test(v) ? Number(v) : v;
      e.className = v !== "0" ? e.id.split("-")[2] + "-count" : "zero-count"; }
    else { e.textContent = v; }
  }
  return spans.length; }"""
WATCH = """() => { window.kcSeen = 0; new MutationObserver(r => { window.kcSeen += r.length; }).observe(
  document.querySelector("table.kc-decks"), {subtree: true, childList: true, characterData: true}); }"""
TILE = "() => document.querySelector('#kc-today .kc-due b').textContent"
ICONS = """() => { const m = getComputedStyle(document.querySelector("td.opts a")),
  c = getComputedStyle(document.querySelector("a.collapse"), "::before");
  return [m.backgroundImage, m.maskImage || m.webkitMaskImage, c.backgroundImage, c.maskImage || c.webkitMaskImage]; }"""

FIT = """() => { const h = document.querySelector(".header"), t = h.querySelector(".toolbar").getBoundingClientRect(),
  b = h.getBoundingClientRect(); return [t.width, t.left + t.width / 2 - b.left - b.width / 2, h.scrollWidth - h.clientWidth,
  ...[...h.querySelectorAll(".toolbar .hitem")].map(i => i.getAttribute("style"))]; }"""


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for theme, more, chevron in (("light", "%237b7d86", "%234c4d54"), ("dark", "%2374757e", "%23a6a7af")):
            night, base = scr.THEMES[theme]
            screens = scr.Screens(night, dict(base))
            ctx, page = await scr.open_frame(browser, screens.frame(screens.top("deckBrowser"), screens.decks()), 1)
            decks, top = scr.frame_of(page, "page"), scr.frame_of(page, "top")
            icons = await decks.evaluate(ICONS)
            check(f"{theme}: ⋯ and the chevron are pictures in the background's own greys, no masks",
                  more in icons[0] and chevron in icons[2] and icons[1] == icons[3] == "none", icons)
            if theme == "light":
                await decks.evaluate(WATCH)
                n = await decks.evaluate(UPDATE, "")
                await page.wait_for_timeout(50)
                seen = await decks.evaluate("kcSeen")
                check(f"the same counts written again ({n} of them): nothing on the page is touched", n > 8 and seen == 0, (n, seen))
                await decks.evaluate(UPDATE, "4321")
                await page.wait_for_timeout(300)
                seen, due = await decks.evaluate("kcSeen"), await decks.evaluate(TILE)
                shown = await decks.evaluate("document.querySelector(\"[id$='-review-count']\").textContent")
                check("one count changed: that one alone", seen == 1 and shown == "4321", (seen, shown))
                check("... and Today's Due follows", int(due) >= 4321, due)
                got = await decks.evaluate("""() => { const e = document.createElement("span"), t = [];
                  e.id = "deck-1-review-limit"; e.textContent = ""; t.push(e.childNodes.length);
                  e.textContent = "(/9)"; t.push(e.textContent); e.textContent = ""; t.push(e.childNodes.length);
                  e.innerHTML = "a<b>b</b>"; e.textContent = "ab"; t.push(e.innerHTML);
                  e.textContent = null; t.push(e.childNodes.length); return t; }""")
                check("a span's text is set as ever", got[:4] == [0, "(/9)", 0, "ab"] and got[4] == 0, got)

            # the top bar over the deck list: the links are hidden, and aren't measured
            hidden = await top.evaluate("""() => { const h = document.querySelector(".header"), t = h.querySelector(".toolbar");
              return [document.documentElement.classList.contains("kc-nb"), t.offsetWidth, h.style.gridTemplateColumns,
                [...t.querySelectorAll(".hitem")].map(i => i.getAttribute("style") || "").join("")]; }""")
            check(f"{theme}: links behind the tab bar aren't fitted", hidden[0] and hidden[1] == 0 and hidden[2] == "" and "kc-hl" not in hidden[3], hidden)
            ends = """() => { const h = document.querySelector(".header").getBoundingClientRect(), m = document.getElementById("kc-menu"),
              r = document.getElementById("rwkv"); return [m.getBoundingClientRect().left - h.left, r ? h.right - r.getBoundingClientRect().right : 0]; }"""
            a = await top.evaluate(ends)
            await top.evaluate("kcBar(false, '', false)")
            await page.wait_for_timeout(120)
            shown = await top.evaluate(FIT)
            await top.evaluate("kcFitTop()")
            await page.wait_for_timeout(120)
            again = await top.evaluate(FIT)
            check(f"{theme}: shown again, they are fitted, once and for all",
                  shown[0] > 80 and shown[2] <= 0 and all("--kc-hl" in (x or "") for x in shown[3:]) and shown == again, (shown, again))
            b = await top.evaluate(ends)
            check(f"{theme}: ☰ and RWKV stay where they are either way", all(abs(x - y) < 1 for x, y in zip(a, b)), (a, b))
            await top.evaluate("kcBar(true, 'Decks', false)")
            await page.wait_for_timeout(120)
            check(f"{theme}: ... and nothing of the fit is left when they go", await top.evaluate(
                "document.querySelector('.header').style.gridTemplateColumns") == "")
            await ctx.close()
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
