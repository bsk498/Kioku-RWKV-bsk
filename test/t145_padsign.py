"""-145: a game controller's sign in the top bar, between RWKV and the time, while one is connected (bars/padsign.py). Needs
KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t145_padsign.py [pictures' folder]
"""
import asyncio
import os
import sys
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS = []


def check(name, ok, *detail):
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else detail), flush=True)
    if not ok:
        FAILS.append(name)


import paths  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
import kioku.custom as kit  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from kioku import gamepad  # noqa: E402
from kioku.custom.bars import barpages, batteryicon, padsign, topbar  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.review import topcounts  # noqa: E402
from kioku.custom.settings import apply  # noqa: E402
from kioku.custom.usage import readout  # noqa: E402

mw = env.mw
told = []
mw.toolbarWeb = types.SimpleNamespace(eval=told.append)
if not any(getattr(f, "__module__", "") == padsign.__name__ for f in gui_hooks.top_toolbar_will_set_right_tray_content._hooks):
    padsign.install()
pads = gamepad._gamepads = gamepad.Gamepads()
hooks = [getattr(f, "__module__", "") for f in gui_hooks.top_toolbar_will_set_right_tray_content._hooks]


def tray():
    content = []
    padsign._right_tray(content, None)
    return content


# --- when it shows ------------------------------------------------------------------------------------------------------
check("no controller: it is there, hidden", tray() == [f'<span id=kc-pad role=img aria-label="Controller connected" hidden>{padsign.SIGN}</span>'], tray())
pads.connected("1", "Pad", True)
check("one connects: it shows at once", told and "e.hidden=!true" in told[-1] and " hidden>" not in tray()[0], told[-1:])
pads.connected("2", "Other", True)
pads.connected("1", "Pad", False)
check("one of two goes: it stays", "e.hidden=!true" in told[-1], told[-1:])
pads.connected("2", "Other", False)
check("the last one goes: it goes too", "e.hidden=!false" in told[-1] and " hidden>" in tray()[0], told[-1:])
pads.connected("1", "Pad", True)
settings = gamepad.load_settings(mw.pm.meta)
settings.enabled = False
gamepad.save_settings(mw.pm, settings)
gamepad.settings_changed()
check("Kioku's own switch for controllers is off: it goes", "e.hidden=!false" in told[-1] and " hidden>" in tray()[0], told[-1:])
settings.enabled = True
gamepad.save_settings(mw.pm, settings)
gamepad.settings_changed()
check("... and on again: only when Kioku is told of one (it isn't told of one that went while it was off)",
      "e.hidden=!false" in told[-1], told[-1:])
pads.connected("1", "Pad", True)
check("... which it is at once", "e.hidden=!true" in told[-1], told[-1:])
for key in ("pad_sign", "topbar", "enabled"):
    kit.config.save({key: False})
    check(f"{key} off: it isn't in the bar", tray() == [], tray())
    kit.config.save({key: True})
check("its switch is applied at once", "bars.topbar.redraw" in [s.run for s in apply.wanted({"pad_sign"})])
if batteryicon.__name__ in hooks and padsign.__name__ in hooks:
    check("it stands before the time", hooks.index(padsign.__name__) < hooks.index(batteryicon.__name__), hooks)


# --- what it looks like ---------------------------------------------------------------------------------------------------
COUNTS = '<span class=new-count>120</span> + <span class=learn-count>15</span> + <span class=review-count><u>888</u></span>'


def page(night, status, caps, sign, usage="", counts="", more=""):
    links = "".join(f'<a class=hitem id="{c}" href=#>{n}</a>' for c, n in
                    (("decks", "Decks"), ("add", "Add"), ("browse", "Browse"), ("stats", "Stats"), ("sync", "Sync")))
    figures = batteryicon.style() + batteryicon.group_html(
        batteryicon.clock_html("9:41\u00a0PM") + batteryicon.net_html("wifi") + batteryicon.icon_html(0.81, 1, False, True) if status else "")
    with open(os.path.join(paths.APP, "app_packages", "_aqt", "data", "web", "css", "toolbar.css"), encoding="utf8") as f:
        theirs = f.read()
    where = f"{'night-mode ' if night else ''}{'kc-caps' if caps else ''}"
    item = f'<div class="tray-item">{sign}</div>'
    if usage:
        item += (f'<div class="tray-item"><style>{assets.load("usage/readout.css")}{assets.load("usage/pill.css")}</style>'
                 f'<a id=kc-usage href=#>{readout.bar_html(usage)}</a></div>')
    due = f'<div class="tray-item"><span id=kc-tcounts>{topcounts.counts_html(counts)}</span></div>' if counts else ""
    return f"""<!doctype html><html class="{where}"><head><style>{theirs}</style>
<style>html, body {{ font-family: -apple-system, system-ui, sans-serif; margin: 0; }} html {{ background: {'#1c1c1e' if night else '#d3d1ce'} !important; }}
html.kc-caps {{ --kc-cap: {'#3a3a3c' if night else '#f4f4f6'}; --kc-cap-side: 8px; --kc-cap-edge: none; }}</style>
{barpages.head()}<style>:root {{ --kc-top-h: 32px; --kc-top-text: 14px; --fg: {'#f2f2f7' if night else '#1c1c1e'}; }}{topbar.css()}</style>{topbar.scripts()}{barpages.style()}{more}</head>
<body class="isMac fancy"><div class="header"><div class="left-tray"><div class="tray-item">{topbar.MENU_BUTTON}</div>{due}</div>
<div class="toolbar">{links}</div><div class="right-tray"><div class="tray-item"><a class=hitem id="rwkv" data-state=ready href=#>RWKV</a></div>
{item}<div class="tray-item">{figures}</div></div></div></body></html>"""


