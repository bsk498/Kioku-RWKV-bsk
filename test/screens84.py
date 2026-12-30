"""Whole screens as the phone shows them: the top bar, the page and the answer bar, each made by
Anki's own stdHtml with the kit's hooks and Kioku's phone CSS, put together in one phone-sized
page (an iframe a web view, as on the phone) that can be looked at, scrolled and tapped.

    python3 screens84.py OUT [light|dark|slate|classic|theme …] [WxH] [setting=value ...]
        → OUT/<screen>-<tag>.png for decks, decks-scrolled, overview, question, answer

`Screens` is used by t84.py too. Needs KIOKU_APP and KIOKU_REAL.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import pages45  # noqa: E402
import rtaddon  # noqa: E402
import ui39  # noqa: E402

W, H = 462, 1002  # CSS px: 393 x 852 pt at 85 %
TOP_H = [36]  # the top bar's height, measured once a page is up
SAFE_TOP, SAFE_BOTTOM = 69, 40  # 59 points and 34
FONT = "Inter"

QUESTION = """<style>.card { font-family: -apple-system, Inter, sans-serif; font-size: 21px; text-align: center; padding: 18px; }
.cloze { font-weight: 700; color: #0a6ad6; } .extra { text-align: left; font-size: 18px; line-height: 1.45; }</style>
<div class="q">A 64-year-old man with <b>nephrotic syndrome</b> has flank pain and hematuria. The most likely cause is
<span class="cloze">[...]</span>.</div>"""
ANSWER = QUESTION.replace("[...]", "renal vein thrombosis") + """<hr id="answer"><div class="extra">Loss of antithrombin III in the
urine makes blood clot more easily. Membranous nephropathy carries the highest risk.<br><br><b>Next step:</b> CT angiography,
then heparin.</div>"""


def bar_capture(cls):
    """A bar's web view without Qt behind it: its stdHtml kept as text."""

    class Bar(cls):
        title = "bar"
        html = ""
        _domDone = True

        def __init__(self) -> None:  # noqa: D107 (no Qt widget)
            pass

        bundledCSS = pages45.Capture.bundledCSS
        bundledScript = pages45.Capture.bundledScript
        standard_css = pages45.Capture.standard_css

        def setHtml(self, html, context=None):  # noqa: ANN001, N802
            self.html = html

        def page(self):
            raise RuntimeError("no page")

        def eval(self, *_a, **_k):  # noqa: ANN002, ANN003
            pass

        def set_bridge_command(self, *_a):  # noqa: ANN002
            pass

        def adjustHeightToFit(self):  # noqa: N802
            pass

        def setFixedHeight(self, _h):  # noqa: ANN001, N802
            pass

    return Bar()


class Screens:
    def __init__(self, night: bool = False, settings: dict | None = None) -> None:
        self.env = ui39.Env(night=night, settings=settings or {})
        self.night = night
        mw = self.env.mw
        mw.state = "deckBrowser"

    def _phone(self, html: str) -> str:
        from kioku import webscripts

        return _notch(pages45._inline_images(webscripts.with_viewport(html)))

    def top(self, state: str = "deckBrowser", usage: str = "CPU 4%") -> str:
        from aqt.toolbar import Toolbar, TopWebView

        from kioku.custom.core import assets
        from kioku.custom.usage import readout

        mw = self.env.mw
        mw.state = state
        mw.media_syncer = type("M", (), {"is_syncing": lambda s: False})()
        mw.rwkv_dashboard = type("R", (), {"update_toolbar": lambda s: None, "open": lambda s: None})()
        web = bar_capture(TopWebView)
        mw.baseHTML = lambda: ""
        bar = Toolbar.__new__(Toolbar)
        bar.mw, bar.web, bar.link_handlers = mw, web, {"study": None}
        mw.toolbar = bar
        bar.draw()
        html = web.html
        if usage and "kc-usage" not in html:
            link = (f"<style>{assets.load('usage/readout.css')}</style><a id=kc-usage href=# role=button onclick=\"return false\">"
                    f"{readout.bar_html(usage)}</a>")
            html = html.replace("</body>", f"<script>document.querySelector('.right-tray').insertAdjacentHTML('beforeend',"
                                f"{json.dumps('<div class=tray-item>' + link + '</div>')});</script></body>", 1)
        return self._phone(html)

    def decks(self) -> str:
        self.env.mw.state = "deckBrowser"
        return _notch(pages45.deck_list_page(self.env))

    def overview(self) -> str:
        self.env.mw.state = "overview"
        return _notch(pages45.overview_page(self.env))

    def card(self) -> str:
        from aqt.reviewer import Reviewer
        from aqt.webview import AnkiWebView

        self.env.mw.state = "review"
        self.env.mw.baseHTML = lambda: ""
        rev = Reviewer.__new__(Reviewer)
        rev.mw, rev.card, rev.state = self.env.mw, None, "question"
        web = pages45.Capture()
        AnkiWebView.stdHtml(web, '<div id="_mark" hidden></div><div id="_flag" hidden></div><div id="qa" dir="auto"></div>',
                            css=["css/reviewer.css"], js=["js/reviewer.js"], context=rev)
        return self._phone(web.html)

    def answer_bar(self) -> str:
        from aqt.toolbar import BottomWebView

        self.env.mw.state = "review"
        return _bar_html(self.env, BottomWebView.stdHtml)

    def canvas(self) -> str:
        """The strip behind the status bar and the bars' colour."""
        from kioku.custom.bars import barpages, barstyle

        if barstyle.coloured() and not barstyle.capsule():
            colour = barpages.colour()
        else:
            colour = "#2c2c2c" if self.night else "#f5f5f5"
        try:
            from kioku.custom.bars import tone

            return tone.blend(colour, self.night)
        except ImportError:
            return colour

    def frame(self, top: str, page: str, bottom: str | None = None, bottom_h: int = 0) -> str:
        """The phone: status bar, top bar, page, answer bar."""
        def view(name: str, html: str, height: int | None, y: int) -> str:
            data = base64.b64encode(html.encode()).decode()
            style = f"position:absolute;left:0;width:{W}px;top:{y}px;border:0;" + f"height:{height}px;"
            return f'<iframe name="{name}" style="{style}" data-html="{data}"></iframe>'

        dark_text = "#fff" if self._dark_bar() else "#000"
        th = TOP_H[0]
        page_h = H - SAFE_TOP - th - bottom_h
        parts = [view("top", top, th, SAFE_TOP), view("page", page, page_h, SAFE_TOP + th)]
        if bottom:
            parts.append(view("bottom", bottom, bottom_h, H - bottom_h))
        status = "" if W > H or W > 600 else (f'<div style="position:absolute;top:22px;left:0;width:100%;color:{dark_text};font:600 20px {FONT}">'
                  '<span style="position:absolute;left:62px">9:41</span>'
                  '<span style="position:absolute;right:46px;top:4px;display:flex;gap:7px;align-items:center">'
                  '<svg width="21" height="14" viewBox="0 0 21 14" fill="currentColor"><rect x="0" y="9" width="4" height="5" rx="1"/>'
                  '<rect x="5.5" y="6" width="4" height="8" rx="1"/><rect x="11" y="3" width="4" height="11" rx="1"/>'
                  '<rect x="16.5" y="0" width="4" height="14" rx="1"/></svg>'
                  '<svg width="32" height="15" viewBox="0 0 32 15"><rect x=".6" y=".6" width="27" height="13.8" rx="4.4" fill="none" '
                  'stroke="currentColor" opacity=".45"/><rect x="2.3" y="2.3" width="20" height="10.4" rx="2.8" fill="currentColor"/>'
                  '<path d="M29.4 5v5c1.2-.4 2-1.4 2-2.5s-.8-2.1-2-2.5z" fill="currentColor" opacity=".45"/></svg></span></div>'
                  '<div style="position:absolute;top:13px;left:50%;width:146px;height:43px;margin-left:-73px;border-radius:22px;background:#000"></div>')
        home = (f'<div style="position:absolute;bottom:9px;left:50%;width:164px;height:6px;margin-left:-82px;border-radius:3px;'
                f'background:{"#fff" if self._dark_bottom(bool(bottom)) else "#000"};pointer-events:none"></div>')
        load = """<script>
window.__sent = [];
document.querySelectorAll('iframe').forEach(function (f) {
  var html = new TextDecoder().decode(Uint8Array.from(atob(f.dataset.html), function (c) { return c.charCodeAt(0); }));
  var shim = '<script>window.__kiokuZoom = .85; window.pycmd = window.bridgeCommand = function (m, cb) {' +
             'parent.__sent.push([' + JSON.stringify(f.name) + ', m]); if (cb) { cb(null); } return false; };<' + '/script>';
  f.srcdoc = html.indexOf('<head>') >= 0 ? html.replace('<head>', '<head>' + shim) : shim + html;
});</script>"""
        return (f'<!doctype html><meta charset="utf-8"><body style="margin:0;width:{W}px;height:{H}px;position:relative;overflow:hidden;'
                f'background:{self.canvas()}">{"".join(parts)}{status}{home}{load}</body>')

    def _dark_bar(self) -> bool:
        from kioku.custom.bars import barstyle

        return self.night or (barstyle.coloured() and not barstyle.capsule())

    def _dark_bottom(self, bar: bool) -> bool:
        return self._dark_bar() if bar else self.night


def _notch(html: str) -> str:
    """The phone on its side: the notch's room at both ends, as Kioku pads its pages."""
    if W > H and H < 600:
        html = html.replace("<head>", "<head><style>:root{--kioku-safe-left:69px;--kioku-safe-right:69px}"
                            "html{padding-left:69px;padding-right:69px}</style>", 1)
    return html


def _bar_html(env, kit_std) -> str:  # noqa: ANN001
    """pages45.bottom_bar_page, through the bar's own stdHtml (Slate and the kit's bar head)."""
    import types

    from aqt.reviewer import Reviewer, ReviewerBottomBar
    from aqt.toolbar import BottomWebView
    from kioku import webscripts

    env.mw.baseHTML = lambda: ""
    env.mw.col.conf["timeLim"] = 0
    card = types.SimpleNamespace(time_taken=lambda: 0, time_limit=lambda: 60000, should_show_timer=lambda: True)
    rev = Reviewer.__new__(Reviewer)
    rev.mw, rev.card, rev.state = env.mw, card, "question"
    web = bar_capture(BottomWebView)
    kit_std(web, rev._bottomHTML(), css=["css/toolbar-bottom.css", "css/reviewer-bottom.css"],
            js=["js/vendor/jquery.min.js", "js/reviewer-bottom.js"], context=ReviewerBottomBar(rev))
    return _notch(webscripts.with_viewport(web.html))


async def open_frame(browser, html: str, scale: float = 2):  # noqa: ANN001
    ctx = await browser.new_context(viewport={"width": W, "height": H}, screen={"width": 393, "height": 852},
                                    device_scale_factor=scale, has_touch=True)
    page = await ctx.new_page()
    page.on("pageerror", lambda e: print("PAGE ERROR", e))
    page.on("console", lambda m: print("console", m.type, m.text) if m.type == "error" else None)
    await page.set_content(html)
    await page.wait_for_timeout(450)
    await settle(page)
    return ctx, page


async def settle(page) -> None:  # noqa: ANN001
    """What Python does once the pages are up: the page's colour to the bars and the strip behind
    the status bar (pagecolour.py), and each bar as tall as its page."""
    from kioku.custom.bars import barstyle

    f, t = frame_of(page, "page"), frame_of(page, "top")
    colour = await f.evaluate("(function(){var e=document.querySelector('.card')||document.body,c=getComputedStyle(e).backgroundColor;"
                              "if(c==='rgba(0, 0, 0, 0)'){c=getComputedStyle(document.documentElement).backgroundColor}return c})()")
    if colour.startswith("rgb(") and barstyle.capsule():
        for name in ("top", "bottom"):
            for g in page.frames:
                if g.name == name:
                    await g.evaluate("c => document.documentElement.style.setProperty('--kc-corner-page', c)", colour)
        if barstyle.capsule():
            await page.evaluate("c => { document.body.style.background = c; }", colour)
    if any(f.name == "bottom" for f in page.frames):  # (topcounts.update: the due counts placed in the top bar)
        from kioku.custom.review import barlayout, topcounts

        if barlayout.where("counts", W >= barlayout.WIDE) == "top":
            await t.evaluate(topcounts.put(topcounts.counts_html(pages45.QUESTION)))
            await page.wait_for_timeout(120)
    TOP_H[0] = await t.evaluate("document.documentElement.offsetHeight")
    await page.evaluate("""([th, top, all]) => { const t = document.querySelector('iframe[name=top]'), g = document.querySelector('iframe[name=page]'),
        b = document.querySelector('iframe[name=bottom]'); t.style.height = th + 'px'; g.style.top = (top + th) + 'px';
        g.style.height = (all - top - th - (b ? b.offsetHeight : 0)) + 'px'; }""", [TOP_H[0], SAFE_TOP, H])
    if FLOAT and barstyle.capsule() and not any(f.name == "bottom" for f in page.frames):
        await behind(page)


FLOAT = [1]  # (emptied: the pages end at the bars, as where floating.py can't)


# what clockfade.py lays over the page as a view of iOS's
CLOCK_CSS = """html::before { content: ""; position: fixed; z-index: 78; inset: 0 0 auto 0; height: %spx; pointer-events: none; --e: var(--kc-edge, var(--canvas));
  background: linear-gradient(var(--e) 35%%, color-mix(in srgb, var(--e) 70%%, transparent) 65%%, transparent); }"""


async def behind(page) -> None:  # noqa: ANN001
    """floating.py: the page behind the bars. Chromium has no obscured insets: the page is as tall as
    the phone, its content and its fixed parts moved into the room between the bars."""
    from kioku.custom.bars import floating
    from kioku.custom.core import assets

    home = False  # (True: the decks upright end at the top bar, as where bartap.py isn't watching)
    top, below = await page.evaluate("""(all) => { const g = document.querySelector('iframe[name=page]'), r = g.getBoundingClientRect();
        for (const f of document.querySelectorAll('iframe')) { f.style.zIndex = f === g ? 0 : 1; f.setAttribute('allowtransparency', 'true'); }
        for (const e of document.body.children) { if (e.tagName === 'DIV') { e.style.zIndex = 2; } }
        const got = [up ? 0 : r.top, all - r.bottom];
        g.style.top = (r.top - got[0]) + 'px'; g.style.height = (all - r.top + got[0]) + 'px'; return got; }""".replace("up ?", "true ?" if home else "false ?"), H)
    for f in page.frames:
        if f.name == "bottom" or (f.name == "top" and not home):
            await f.evaluate("() => { document.documentElement.classList.add('kc-float'); "
                             "document.documentElement.style.colorScheme = 'light'; }")  # (a frame of another scheme isn't see-through)
    f = frame_of(page, "page")
    await f.evaluate("t => { const s = document.createElement('style'); s.textContent = t; document.head.append(s); }",
                     assets.load("bars/floating.css") + "html.kc-float { padding-top: %spx !important; padding-bottom: %spx !important; --kc-out-t: 0px; --kc-out-b: 0px; }" % (top, below)
                     + (CLOCK_CSS % SAFE_TOP if SAFE_TOP > 10 and not home else ""))
    await f.evaluate("""([top, below, home]) => { const r = document.documentElement; r.classList.add('kc-float');
        r.classList.toggle('kc-home', home);
        const s = document.createElement('style');
        s.textContent = `#kc-tools, #kc-undo, #kc-tabs, .rt-bar.rt-fixed[class*="rt-r-bottom"], html[data-kc-join] .rt-bar.rt-fixed { translate: 0 ${-below}px; } .rt-bar.rt-fixed[class*="rt-r-top"], #kc-peek { translate: 0 ${top}px; }`;
        document.head.append(s); }""", [top, below, home])


def frame_of(page, name: str):  # noqa: ANN001
    return next(f for f in page.frames if f.name == name)


async def shoot(s: Screens, out: str, tag: str, only: set | None = None, scale: float = 2) -> None:
    from playwright.async_api import async_playwright

    def want(name: str) -> bool:
        return not only or name in only

    async with async_playwright() as p:
        browser = await paths.launch(p)

        async def run(name: str, html: str, act=None) -> None:  # noqa: ANN001
            ctx, page = await open_frame(browser, html, scale)
            if act:
                await act(page)
            await page.screenshot(path=os.path.join(out, f"{name}-{tag}.png"))
            await ctx.close()

        async def scrolled(page) -> None:  # noqa: ANN001
            f = frame_of(page, "page")
            await f.evaluate("document.body.style.minHeight = '1500px'")  # (a longer list than the sample)
            for y in (40, 90, 150):
                await f.evaluate(f"window.scrollTo(0, {y})")
                await page.wait_for_timeout(60)
            await _relay_title(s, page)
            await page.wait_for_timeout(500)

        if want("decks"):
            await run("decks", s.frame(s.top("deckBrowser"), s.decks()))
        if want("decks-scrolled"):
            await run("decks-scrolled", s.frame(s.top("deckBrowser"), s.decks()), scrolled)
        if want("overview"):
            page_html = s.overview()
            await run("overview", s.frame(s.top("overview"), page_html))
        for name in ("question", "answer", "answer-scrolled"):
            if not want(name):
                continue
            side, long = name.partition("-")[0], name.endswith("scrolled")
            page_html, bar = s.card(), s.answer_bar()

            async def show(page, side=side, long=long) -> None:  # noqa: ANN001
                f, b = frame_of(page, "page"), frame_of(page, "bottom")
                cls = "card card1 mobile" + (" nightMode night_mode" if s.night else "")
                await f.evaluate(f"_showQuestion({json.dumps(QUESTION)}, {json.dumps(ANSWER)}, {json.dumps(cls)}, 'question:1:1')")
                await b.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
                await page.wait_for_timeout(250)
                if side == "answer":
                    await f.evaluate(f"_showAnswer({json.dumps(ANSWER)}, null, 'answer:1:1')")
                    await b.evaluate(f"showAnswer({json.dumps(pages45.answer_buttons())})")
                h = await b.evaluate("document.documentElement.offsetHeight")
                await page.evaluate(f"""(h) => {{ const b = document.querySelector('iframe[name=bottom]'), g = document.querySelector('iframe[name=page]');
                    b.style.height = h + 'px'; b.style.top = ({H} - h) + 'px'; g.style.height = ({H - SAFE_TOP - TOP_H[0]} - h) + 'px'; }}""", h)
                await page.wait_for_timeout(300)
                await settle(page)
                if RT:
                    await remaining_time(f)
                from kioku.custom.bars import barstyle

                if FLOAT and barstyle.capsule():
                    await behind(page)
                if long:  # a card that runs on, scrolled into the middle
                    await f.evaluate("document.querySelector('.extra').innerHTML += "
                                     "('<br><br>' + document.querySelector('.extra').innerHTML).repeat(8); window.scrollTo(0, 420)")
                await page.wait_for_timeout(150)

            await run(name, s.frame(s.top("review"), page_html, bar, 120), show)
        await browser.close()


RT: dict = {}  # the Remaining Time box on the card: its settings ("rt=region:height:x")


async def remaining_time(f) -> None:  # noqa: ANN001
    from kioku.custom.core import assets
    from kioku.custom.rwkv import rtbox

    web = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "addons", "rt_rwkv")
    text = {n: open(os.path.join(web, n), encoding="utf-8").read() for n in ("web/bar.css", "config.json")}
    conf = {**json.loads(text["config.json"]), **RT}
    await f.evaluate("([a, b]) => { for (const t of [a, b]) { const s = document.createElement('style'); s.textContent = t; document.head.append(s); } }",
                     [text["web/bar.css"], rtbox.css()])
    await f.evaluate(rtaddon.bar_js(web))
    await f.evaluate("(conf) => { const now = Date.now() / 1000; rtBar.update({now: now, start: now - 1100, remaining: 2520, card_seconds: 9,"
                     " done: 96, counts: [12, 3, 148], card_shown_at: now - 4, segments: [[10, 'rev', 3]], pace: 9.4, retention: .91, pred: .88}, conf); }", conf)
    # the kit's part (rtbox.py): which end of the answer bar's capsule the box joins, told to the bar's page
    await f.evaluate(assets.load("rwkv/rtbox.js") + rtbox._may_js())
    await f.page.wait_for_timeout(200)
    if any(g.name == "bottom" for g in f.page.frames):
        join = await f.evaluate("document.documentElement.getAttribute('data-kc-join') || ''")
        b = frame_of(f.page, "bottom")
        await b.evaluate("t => { if (!document.getElementById('kc-join-style')) { const s = document.createElement('style'); s.id = 'kc-join-style';"
                         " s.textContent = t; document.head.append(s); } }", assets.load("rwkv/rtbox-answerbar.css"))
        await b.evaluate(rtbox._bar_js(join))
        h = await b.evaluate("document.documentElement.offsetHeight")
        await f.page.evaluate("""([h, all]) => { const b = document.querySelector('iframe[name=bottom]'), g = document.querySelector('iframe[name=page]');
            b.style.height = h + 'px'; b.style.top = (all - h) + 'px'; g.style.height = (all - h - parseFloat(g.style.top)) + 'px'; }""", [h, H])
        await f.page.wait_for_timeout(150)


