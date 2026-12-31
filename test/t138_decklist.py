"""-138, the deck list's rows, as Anki draws them over a real collection, loaded in a browser.

- The arrow that folds a deck (web/decks/decklist.css) answers over its row's whole height and out to the card's edge, in rows of
  every spacing and at every level, never in the next row; the tile and the name open the deck as before, and nothing looks
  different. A finger that starts there holds, carries and slides the row like one anywhere else; a controller folds as before.
  In a language written from right to left the tile and the name are on its other side, and open the deck there too.
- A long name has two lines (web/decks/longnames.js): broken between words only, "…" for what they don't hold; one line with "…"
  for a word wider than the line, in Compact rows and where two lines are higher than the row. No row is higher for it, and a list
  is the same to the pixel but for the names that have two lines. Again after a fold, a rename, a count that needs more room (one
  line again where a word no longer fits), another size of text, the phone turned; Due Only's rows and what Search Decks finds, too.
- The list beside the card on an iPad (sidelist.py) breaks its names alike.

    KIOKU_APP=… KIOKU_REAL=… [PART=arrow] python3 t138_decklist.py [OUT]
"""

import asyncio
import io
import os
import sys
import traceback

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from decks135 import *  # noqa: E402, F403

from anki import lang  # noqa: E402
from PIL import Image, ImageChops  # noqa: E402

from kioku.custom.decks import pagetext, sidebar, sidelist  # noqa: E402

LONG = "Capitals, Currencies and Official Languages"
WORD = "Donaudampfschifffahrtsgesellschaftskapitän"
MORE = "Folk Songs of Northern Scandinavia, with Their Melodies, Lyrics and Many Different Recordings"
for name in [n for n in IDS if "::" not in n]:
    col.decks.remove([IDS[name]])
IDS.clear()
for name, cards, fold in (
    (MORE, 2, False), ("Esperanto", 3, False), ("Geography", 0, False), (f"Geography::{LONG}", 9, False), ("Geography::Mountains and High Plateaus", 0, False),
    ("Geography::Mountains and High Plateaus::Übungen über Vulkane und Erdbeben", 4, False), ("Geography::Rivers", 0, True), ("Geography::Rivers::Asia", 3, False),
    ("Geography::Rivers::The Longest Rivers of Northern Europe", 0, False), ("Greek", 0, False), (WORD, 2, False), (f"Old {WORD} Decks", 1, False), ("Latin", 0, False), ("Latin::Verbs", 2, False),
    ("Atlas of Every Continent and Every Ocean", 1, False), *((f"Unit {i:02d}" + (" and Its Many Neighbours Across the Border" if i % 3 == 0 else ""), 0, False) for i in range(70)),
):
    deck(name, cards=cards, fold=fold)
col.decks.set_current(IDS["Esperanto"])
setting(page_moves=False)

ROWS = """() => { const top = document.scrollingElement.scrollTop; return [...document.querySelectorAll("tr.deck")].map(r => {
  const b = r.getBoundingClientRect(), a = r.querySelector("a.deck"), n = a.getBoundingClientRect(), c = r.querySelector(".collapse"), k = c.getBoundingClientRect(), i = r.querySelector(".kc-cover");
  const count = r.cells[1].querySelector("span"), t = i && i.getBoundingClientRect(), cell = r.cells[0], s = getComputedStyle(a), over = parseFloat(s.paddingTop) || 0;
  return {id: r.id, name: a.textContent, shown: b.height > 0, y: b.top + top, h: b.height, two: a.classList.contains("kc-two"), left: n.left, right: n.right, high: n.height - over,
    mid: (n.top + over + n.bottom) / 2 - b.top - b.height / 2, arrow: [k.left, k.top - b.top, k.width, k.height], arrowMid: k.top + k.height / 2 - b.top - b.height / 2, link: c.tagName === "A",
    tile: t && [t.left, t.right, t.top + t.height / 2 - b.top - b.height / 2], count: count.getBoundingClientRect().left, cut: a.scrollHeight > a.clientHeight + 4 && s.display !== "inline",
    size: parseFloat(s.fontSize), end: cell.getBoundingClientRect().right - parseFloat(getComputedStyle(cell).paddingRight)}; }); }"""
