"""-130: the Today card has its place in the deck list's first frame (pagelook.TODAY), so the list doesn't move down for it;
counts put into an open list as text (inplace.js). Needs Playwright.
"""
import asyncio
import os
import re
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
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.decks import pagelook, tablename  # noqa: E402

# --- the Today card's place ------------------------------------------------------------------------------------------------------------------
def words(card):
    return re.findall(r'<div class="kc-tile (kc-\w+)[^"]*"><b>.*?</b><span>(\w+)</span>', card)


FRAMES = """() => { window.__at = []; const see = () => { const t = document.querySelector('table.kc-decks'); if (t) { __at.push([Math.round(t.getBoundingClientRect().top * 10) / 10,
  (document.getElementById('kc-today') || {}).textContent || '']); } }; new MutationObserver(see).observe(document, {childList: true, subtree: true});
  document.addEventListener('DOMContentLoaded', () => { see(); setTimeout(see, 60); }); }"""


ROW = "<tr class='deck' id='7'><td class=decktd>A</td><td>" + "".join(
    f'<span id="deck-7-{kind}-count" class="{kind}-count">3</span>' for kind in ("review", "learn", "new")) + "</td></tr>"


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 462, "height": 900})
        for named, page in (("with counts", scr.decks()), ("nothing left", re.sub(r'(<span id="deck-\d+-[a-z]+-count" class=")[^"]*("[^>]*>)[^<]*', r"\1zero-count\g<2>0", scr.decks()))):
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.add_init_script(f"({FRAMES})()")
            await pg.route("**/*", lambda r: r.fulfill(status=200, content_type="text/html", body=page) if r.request.url.endswith("/list") else r.abort())
            await pg.goto("http://kioku.test/list")
            await pg.wait_for_timeout(250)
            at = await pg.evaluate("window.__at")
            check(f"{named}: the list doesn't move down for the card", len(at) > 1 and max(a[0] for a in at) - min(a[0] for a in at) <= 1, at[:2], at[-2:])
            text = await pg.evaluate("document.getElementById('kc-today').textContent")
            check(f"{named}: one card, with its figures", await pg.evaluate("document.querySelectorAll('#kc-today').length") == 1
                  and ("All Caught Up" in text if named == "nothing left" else re.search(r"\d+Due\d+Learning\d+New", text)), text)
            if named == "with counts":
                drawn = await pg.evaluate("document.getElementById('kc-today').outerHTML")
                check("... its place has the tiles today.js draws", words(pagelook.TODAY) == words(drawn) and len(words(drawn)) == 3, words(drawn), words(pagelook.TODAY))
            await pg.close()
        # a change put into the open page: the counts, with a title that has signs in it
        pg = await ctx.new_page()
        await pg.set_content(f"<body><center><table class=kc-decks><tbody>{ROW}</tbody></table></center>")
        change = {"list": True, "n": 1, "page": 0, "counts": [["deck-7-review-count", "review-count", "can&#x27;t &amp; won&#x27;t", "?"],
                                                             ["deck-7-new-count", "zero-count", "", "0"], ["deck-7-learn-count", "learn-count", "", "&lt;1"]]}
        await pg.evaluate("window.pycmd = m => { window.__no = m; }")
        await pg.evaluate("js => { (0, eval)(js); }", assets.load("decks/inplace.js", CHANGE=change))
        got = await pg.evaluate("[...document.querySelectorAll('[id$=-count]')].map(e => [e.className, e.title, e.textContent])")
        check("counts put in: number, colour and title, signs and all", got == [["review-count", "can't & won't", "?"], ["learn-count", "", "<1"], ["zero-count", "", "0"]],
              got, await pg.evaluate("window.__no"))
        await browser.close()


asyncio.run(main())
check("(the table's name)", tablename.NAMED in scr.decks() and scr.decks().index('id="kc-today"') < scr.decks().index(tablename.NAMED))

print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
