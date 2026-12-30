"""-69, the top bar and its status: the bar as the phone builds it (Anki's
toolbar.css, Kioku's PHONE_CSS, the kit's CSS and fit script, Slate), at
The phone's 85 % interface size, in portrait and landscape, light, dark and
Slate, with the usage readout on and off, in English and German, and with
an icon add-on's links. Taps are tried with elementFromPoint, as WebKit hit
tests a finger's point:

- portrait counts as portrait at 85 % (RWKV and the readout beside ☰);
  landscape puts RWKV in the right tray and centres the links;
- every link owns the taps on its own text or icon, and the room between
  two links is shared at its middle, with no dead gap (squeezed or not);
- ☰, RWKV and the readout own their whole box; RWKV's target spans the bar;
- no box drawn behind ☰ or RWKV, pressed or not;
- the readout's "CPU" word keeps its space, and its width doesn't change
  with the number of digits (the links stay put);
- the fit script settles (no ResizeObserver loop), and a readout change is
  fitted before the frame is drawn; drawn together, the links keep their
  text off the pill's ends and use the room there is;
- ☰, RWKV, the readout, the links and the time share the bar's midline; in
  landscape the readout stands further from ☰ (portrait as it was), and a
  tap between two of them goes to the nearer;
- the readout's drop-down (in a Qt process of its own): no line stacked at
  the CPU graph's left edge, battery use per hour from the minute readings;
- the bar keeps its height; pagescale's height question never collapses it;
- the landscape time and battery come back after a rotation within the
  same minute (batteryicon); thread sampling only while a page watches
  (monitor).

Needs KIOKU_APP; Playwright (WebKit, else Chromium).

    python3 t69_topbar.py [OUTDIR]
"""
import asyncio
import os
import sys
import types

import paths


