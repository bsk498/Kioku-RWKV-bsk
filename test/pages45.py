"""The review screen's bottom bar (and other Anki pages) as the phone draws
them: Anki's page put together by its own stdHtml with the kit's hooks, Kioku's
phone CSS added the way Kioku adds it, drawn in WebKit at the phone's width.

    python3 pages45.py OUT [light|dark] [setting=value ...]
        → OUT/bar-q-<tag>.png, OUT/bar-a-<tag>.png (question and answer side)

Used by t45.py for the answer buttons' edge setting. Needs KIOKU_APP.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import ui39  # noqa: E402

WEB = os.path.join(os.environ["KIOKU_APP"], "app_packages", "_aqt", "data", "web")
W = ui39.W  # 462 CSS px: 393 pt at Kioku's 85 %

QUESTION = ("<table cellpadding=0><tr><td class=stat2 align=center>"
            "<button title=\"Shortcut key: Space\" id=\"ansbut\" onclick='pycmd(\"ans\");'>Show Answer"
            "<span class=stattxt>\n<span class=new-count>12</span> +\n<span class=learn-count>3</span> +\n"
            "<span class=review-count><u>148</u></span><span class=review-limit title=\"\"></span>\n"
            "</span></button></td></tr></table>")


def answer_buttons() -> str:
    tds = []
    for i, (label, due) in enumerate((("Again", "10m"), ("Hard", "1d"), ("Good", "4d"), ("Easy", "9d")), 1):
        extra = 'id="defease" ' if i == 3 else ""
        tds.append(f"<td align=center><button {extra}title=\"Shortcut key: {i}\" data-ease=\"{i}\" "
                   f"onclick='pycmd(\"ease{i}\");'>{label}<span class=\"nobold\">{due}</span></button></td>")
    return "<center><table cellpadding=0 cellspacing=0><tr>" + "".join(tds) + "</tr></table>"


class Capture:
    """Enough of AnkiWebView for its stdHtml: files inlined, the page kept."""

    title = "review"

    def __init__(self) -> None:
        self.html = ""

    def bundledCSS(self, fname: str) -> str:
        path = os.path.join(WEB, fname)
        return f"<style>{open(path, encoding='utf-8').read()}</style>" if os.path.exists(path) else ""

    def bundledScript(self, fname: str) -> str:
        path = os.path.join(WEB, fname)
        return f"<script>{open(path, encoding='utf-8').read()}</script>" if os.path.exists(path) else ""

    def standard_css(self) -> str:
        return 'body { font-family: -apple-system, "SF Pro Text", system-ui, sans-serif; }'

    def setHtml(self, html: str, context=None) -> None:  # noqa: ANN001
        self.html = html

    def stdHtml(self, *args, **kwargs) -> None:  # noqa: ANN002, ANN003
        from aqt.webview import AnkiWebView

        AnkiWebView.stdHtml(self, *args, **kwargs)

    def __getattr__(self, name):  # noqa: ANN001
        return lambda *a, **k: None


def bottom_bar_page(env: ui39.Env) -> str:
    from aqt.reviewer import Reviewer, ReviewerBottomBar
    from aqt.webview import AnkiWebView
    from kioku import webscripts

    env.mw.baseHTML = lambda: ""
    env.mw.col.conf["timeLim"] = 0
    card = types.SimpleNamespace(time_taken=lambda: 0, time_limit=lambda: 60000, should_show_timer=lambda: True)
    rev = Reviewer.__new__(Reviewer)
    rev.mw, rev.card, rev.state = env.mw, card, "question"
    web = Capture()
    AnkiWebView.stdHtml(web, rev._bottomHTML(), css=["css/toolbar-bottom.css", "css/reviewer-bottom.css"],
                        js=["js/vendor/jquery.min.js", "js/reviewer-bottom.js"], context=ReviewerBottomBar(rev))
    return webscripts.with_viewport(web.html)


DECKS = ["Animal Biology Lectures", "Animal Biology Lectures::Cardiology",
         "Animal Biology Lectures::Comparative & Evolutionary Anatomy", "Animal Biology Lectures::Nephrology",
         "Worked Examples", "Skills::Map Cases", "Skills::Harder Questions", "Pharmacology"]
COUNTS = {"Cardiology": (12, 3, 148), "Comparative & Evolutionary Anatomy": (20, 1, 37), "Worked Examples": (0, 0, 5),
          "Map Cases": (0, 0, 0), "Harder Questions": (4, 2, 61), "Pharmacology": (0, 0, 0)}


def _inline_images(html: str) -> str:
    import base64

    for name in ("gears.svg",):
        path = os.path.join(WEB, "imgs", name)
        if os.path.exists(path):
            data = base64.b64encode(open(path, "rb").read()).decode()
            html = html.replace(f"/_anki/imgs/{name}", f"data:image/svg+xml;base64,{data}")
    return html


def deck_list_page(env: ui39.Env, current: str = "Animal Biology Lectures::Cardiology") -> str:
    """Anki's deck list (the fork's DeckBrowser) with a few decks, sample counts and the current deck."""
    from aqt.deckbrowser import DeckBrowser, RenderData
    from kioku import webscripts

    col = env.mw.col
    ids = {name: col.decks.id(name) for name in DECKS}
    col.decks.set_current(ids[current])
    env.mw.baseHTML = lambda: ""
    db = DeckBrowser.__new__(DeckBrowser)
    db.mw = env.mw
    db.web = Capture()
    db._rwkv_pending_deck_ids, db._rwkv_unavailable_deck_ids, db._rwkv_count_generation = set(), set(), 0
    db._drawButtons = lambda: None
    db._scrollToOffset = lambda offset: None
    tree = col.sched.deck_due_tree()

    def fill(node) -> tuple[int, int, int]:  # noqa: ANN001
        total = list(COUNTS.get(node.name, (0, 0, 0)))
        node.collapsed = False
        for child in node.children:
            got = fill(child)
            total = [a + b for a, b in zip(total, got)]
        node.new_count, node.learn_count, node.review_count = total
        return tuple(total)

    fill(tree)
    db._render_data = RenderData(tree=tree, current_deck_id=ids[current],
                                 studied_today="Studied 148 cards in 31 minutes today (12.6s/card)",
                                 sched_upgrade_required=False, rwkv_count_scope_ids=())
    db._DeckBrowser__renderPage(None)
    return _inline_images(webscripts.with_viewport(db.web.html))


def overview_page(env: ui39.Env, deck: str = "Animal Biology Lectures::Cardiology",
                  counts: tuple = (12, 3, 148), told: bool = False) -> str:
    """Anki's overview for a deck (the fork's markup, built here without the scheduler). told: with what Anki's hook
    puts under it, as on the phone (the heat map, what an add-on has to say)."""
    from aqt import gui_hooks
    from aqt.overview import Overview, OverviewContent
    from aqt.webview import AnkiWebView
    from kioku import webscripts

    env.mw.baseHTML = lambda: ""
    rows = "".join(f"""
