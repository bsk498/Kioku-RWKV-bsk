"""-97, from Study Now to the first card (firstcard.py): the answer bar's page comes with its Show Answer button and
counts, inert until Anki wakes it, and says its height once, as it comes; what Anki sends later finds the same
picture; nothing measures a page that says its height itself, nor the last review's; fabric in reviewer.js runs only
when it is asked for; a deck's page has WebKit read it before the first review, and nothing of that stays; the top bar
is fitted once for each size. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t97_a.py
"""
import asyncio
import functools
import json
import os
import sys
import types
import unittest.mock as mock

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pageparts  # noqa: E402
import paths  # noqa: E402
import screens84 as scr  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:1500], flush=True)
    if not ok:
        FAILS.append(name)


s = scr.Screens(False, dict(scr.THEMES["light"][1]))
mw = s.env.mw
import aqt  # noqa: E402
import aqt.mediasrv  # noqa: E402
import aqt.reviewer  # noqa: E402
import aqt.toolbar  # noqa: E402
import kioku.custom as kit  # noqa: E402
from aqt.qt import QWidget  # noqa: E402
from aqt.reviewer import Reviewer, ReviewerBottomBar  # noqa: E402
from aqt.toolbar import BottomWebView  # noqa: E402
from kioku import webscripts  # noqa: E402
from kioku.custom.core import pagescale  # noqa: E402
from kioku.custom.review import cardscript, firstcard  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402
from kioku.custom.system import barmeasure  # noqa: E402

ns = types.SimpleNamespace

# --- fabric in reviewer.js ----------------------------------------------------------------------------------------
JS = "app_packages/_aqt/data/web/js/"
real = open(os.path.join(paths.APP, JS + "reviewer.js"), "rb").read()
light = cardscript.lighter(real)
RUN = b"__toESM(require_fabric(), 1);"
runs = real.count(RUN)
check("reviewer.js: fabric isn't run at the start, only asked for later", runs > 3 and RUN not in light
      and light.count(cardscript._LATER) == runs, (runs, light.count(RUN), light.count(cardscript._LATER)))
check("... nothing else in it is changed", light.replace(cardscript._LATER, RUN) == real)
for what, text in (("loads fabric another way", real.replace(b"import_fabric3 = " + RUN, b"import_fabric3 = require_fabric();")),
                   ("uses it in a way this doesn't know", real.replace(b"new import_fabric4.fabric.", b"import_fabric4.make(")),
                   ("asks for it somewhere else, too", real + b"\nrequire_fabric();"), ("has none", b"var a = 1;")):
    check(f"a reviewer.js that {what}: served as it is", text != real and cardscript.lighter(text) == text)
files = {JS + "reviewer.js": real, JS + "editor.js": b"var import_fabric = " + RUN}
before, aqt.mediasrv._builtin_data = aqt.mediasrv._builtin_data, lambda path: files["app_packages/_aqt/" + path]
cardscript._patch_server()
served = aqt.mediasrv._builtin_data
check("the web server gives reviews the lighter one, the editor its own as it is", served("data/web/js/reviewer.js") == light
      and served("data/web/js/editor.js") == files[JS + "editor.js"])
kit.config.save({"enabled": False})
check("... and the kit switched off: Anki's file", served("data/web/js/reviewer.js") == real)
kit.config.save({"enabled": True})
aqt.mediasrv._builtin_data = before

# --- reviewer.js read before the first review, from a deck's page ---------------------------------------------------
from aqt.deckbrowser import DeckBrowser  # noqa: E402
from aqt.overview import Overview  # noqa: E402
from aqt.qt import Qt  # noqa: E402

told, own_web, own_state = [], mw.__dict__.get("web"), mw.state
mw.web = ns(_domDone=True, eval=told.append, bundledScript=lambda name: f'<script src="http://kc.test/_anki/{name}?v=5"></script>')
asked_for = []
Reviewer._initWeb(ns(revHtml=lambda: "", _bottomHTML=lambda: "", mw=mw, bottom=ns(web=ns(stdHtml=lambda *_a, **_k: None)),
                     web=ns(stdHtml=lambda _body, js=(), **_k: asked_for.extend(js), eval=lambda _js: None)))