def qt_checks():
    """The readout's drop-down and Live Usage's graphs (usagepage.Chart), with the real Qt and
    Anki (ui39): run in a process of its own (python3 t69_topbar.py --qt), as the page checks
    use stand-ins for both."""
    import time

    sys.argv = [sys.argv[0]]
    import ui39

    env = ui39.Env(night=False)
    import aqt
    from aqt.qt import QColor, QImage, QPainter, QRectF
    from kioku.custom.ui import graph
    from kioku.custom.usage import charts as ui_charts, choices, figures, monitor as mon, readings, readout, usagepop

    fails, n = [], [0]

    def check(name, ok, detail=""):
        n[0] += 1
        print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
        if not ok:
            fails.append(name)

    S = readings.Sample
    now = time.time()
    # the readout on: 90 samples 5 s apart (7.5 minutes) in the 3-minute graph
    five = [(now - (90 - i) * 5 + 2.5, 40.0 if i % 9 == 4 else 4.0) for i in range(90)]
    chart = ui_charts.Chart("CPU, last 3 minutes", "#0088ff", lambda: five, figures.pct, 50, 180)
    chart.resize(300, graph.CHART_H + 34)
    area = QRectF(16, 32, 268, graph.CHART_H - 6)  # (the page's inset)
    runs = chart.segments(five, area, 50, now)
    xs = [pt.x() for run in runs for pt in run]
    check("CPU graph: only its 3 minutes drawn, nothing stacked at the left edge (it was a line "
          "at the back of the graph)",
          len(runs) == 1 and sum(1 for x in xs if x <= area.left() + 0.5) == 1 and xs[0] < area.left()
          and all(x > area.left() for x in xs[1:]), (len(runs), xs[:4]))
    img = QImage(chart.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor("#ffffff"))
    painter = QPainter(img)
    chart.render(painter)
    painter.end()
    blue = [y for y in range(int(area.top()), int(area.bottom()))
            if (lambda c: c.blue() > 200 and c.red() < 120)(img.pixelColor(int(area.left()), y))]
    check("CPU graph: no upright line at its left edge, as drawn", len(blue) <= 6, len(blue))
    paused = [(now - 170 + i * 2, 5.0) for i in range(20)] + [(now - 60 + i * 2, 5.0) for i in range(30)]
    check("a pause in the readings breaks the line (not bridged)", len(chart.segments(paused, area, 50, now)) == 2)

    # battery use per hour from the minute readings: 10 %/h, in 1 % steps
    m = mon.Monitor()
    m.schedule = lambda: None
    for i in range(121):
        m.minutes.append(S(now - (120 - i) * 60, 3.0, 300.0, round(0.9 - int(i / 6) / 100, 2), False, False, 0))
    series = m.drain_series()
    early = [v for t, v in series if t < now - 120 * 60 + 14 * 60]
    late = [v for t, v in series if t > now - 60 * 60]
    check("battery use: none for the first quarter hour on battery", early and all(v is None for v in early), early[:3])
    check("battery use: 10 %/h read as 10 ± 2 through the hours (no 1 % jumps)",
          late and all(v is not None and 8 <= v <= 12 for v in late), [round(v or -1, 1) for v in late][::10])
    for s_ in list(m.minutes)[60:70]:
        s_.charging = True
    gap = [v for t, v in m.drain_series()[60:85]]
    check("battery use: none while charging, nor for a quarter hour after", all(v is None for v in gap[:24]), gap)
    plain = mon.Monitor()
    plain.minutes.append(S(now, 3.0, 300.0, None, False, False, 0))
    check("battery use: nothing without battery readings", plain.drain_series() == [])

    # the drop-down
    aqt.mw = env.mw
    real = usagepop.monitor
    usagepop.monitor = m
    try:
        m.fast.append(S(now - 4, 7.0, 300.0, 0.7, False, False, 0))
        m.fast.append(S(now - 2, 9.0, 300.0, 0.7, False, False, 0))
        menu = usagepop.DropDown(env.mw)
    finally:
        usagepop.monitor = real
    charts = menu.findChildren(ui_charts.Chart)
    check("drop-down: CPU, then battery use per hour", [c.title for c in charts] ==
          ["CPU, 3 min", "Battery Use, 2 h"], [c.title for c in charts])
    values = [v for _t, v in charts[0].read() if v is not None]
    shown = charts[0].now(values)
    check("drop-down: the CPU figure is the readout's (last 10 s)", shown == "8%", shown)
    drain = m.drain_per_hour()
    check("drop-down: the battery figure is the readout's (since unplugged)",
          charts[1].now([1.0]) == figures.rate(drain), (charts[1].now([1.0]), drain))
    m.minutes.clear()
    check("drop-down: says so while there isn't enough to draw",
          charts[1].empty().startswith("After 15 min"), charts[1].empty())
    menu.deleteLater()
    check("scale: the top line's own round value above the highest reading",
          ui_charts.scale_top(50, [65]) == 80 and ui_charts.scale_top(50, [5]) == 50
          and ui_charts.scale_top(100, [80]) == 100 and ui_charts.scale_top(10, [12]) == 15, None)
    env.settle()
    print(f"{n[0] - len(fails)}/{n[0]}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__" and sys.argv[1:2] == ["--qt"]:
    qt_checks()

paths.fakes()
WEB = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web")
import aqt  # noqa: E402
from kioku import webscripts  # noqa: E402
import kioku.custom as custom  # noqa: E402
from kioku.custom.core import assets, pagescale  # noqa: E402
from kioku.custom.bars import barpages, batteryicon, phone, topbar  # noqa: E402
from kioku.custom.input import touch  # noqa: E402
from kioku.custom.usage import choices, monitor as mon, readings, readout  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


OUT = sys.argv[1] if len(sys.argv) > 1 else None
TOOLBAR_CSS = open(os.path.join(WEB, "css", "toolbar.css"), encoding="utf-8").read()
EN = ["Decks", "Add", "Browse", "Stats", "Sync"]
DE = ["Stapel", "Hinzufügen", "Durchsuchen", "Statistiken", "Synchronisieren"]
# an icon add-on's links: 17 px icons 15.75 px from each side (t33_bars; the phone, 2026-12-09)
ICON = '<span style="display:inline-block;width:17px;height:17px;background:currentColor;margin:0 15.75px;vertical-align:middle"></span>'
SLATE = {"--kc-slate": "#2b313b", "--kc-slate-0": "#21252d", "--kc-slate-2": "#353c48", "--kc-slate-3": "#3d4552"}


def readout_html(text):
    real, readout.bar_text = readout.bar_text, (lambda: text)
    try:
        return readout.bar_html()
    finally:
        readout.bar_text = real


def page(names=EN, usage="CPU 4% · 9%/h", status=False, theme="light", icons=False, top_h=36):
    """The top bar's page as Anki and the kit build it (the fork's links joined by new lines)."""
    ids = ["decks", "add", "browse", "stats", "sync"]
    links = []
    for cmd, name in zip(ids, names):
        spinner = "<img id=sync-spinner src='data:image/gif;base64,R0lGODlhAQABAAAAACw='>" if cmd == "sync" else ""
        links.append(f'<a class=hitem tabindex="-1" aria-label="{name}" id="{cmd}" href=# '
                     f'onclick="return false">{ICON if icons else name}{spinner}</a>')
    links.append('<a class=hitem tabindex="-1" aria-label="RWKV" id="rwkv" data-state=ready href=# onclick="return false">RWKV</a>')
    right = []
    if usage:
        right.append(f"<style>{assets.load('usage/readout.css')}</style><a id=kc-usage href=# role=button onclick=\"return false\">"
                     f"{readout_html(usage)}</a>")
    if status:
        right.append(batteryicon.style() + batteryicon.group_html(batteryicon.clock_html("10:53") + batteryicon.net_html("wifi")
                                                                      + batteryicon.icon_html(0.30, 1, False, True)))
    tray = lambda items: "\n".join(f'<div class="tray-item">{i}</div>' for i in items)  # noqa: E731
    slate_js = ""
    if theme == "slate":
        sets = "".join(f"r.style.setProperty('{k}','{v}');" for k, v in SLATE.items())
        slate_js = f"<script>(function(){{var r=document.documentElement;{sets}r.classList.add('kc-slate');}})();</script>"
    return f"""<!doctype html><html class="{'night-mode' if theme == 'dark' else ''}"><head>
<style>{TOOLBAR_CSS}</style><style id="{webscripts.PHONE_CSS_ID}">{webscripts.PHONE_CSS}</style>
<style>html, body {{ font-family: -apple-system, system-ui, sans-serif; }}</style>
{barpages.head()}<style>:root {{ --kc-top-h: {top_h}px; --kc-top-text: 14px; }}{topbar.css()}</style>
{assets.script("bars/topfit.js")}{barpages.style()}{slate_js}{touch.PAGE_CSS}{touch.BAR_CSS}</head>
<body class="isMac fancy"><div class="header">
  <div class="left-tray">{tray([topbar.MENU_BUTTON])}</div>
  <div class="toolbar">{chr(10).join(links)}</div>
  <div class="right-tray">{tray(right)}</div>
</div></body></html>"""


# At 85 % the page is laid out 1/0.85 as wide as the view in points, WebKit's screen.width
# stays in points (393), and Kioku's ZOOM_JS sets window.__kiokuZoom. In landscape the bars
# span the whole screen (852 pt, 1002 px at 85 %) and Kioku's screenedges.py pads each page by
# the safe area's sides (59 px, a CSS px value, kioku-edges).
SIZES = {"portrait": (462, 0.85), "landscape": (1002, 0.85), "portrait100": (393, 1.0)}
EDGES = '<style id="kioku-edges">html { padding-left: var(--kioku-safe-left, 59px); padding-right: var(--kioku-safe-right, 59px); }</style>'

PROBE = """() => {
  const sel = '.toolbar .hitem, #rwkv, #kc-usage, #kc-menu';
  const own = (x, y) => { const e = document.elementFromPoint(x, y); return e && e.closest(sel); };
  const h = document.querySelector('.header'), t = h.querySelector('.toolbar');
  const hb = h.getBoundingClientRect(), tb = t.getBoundingClientRect();
  const rg = document.createRange();
  const ink = e => { rg.selectNodeContents(e); const r = rg.getBoundingClientRect(); return r.width ? r : e.getBoundingClientRect(); };
  const out = {misses: [], gaps: [], items: {}};
  const links = [...t.querySelectorAll('.hitem')];
  // a link's own text or icon, 15 points
  for (const e of links) {
    const r = ink(e);
    for (const fx of [0.05, 0.3, 0.5, 0.7, 0.95]) for (const fy of [0.2, 0.5, 0.8]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy, o = own(x, y);
      if (o !== e) out.misses.push([e.id, Math.round(x), Math.round(y), o && o.id]);
    }
  }
  // ☰, RWKV, the readout: their box (the outer 2 px of padding are shared with a neighbour)
  for (const e of document.querySelectorAll('#kc-menu, #rwkv, #kc-usage')) {
    const r = e.getBoundingClientRect();
    for (const fx of [0.1, 0.3, 0.5, 0.7, 0.9]) for (const fy of [0.1, 0.5, 0.9]) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy, o = own(x, y);
      if (o !== e) out.misses.push([e.id, Math.round(x), Math.round(y), o && o.id]);
    }
  }
  // between two links: every point taken by one of them, one switch, near the middle
  for (let i = 0; i + 1 < links.length; i++) {
    const a = ink(links[i]).right, b = ink(links[i + 1]).left, y = (ink(links[i]).top + ink(links[i]).bottom) / 2;
    let flip = null, dead = 0;
    for (let x = a + 0.25; x < b; x += 0.5) {
      const o = own(x, y);
      if (o === links[i + 1] && flip === null) flip = x;
      else if (o !== links[i] && o !== links[i + 1]) dead++;
      else if (o === links[i] && flip !== null) dead++;
    }
    out.gaps.push({pair: links[i].id + '|' + links[i + 1].id, a, b, flip, dead});
  }
  for (const e of document.querySelectorAll(sel)) {
    const b = e.getBoundingClientRect();
    out.items[e.id] = {l: b.left, r: b.right, t: b.top, b: b.bottom,
      tray: e.closest('.left-tray') ? 'L' : e.closest('.right-tray') ? 'R' : 'T'};
  }
  const rw = document.getElementById('rwkv');
  if (rw) { const b = rw.getBoundingClientRect(), x = (b.left + b.right) / 2; out.rwkvSpan = [];
    for (let y = hb.top + 1; y < hb.bottom - 1; y += 1) { if (own(x, y) !== rw) out.rwkvSpan.push(y); } }
  out.toolbar = {l: tb.left, r: tb.right};
  const lt = h.querySelector('.left-tray').getBoundingClientRect(), rt = h.querySelector('.right-tray').getBoundingClientRect();
  out.left = {l: lt.left, r: lt.right}; out.right = {l: rt.left, r: rt.right};
  out.w = innerWidth; out.html = document.documentElement.offsetHeight; out.header = h.offsetHeight;
  out.tight = document.documentElement.classList.contains('kc-tight');
  out.squeezed = [...h.querySelectorAll('.toolbar .hitem')].some(e => e.style.paddingLeft !== '');
  out.lastLinkRight = links.length ? ink(links[links.length - 1]).right : 0;
  out.linksMid = links.length ? (ink(links[0]).left + ink(links[links.length - 1]).right) / 2 : null;
  out.order = [...h.querySelectorAll('#kc-menu, #rwkv, #kc-usage, #kc-status')].map(e => e.id + ':' + (e.closest('.left-tray') ? 'L' : e.closest('.right-tray') ? 'R' : 'T'));
  return out;
}"""

# Between each two of ☰, RWKV and the readout at the left (their ink: ☰'s lines, RWKV's word
# and dot, the readout's text): the gap, where a tap moves on to the second, and dead points.
TRAY_GAPS = """() => {
  const ink = (e) => { if (e.id === 'kc-menu') return e.querySelector('svg').getBoundingClientRect();
    const rg = document.createRange(); rg.selectNodeContents(e); const rs = [...rg.getClientRects()].filter(r => r.width);
    let l = Math.min(...rs.map(r => r.left)), r = Math.max(...rs.map(r => r.right));
    if (e.id === 'rwkv') { const a = getComputedStyle(e, '::after'); r += parseFloat(a.width) + parseFloat(a.marginLeft || 0); }
    return {left: l, right: r}; };
  const items = [...document.querySelectorAll('.left-tray #kc-menu, .left-tray #rwkv, .left-tray #kc-usage')];
  const hb = document.querySelector('.header').getBoundingClientRect(), y = (hb.top + hb.bottom) / 2;
  const out = [];
  for (let i = 0; i + 1 < items.length; i++) {
    const a = ink(items[i]), b = ink(items[i + 1]); let flip = null, dead = 0;
    for (let x = a.right; x <= b.left; x += 0.5) {
      const e = document.elementFromPoint(x, y), o = e && e.closest('#kc-menu, #rwkv, #kc-usage');
      if (!o) { dead++; } else if (o === items[i + 1] && flip === null) { flip = x - a.right; } }
    out.push([items[i].id, items[i + 1].id, +(b.left - a.right).toFixed(1), flip, dead]); }
  return out;
}"""

# The vertical middle of what each item shows (☰'s lines, the text's line box) less the bar's.
MIDLINE = """() => {
  const txt = (e) => { const rg = document.createRange(); rg.selectNodeContents(e); const rs = [...rg.getClientRects()].filter(r => r.width);
    return (Math.min(...rs.map(r => r.top)) + Math.max(...rs.map(r => r.bottom))) / 2; };
  const hb = document.querySelector('.header').getBoundingClientRect(), mid = (hb.top + hb.bottom) / 2, out = {};
  const svg = document.querySelector('#kc-menu svg').getBoundingClientRect(); out.menu = (svg.top + svg.bottom) / 2 - mid;
  for (const id of ['rwkv', 'kc-usage', 'decks', 'sync', 'kc-status']) { const e = document.getElementById(id); if (e) out[id] = +(txt(e) - mid).toFixed(2); }
  return out;
}"""

# The links' pill: from its ends to the first and last link's text, and the room left beside it.
ENDS = """() => {
  const h = document.querySelector('.header'), t = h.querySelector('.toolbar'), items = [...t.querySelectorAll('.hitem')];
  const ink = (e) => { const rg = document.createRange(); rg.selectNodeContents(e); return rg.getBoundingClientRect(); };
  const tb = t.getBoundingClientRect(), lb = h.querySelector('.left-tray').getBoundingClientRect(), rb = h.querySelector('.right-tray').getBoundingClientRect();
  return {ends: [ink(items[0]).left - tb.left, tb.right - ink(items[items.length - 1]).right],
          spare: (rb.width ? rb.left : innerWidth) - tb.right - (lb.right > tb.left ? 0 : 0),
          squeezed: items.some(e => e.style.paddingLeft !== ''), tight: document.documentElement.classList.contains('kc-tight')};
}"""

COUNT_FITS = ("<script>(function(){window.kcFits=0;var raf=window.requestAnimationFrame.bind(window);"
              "window.requestAnimationFrame=function(cb){return raf(function(t){if(cb.name==='fit'){window.kcFits++;}cb(t);});};})();</script>")


async def open_page(browser, html, size, mobile=False, shot=None):
    width, zoom = SIZES[size]
    if zoom != 1:
        html = html.replace("<head>", f"<head><script>window.__kiokuZoom = {zoom};</script>", 1)
    if size == "landscape":
        html = html.replace("</head>", EDGES + "</head>", 1)
    ctx = await browser.new_context(viewport={"width": width, "height": 44}, screen={"width": 393, "height": 852},
                                    device_scale_factor=3 * zoom, has_touch=True, is_mobile=mobile)
    pg = await ctx.new_page()
    await pg.set_content(html)
    await pg.wait_for_timeout(300)
    if shot and OUT:
        await pg.screenshot(path=os.path.join(OUT, shot))
    return ctx, pg


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)

        # --- layout and taps, every combination that fits ---------------------------------
        results = {}
        for size in ("portrait", "landscape"):
            for usage in ("CPU 4% · 9%/h", ""):
                for theme in ("light", "dark", "slate"):
                    for lang, names in (("en", EN), ("de", DE)):
                        if lang == "de" and usage and size == "portrait":
                            continue  # doesn't fit even at 80 % text: the known limit (see the report)
                        name = f"{size}-{lang}-{'readout' if usage else 'plain'}-{theme}"
                        ctx, pg = await open_page(browser, page(names, usage, size == "landscape", theme), size,
                                                  shot=name + ".png")
                        results[name] = await pg.evaluate(PROBE)
                        await ctx.close()
        for name, r in results.items():
            size = name.split("-")[0]
            check(f"{name}: every link's text, ☰, RWKV and the readout take their own taps", not r["misses"],
                  r["misses"][:6])
            bad = [g for g in r["gaps"] if g["dead"] or g["flip"] is None or abs(g["flip"] - (g["a"] + g["b"]) / 2) > 2.5]
            check(f"{name}: between two links no dead room, shared at its middle", not bad, bad[:3])
            check(f"{name}: RWKV's target spans the bar's height", not r["rwkvSpan"], r["rwkvSpan"])
            check(f"{name}: the bar keeps its height (36 px, 34 drawn)", r["html"] == 36 and r["header"] == 34,
                  (r["html"], r["header"]))
            within = (r["toolbar"]["l"] >= r["left"]["r"] - 0.5 and r["toolbar"]["r"] <= max(r["right"]["l"], 0) + 0.5
                      if r["right"]["r"] > r["right"]["l"] else r["toolbar"]["l"] >= r["left"]["r"] - 0.5)
            check(f"{name}: links between the trays, no text clipped, off the screen's edge",
                  within and r["lastLinkRight"] <= r["toolbar"]["r"] + 0.5 and r["toolbar"]["r"] <= r["w"] - 4,
                  (r["left"], r["toolbar"], r["right"], r["lastLinkRight"]))
            if size == "portrait":
                # -74 (RWKV to the other side of the buttons, the CPU stays): ☰ and the readout at the left, RWKV at the right, in both orientations
                want = ["kc-menu:L"] + (["kc-usage:L"] if "readout" in name else []) + ["rwkv:R"]
                check(f"{name}: portrait at 85 %: the readout beside ☰, RWKV at the right", r["order"] == want, r["order"])
            else:
                want = ["kc-menu:L"] + (["kc-usage:L"] if "readout" in name else []) + ["rwkv:R", "kc-status:R"]
                check(f"{name}: landscape: the same order, the time after RWKV", r["order"] == want, r["order"])
                if "-en-" in name:
                    check(f"{name}: landscape: the links centred on the bar", abs(r["linksMid"] - r["w"] / 2) < 1.5,
                          (r["linksMid"], r["w"]))
        r = results["portrait-en-plain-light"]
        # -74: ☰ at the left and RWKV at the right balance: the links centred
        check("portrait without the readout: links centred", abs(r["linksMid"] - r["w"] / 2) < 3,
              (r["linksMid"], r["w"]))
        r = results["portrait-en-readout-slate"]
        check("portrait with the readout: drawn together, the CPU word dropped, the text kept",
              r["squeezed"] and r["tight"], r)
        for usage in ("CPU 4% · 9%/h", "CPU 4%", "CPU 112% · 19%/h"):
            ctx, pg = await open_page(browser, page(EN, usage, False, "light"), "portrait")
            e = await pg.evaluate(ENDS)
            await ctx.close()
            check(f"portrait, light, \"{usage}\": drawn together only as far as needed (the room at the right used, "
                  "8 px kept), the text off the pill's rounded ends",
                  e["squeezed"] and (7 <= e["spare"] <= 10 or usage == "CPU 4%") and min(e["ends"]) >= (3 if "112" in usage else 6), e)
        # -76: "CPU 4%" leaves room at the right on purpose: the links drawn together to be centred
        # (t76 checks the centring)

        # --- -68's portrait/landscape test at 85 % (regression) -------------------------
        ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h"), "portrait")
        old = await pg.evaluate("window.innerWidth > Math.min(screen.width, screen.height) + 40")
        await ctx.close()
        check("(-68's test counted portrait at 85 % as landscape: the case is real)", old)
        ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h"), "portrait100")
        r = await pg.evaluate(PROBE)
        await ctx.close()
        check("portrait at 100 %: portrait too", r["order"][0] == "kc-menu:L" and "rwkv:R" in r["order"], r["order"])

        # --- an icon add-on: drawn together over the icons' own margins ----------------------
        for usage in ("CPU 4% · 9%/h", "CPU 112% · 19%/h"):
            ctx, pg = await open_page(browser, page(EN, usage, False, "slate", icons=True), "portrait",
                                      shot=f"icons-{usage[4:7].strip()}.png")
            r = await pg.evaluate(PROBE)
            margins = await pg.evaluate("[...document.querySelectorAll('.toolbar .hitem')].map(e => parseFloat(getComputedStyle(e).marginLeft))")
            await ctx.close()
            bad = [g for g in r["gaps"] if g["dead"] or g["flip"] is None or abs(g["flip"] - (g["a"] + g["b"]) / 2) > 2]
            check(f"icon links, readout {usage!r}: drawn over their margins (step 2)", min(margins) < -0.5, margins)
            check(f"icon links, readout {usage!r}: each icon takes its own taps, the room between shared at its middle",
                  not r["misses"] and not bad, (r["misses"][:4], bad[:3]))

        # --- pressed: nothing drawn behind ☰ or RWKV ------------------------------------------
        for theme in ("light", "dark", "slate"):
            for target in ("#kc-menu", "#rwkv"):
                ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h", False, theme), "portrait", mobile=True)
                xy = await pg.evaluate(f"(() => {{ const b = document.querySelector('{target}').getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }})()")
                await pg.mouse.move(*xy)
                await pg.mouse.down()
                await pg.wait_for_timeout(60)
                st = await pg.evaluate(f"(() => {{ const e = document.querySelector('{target}'), c = getComputedStyle(e); return [c.boxShadow, c.backgroundColor, parseFloat(c.borderTopWidth) ? c.borderTopColor : 'transparent', c.opacity, e.matches(':active')]; }})()")
                await pg.mouse.up()
                await ctx.close()
                check(f"{theme}: {target} pressed: dims, no box (shadow, background, border)",
                      st[4] and st[0] == "none" and st[1] == "rgba(0, 0, 0, 0)" and st[2] in ("rgba(0, 0, 0, 0)", "transparent")
                      and float(st[3]) < 0.6, st)

        # --- the readout's text ---------------------------------------------------------------
        ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h", True, "slate"), "landscape")
        gap = await pg.evaluate("""(() => { const u = document.getElementById('kc-usage'), w = u.querySelector('.kc-u-word');
          const rg = document.createRange(); rg.setStart(w.firstChild, 0); rg.setEnd(w.firstChild, 3); const word = rg.getBoundingClientRect();
          const rest = w.nextSibling; rg.setStart(rest, 0); rg.setEnd(rest, rest.textContent.length); const nums = rg.getClientRects()[0];
          return [getComputedStyle(w).display, nums.left - word.right]; })()""")
        await ctx.close()
        check("landscape: the readout reads \"CPU 4%\", not \"CPU4%\" (a space between)", gap[0] != "none" and gap[1] > 2.5, gap)
        widths = []
        for text in ("CPU 4% · 9%/h", "CPU 14% · 19%/h", "CPU 99% · 99%/h"):
            figured = readout.bar_html  # the real formatting (bar_text, then bar_html's room)
            real_cpu, real_drain, real_mode = mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown
            cpu, drain = (float(x) for x in text.replace("CPU ", "").replace("%/h", "").replace("%", "").split(" · "))
            mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown = (lambda s: cpu), (lambda: (drain, True)), (lambda: ("cpu", "drain"))
            try:
                formatted = readout.bar_text()
            finally:
                mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown = real_cpu, real_drain, real_mode
            ctx, pg = await open_page(browser, page(EN, formatted, False, "slate"), "portrait")
            widths.append(await pg.evaluate("[document.getElementById('kc-usage').getBoundingClientRect().width, document.getElementById('decks').getBoundingClientRect().left]"))
            await ctx.close()
        del figured
        check("the readout as wide with one digit as with two: the links don't move as CPU passes 10 %",
              max(w for w, _ in widths) - min(w for w, _ in widths) < 0.6 and max(x for _, x in widths) - min(x for _, x in widths) < 0.6,
              widths)

        # --- the left tray's spacing: landscape's readout further from ☰, taps split evenly ---
        spacing = {}
        for size in ("portrait", "landscape"):
            for theme in ("light", "slate"):
                ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h", size == "landscape", theme), size)
                spacing[(size, theme)] = await pg.evaluate(TRAY_GAPS)
                mids = await pg.evaluate(MIDLINE)
                await ctx.close()
                check(f"{size}-{theme}: ☰, RWKV, the readout, the links and the time on the bar's midline (±1 px)",
                      all(abs(v) <= 1 for v in mids.values()) and len(mids) >= 5, mids)
        for (size, theme), pairs in spacing.items():
            gaps = {(a, b): (gap, flip) for a, b, gap, flip, _dead in pairs}
            dead = [p for p in pairs if p[4]]
            off = [p for p in pairs if p[3] is None or abs(p[3] - p[2] / 2) > 2]
            check(f"{size}-{theme}: between ☰, RWKV and the readout a tap goes to the nearer, no dead room",
                  not dead and not off, pairs)
            # -74: the readout straight after ☰ in both orientations (RWKV at the right): 30 px
            # (-69), 20 in a crowded portrait bar
            gap = gaps.get(("kc-menu", "kc-usage"), (0,))[0]
            check(f"{size}-{theme}: the readout set off from ☰ (30 px, 20 when the bar is crowded)",
                  (abs(gap - 30) < 1.5) if size == "landscape" else (19 <= gap <= 31), pairs)

        # --- the fit script: settles, and a readout change is fitted before it's drawn ---------
        for size in ("portrait", "landscape"):
            ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h", size == "landscape", "slate").replace("<head>", "<head>" + COUNT_FITS, 1), size)
            await pg.wait_for_timeout(700)
            n0 = await pg.evaluate("window.kcFits")
            await pg.wait_for_timeout(1000)
            n1 = await pg.evaluate("window.kcFits")
            check(f"{size}: the fit runs a few times as the page loads, then never while nothing changes",
                  1 <= n0 <= 4 and n1 == n0, (n0, n1))
            # what monitor._push_bar sends, with a wider text
            push = ("(function(t){var e=document.getElementById('kc-usage');"
                    "if(e){e.innerHTML=t;if(window.kcFitTop){kcFitTop();}}})(%s);")
            import json

            frames = await pg.evaluate("""(js) => new Promise(res => { const l = document.querySelector('.left-tray'), t = document.querySelector('.toolbar');
              const snap = () => [l.getBoundingClientRect().right, t.getBoundingClientRect().left, document.documentElement.classList.contains('kc-tight')];
              eval(js); const out = []; requestAnimationFrame(() => { out.push(snap()); requestAnimationFrame(() => { out.push(snap());
              requestAnimationFrame(() => { out.push(snap()); res(out); }); }); }); })""",
                                       push % json.dumps(readout_html("CPU 112% · 19%/h")))
            await pg.wait_for_timeout(500)
            n2 = await pg.evaluate("window.kcFits")
            check(f"{size}: a wider readout is fitted in the frame it appears in (no frame drawn unfitted)",
                  frames[0] == frames[-1], frames)
            check(f"{size}: and the fit settles after it", n2 - n1 <= 3, n2 - n1)
            await ctx.close()

        # --- pagescale: the top bar's height question never collapses it -------------------------
        ctx, pg = await open_page(browser, page(EN, "CPU 4% · 9%/h"), "portrait")
        real_width, real_ratio = pagescale._screen_width, pagescale.RATIO[0]
        heights = []
        try:
            pagescale.RATIO[0] = 0.85
            for screen_w in (393, 0, 100, 5000):
                pagescale._screen_width = lambda _web, w=screen_w: w
                heights.append(await pg.evaluate(pagescale.height_js(None)))
        finally:
            pagescale._screen_width, pagescale.RATIO[0] = real_width, real_ratio
        await ctx.close()
        check("the bar's height in Qt px: 36 CSS px at 85 % is 31, whatever the screen's width reads",
              heights == [31, 31, 31, 31], heights)

        # --- batteryicon: the status group's scripts on a real page ---------------------------
        global status_page
        ctx, status_page = await open_page(browser, page(EN, "", True, "slate"), "landscape")
        await status_checks()
        await ctx.close()
        await browser.close()


