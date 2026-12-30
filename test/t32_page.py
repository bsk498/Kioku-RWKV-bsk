"""In WebKit, with Anki's real review page (webview.css, reviewer.css,
webview.js, reviewer.js from the app): the scripts recover.py has Anki send
into a NEW page draw the side that was showing and report it, on the
question side and on the answer side (which the fork's page normally only
ever draws after a question)."""
import asyncio, json, os, sys

import paths

APP = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web")


def read(rel):
    with open(os.path.join(APP, rel), encoding="utf-8") as f:
        return f.read()


PAGE = f"""<!doctype html>
<html class="" dir="ltr" data-bs-theme="light"><head><title>t</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>{read('css/webview.css')}</style><style>{read('css/reviewer.css')}</style>
<script>
window.__msgs = [];
window.bridgeCommand = window.pycmd = function (m, cb) {{ window.__msgs.push(m); if (cb) cb(null); return false; }};
</script></head>
<body class="isMac">
<script>{read('js/webview.js')}</script>
<script>{read('js/reviewer.js')}</script>
<div id="_mark" hidden>&#x2605;</div><div id="_flag" hidden>&#x2691;</div>
<div id="qa" dir="auto"></div>
</body></html>"""

Q = '<style>.card { font-size: 20px; text-align: center; } .card3 { color: rgb(1, 2, 3); }</style><div class="q">What is <b>2 + 2</b>?</div>'
A = Q + '<hr id="answer"><div class="a">4</div>'
CLASSES = "card card3 mobile"


async def presented(page, context, timeout=5000):
    await page.wait_for_function("c => window.__msgs.includes('qaPresented:' + c)", arg=context, timeout=timeout)
    return await page.evaluate("window.__msgs")


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 393, "height": 660}, device_scale_factor=3)

        # the new page as it loads: empty (this is all a reload brings back)
        page = await ctx.new_page()
        await page.set_content(PAGE)
        empty = await page.evaluate("document.getElementById('qa').innerHTML")
        assert empty == "", empty
        print("new page before any script: #qa is empty, body class:",
              repr(await page.evaluate("document.body.className")))

        # question side: what Reviewer._showQuestion sends
        c = "question:12:1700000000001"
        await page.evaluate(f"_showQuestion({json.dumps(Q)}, {json.dumps(A)}, {json.dumps(CLASSES)}, {json.dumps(c)});")
        msgs = await presented(page, c)
        assert await page.evaluate("document.querySelector('#qa .q') !== null")
        assert await page.evaluate("document.body.className") == CLASSES
        assert "updateToolbar" in msgs
        print("question on a new page: drawn,", [m for m in msgs if m.startswith('qa')])
        await page.close()

        # answer side on a NEW page: the page classes first, then Anki's _showAnswer (bodyclass null)
        page = await ctx.new_page()
        await page.set_content(PAGE)
        c = "answer:13:1700000000001"
        await page.evaluate(f"document.body.className = {json.dumps(CLASSES)};")
        await page.evaluate(f"_showAnswer({json.dumps(A)}, null, {json.dumps(c)});")
        msgs = await presented(page, c)
        assert await page.evaluate("document.querySelector('#qa .a').textContent") == "4"
        assert await page.evaluate("document.body.className") == CLASSES
        colour = await page.evaluate("getComputedStyle(document.querySelector('#qa .a')).color")
        assert colour == "rgb(1, 2, 3)", colour  # the card type's own style applies
        assert await page.evaluate("document.getElementById('qa').hasAttribute('inert')") is False
        print("answer on a new page: drawn with the card's classes,", [m for m in msgs if m.startswith('qa')])

        # without the classes line the card's own style would be missing
        page2 = await ctx.new_page()
        await page2.set_content(PAGE)
        await page2.evaluate(f"_showAnswer({json.dumps(A)}, null, {json.dumps(c)});")
        await presented(page2, c)
        bare = await page2.evaluate("getComputedStyle(document.querySelector('#qa .a')).color")
        assert bare != "rgb(1, 2, 3)", bare
        print("answer without the classes line: card style missing (", bare, ") -> the line is needed")

        # the next card after a recovery behaves as usual
        c2 = "question:14:1700000000002"
        await page.evaluate(f"_showQuestion({json.dumps(Q)}, {json.dumps(A)}, {json.dumps('card card1')}, {json.dumps(c2)});")
        await presented(page, c2)
        assert await page.evaluate("document.body.className") == "card card1"
        print("next card after it: as usual")
        await browser.close()


asyncio.run(main())
print("OK")
