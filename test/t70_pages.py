"""-70, the deck list and overview pass (pagelook, heatmap, autosync, battery; look while off):

- the congrats page ("Congratulations! You have finished this deck for now.") in the
  overview's inset, type and blue, with the overview's capsules at its end; and the styling it
  turns on in the main window turned off for the pages after it (it ran on every later deck
  list, overview and review: a script and a style pass each, Study Now in Helvetica);
- the overview as wide as the deck list's card in landscape, Review Heatmap centred there,
  its four figures two to a row in landscape too, the page's end clear of the home indicator;
- zeros grey on Today and the overview, as the deck rows'; the deck card ending with its last
  row; the pull capsule set off from the Today card under it; the overview's capsules Anki's
  own links (Unbury, no Description for a filtered deck); dead rules and listeners gone;
- the sync when back: never started in the background, and no retries waking the phone
  there; after a quiet sync that ends once Kioku is back; not again after a tap on Sync while
  it waited; the 10-minute refresh's catch-up waiting for it (one deck list draw, not two);
- the AnkiMobile home screen's look (off by default) free while off; the files clean.

Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright (WebKit, else Chromium; the style-pass
counts need Chromium).

    python3 t70_pages.py
"""
import asyncio
import os
import re
import subprocess
import sys
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pages45  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.deckbrowser import DeckBrowser  # noqa: E402
from aqt.overview import Overview  # noqa: E402
from aqt.qt import QFont, Qt  # noqa: E402
from aqt.webview import AnkiWebView, WebContent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.core import assets, pages  # noqa: E402
from kioku.custom.decks import capsules, congrats, pagelook  # noqa: E402
from kioku.custom.system import autosync, battery, heatmap  # noqa: E402

OUT = os.path.join(HERE, "out", "t70_pages")
os.makedirs(OUT, exist_ok=True)
SK = os.path.join(os.environ["KIOKU_APP"], "app_packages", "_aqt", "data", "web", "sveltekit")

env = ui39.Env(night=False, settings={"ios_pages": True, "today_card": True, "pull_sync": True})
check("a usual setup: the iOS look for the deck list and overview, the AnkiMobile one off",
      pagelook.active())


# ---- the styling the congrats page turns on, off again for the pages after it -------------------
class MainWeb:
    """The main window's web view, as far as Anki's load-finished handler goes."""

    def __init__(self):
        self._uses_dynamic_styling = False
        self.injected = 0

    def eval(self, js):
        pass

    def add_dynamic_styling_and_props_then_show(self):
        self.injected += 1


class Reviewer:  # (the review's page: only its web view counts here)
    pass


def visits(plain):
    """Congrats, then the deck list, an overview and a review, each loaded and finished as Anki
    does it (stdHtml's hook, then AnkiWebView._on_load_finished); the styling passes counted."""
    real = pages._dressers[:]
    if not plain:
        pages._dressers[:] = [d for d in real if d[1] is not congrats._made]  # (as up to -69)
    web = MainWeb()
    env.mw.web = web
    try:
        web._uses_dynamic_styling = True  # what load_sveltekit_page("congrats") sets
        AnkiWebView._on_load_finished(web)
        styled = web.injected
        for kind in (DeckBrowser, Overview, Reviewer):
            context = kind.__new__(kind)
            context.web, context.mw = web, env.mw
            pages._dress(WebContent(), context)
            AnkiWebView._on_load_finished(web)
        return styled, web.injected - styled
    finally:
        pages._dressers[:] = real
        del env.mw.web


before, after = visits(False), visits(True)
check(f"congrats page: Anki's styling once, as before ({after[0]})", after[0] == 1 == before[0], (before, after))
check(f"the 3 pages after it: Anki's styling for address-loaded pages {before[1]} -> {after[1]} times",
      before[1] == 3 and after[1] == 0, (before, after))
other = types.SimpleNamespace(_uses_dynamic_styling=True)
env.mw.web = MainWeb()
pages._dress(WebContent(), types.SimpleNamespace(web=other))
check("... only the main window's (another web view keeps its own)", other._uses_dynamic_styling)
del env.mw.web


# what Anki adds each time (AnkiWebView.add_dynamic_styling_and_props_then_show, the phone's branch)
class StyleSource:
    title = "main webview"

    def __init__(self):
        self.js = []

    def font(self):
        f = QFont(".AppleSystemUIFont")
        f.setPointSizeF(13)
        return f

    def logicalDpiX(self):
        return 72

    def app_zoom_factor(self):
        return 1

    def standard_css(self):
        return AnkiWebView.standard_css(self)

    def evalWithCallback(self, js, callback):
        self.js.append(js)