# (each word's pieces: a word broken in the middle has two on different lines)
BROKEN = """() => [...document.querySelectorAll("a.deck.kc-two, #kc-found b.kc-two")].filter(a => { const t = a.firstChild, r = document.createRange(); let at = 0;
  return a.textContent.split(/(?<=[\\s-])/).some(w => { r.setStart(t, at); r.setEnd(t, at + w.trimEnd().length); at += w.length;
    return new Set([...r.getClientRects()].map(b => Math.round(b.top))).size > 1; }); }).map(a => a.textContent)"""
AT_POINT = """([x, y]) => { const e = document.elementFromPoint(x, y), a = e && e.closest("a.collapse, a.deck, .opts"), r = e && e.closest("tr.deck");
  return [r && r.id, a ? a.className.split(" ")[0] || "opts" : "row"]; }"""
SEEN_FIRST = """(function look() { const c = document.querySelector("tr.deck");
  if (c && document.readyState !== "loading") { window.__first = document.querySelectorAll("a.deck.kc-two").length; return; } requestAnimationFrame(look); })();"""


async def shot(ph, name):
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        await ph.pg.screenshot(path=os.path.join(OUT, f"{name}.png"))


async def rows(ph, wait=0):
    """The rows by their names; wait: also those far down, whose names come a moment later."""
    if wait:
        await ph.pg.wait_for_timeout(wait)
    return {r["name"]: r for r in await ph.pg.evaluate(ROWS)}


async def anew(ph, **values):
    """The list loaded with other settings."""
    setting(**values)
    inplace.forget()
    mw.state = "startup"
    return await ph.to("deckBrowser", 200)


async def picture(ph):
    return Image.open(io.BytesIO(await ph.pg.screenshot())).convert("RGB")


