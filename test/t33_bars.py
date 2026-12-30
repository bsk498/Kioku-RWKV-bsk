"""In WebKit, with Anki's toolbar.css, Kioku's phone CSS and the kit's own:
the top bar's links never run under the status group (portrait with iOS's
status bar hidden, as in a screenshot of 2026-12-09), stay centred
when there is room, and draw closer together when there isn't; Review
Heatmap's stats line breaks between figures."""
import asyncio, os, sys

import paths

paths.fakes()
APP = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web")
from kioku import webscripts
from kioku.custom.bars import topbar
from kioku.custom.system import heatmap
from kioku.custom.core import assets

read = lambda rel: open(os.path.join(APP, rel), encoding="utf-8").read()

# an add-on's icon links at a 62.5 px pitch (seen: 50 pt at 80 % zoom), and the kit's status group
ICON = '<span style="display:inline-block;width:17px;height:17px;background:#ccc;margin:0 15.75px"></span>'
def bar(n_links=5, status=137, link=ICON):
    links = "\n".join(f'<a class=hitem id=l{i} href=#>{link}</a>' for i in range(n_links))
    right = f'<div id=kc-status style="display:flex;width:{status}px;height:14px;background:#888;flex:none"></div>' if status else ""
    return f"""<!doctype html><html><head>{webscripts.VIEWPORT_META}
<style>{read('css/toolbar.css')}</style><style id="{webscripts.PHONE_CSS_ID}">{webscripts.PHONE_CSS}</style>
<style>:root {{ --kc-top-h: 36px; --kc-top-text: 14px; }}{topbar.css()}</style>{assets.script("bars/topfit.js")}</head>
<body class="isMac fancy"><div class="header"><div class="left-tray">{topbar.MENU_BUTTON}</div>
<div class="toolbar">{links}</div><div class="right-tray">{right}</div></div></body></html>"""

BOXES = """() => { const r = s => { const e = document.querySelector(s); if (!e) return null; const b = e.getBoundingClientRect(); return [b.left, b.right, b.width]; };
  const items = [...document.querySelectorAll('.toolbar .hitem')].map(e => { const b = e.querySelector('span') ? e.querySelector('span').getBoundingClientRect() : e.getBoundingClientRect(); return [b.left, b.right]; });
  return { menu: r('#kc-menu'), status: r('#kc-status'), items, w: document.documentElement.clientWidth, h: document.documentElement.offsetHeight }; }"""

HEAT = """<div class="streak">
    <span class="streak-info">Daily average:</span> <span class="sstats">240 cards</span>
    <span class="streak-info">Days learned:</span> <span class="sstats">100%</span>
    <span class="streak-info">Longest streak:</span> <span class="sstats">1000 days</span>
    <span class="streak-info">Current streak:</span> <span class="sstats">1000 days</span></div>"""
HEAT_CSS = ".streak {margin-top: 0.5em;} .streak-info { margin-left: 1em; } .sstats { font-weight: bold; }"

async def main():
    from playwright.async_api import async_playwright

    out = sys.argv[1] if len(sys.argv) > 1 else None
    async with async_playwright() as p:
        browser = await paths.launch(p)

        async def boxes(width, html, shot=None):
            ctx = await browser.new_context(viewport={"width": width, "height": 60}, device_scale_factor=3)
            page = await ctx.new_page()
            await page.set_content(html)
            await page.wait_for_timeout(250)
            b = await page.evaluate(BOXES)
            if shot and out:
                await page.screenshot(path=os.path.join(out, shot))
            await ctx.close()
            return b

        # 1. portrait, iOS's status bar hidden: 491 px (393 pt at 80 %)
        b = await boxes(491, bar(), "top-portrait.png")
        first, last = b["items"][0], b["items"][-1]
        assert last[1] <= b["status"][0] - 2, ("links under the status group", last, b["status"])
        assert first[0] >= b["menu"][1], ("links under the menu button", first, b["menu"])
        pitch = (b["items"][-1][0] - b["items"][0][0]) / 4
        print(f"portrait 491 px: last icon ends {b['status'][0] - last[1]:.1f} px before the status group; pitch {pitch:.1f} px; bar {b['h']} px")
        assert b["h"] == 36

        # 2. the same without the kit's new columns: this is what the phone showed
        old = bar().replace("minmax(max-content, 1fr) minmax(0, auto) minmax(max-content, 1fr)", "minmax(0, 1fr) auto minmax(0, 1fr)").replace(assets.script("bars/topfit.js"), "")
        b0 = await boxes(491, old)
        assert b0["items"][-1][1] > b0["status"][0], "the -32 layout should overlap here"
        print(f"         (-32 layout: last icon ends {b0['items'][-1][1] - b0['status'][0]:.1f} px past the status group's start)")

        # 3. landscape: room to spare, links centred on the screen, natural pitch
        b = await boxes(917, bar(), "top-landscape.png")
        mid = (b["items"][0][0] + b["items"][-1][1]) / 2
        assert abs(mid - b["w"] / 2) < 1.5, (mid, b["w"])
        wide = (b["items"][-1][0] - b["items"][0][0]) / 4
        assert wide > pitch + 5, (wide, pitch)   # nothing drawn together where there is room
        print(f"landscape 917 px: links centred ({mid:.1f} of {b['w']}), natural pitch {wide:.1f} px")

        # 4. much too wide (8 links): they draw together, none under either tray, none on another
        b = await boxes(491, bar(n_links=8), "top-eight.png")
        xs = b["items"]
        assert xs[-1][1] <= b["status"][0] + 0.5 and xs[0][0] >= b["menu"][1] - 0.5, (xs[0], xs[-1], b["menu"], b["status"])
        assert all(xs[i][1] <= xs[i + 1][0] + 0.5 for i in range(7)), xs
        print(f"8 links in 491 px: pitch {(xs[-1][0] - xs[0][0]) / 7:.1f} px, all between the trays")

        # 5. text links (stock Anki), no status group (iOS's bar showing): centred as before
        b = await boxes(393, bar(status=0, link="Decks"))
        mid = (b["items"][0][0] + b["items"][-1][1]) / 2
        assert b["status"] is None and mid > b["menu"][1]
        print(f"text links, 393 px, no status group: fine (middle at {mid:.0f})")

        # 6. Review Heatmap's stats line
        for width, tag in ((491, "80 %"), (393, "100 %")):
            ctx = await browser.new_context(viewport={"width": width, "height": 200}, device_scale_factor=3)
            page = await ctx.new_page()
            await page.set_content(f"<!doctype html><html><head>{webscripts.VIEWPORT_META}<style>body{{font:16px Helvetica;margin:0 8px;text-align:center}}{HEAT_CSS}</style>{heatmap.look()}</head><body>{HEAT}</body></html>")
            r = await page.evaluate("""() => [...document.querySelectorAll('.streak span')].map(e => { const b = e.getBoundingClientRect(); return [Math.round(b.top), b.left, b.right, b.height]; })""")
            tops = sorted({x[0] for x in r})
            line = max(x[3] for x in r)
            assert len(tops) == 2 and all(x[3] <= line + 1 for x in r), (tops, r)
            assert all(x[1] >= 0 and x[2] <= width for x in r), r
            assert [x[0] for x in r] == [tops[0]] * 4 + [tops[1]] * 4
            if out:
                await page.screenshot(path=os.path.join(out, f"heatmap-{width}.png"), clip={"x": 0, "y": 0, "width": width, "height": 70})
            await ctx.close()
            print(f"heatmap stats at {width} px ({tag}): two rows of two, nothing broken or cut")
        await browser.close()
    print("t33_bars: ok")

asyncio.run(main())