async def _relay_title(s: Screens, page) -> None:  # noqa: ANN001
    """What Python does with the page's kcnb:title message, for the top bar beside it."""
    sent = await page.evaluate("window.__sent")
    title = [m for f, m in sent if str(m).startswith("kcnb:title:")]
    if title:
        from kioku.custom.bars import tabbar

        tabbar._s.gone = title[-1].endswith("1")
        now = ", ".join(json.dumps(v) for v in tabbar._now())
        await frame_of(page, "top").evaluate(f"window.kcBar && kcBar({now})")


THEMES = {"light": (False, {}), "dark": (True, {}), "slate": (False, {"bar_tint": "slate"}),
          "classic": (False, {"bar_style": "classic", "bar_tint": "slate"}), "classic-dark": (True, {"bar_style": "classic", "bar_tint": "theme"}),
          "theme": (False, {"bar_tint": "theme"}), "theme-dark": (True, {"bar_tint": "theme"})}


def parse(args: list[str]) -> dict:
    out = {}
    for a in args:
        k, v = a.split("=", 1)
        out[k] = json.loads(v) if v in ("true", "false") or v.lstrip("-").isdigit() else v
    return out


if __name__ == "__main__":
    out = sys.argv[1]
    theme = sys.argv[2] if len(sys.argv) > 2 else "slate"
    extra = parse([a for a in sys.argv[3:] if "=" in a])
    if "rt" in extra:
        place = str(extra.pop("rt")).split(":")
        v, x = [int(n) for n in (place[1:] + ["50", "50"])[:2]]
        RT.update(bar_region=place[0], bar_region_landscape=place[0], column_vertical=v, column_vertical_landscape=v,
                  bar_x=x, bar_x_landscape=x)
        if "fields" in extra:
            RT["bar_fields"] = str(extra.pop("fields")).split(",")
    only = {a for a in sys.argv[3:] if "=" not in a}
    size = next((a for a in only if a[0].isdigit()), "")
    if size:
        only.discard(size)
        W, H = (int(x) for x in size.split("x"))
        SAFE_TOP = 0 if H < 600 else 40
    os.makedirs(out, exist_ok=True)
    night, base = THEMES[theme]
    s = Screens(night, {**base, **extra})
    asyncio.run(shoot(s, out, theme + ("-" + size if size else "") + "".join(f"-{k}{v}" for k, v in extra.items()), only))
