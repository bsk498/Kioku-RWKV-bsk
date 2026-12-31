"""-138: two things of the card's page.

- pinch: a card that was pinched larger is at the page's own size with the next one, and swipes work again (review/cardzoom.py).
  Also in a deck where some cards have a viewport of their own: each is judged by its own html.
- box: Remaining Time as one line above the answer buttons stands in columns when it wraps, with names as large as fit
  (web/rwkv/rtbox.js, rtbox-joined.css). It is as high on the question, where P(Again) and R can be a dash, as on the answer.
  Everywhere else it has the same small letters.

In Anki's real review page with the kit's scripts, touches and pinches by the browser itself. The page checks go on in Chromium where
there is no WebKit. Needs KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t138_card.py [pinch] [box]
"""
import asyncio
import itertools
import json
import os
import re
import sys
import time
import types

ASKED = sys.argv[1:] or ["pinch", "box"]
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import screens84  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- a pinched card ------------------------------------------------------------------------------------------------------
SHIM = """<script>window.__kiokuZoom = %s; window.sent = [];
window.pycmd = window.bridgeCommand = function (m) { sent.push(m); return false; };</script>"""
VIEW = "() => ({scale: visualViewport.scale, left: visualViewport.offsetLeft, top: scrollY, meta: document.querySelector('meta[name=viewport]').content})"


OWN = '<meta name="viewport" content="width=device-width, initial-scale=1.0">'
# the scale stays until Python has seen to it, as if iOS didn't follow the page's own way back
STUCK = """window.fake = .85; Object.defineProperty(visualViewport, "scale", {get: () => fake});
  window.pycmd = m => { sent.push(m); if (m.startsWith("kc-pinch:still")) setTimeout(() => { fake = .85; visualViewport.dispatchEvent(new Event("resize")); }, 20); };"""


async def pinch_by(pg, cdp, by):
    await cdp.send("Input.synthesizePinchGesture", {"x": 200, "y": 300, "scaleFactor": by, "relativeSpeed": 800})
    await pg.wait_for_timeout(400)


async def swiped(pg, cdp, dx):
    """What the page sends for a finger that goes dx to the side."""
    await pg.evaluate("sent.length = 0")
    touch = "Input.dispatchTouchEvent"
    await cdp.send(touch, {"type": "touchStart", "touchPoints": [{"x": 200, "y": 300}]})
    for i in range(1, 13):
        await cdp.send(touch, {"type": "touchMove", "touchPoints": [{"x": 200 + dx * i / 12, "y": 300}]})
        await pg.wait_for_timeout(10)
    await cdp.send(touch, {"type": "touchEnd", "touchPoints": []})
    await pg.wait_for_timeout(300)
    return [m for m in await pg.evaluate("sent") if m.startswith(("kc-grade", "kc-gesture")) and m != "kc-grade:tick"]