status_page = None


async def status_checks():
    """Landscape → portrait → landscape within one minute, the battery unchanged: the time and
    battery must show again. Up to -68 the group stayed hidden until the next minute."""
    sent = []
    mw = types.SimpleNamespace(
        pm=types.SimpleNamespace(meta={custom.config.KEY: {"enabled": True}}),
        toolbarWeb=types.SimpleNamespace(eval=sent.append),
        toolbar=types.SimpleNamespace(draw=lambda: sent.append("DRAW")),
        progress=types.SimpleNamespace(single_shot=lambda *a: None),
        state="review",
    )
    aqt.mw = mw
    saved = {k: getattr(batteryicon, k) for k in ("_hidden_now", "_schedule")}
    showing = [False]  # iOS's status bar: hidden in landscape
    batteryicon._hidden_now = lambda: showing[0]
    saved_clock, phone.clock = phone.clock, lambda: "10:53"
    batteryicon._schedule = lambda: None
    try:
        tray = []
        batteryicon._right_tray(tray, None)  # drawn in landscape: showing
        await status_page.evaluate("(h) => { document.getElementById('kc-status').outerHTML = h; }", tray[0][tray[0].index("<span"):])

        async def run_sent():
            for js in sent:
                if js != "DRAW":
                    await status_page.evaluate(js)
            sent.clear()
            return await status_page.evaluate("document.getElementById('kc-status').hidden")

        showing[0] = True  # portrait: iOS shows its own
        batteryicon.update_visibility()
        hidden_portrait = await run_sent()
        showing[0] = False  # back to landscape, the same minute
        batteryicon.update_visibility()
        hidden_back = await run_sent()
        check("status group hidden in portrait (iOS's own status bar shows)", hidden_portrait)
        check("time and battery back in landscape within the same minute", hidden_back is False, hidden_back)
        batteryicon.refresh()
        check("then nothing written while nothing changed", not sent, sent)
    finally:
        for k, v in saved.items():
            setattr(batteryicon, k, v)
        phone.clock = saved_clock
        aqt.mw = None