source = StyleSource()
AnkiWebView.add_dynamic_styling_and_props_then_show(source)
INJECT = source.js[0]
check("(Anki's added styling names Qt's font, which WebKit doesn't take)", ".AppleSystemUIFont" in INJECT, INJECT[:200])

# ---- the congrats page's look comes when Anki styled it, in the main window's overview -------------
evals = []
congrats_web = types.SimpleNamespace(eval=evals.append)
env.mw.web, env.mw.state = congrats_web, "overview"
env.mw.overview = Overview.__new__(Overview)
env.mw.overview.mw = env.mw
congrats._styled(congrats_web)
check("congrats page: the overview's look and capsules, once styled", len(evals) == 1 and "kc-congrats" in evals[0]
      and "kc-actions" in evals[0] and "/congrats$/" in evals[0].replace("\\", ""), evals[:1])
evals.clear()
congrats._styled(types.SimpleNamespace(eval=evals.append))
env.mw.state = "deckBrowser"
congrats._styled(congrats_web)
check("... not another web view's page, nor outside the overview", evals == [], evals)
env.mw.state = "overview"
del env.mw.web
env.mw.state = "deckBrowser"


# ---- the overview's capsules are Anki's links ------------------------------------------------------
def links(dyn, buried):
    deck = {"dyn": dyn}
    col = types.SimpleNamespace(decks=types.SimpleNamespace(current=lambda: deck),
                                sched=types.SimpleNamespace(have_buried=lambda: buried))
    ov = Overview.__new__(Overview)
    ov.mw = types.SimpleNamespace(col=col)
    return [cmd for cmd, _label in capsules.for_deck(ov)]


check("overview capsules: Unbury when cards are buried (as Anki's bar)",
      links(0, True) == ["opts", "studymore", "unbury", "description"], links(0, True))
check("... a filtered deck: Rebuild and Empty, no Description (as Anki's bar)",
      links(1, False) == ["opts", "refresh", "empty"], links(1, False))
broken = types.SimpleNamespace(mw=None)
check("... the kit's own list if Anki's can't be had",
      [c for c, _ in capsules.for_deck(broken)] == ["opts", "studymore", "description"])

# ---- dead rules and listeners -----------------------------------------------------------------------
list_js, hold_js = assets.load("decks/decklist.js"), assets.load("decks/hold.js", HOLD="kcdk:hold:", DRAG=True)
check("deck list: no empty touch listener of its own (hold.js's, always beside it, gives :active)",
      "touchstart" not in list_js and "touchstart" in hold_js)
wc = WebContent()
pages._dress(wc, DeckBrowser.__new__(DeckBrowser))
check("... hold.js is in every deck list page", list_js in wc.head and hold_js in wc.head)
row_css = capsules.style()
check("capsules' CSS: the card's rules gone (48 px rows, the card's corners and clip)",
      "48px" not in row_css and "clip-path" not in row_css
      and "border-radius: 26px" not in row_css and "border-radius: 16px" in row_css
      and "height: 32px" in row_css, row_css)
check("deck card: no padding under its last row", "padding: 0 0 6px" not in assets.load("decks/decklist.css"))
check("Review Heatmap: the figures' grid at every width (portrait only before), the card's inset kept",
      heatmap.look().count("@media") == 1 and "grid-template-columns" in heatmap.look()
      and "100% - 32px" in heatmap.look())

# ---- the pages in a browser ----------------------------------------------------------------------------------
HEAT = ('<div class="rh-container"><div class="heatmap"><svg width="583" height="77" viewBox="0 0 583 77">'
        '<rect width="583" height="77" fill="#7bc96f"/></svg></div><div class="streak">'
        '<span class="streak-info">Daily average:</span> <span class="sstats">240 cards</span> '
        '<span class="streak-info">Days learned:</span> <span class="sstats">100%</span> '
        '<span class="streak-info">Longest streak:</span> <span class="sstats">1000 days</span> '
        '<span class="streak-info">Current streak:</span> <span class="sstats">1000 days</span></div></div>'
        '<style>.streak {margin-top: .5em} .streak-info {margin-left: 1em} .sstats {font-weight: bold}'
        '.rh-container {margin: 1.5em auto 0}</style>')
ESTIMATE = ('<div id="rt-estimate" style="margin:0.9em auto 0;text-align:center">About <b>42m</b> to finish '
            'today\'s cards</div>')
