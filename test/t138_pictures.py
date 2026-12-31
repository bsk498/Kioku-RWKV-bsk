"""-138, the README's picture of a deck's page (pictures.py) has what the app shows there, in the app's order: the counts, Study
Now, the time to finish that Remaining Time says, the small buttons, the heat map last (custom/decks/underdeck.py). All of it over
the tab bar. The year on the heat map has days behind it and days ahead, also in a picture made in January.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_pictures.py
"""

import datetime
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0]]
sys.path.insert(0, HERE)
os.environ.setdefault("KC_PICTURE", "0")
FAILS, COUNT = [], [0]


def check(name, ok, *detail):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else [str(d)[:600] for d in detail]), flush=True)
    if not ok:
        FAILS.append(name)


import pictures  # noqa: E402
import screens84  # noqa: E402

PAGE = []
BOXES = """() => { const at = s => { const e = document.querySelector(s), b = e && e.getBoundingClientRect(); return b && b.height ? [Math.round(b.top), Math.round(b.bottom)] : null; };
  return ["center > table table", "#study", ".kc-finish", ".kc-actions", "#kc-heat", "#kc-tabs"].map(at); }"""
shoot = screens84.shoot


async def looked_at(s, out, tag, only=None, scale=2):
    """The picture as ever, and the page in it as it is drawn there."""
    frame = s.frame
    s.frame = lambda top, page, *more: PAGE.append(page) or frame(top, page, *more)
    await shoot(s, out, tag, only, scale)
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await screens84.paths.launch(p)
        ctx, page = await screens84.open_frame(browser, frame("", PAGE[-1]), 1)
        PAGE.append(await screens84.frame_of(page, "page").evaluate(BOXES))
        await browser.close()


screens84.shoot = looked_at
with tempfile.TemporaryDirectory() as out:
    pictures.screens("deck", out)
    check("(a picture is made)", os.path.getsize(os.path.join(out, "deck.png")) > 100_000)
html, boxes = PAGE
said = re.sub("<[^>]+>", "", html)
check("Remaining Time's sentence is on it, in its own words", re.search(r"About 42m to finish today's cards \(done ≈ [\d:]+ [AP]M\) · expected recall \d\d%", said))
order = [b and b[0] for b in boxes[:5]]
check("the counts, Study Now, the time to finish, the buttons, the heat map", None not in order and order == sorted(order), boxes)
check("... all of it over the tab bar", all(b and b[1] < boxes[5][0] for b in boxes[:5]), boxes)
heat = pictures.history(52)
first = datetime.date(1970, 1, 1) + datetime.timedelta(heat.today)
year = [(datetime.date(first.year, 1, 1) - first).days, (datetime.date(first.year, 12, 31) - first).days]
check("the year on the heat map has reviews and cards due", sum(day >= year[0] for day in heat.done) > 200 and sum(day <= year[1] for day in heat.due) > 60, first)
print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed", FAILS or "")
sys.stdout.flush()
os._exit(bool(FAILS))