ADDRESS = "http://kc.test/_anki/js/reviewer.js?v=5"
check("the script's address is the one Anki's review page asks for", asked_for == ["js/reviewer.js"] and cardscript._address() == ADDRESS,
      (asked_for, cardscript._address()))


class Other:
    def _initWeb(self):  # noqa: N802
        self.web.stdHtml("", js=["js/review-2.js"])


@functools.wraps(Other._initWeb)
def _wrapped(self):
    return None


aqt.reviewer.Reviewer = Other
got = [cardscript._address()]
Other._initWeb = _wrapped
got.append(cardscript._address())
Other._initWeb = lambda self: None
got.append(cardscript._address())
aqt.reviewer.Reviewer = Reviewer
check("... renamed: followed, also when someone wrapped the function; not named there: none", got == [ADDRESS.replace("reviewer", "review-2")] * 2 + [""], got)


def deck_page(kind=Overview):
    return "<button id=study>Study Now</button>" + pageparts.part(kind.__new__(kind), cardscript).body


def asks(message="kcread"):
    return pageparts.say(message)


mw.state, cardscript._cold = "overview", True
page = deck_page()
check("a deck's page has the script of it, no other page has", page.count("<script") == 1 and "kcread" in page
      and all("<script" not in deck_page(kind) for kind in (DeckBrowser, ReviewerBottomBar)), page)
try:
    from kioku.custom.decks import pageparts as deck_parts
except ImportError:
    deck_parts = None
check("... which doesn't make it another page for inplace.py", deck_parts is None or deck_parts.MOMENT.sub("", page) == "<button id=study>Study Now</button>", page)
answers = [asks("ans")]
mw.state = "deckBrowser"
answers.append(asks())  # (the page is being left)
mw.state, mw.web._domDone = "overview", False
answers.append(asks())  # (another page is on its way)
mw.web._domDone = True
kit.config.save({"enabled": False})
answers += [asks(), "<script" in deck_page()]
kit.config.save({"enabled": True})
check("nothing is read for a page that is being left, nor with the kit switched off", answers == [(False, None)] + [(True, "")] * 3 + [False], answers)
answers = [asks(), asks(), "<script" in deck_page()]
check("the address is given once, and later pages don't ask", answers == [(True, ADDRESS), (True, ""), False], answers)
App = Qt.ApplicationState
for state in (App.ApplicationInactive, App.ApplicationActive):
    cardscript._app_state(state)
check("back without having been away: nothing", not told and not cardscript._cold, told)
for state in (App.ApplicationInactive, App.ApplicationSuspended, App.ApplicationInactive, App.ApplicationActive):
    cardscript._app_state(state)
check("back from the background (WebKit has dropped it): once more, from the page that is up", told == [cardscript._reader()]
      and "<script" in deck_page() and asks() == (True, ADDRESS) and asks() == (True, ""), told)
mw.state, cardscript._cold = "deckBrowser", True
cardscript._app_state(App.ApplicationActive)
cardscript._state("review", "overview")
check("not from the deck list; and a review that opened has read it", len(told) == 1 and not cardscript._cold, told)
mw.web, mw.state = own_web, own_state

# --- the bar's page with its button ---------------------------------------------------------------------------------
COUNTS = "<span class=new-count><u>%d</u></span> + <span class=learn-count>1</span> + <span class=review-count>7</span>"
sent = []
bar_web = ns(eval=sent.append, evalWithCallback=lambda *_a: None, adjustHeightToFit=lambda: sent.append("measured"),
             hidden=False, page=lambda: ns(setBackgroundColor=lambda _c: None), height=lambda: 0)
rev = Reviewer.__new__(Reviewer)
rev.mw, rev.state, rev.bottom = mw, "question", ns(web=bar_web)
rev.card = ns(time_taken=lambda: 0, time_limit=lambda: 60000, should_show_timer=lambda: True)
rev._remaining = lambda: COUNTS % 3
mw.state, mw.col.conf["timeLim"], mw.baseHTML = "review", 0, lambda: ""