# --- the arrow ----------------------------------------------------------------------------------------------------------
async def arrow(ph):
    for spacing, high in (("standard", 50), ("compact", 42), ("roomy", 60)):
        await anew(ph, density=spacing)
        got = await rows(ph)
        all_, folds = list(got.values()), [r for r in got.values() if r["link"] and r["y"] < 700]
        wrong = []
        for r in folds:
            end = r["tile"][0] if r["tile"] else r["left"]
            for x in (17, r["arrow"][0] - 6, r["arrow"][0] + 11, r["arrow"][0] + 24):
                for y in (r["y"] + 1, r["y"] + 8, r["y"] + r["h"] / 2, r["y"] + r["h"] - 8, r["y"] + r["h"] - 1):
                    hit = await ph.pg.evaluate(AT_POINT, [x, y])
                    if hit != [r["id"], "collapse"]:
                        wrong.append((r["name"], x, y - r["y"], hit))
            for x, what in ((end + 2, "row" if r["tile"] else "deck"), (r["left"] + 4, "deck")):  # (the tile; the name)
                hit = await ph.pg.evaluate(AT_POINT, [x, r["y"] + r["h"] / 2])
                if hit != [r["id"], what]:
                    wrong.append((r["name"], "not the arrow's", x, hit))
        check(f"{spacing}: {len(folds)} arrows answer over the row's whole height, from the card's edge to the tile or the name", len(folds) >= 3 and not wrong, wrong[:6])
        others = []
        for i, r in enumerate(all_[:10]):
            for x in (17, 30, 48):  # (at the edge of the next row and the one before)
                for y, near in ((r["y"] - 1, i - 1), (r["y"] + r["h"] + 1, i + 1)):
                    hit = await ph.pg.evaluate(AT_POINT, [x, y])
                    if 0 <= near and hit[0] != all_[near]["id"]:
                        others.append((r["name"], x, y - r["y"], hit))
        check("... and never in another row", not others, others[:6])
        bare = [r for r in all_ if not r["link"] and r["shown"]][:3]
        hits = [await ph.pg.evaluate(AT_POINT, [17, r["y"] + 25]) for r in bare]
        check("... a deck with none in it has no arrow, and opens there", hits == [[r["id"], "row"] for r in bare], hits)
        check(f"... its look and place are what they were, the rows {high} px", all(r["arrow"][2:] == [22, 22] and abs(r["arrowMid"]) < .6 and r["h"] == high for r in all_ if r["shown"]),
              [(r["name"], r["arrow"], r["h"]) for r in all_][:4])
    await anew(ph, density="standard")

    async def point(name, dx, dy):
        """What a real tap there asks for."""
        r = (await rows(ph))[name]
        await ph.pg.evaluate("window.__sent.length = 0")
        HOLD[0] = True
        await ph.pg.touchscreen.tap(dx if dx < 40 else r["left"] + 8, r["y"] - await ph.pg.evaluate("document.scrollingElement.scrollTop") + dy)
        await ph.pg.wait_for_timeout(80)
        return [m for m in await ph.sent() if m.startswith(("open:", "collapse:"))]

    geo, high = str(IDS["Geography"]), str(IDS["Geography::Mountains and High Plateaus"])
    check("a tap right over the arrow folds the deck", await point("Geography", 27, 3) == [f"collapse:{geo}"])
    finish()
    await ph.follow(200)
    check("... it is folded", LONG not in await rows(ph))
    check("a tap at the card's edge unfolds it", await point("Geography", 18, 46) == [f"collapse:{geo}"])
    finish()
    await ph.follow(200)
    check("... in a deck further in as well", await point("Mountains and High Plateaus", 20, 25) == [f"collapse:{high}"])
    finish()
    await ph.follow(200)
    await ph.to("deckBrowser", 60)

    # a finger on that strip that stays, moves on or slides
    r = (await rows(ph))["Rivers"]
    at = (34, r["y"] + 25)
    await ph.pg.evaluate("window.__sent.length = 0")
    await ph.finger("start", *at)
    await ph.pg.wait_for_timeout(700)
    await ph.follow(20)
    held = await ph.sent()
    await ph.finger("end")
    await ph.follow(500)
    check("held there, the row opens its menu, and the lift folds nothing", any(m.startswith("kcdk:hold:") for m in held) and not [m for m in await ph.sent() if m.startswith(("collapse", "open"))],
          held, await ph.sent())
    await anew(ph)
    await ph.pg.evaluate("window.__sent.length = 0")
    await ph.finger("start", *at)
    await ph.pg.wait_for_timeout(390)
    await ph.follow(20)
    for k in range(1, 8):
        await ph.finger("move", at[0] + 10, at[1] - 9 * k)
        await ph.pg.wait_for_timeout(15)
    ghost = await ph.pg.evaluate("(document.querySelector('#kd-ghost b') || {}).textContent")
    await ph.finger("move", at[0] + 10, at[1])  # (back to where it was: nothing is to be moved)
    await ph.pg.wait_for_timeout(30)
    await ph.finger("end")
    await ph.follow(300)
    check("... carried from there", ghost == "Rivers" and not [m for m in await ph.sent() if m.startswith(("collapse", "open"))], ghost, await ph.sent())
    await anew(ph)
    await ph.pg.evaluate("window.__sent.length = 0")
    await ph.finger("start", *at)
    for k in range(1, 12):
        await ph.finger("move", at[0] + 14 * k, at[1])
        await ph.pg.wait_for_timeout(16)
        await ph.follow(1)
    slid = await ph.pg.evaluate("[!!document.getElementById('kd-swipe'), document.querySelector(\"tr.deck[id='%s'] td\").style.transform]" % r["id"])
    await ph.finger("end")
    await ph.follow(450)
    check("... slid aside from there", slid[0] and "translateX" in slid[1] and not [m for m in await ph.sent() if m.startswith(("collapse", "open"))], slid, await ph.sent())
    await anew(ph)

    from kioku import gamepad

    src = open(os.path.join(paths.APP, "app", "kioku", "gamepad.py"), encoding="utf-8").read()
    script = getattr(gamepad, "DECK_SCRIPT", None) or src.split('DECK_SCRIPT = r"""')[1].split('"""')[0]
    rid = IDS["Geography::Rivers"]
    await ph.pg.evaluate(script % (rid, '"show"'))
    mark = await ph.pg.evaluate("[document.querySelectorAll('tr.kioku-pad').length, getComputedStyle(document.querySelector('tr.kioku-pad a.deck')).outlineStyle]")
    await shot(ph, "controller")
    await ph.pg.evaluate(script % (rid, '"right"'))
    await ph.pg.wait_for_timeout(60)
    await ph.follow(200)
    check("a controller marks the row and opens the fold", mark == [1, "solid"] and "Asia" in await rows(ph) and f"collapse:{rid}" in await ph.sent(), mark, await ph.sent())
    await ph.pg.evaluate(script % (IDS[f"Geography::{LONG}"], '"show"'))
    whole = await ph.pg.evaluate("""() => { const a = document.querySelector("tr.kioku-pad a.deck"), s = getComputedStyle(a), b = a.getBoundingClientRect(), c = a.parentNode.getBoundingClientRect(), by = parseFloat(s.outlineWidth) + parseFloat(s.outlineOffset);
      return [a.classList.contains("kc-two"), b.top - by - c.top, c.bottom - b.bottom - by, c.right - b.right - by, b.left + parseFloat(s.paddingLeft)]; }""")
    await shot(ph, "controller-long")
    check("... the mark round a name with two lines is whole, and the name stays", whole[0] and min(whole[1:4]) > -1 and whole[4] == (await rows(ph))["Rivers"]["left"], whole)
    await ph.pg.evaluate(script % (rid, '"show"'))
    await ph.pg.evaluate(script % (rid, '"left"'))
    await ph.follow(200)

    # Hebrew: the page is written from right to left
    kept, lang.current_lang = lang.current_lang, "he"
    await anew(ph)
    lang.current_lang = kept
    got, wrong = await rows(ph), []
    mirrored = await ph.pg.evaluate("document.documentElement.dir")
    for r in [r for r in got.values() if r["link"] and r["y"] < 700]:
        start, up = r["arrow"][0] + r["arrow"][2], r["y"] + r["h"] / 2  # (the card's edge is on the right)
        places = [(start + 6, "collapse"), (start - 11, "collapse"), (444, "collapse"), (r["right"] - 9, "deck"), ((r["left"] + r["right"]) / 2, "deck")]
        for x, what in [*places, ((r["tile"][0] + r["tile"][1]) / 2, "row")] if r["tile"] else places:
            hit = await ph.pg.evaluate(AT_POINT, [x, up])
            if hit != [r["id"], what]:
                wrong.append((r["name"], what, x, hit))
    await shot(ph, "rtl")
    check("written from right to left: the arrow answers out to its own edge, the tile and the name open the deck", mirrored == "rtl" and got["Geography"]["tile"] and not wrong, mirrored, wrong)
    await anew(ph)


