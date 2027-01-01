"""-142: one bar at the top of an iPad: iOS's status bar hidden, the time, the network and the battery in Kioku's bar.
iOS's side is played (onebar.Native). Needs KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t142_onebar.py [pictures' folder]
"""
import asyncio
import os
import sys
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
os.environ.setdefault("UI39_SCREEN", "1133x744")
os.environ.setdefault("UI39_SAFE", "32,20")
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import paths  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import barpages, batteryicon, onebar, phone, topbar  # noqa: E402
from kioku.custom.core import assets, uikit  # noqa: E402
from kioku.custom.settings import apply, styles  # noqa: E402

mw = env.mw


class Played:
    def __init__(self, room):
        self.room, self.whole, self.there, self.asks, self.gave, self.obeys = room, True, True, 0, [], True

    def whole_screen(self):
        return self.whole

    def listen(self):
        return True

    def ask(self):
        self.asks += 1
        if self.obeys:
            self.there = not onebar._hidden(lambda: False)

    def hidden(self):
        return not self.there

    def own_room(self):
        return 32.0 if self.there else self.room

    def give(self, points):
        self.gave.append(points)


now = Played(0.0)
tablet, front = [True], [True]
onebar.possible = lambda: tablet[0]
onebar.in_front = lambda: front[0]
phone.status_bar_showing = lambda: now.there
edges = []
uikit.update_edges = lambda: edges.append(onebar.hides())
batteryicon._s.there, batteryicon._s.hidden = True, True


def fresh(room=0.0):
    global now
    now = Played(room)
    vars(onebar._s).update(native=now, hides=False, given=0.0)
    batteryicon._s.hidden = True
    edges.clear()


check("on unless it is turned off", kit.config.DEFAULTS["status_in_bar"] is True)
fresh()
onebar.update()
check("an iPad's whole screen: iOS's bar goes, Kioku's shows the figures", not now.there and batteryicon._s.hidden is False)
check("... the pages a little under the edge", now.gave == [onebar.ROOM], now.gave)
check("... and the edge's touches are Kioku's first", edges == [True], edges)
onebar.update()
env.settle()
check("asked again with nothing changed: iOS is told nothing", now.asks == 1 and now.gave == [onebar.ROOM], (now.asks, now.gave))

now.whole = False
onebar.update()
check("Kioku in a window: iOS's bar is back, its room too, the figures gone",
      now.there and now.gave[-1] == 0 and batteryicon._s.hidden is True, (now.there, now.gave))
now.whole, front[0] = True, False
onebar.update()
check("behind other apps nothing is asked", now.there)
front[0] = True
onebar.update()
check("... and in front again it goes", not now.there)

fresh(room=24.0)
onebar.update()
check("an iPad that keeps the room without the bar: taken back", now.gave == [onebar.ROOM - 24.0], now.gave)

fresh()
now.obeys = False
onebar.update()
check("iOS keeps its bar all the same: no figures twice, no room taken",
      now.there and now.gave == [] and batteryicon._s.hidden is True, now.gave)

for what, keys in (("its switch", {"status_in_bar": False}), ("the top bar", {"topbar": False}), ("All Changes", {"enabled": False}),
                   ("every figure", {"status_time": False, "status_network": False, "battery_icon": False})):
    fresh()
    onebar.update()
    kit.config.save(keys)
    onebar.update()
    check(f"{what} off: iOS's bar is back", now.there and now.gave[-1] == 0, now.gave)
    kit.config.save({k: True for k in keys})
fresh()
tablet[0] = False
onebar.update()
check("an iPhone: untouched", now.asks == 0 and now.gave == [])
tablet[0] = True
check("the switch is applied at once, and kept with a look",
      "bars.onebar.update" in [s.run for s in apply.wanted({"status_in_bar"})] and "status_in_bar" in styles.KEPT)


# --- what it looks like ---------------------------------------------------------------------------------------------
def page(night):
    links = "".join(f'<a class=hitem id="{c}" href=#>{n}</a>' for c, n in
                    (("decks", "Decks"), ("add", "Add"), ("browse", "Browse"), ("stats", "Stats"), ("sync", "Sync")))
    figures = batteryicon.style() + batteryicon.group_html(
        batteryicon.clock_html("9:41\u00a0PM") + batteryicon.net_html("wifi") + batteryicon.icon_html(0.81, 1, False, True))
    with open(os.path.join(paths.APP, "app_packages", "_aqt", "data", "web", "css", "toolbar.css"), encoding="utf8") as f:
        theirs = f.read()
    return f"""<!doctype html><html class="{'night-mode' if night else ''}"><head><style>{theirs}</style>
<style>html, body {{ font-family: -apple-system, system-ui, sans-serif; margin: 0; }} html {{ background: #d3d1ce !important; }}</style>
{barpages.head()}<style>:root {{ --kc-top-h: 32px; --kc-top-text: 14px; }}{topbar.css()}</style>{topbar.scripts()}{barpages.style()}</head>
<body class="isMac fancy"><div class="header"><div class="left-tray"><div class="tray-item">{topbar.MENU_BUTTON}</div></div>
<div class="toolbar">{links}</div><div class="right-tray"><div class="tray-item"><a class=hitem id="rwkv" data-state=ready href=#>RWKV</a></div>
<div class="tray-item">{figures}</div></div></div></body></html>"""


async def draw():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for wide, high in ((1133, 744), (744, 1133)):
            for night in (False, True):
                pg = await browser.new_page(viewport={"width": wide, "height": 48}, device_scale_factor=2)
                await pg.set_content(page(night))
                await pg.wait_for_timeout(400)
                at = await pg.evaluate("""() => { const b = q => { const r = document.querySelector(q).getBoundingClientRect();
                  return [r.left, r.right, (r.top + r.bottom) / 2]; };
                  return {bar: b('.header'), links: b('.toolbar'), rwkv: b('#rwkv'), all: b('#kc-status'), clock: b('#kc-clock'), cell: b('#kc-battery')}; }""")
                name = f"{wide} wide, {'dark' if night else 'light'}"
                check(f"{name}: links, RWKV, the time and the battery one beside the other, inside the bar",
                      at["links"][1] <= at["rwkv"][0] and at["rwkv"][1] <= at["clock"][0] and at["clock"][1] < at["cell"][0]
                      and at["cell"][1] < at["bar"][1], at)
                check(f"{name}: ... on its midline", all(abs(at[k][2] - at["bar"][2]) <= 1.5 for k in ("rwkv", "clock", "cell")), at)
                if OUT:
                    await pg.screenshot(path=os.path.join(OUT, f"onebar-{wide}-{'dark' if night else 'light'}.png"))
                await pg.close()
        await browser.close()


asyncio.run(draw())
print(f"\n{len(FAILS)} failed" if FAILS else "\nall passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