<tr>
    <td>{title}:</td>
    <td>
        <b>
            <span class={klass}>{n}</span>
            <span class=bury-count title="Counts differ"></span>
        </b>
    </td>
</tr>
""" for title, klass, n in (("New", "new-count", counts[0]), ("Learning", "learn-count", counts[1]),
                            ("To Review", "review-count", counts[2])))
    table = (f"\n<table width=400 cellpadding=5>\n<tr><td align=center valign=top>\n<table cellspacing=5>\n{rows}\n"
             "</table>\n</td><td align=center>\n<button id=\"study\" class=\"but\" "
             "onclick=\"pycmd('study');return false;\" title=\"Shortcut key: S\" autofocus>Study Now</button>"
             "</td></tr></table>")
    ov = Overview.__new__(Overview)
    ov.mw = env.mw
    web = Capture()
    content = OverviewContent(deck=deck, deck_id=env.mw.col.decks.get_current_id(), shareLink="", desc="<p>", table=table)
    if told:
        gui_hooks.overview_will_render_content(ov, content)
    body = Overview._body % content.__dict__
    AnkiWebView.stdHtml(web, body, css=["css/overview.css"], js=["js/vendor/jquery.min.js"], context=ov)
    return webscripts.with_viewport(web.html)


async def snap(html: str, path: str, height: int = 760) -> list:
    """The page at the phone's width; returns what the layout check found."""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": height}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.add_init_script("window.pycmd = function () {}; window.bridgeCommand = window.pycmd;")
        await page.set_content(html)
        await page.wait_for_timeout(250)
        await page.screenshot(path=path)
        found = await page.evaluate(open(DOM_AUDIT).read())
        await browser.close()
    return found


DOM_AUDIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dom_audit.js")


async def draw(html: str, out: str, tag: str, night: bool, height: int = 140) -> dict:
    from playwright.async_api import async_playwright

    found = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": height}, device_scale_factor=2.55)
        page = await ctx.new_page()
        await page.add_init_script("window.pycmd = function () {}; window.bridgeCommand = window.pycmd;")
        await page.set_content(html)
        await page.wait_for_timeout(150)
        await page.evaluate(f"showQuestion({json.dumps(QUESTION)}, 0)")
        await page.wait_for_timeout(150)
        await page.screenshot(path=os.path.join(out, f"bar-q-{tag}.png"))
        found["q"] = await page.evaluate(BOXES)
        await page.evaluate(f"showAnswer({json.dumps(answer_buttons())})")
        await page.wait_for_timeout(150)
        await page.screenshot(path=os.path.join(out, f"bar-a-{tag}.png"))
        found["a"] = await page.evaluate(BOXES)
        await browser.close()
    return found


BOXES = """() => [...document.querySelectorAll('#middle button')].filter(b => b.offsetWidth).map(b => {
  const r = b.getBoundingClientRect(), s = getComputedStyle(b);
  return {id: b.id || b.dataset.ease, left: r.left, right: r.right, top: r.top, h: r.height,
          tl: s.borderTopLeftRadius, tr: s.borderTopRightRadius, w: innerWidth}; })"""


def render(out: str, night: bool, settings: dict | None = None, pages: tuple = ("bar", "decks", "overview")) -> dict:
    env = ui39.Env(night=night, settings=settings or {})
    os.makedirs(out, exist_ok=True)
    tag = ("dark" if night else "light") + "".join(f"-{k}{v}" for k, v in (settings or {}).items())
    found = {}
    if "bar" in pages:
        found["bar"] = asyncio.run(draw(bottom_bar_page(env), out, tag, night))
    if "decks" in pages:
        found["decks"] = asyncio.run(snap(deck_list_page(env), os.path.join(out, f"decks-{tag}.png")))
    if "overview" in pages:
        found["overview"] = asyncio.run(snap(overview_page(env), os.path.join(out, f"overview-{tag}.png")))
    return found


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/pages45"
    night = len(sys.argv) > 2 and sys.argv[2] == "dark"
    extra = dict(a.split("=", 1) for a in sys.argv[3:])
    extra = {k: json.loads(v) if v in ("true", "false") or v.lstrip("-").isdigit() else v for k, v in extra.items()}
    print(json.dumps(render(out, night, extra), indent=1))
