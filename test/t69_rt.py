"""-69 clean-up of the Remaining Time add-on (addons/rt_rwkv) and its pages in
Preferences (rwkvprefs.py):

- the card's bar (web/bar.js, bar.css), in Chromium at the phone's page sizes
  (462x788 portrait, 1002x380 landscape: 393x852 pt at 85 %, less the bars):
  landscape's own place survives the next card (bar.py sent no
  bar_region_landscape), corners and ends sit exactly 8 px in, no jump on the
  next card, a pinch after a drag began or ended by touchcancel leaves the bar
  working, a pinch can't grow it past the screen, a one-line bar too wide for
  the screen wraps inside the border, the quiet tick still writes nothing;
- the settings (the add-on's own, in its dashboard): pages fit 393 pt with
  no sideways scroll, Undo Changes greyed until there is something to undo,
  Undo and Reset (landscape's place too), a change reaches the bar at once,
  a place dropped on the card meanwhile isn't overwritten, the add-on's own
  Settings… without the kit, the opener with Preferences' list switched off.

Needs KIOKU_APP (ui39); the add-on from ../addons.

    python3 t69_rt.py
"""
import asyncio
import json
import os
import sys
import time
import types

sys.argv = [sys.argv[0]]
os.environ["RT_RWKV_TOUCH"] = "1"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QApplication, QPoint, QPushButton, QWidget  # noqa: E402

import kioku.custom as custom  # noqa: E402


def pump(seconds=0.3):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


store, saved = {}, []


class AM:
    def getConfig(self, name):
        return store.get(name)

    def writeConfig(self, name, conf):
        store[name] = conf
        saved.append(name)

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": store.get(d + ".config")}


env.mw.addonManager = AM()
ADDONS = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")  # RT_ADDONS: another copy
sys.path.insert(0, ADDONS)
mw = aqt.mw
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
from rt_rwkv import bar as rtbar, barplace, config as rtconfig, homebuttons  # noqa: E402

applied = []
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: applied.append(set(changed or ())))
env.mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: None)
from kioku.custom.rwkv import rwkvprefs  # noqa: E402


def conf_now():
    return rtconfig.get()


def place(payload):
    """rt_rwkv:place from the page, as the add-on handles it."""
    barplace.keep_place(payload)


# ---------------------------------------------------------------- Python side
check("the landscape place goes to the page with each card", "bar_region_landscape" in rtbar.display_conf(conf_now()))
import rtaddon  # noqa: E402

window, panel = rtaddon.settings_window(rt_rwkv.addon.on_settings_saved)
pump(0.1)
check("Reset and Undo cover the landscape place", "bar_region_landscape" in panel.values())
undo_row = panel.list.undo_row
check("Undo Changes greyed while there is nothing to undo", not undo_row.isEnabled())

# every page fits 393 pt: nothing past the page's right edge, no sideways scroll
for i in range(len(panel.pages)):
    panel.open_page(i)
    pump(0.1)
    page = panel.stack.currentWidget()
    name = page.entry.name
    view = page.viewport()
    over = [w for w in page.findChildren(QWidget)
            if w.isVisible() and w is not view and view.isAncestorOf(w)
            and w.mapTo(view, QPoint(w.width(), 0)).x() > view.width() + 1]
    bar = page.horizontalScrollBar()
    check(f"{name}: every control within {view.width()} px", not over,
          [(type(w).__name__, w.objectName(), w.mapTo(view, QPoint(w.width(), 0)).x()) for w in over[:4]])
    check(f"{name}: no sideways scroll", bar.maximum() == 0, bar.maximum())
    panel.header.back.emit()
    pump(0.1)

# a change is saved and reaches the bar at once (on_settings_saved with its key)
timer = panel.page(0)
applied.clear()
before = conf_now()["clock_24h"]
timer.rows["clock_24h"].switch.click()
pump(0.5)
check("a switch is saved", conf_now()["clock_24h"] == (not before), conf_now()["clock_24h"])
check("and redrawn on the card at once", any("clock_24h" in c for c in applied), applied)
check("Undo Changes usable after a change", undo_row.isEnabled())
panel.undo()
pump(0.1)
check("Undo Changes brings it back", conf_now()["clock_24h"] == before, conf_now()["clock_24h"])
check("Undo Changes greyed again", not undo_row.isEnabled())

# a place dropped on the card meanwhile (on a computer the dashboard's Settings can stay open) isn't
# overwritten by the panel's next change
place(json.dumps({"region": "left-column", "vpos": 30, "land": True}))
place(json.dumps({"region": "top-right", "vpos": 20, "land": False}))
timer.rows["clock_24h"].switch.click()
pump(0.5)
c = conf_now()
check("a change here keeps a place dropped meanwhile",
      (c["bar_region_landscape"], c["column_vertical_landscape"], c["bar_region"]) == ("left-column", 30, "top-right"),
      (c["bar_region_landscape"], c["column_vertical_landscape"], c["bar_region"]))
check("and saves its own change", c["clock_24h"] == (not before), c["clock_24h"])

# Position picked in the settings holds sideways too (landscape had kept its dropped place)
timer.rows["bar_region"].pick("top-left")
pump(0.5)
c = conf_now()
check("Position picked: portrait and landscape both take it",
      (c["bar_region"], c["bar_region_landscape"]) == ("top-left", ""), (c["bar_region"], c["bar_region_landscape"]))