async def viewports(browser, card):
    """Cards that bring a viewport of their own, and two cards right after each other."""
    from kioku import webscripts

    async def opened(shim="", zoom=.85):
        html = card.replace("<head>", "<head>" + SHIM % zoom + f"<script>{shim}</script>", 1)
        html = html.replace("</body>", f"<script>{webscripts.zoom_js(zoom)}</script></body>", 1)
        ctx = await browser.new_context(viewport={"width": 393, "height": 700}, has_touch=True, is_mobile=True)
        pg = await ctx.new_page()
        await pg.route("**/*", lambda r: r.fulfill(body=html, content_type="text/html") if r.request.url == "http://card.test/" else r.abort())
        await pg.goto("http://card.test/")
        await pg.wait_for_timeout(400)
        return ctx, pg

    async def side(pg, kind, n, front, back="", wait=500):
        if kind == "question":
            await pg.evaluate("([q, a, id]) => { _showQuestion(q, a, 'card card1', id); }", [front, back, f"question:{n}:{n}"])
        else:
            await pg.evaluate("([a, id]) => { _showAnswer(a, 'card card1', id); }", [back, f"answer:{n}:{n}"])
        await pg.wait_for_timeout(wait)
        return round((await pg.evaluate(VIEW))["scale"], 2)

    for where, front, back in (("both sides", OWN, OWN), ("the question", OWN, ""), ("the answer", "", OWN)):
        ctx, pg = await opened()
        scales = []
        for n in range(1, 5):
            scales.append(await side(pg, "question", n, front + screens84.QUESTION, back + screens84.ANSWER))
            scales.append(await side(pg, "answer", n, "", back + screens84.ANSWER))
            await pg.evaluate("kcPinchEnds()")
        # (iOS and Kioku decide what such a card looks like: here only that it stays so)
        told = [m for m in await pg.evaluate("sent") if "pinch" in m]
        check(f"a viewport of the card's own on {where}: its size stays from card to card, and it is no pinch", set(scales[1:]) == {1.0} and not told,
              scales, told)
        await ctx.close()

    # a deck of several note types, one of which has such a tag: each card by its own html
    for zoom in (.85, 1, 1.3):
        for where, front, back in (("both sides", OWN, OWN), ("the question", OWN, ""), ("the answer", "", OWN)):
            ctx, pg = await opened(zoom=zoom)
            cdp = await ctx.new_cdp_session(pg)

            async def whole(n, front="", back="", pg=pg):
                return [await side(pg, "question", n, front + screens84.QUESTION, back + screens84.ANSWER), await side(pg, "answer", n, "", back + screens84.ANSWER, 700)]

            tag = f"Text Size {round(zoom * 100)}%, one card with a viewport of its own on {where}"
            first, theirs, then = await whole(1), await whole(2, front, back), [await whole(3), await whole(4)]
            check(f"{tag}: it has its size, the plain ones before and after it the chosen one", theirs[-1] == 1.0 and [first, *then] == [[zoom, zoom]] * 3,
                  first, theirs, then)
            check("... which a swipe grades", await swiped(pg, cdp, 130) == ["kc-grade:good"], await pg.evaluate("sent"))
            await pinch_by(pg, cdp, 1.5)
            big = round((await pg.evaluate(VIEW))["scale"], 2)
            check("... a pinch on one of them ends with it", big > zoom * 1.2 and [await whole(5), await whole(6)] == [[zoom, zoom]] * 2, big, await pg.evaluate(VIEW))
            await pinch_by(pg, cdp, 1.5)
            theirs = await whole(7, front, back)
            check("... and the card with the tag has its own size after one too, as the next has", theirs == [1.0 if front else zoom, 1.0]
                  and await whole(8) == [zoom, zoom], theirs, await pg.evaluate(VIEW))
            await ctx.close()

    ctx, pg = await opened(STUCK)
    await side(pg, "question", 1, screens84.QUESTION, wait=300)
    meta = (await pg.evaluate(VIEW))["meta"]
    await pg.evaluate("fake = 1.4; visualViewport.dispatchEvent(new Event('resize'))")
    await side(pg, "question", 2, screens84.QUESTION, wait=100)
    await side(pg, "question", 3, screens84.QUESTION, wait=900)
    now = (await pg.evaluate(VIEW))["meta"]
    check("two cards within a fifth of a second: the page can be pinched afterwards", now == meta and "maximum" not in now, now)
    await ctx.close()


