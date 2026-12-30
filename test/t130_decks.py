"""-130: a subdeck carried to the top of the deck list goes to the main list (deckmenu.js): the place for it is the list's
own head, and all above it counts too; with the head scrolled away it is at the screen's top. Needs Playwright.

    [OUT130=folder] python3 t130_decks.py
"""
import asyncio
import os
import sys

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import screens84  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


scr = screens84.Screens(night=False)
from kioku.custom.decks import deckmenu, pagelook  # noqa: E402

OUT = os.environ.get("OUT130")
ROWS = """() => [...document.querySelectorAll('tr.deck')].map(r => { const n = r.querySelector('td.decktd').firstChild, b = r.getBoundingClientRect();
  return {id: r.id, level: n && n.nodeType === 3 ? (n.data.match(/\\u00a0/g) || []).length : 0, y: b.top + b.height / 2, top: b.top}; })"""
SEEN = """() => { const t = document.getElementById('kd-top'), b = t && t.getBoundingClientRect(), l = document.querySelector('table.kc-decks').getBoundingClientRect();
  return {top: t && [b.top, b.bottom, b.left - l.left, b.right - l.right], on: !!t && t.classList.contains('kd-into'),
    says: (document.querySelector('#kd-ghost span') || {}).textContent, first: document.querySelector('tr.deck').getBoundingClientRect().top, y: scrollY}; }"""