async def draw():
    from playwright.async_api import async_playwright

    shown, none = padsign.html(), padsign.html().replace("connected\">", "connected\" hidden>")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        for name, wide, status in (("an iPad", 1133, True), ("an iPhone on its side", 734, True), ("an iPhone upright", 393, False)):
            for night, caps in ((False, True), (True, False)):
                got = []
                for sign in (none, shown):
                    pg = await browser.new_page(viewport={"width": wide, "height": 48}, device_scale_factor=3)
                    await pg.set_content(page(night, status, caps, sign))
                    await pg.wait_for_timeout(300)
                    got.append(await pg.evaluate("""() => { const b = q => { const r = document.querySelector(q).getBoundingClientRect();
                      return [r.left, r.right, (r.top + r.bottom) / 2, r.height]; };
                      return {bar: b('.header'), links: b('.toolbar'), rwkv: b('#rwkv'), sign: b('#kc-pad svg'), clock: document.querySelector('#kc-clock') && b('#kc-clock')}; }"""))
                    if OUT:
                        await pg.screenshot(path=os.path.join(OUT, f"padsign-{wide}-{'dark' if night else 'light'}-{'with' if sign == shown else 'without'}.png"))
                    await pg.close()
                was, at = got
                name_ = f"{name}, {'dark' if night else 'light'}, {'Capsule' if caps else 'Classic'}"
                after = at["clock"] or [at["bar"][1]]
                check(f"{name_}: between RWKV and {'the time' if status else 'the edge'}", at["links"][1] <= at["rwkv"][0]
                      and at["rwkv"][1] <= at["sign"][0] + 1 and at["sign"][1] + 4 <= after[0] and at["sign"][0] < at["sign"][1], at)
                check("... on the bar's midline, and the bar as high as before", abs(at["sign"][2] - at["bar"][2]) <= 1.5 and at["bar"][3] == was["bar"][3], at, was)
                check("... no room of it is left without a controller", was["sign"][0] == was["sign"][1] == 0
                      and was["rwkv"][1] > at["rwkv"][1], was, at)
        # a bar that is full already: the links stay whole, and the sign gives way (their touch areas end 2 px past them)
        look = """() => { const b = q => document.querySelector(q).getBoundingClientRect(), t = document.querySelector('.toolbar');
          return {over: Math.max(b('.toolbar').right - b('.right-tray').left, b('.left-tray').right - b('.toolbar').left,
                                 t.scrollWidth - b('.toolbar').width), sign: b('#kc-pad svg').width, rwkv: b('#rwkv').right}; }"""
        pads.connected("1", "Pad", False)
        goes, comes = told[-1], (pads.connected("1", "Pad", True), told[-1])[1]
        for name, wide, usage, counts in (("one figure", 393, "CPU 4%", ""), ("the due counts", 393, "", COUNTS), ("one figure", 462, "CPU 4%", "")):
            pg = await browser.new_page(viewport={"width": wide, "height": 48})
            await pg.set_content(page(False, False, True, none, usage, counts))
            await pg.wait_for_timeout(250)
            was = await pg.evaluate(look)
            await pg.evaluate(comes)
            await pg.wait_for_timeout(250)
            at = await pg.evaluate(look)
            await pg.evaluate(goes)
            await pg.wait_for_timeout(250)
            back = await pg.evaluate(look)
            check(f"{wide} wide with {name} in the bar: no link is cut off as a controller connects", was["over"] < 4 and at["over"] < 4, was, at)
            check("... and the bar is as it was when it goes", back == was, was, back)
            if wide > 400:
                check("... the sign shows where there is room", at["sign"] > 0, at)
            await pg.close()
        pg = await browser.new_page(viewport={"width": 852, "height": 48})
        await pg.set_content(page(False, True, True, shown, more="<style>body .hitem { color: #8a8a8e !important; }</style>"))
        await pg.wait_for_timeout(250)
        inks = await pg.evaluate("() => ['#rwkv', '#kc-pad', '#kc-status'].map(q => getComputedStyle(document.querySelector(q)).color)")
        check("an add-on's grey links: the sign is in their grey too", len(set(inks)) == 1 and "138" in inks[0], inks)
        await pg.close()
        await browser.close()


asyncio.run(draw())
print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