# Reset All Settings…: everything, landscape's place too
import aqt.utils as utils  # noqa: E402

asked = []
real_ask = utils.askUser
utils.askUser = lambda text, *a, **k: asked.append(text) or True
try:
    panel.reset_all()
finally:
    utils.askUser = real_ask
pump(0.1)
c = conf_now()
off = {k: (c.get(k), rtconfig.DEFAULTS[k]) for k in rtconfig.DEFAULTS if c.get(k) != rtconfig.DEFAULTS[k]}
check("Reset All Settings: every setting back to its default", not off, off)
check("Reset asks first, and says how long Undo Changes can bring them back",
      len(asked) == 1 and "until you leave this tab" in asked[0], asked)
window.close()
pump()

# the add-on's own Settings… (no kit: settings_opener None) opens its dashboard's Settings
shown = []
fake = types.SimpleNamespace(dashboard=types.SimpleNamespace(show=lambda tab=None: shown.append(tab)))
rt_rwkv.settings_opener = None
rt_rwkv.Addon.open_settings(fake)
check("without the kit: the add-on's own Settings", shown == ["settings"], shown)
shown.clear()
rt_rwkv.settings_opener = lambda: False
rt_rwkv.Addon.open_settings(fake)
rt_rwkv.settings_opener = lambda: 1 / 0
rt_rwkv.Addon.open_settings(fake)
check("an opener that can't open them: the add-on's own Settings", shown == ["settings", "settings"], shown)
shown.clear()
rt_rwkv.settings_opener = lambda: True
rt_rwkv.Addon.open_settings(fake)
check("the kit's opener: not the dashboard as well", shown == [], shown)
rt_rwkv.settings_opener = None

# the dashboard's Settings tab: with the kit's opener, Preferences' pages (one look), else its own panel
from rt_rwkv.dashboard import Dashboard  # noqa: E402

bodies, opened_from = [], []
dash = Dashboard(types.SimpleNamespace(col=None, taskman=types.SimpleNamespace(run_in_background=lambda *a, **k: None)),
                 None, None, lambda changed=None: None)
dash.web = types.SimpleNamespace(stdHtml=lambda body, **k: bodies.append(body), setMinimumHeight=lambda h: None,
                                 setMaximumHeight=lambda h: None)
dash.open_settings = lambda: opened_from.append("dashboard")
dash.settings_elsewhere = lambda: True
dash.web.eval = lambda js: bodies.append("eval:" + js)
from kioku.custom.ui import menus as kit_menus  # noqa: E402

picked = []
real_show = kit_menus.show
kit_menus.show = lambda parent, rows, pos, **k: picked.append(rows)
try:
    dash.render()
    nav_html = bodies[-1][bodies[-1].find("<nav"):bodies[-1].find("</nav>")]
    # -88 (instead of a drop-down at the left): every section in
    # sight, one tap each, and a gear for Settings; no menu
    import re

    names = re.findall(r'data-tab="(\w+)"', nav_html)
    check("dashboard (phone): the sections in a row, Settings its gear, no menu and no capsule",
          names == ["session", "days", "hours", "speed", "accuracy", "rwkv", "settings"] and "rt:sections" not in nav_html
          and 'class="tabs"' not in nav_html and nav_html.count('class="on"') == 1, (names, nav_html[-300:]))
    gear = nav_html[nav_html.find('data-tab="settings"'):]
    check("dashboard, opener set: the gear goes to the opener", "pycmd('rt:opensettings')" in gear, gear[:200])
    dash._on_bridge("rt:opensettings")
    check("dashboard, opener set: rt:opensettings goes to the opener", opened_from == ["dashboard"], opened_from)
    dash.settings_elsewhere = lambda: False
    dash.render()
    gear = bodies[-1][bodies[-1].find('class="gear'):][:200]
    check("dashboard, no opener: the gear shows its own Settings section", "rtTab('settings')" in gear, gear)
finally:
    kit_menus.show = real_show

env.preferences().close()  # (from then on without its page of web content)
pump()
# Preferences as a list switched off: the opener says no, and opens no Preferences
custom.config.save({"ankimobile": False})
opened = rwkvprefs.open_remaining_time()
dialog = aqt.dialogs._dialogs.get("Preferences", [None, None])[1]
check("list off: the opener leaves it to the add-on", opened is False, opened)
check("list off: no Preferences opened as well", dialog is None, dialog)
custom.config.save({"ankimobile": True})
from kioku.custom.ui import slides as ui_slides  # noqa: E402

slides = []
real_slide = ui_slides.slide_between
ui_slides.slide_between = lambda host, switch, forward: slides.append(forward) or real_slide(host, switch, forward)
try:
    opened = rwkvprefs.open_remaining_time()
finally:
    ui_slides.slide_between = real_slide
pump()
dialog = aqt.dialogs._dialogs.get("Preferences", [None, None])[1]
check("list on: Settings… opens Preferences on Remaining Time",
      opened is True and dialog is not None and dialog.windowTitle() == "Remaining Time",
      (opened, dialog and dialog.windowTitle()))
check("list on: already there as the window opens (no push over a window not yet drawn)", not slides, slides)
if dialog is not None:
    dialog.kioku_nav.back()
    pump()
    check("list on: Back goes to Preferences' list", dialog.kioku_nav.tabs.currentIndex() == 0,
          dialog.kioku_nav.tabs.currentIndex())
    dialog.close()
    pump()