async def pinch():
    from playwright.async_api import async_playwright

    from kioku.custom import config
    from kioku.custom.review import cardtext

    s = screens84.Screens(False, {"swipe_grade_asked": True, "swipe_grade": True})
    async with async_playwright() as p:
        browser = await paths.launch(p)
        if browser.browser_type.name != "chromium":  # (only Chromium can be told to pinch)
            await browser.close()
            browser = await p.chromium.launch()
        await viewports(browser, s.card())
        for zoom in (.85, 1, 1.3):
            html = s.card().replace("<head>", "<head>" + SHIM % zoom, 1)
            from kioku import webscripts

            html = html.replace("</body>", f"<script>{webscripts.zoom_js(zoom)}</script></body>", 1)
            ctx = await browser.new_context(viewport={"width": 393, "height": 700}, has_touch=True, is_mobile=True)
            pg = await ctx.new_page()
            page = {"http://card.test/": html}
            await pg.route("**/*", lambda r, _q=None, page=page: r.fulfill(body=page[r.request.url], content_type="text/html")
                           if r.request.url in page else r.abort())
            await pg.goto("http://card.test/")
            await pg.wait_for_timeout(400)
            cdp = await ctx.new_cdp_session(pg)
            count = [0]

            async def question(card, pg=pg, count=count):
                count[0] += 1
                await pg.evaluate("([q, a, id]) => { _showQuestion(q, a, 'card card1', id); }",
                                  [screens84.QUESTION, screens84.ANSWER, f"question:{count[0]}:{card}"])
                await pg.wait_for_timeout(500)

            async def answer(card, pg=pg, count=count):
                count[0] += 1
                await pg.evaluate("([a, id]) => _showAnswer(a, 'card card1', id)", [screens84.ANSWER, f"answer:{count[0]}:{card}"])
                await pg.wait_for_timeout(700)

            async def pinched(by, pg=pg, cdp=cdp):
                await pinch_by(pg, cdp, by)

            async def swipe(dx, pg=pg, cdp=cdp):
                return await swiped(pg, cdp, dx)

            tag = f"Text Size {round(zoom * 100)}%"
            await question(1)
            own = await pg.evaluate(VIEW)
            check(f"{tag}: the page starts at its own scale", abs(own["scale"] - zoom) < .011, own)
            await answer(1)
            check("... a swipe grades", await swipe(130) == ["kc-grade:good"])
            await question(2)
            check("... nothing is sent for a card that wasn't pinched", not [m for m in await pg.evaluate("sent") if "pinch" in m])
            for by in (1.06, 1.5):
                await question(3)
                await pg.evaluate("sent.length = 0")
                await pinched(by)
                big = await pg.evaluate(VIEW)
                await answer(3)
                kept = await pg.evaluate(VIEW)
                check(f"{tag}, pinched {by}: the answer of the same card keeps it", big["scale"] > own["scale"] * 1.02
                      and abs(kept["scale"] - big["scale"]) < .01, own, big, kept)
                await question(3)
                check("... and the card drawn again (edited)", abs((await pg.evaluate(VIEW))["scale"] - big["scale"]) < .01)
                check("... which Python heard of once", [m for m in await pg.evaluate("sent") if "pinch" in m] == ["kc-pinch:on"],
                      await pg.evaluate("sent"))
                await answer(3)
                # each frame from here on, once it is drawn: the new card in it, and at what scale
                await pg.evaluate("""() => { window.seen = []; const look = () => { if (!window.seen) return;
                  const there = !!document.getElementById("mark"), drawn = new MessageChannel();
                  drawn.port1.onmessage = () => { if (window.seen) seen.push([there, visualViewport.scale]); };
                  drawn.port2.postMessage(0); requestAnimationFrame(look); }; look(); }""")
                count[0] += 1
                await pg.evaluate("([q, a, id]) => _showQuestion('<i id=mark></i>' + q, a, 'card card1', id)",
                                  [screens84.QUESTION, screens84.ANSWER, f"question:{count[0]}:4"])
                await pg.wait_for_timeout(600)
                now = await pg.evaluate(VIEW)
                seen = await pg.evaluate("(() => { const s = seen; seen = null; return s; })()")
                check("... the next card is at the page's own size again, from its left edge and its top",
                      abs(now["scale"] - own["scale"]) < .005 and abs(now["left"]) < .5 and now["top"] == 0, own, now)
                check("... from the first frame it is seen in", any(there for there, _z in seen)
                      and all(z < own["scale"] * 1.01 for there, z in seen if there), [z for there, z in seen if there][:4])
                check("... the page is as it was, and may be pinched again", now["meta"] == own["meta"], now["meta"])
                told = [m for m in await pg.evaluate("sent") if "pinch" in m]
                check("... and says how it went", len([m for m in told if m.startswith("kc-pinch:back:")]) == 1 and "kc-pinch:off" in told
                      and not any("still" in m for m in told), told)
                await answer(4)
                check("... and swipes grade again", (await swipe(130), await swipe(-130)) == (["kc-grade:good"], ["kc-grade:again"]), await pg.evaluate("sent"))
            await question(5)
            await pinched(1.4)
            await answer(5)
            await pg.evaluate("kcPinchEnds()")
            await question(5)
            check(f"{tag}: the same card, answered and here again, is at its own size", abs((await pg.evaluate(VIEW))["scale"] - own["scale"]) < .005)
            await pinched(1.4)
            await question(6)
            await pinched(1.4)
            check("... and can be pinched as before", (await pg.evaluate(VIEW))["scale"] > own["scale"] * 1.2)
            await ctx.close()
        await browser.close()

    # Python's side: what it hears, and iOS's view if the page's own way did nothing
    from kioku.custom.bars import floating
    from kioku.custom.review import cardzoom

    done = []
    scroll = types.SimpleNamespace(isZooming=False, isTracking=False, zoomScale=1.06, minimumZoomScale=.6, maximumZoomScale=5.0,
                                   contentOffset=types.SimpleNamespace(x=31.0, y=-12.0),
                                   setZoomScale_=lambda z: (done.append(("zoom", z)), setattr(scroll, "zoomScale", z)),
                                   setContentOffset_=lambda at: done.append(("at", at)))
    plain, floating._native = floating._native, lambda: types.SimpleNamespace(prop=getattr, Point=lambda x, y: (x, y))
    sent = []
    web = types.SimpleNamespace(eval=sent.append, page=lambda: types.SimpleNamespace(_web=types.SimpleNamespace(
        webview=types.SimpleNamespace(scrollView=scroll))))
    reviewer = type("Reviewer", (), {})()
    reviewer.web = web

    def say(what):
        import pageparts

        pageparts.say(f"kc-pinch:{what}", reviewer)

    cardzoom._answered(reviewer, None, 3)
    check("an answer to a card that wasn't pinched sends nothing", not sent)
    say("on")
    cardzoom._answered(reviewer, None, 3)
    check("... to a pinched one: its zoom ends whichever card comes", sent == ["window.kcPinchEnds && kcPinchEnds();"], sent)
    say("off")
    cardzoom._answered(reviewer, None, 3)
    check("... and not once it is back", len(sent) == 1, sent)
    say("back:1.060:0.850")
    check("the page did it: iOS's view is left alone", not done, done)
    say("still:1.060:0.850")
    check("it didn't: the view is set to the page's own scale, not its smallest, from the left edge", done == [("zoom", .85), ("at", (0, -12.0))], done)
    done.clear()
    say("still:1.060:0.850")
    check("... not twice", not done, done)
    scroll.zoomScale, scroll.isZooming = 1.4, True
    say("still:1.400:0.850")
    check("... nor under two fingers", not done, done)
    scroll.isZooming, scroll.setZoomScale_ = False, None
    say("still:1.400:0.850")
    check("... and an error there is only logged", cardzoom._told["still"] == 4)
    say("what:1")
    floating._native = plain
    config.save({"enabled": False})
    check("All Changes off: nothing in the page", "kcPinchEnds" not in s.card() and "kc-zoom" not in s.card() and cardtext.size() >= 50)
    config.save({"enabled": True})
    check("... on: it is there", "kcPinchEnds" in s.card())