# --- long names -----------------------------------------------------------------------------------------------------------
async def names(ph):
    await ph.pg.add_init_script(SEEN_FIRST)
    await anew(ph)
    first = await ph.pg.evaluate("window.__first")
    got = await rows(ph)
    two = [n for n, r in got.items() if r["two"]]
    await shot(ph, "names-462")
    check("a long name has two lines, from the first frame on", LONG in two and MORE in two and first and first >= 6, two, first)
    check("... one that fits hasn't", not {"Esperanto", "Geography", "Greek", "Rivers", "Latin", "Verbs", "Unit 01"} & set(two), two)
    check("... nor a word that is wider than the line, alone or with others", WORD in got and not got[WORD]["two"] and not got[f"Old {WORD} Decks"]["two"], two)
    check("only between words", await ph.pg.evaluate(BROKEN) == [], await ph.pg.evaluate(BROKEN))
    lines = {n: round(got[n]["high"] / got[n]["size"] / 1.16, 2) for n in two}
    check("two lines, no more", all(1.9 < v < 2.1 for v in lines.values()), lines)
    check("... \"…\" where they don't hold it", got[MORE]["cut"] and not got["Mountains and High Plateaus"]["cut"], got[MORE], got["Mountains and High Plateaus"])
    check("no name goes under its counts", all(r["right"] <= r["end"] + .5 <= r["count"] for r in got.values() if r["two"]), [(r["name"], r["right"], r["end"], r["count"]) for r in got.values() if r["two"]])
    check("in the middle of its row, with its arrow and its tile", all(abs(r["mid"]) < .6 and abs(r["arrowMid"]) < .6 and (not r["tile"] or abs(r["tile"][2]) < .6) for r in got.values() if r["two"] or r["right"] <= r["end"]),
          [(r["name"], r["mid"], r["arrowMid"], r["tile"]) for r in got.values() if abs(r["mid"]) > .5])
    check("every row as high as ever", {r["h"] for r in got.values()} == {50}, {r["h"] for r in got.values()})
    later = await rows(ph, 700)
    far = [r for r in later.values() if "Neighbours" in r["name"]]
    check("those far down a moment later, and nothing has moved", len(far) > 20 and all(r["two"] for r in far) and all(later[n]["y"] == got[n]["y"] for n in got), [r["name"] for r in far if not r["two"]][:3])

    # the same list with one line for every name: what differs?
    now = await picture(ph)
    load, pagelook.assets.load = pagelook.assets.load, lambda name, **more: "" if name == "decks/longnames.js" else load(name, **more)
    await anew(ph)
    pagelook.assets.load = load
    before, plain = await picture(ph), await rows(ph)
    undone = "() => { window.kcNames = null; document.querySelectorAll('a.deck.kc-two').forEach(e => { e.classList.remove('kc-two'); e.style.maxWidth = ''; }); }"
    bad = []
    for r in got.values():
        if r["y"] + r["h"] > 800:
            continue
        for x0, x1 in ((0, int(r["left"]) - 1 if r["two"] else 462), (int(r["end"]) + 2, 462)):
            box = (x0, round(r["y"]), x1, round(r["y"] + r["h"]))
            differs = ImageChops.difference(now.crop(box), before.crop(box))
            if max(high for _low, high in differs.getextrema()) > 40:  # (Chromium paints a tile's shades a little differently at times)
                bad.append((r["name"], box, differs.getbbox(), differs.getextrema()))
    check("the list is what it was to the pixel but for the names with two lines", not bad and not any(r["two"] for r in plain.values()) and {n: r["y"] for n, r in plain.items()} == {n: r["y"] for n, r in later.items()}, bad[:5])

    # (while a page comes in it is a little smaller or larger than it will be: page_enter.css)
    widths = "() => Object.fromEntries([...document.querySelectorAll('a.deck.kc-two')].map(e => [e.textContent, parseInt(e.style.maxWidth.split('- ')[1])]))"
    await anew(ph)
    await ph.pg.wait_for_timeout(600)
    still_ = await ph.pg.evaluate(widths)
    for way in ("back", "in"):
        setting(page_moves=True)
        await ph.to("overview", 100)
        HOLD[0] = True
        move("deckBrowser")
        html = mw.web.did[-1][1]  # (the page at the tap, from the counts that are known)
        mw.web.did[-1] = ("load", html.replace("kc-page-back 220ms", f"kc-page-{way} 3000ms").replace("kc-page-in 220ms", f"kc-page-{way} 3000ms"))
        await ph.follow(700)
        moving = await ph.pg.evaluate("() => { const c = document.querySelector('body > center'); return [getComputedStyle(c).transform, c.getAnimations().length]; }")
        seen = await ph.pg.evaluate(widths)
        check(f"as the page comes {way}: the same names, as wide", moving[0] != "none" and seen.keys() == still_.keys() and all(w <= seen[n] <= w + 1 for n, w in still_.items()), moving, {n: (w, seen.get(n)) for n, w in still_.items() if not w <= seen.get(n, 0) <= w + 1}, seen.keys() - still_.keys())
        finish()
        await ph.follow(100)
    setting(page_moves=False)

    for wide, some in ((393, True), (302, False), (1002, False)):
        await ph.pg.set_viewport_size({"width": wide, "height": 890 if wide < 500 else 462})
        await anew(ph)
        w = await rows(ph, 600)
        await shot(ph, f"names-{wide}")
        await ph.pg.evaluate(undone)
        o = await rows(ph)
        check(f"{wide} px: rows as high as with one line, no word broken, none under its counts", [r["h"] for r in w.values()] == [r["h"] for r in o.values()]
              and all(r["right"] <= r["end"] + .5 for r in w.values() if r["two"]) and (not some or w[LONG]["two"]), [(r["name"], r["h"]) for r in w.values() if r["h"] != 50][:4])
    await ph.pg.set_viewport_size({"width": 462, "height": 890})
    await anew(ph)
    await ph.pg.set_viewport_size({"width": 1002, "height": 462})
    await ph.pg.wait_for_timeout(250)
    side = await rows(ph)
    await ph.pg.set_viewport_size({"width": 462, "height": 890})
    await ph.pg.wait_for_timeout(250)
    back = await rows(ph)
    check("the phone turned: one line where there is room for it, and two again", not side[LONG]["two"] and back[LONG]["two"] and back[LONG]["right"] == got[LONG]["right"], side[LONG], back[LONG])

    for spacing, high in (("compact", 42), ("roomy", 60)):
        await anew(ph, density=spacing)
        c = await rows(ph, 600)
        await shot(ph, f"names-{spacing}")
        check(f"{spacing}: {'one line' if spacing == 'compact' else 'two lines'}, rows of {high} px", {r["h"] for r in c.values()} == {high} and c[LONG]["two"] == (spacing == "roomy"), c[LONG])
    await anew(ph, density="standard")