SIDE = 59  # Kioku's --kioku-safe-left/right in landscape
PORTRAIT, LANDSCAPE = (462, 896), (1002, 426)


def heat_decks(_browser, content):  # noqa: ANN001
    content.stats += HEAT


def deck_list(e):
    gui_hooks.deck_browser_will_render_content.append(heat_decks)
    try:
        return pages45.deck_list_page(e)
    finally:
        gui_hooks.deck_browser_will_render_content.remove(heat_decks)


def overview(e, counts):
    body = Overview._body
    Overview._body = body.replace("%(table)s", "%(table)s" + (ESTIMATE + HEAT).replace("%", "%%"))
    try:
        return pages45.overview_page(e, counts=counts)
    finally:
        Overview._body = body


TOUCH = """() => { window.touch = (kind, x, y) => {
  const e = new Event(kind, {bubbles: true, cancelable: true});
  Object.defineProperty(e, 'touches', {value: kind === 'touchend' ? [] : [{clientX: x, clientY: y, identifier: 1}]});
  document.body.dispatchEvent(e); }; }"""
BOX = """(s) => { const e = document.querySelector(s); if (!e) return null;
  const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.top),
  Math.round(r.bottom)]; }"""
STREAK = """() => [...document.querySelectorAll('.streak span')].map(e => { const r = e.getBoundingClientRect();
  return [Math.round(r.top), Math.round(r.height)]; })"""
FAINT = """() => { const s = document.createElement('span'); s.style.color = 'var(--fg-faint)';
  document.body.appendChild(s); const c = getComputedStyle(s).color; s.remove(); return c; }"""
METRICS = ("RecalcStyleCount", "LayoutCount", "RecalcStyleDuration", "LayoutDuration", "ScriptDuration")


async def page_of(browser, html, size, land=False, night=False):
    ctx = await browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=2)
    page = await ctx.new_page()
    pre = "<script>window.pycmd = function (c) { (window.sent = window.sent || []).push(c); };</script>"
    if land:
        pre += f"<style>html {{ padding-left: {SIDE}px; padding-right: {SIDE}px; }}</style>"
    await page.set_content(html.replace("<head>", "<head>" + pre, 1))
    await page.wait_for_timeout(300)
    return ctx, page


async def congrats_page(browser, night, size, land, strict=False):
    """Anki's congrats page served as Kioku's server does (its script policy taken out, as for
    Anki's trusted pages; strict: kept), Anki's styling added, then the kit's."""
    import anki.scheduler_pb2 as sched_pb
    from aqt.mediasrv import _strip_csp_meta as strip_csp

    base = "http://127.0.0.1:40000/"
    info = sched_pb.CongratsInfoResponse(bridge_commands_supported=True, learn_remaining=3, secs_until_next_learn=600,
                                         have_sched_buried=True,
                                         deck_description="Missed questions from class.").SerializeToString()
    col = env.mw.col

    async def handle(route, request):
        url = request.url[len(base):].split("#")[0].split("?")[0]
        if url == "congrats":
            page_html = open(os.path.join(SK, "index.html"), "rb").read()
            if strict:  # (as served with its script policy kept: inline onclick attributes blocked)
                return await route.fulfill(status=200, body=page_html, headers={"content-type": "text/html"})
            return await route.fulfill(status=200, body=strip_csp(page_html), headers={"content-type": "text/html"})
        if url.startswith("_app/") and os.path.exists(os.path.join(SK, url)):
            kind = {"js": "text/javascript", "mjs": "text/javascript", "css": "text/css"}.get(url.rsplit(".", 1)[-1],
                                                                                            "application/json")
            return await route.fulfill(status=200, body=open(os.path.join(SK, url), "rb").read(),
                                       headers={"content-type": kind})
        if url == "_anki/i18nResources":
            return await route.fulfill(status=200, body=col._backend.i18n_resources_raw(request.post_data_buffer or b""))
        if url == "_anki/congratsInfo":
            return await route.fulfill(status=200, body=info)
        return await route.fulfill(status=404, body=b"")

    ctx = await browser.new_context(viewport={"width": size[0], "height": size[1]}, device_scale_factor=2)
    page = await ctx.new_page()
    await page.route(base + "**", handle)
    await page.goto(base + "congrats" + ("#night" if night else ""))
    await page.wait_for_selector(".congrats h1", timeout=8000)
    pad = f"html {{ padding-left: {SIDE}px; padding-right: {SIDE}px; }}" if land else ""
    await page.evaluate("(pad) => { const s = document.createElement('style'); s.textContent = pad;"
                        " document.head.appendChild(s); window.pycmd = (c) => (window.sent = window.sent || []).push(c);"
                        " window.bridgeCommand = window.pycmd; }", pad)
    await page.evaluate("() => {" + INJECT + "}")
    if night:
        await page.evaluate("() => document.documentElement.classList.add('night-mode')")
    rows = [("opts", "Options"), ("studymore", "Custom Study"), ("unbury", "Unbury"), ("description", "Description")]
    await page.evaluate("() => {" + congrats.look(rows) + "}")
    await page.evaluate("() => {" + congrats.look(rows) + "}")  # (a second styling: nothing twice)
    await page.wait_for_timeout(200)
    got = await page.evaluate("""() => { const q = (s) => document.querySelector(s), box = (e) => { if (!e) return null;
        const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.top),
        Math.round(r.bottom)]; };
      return {h1: box(q('.congrats h1')), p: box(q('.congrats p')), caps: box(q('.kc-actions')),
        font: getComputedStyle(q('.congrats h1')).fontFamily, size: getComputedStyle(q('.congrats p')).fontSize,
        h1size: getComputedStyle(q('.congrats h1')).fontSize, link: getComputedStyle(q('.congrats a')).color,
        desc: getComputedStyle(q('.congrats .description')).borderTopStyle,
        last: [...document.body.children].filter(e => !/^(SCRIPT|NAV)$/.test(e.tagName) && !e.id.startsWith('kc-tab')).pop().className, styles: document.querySelectorAll('#kc-congrats').length,
        capsules: document.querySelectorAll('.kc-actions').length,
        labels: [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent),
        width: document.scrollingElement.scrollWidth}; }""")
    await page.click(".kc-actions a")
    got["sent"] = await page.evaluate("() => window.sent || []")
    await page.screenshot(path=os.path.join(OUT, f"congrats-{'dark' if night else 'light'}-{'l' if land else 'p'}.png"),
                          full_page=True)
    await ctx.close()
    return got