def bar_page(first=True):
    web = scr.bar_capture(BottomWebView)
    firstcard._coming = first
    try:
        BottomWebView.stdHtml(web, rev._bottomHTML(), css=["css/toolbar-bottom.css", "css/reviewer-bottom.css"],
                              js=["js/vendor/jquery.min.js", "js/reviewer-bottom.js"], context=ReviewerBottomBar(rev))
    finally:
        firstcard._coming = False
    return scr._notch(webscripts.with_viewport(web.html))


bar_page()  # (the bar's settings go into its page, so they aren't sent with its first side)
firstcard._coming = True
first = firstcard.question_js(rev)
check("the page's question side is what Anki sends, inert", first.count("kcFirst(") == 1 and "ansbut" in first
      and first.index("setReviewerTransitionActive(true)") < first.index("kcFirst(") and first.endswith("setTimeboxProgress(0, 0, 0); }")
      and not sent, (first, sent))
rev._remaining = lambda: COUNTS % 3 + "</script>"
check("... nothing in it can end the page's script", "</script" not in firstcard.question_js(rev))
rev._remaining = lambda: COUNTS % 3
for what, new in (("sends one thing more", lambda: [bar_web.eval(x) for x in ('showQuestion("a",0);', "setTimeboxProgress(0, 0, 0);", "more();")]),
                  ("sends something else", lambda: [bar_web.eval(x) for x in ('showQuestion("a",0,1);', "setTimeboxProgress(0, 0, 0);")]),
                  ("fails", lambda: 1 // 0)):
    rev._showAnswerButton = new
    check(f"an Anki that {what}: the page without its button, as Anki makes it", firstcard.question_js(rev) == "" and not sent, sent)
del rev._showAnswerButton
firstcard._coming = False
check("a bar drawn at another time: as Anki makes it", firstcard.question_js(rev) == "")
Reviewer._showAnswerButton(rev)
later = [js for js in sent if js != "measured"]
check("(what Anki sends when the card is on screen)", any(js.startswith("showQuestion(") for js in later), later)


# --- a review's pages being made ------------------------------------------------------------------------------------
class Rev:
    _qa_transition_active, card = True, None

    def nextCard(self):  # noqa: N802
        said.append(firstcard.coming())
        firstcard._inert = True
        if self.card:
            raise ValueError


said, woken = [], []
aqt.reviewer.Reviewer = Rev
firstcard.install()
aqt.reviewer.Reviewer = Reviewer
r = Rev()
r.bottom = ns(web=ns(eval=woken.append))
r.nextCard()
check("while Anki makes them, and no longer; Anki wakes the bar itself", said == [True] and not firstcard.coming() and not woken, (said, woken))
r._qa_transition_active = False
r.nextCard()
check("a bar that Anki wouldn't wake is woken", len(woken) == 1 and "setReviewerTransitionActive(false)" in woken[0], woken)
r.card = 1
try:
    r.nextCard()
except ValueError:
    said.append("raised")
check("an error is Anki's, as before", said[-1] == "raised" and not firstcard.coming())

ran = []
firstcard.once_there(lambda: ran.append(1))
firstcard._coming = True
firstcard.once_there(lambda: ran.append(1 // 0))
firstcard.once_there(lambda: ran.append(2))
firstcard._coming = False
waited = list(ran)
firstcard.arrived()
firstcard.arrived()
check("what changes around the pages comes with them, once; at any other time at once", waited == [1] and ran == [1, 2], (waited, ran))


# --- nobody measures a page that says its height itself ---------------------------------------------------------------
class Bar(QWidget):
    hidden, _domDone = False, True

    def adjustHeightToFit(self):  # noqa: N802
        asked.append(1)


asked, bar, reviewer = [], Bar(), mw.__dict__.get("reviewer")
bar.setFixedHeight(53)
barmeasure._measure_once(bar)
barmeasure._page += 1
mw.reviewer = ns(_reps=1)
bar._domDone = False
bar.adjustHeightToFit()
check("the bar's page on its way: not measured", not asked)
bar._domDone = True
bar.adjustHeightToFit()
check("... there and silent (its height isn't known): measured", asked == [1])
bar._kc_fit_known = (barmeasure._page, 87)
bar.setFixedHeight(0)
mw.reviewer._reps = None
bar.adjustHeightToFit()
closed = bar.height()
mw.reviewer._reps = 1
bar.adjustHeightToFit()
check("a review whose pages aren't made yet: the last one's bar stays closed", closed == 0 and bar.height() == 87 and asked == [1],
      (closed, bar.height(), asked))


class Shown:
    def __init__(self):
        self.mw = ns(progress=ns(single_shot=lambda *a: asked.append(a)))

    def show(self):
        self.mw.progress.single_shot(50, "adjustHeightToFit")


aqt.toolbar.BottomWebView = Shown
barmeasure._patch_show()
aqt.toolbar.BottomWebView = BottomWebView
asked.clear()
barmeasure._loading(ns(body=bar_page()), ReviewerBottomBar(rev))
Shown().show()
told = len(asked)
Shown().show()
barmeasure._loading(ns(body="an add-on's bar"), ReviewerBottomBar(rev))
Shown().show()
check("its page loaded: no measuring 50 ms later; shown again, or another page: as ever", told == 0 and len(asked) == 2, (told, asked))
if reviewer is not None:
    mw.reviewer = reviewer

win = ns(width=lambda: 600, screen=lambda: None, toolbarWeb=None)
win.bottomWeb = ns(width=lambda: 100, screen=lambda: ns(geometry=lambda: ns(width=lambda: 1180)))
aqt.mw = win
unlaid = pagescale._screen_width(win.bottomWeb)
win.bottomWeb.width = lambda: 600
check("a bar's width: the screen's until it is laid out, then its own (an iPad's narrower window)",
      (unlaid, pagescale._screen_width(win.bottomWeb)) == (1180, 600), unlaid)
aqt.mw = mw

# --- the Remaining Time box to come -------------------------------------------------------------------------------------
conf = {"bar_enabled": True, "bar_region": "bottom-center"}
rt = ns(config=ns(get=lambda: conf), addon=ns(bar=ns(hidden=False)))
addon, rtbox.addon = rtbox.addon, lambda: rt
mw.width, mw.height = lambda: 393, lambda: 852
got = [rtbox._coming()]
for change in ({"bar_region": "right-column"}, {"bar_region": "bottom-left", "bar_enabled": False}):
    conf.update(change)
    got.append(rtbox._coming())
conf["bar_enabled"] = rt.addon.bar.hidden = True
got.append(rtbox._coming())
rt.addon.bar.hidden = False
kit.config.save({"rt_join": False})
got.append(rtbox._coming())
kit.config.save({"rt_join": True})
check("a box over the bar is known before it is drawn; at a side, off, hidden or on its own: none", got == ["line", "", "", "", ""], got)
rtbox.addon = lambda: None
check("... and without the add-on", rtbox._coming() == "")
rtbox.addon = addon

# --- in the pages -----------------------------------------------------------------------------------------------------------
# (pycmd as the phone has it: from the page's end on)
SHIM = """<script>window.__sent = []; window.__at = []; window.__kiokuZoom = .85;
document.addEventListener('DOMContentLoaded', function () { window.pycmd = window.bridgeCommand = function (m) {
  __sent.push(m); __at.push(document.readyState); return false; }; });</script>"""
HEIGHTS = "__sent.filter(m => m.startsWith('kcansh:'))"
STATE = """() => { const m = document.getElementById('middle'), b = document.getElementById('ansbut');
  return {inert: m.inert, button: !!b && b.getBoundingClientRect().height > 20, counts: (document.getElementById('kc-counts') || m).textContent.trim(),
          time: (document.getElementById('kc-timer') || {}).textContent, page: document.documentElement.offsetHeight}; }"""
FITTED = """() => { const h = document.querySelector('.header'), t = h.querySelector('.toolbar'), c = document.documentElement.classList;
  return {shown: t.offsetWidth > 0, head: h.className, text: h.style.getPropertyValue('--kc-top-text'), cols: h.style.gridTemplateColumns,
    centred: h.kcCentred, tight: c.contains('kc-tight'), noroom: c.contains('kc-noroom'),
    links: [...t.querySelectorAll('.hitem')].map(e => ['margin-left', 'margin-right', 'padding-left', 'padding-right', '--kc-hl', '--kc-hr']
      .map(p => e.style.getPropertyValue(p)).concat(e.getBoundingClientRect().left, e.getBoundingClientRect().width))}; }"""
COUNT = """() => { let g = window.getComputedStyle; window.__styles = 0;
  window.getComputedStyle = function () { __styles++; return g.apply(window, arguments); }; }"""


# a deck's page that reads reviewer.js: the page as Anki makes it, its script, and what a test of it wants to know
DECK = """<!doctype html><html><head><script>
window.__sent = []; window.__answer = %s; window.__log = []; window.__heard = [];
window.pycmd = window.bridgeCommand = function (m, cb) { __sent.push(m); __log.push(['asked', performance.now()]);
  if (cb) { setTimeout(function () { cb(__answer); }, 5); } return false; };
requestAnimationFrame(function () { __log.push(['drawn', performance.now()]); });
new MutationObserver(function (all) { all.forEach(function (m) {
  m.addedNodes.forEach(function (n) { __log.push(['+' + n.nodeName, n.parentNode === document.documentElement, n.offsetWidth]); });
  m.removedNodes.forEach(function (n) { __log.push(['-' + n.nodeName]); }); }); }).observe(document.documentElement, {childList: true});
var listen = EventTarget.prototype.addEventListener;
EventTarget.prototype.addEventListener = function (e) { __heard.push(e); return listen.apply(this, arguments); };
</script></head><body>%s</body></html>"""
OWN = "Object.getOwnPropertyNames(window).filter(n => !n.startsWith('__') && n !== 'kcRead').sort().join()"
FRAMES = "__log.filter(l => /IFRAME/.test(l[0])).map(l => l[0])"
PROBE = b"\n;parent.__ran = [typeof _showQuestion, typeof parent._showQuestion, parent !== window, typeof pycmd];"


async def read_ahead(browser):
    """The page a review starts from has WebKit read the review's script."""
    cardscript._cold = True
    with_it = deck_page()

    async def open_page(body=with_it, answer=ADDRESS, status=200, wait=0.0):
        page = await browser.new_page()
        page.errors = []
        page.on("pageerror", lambda e: page.errors.append(str(e)))

        async def serve(route):
            if "/_anki/" not in route.request.url:
                return await route.fulfill(content_type="text/html", body=DECK % (json.dumps(answer), body))
            await asyncio.sleep(wait)
            try:
                await route.fulfill(status=status, content_type="text/javascript", body=light + PROBE if status == 200 else b"")
            except Exception:  # noqa: S110 (the page has gone, or doesn't want it any more)
                pass

        await page.route("**/*", serve)
        await page.goto("http://kc.test/deck")
        return page

    async def later(page, ms=900):
        await page.wait_for_timeout(ms)
        return {"sent": await page.evaluate("__sent"), "frames": await page.evaluate(FRAMES), "left": await page.evaluate("typeof kcRead"),
                "ran": await page.evaluate("window.__ran || null"), "errors": page.errors,
                "in it": await page.evaluate("document.querySelectorAll('iframe').length + frames.length")}

    clean = {"left": "undefined", "errors": [], "in it": 0}
    done = {**clean, "sent": ["kcread"], "frames": ["+IFRAME", "-IFRAME"]}
    page = await open_page()
    before = await page.evaluate("[document.documentElement.outerHTML, %s, __heard.length]" % OWN)
    await page.evaluate(cardscript._reader())  # (told a second time while it waits)
    got = await later(page, 1200)
    log = await page.evaluate("__log")
    drawn, asked, frame = (next((e for e in log if e[0] == what), [what, 0, 0]) for what in ("drawn", "asked", "+IFRAME"))
    check("a deck's page that has been up for a moment runs reviewer.js, in a frame of its own", got == {**done, "ran": ["function", "undefined", True, "undefined"]}, got)
    check("... not sooner than 0.4 s after it was drawn", asked[1] - drawn[1] > 380, (drawn, asked))
    check("... out of sight, beside the page's body", frame[1:] == [True, 0], frame)
    after = await page.evaluate("[document.documentElement.outerHTML, %s, __heard.slice(%d)]" % (OWN, before[2]))
    check("... and nothing of it is left: the same page, names and listeners", after == [before[0], before[1], []], (before[1] == after[1], after[2]))
    await page.close()
    page = await open_page()
    await page.mouse.move(200, 300)
    await page.mouse.down()
    got = await later(page)
    check("a touch before that: nothing is asked or read", got == {**clean, "sent": [], "frames": [], "ran": None}, got)
    await page.close()
    page = await open_page(wait=.5)
    await page.mouse.move(200, 300)
    await page.wait_for_function("document.querySelector('iframe')")
    await page.mouse.down()
    now = await page.evaluate("frames.length")
    got = await later(page)
    check("a touch while it is being read: the frame is gone at once", now == 0 and got == {**done, "ran": None}, (now, got))
    await page.close()
    page = await open_page(status=404)
    got = await later(page)
    check("a file that isn't there: the frame goes, too", got == {**done, "ran": None}, got)
    await page.close()
    page = await open_page(answer="")
    got = await later(page)
    check("no address: no frame", got == {**clean, "sent": ["kcread"], "frames": [], "ran": None}, got)
    await page.close()
    page = await open_page(body=with_it.replace("id=study", "id=other"))
    got = await later(page)
    check("a page nothing is studied from: nothing", got == {**clean, "sent": [], "frames": [], "ran": None}, got)
    await page.close()


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for style in ("capsule", "classic"):
            kit.config.save({"bar_style": style})
            sent.clear()
            Reviewer._showAnswerButton(rev)
            anki = "setReviewerTransitionActive(false);" + ";".join(js for js in sent if js != "measured")
            ctx = await browser.new_context(viewport={"width": 462, "height": 102}, device_scale_factor=2)
            page = await ctx.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.set_content(bar_page().replace("<head>", "<head>" + SHIM, 1))
            await page.wait_for_timeout(300)
            a, told, at = await page.evaluate(STATE), await page.evaluate(HEIGHTS), await page.evaluate("__at[0]")
            check(f"{style}: the page has its button and counts, inert", a["button"] and a["inert"] and a["counts"].replace(" ", "").startswith("3+1+7"), a)
            check(f"{style}: it says its height as it comes, once", len(told) == 1 and told[0].split(":")[1] == str(a["page"])
                  and at == "complete", (told, at, a))
            box = await page.evaluate("(() => { const r = document.getElementById('ansbut').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
            await page.mouse.click(*box)
            await page.mouse.click(3, box[1])
            check(f"{style}: a tap does nothing yet", "ans" not in await page.evaluate("__sent"), await page.evaluate("__sent"))
            await page.evaluate("window.__b = document.getElementById('ansbut')")
            await page.mouse.move(231, 1)
            one = await page.screenshot()
            await page.evaluate(anki)
            two = await page.screenshot()
            b = await page.evaluate(STATE)
            check(f"{style}: Anki's own script finds the same picture, and wakes it", one == two and b == {**a, "inert": False}
                  and await page.evaluate("__b === document.getElementById('ansbut') && __b.isConnected"), (one == two, a, b))
            await page.wait_for_timeout(200)
            check(f"{style}: ... and the height is the same: nothing said", len(await page.evaluate(HEIGHTS)) == 1, await page.evaluate(HEIGHTS))
            await page.mouse.click(*box)
            check(f"{style}: now a tap answers, once", (await page.evaluate("__sent")).count("ans") == 1)
            again = next(js for js in sent if js.startswith("showQuestion("))
            await page.evaluate("showAnswer('<button id=x>an answer</button>')")
            await page.evaluate(again.replace("<u>3</u>", "<u>2</u>"))
            c = await page.evaluate(STATE)
            check(f"{style}: the next question is drawn as ever", c["button"] and c["counts"].replace(" ", "").startswith("2+1+7"), c)
            check(f"{style}: no errors in the page", not errors, errors)
            page = await ctx.new_page()
            await page.set_content(bar_page().replace("<head>", "<head>" + SHIM, 1))
            await page.wait_for_timeout(100)
            await page.evaluate("setRemainingCounts(9, 9, 9)")
            await page.evaluate(anki)
            d = await page.evaluate(STATE)
            check(f"{style}: counts changed before that: Anki's script has the last word", d["counts"].replace(" ", "").startswith("3+1+7"), d)
            await ctx.close()
        kit.config.save({"bar_style": "capsule"})

        # reviewer.js in a page: image occlusion's shapes still turn into fabric's, which runs then
        mark = b'"node_modules/fabric/dist/fabric.js"(exports) {'
        shape = """() => { const f = () => window.__fab || 0, out = [f()], A = anki.imageOcclusion;
          const o = new A.Rectangle({left: .1, top: .1, width: .2, height: .2}).toFabric({width: 100, height: 100});
          return out.concat(o.type, Math.round(o.width), f()); }"""
        for what, text, start in (("as it was", real, 1), ("lighter", light, 0)):
            page = await browser.new_page()
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.set_content("<div id=qa></div>")
            await page.evaluate("window.pycmd = window.bridgeCommand = function () {}")
            await page.add_script_tag(content=text.replace(mark, mark + b"window.__fab = (window.__fab || 0) + 1;", 1).decode())
            got = await page.evaluate(shape)
            check(f"reviewer.js {what}: fabric run {start} times at the start, its shapes work", got == [start, "rect", 20, 1] and not errors, (got, errors))
            await page.close()

        await read_ahead(browser)

        # the top bar: the same links at the same sizes are not measured again
        ctx, page = await scr.open_frame(browser, s.frame(s.top(), s.decks()), 1)
        top = scr.frame_of(page, "top")
        await top.evaluate(COUNT)
        seen = []
        for _ in range(2):
            await top.evaluate("__styles = 0, kcBar(false, '', false)")
            await page.wait_for_timeout(150)
            seen.append((await top.evaluate("__styles"), await top.evaluate(FITTED)))
            await top.evaluate("kcBar(true, 'Decks', false)")
            await page.wait_for_timeout(150)
        gone = await top.evaluate(FITTED)
        check("the top bar's links come back as they were fitted", seen[0][1]["shown"] and seen[0][1] == seen[1][1], seen)
        check("... without being measured again", seen[1][0] * 3 < seen[0][0], [n for n, _ in seen])
        check("... and nothing of it is left on the deck list", not gone["shown"] and gone["cols"] == "" and gone["text"] == ""
              and not gone["tight"] and not any("".join(map(str, link[:6])) for link in gone["links"]), gone)
        LONG = "document.querySelector('.right-tray').insertAdjacentHTML('afterbegin', '<b id=kx style=\"padding: 0 9px\">12:34</b>')"
        await top.evaluate(LONG)
        await top.evaluate("kcBar(false, '', false)")
        await page.wait_for_timeout(150)
        wide = await top.evaluate(FITTED)
        await ctx.close()
        ctx, page = await scr.open_frame(browser, s.frame(s.top(), s.decks()), 1)
        top = scr.frame_of(page, "top")
        await top.evaluate(LONG)
        await top.evaluate("kcBar(false, '', false)")
        await page.wait_for_timeout(150)
        check("something else in the bar: fitted afresh, as in a new page", wide == await top.evaluate(FITTED) and wide != seen[0][1], wide)
        await ctx.close()
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