# --- Remaining Time over the answer buttons ------------------------------------------------------------------------------
FIGURES = ["elapsed", "remaining", "eta", "done", "pace", "retention", "pred", "streak"]
# (`at` is the page's own time too: ETA goes by it)
FILL = """([conf, o]) => { const real = window.__now = window.__now || Date.now; Date.now = real;
  const at = o.at ? new Date(new Date().setHours(...o.at)).getTime() / 1000 : real() / 1000; if (o.at) { Date.now = () => at * 1000; }
  rtBar.update({now: at, start: at - o.elapsed, remaining: o.remaining, card_seconds: 9, done: o.done, counts: [12, 3, 148], card_shown_at: at - 4,
    segments: [[10, 'rev', 3]], pace: o.pace, retention: 'retention' in o ? o.retention : .91, pred: o.pred, streak: 12}, conf); }"""
USUAL = {"elapsed": 1100, "remaining": 2520, "done": 96, "pace": 9.4, "pred": .88, "at": [17, 27, 0]}  # (ends at 6:09 PM)
LONG = {"elapsed": 4 * 3600 + 1500, "remaining": 2520, "done": 1296, "pace": 12.4, "pred": .88, "at": [21, 27, 0]}  # (10:09 PM)
WIDE = {"elapsed": 3900, "remaining": 3900, "done": 148, "pace": 10.4, "retention": 1, "pred": 1, "at": [21, 12, 20]}  # (10:17 PM)
SESSION = [{**WIDE, **o} for o in (  # from the first card to the last: what isn't known yet, minutes, hours, a clock with four digits
    {"elapsed": 20, "remaining": 7780, "done": 0, "pace": 9.4, "retention": None, "pred": None, "at": [20, 0, 20]}, {"elapsed": 300, "done": 9, "retention": .9, "pred": .88},
    {"elapsed": 3000, "remaining": 4800, "done": 60, "pace": 9.6, "retention": .91, "pred": .07}, {}, {"done": 160, "pace": 9.9, "retention": .93, "pred": None},
    {"elapsed": 7400, "remaining": 400, "done": 270, "retention": .94, "at": [0, 53, 20]}, {"elapsed": 7780, "remaining": 20, "done": 312, "at": [13, 2, 0]})]
SEEN = """() => { const row = document.querySelector('.rt-row'), box = row.getBoundingClientRect();
  const at = e => { const r = e.getBoundingClientRect(); return [r.left - box.left, r.top - box.top, r.right - box.left, r.bottom - box.top].map(v => +v.toFixed(2)); };
  const text = e => { const g = document.createRange(); g.selectNodeContents(e); return at(g); };
  const label = document.querySelector('.rt-label'), value = document.querySelector('.rt-value'), of = getComputedStyle;
  return {height: box.height, width: box.width, columns: of(row).display === 'grid' ? of(row).gridTemplateColumns.split(' ').map(parseFloat) : null,
    kind: document.documentElement.getAttribute('data-kc-cols'), join: document.documentElement.getAttribute('data-kc-join'),
    figures: [...document.querySelectorAll('.rt-field')].map(e => [text(e.children[0]), text(e.children[1])]),
    button: [...document.querySelectorAll('.rt-settings')].filter(e => e.offsetWidth).map(at)[0],
    type: [parseFloat(of(label).fontSize), parseFloat(of(value).fontSize), of(label).textTransform]}; }"""
# how high it was at first: capitals of 0.82 em, and the add-on's and the kit's rules without the columns
CAPITALS = """.kc-was .rt-bar .rt-label { font-size: .82em !important; text-transform: uppercase; letter-spacing: .03em; }
  .kc-was .rt-bar.rt-fixed:not(.rt-col) .rt-row { gap: .45em .85em !important; } .kc-was .rt-bar.rt-col .rt-fields { gap: .55em !important; }
  .kc-was .rt-bar.rt-col .rt-field { gap: 1.2em !important; }"""
BEFORE = """() => { const root = document.documentElement, row = document.querySelector('.rt-row'), kept = root.getAttribute('data-kc-cols');
  root.removeAttribute('data-kc-cols'); root.classList.add('kc-was'); const b = row.getBoundingClientRect(); root.classList.remove('kc-was');
  if (kept !== null) root.setAttribute('data-kc-cols', kept); return [b.width, b.height]; }"""