async def browse(pages_in):
    from playwright.async_api import async_playwright

    got = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        chromium = browser.browser_type.name == "chromium"
        decks_p, decks_l, decks_dark, ov_p, ov_l = pages_in

        # deck list, portrait: the card ends with its last row; Today's zeros grey
        ctx, page = await page_of(browser, decks_p, PORTRAIT)
        got["gap"] = await page.evaluate("""() => { const t = document.querySelector('table:has(.decktd)'),
            rows = t.querySelectorAll('tr.deck'); return Math.round(t.getBoundingClientRect().bottom
            - rows[rows.length - 1].getBoundingClientRect().bottom); }""")
        got["tiles"] = await page.evaluate("() => [...document.querySelectorAll('#kc-today .kc-tile')].map(t => t.className)")
        await page.evaluate("""() => document.querySelectorAll("tr.deck [class$='-count']").forEach(e => {
            e.textContent = '0'; })""")
        await page.wait_for_timeout(350)
        got["zero_tiles"] = await page.evaluate("""() => [...document.querySelectorAll('#kc-today .kc-tile')].map(t =>
            [t.className.includes('kc-zero'), getComputedStyle(t.querySelector('b')).color])""")
        got["faint"] = await page.evaluate(FAINT)
        if chromium:
            # what Anki's styling for address-loaded pages cost each later page (now never run there)
            cdp = await ctx.new_cdp_session(page)
            await cdp.send("Performance.enable")
            m0 = {m["name"]: m["value"] for m in (await cdp.send("Performance.getMetrics"))["metrics"]}
            await page.evaluate("() => {" + INJECT + "}")
            await page.evaluate("() => document.body.offsetHeight")
            m1 = {m["name"]: m["value"] for m in (await cdp.send("Performance.getMetrics"))["metrics"]}
            got["inject"] = {k: m1[k] - m0[k] for k in METRICS}
        await page.screenshot(path=os.path.join(OUT, "decks-light-p.png"), full_page=True)
        await ctx.close()

        # deck list, landscape: the heatmap's figures two to a row, none broken
        ctx, page = await page_of(browser, decks_l, LANDSCAPE, land=True)
        got["heat_l"] = await page.evaluate(BOX, ".rh-container")
        got["table_l"] = await page.evaluate(BOX, "table:has(.decktd)")
        got["streak_l"] = await page.evaluate(STREAK)
        await page.screenshot(path=os.path.join(OUT, "decks-light-l.png"), full_page=True)
        await ctx.close()

        # deck list, dark: the pull capsule over the Today card
        ctx, page = await page_of(browser, decks_dark, PORTRAIT, night=True)
        await page.evaluate(TOUCH)
        await page.evaluate("() => { touch('touchstart', 200, 100); touch('touchmove', 200, 160);"
                            " touch('touchmove', 200, 230); touch('touchend', 0, 0); }")
        await page.wait_for_timeout(250)
        got["pull"] = await page.evaluate("""() => [getComputedStyle(document.getElementById('kc-pull')).backgroundColor,
            getComputedStyle(document.getElementById('kc-today')).backgroundColor,
            getComputedStyle(document.getElementById('kc-pull')).boxShadow,
            document.getElementById('kc-pull').textContent, window.sent || []]""")
        await page.screenshot(path=os.path.join(OUT, "pull-dark-p.png"))
        await ctx.close()

        # overview, portrait: a 0 grey; the capsules Anki's links
        ctx, page = await page_of(browser, ov_p, PORTRAIT)
        got["ov_zero"] = await page.evaluate("""() => ['new-count', 'learn-count', 'review-count'].map(c => {
            const e = document.querySelector('center > table table .' + c); return [e.textContent.trim(),
            e.classList.contains('kc-zero'), getComputedStyle(e).color]; })""")
        got["ov_faint"] = await page.evaluate(FAINT)
        got["ov_caps"] = await page.evaluate("() => [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent)")
        # the congrats script on a page that isn't the congrats page: nothing
        await page.evaluate("() => {" + congrats.look([("opts", "Options")]) + "}")
        got["guard"] = await page.evaluate("() => [!!document.getElementById('kc-congrats'),"
                                           " document.querySelectorAll('.kc-actions').length]")
        await page.screenshot(path=os.path.join(OUT, "overview-light-p.png"), full_page=True)
        await ctx.close()

        # overview, landscape: as wide as the deck list's card, the heatmap centred, the end clear
        ctx, page = await page_of(browser, ov_l, LANDSCAPE, land=True)
        for key, sel in (("card", "center > table table"), ("study", "#study"), ("title", "center > h3"),
                         ("heat", ".rh-container"), ("svg", ".rh-container svg"), ("caps", ".kc-actions")):
            got["ov_l_" + key] = await page.evaluate(BOX, sel)
        got["ov_l_streak"] = await page.evaluate(STREAK)
        got["ov_l_end"] = await page.evaluate("() => document.scrollingElement.scrollHeight")
        await page.screenshot(path=os.path.join(OUT, "overview-light-l.png"), full_page=True)
        await ctx.close()

        # the congrats page
        if os.path.exists(os.path.join(SK, "index.html")):
            got["congrats_p"] = await congrats_page(browser, False, PORTRAIT, False)
            got["congrats_l"] = await congrats_page(browser, True, LANDSCAPE, True)
            got["congrats_strict"] = await congrats_page(browser, False, PORTRAIT, False, strict=True)
        await browser.close()
    got["chromium"] = chromium
    return got