# review of -69: the list's rows could not be built (the add-on gone mid-way, a failure in add_rows):
# the add-on's own Settings opens, and a Preferences opened just for it doesn't stay open as well
real_rows = rwkvprefs.add_rows
rwkvprefs.add_rows = lambda nav, root: None
try:
    opened = rwkvprefs.open_remaining_time()
finally:
    rwkvprefs.add_rows = real_rows
pump()
dialog = aqt.dialogs._dialogs.get("Preferences", [None, None])[1]
check("no Remaining Time rows: the opener leaves it to the add-on", opened is False, opened)
check("no Remaining Time rows: no Preferences left open as well", dialog is None or not dialog.isVisible(),
      dialog and dialog.windowTitle())
if dialog is not None:
    dialog.close()
    pump()

# ---------------------------------------------------------------- the card's bar
WEB = os.path.join(ADDONS, "rt_rwkv", "web")
JS = rtaddon.bar_js(os.path.join(ADDONS, "rt_rwkv"))
CSS = open(os.path.join(WEB, "bar.css"), encoding="utf-8").read()
PORTRAIT, LANDSCAPE = (462, 788), (1002, 380)
BOX = "(()=>{const e=document.getElementById('rt-bar'),r=e.getBoundingClientRect();" \
      "return {l:r.left,t:r.top,r:r.right,b:r.bottom,w:r.width,h:r.height,cls:e.className," \
      "left:e.style.left,top:e.style.top,vw:innerWidth,vh:innerHeight}})()"
HELP = """
window.msgs = []; window.pycmd = function (m) { msgs.push(m); };
window.__o = 0; Object.defineProperty(window, 'orientation', { get: function () { return window.__o; } });
window.touch = function (type, pts) {
  var el = document.querySelector('#rt-bar .rt-row');
  function T(p, i) { return new Touch({ identifier: i + 1, target: el, clientX: p[0], clientY: p[1], pageX: p[0], pageY: p[1] }); }
  var ts = pts.map(T), gone = (type === 'touchend' || type === 'touchcancel');
  el.dispatchEvent(new TouchEvent(type, { touches: gone ? [] : ts, targetTouches: gone ? [] : ts,
    changedTouches: ts.length ? ts : [T([0, 0], 0)], bubbles: true, cancelable: true }));
};
window.mid = function () { var r = document.querySelector('#rt-bar .rt-field').getBoundingClientRect();
  return [r.left + Math.min(20, r.width / 2), r.top + r.height / 2]; };
"""


def data_js(now, done=30):
    return json.dumps({"now": now, "start": now - 600, "remaining": 1800, "card_seconds": 20, "done": done,
                       "counts": [1, 2, 3], "card_shown_at": now - 120, "segments": [[10, "rev", 3]] * 5,
                       "pace": 8.2, "retention": 0.9, "pred": 0.8})


async def new_page(browser, size, conf, safe=0, orientation=0):
    ctx = await browser.new_context(viewport={"width": size[0], "height": size[1]}, has_touch=True)
    pg = await ctx.new_page()
    await pg.set_content(f"<html><head><style>{CSS} body{{margin:0}}</style></head>"
                         "<body><div id=qa>card</div></body></html>")
    await pg.add_script_tag(content=HELP)
    await pg.evaluate(f"window.__o={orientation}; var s=document.documentElement.style;"
                      f"s.setProperty('--kioku-safe-left','{safe}px'); s.setProperty('--kioku-safe-right','{safe}px');")
    await pg.add_script_tag(content=JS)
    await card(pg, conf)
    return pg


async def card(pg, conf, done=30):
    """The next card: Python's update, with the settings as Python has them."""
    now = await pg.evaluate("Date.now()/1000")
    await pg.evaluate(f"rtBar.update({data_js(now, done)}, {json.dumps(conf)})")
    await pg.wait_for_timeout(60)


async def mouse_drop(pg, x, y):
    sx, sy = await pg.evaluate("mid()")
    if x > (await pg.evaluate("innerWidth")) - 60:  # held by its right end: more than half of it over the edge puts it away (-100)
        sx = await pg.evaluate("document.querySelector('#rt-bar .rt-row').getBoundingClientRect().right - 20")
    await pg.mouse.move(sx, sy)
    await pg.mouse.down()
    await pg.mouse.move(sx + 20, sy + 20, steps=3)
    await pg.mouse.move(x, y, steps=5)
    await pg.mouse.up()
    await pg.wait_for_timeout(80)
    msg = await pg.evaluate("msgs[msgs.length-1] || ''")
    return msg, await pg.evaluate(BOX)


def to_python(msg):
    """What the page sent on a drop, saved as the add-on does; the settings the next card brings."""
    if msg.startswith("rt_rwkv:place:"):
        place(msg[len("rt_rwkv:place:"):])
    return rtbar.display_conf(conf_now())