async def sizes(ph):
    """(a context of its own: only a phone's page takes another size of text)"""
    for size, two in ((100, True), (120, True), (130, False), (160, False), (70, True)):
        await anew(ph, decks_text=size)
        got = await rows(ph, 600)
        await shot(ph, f"text-{size}")
        check(f"Text Size for Decks at {size} %: rows of 50 px, {'two lines' if two else 'one line, two would be higher'}", {r["h"] for r in got.values()} == {50} and got[MORE]["two"] == two,
              {r["h"] for r in got.values()}, got[MORE])
    await anew(ph, decks_text=100)
    for size, two in ((150, False), (110, True), (100, True)):
        setting(decks_text=size)
        pagetext.apply()
        await ph.follow(150)
        got = await rows(ph)
        check(f"... set to {size} % while the list is there", {r["h"] for r in got.values()} == {50} and got[MORE]["two"] == two and got[MORE]["right"] <= got[MORE]["end"] + .5
              if two else not got[MORE]["two"], got[MORE])


async def changes(ph):
    """What happens to a list that is there."""
    river = str(IDS["Geography::Rivers"])
    d = col.decks.get(int(river))
    d["collapsed"] = True
    col.decks.save(d)
    await anew(ph, density="standard", decks_text=100)
    loads = ph.n
    await ph.tap(f"tr.deck[id='{river}'] a.collapse", 250)
    got = await rows(ph)
    long = "The Longest Rivers of Northern Europe"
    check("a deck unfolded in place: the names in it too", ph.n == loads and long in got and got[long]["two"] and got[LONG]["two"], got.get(long))
    d = col.decks.get(IDS["Greek"])
    d["name"] = "Griechische Wissenschaftsgeschichte"  # (its second word is nearly as wide as the line)
    col.decks.save(d)
    IDS[d["name"]] = IDS["Greek"]
    await ph.to("deckBrowser", 150)
    mw.deckBrowser.refresh()
    finish()
    await ph.follow(150)
    got = await rows(ph)
    check("... one renamed", ph.n == loads and got[d["name"]]["two"], ph.n - loads, got.get(d["name"]))
    wide = got[LONG]["right"]
    wider = "([id, n]) => { document.getElementById(`deck-${id}-review-count`).textContent = n; }"
    outside = "() => [...document.querySelectorAll('a.deck.kc-two')].filter(a => a.scrollWidth > a.clientWidth).map(a => [a.textContent, a.scrollWidth - a.clientWidth])"
    cut = []
    for count in ("148", "1480", "1234567"):
        await ph.pg.evaluate(wider, [IDS[f"Geography::{LONG}"], count])
        await ph.pg.wait_for_timeout(100)
        cut += [(count, *c) for c in await ph.pg.evaluate(outside)]
    got = await rows(ph)
    await shot(ph, "names-count")
    check("... a count that needs more room", got[LONG]["right"] < wide - 5 and all(r["right"] <= r["end"] + .5 <= r["count"] for r in got.values() if r["two"]), wide, got[LONG])
    check("... no word is cut by it: a name has one line again where one no longer fits", not cut and not got[d["name"]]["two"] and got[LONG]["two"], cut, got[d["name"]])
    await ph.pg.evaluate(wider, [IDS[f"Geography::{LONG}"], "9"])
    await ph.pg.wait_for_timeout(100)
    got = await rows(ph)
    check("... and two once the count is short again", got[d["name"]]["two"] and got[LONG]["right"] == wide, got[d["name"]], wide)
    await ph.tap(f"tr.deck[id='{river}'] a.collapse", 250)
    await anew(ph)

    # Due Only
    await ph.pg.evaluate("document.getElementById('kc-due-only').click()")
    await ph.pg.wait_for_timeout(250)
    got = await rows(ph)
    shown = [n for n, r in got.items() if r["shown"]]
    await shot(ph, "names-due-only")
    check("Due Only: the same rows", LONG in shown and got[LONG]["two"] and {got[n]["h"] for n in shown} == {50} and len(shown) < 20, shown)
    await ph.pg.evaluate("document.getElementById('kc-due-only').click()")
    await ph.pg.wait_for_timeout(700)
    got = await rows(ph)
    check("... and all of them again", all(r["two"] for r in got.values() if "Neighbours" in r["name"]))
    setting(due_only=False)

    # Search Decks
    found = """() => [...document.querySelectorAll('.kc-hit')].map(h => { const b = h.querySelector('b'), r = h.getBoundingClientRect(), n = b.getBoundingClientRect(), p = parseFloat(getComputedStyle(b).paddingTop) || 0;
      return {name: b.textContent, h: r.height, two: b.classList.contains('kc-two'), under: !!h.querySelector('small'), mid: (n.top + p + n.bottom) / 2 - r.top - r.height / 2, over: b.scrollWidth - b.clientWidth}; })"""
    await ph.pg.evaluate("document.getElementById('kc-seek').click()")
    await ph.pg.wait_for_timeout(120)
    await ph.pg.fill("#kc-find input", "o")
    await ph.pg.wait_for_timeout(200)
    hits = {h["name"]: h for h in await ph.pg.evaluate(found)}
    await shot(ph, "names-found")
    check("Search Decks: a long name of a deck without parents has two lines", hits[MORE]["two"] and abs(hits[MORE]["mid"]) < .6 and await ph.pg.evaluate(BROKEN) == [], hits[MORE])
    check("... one with its parents under it keeps its line, and no result is higher than it was", not any(h["two"] for h in hits.values() if h["under"]) and {round(h["h"]) for h in hits.values()} <= {56, 57}
          and hits[MORE]["h"] == 56, {h["h"] for h in hits.values()})
    await ph.pg.fill("#kc-find input", WORD[:8])
    await ph.pg.wait_for_timeout(200)
    hits = {h["name"]: h for h in await ph.pg.evaluate(found)}
    check("... a word that is wider than the line has one, with \"…\"", hits[WORD]["over"] > 0 and not hits[WORD]["two"], hits)
    await ph.pg.evaluate("document.getElementById('kc-cancel').click()")
    await ph.pg.wait_for_timeout(300)

    await anew(ph, ios_pages=False)
    check("the iOS look off: Anki's own list", await ph.pg.evaluate("[!!window.kcNames, document.querySelectorAll('.kc-two').length, getComputedStyle(document.querySelector('a.collapse'), '::after').content]")
          == [False, 0, "none"])
    await anew(ph, ios_pages=True)