decks_p = deck_list(env)
ov_p = overview(env, (12, 0, 148))
ov_l = overview(env, (12, 3, 148))
env_dark = ui39.Env(night=True, settings={"ios_pages": True, "today_card": True,
                                          "pull_sync": True})
decks_dark = deck_list(env_dark)
env = ui39.Env(night=False, settings={"ios_pages": True, "today_card": True, "pull_sync": True})
got = asyncio.run(browse((decks_p, decks_p, decks_dark, ov_p, ov_l)))


def two_rows(spans):
    tops = sorted({t for t, _ in spans})
    line = min(h for _, h in spans)
    return len(spans) == 8 and len(tops) == 2 and all(h < line * 1.6 for _, h in spans)


check("deck card: its last row ends at the card's end (6 px strip under it before)", got["gap"] == 0, got["gap"])
check("Today: figures over 0 keep their colours", not any("kc-zero" in c for c in got["tiles"]), got["tiles"])
check("Today: a 0 grey, as the deck rows' zeros", all(z and c == got["faint"] for z, c in got["zero_tiles"]),
      (got["zero_tiles"], got["faint"]))
if got["chromium"]:
    i = got["inject"]
    check(f"(Anki's styling on a deck list: {i['RecalcStyleCount']:.0f} style pass, {i['LayoutCount']:.0f} layout, "
          f"{(i['RecalcStyleDuration'] + i['LayoutDuration'] + i['ScriptDuration']) * 1000:.1f} ms here, each later "
          "page before -70; none now)", i["RecalcStyleCount"] >= 1, i)
