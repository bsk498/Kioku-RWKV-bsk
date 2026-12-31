"""-101: the heat map's box in the deck list's color (deckskin.GLOW_CSS), RWKV's graph on the last 30 reviews (rwkvgraphs.Cards).

    python3 t101.py [OUT]    (OUT: pictures of the graph and the page too)
"""
import asyncio
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = sys.argv[:1]
import paths  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env()
from aqt.qt import QPainter  # noqa: E402

from kioku.custom.core import assets  # noqa: E402
from kioku.custom.decks import deckskin  # noqa: E402
from kioku.custom.rwkv import rwkvgraphs, rwkvlog  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- the graph -----------------------------------------------------------------------------------------------------------
answers = [(i % 7 != 3, .55 + (i * 37 % 45) / 100) for i in range(45)]
rwkvlog.today = lambda: []
rwkvlog.known = lambda: True
drawn = []


class Painter(QPainter):
    def drawEllipse(self, *a):  # noqa: N802
        drawn.append((a[0].x(), a[0].y()))
        super().drawEllipse(*a)


rwkvgraphs.QPainter = Painter
for place, compact, width, inset in (("in the drop-down", 52, 216, 18), ("on its page", 0, 430, 16)):
    graph = rwkvgraphs.Cards(compact)
    graph.inset = inset
    graph.resize(width, graph.height())
    for done in (0, 1, 2, 12, 29, 30, 31, 45):
        rwkvlog.cards = lambda done=done: answers[:done]
        drawn.clear()
        picture = graph.grab()
        want = min(done, 30)
        title = f"Last {want} Reviews" if want > 1 else "Last Reviews"
        check(f"{place}, {done} reviews: {title}", graph.title == title and graph.rows == answers[:done][-30:], graph.title)
        spots = sorted(x for x, y in drawn if y > graph.head - 4)  # (not the key's ring beside "forgotten")
        check(f"{place}, {done} reviews: a dot for each, none on another", len(spots) == want
              and all(b - a > 4.5 for a, b in zip(spots, spots[1:])), spots)
        check(f"{place}, {done} reviews: inside the graph, clear of the scale", not spots or (spots[0] >= inset + 28 and spots[-1] <= width - inset), spots[:2])
        if OUT and done in (12, 45):
            os.makedirs(OUT, exist_ok=True)
            picture.save(os.path.join(OUT, f"graph-{width}-{done}.png"))


# --- the heat map's box ---------------------------------------------------------------------------------------------------
async def main():
    from playwright.async_api import async_playwright

    page = ("<table class=kc-decks><tr><td>Medicine</td></tr></table><div id=kc-today>Today</div>"
            "<section id=kc-heat>heat map</section>")
    look = "() => ['table.kc-decks', '#kc-today', '#kc-heat'].map(q => getComputedStyle(document.querySelector(q)).backgroundColor)"
    async with async_playwright() as p:
        browser = await paths.launch(p)
        pg = await browser.new_page(viewport={"width": 462, "height": 400})
        for night in (False, True):
            for key in [*deckskin.TINTS, "accent", "day", "plain"]:
                glow = deckskin.glow_css(key)
                cards = "#kc-today, table.kc-decks { background: var(--canvas-elevated); }"
                await pg.set_content(f"<!doctype html><html class='{'night-mode' if night else ''}'><head><style>:root {{ --canvas: #f5f5f5;"
                                     f" --canvas-elevated: #fff; }} :root.night-mode {{ --canvas: #2c2c2c; --canvas-elevated: #363636; }} {cards}"
                                     f"</style>{assets.style("decks/heatmap.css", COLOR="#34c759", NCOLOR="#30d158", FILL="#0071d6", NFILL="#0091ff")}<style>{glow}</style></head><body>{page}</body></html>")
                got = await pg.evaluate(look)
                check(f"{'dark' if night else 'light'}, {key}: the heat map's box as the deck list's", len(set(got)) == 1, got)
        await browser.close()


asyncio.run(main())
print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