async def carry(name, size, more_rows=0):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("deckBrowser", ""), scr.decks()), 2 if OUT else 1)
        errs, sent = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.set_viewport_size({"width": size[0], "height": size[1]})
        await pg.wait_for_timeout(300)
        f = screens84.frame_of(pg, "page")
        if more_rows:  # (a list longer than the screen: its rows again, after the last)
            await f.evaluate("""n => { const rows = [...document.querySelectorAll('tr.deck')], last = rows[rows.length - 1];
                for (let i = 0; i < n; i++) { const r = rows[i % rows.length].cloneNode(true); r.id = String(9000 + i); last.parentNode.appendChild(r); } }""", more_rows)
        cdp = await ctx.new_cdp_session(pg)
        loaded = []
        frame = await pg.evaluate("document.querySelector('iframe[name=page]').getBoundingClientRect().top")

        async def relay():
            for _w, msg in await pg.evaluate("window.__sent.splice(0)"):
                sent.append(str(msg))
                if msg == "kcdk:lift" and not loaded:
                    loaded.append(True)
                    await f.evaluate("js => { (0, eval)(js); }", deckmenu.load_js())

        async def touch(kind, y=0.0):
            await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": 170, "y": frame + y}]})

        async def drag(row, to, stay=0, shot=None, between=None):
            """The row held, carried to a height on the page and let go: what the page looked like, what it asked for."""
            sent.clear()
            await pg.wait_for_timeout(450)
            await touch("touchStart", row["y"])
            await pg.wait_for_timeout(390)
            await relay()
            await pg.wait_for_timeout(30)
            for k in range(1, 9):
                await touch("touchMove", row["y"] + (to - row["y"]) * k / 8)
                await pg.wait_for_timeout(14)
                if between and k == 4:
                    await between()
            await pg.wait_for_timeout(stay)
            seen = await f.evaluate(SEEN)
            if shot and OUT:
                await pg.screenshot(path=os.path.join(OUT, shot))
            await touch("touchEnd")
            await pg.wait_for_timeout(30)
            await relay()
            return seen, [m for m in sent if m.startswith("kcdk:move")]

        rows = await f.evaluate(ROWS)
        sub = next(r for r in rows if r["level"])
        to_main = [f"kcdk:move:{sub['id']}:0"]
        if not more_rows:
            seen, asked = await drag(sub, rows[0]["top"] - 20, shot=f"drag-{name}.png")
            check(f"{name}: let go on the list's own head, it is in the main list", asked == to_main, asked)
            check(f"{name}: the place is there, as wide as the list and right above its first deck", seen["on"] and seen["top"]
                  and abs(seen["top"][1] - seen["first"]) <= 2 and abs(seen["top"][2]) < 1 and abs(seen["top"][3]) < 1, seen)
            check(f"{name}: the deck says where it goes", seen["says"] == "To the main list", seen["says"])
            seen, asked = await drag(sub, 40)
            check(f"{name}: let go above the list, by the page's title: the same", asked == to_main and seen["on"], (seen, asked))
            top = next(r for r in rows if not r["level"] and r is not rows[0])
            seen, asked = await drag(top, rows[0]["top"] - 20)
            check(f"{name}: a deck that is in the main list has no such place", not asked and seen["top"] is None, (seen, asked))
            seen, asked = await drag(sub, rows[-1]["y"] if not rows[-1]["level"] else next(r for r in rows[4:] if not r["level"])["y"])
            check(f"{name}: a deck lower down still takes it", len(asked) == 1 and not asked[0].endswith(":0"), asked)

            def anew(which):
                """Rows made anew under the finger, as inplace.js puts them in."""
                return """([id, held]) => { [...document.querySelectorAll('tr.deck')].forEach(r => {
                    if ((r.id === id) === held) { const t = document.createElement('tbody'); t.innerHTML = r.outerHTML;
                    t.firstChild.classList.remove('kd-moving', 'kd-into'); r.replaceWith(t.firstChild); } });
                    kcShut(); }""", [sub["id"], which]

            async def turned():
                await f.evaluate(*anew(False))
                await pg.set_viewport_size({"width": size[1], "height": size[0]})
                await pg.wait_for_timeout(120)

            async def its_own():
                await f.evaluate(*anew(True))

            seen, asked = await drag(sub, 100, between=its_own)
            await pg.wait_for_timeout(250)
            left = await f.evaluate("document.querySelectorAll('#kd-ghost, #kd-top, .kd-moving, .kd-into').length")
            check(f"{name}: the held deck's own row made anew: let go of, and nothing stays behind", not asked and seen["top"] is None and not left, (seen, asked, left))
            seen, asked = await drag(sub, 100, between=turned)
            check(f"{name}: the other rows made anew and the phone turned: the place goes with the list", asked == to_main and seen["on"] and seen["top"]
                  and abs(seen["top"][1] - seen["first"]) <= 2 and abs(seen["top"][2]) < 1 and abs(seen["top"][3]) < 1, (seen, asked))

            async def one_above():
                """A sync has brought a deck that comes before the others: the rows that were there stay."""
                await f.evaluate("""() => { const first = document.querySelector('tr.deck'), t = document.createElement('tbody');
                    t.innerHTML = first.outerHTML; t.firstChild.id = '4242'; t.firstChild.classList.remove('kd-moving', 'kd-into');
                    first.before(t.firstChild); }""")

            seen, asked = await drag(sub, 100, between=one_above)
            check(f"{name}: a deck came in above the first: the place is over that one", seen["top"] and abs(seen["top"][1] - seen["first"]) <= 2, seen)
        else:
            await f.evaluate("scrollTo(0, 520)")
            await pg.wait_for_timeout(100)
            now = [r for r in await f.evaluate(ROWS) if r["level"] and 200 < r["y"] < 500]
            seen, asked = await drag(now[0], 100)
            check(f"{name}: scrolled down, the place is at the screen's top", seen["top"] and 8 <= seen["top"][0] <= 12, seen)
            seen, asked = await drag(now[0], 30, shot=f"drag-{name}.png")
            check(f"{name}: let go there, the deck is in the main list", asked == [f"kcdk:move:{now[0]['id']}:0"] and seen["on"], (seen, asked))
            check(f"{name}: held there, the list comes back to its start", seen["y"] < 520, seen["y"])
            await f.evaluate("scrollTo(0, 520)")
            await pg.wait_for_timeout(100)
            seen, asked = await drag(now[0], 30, stay=1500)
            check(f"{name}: at its start the place is the list's head again, and the finger still means it", seen["y"] == 0
                  and abs(seen["top"][1] - seen["first"]) <= 2 and asked == [f"kcdk:move:{now[0]['id']}:0"], (seen, asked))
        check(f"{name}: no script errors", not errs, errs)
        await ctx.close()
        await browser.close()


async def main():
    pagelook._phone = lambda: True
    # (each in its own browser, side by side; the pages are made one after another)
    await asyncio.gather(carry("upright", (462, 1002)), carry("long", (462, 1002), 24))


asyncio.run(main())
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.exit(1 if failed else 0)