check("landscape deck list: the heatmap in the card's inset", got["heat_l"][:2] == got["table_l"][:2] == [75, 927],
      (got["heat_l"], got["table_l"]))
check("landscape: the heatmap's four figures two to a row, none broken (\"1000\" / \"days\" before)",
      two_rows(got["streak_l"]), got["streak_l"])
pull_bg, today_bg, shadow, label, sent = got["pull"]
check("dark: the pull capsule a grey above the Today card's, with the Undo capsule's shadow",
      pull_bg != today_bg and ".5" in shadow and "Syncing" in label and sent == ["kcsync"], got["pull"])
check("overview: a 0 grey, as the deck list's; other figures keep their colours",
      got["ov_zero"][1][:2] == ["0", True] and got["ov_zero"][1][2] == got["ov_faint"]
      and not got["ov_zero"][0][1] and got["ov_zero"][0][2] != got["ov_faint"], (got["ov_zero"], got["ov_faint"]))
check("overview: Anki's links as its capsules", got["ov_caps"] == ["Options", "Custom Study", "Description"],
      got["ov_caps"])
check("the congrats script elsewhere does nothing", got["guard"] == [False, 1], got["guard"])
card = got["ov_l_card"]
check("landscape overview: the card, Study Now and the heatmap as wide as the deck list's card (728 px before)",
      card[:2] == got["ov_l_study"][:2] == got["ov_l_heat"][:2] == [75, 927], (card, got["ov_l_study"], got["ov_l_heat"]))
check("... the title 4 px in, as in portrait", got["ov_l_title"][0] == 79, got["ov_l_title"])
svg = got["ov_l_svg"]
check("... the heatmap centred (on the left before)", abs((svg[0] + svg[1]) / 2 - 501) <= 1, svg)
check("... its figures two to a row", two_rows(got["ov_l_streak"]), got["ov_l_streak"])
check("... the page ends 46 px or more under the capsules (-84: the tab bar's room too; 18: over the home indicator)",
      got["ov_l_end"] - got["ov_l_caps"][3] >= 46, (got["ov_l_end"], got["ov_l_caps"]))
if "congrats_p" in got:
    cp, cl = got["congrats_p"], got["congrats_l"]
    check("congrats page: text on the overview's inset (2 px from the screen's sides before)",
          cp["h1"][0] == 28 and cp["h1"][1] == 434 and cp["p"][0] >= 16 and cp["p"][1] <= 446, (cp["h1"], cp["p"]))
    check("... the system font, 22 px bold title, 15 px text in the middle (-84; 40 px regular in Helvetica before -70)",
          cp["font"].startswith("-apple-system") and cp["h1size"] == "22px" and cp["size"] == "15px", cp)
    check("... links in a deep accent that reads on the page (Anki's blue before)", re.fullmatch(r"color\(srgb 0 0\.26\d* 0\.49\d*\)", cp["link"]), cp["link"])
    check("... the description plain, as the overview's", cp["desc"] == "none", cp["desc"])
    check("... the overview's capsules last on the page, once", "kc-small" in cp["last"] and cp["capsules"] == 1
          and cp["styles"] == 1 and cp["labels"] == ["Options", "Custom Study", "Unbury", "Description"]
          and cp["sent"] == ["opts"], cp)
    check("... landscape: as wide as the deck list's card (540 px column before)",
          cl["h1"][0] == 133 and cl["caps"][:2] == [121, 881] and cl["width"] == 1002, cl)
    check("... dark: links in the dark accent, lighter by the theme's ink", re.fullmatch(r"color\(srgb 0\.39\d* 0\.73\d* 0\.99\d*\)", cl["link"]), cl["link"])
    check("... the capsules work with the page's script policy kept too (no onclick attributes)",
          got["congrats_strict"]["sent"] == ["opts"], got["congrats_strict"]["sent"])
else:
    check("(congrats page not drawn: no SvelteKit pages in KIOKU_APP)", True)

# ---- the sync when back -----------------------------------------------------------------------------------
calls, busy, changes, held = [], [False], [False], []


class Out:
    NO_CHANGES = 0

    def __init__(self, required=0, remote=False):
        self.required, self.remote_collection_changed, self.host_number, self.new_endpoint = required, remote, 3, ""


class QuietOp:
    """A QueryOp whose end the test decides."""
    running = []

    def __init__(self, parent, op, success):
        self.op, self.success, self.fail = op, success, None

    def failure(self, fn):
        self.fail = fn
        return self

    def run_in_background(self):
        QuietOp.running.append(self)

    def end(self, out):
        QuietOp.running.remove(self)
        self.success(out) if not isinstance(out, Exception) else self.fail(out)


