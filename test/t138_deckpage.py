"""-138, a deck's page in one screen (custom/decks/underdeck.py, web/decks/deckpage.css), in the pages Anki draws over a real
collection, loaded in a browser.

- To Review, Learning and New beside each other as the Today card has its three; under each other where very large text leaves a
  word no room; as rows of a card is what they were.
- Under Study Now: the time to finish that Remaining Time puts there (the add-on's own sentence), the small buttons, what other
  add-ons put there, the heat map last; all of it over the tab bar on an upright phone. In the page itself, not only to the eye.
- Nothing moves from the first frame on: the sentence's room is there before it, one line or two; there is none where the add-on
  is off, says nothing or isn't there. Unbury is there at once where cards were buried when the page was last seen.
- The small buttons take taps on 44 points of height, on all three pages that have them, and look as they did.
- Filtered decks, a description, Anki's own bottom bar, the heat map off, the phone on its side, a tablet, Compact and Roomy.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_deckpage.py [OUT]
"""

import asyncio
import importlib
import os
import sys
import traceback
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from decks135 import *  # noqa: E402, F403

from kioku.custom.decks import capsules, congrats, heatdata, heatmap  # noqa: E402

mw.pm.profileFolder = lambda: os.path.dirname(col.path)

# --- Remaining Time, as far as its sentence goes: its own settings and its own words ------------------------------------
ADDON = types.ModuleType("rt_rwkv")
ADDON.__path__ = [os.path.join(HERE, "..", "addons", "rt_rwkv")]
sys.modules["rt_rwkv"] = ADDON
rt_config, rt_bar = importlib.import_module("rt_rwkv.config"), importlib.import_module("rt_rwkv.bar")
RT = {**rt_config.DEFAULTS, "overview_estimate": True}
rt_config.get = lambda: dict(RT)
ADDON.settings_pages, ADDON.addon = (lambda *_a: None), object()
SAYS = {"seconds": 2520, "recall": 0.88}  # None: nothing to say


def on_overview(_overview, content):
    """The add-on's own hook (bar.py) with the estimate it is given here."""
    if RT["overview_estimate"] and SAYS["seconds"]:
        html = rt_bar.overview_html(SAYS["seconds"], SAYS["recall"], RT["clock_24h"])
        content.table += f'<div id="{rt_bar.FINISH}">{html}</div>'


gui_hooks.overview_will_render_content.append(on_overview)

