"""-73: the top bar in one grey; the usage drop-down smaller, open until a tap outside it, with
figures and a choice of graphs (Phone › Live Usage › Drop-Down Shows); Live Usage's new rows and
graph. Needs KIOKU_APP (ui39); Playwright's Chromium for the top bar.

    python3 t73.py
"""
import os
import sys
import time

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("usage_pill")

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QEvent, QLabel, QMouseEvent, QPoint, QPointF, Qt  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.usage import charts as ui_charts, figures, monitor as mon, readings, usagepop  # noqa: E402

m = mon.monitor
now = time.time()
m.fast.clear()
m.minutes.clear()
for i in range(40):
    m.fast.append(readings.Sample(now - 80 + 2 * i, 5.0 + i % 7, 180.0 + i, 0.65, False, False, 0))
for i in range(30):
    m.minutes.append(readings.Sample(now - 1800 + 60 * i, 3.0, 170.0 + i, 0.70 - i * 0.002, False, False, 0))
m.drain_estimate = lambda: (9.0, True)

# --- figures
text = figures.summary(m)
check("figures: battery, use, time left", text.split("\n")[0] == "Battery 65% · 9.0%/h · about 7 h left", text)
check("figures: heat and memory", text.split("\n")[1].startswith("Heat Normal · Memory 219 MB"), text)
check("time left under 2 h in minutes", (lambda: (setattr(m, "drain_estimate", lambda: (60.0, True)),
                                                   figures.time_left(m))[1])() == "about 65 min")
m.drain_estimate = lambda: (9.0, True)

# --- the drop-down: default choice, smaller
custom.config.save({k: v for k, v in custom.config.DEFAULTS.items() if k.startswith("pop_")})
check("default: figures, CPU, Battery Use", usagepop._chosen()[:3] == ("pop_summary", "pop_cpu", "pop_drain"),
      usagepop._chosen())
menu = usagepop.DropDown(aqt.mw)
charts = menu.findChildren(ui_charts.Chart)
check("two graphs, 28 px high, 56 with their titles (38 and 72 up to -97)", [(c.chart_h, c.height()) for c in charts] == [(28, 56)] * 2,
      [(c.chart_h, c.height()) for c in charts])
check("216 px wide (250 up to -87, 300 up to -72)", usagepop.WIDTH == 216)
menu.popup(QPoint(20, 80))
env.settle()
check("open", menu.isVisible())
figs = [w for w in menu.findChildren(QLabel) if w.objectName() == "kcPopFigures"]
check("figures shown", bool(figs) and figs[0].text().startswith("Battery 65%"), [f.text() for f in figs])


def tap(widget, x, y):
    for kind, buttons in ((QEvent.Type.MouseButtonPress, Qt.MouseButton.LeftButton),
                          (QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
        aqt.mw.app.sendEvent(widget, QMouseEvent(kind, QPointF(x, y), QPointF(widget.mapToGlobal(QPoint(x, y))),
                                                 Qt.MouseButton.LeftButton, buttons, Qt.KeyboardModifier.NoModifier))
    env.settle()


tap(charts[0], 60, 40)
check("a tap on a graph keeps it open", menu.isVisible())
tap(figs[0], 30, 10)
check("a tap on the figures keeps it open", menu.isVisible())
menu.hide()
env.settle()

# --- the choice
custom.config.save({"pop_mem": True, "pop_drain": False, "pop_summary": False})
check("choice: CPU and Memory, no figures", usagepop._chosen()[:2] == ("pop_cpu", "pop_mem"), usagepop._chosen())
menu2 = usagepop.DropDown(aqt.mw)
titles = [c.title for c in menu2.findChildren(ui_charts.Chart)]
check("built with the choice", titles == ["CPU, 3 min", "Memory, 3 min"], titles)
check("a changed choice builds it again", not menu.fits())
for key, _ in ui_charts.POP_CHARTS:
    c = ui_charts.pop_chart(key, m)
    check(f"{key}: a graph", isinstance(c, ui_charts.Chart))
custom.config.save({k: v for k, v in custom.config.DEFAULTS.items() if k.startswith("pop_")})

# --- monitor: memory each minute
check("the minute's reading takes the memory", m.sample("minute").mem is not None)
import paths  # noqa: E402

psrc = "".join(paths.kit_source("usagepage").split())  # (however its lines are broken)
check("Live Usage: Drop-Down Shows, Time Left, Memory", all("".join(x.split()) in psrc for x in (
    'page.section("Drop-Down Shows")', '"Time Left"', 'charts.memory_hours(monitor, "Memory")')))

# --- the top bar: RWKV, the readout and the status in ☰'s grey
import types  # noqa: E402

from kioku.custom.bars import topbar  # noqa: E402
from kioku.custom.core import assets  # noqa: E402

html = (f"<html><head><style>body{{margin:0;background:#2d323a;--fg:#e9edf2}} .hitem{{color:var(--fg)}}"
        f" .toolbar .hitem, #kc-menu{{opacity:.72}}</style><style>{topbar.css()}</style><style>{assets.load('usage/readout.css')}</style>"
        f"</head><body class=fancy><div class=header><div class=left-tray><div class=tray-item>{topbar.MENU_BUTTON}</div>"
        f"<div class=tray-item><a class=hitem id=rwkv href=#>RWKV</a></div><div class=tray-item><span id=kc-usage>CPU 4%</span>"
        f"</div></div><div class=toolbar><a class=hitem href=#>Decks</a></div><div class=right-tray><span id=kc-status>9:41</span>"
        f"</div></div>{assets.script("bars/topfit.js")}</body></html>")
import asyncio  # noqa: E402

import paths  # noqa: E402


async def colours():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await paths.launch(p)
        pg = await b.new_page(viewport={"width": 393, "height": 60}, screen={"width": 393, "height": 852})
        await pg.set_content(html)
        await pg.wait_for_timeout(400)
        out = await pg.evaluate("() => ['rwkv','kc-usage','kc-status'].map(i => getComputedStyle(document.getElementById(i)).color)")
        await b.close()
        return out


cols = asyncio.run(colours())
check("RWKV, the readout and the time in ☰'s grey", cols == ["rgba(233, 237, 242, 0.72)"] * 3, cols)
_ = types

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