def anki_sync(after):
    calls.append("anki")
    autosync._sync_started()  # (gui_hooks.sync_will_start: autosync and battery listen)
    battery._sync_started()


refreshes = []
mw = types.SimpleNamespace(
    state="deckBrowser",
    col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: changes[0]),
                              sync_collection=lambda auth, media: calls.append("quiet")),
    pm=types.SimpleNamespace(sync_auth=lambda: "AUTH", set_host_number=lambda n: None, set_current_sync_url=lambda u: None,
                             meta=env.mw.pm.meta),
    can_auto_sync=lambda: True, progress=types.SimpleNamespace(busy=lambda: busy[0], single_shot=lambda ms, fn, *a: (
        __import__("aqt.qt", fromlist=["QTimer"]).QTimer.singleShot(ms, fn))),
    _background_op_count=0, media_syncer=types.SimpleNamespace(is_syncing=lambda: False),
    _refresh_after_sync=lambda: None, _sync_collection_and_media=anki_sync,
    onRefreshTimer=lambda: refreshes.append("decks"))
real_mw, aqt.mw = aqt.mw, mw
import aqt.operations  # noqa: E402

real_op, aqt.operations.QueryOp = aqt.operations.QueryOp, QuietOp
real_hold, autosync._hold = autosync._hold, held.append
real_settle, real_busy_ms, real_tries = autosync.SETTLE_MS, autosync.BUSY_MS, autosync.BUSY_TRIES
autosync.SETTLE_MS, autosync.BUSY_MS = 100, 100
autosync.LEAVE_MS = 0
check("(Sync When You Leave and Come Back on)", custom.config.on("auto_sync") and autosync.wanted(mw))
wakes = []
real_sync_now = autosync._sync_now


def counted(*a, **k):
    wakes.append(autosync._state.front)
    return real_sync_now(*a, **k)


autosync._sync_now = counted
autosync._state = autosync.State()


def leave():
    autosync._app_state(Qt.ApplicationState.ApplicationInactive)
    autosync._app_state(Qt.ApplicationState.ApplicationSuspended)
    QTest.qWait(20)  # (-91: the quiet sync begins LEAVE_MS after leaving)


def back_after(seconds):
    if autosync._state.left is not None:
        autosync._state.left -= seconds
    autosync._app_state(Qt.ApplicationState.ApplicationInactive)
    autosync._app_state(Qt.ApplicationState.ApplicationActive)


# gone again before it began
back_after(0)
leave()
back_after(600)
check("back after 10 minutes: the sync is coming", autosync.coming() and calls == [], (autosync._state, calls))
leave()  # (within the 0.7 s)
QTest.qWait(250)
check("gone again before it began: no sync started in the background, kept for the return",
      calls == [] and autosync._state.attention and not autosync.coming(), (calls, autosync._state))
back_after(5)
QTest.qWait(250)
check("... and it comes then, once", calls == ["anki"] and not autosync._state.attention, calls)

# a glance at Control Center as the sync is coming (asked for: the quiet sync failed)
calls.clear()
autosync._state.attention = True
leave()
back_after(30)
autosync._app_state(Qt.ApplicationState.ApplicationInactive)
autosync._app_state(Qt.ApplicationState.ApplicationActive)
QTest.qWait(300)
check("a glance at Control Center as it comes: one sync, not two", calls == ["anki"], calls)

# a busy Anki, then Kioku leaves: its retries stop there
calls.clear()
busy[0] = True
leave()
back_after(600)
QTest.qWait(150)
leave()
wakes.clear()
QTest.qWait(600)
check(f"busy Anki, Kioku gone: {len(wakes)} wake-up in the background (one every 1.5 s up to 30 s before), no sync",
      len(wakes) <= 1 and calls == [] and autosync._state.attention, (wakes, calls))
busy[0] = False
back_after(5)
QTest.qWait(250)
check("... the sync at the next return", calls == ["anki"], calls)

# Sync tapped while the sync when back waits for a busy Anki
calls.clear()
busy[0] = True
leave()
back_after(600)
QTest.qWait(150)
check("waiting for a busy Anki: still coming", autosync.coming(), autosync._state)
anki_sync(None)  # (the Sync button, or pull to sync)
busy[0] = False
QTest.qWait(400)
check("Sync tapped meanwhile: no second sync after it", calls == ["anki"] and not autosync.coming(), calls)