async def web():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        store.clear()
        rtconfig._cache = None

        # -- landscape keeps its own place across the next card (portrait's: the right side's box)
        place(json.dumps({"region": "right-column", "vpos": 50, "land": False}))
        pg = await new_page(browser, PORTRAIT, rtbar.display_conf(conf_now()))
        await pg.evaluate("window.__o = 90")
        await pg.set_viewport_size({"width": LANDSCAPE[0], "height": LANDSCAPE[1]})
        await pg.wait_for_timeout(120)
        box = await pg.evaluate(BOX)
        check("landscape with no place of its own: portrait's side", "rt-r-right-column" in box["cls"], box["cls"])
        msg, box = await mouse_drop(pg, 12, LANDSCAPE[1] / 2)
        check("dropped at the left in landscape: the left side", "rt-r-left-column" in box["cls"], (msg, box["cls"]))
        conf = to_python(msg)
        check("saved as landscape's place", conf.get("bar_region_landscape") == "left-column",
              conf.get("bar_region_landscape"))
        await card(pg, conf)
        after = await pg.evaluate(BOX)
        check("the next card keeps it there (no jump back to portrait's side)",
              "rt-r-left-column" in after["cls"] and abs(after["l"] - box["l"]) < 0.5 and abs(after["t"] - box["t"]) < 0.5,
              (box, after))
        await pg.set_viewport_size({"width": PORTRAIT[0], "height": PORTRAIT[1]})
        await pg.evaluate("window.__o = 0")
        await pg.wait_for_timeout(120)
        box = await pg.evaluate(BOX)
        check("portrait still has its own place", "rt-r-right-column" in box["cls"], box["cls"])
        # with a place of its own, a portrait drop leaves landscape's height alone
        land_v = conf_now()["column_vertical_landscape"]
        msg, box = await mouse_drop(pg, PORTRAIT[0] - 12, 30)
        conf = to_python(msg)
        check("landscape has its own place: a portrait drop leaves its height",
              conf["column_vertical_landscape"] == land_v and conf["column_vertical"] == 5, (land_v, conf["column_vertical"]))
        await pg.context.close()

        # -- landscape with no place of its own takes portrait's: its corner too, not only its side
        store.clear()
        rtconfig._cache = None
        place(json.dumps({"region": "right-column", "vpos": 50, "land": False}))
        c = conf_now()
        c["column_vertical_landscape"] = 50
        rtconfig.save(c)
        pg = await new_page(browser, PORTRAIT, rtbar.display_conf(conf_now()))
        msg, box = await mouse_drop(pg, 12, 30)
        conf = to_python(msg)
        check("portrait top-left corner, no landscape place: saved for landscape too",
              conf["column_vertical_landscape"] == conf["column_vertical"] == 5,
              (conf["column_vertical"], conf["column_vertical_landscape"]))
        for when, cf in (("at once", None), ("the next card", conf)):
            await pg.evaluate("window.__o = -90")
            await pg.set_viewport_size({"width": LANDSCAPE[0], "height": LANDSCAPE[1]})
            await pg.wait_for_timeout(120)
            if cf:
                await card(pg, cf)
            box = await pg.evaluate(BOX)
            check(f"turned sideways ({when}): in the top-left corner as in portrait",
                  "rt-r-left-column" in box["cls"] and abs(box["t"] - 8) < 0.6 and abs(box["l"] - 8) < 0.6, box)
            await pg.set_viewport_size({"width": PORTRAIT[0], "height": PORTRAIT[1]})
            await pg.evaluate("window.__o = 0")
            await pg.wait_for_timeout(80)
        await pg.context.close()

        # -- corners and ends: exactly 8 px in, and no jump on the next card
        # (landscape: the corner away from the Dynamic Island; orientation 90 has it at the left)
        for size, orient, where, name in ((PORTRAIT, 0, "bl", "portrait bottom-left corner"),
                                          (PORTRAIT, 0, "tr", "portrait top-right corner"),
                                          (LANDSCAPE, 90, "br", "landscape bottom-right corner"),
                                          (LANDSCAPE, -90, "tl", "landscape top-left corner")):
            store.clear()
            rtconfig._cache = None
            conf = dict(rtbar.display_conf(conf_now()), bar_region="right-column")
            pg = await new_page(browser, size, conf, safe=59 if orient else 0, orientation=orient)
            x = 14 if where[1] == "l" else size[0] - 14
            y = 10 if where[0] == "t" else size[1] - 10
            msg, box = await mouse_drop(pg, x, y)
            await pg.wait_for_timeout(60)
            box = await pg.evaluate(BOX)
            gap_v = box["t"] if where[0] == "t" else box["vh"] - box["b"]
            gap_h = box["l"] if where[1] == "l" else box["vw"] - box["r"]
            check(f"{name}: a box 8 px from the end", "rt-col" in box["cls"] and abs(gap_v - 8) < 0.6,
                  (round(gap_v, 2), box["cls"]))
            check(f"{name}: and 8 px from the side", abs(gap_h - 8) < 0.6, round(gap_h, 2))
            vpos = json.loads(msg[len("rt_rwkv:place:"):])["vpos"] if msg else None
            check(f"{name}: saved as the end itself", vpos == (5 if where[0] == "t" else 95), msg)
            await card(pg, to_python(msg))
            again = await pg.evaluate(BOX)
            check(f"{name}: the next card doesn't move it", abs(again["t"] - box["t"]) < 0.5 and
                  abs(again["l"] - box["l"]) < 0.5, (box, again))
            await pg.context.close()

        # -- the island's corner: a box at the top of the island's side is still level with the island
        # (seven fields, 166 px of a 380 px page), so it keeps clear of it
        store.clear()
        rtconfig._cache = None
        pg = await new_page(browser, LANDSCAPE, dict(rtbar.display_conf(conf_now()), bar_region="right-column"),
                            safe=59, orientation=90)
        msg, box = await mouse_drop(pg, 14, 10)
        await pg.wait_for_timeout(60)
        box = await pg.evaluate(BOX)
        check("landscape, the island's top corner: the box clear of the island", abs(box["l"] - 59) < 0.6 and
              abs(box["t"] - 8) < 0.6, (msg, box["l"], box["t"]))
        await pg.context.close()

        # -- the first card in landscape: a box at the top of the island's side, level with the island
        # (its full height counts, not the empty box's before the fields were written)
        store.clear()
        rtconfig._cache = None
        pg = await new_page(browser, LANDSCAPE, dict(rtbar.display_conf(conf_now()), bar_region_landscape="left-column",
                                                     column_vertical_landscape=5), safe=59, orientation=90)
        await pg.wait_for_timeout(60)
        box = await pg.evaluate(BOX)
        check("first card, landscape, the island's top corner: clear of the island",
              abs(box["l"] - 59) < 0.6 and abs(box["t"] - 8) < 0.6, (box["l"], box["t"]))
        await pg.context.close()

        # -- Kioku's insets arriving after the turn: the box level with the island moves clear of it
        store.clear()
        rtconfig._cache = None
        pg = await new_page(browser, LANDSCAPE, dict(rtbar.display_conf(conf_now()), bar_region="left-column"),
                            safe=0, orientation=90)
        before = await pg.evaluate(BOX)
        await pg.evaluate("document.documentElement.style.setProperty('--kioku-safe-left','59px');"
                          "document.documentElement.style.setProperty('--kioku-safe-right','59px');")
        await pg.wait_for_timeout(60)
        after = await pg.evaluate(BOX)
        check("insets set after the turn: the box moves clear of the island",
              abs(before["l"] - 8) < 0.6 and abs(after["l"] - 59) < 0.6, (before["l"], after["l"]))
        await pg.context.close()

        # -- a drop near the top but out of the corner: the side's box, all of it on screen, 8 px in
        store.clear()
        rtconfig._cache = None
        pg = await new_page(browser, PORTRAIT, dict(rtbar.display_conf(conf_now()), bar_region="right-column"))
        msg, box = await mouse_drop(pg, PORTRAIT[0] - 120, 30)
        await pg.wait_for_timeout(60)
        box = await pg.evaluate(BOX)
        check("a side drop near the top: 8 px from it, all on screen",
              "rt-r-right-column" in box["cls"] and abs(box["t"] - 8) < 0.6, (msg, box["t"], box["cls"]))
        await pg.context.close()

        # -- pinch: after a drag had begun, and ended by touchcancel; no bigger than the screen
        store.clear()
        rtconfig._cache = None
        conf = dict(rtbar.display_conf(conf_now()), bar_region="right-column", column_vertical=50)
        pg = await new_page(browser, PORTRAIT, conf)
        home = await pg.evaluate(BOX)
        await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[p]); touch('touchmove',[[p[0]-40,p[1]+40]]);"
                          "touch('touchmove',[[p[0]-60,p[1]+60]]);})()")
        mid_drag = await pg.evaluate(BOX)
        await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[[p[0],p[1]],[p[0]+30,p[1]]]);"
                          "touch('touchmove',[[p[0]-10,p[1]],[p[0]+50,p[1]]]); touch('touchend',[]);})()")
        await pg.wait_for_timeout(80)
        box = await pg.evaluate(BOX)
        check("a drag had begun (the bar followed the finger)", "rt-dragging" in mid_drag["cls"], mid_drag["cls"])
        check("a pinch after it: the drag's look is gone",
              "rt-dragging" not in box["cls"] and not box["left"] and not box["top"], box)
        check("and the bar is back at its side", abs(box["r"] - home["r"]) < 0.5, (home["r"], box["r"]))
        sizes = [m for m in await pg.evaluate("msgs") if m.startswith("rt_rwkv:size:")]
        check("the pinch's size is saved", bool(sizes), sizes)
        await pg.evaluate("msgs.length = 0")
        await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[[p[0],p[1]],[p[0]+30,p[1]]]);"
                          "touch('touchmove',[[p[0]-5,p[1]],[p[0]+35,p[1]]]); touch('touchcancel',[]);})()")
        await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[p]); touch('touchmove',[[p[0]-30,p[1]]]);"
                          "touch('touchmove',[[12,200]]); touch('touchend',[[12,200]]);})()")
        await pg.wait_for_timeout(80)
        msgs = await pg.evaluate("msgs")
        box = await pg.evaluate(BOX)
        check("a pinch the system cancelled: the bar can still be dragged",
              any(m.startswith("rt_rwkv:place:") for m in msgs) and "rt-r-left-column" in box["cls"], (msgs, box["cls"]))
        await pg.context.close()

        # -- a size pinched has to last beyond the next card. Real touches (the browser picks each finger's element), with the next
        # numbers arriving mid-pinch (the RWKV queue's refresh): the size is saved, and the next card,
        # a card shown before the save got there, and the other orientation all keep it.
        store.clear()
        rtconfig._cache = None
        conf = dict(rtbar.display_conf(conf_now()), bar_region="right-column", bar_fields=["elapsed", "remaining", "done"])
        pg = await new_page(browser, PORTRAIT, conf)
        try:
            cdp = await pg.context.new_cdp_session(pg)
        except Exception:
            cdp = None
        if cdp is None:
            check("pinch then next card (needs Chromium's touch input): skipped", True)
        else:
            x1, y1, x2, y2 = await pg.evaluate(
                "(()=>{const v=document.querySelectorAll('#rt-bar .rt-value');const a=v[0].getBoundingClientRect(),"
                "c=v[2].getBoundingClientRect();return [a.left+a.width/2,a.top+a.height/2,c.left+c.width/2,c.top+c.height/2]})()")

            async def fingers(kind, pts):
                await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [
                    {"x": x, "y": y, "id": i} for i, (x, y) in enumerate(pts)]})

            await fingers("touchStart", [(x1, y1), (x2, y2)])
            await fingers("touchMove", [(x1, y1 - 10), (x2, y2 + 10)])
            stale = dict(conf)  # the size as Python still has it
            await card(pg, stale, done=31)  # new numbers mid-pinch: the fields are written again
            for k in range(1, 4):
                await fingers("touchMove", [(x1, y1 - 10 - 8 * k), (x2, y2 + 10 + 8 * k)])
            await fingers("touchEnd", [])
            await pg.wait_for_timeout(80)
            font = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            sizes = [m for m in await pg.evaluate("msgs") if m.startswith("rt_rwkv:size:")]
            check("pinch with new numbers mid-way: it kept going and grew", font not in ("", "12px"), font)
            check("pinch with new numbers mid-way: its size is saved", sizes == [f"rt_rwkv:size:{font[:-2]}"],
                  (sizes, font))
            await card(pg, stale, done=32)  # a card shown before the save got there: the old size
            held = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            check("a card shown before the save arrived keeps the pinched size", held == font, (held, font))
            for m in sizes:
                barplace.keep_size(m[len("rt_rwkv:size:"):])
            saved_conf = rtbar.display_conf(conf_now())
            check("saved for later sessions", f"{saved_conf['bar_font_size']}px" == font,
                  (saved_conf["bar_font_size"], font))
            await card(pg, saved_conf)
            await card(pg, saved_conf)
            nxt = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            check("the next cards keep the pinched size", nxt == font, (nxt, font))
            await pg.evaluate("window.__o = 90")
            await pg.set_viewport_size({"width": LANDSCAPE[0], "height": LANDSCAPE[1]})
            await pg.wait_for_timeout(100)
            await card(pg, saved_conf)
            side = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            check("one size for both orientations", side == font, (side, font))
        await pg.context.close()

        # -- review of -69: one finger on the card, one on the bar, the bar's finger lifted first. The
        # last touchend goes to the card (the element that finger first touched), not the bar: the pinch
        # must still end, its size be saved, and a one-finger drag work afterwards.
        if cdp is not None:
            store.clear()
            rtconfig._cache = None
            conf = dict(rtbar.display_conf(conf_now()), bar_region="right-column", bar_fields=["elapsed", "remaining", "done"])
            pg = await new_page(browser, PORTRAIT, conf)
            await pg.evaluate("document.getElementById('qa').style.height='700px'")
            cdp = await pg.context.new_cdp_session(pg)
            bx, by = await pg.evaluate("(()=>{const r=document.querySelector('#rt-bar .rt-value')"
                                       ".getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
            cx, cy = 120, by

            async def touch_ids(kind, pts):
                await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [
                    {"x": x, "y": y, "id": i} for i, x, y in pts]})

            await touch_ids("touchStart", [(0, cx, cy)])
            await touch_ids("touchStart", [(0, cx, cy), (1, bx, by)])
            for k in range(1, 5):
                await touch_ids("touchMove", [(0, cx - 10 * k, cy - 10 * k), (1, bx + 5 * k, by + 10 * k)])
            await touch_ids("touchEnd", [(0, cx - 40, cy - 40)])  # the bar's finger up, the card's still down
            await touch_ids("touchEnd", [])  # then the card's: its touchend goes to the card
            await pg.wait_for_timeout(80)
            font = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            sizes = [m for m in await pg.evaluate("msgs") if m.startswith("rt_rwkv:size:")]
            check("a pinch with one finger on the card, the bar's lifted first: grew",
                  font not in ("", "12px"), font)
            check("and its size is saved", sizes == [f"rt_rwkv:size:{font[:-2]}"], (sizes, font))
            rx, ry = await pg.evaluate("(()=>{const r=document.querySelector('#rt-bar .rt-value')"
                                       ".getBoundingClientRect();return [r.left+r.width/2,r.top+r.height/2]})()")
            await touch_ids("touchStart", [(5, rx, ry)])
            for k in range(1, 6):
                await touch_ids("touchMove", [(5, rx - 30 * k, ry)])
            await touch_ids("touchEnd", [])
            await pg.wait_for_timeout(80)
            placed = [m for m in await pg.evaluate("msgs") if m.startswith("rt_rwkv:place:")]
            check("and a one-finger drag works after it", bool(placed), await pg.evaluate("msgs"))
            await pg.context.close()

        for size, region, name in ((LANDSCAPE, "right-column", "landscape box"), (PORTRAIT, "bottom-center", "strip")):
            store.clear()
            rtconfig._cache = None
            conf = dict(rtbar.display_conf(conf_now()), bar_region=region, bar_region_landscape=region, bar_progress=True)
            if size is LANDSCAPE:  # (all seven, with -88's Settings button, fill the height before the pinch)
                conf["bar_fields"] = ["elapsed", "remaining", "eta", "done"]
            pg = await new_page(browser, size, conf, safe=59 if size is LANDSCAPE else 0,
                                orientation=90 if size is LANDSCAPE else 0)
            await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[[p[0],p[1]],[p[0]+20,p[1]]]);"
                              "for (var i=1;i<=12;i++) touch('touchmove',[[p[0]-10*i,p[1]],[p[0]+20+10*i,p[1]]]);"
                              "touch('touchend',[]);})()")
            await pg.wait_for_timeout(100)
            box = await pg.evaluate(BOX)
            font = await pg.evaluate("document.getElementById('rt-bar').style.getPropertyValue('--rt-font')")
            check(f"pinched wide open ({name}): grew", font not in ("", "12px"), font)
            check(f"pinched wide open ({name}): still on the screen, 8 px in",
                  box["l"] >= 7.5 and box["r"] <= box["vw"] - 7.5 and box["t"] >= 7.5 and box["b"] <= box["vh"] - 7.5,
                  (font, box))
            await pg.context.close()

        # -- a one-line bar too wide for the screen wraps inside the border; one that fits is as before
        for region in ("bottom-center", "bottom-right", "top-center"):
            store.clear()
            rtconfig._cache = None
            conf = dict(rtbar.display_conf(conf_now()), bar_region=region, bar_progress=True)
            pg = await new_page(browser, PORTRAIT, conf)
            box = await pg.evaluate(BOX)
            pad = await pg.evaluate("parseFloat(getComputedStyle(document.body)['padding' + "
                                    f"('{region}'.indexOf('top') === 0 ? 'Top' : 'Bottom')])")
            check(f"seven fields, {region}: within 8 px of each side", box["l"] >= 7.5 and box["r"] <= box["vw"] - 7.5,
                  box)
            check(f"seven fields, {region}: 8 px from its end",
                  abs((box["t"] if region.startswith("top") else box["vh"] - box["b"]) - 8) < 0.6, box)
            check(f"seven fields, {region}: the card keeps clear of all of it", pad >= box["h"] + 8 - 0.5,
                  (pad, box["h"]))
            await pg.context.close()
        conf = dict(rtbar.display_conf(conf_now()), bar_region="bottom-right", bar_fields=["elapsed", "remaining", "done"])
        pg = await new_page(browser, PORTRAIT, conf)
        box = await pg.evaluate(BOX)
        check("three fields: still one line at the bottom-right, 8 px in",
              box["h"] < 30 and abs(box["vw"] - box["r"] - 8) < 0.6 and abs(box["vh"] - box["b"] - 8) < 0.6, box)
        await pg.context.close()

        # -- polish (-69): the icons end the last line of a wrapped strip; a fingertip's room to tap them;
        # no sticky hover; the panel's own edge 8 px from the side and the end; a finger on the text lands
        # on an element that stays
        conf = dict(rtbar.display_conf(conf_now()), bar_region="bottom-center")
        pg = await new_page(browser, PORTRAIT, conf)
        lines = await pg.evaluate("""(()=>{const f=[...document.querySelectorAll('#rt-bar .rt-field')].map(e=>e.getBoundingClientRect()),
            b=document.querySelector('#rt-bar .rt-btn').getBoundingClientRect(), last=f[f.length-1];
            return {tops:[...new Set(f.map(r=>Math.round(r.top)))].length, by:(b.top+b.bottom)/2, lt:last.top, lb:last.bottom}})()""")
        check("seven fields wrapped: the button on the last line of fields, not a line of its own",
              lines["tops"] == 2 and lines["lt"] <= lines["by"] <= lines["lb"], lines)
        btns = await pg.evaluate("""[...document.querySelectorAll('#rt-bar .rt-btn')].map(e=>{const r=e.getBoundingClientRect(),
            s=getComputedStyle(e,'::before'); return [r.width-2*parseFloat(s.left), r.height-2*parseFloat(s.top)]})""")
        check("one button, Settings, with a fingertip's room to tap (at least 28 px)", len(btns) == 1
              and all(b[0] >= 28 and b[1] >= 28 for b in btns), btns)
        hover = await pg.evaluate("""[...document.styleSheets].flatMap(s=>[...s.cssRules]).filter(r=>r.selectorText&&
            r.selectorText.indexOf('rt-btn:hover')>=0).length""")
        check("no hover that sticks after a tap (only where there is a pointer)", hover == 0, hover)
        hit = await pg.evaluate("(()=>{var p=mid(), e=document.elementFromPoint(p[0],p[1]); return e && e.className})()")
        check("a finger on a strip's text lands on its row (not on text that is written again)", hit == "rt-row rt-drag", hit)
        await pg.context.close()
        for vpos, end in ((50, None), (5, "t"), (95, "b")):
            conf = dict(rtbar.display_conf(conf_now()), bar_region="right-column", column_vertical=vpos,
                        column_background=True, bar_progress=True)
            pg = await new_page(browser, PORTRAIT, conf)
            await pg.wait_for_timeout(60)
            row = await pg.evaluate("(()=>{const r=document.querySelector('#rt-bar .rt-row').getBoundingClientRect();"
                                    "return {r:innerWidth-r.right,t:r.top,b:innerHeight-r.bottom}})()")
            ok = abs(row["r"] - 8) < 0.6 and (end is None or abs(row[end] - 8) < 0.6)
            check(f"panel at {vpos}%: its own edge 8 px from the side{' and the end' if end else ''}", ok, row)
            if vpos == 50:
                hit = await pg.evaluate("(()=>{var p=mid(), e=document.elementFromPoint(p[0],p[1]); return e && e.className})()")
                check("a finger on a stacked box's text lands on its fields", hit == "rt-fields", hit)
            await pg.context.close()

        # -- the dashboard on a phone (-69 polish): 16 px from the sides and inside its cards, as the kit's
        # pages; a table spans its card, and a wide one still scrolls sideways
        from rt_rwkv.dashboard import page as D, parts
        narrow = '<table class="t"><tr><th>Deck</th><th class="num">Cards</th></tr><tr><td>A</td><td class="num">7</td></tr></table>'
        # (-70: wide by its values; long headers now wrap before a table scrolls, t70_rt)
        wide = ('<table class="t"><tr>' + "".join(f'<th class="num">Column number {i}</th>' for i in range(6)) + "</tr><tr>" +
                "".join(f'<td class="num">{i} 000 000 000</td>' for i in range(6)) + "</tr></table>")
        pg = await browser.new_page(viewport={"width": PORTRAIT[0], "height": PORTRAIT[1]})
        await pg.set_content(f"<html><head><style>{D.styles()}</style></head><body><nav></nav><main>"
                             f"<div class='tab on'>{parts.card('Narrow', narrow)}{parts.card('Wide', wide)}</div></main></body></html>")
        m = await pg.evaluate("""(()=>{const c=document.querySelector('.card').getBoundingClientRect(),
            h=document.querySelector('.card h2').getBoundingClientRect(), t=[...document.querySelectorAll('table.t')],
            th=t[0].querySelector('th').getBoundingClientRect(), b=t[0].querySelector('tbody').getBoundingClientRect();
            return {card:c.left, title:h.left-c.left, th:th.left-c.left, span:b.width, inner:t[0].clientWidth,
                    wide:t[1].scrollWidth > t[1].clientWidth + 50}})()""")
        check("dashboard on a phone: cards 16 px from the side, their text 16 px in, a table's too",
              m["card"] == 16 and m["title"] == 16 and m["th"] == 16, m)
        check("dashboard on a phone: a table spans its card; a wide one scrolls sideways",
              abs(m["span"] - m["inner"]) < 1 and m["wide"], m)
        await pg.close()

        # -- the home screen's buttons (-69 polish): no hover that sticks on a touch screen, a fingertip's room
        # there, laid out as with a mouse
        home = homebuttons.html(dict(conf_now(), home_button_items=["dashboard", "newsession"]))
        where = {}
        for kind, opts in (("mouse", {}), ("touch", {"is_mobile": True, "has_touch": True})):
            ctx = await browser.new_context(viewport={"width": PORTRAIT[0], "height": PORTRAIT[1]}, **opts)
            pg = await ctx.new_page()
            await pg.set_content(f"<html><head><meta name=viewport content='width=device-width'></head><body>{home}</body></html>")
            where[kind] = await pg.evaluate("""(()=>({icons:[...document.querySelectorAll('.rt-home-btn svg')].map(e=>{
                const r=e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top)]}),
                room:[...document.querySelectorAll('.rt-home-btn')].map(e=>Math.round(Math.min(e.getBoundingClientRect().width,
                e.getBoundingClientRect().height))), hover: matchMedia('(hover: hover)').matches,
                sticky:[...document.styleSheets].flatMap(s=>[...s.cssRules]).filter(r=>r.selectorText&&r.selectorText.indexOf(':hover')>=0).length}))()""")
            await ctx.close()
        check("home buttons: no hover rule that sticks after a tap", where["mouse"]["sticky"] == 0, where["mouse"])
        check("home buttons on a touch screen: a fingertip's room (at least 30 px)",
              not where["touch"]["hover"] and min(where["touch"]["room"]) >= 30, where["touch"])
        check("home buttons on a touch screen: laid out as with a mouse", where["touch"]["icons"] == where["mouse"]["icons"],
              (where["touch"]["icons"], where["mouse"]["icons"]))

        # -- -60's quiet tick: nothing written to the page while nothing changes (padBody too)
        conf = dict(rtbar.display_conf(conf_now()), bar_region="bottom-center", bar_fields=["elapsed", "remaining", "card", "done"])
        pg = await new_page(browser, PORTRAIT, conf)
        await pg.evaluate("window.__mut=0; new MutationObserver(function(m){window.__mut+=m.length;})"
                          ".observe(document.documentElement,{subtree:true,attributes:true,childList:true,characterData:true});"
                          "var _st=window.setTimeout; window.setTimeout=function(f,ms){window.__ms=ms; return _st(f,ms);};")
        await card(pg, conf)
        await pg.wait_for_timeout(300)
        m0 = await pg.evaluate("window.__mut")
        await pg.wait_for_timeout(4200)
        m1, ms = await pg.evaluate("[window.__mut, window.__ms]")
        check("quiet: no writes to the page between ticks", m1 == m0, (m0, m1))
        check("quiet: the tick slowed to 5 s", ms == 5000, ms)
        await pg.context.close()
        await browser.close()


asyncio.run(web())

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
