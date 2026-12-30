"""-45: the answer buttons to the screen's edges (setting), Anki's deck list and
overview as iOS lists (setting), the system font on Anki's pages. Pages are
Anki's own (the fork's stdHtml with the kit's hooks and Kioku's phone CSS),
drawn in WebKit at the phone's width. Needs KIOKU_APP.

    python3 t45.py [OUT]
"""
import asyncio
import json
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t45"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages45  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look(bar_style="classic")

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
W = pages45.W

# ---- answer buttons --------------------------------------------------------------------------
for night in (False, True):
    tag = "dark" if night else "light"
    found = pages45.render(OUT, night, {"answer_edges": True}, ("bar",))["bar"]
    q, a = found["q"], found["a"]
    show = [b for b in q if b["id"] == "ansbut"]
    check(f"{tag}: Show Answer runs edge to edge, square ends",
          show and show[0]["left"] == 0 and show[0]["right"] == W and show[0]["tl"] == "0px", show)
    eases = [b for b in a if b["id"] in ("1", "2", "4", "defease")]
    check(f"{tag}: four answer buttons from edge to edge", len(eases) == 4 and eases[0]["left"] == 0
          and eases[-1]["right"] == W, [(b["left"], b["right"]) for b in eases])
    check(f"{tag}: outer corners square, inner ones rounded", eases and eases[0]["tl"] == "0px"
          and eases[-1]["tr"] == "0px" and eases[0]["tr"] != "0px" and eases[1]["tl"] != "0px",
          [(b["tl"], b["tr"]) for b in eases])
found = pages45.render(OUT, False, {"answer_edges": False}, ("bar",))["bar"]
eases = [b for b in found["a"] if b["id"] in ("1", "2", "4", "defease")]
check("setting off: buttons inset 6 px with all corners rounded", eases and eases[0]["left"] == 6
      and eases[-1]["right"] == W - 6 and eases[0]["tl"] != "0px", [(b["left"], b["right"], b["tl"]) for b in eases])

# ---- deck list and overview ----------------------------------------------------------------------
PROBE = """() => {
  const t = document.querySelector("table:has(.decktd)"), r = t.getBoundingClientRect();
  const rows = [...document.querySelectorAll("tr.deck")];
  const name = document.querySelector("tr.deck a.deck");
  const cs = getComputedStyle(document.body);
  const open = document.querySelectorAll("a.collapse.kc-open").length;
  const opts = [...document.querySelectorAll("td.opts a")].filter(a => a.offsetWidth > 0).length;
  const sent = [];
  window.pycmd = (c) => { sent.push(c); };
  const due = rows[1].querySelector("td:nth-child(4)");
  due.click();
  const chevron = document.querySelector("a.collapse");
  chevron.click();
  return {left: r.left, right: r.right, radius: getComputedStyle(t).borderTopLeftRadius,
          heights: rows.map(x => Math.round(x.getBoundingClientRect().height)), rows: rows.length,
          font: cs.fontFamily, open, opts, sent, current: getComputedStyle(document.querySelector("tr.deck.current td")).backgroundColor,
          other: getComputedStyle(rows[2].querySelector("td")).backgroundColor,
          nameSize: getComputedStyle(name).fontSize};
}"""
OV_PROBE = """() => {
  const h = document.querySelector("center > h3"), card = document.querySelector("center > table table");
  const study = document.querySelector("#study").getBoundingClientRect(), c = card.getBoundingClientRect();
  return {title: h.childNodes[h.childNodes.length - 1].textContent, parents: (h.querySelector(".kc-parents") || {}).textContent,
          labels: [...card.querySelectorAll("td:first-child")].map(td => td.textContent.trim()),
          study: [study.left, study.right, study.height], card: [c.left, c.right], font: getComputedStyle(document.body).fontFamily};
}"""


async def probe(html, script, shot):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": 760}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.add_init_script("window.pycmd = function () {};")
        await page.set_content(html)
        await page.wait_for_timeout(200)
        await page.screenshot(path=shot)
        audit = await page.evaluate(open(pages45.DOM_AUDIT).read())
        got = await page.evaluate(script)
        await browser.close()
    return got, audit


for night in (False, True):
    tag = "dark" if night else "light"
    env = ui39.Env(night=night, settings={"ios_pages": True})
    got, audit = asyncio.run(probe(pages45.deck_list_page(env), PROBE, os.path.join(OUT, f"decks-{tag}.png")))
    # -69 consistency pass: 26 as Preferences' cards (look.RADIUS), was 22.
    check(f"{tag} decks: one card inset 16 px a side, rounded", got["left"] == 16 and got["right"] == W - 16
          and got["radius"] == "26px", got)
    check(f"{tag} decks: rows 50 px, names 17 px", set(got["heights"]) == {50} and got["nameSize"] == "17px",
          (got["heights"], got["nameSize"]))
    check(f"{tag} decks: system font", got["font"].startswith("-apple-system"), got["font"])
    check(f"{tag} decks: open decks marked for the turned chevron", got["open"] == 2, got["open"])
    check(f"{tag} decks: ⋯ on every row", got["opts"] == got["rows"], (got["opts"], got["rows"]))
    check(f"{tag} decks: a tap on a row's counts opens it; the chevron still collapses",
          len(got["sent"]) == 2 and got["sent"][0].startswith("open:") and got["sent"][1].startswith("collapse:"),
          got["sent"])
    check(f"{tag} decks: no row shaded by itself, the current deck's neither (-125)", got["current"] == got["other"]
          and got["other"] in ("rgba(0, 0, 0, 0)", "transparent"), (got["current"], got["other"]))
    check(f"{tag} decks: nothing cut off or past the edge", not audit, audit)
    got, audit = asyncio.run(probe(pages45.overview_page(env), OV_PROBE, os.path.join(OUT, f"overview-{tag}.png")))
    check(f"{tag} overview: deck name as the title, parents above it",
          got["title"] == "Cardiology" and got["parents"] == "Animal Biology Lectures", got)
    check(f"{tag} overview: rows without colons", got["labels"] == ["New", "Learning", "To Review"], got["labels"])
    check(f"{tag} overview: Study Now as wide as the card", got["study"][:2] == got["card"] and got["study"][2] == 50,
          (got["study"], got["card"]))
    check(f"{tag} overview: nothing cut off or past the edge", not audit, audit)

# ---- off ---------------------------------------------------------
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import pagelook  # noqa: E402
from aqt.webview import WebContent  # noqa: E402

pages._dressers.clear()  # (pagelook's alone: the stand-in app has every feature's)
pagelook.install()


class DeckBrowser:
    pass


class Reviewer:
    pass


class ReviewerBottomBar:
    pass


def head(kind, **settings):
    from kioku import custom

    old = dict(custom.config.settings())
    custom.config.settings().update(settings)
    try:
        wc = WebContent()
        pages._dress(wc, kind())
        return wc.head
    finally:
        custom.config.settings().clear()
        custom.config.settings().update(old)


check("cards keep their own font", head(Reviewer, ios_pages=True) == "")
check("bottom bars in the system font", "-apple-system" in head(ReviewerBottomBar, ios_pages=True))
check("off: Anki's deck list as it was", head(DeckBrowser, ios_pages=False) == "")

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