# the quiet sync on leaving ends once Kioku is back
calls.clear()
changes[0] = True
leave()
check("leaving with changes: the quiet sync", len(QuietOp.running) == 1 and autosync._state.running, QuietOp.running)
back_after(30)
QTest.qWait(250)
check("back a moment later: nothing asked yet (the quiet sync runs)", calls == [], calls)
QuietOp.running[0].end(Out(remote=True))
QTest.qWait(250)
check("... it ends with the other devices' changes: Anki's sync now (at the next return before)",
      calls == ["anki"], calls)
calls.clear()
leave()
back_after(30)
QuietOp.running[0].end(Out())
QTest.qWait(250)
check("... with nothing from the others: no sync", calls == [], calls)
leave()
back_after(30)
QuietOp.running[0].end(RuntimeError("network"))
QTest.qWait(250)
check("... failed: the sync now", calls == ["anki"], calls)
calls.clear()
leave()
QuietOp.running[0].end(Out(remote=True))  # (ended while away: at the return, as before)
QTest.qWait(250)
check("ended while still away: nothing until the return", calls == [] and autosync._state.attention, calls)
back_after(30)
QTest.qWait(250)
check("... then the sync", calls == ["anki"], calls)
changes[0] = False

# the 10-minute refresh held while away, and a sync when back that waits
real_front, battery.in_front = battery.in_front, lambda: True
real_catch = battery.CATCH_UP_MS
battery.CATCH_UP_MS = 150
calls.clear()
busy[0] = True
leave()
back_after(600)
battery._refreshes.held = 3
battery._catch_up()
QTest.qWait(450)
check("back, the sync waiting for a busy Anki: the held refresh waits for it", refreshes == [] and calls == [],
      (refreshes, calls))
busy[0] = False
QTest.qWait(400)
check("... the sync draws the deck list: 1 draw on return, not 2", calls == ["anki"] and refreshes == [],
      (calls, refreshes))
calls.clear()
busy[0] = True
autosync.BUSY_TRIES = 2
leave()
back_after(600)
battery._refreshes.held = 1
battery._catch_up()
QTest.qWait(900)
check("Anki stays busy, the sync left for the next return: the held refresh then", refreshes == ["decks"]
      and calls == [], (refreshes, calls))
busy[0] = False
refreshes.clear()
autosync._state.attention = False
leave()
back_after(30)
battery._refreshes.held = 1
battery._catch_up()
QTest.qWait(450)
check("back soon, nothing to sync: the held refresh as before", refreshes == ["decks"] and calls == [],
      (refreshes, calls))

# the review: waits for its end, once
calls.clear()
autosync.BUSY_TRIES = real_tries
leave()
mw.state = "review"
back_after(600)
QTest.qWait(250)
check("back during a review: no sync yet", calls == [] and autosync._state.waiting, calls)
mw.state = "overview"
autosync._state_changed("overview", "review")
QTest.qWait(250)
check("... once it ends", calls == ["anki"] and not autosync._state.waiting, calls)

autosync._sync_now = real_sync_now
autosync.SETTLE_MS, autosync.BUSY_MS, autosync.BUSY_TRIES = real_settle, real_busy_ms, real_tries
autosync._hold = real_hold
aqt.operations.QueryOp = real_op
battery.in_front, battery.CATCH_UP_MS = real_front, real_catch
aqt.mw = real_mw

# ---- patch points named for patch_ipa, and the files clean -------------------------------------------------
sys.path.insert(0, os.path.join(HERE, ".."))
from tools.ipa import points  # noqa: E402

ours = [c for c in points.listed() if c[2] in ("congrats page in the iOS look", "pages after the congrats page",
                                                 "overview capsules: Anki's links", "one sync when back")]
missing = [c for c in ours if c[1] not in open(os.path.join(os.environ["KIOKU_APP"], c[0]), encoding="utf-8").read()]
check(f"patch_ipa checks the {len(ours)} places this relies on, all there", len(ours) == 5 and not missing, missing)
KIT = os.path.join(HERE, "..", "custom")
flakes = subprocess.run([sys.executable, "-m", "pyflakes"] + [os.path.join(KIT, f) for f in (
    "pagelook.py", "deckcounts.py", "history.py", "autosync.py", "battery.py")],
    capture_output=True, text=True)
check("the area's files clean under pyflakes", flakes.returncode == 0 or "No module named pyflakes" in flakes.stderr,
      flakes.stdout + flakes.stderr)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("failed:", FAILS)
sys.exit(1 if FAILS else 0)