# question and answer in turn, P(Again) and R there with the answer only: how high each is, the names' size and what is cut or on top of another
FLIPS = """async ([sets, times, chances, button, drawn]) => { const out = [], row = document.querySelector('.rt-row'), at = new Date().setHours(21, 12, 20);
  document.documentElement.classList.toggle('no-button', !button);
  window.__now = window.__now || Date.now; Date.now = () => at; rtBar.stopTick(); rtBar.waitForTick = () => {};
  const seen = () => { const box = row.getBoundingClientRect(), label = document.querySelector('.rt-label');
    const all = [...row.firstElementChild.children, ...[...row.children].slice(1)].map(e => e.getBoundingClientRect()).filter(r => r.width);
    return [+box.height.toFixed(1), Math.round(parseFloat(getComputedStyle(label).fontSize)), all.filter((a, i) => a.left < box.left + 6 || a.right > box.right - 6
      || all.slice(0, i).some(b => b.top < a.bottom - 6 && a.top < b.bottom - 6 && a.left < b.right + 3 && b.left < a.right + 3)).length]; };
  for (const set of sets) for (const [elapsed, remaining, done, pace] of times) { const one = []; let n = 0;
    kcJoin(true);
    for (const again of chances) for (const pagain of [null, again]) { const there = pagain !== null;
      rtBar.update({now: at / 1000, start: at / 1000 - elapsed, remaining, done: done + n, pace, counts: [12, 3, 148 - n], retention: .91, pred: .88, pagain, rwkvp: there ? 1 - pagain : null,
        card_seconds: 9, card_shown_at: at / 1000, segments: [[10, 'rev', 3]]}, {...rtBar.conf, bar_fields: set});
      n += there; await null; await null;  // (the kit's watcher has seen it)
      if (drawn || !one.length) await new Promise(f => requestAnimationFrame(() => requestAnimationFrame(f)));
      one.push(seen()); }
    out.push([set.join(), elapsed, one]); }
  return out; }"""


def tidy(got):
    """What is wrong with how the figures stand: cut, on top of each other, a name off its number."""
    wrong = []
    boxes = [[a[0], min(a[1], b[1]), b[2], max(a[3], b[3])] for a, b in got["figures"]] + ([got["button"]] if got["button"] else [])
    for (a, b), n in zip(got["figures"], range(99)):
        if not (a[1] < (b[1] + b[3]) / 2 < a[3] and a[2] < b[0] < a[2] + 14):
            wrong.append(("its name isn't beside it", n))
    for n, b in enumerate(boxes):
        if b[0] < 8 or b[2] > got["width"] - 8 or b[1] < 0 or b[3] > got["height"] + 1:
            wrong.append(("over the edge", n, b))
        for m, c in enumerate(boxes[:n]):
            if b[1] < c[3] - 6 and c[1] < b[3] - 6 and not (b[0] >= c[2] + 3 or c[0] >= b[2] + 3):
                wrong.append(("on each other", m, n))
    return wrong


