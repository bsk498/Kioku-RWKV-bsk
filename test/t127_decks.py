"""-127: the deck list and Browse. A touch that iOS takes away (a call, the edge's swipe) leaves nothing behind it, neither the pull's
tag nor a sheet half way down; a submenu's words in a deck's sheet; the covers' size with Compact rows; the top bar under a sheet;
an iPad's list of decks and its covers.
Needs KIOKU_APP and KIOKU_REAL (ui39, screens84); Playwright.

    python3 t127_decks.py
"""
import asyncio
import os
import sys
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import screens84  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


scr = screens84.Screens(False)
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QMenu  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import strip
from kioku.custom.decks import covers, deckmenu, inplace, pagelook, sidebar, sidelist  # noqa: E402

# --- a deck's sheet: the words of Anki's menu -----------------------------------------------------------------
menu = QMenu()
menu.addAction("Rename")
sub = menu.addMenu("Add-on && Co")
sub.addAction("&Search && Replace\tCtrl+R")
rows, actions = deckmenu._rows(menu)
check("an add-on's submenu: its words without a shortcut, a real & stays", [(r["group"], r["text"]) for r in rows]
      == [("", "Rename"), ("Add-on & Co", "Search & Replace")] and len(actions) == 2, rows)

# --- the top bar under a sheet --------------------------------------------------------------------------------
told = []
strip.dim = lambda *_a: None  # (iOS's own strip behind the clock)
bar, aqt.mw.toolbarWeb = getattr(aqt.mw, "toolbarWeb", None), types.SimpleNamespace(eval=told.append)
deckmenu._dim(1)
told.clear()
content = types.SimpleNamespace(head="", body="", css=[], js=[])
gui_hooks.webview_will_set_content(content, type("DeckBrowserBottomBar", (), {})())
check("a sheet is open and the bar at the bottom is drawn: the top bar stays dimmed", deckmenu._s["dim"] == 1 and told == [], (deckmenu._s["dim"], told))
gui_hooks.state_did_change("overview", "deckBrowser")
check("... until there is another screen", deckmenu._s["dim"] == 0 and any("kd-dim" in js for js in told), (deckmenu._s["dim"], told))
aqt.mw.toolbarWeb = bar

# --- a new page, though what the kit has around AnkiWebView.setHtml isn't there (an update moved it) ------------
deckmenu._s["loaded"], shown, inplace.view.shown = True, inplace.view.shown, None
gui_hooks.webview_will_set_content(types.SimpleNamespace(head="", body="", css=[], js=[]), type("DeckBrowser", (), {})())
check("a deck list that will be loaded: it is sent the script of a deck's sheet again", deckmenu._s["loaded"] is False)
inplace.view.shown = shown

# --- iPad: the covers in the list beside the card follow their settings and the theme ----------------------------
kit.config.save({"deck_covers": True, "cover_style": "each"})
deck = next(iter(covers.roots()))
tree = types.SimpleNamespace(children=[types.SimpleNamespace(name=deck, deck_id=covers.roots()[deck][0], level=1, children=[], new_count=0,
                                                             review_count=5, learn_count=0, collapsed=False)])
decks_ = sidelist.Decks(lambda *_a: None)
decks_.resize(sidelist.WIDTH, 100)
decks_.fill(sidebar._rows(tree), 0)


def tile():
    """The cover's colour, near the left of its lower edge (its letter is in the middle)."""
    return decks_.grab().toImage().pixelColor(sidelist.MARGIN * 2 + 20 + 8, sidelist.ROW // 2 + 10).name()


each = tile()
kit.config.save({"cover_style": "match"})
match = tile()
kit.config.save({"deck_covers": False})
none = tile()
check("the decks beside the card: covers follow Cover Color and Deck Covers at once", len({each, match, none}) == 3, (each, match, none))
kit.config.save({"cover_style": "each"})


# --- the page -------------------------------------------------------------------------------------------------
async def decks(browser):
    pagelook._phone = lambda: True
    ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("deckBrowser", ""), scr.decks()), 1)
    await pg.wait_for_timeout(300)
    f = screens84.frame_of(pg, "page")
    cdp = await ctx.new_cdp_session(pg)
    top = await pg.evaluate("document.querySelector('iframe[name=page]').getBoundingClientRect().top")

    async def touch(kind, x=0.0, y=0.0):
        await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind in ("touchEnd", "touchCancel") else [{"x": x, "y": y}]})

    async def down(x, y, far, end):
        await touch("touchStart", x, y)
        for k in range(1, 9):
            await touch("touchMove", x, y + far * k / 8)
            await pg.wait_for_timeout(30)
        await touch(end)
        await pg.wait_for_timeout(500)

    tag = "(() => { const t = document.getElementById('kc-pull'); return t ? +getComputedStyle(t).opacity : -1; })()"
    at = await (await f.query_selector_all("tr.deck"))[0].bounding_box()
    await down(at["x"] + 150, at["y"] + 10, 60, "touchCancel")
    left = await f.evaluate(tag)
    check("pulled down, and iOS takes the touch away: no \"Pull to Sync\" stays", left == 0, left)
    await down(at["x"] + 150, at["y"] + 10, 60, "touchEnd")
    left = await f.evaluate(tag)
    check("... nor after a pull that was too short", left == 0, left)

    covers = "[...document.querySelectorAll('tr.deck .kc-cover')].slice(0, 3).map(e => { const r = e.getBoundingClientRect(); return [r.width, r.height]; })"
    before = await f.evaluate(covers)
    await f.evaluate("js => { (0, eval)(js); }", deckmenu.load_js())
    after = await f.evaluate(covers)
    check("Compact rows: the covers keep their size when a deck's menu is first used", len(before) == 3 and before == after == [[25, 25]] * 3, (before, after))

    await f.evaluate("d => kcDeck(d)", {"did": "1", "how": "sheet", "name": "X", "counts": "", "cover": "", "why": "",
                                       "rows": [{"text": "Rename", "group": "", "icon": "rename", "danger": False}]})
    await pg.wait_for_timeout(500)
    sheet = "(() => { const s = document.getElementById('kd-sheet'); if (!s) { return null; } const r = s.getBoundingClientRect(); return [r.left + r.width / 2, r.top]; })()"
    x, was = await f.evaluate(sheet)
    await down(x, was + top + 20, 60, "touchCancel")
    now = await f.evaluate(sheet)
    check("a sheet dragged down a little, and iOS takes the touch away: it goes back up", now is not None and abs(now[1] - was) < 1, (was, now))
    await ctx.close()


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        await decks(browser)


kit.config.save({"density": "compact", "deck_covers": True})
asyncio.run(main())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