# --- the list beside the card ---------------------------------------------------------------------------------------------
class Even:
    """Letters all 8 px wide."""

    def horizontalAdvance(self, text):  # noqa: N802
        return 8 * len(text)

    def elidedText(self, text, _mode, room):  # noqa: N802
        return text if 8 * len(text) <= room else text[: int(room // 8) - 1].rstrip() + "…"


def beside():
    say = getattr(sidelist, "lines", lambda name, room, m: [m.elidedText(name, None, room)])
    cases = {
        "Rivers": ["Rivers"],
        "Mountains and High Plateaus": ["Mountains and High", "Plateaus"],
        "Capitals, Currencies and Official Languages": ["Capitals, Currencies", "and Official Langua…"],
        "Pre-Classical and Post-Classical Authors": ["Pre-Classical and", "Post-Classical Auth…"],
        "Classical and Then Post-Classical": ["Classical and Then", "Post-Classical"],
        "Ancient, Old and Post-Classical Ones": ["Ancient, Old and", "Post-Classical Ones"],
        "Donaudampfschifffahrtsgesellschaft": ["Donaudampfschifffah…"],
        "Old Donaudampfschifffahrtsgesellschaft": ["Old Donaudampfschif…"],
        "A  B": ["A  B"],
    }
    got = {n: say(n, 160.5, Even()) for n in cases}
    check("beside the card: two lines, between words, \"…\" for the rest and for a word too wide", got == cases, {n: g for n, g in got.items() if g != cases[n]})
    tree = col.sched.deck_due_tree()
    window = aqt.qt.QWidget()  # (a window of its own would be as large as the phone)
    decks_ = sidelist.Decks(lambda *_a: None)
    decks_.setParent(window)
    decks_.setFixedSize(sidelist.WIDTH, 18 * sidelist.ROW)
    decks_.fill(sidebar._rows(tree), 0)
    window.show()

    def drawn():
        """Each row's picture, by its name."""
        view, out = decks_.viewport(), {}
        for i, r in enumerate(sidebar._rows(tree)):
            decks_.scrollToItem(decks_.item(i))
            at = decks_.visualItemRect(decks_.item(i))
            out[r["name"]] = view.grab(at).toImage()
        return out

    here = drawn()
    sidelist.lines, kept = (lambda name, room, m: [m.elidedText(name, sidelist.Qt.TextElideMode.ElideRight, int(room))]), sidelist.__dict__.get("lines")
    was = drawn()
    sidelist.lines = kept
    differ = {name for name in here if here[name] != was[name]}
    if OUT:
        os.makedirs(OUT, exist_ok=True)
        decks_.scrollToTop()
        decks_.grab().save(os.path.join(OUT, "beside.png"))
    check("... drawn: the long ones in two, the others as they were", {MORE, LONG} <= differ and not {"Esperanto", "Rivers", "Latin", WORD, f"Old {WORD} Decks", "Unit 01"} & differ, {MORE, LONG} - differ, [n for n in differ if not n.startswith('Unit')])
    check("... rows as high as they were", decks_.visualItemRect(decks_.item(0)).height() == sidelist.ROW == 46)


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        only = os.environ.get("PART", "")
        for part in (arrow, names, sizes, changes):
            if only and part.__name__ != only:
                continue
            ctx = await browser.new_context(viewport={"width": 462, "height": 890}, has_touch=True, is_mobile=part is sizes, device_scale_factor=1)
            ph = await Phone(ctx).on()
            ph.at = len(mw.web.did)
            await part(ph)
            check(f"({part.__name__}: no error in the page)", not ph.errors, ph.errors[:3])
            await ctx.close()
        await browser.close()


try:
    if os.environ.get("PART", "beside") == "beside":
        beside()
    if os.environ.get("PART") != "beside":
        asyncio.run(main())
except Exception:  # (or the browser would keep it from ending)
    traceback.print_exc()
    FAILS.append("crash")
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