# --- the decks ------------------------------------------------------------------------------------------------------
RIVERS = "Geography::Rivers and Lakes"
deck(RIVERS, cards=24)
deck("Geography::Mountains", cards=6)
deck("Geography::New Words", cards=5)
for name in (RIVERS, "Geography::Mountains"):
    cards = col.db.list("select id from cards where did=? order by id", IDS[name])
    col.db.executemany("update cards set queue=2, type=2, ivl=9, due=? where id=?", [(col.sched.today, c) for c in cards[: len(cards) // 2]])
    col.db.executemany("update cards set queue=1, type=1, left=1001, due=? where id=?", [(col.sched.day_cutoff - 80000, c) for c in cards[-2:]])
RIVER = col.db.scalar("select min(id) from cards where did=?", IDS[RIVERS])
col.db.executemany(
    "insert into revlog values (?,?,0,3,9,3,2500,5000,1)",
    [((col.sched.day_cutoff - 86400 * d - 9000) * 1000 + i, RIVER) for d in range(1, 300) for i in range(d * 7 % 13)],
)
col.set_config("reviewed", 1)

setting(page_moves=False)  # (or the first pictures are of a page that still grows into its place)

BOXES = """() => { const round = b => b && ({x: Math.round(b.left), y: Math.round(b.top), r: Math.round(b.right), b: Math.round(b.bottom), h: Math.round(b.height), w: Math.round(b.width)});
  const box = s => { const e = document.querySelector(s); return e && e.getClientRects().length ? round(e.getBoundingClientRect()) : null; };
  const e = document.scrollingElement, center = document.querySelector("body > center"), text = document.getElementById("rt-rwkv-finish");
  const table = document.querySelector("center > table"), kids = []; for (let s = table; s && (s = s.nextElementSibling);) { kids.push(s.id || s.className); }
  const tiles = [...document.querySelectorAll("center > table table tr")].map(r => ({...round(r.getBoundingClientRect()), text: r.cells[0].innerText.trim(), n: r.cells[1].innerText.trim(),
    top: Math.round(r.cells[1].getBoundingClientRect().top), over: Math.max(...[...r.cells].map(c => c.scrollWidth - c.clientWidth))})).sort((a, b) => a.x - b.x || a.y - b.y);
  const tabs = document.getElementById("kc-tabs");
  return {title: box("center > h3"), card: box("center > table table"), tiles, study: box("#study"), text: text && text.innerText.replace(/\\s+/g, " "), finish: box(".kc-finish"),
    sentence: box("#rt-rwkv-finish"), kids, buttons: [...document.querySelectorAll(".kc-actions a")].map(a => { const s = getComputedStyle(a, "::before"), b = a.getBoundingClientRect(), top = s.content === "none" ? 0 : parseFloat(s.top);
      return {text: a.innerText, ...round(b), shows: [Math.round(b.top + top), Math.round(b.bottom - top)]}; }), row: box(".kc-actions"), heat: box("#kc-heat"),
    tabs: tabs && tabs.offsetHeight ? Math.round(tabs.getBoundingClientRect().top) : 0, wide: e.scrollWidth - innerWidth, long: e.scrollHeight - e.clientHeight, y: Math.round(e.scrollTop),
    }; }"""


async def shot(ph, name):
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        await ph.pg.screenshot(path=os.path.join(OUT, f"{name}.png"))


async def opened(ph, name, tag=""):
    """The deck tapped: (the page at the tap, the page once Anki has drawn it)."""
    if mw.state != "deckBrowser":
        await ph.to("deckBrowser", 60)
    col.decks.set_current(IDS[name])
    HOLD[0] = True
    move("overview")
    await ph.follow(120)
    early = await ph.pg.evaluate(BOXES)
    if tag:
        await shot(ph, f"{tag}-early")
    n = ph.n
    finish()
    await ph.follow(320)
    late = await ph.pg.evaluate(BOXES)
    late["stayed"] = ph.n == n
    if tag:
        await shot(ph, tag)
    return early, late


def still(early, late):
    """What is on the page at the tap and after, at the same place."""
    keys = ("title", "card", "study", "finish", "row", "heat")
    return {k: (early[k], late[k]) for k in keys if early[k] != late[k]} if late["stayed"] else {"a new page": True}


async def main_page(ph):
    await ph.to("deckBrowser", 200)
    early, late = await opened(ph, RIVERS, "deck")
    names = [t["text"] for t in late["tiles"]]
    check("the counts beside each other, in the Today card's order", names == ["To Review", "Learning", "New"] and len({t["y"] for t in late["tiles"]}) == 1, late["tiles"])
    check("... each a third of the card", max(t["w"] for t in late["tiles"]) - min(t["w"] for t in late["tiles"]) <= 1 and late["card"]["w"] == 430, late["card"])
    check("... with its number", [t["n"] for t in late["tiles"]] == ["12", "2", "10"], [t["n"] for t in late["tiles"]])
    check("... at the tap already", [(t["text"], t["n"]) for t in early["tiles"]] == [(t["text"], t["n"]) for t in late["tiles"]], early["tiles"])
    today = await today_card(ph)
    check("... as high as the Today card is over the deck list", late["card"]["h"] == today, late["card"], today)
    check("under Study Now: the time to finish, the buttons, the heat map", late["kids"] == ["kc-finish", "kc-actions kc-small", "kc-heat"], late["kids"])
    check("... which is what the page itself says at the tap", early["kids"] == late["kids"] and early["text"] is None and late["text"].startswith("About 42m to finish today's cards"), early["kids"], late["text"])
    check("nothing moves as the sentence comes", not still(early, late), still(early, late))
    check("all of it is over the tab bar, without scrolling", max(late[k]["b"] for k in ("study", "sentence", "row", "heat")) < late["tabs"], late["sentence"], late["row"], late["heat"], late["tabs"])
    check("the three buttons in one line", [b["text"] for b in late["buttons"]] == ["Options", "Custom Study", "Description"] and len({b["y"] for b in late["buttons"]}) == 1, late["buttons"])
    check("... 32 px high to the eye, 52 px (44 points) to a finger", all(b["h"] == 52 and b["shows"][1] - b["shows"][0] == 32 for b in late["buttons"]), late["buttons"])
    s, a, h = late["study"], late["buttons"][0]["shows"], late["heat"]
    check("... 10 px under the sentence, the heat map 16 px under them", (a[0] - late["sentence"]["b"], h["y"] - a[1]) == (10, 16), late["sentence"], a, h)
    above = await ph.pg.evaluate("(p) => { const e = document.elementFromPoint(p[0], p[1]); return e && e.closest('a') ? e.closest('a').innerText : e.id || e.tagName; }",
                                 [late["buttons"][1]["x"] + 40, a[0] - 8])
    check("a tap a little over a button is that button's", above == "Custom Study", above)
    check("(the card and Study Now where they were to each other)", s["y"] - late["card"]["b"] == 16, s, late["card"])


async def today_card(ph):
    """How high the deck list's Today card is."""
    was, mw_state = col.decks.get_current_id(), mw.state
    await ph.to("deckBrowser", 60)
    high = await ph.pg.evaluate("() => Math.round(document.getElementById('kc-today').getBoundingClientRect().height)")
    col.decks.set_current(was)
    await ph.to(mw_state, 320)
    return high


async def the_sentence(ph):
    for name, seconds, recall in (("without what RWKV expects, which comes later", 2520, None), ("a long one", 3 * 3600 + 59 * 60, 0.99), ("a short one", 60, 0.9)):
        SAYS.update(seconds=seconds, recall=recall)
        early, late = await opened(ph, RIVERS)
        check(f"nothing moves: {name}", not still(early, late) and late["sentence"]["h"] > 30, still(early, late), late["finish"])
        if recall is None:
            top = late["sentence"]["y"]
            await ph.pg.evaluate("h => { document.getElementById('rt-rwkv-finish').innerHTML = h; }", rt_bar.overview_html(2520, 0.88, False))
            then = await ph.pg.evaluate(BOXES)
            check("... nor as that comes", "expected recall" in then["text"] and then["sentence"]["y"] == top and not still(late, {**then, "stayed": True}), then["text"], still(late, {**then, "stayed": True}))
    SAYS.update(seconds=2520, recall=None)
    early, late = await opened(ph, "Geography::New Words")
    check("a deck with new cards only: room for one line, which it takes", early["finish"] and not still(early, late) and 20 < late["finish"]["h"] < 40, late["finish"], still(early, late))
    SAYS.update(recall=0.88)
    was = RT["overview_estimate"]
    RT["overview_estimate"] = False
    early, late = await opened(ph, RIVERS, "no-sentence")
    check("Time to Finish off: no room for it", early["finish"] is late["finish"] is None and not still(early, late), early["finish"], still(early, late))
    check("... the buttons 16 px under Study Now", late["buttons"][0]["shows"][0] - late["study"]["b"] == 16, late["buttons"][0], late["study"])
    RT["overview_estimate"] = was
    ADDON.addon = None
    gui_hooks.overview_will_render_content.remove(on_overview)
    early, late = await opened(ph, RIVERS)
    check("without the add-on, too", early["finish"] is late["finish"] is None and not still(early, late), early["finish"], still(early, late))
    ADDON.addon = object()
    gui_hooks.overview_will_render_content.append(on_overview)
    SAYS.update(seconds=0)
    early, late = await opened(ph, RIVERS)
    check("it has nothing to say: no hole is left", late["finish"] is None and late["buttons"][0]["shows"][0] - late["study"]["b"] == 16, late["finish"], late["buttons"][0])
    SAYS.update(seconds=2520)


async def widths(ph):
    """From a tablet to very large text: the page's width is what the size of the text leaves of the phone's; Text Size of the decks
    is another, by the browser's own scaling, which Chromium has on a phone only."""
    small = await Phone(await ph.pg.context.browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True, is_mobile=True)).on()
    ROWS = ((196, 100), (302, 130), (252, 130), (302, 160))
    for width, size in ((462, 85), (462, 100), (393, 100), (302, 100), (252, 100), (196, 100), (462, 130), (462, 160), (302, 130), (252, 130), (302, 160), (980, 100)):
        await small.pg.set_viewport_size({"width": width, "height": 890})
        setting(decks_text=size)
        early, late = await opened(small, RIVERS, f"w{width}-{size}")
        rows = len({t["x"] for t in late["tiles"]}) == 1
        check(f"{width} px, text {size} %: every word of the counts has its room", max(t["over"] for t in late["tiles"]) <= 0 and late["wide"] <= 0, late["tiles"], late["wide"])
        check(f"... {'under' if rows else 'beside'} each other", rows == ((width, size) in ROWS), late["tiles"])
        check("... and nothing moves", not still(early, late), still(early, late))
        check("... a button is at least 44 points high", min(b["h"] for b in late["buttons"]) * 393 / width >= 44 or width > 462, late["buttons"])
        if rows:
            check("... in rows as they were, New first", [t["text"] for t in late["tiles"]] == ["New", "Learning", "To Review"] and all(t["h"] >= 48 for t in late["tiles"]), late["tiles"])
    await small.pg.close()
    pg = ph.pg
    setting(decks_text=100)
    await pg.set_viewport_size({"width": 196, "height": 890})
    await opened(ph, RIVERS)
    await pg.set_viewport_size({"width": 462, "height": 890})
    await pg.wait_for_timeout(60)
    got = await pg.evaluate(BOXES)
    check("wider again: beside each other again", len({t["y"] for t in got["tiles"]}) == 1, got["tiles"])
    await pg.set_viewport_size({"width": 1002, "height": 462})
    early, late = await opened(ph, RIVERS, "side")
    check("on its side: the counts, Study Now and the buttons in view", not still(early, late) and late["buttons"][0]["b"] < 462 and len({t["y"] for t in late["tiles"]}) == 1, late["buttons"], late["tiles"])
    check("... the sentence in one line there", late["finish"]["h"] < 40, late["finish"])
    check("... the buttons answer over 44 points there too", all(b["h"] == 52 for b in late["buttons"]), late["buttons"])
    await pg.set_viewport_size({"width": 462, "height": 890})


async def other_pages(ph):
    pg = ph.pg
    # Unbury
    card = col.db.scalar("select id from cards where did=? and queue=0", IDS[RIVERS])
    col.sched.bury_cards([card])
    early, late = await opened(ph, RIVERS)
    check("cards were buried meanwhile: Unbury comes", [b["text"] for b in late["buttons"]] == ["Options", "Custom Study", "Unbury", "Description"], late["buttons"])
    check("... in the same line", not still(early, late) and len({b["y"] for b in late["buttons"]}) == 1, still(early, late), late["buttons"])
    early, late = await opened(ph, RIVERS, "unbury")
    check("... and is there at once the next time", [b["text"] for b in early["buttons"]] == [b["text"] for b in late["buttons"]] and len(early["buttons"]) == 4, early["buttons"])
    col.sched.unbury_deck(IDS[RIVERS])
    await opened(ph, RIVERS)
    early, late = await opened(ph, RIVERS)
    check("... until none are", len(early["buttons"]) == len(late["buttons"]) == 3, early["buttons"])

    # a filtered deck
    did = IDS["Exam"] = int(col.decks.new_filtered("Exam"))
    config = col.sched.get_or_create_filtered_deck(did)
    config.config.search_terms[0].search = f'deck:"{RIVERS}"'
    col.sched.add_or_update_filtered_deck(config)
    await ph.to("deckBrowser", 60)
    early, late = await opened(ph, "Exam", "filtered")
    check("a filtered deck has its own buttons, over the heat map", [b["text"] for b in late["buttons"]] == ["Options", "Rebuild", "Empty"] and late["kids"][-1] == "kc-heat" and not still(early, late), late["buttons"], still(early, late))
    col.sched.empty_filtered_deck(did)
    col.decks.remove([did])
    await ph.to("deckBrowser", 60)

    # a description
    d = col.decks.get(IDS[RIVERS])
    d["desc"] = "The <b>longest rivers</b> of each continent, and the lakes they come from. " * 3
    col.decks.save(d)
    await ph.to("deckBrowser", 60)
    early, late = await opened(ph, RIVERS, "description")
    top = await pg.evaluate("() => { const b = document.querySelector('center > .descfont').getBoundingClientRect(); return [Math.round(b.top), Math.round(b.bottom)]; }")
    check("a deck's description is over the counts", late["title"]["b"] <= top[0] and top[1] <= late["card"]["y"] and not still(early, late), top, late["card"], still(early, late))
    d["desc"] = ""
    col.decks.save(d)
    await opened(ph, RIVERS)  # (at the tap it is still as last read: a new page, once)

    # the heat map off, and Anki's own bar
    setting(heat_deck=False)
    early, late = await opened(ph, RIVERS, "no-heat")
    check("the heat map off: the buttons are last", late["kids"] == ["kc-finish", "kc-actions kc-small"] and late["heat"] is None and not still(early, late), late["kids"], still(early, late))
    setting(heat_deck=True)
    wanted, capsules.wanted = capsules.wanted, lambda _screen: False
    early, late = await opened(ph, RIVERS)
    check("Anki's own bar in view: no small buttons, and no room for them", late["kids"] == ["kc-finish", "kc-heat"] and not late["buttons"] and not still(early, late), late["kids"], still(early, late))
    capsules.wanted = wanted

    # another add-on
    def adds(_overview, content):
        content.table += "<div class=mine style='height: 40px'>of another add-on</div><p class=mine>and more</p>"

    def adds_text(_overview, content):
        content.table += "just text, and <i>an element</i>"

    gui_hooks.overview_will_render_content.append(adds)
    _early, late = await opened(ph, RIVERS, "another")
    check("what another add-on puts there is under the buttons, over the heat map", late["kids"] == ["kc-finish", "kc-actions kc-small", "mine", "mine", "kc-heat"], late["kids"])
    check("... and goes into the open page", late["stayed"])
    gui_hooks.overview_will_render_content.remove(adds)
    gui_hooks.overview_will_render_content.append(adds_text)
    _early, late = await opened(ph, RIVERS)
    words = await pg.evaluate("() => document.querySelector('body > center').innerText")
    check("... loose text too, and nothing is lost", "just text, and an element" in words and late["kids"][-1] == "kc-heat" and "kc-actions kc-small" in late["kids"] and "About 42m" in words, late["kids"])
    check("... the buttons still over the heat map", late["row"]["b"] <= late["heat"]["y"], late["row"], late["heat"])
    gui_hooks.overview_will_render_content.remove(adds_text)
    await ph.to("deckBrowser", 60)

    # the density, and what more there may be
    for how, padding in (("compact", 7), ("roomy", 15)):
        setting(density=how)
        early, late = await opened(ph, RIVERS, how)
        today = await today_card(ph)
        check(f"{how.title()}: the counts' card is as high as the Today card", late["card"]["h"] == today and not still(early, late), late["card"], today)
    setting(density="standard")
    await opened(ph, RIVERS)
    await pg.evaluate("""() => { document.querySelector(".review-count").insertAdjacentHTML("afterend", " <span class=review-limit>(≤1480)</span> <span class=bury-count title=x>+23</span>");
      kcTidy(); }""")
    got = await pg.evaluate(BOXES)
    await shot(ph, "limit")
    check("how many more there may be stands small beside the number", len({t["y"] for t in got["tiles"]}) == 1 and max(t["over"] for t in got["tiles"]) <= 0 and "≤1480" in got["tiles"][0]["n"], got["tiles"])

    # the finished deck's page and the list's end: the same buttons, where they were
    await ph.to("deckBrowser", 60)
    end = await pg.evaluate("""() => { const a = document.querySelector(".kc-actions a"), r = document.querySelector(".kc-actions").getBoundingClientRect(), h = document.getElementById("kc-heat").getBoundingClientRect();
      const s = getComputedStyle(a, "::before"); return [a.offsetHeight, a.offsetHeight - 2 * parseFloat(s.top), Math.round(r.top + parseFloat(s.top) - h.bottom)]; }""")
    check("the deck list's buttons: 44 points to a finger, and 26 px under the heat map as before", end == [52, 32, 26], end)


async def sizes(ph):
    """Nothing of it where All Changes or the iOS look is off."""
    setting(ios_pages=False)
    await ph.to("deckBrowser", 60)
    col.decks.set_current(IDS[RIVERS])
    await ph.to("overview", 200)
    kids = (await ph.pg.evaluate(BOXES))["kids"]
    check("the iOS look off: what add-ons add in their own order", kids[:2] == ["kc-heat", "rt-rwkv-finish"] or kids[:2] == ["rt-rwkv-finish", "kc-heat"], kids)
    setting(ios_pages=True)
    check("no script fails in a page", not ph.errors, ph.errors)


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True, device_scale_factor=1)
        ph = await Phone(ctx).on()
        only = os.environ.get("PART", "")
        mw.state = "startup"
        for part in (main_page, the_sentence, widths, other_pages, sizes):
            if not only or part.__name__ == only:
                await part(ph)
        await browser.close()


try:
    asyncio.run(main())
except Exception:  # (or the browser would keep it from ending)
    traceback.print_exc()
    FAILS.append("crash")
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