async def box():
    from playwright.async_api import async_playwright

    from kioku.custom import config
    from kioku.custom.bars import barstyle
    from kioku.custom.rwkv import rtbox

    scr = screens84
    kept = scr.W, scr.H, scr.SAFE_TOP
    async with async_playwright() as p:
        browser = await paths.launch(p)

        async def opened(size, night=False, settings=None, dpr=1, **conf):
            scr.W, scr.H, scr.SAFE_TOP = *size, 0 if size[0] > size[1] else round(59 * size[0] / 393)
            s = scr.Screens(night, settings or {})
            ctx, pg = await scr.open_frame(browser, s.frame(s.top("review"), s.card(), s.answer_bar(), 120), dpr)
            f = scr.frame_of(pg, "page")
            await f.evaluate(f"_showQuestion({json.dumps(scr.QUESTION)}, '', 'card card1 mobile', 'question:1:1')")
            scr.RT.clear()
            scr.RT.update({"bar_region": "bottom-center", "bar_region_landscape": "bottom-center", **conf})
            await scr.remaining_time(f)
            await f.add_style_tag(content=".no-button .rt-settings { display: none !important; }" + CAPITALS)
            return ctx, pg, f

        async def drawn(f, figures, button, values, **conf):
            whole = await f.evaluate("() => rtBar.conf")
            await f.evaluate("b => document.documentElement.classList.toggle('no-button', !b)", button)
            await f.evaluate(FILL, [{**whole, "bar_fields": figures, **conf}, values])
            await f.evaluate("() => kcJoin(true)")  # (as after a change in Settings: placed for these numbers)
            await f.wait_for_timeout(60)
            return await f.evaluate(SEEN)

        # Kioku's messages stand over the line, before any capsule of Undo was up too (the first text size said, say)
        from kioku.custom.core import pagescale
        from kioku.custom.review import undotoast
        from kioku.custom.ui import toast

        async def message(pg):
            """How far over the answer buttons the page has a message stand."""
            undotoast._line = undotoast.LINE
            for m in await pg.evaluate("__sent.filter(m => m[0] === 'page' && m[1].startsWith('kc-undo-line:')).map(m => m[1])"):
                undotoast._moved(m.partition(":")[2], None)
            return toast.above_bar()

        for joined in (True, False):
            ctx, pg, f = await opened((462, 1002), settings={"rt_join": joined}, bar_fields=FIGURES[:7])
            reach = await f.evaluate("innerHeight - document.querySelector('.rt-row').getBoundingClientRect().top")
            stands = await message(pg)
            check(f"a message before the first Undo capsule stands clear of the figures{'' if joined else ', also off the capsule'}",
                  stands > pagescale.to_qt(round(reach)) and not await f.evaluate("!!document.querySelector('#kc-undo.kc-on')"), stands, reach)
            await f.evaluate("rtBar.update(rtBar.data, {...rtBar.conf, bar_region: 'top-center'})")
            await f.wait_for_timeout(100)
            check("... and at its usual place once they are at the top", await message(pg) == pagescale.to_qt(undotoast.LINE), await message(pg))
            await ctx.close()
        undotoast._line = undotoast.LINE

        for size, tag in (((462, 1002), "85%"), ((393, 852), "100%"), ((302, 655), "130%")):
            ctx, _pg, f = await opened(size)
            wrong, grown, uneven, plain, digits, sizes = [], [], [], [], [], {}
            for name, values, conf in (("usual", USUAL, {}), ("long", LONG, {}), ("24 hours", LONG, {"clock_24h": True})):
                for count in range(1, 9):
                    for button in (True, False):
                        case = f"{name}, {count}{' and Settings' if button else ''}"
                        got = await drawn(f, FIGURES[:count], button, values, **{"clock_24h": False, **conf})
                        if got["join"] != "line" or tidy(got):
                            wrong.append((case, tidy(got), got))
                        _width, before = await f.evaluate(BEFORE)
                        if got["height"] > before + (2 if size[0] == 462 else 4):
                            grown.append((case, before, got["height"]))
                        if round(got["type"][0]) not in (11, 12, 13) or got["type"][1:] != [12.996, "none"]:
                            plain.append((case, got["type"]))
                        sizes[case] = round(got["type"][0])
                        # (a column is wider than the others only for a figure that needs it: 6 px at the least to the next one)
                        rows = len({round(a[1] / 6) for a, _b in got["figures"]})
                        if size[0] == 462 and not (got["kind"] == "even" and (rows == 1 or len(got["columns"]) == 4)):
                            uneven.append((case, got["kind"], got["columns"]))
                        # each number a digit longer, then shorter again
                        if got["kind"] == "even":
                            for more in ({"elapsed": 9 * 60 + 5, "remaining": 9 * 60 + 5, "done": 9},
                                         {"elapsed": 10 * 60 + 5, "remaining": 10 * 60 + 5, "done": 10}, {"elapsed": 65, "remaining": 65, "done": 8}):
                                if name != "usual":
                                    more = {"done": more["done"] + 1000}
                                await f.evaluate(FILL, [{**await f.evaluate("() => rtBar.conf")}, {**values, **more}])
                                new = await f.evaluate(SEEN)
                                moved = [n for n, (a, b) in enumerate(zip(got["figures"], new["figures"])) if a[0][0] != b[0][0] or a[1][0] != b[1][0]]
                                if moved or new["button"] != got["button"] or tidy(new) or new["height"] != got["height"]:
                                    digits.append((case, more, moved, tidy(new)))
            check(f"{tag}: 1 to 8 figures, with Settings and without, usual, long and 24-hour: each beside its name, nothing cut", not wrong, wrong[:2])
            check("... names in small letters of 11 to 13 px, numbers 13", not plain, plain[:2])
            check("... the bar is as high as it was" + (", to 2 px" if size[0] == 462 else ""), not grown, grown[:4])
            check("... a number that gets a digit more or less moves nothing", not digits, digits[:3])
            if size[0] == 462:
                # (nine things that took two lines: a third one would push the card up)
                check("... on one line, or in four columns, up to seven figures and Settings", not [u for u in uneven if "8 and" not in u[0]], uneven[:4])
                check("... seven figures and Settings have names of 13 px, not only on short days",
                      [sizes[f"{n}, 7 and Settings"] for n in ("usual", "24 hours")] == [13, 13], sizes)
                got = await drawn(f, FIGURES[:7], True, WIDE, clock_24h=False)
                texts = await f.evaluate("[...document.querySelectorAll('.rt-field')].map(e => e.textContent)")
                check("... also at the widest they usually are", got["type"][0] >= 12.99 and got["kind"] == "even" and not tidy(got)
                      and texts == ["Elapsed1h 05m", "Left1h 05m", "ETA10:17 PM", "Done148", "Pace10.4s/card", "Retention100%", "Predicted100%"], got["type"], texts, tidy(got))
                # a session from its first card to its last: neither the names' size nor the box's height moves by itself
                moved = []
                for h24 in (False, True):
                    for count in range(1, 8):  # (eight and Settings have the add-on's own line in between)
                        for button in (True, False):
                            await drawn(f, FIGURES[:count], button, SESSION[0], clock_24h=h24)
                            seen = []
                            for values in SESSION:
                                await f.evaluate(FILL, [await f.evaluate("() => rtBar.conf"), values])
                                now = await f.evaluate(SEEN)
                                seen.append((round(now["type"][0], 1), now["height"] > (await f.evaluate(BEFORE))[1] + 2, len(tidy(now))))
                            if len(set(seen)) > 1 or any(seen[0][1:]):
                                moved.append((h24, count, button, seen))
                check("... the names keep their size from the first card to the last, and the box is never higher than it was", not moved, moved[:3])
                got = await drawn(f, FIGURES[:7], True, USUAL, clock_24h=False)
                tops = [round(a[1] / 6) for a, _b in got["figures"]]
                # (Done stands in the middle of its column with three digits: with two it is a little to the left of the button's)
                check("... seven and Settings: four over three and the button at the end", tops == [tops[0]] * 4 + [tops[4]] * 3
                      and got["button"][0] > got["figures"][6][1][2] and abs(sum(got["button"][::2]) - sum((got["figures"][3][0][0], got["figures"][3][1][2]))) < 16, got)
                await f.evaluate(FILL, [await f.evaluate("() => rtBar.conf"), {**USUAL, "pred": None}])
                waits = await f.evaluate(SEEN)
                check("... a figure that is still to come keeps its place", [a[0] for a, _b in waits["figures"]] == [a[0] for a, _b in got["figures"]], waits)
                strip = await drawn(f, FIGURES[:6], True, USUAL, bar_progress=True)
                check("... the progress strip takes a column", strip["columns"] and len(strip["columns"]) == 4 and not tidy(strip), strip)
                await drawn(f, FIGURES[:7], True, USUAL, bar_progress=False)
                await f.evaluate("document.querySelector('.rt-bar').classList.add('rt-dragging')")
                await f.wait_for_timeout(60)
                check("... carried, it is the add-on's again", (await f.evaluate(SEEN))["kind"] is None
                      and not await f.evaluate("document.querySelector('.rt-row').style.cssText"))
                await f.evaluate("document.querySelector('.rt-bar').classList.remove('rt-dragging')")
                await f.wait_for_timeout(60)
                check("... and back in its columns when it is put down", (await f.evaluate(SEEN))["kind"] == "even")
            await ctx.close()

        # what a card costs: the same numbers' changes with the columns and without (the script held off, the look left)
        ctx, _pg, f = await opened((462, 1002), bar_fields=FIGURES[:7])
        cdp = await ctx.new_cdp_session(_pg)
        await cdp.send("Performance.enable")

        async def layouts():
            before = {m["name"]: m["value"] for m in (await cdp.send("Performance.getMetrics"))["metrics"]}
            for n in range(20):
                for pred in (None, .88):  # (as it comes: the numbers at once, RWKV's a moment later)
                    await f.evaluate(FILL, [await f.evaluate("() => rtBar.conf"), {**USUAL, "done": 90 + n, "elapsed": 540 + 9 * n, "pred": pred}])
                    await f.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            after = {m["name"]: m["value"] for m in (await cdp.send("Performance.getMetrics"))["metrics"]}
            return after["LayoutCount"] - before["LayoutCount"]

        await layouts()  # (each kind of numbers seen once)
        with_columns = await layouts()
        await f.evaluate("() => { const f = document.querySelector('.rt-fields'), n = f.cloneNode(true); f.replaceWith(n); rtBar.fields.el = n; }")
        without = await layouts()  # (its watcher sees no new numbers any more)
        check(f"20 cards: as many layouts as without the columns ({with_columns:.0f})", with_columns <= without + 1, with_columns, without)
        await ctx.close()

        # RWKV's numbers can come with the answer only: a dash on the question takes no row away, nor the number one more
        every = ["elapsed", "remaining", "eta", "done", "pace", "retention", "pred", "rwkvp", "pagain", "left"]
        sets = [list(c) for n in range(1, 10) for c in itertools.combinations(every, n) if {"rwkvp", "pagain"} & set(c)][::6]
        sets += [["elapsed", "remaining", "eta", "pagain"], ["elapsed", "remaining", "eta", "done", "pagain"], ["elapsed", "remaining", "done", "retention", "pred", "rwkvp", "pagain", "left"]]
        times = [[1100, 2520, 60, 9.4], [3900, 3900, 148, 10.4]]

        def moves(one):
            return sum(abs(a[0] - b[0]) > 2 for a, b in itertools.pairwise(one))

        for size in ((462, 1002), (393, 852)):
            ctx, pg, f = await opened(size)
            for button in (True, False):
                tag = f"{size[0]} px{', Settings' if button else ''}"
                seen = await f.evaluate(FLIPS, [sets, times, [.12, .07, .33, .21, .12], button])
                jump = [(s, t, one) for s, t, one in seen if moves(one)]
                check(f"{tag}: with P(Again) or R a dash on the question, as many rows as on the answer, from the first card on", not jump, len(jump), len(seen), jump[:2])
                other = [(s, t, one) for s, t, one in seen if len({name for _h, name, _c in one}) > 1 or any(cut for *_, cut in one)]
                check("... names of one size, nothing cut", not other, len(other), other[:2])
                seen = await f.evaluate(FLIPS, [sets, times, [.12, 0, 1, .12, 0, 1, .07], button])
                more = [(s, t, one) for s, t, one in seen if moves(one) > 1 or one[0][0] > one[-1][0] + 2]
                check("... 100 % takes a row more once at the most, and it stays", not more, len(more), len(seen), more[:2])
            before = len(await pg.evaluate("__sent"))
            await f.evaluate(FLIPS, [[["elapsed", "remaining", "eta", "pagain"]], times[1:], [.12, .33] * 3, True, True])
            sent = (await pg.evaluate("__sent"))[before:]
            check(f"{size[0]} px: ... so Kioku's messages stay where they are", len([m for m in sent if "kc-undo-line" in str(m)]) <= 1, sent)
            await ctx.close()

        # elsewhere without columns, but in the same small letters, and no larger than it was
        for name, size, joins, conf in (("on its side", (1002, 462), "line", {}), ("stacked", (462, 1002), "right", {"bar_region": "right-column", "column_vertical": 95}),
                                        ("stacked, off the bar", (462, 1002), None, {"bar_region": "left-column", "column_vertical": 40}),
                                        ("floating", (462, 1002), None, {"bar_region": "top-center"})):
            ctx, _pg, f = await opened(size, dpr=3, bar_fields=FIGURES[:7], **conf)  # (a phone's pixels: names and numbers line up as there)
            for values in (USUAL, WIDE):
                got = await drawn(f, FIGURES[:7], True, values)
                width, height = await f.evaluate(BEFORE)
                check(f"{name}: in small letters, no larger than it was", got["kind"] is None and not got["columns"] and got["join"] == joins
                      and got["type"] == [12, 12, "none"] and got["width"] <= width + .1 and got["height"] <= height + .1
                      and not await f.evaluate("document.querySelector('.rt-row').style.cssText"), got["type"], got["width"], width, got["height"], height, got["join"])
            await ctx.close()
        await browser.close()
    scr.W, scr.H, scr.SAFE_TOP = kept
    scr.RT.clear()

    # every figure has a usual width, and the preview in Settings says what the box says
    from kioku.custom.rwkv import rtfields

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    named = dict(re.findall(r'^  (\w+): \["([^"]+)"', open(f"{root}/addons/rt_rwkv/web/bar-fields.js", encoding="utf-8").read(), re.M))
    most = open(f"{root}/custom/web/rwkv/rtbox.js", encoding="utf-8").read().partition("var MOST = {")[2].partition("};")[0]
    check("every figure of the add-on has its usual width", len(named) == 21 and set(re.findall(r'"([^"]+)": "', most)) == set(named.values()), named, most)
    check("the preview in Settings has the box's names", {k: v[1] for k, v in rtfields.FIELDS.items()} == named)

    # the names over every colour the box can have
    def light(c):
        r, g, b = (v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in c)
        return .2126 * r + .7152 * g + .0722 * b

    def ratio(ink, back, page, share):
        *rgb, alpha = (float(v) for v in ink[5:-1].split(","))
        under = [(int(back[i:i + 2], 16) * share + page * (1 - share)) / 255 for i in (1, 3, 5)]
        a, b = sorted((light([v / 255 * alpha + u * (1 - alpha) for v, u in zip(rgb, under)]), light(under)))
        return round((b + .05) / (a + .05), 2)

    own = open(f"{root}/addons/rt_rwkv/web/bar.css", encoding="utf-8").read()
    low, missing = [], []
    for choice, tone, look in ((c, t, k) for c in barstyle.TINTS for t in ("auto", "light", "dark") for k in ("bars", "panel", "none")):
        config.save({"bar_tint": choice, "rt_tone": tone, "rt_look": look})
        for night in (False, True):
            fill, dark = rtbox.fill(night), rtbox.dark(night) if look == "bars" or tone != "auto" else night
            back = fill if look == "bars" else ("#2c2c2e" if dark else "#ffffff")
            ink = rtbox.names_ink(back, dark)
            # (the box lets 8 or 10 % of the page through)
            low += [(choice, tone, look, night, page, share, ink) for page in (0, 255) for share in (.92, .9) if look == "bars" and ratio(ink, back, page, share) < 4.5]
            low += [(choice, tone, look, night, ink) for _ in range(look != "bars") if ratio(ink, back, 0, 1) < 4.5]
            style = rtbox.css() if look == "bars" or tone != "auto" else own  # (Card and None as they come are the add-on's)
            missing += [] if f"--rt-muted: {ink}" in style else [(choice, tone, look, night)]
    check("the names are at least 4.5 to 1 on every colour of the box, over a light page and a dark one", not low, low[:4])
    check("... which the page's style has", not missing, missing)
    config.save({"rt_look": "bars"})
    config.save({"bar_tint": "gray", "rt_tone": "auto"})


PARTS = {"pinch": pinch, "box": box}
for part in ASKED:
    asyncio.run(PARTS[part]())
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