def monitor_checks():
    calls = []
    from kioku.custom.usage import threads

    real, threads.times = threads.times, lambda: calls.append(1) or {}
    m = mon.Monitor()
    m.schedule = lambda: None  # (no Qt timers here)
    try:
        m.sample("fast")
        m.sample("fast")
        check("readout only: no per-thread reading each tick", not calls, len(calls))
        listener = lambda: None  # noqa: E731
        m.watch(listener, details=True)  # (-70: Live Usage, which shows where the CPU goes)
        first = len(calls)
        m.sample("fast")
        check("a page watching: per-thread reading at once and each tick", first == 1 and len(calls) == 2, (first, len(calls)))
        m.unwatch(listener)
        check("the page gone: the last per-thread reading forgotten", m._thread_last is None)
    finally:
        threads.times = real
    html = readout_html("CPU 4% · 9%/h")
    check("readout: the CPU word in its own span, with a no-break space",
          html.startswith("<span class=kc-u-text><span class=kc-u-word>CPU\u00a0</span>"), html)
    # (-70: the room for two digits kept after the text, not a figure space before a one-digit figure)
    check("readout: the width kept is two digits a figure, three past 99",
          readout._room("CPU 4% · 9%/h") == "CPU 88% · 88%/h" and readout._room("CPU 112% · 19%/h") == "CPU 888% · 88%/h",
          (readout._room("CPU 4% · 9%/h"), readout._room("CPU 112% · 19%/h")))
    sent = []
    aqt.mw = types.SimpleNamespace(toolbarWeb=types.SimpleNamespace(eval=sent.append))
    real_text, before = readout.bar_text, readout._in_page
    readout.bar_text = lambda: "CPU 12% · 19%/h"
    try:
        readout._in_page = ("", 0)
        readout.push()
        readout.push()
    finally:
        readout.bar_text, readout._in_page = real_text, before
        aqt.mw = None
    check("readout: written once per change, and fitted in the same script", len(sent) == 1 and "kcFitTop()" in sent[0], sent)


if __name__ == "__main__":
    if OUT:
        os.makedirs(OUT, exist_ok=True)
    monitor_checks()
    import subprocess

    ran = subprocess.run([sys.executable, os.path.abspath(__file__), "--qt"], capture_output=True, text=True,
                         timeout=240)
    lines = [ln for ln in ran.stdout.splitlines() if ln.startswith(("ok   ", "FAIL "))]
    for ln in lines:
        print(ln)
        N[0] += 1
        if ln.startswith("FAIL"):
            FAILS.append(ln)
    check("the drop-down's checks ran", len(lines) >= 12, ran.stdout[-400:] + ran.stderr[-1200:])
    asyncio.run(pages())
    print(f"{N[0] - len(FAILS)}/{N[0]}")
    sys.exit(1 if FAILS else 0)
