"""-85: Bar Style (bars.py), the previews (lookpreview.py), the background palette, the early
battery number (monitor.py), RWKV's drop-down (rwkvpop.py), Remaining Time's settings (rtpages.py)
and its box dropped anywhere (web/bar.js), menus and Back on the first tap (menutouch.py,
backtap.py, slides.Slide), scrolling that draws only what moved in (scrolling.solid) and -84's settings
as -85's (migrate.run). Overlaps are t85_overlap.py's.
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the box.

    python3 t85.py
"""
import asyncio
import json
import os
import re
import sys
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "addons")]
import paths  # noqa: E402
import rtaddon  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False, settings={})
import aqt  # noqa: E402
from aqt.qt import (  # noqa: E402
    QApplication, QEvent, QLabel, QMouseEvent, QPoint, QPointF, Qt, QWidget,
)
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import barpages, barstyle
from kioku.custom.review import bottombar
from kioku.custom.rwkv import rtpages, rwkvpop, rwkvprefs
from kioku.custom.settings import lookpreview, migrate
from kioku.custom.settings.phone import SECTIONS
from kioku.custom.ui import menus, slides
from kioku.custom.usage import monitor as mon, readings

LEFT, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
mw = env.mw


def press_release(widget, at, wait=0):
    """A finger's tap, through the widget's window as iOS sends it."""
    host = widget.window().windowHandle() or widget.window()
    at = widget.mapTo(widget.window(), at)
    QTest.mousePress(host, LEFT, NONE, at)
    QTest.mouseRelease(host, LEFT, NONE, at)
    if wait:
        QTest.qWait(wait)


# --- Bar Style: one choice for both bars --------------------------------------------------------
for style in ("capsule", "classic"):
    kit.config.save({"bar_style": style})
    cls = barpages.classes()
    check(f"{style}: the class both bars read", cls["kc-caps"] == (style == "capsule"), cls)
kit.config.save({"bar_style": "capsule", "topbar": False})
check("a capsule only with both bars the kit's: no half-old, half-new", not barstyle.capsule())
kit.config.save({"topbar": True})
check("dark gray unless chosen otherwise", kit.config.DEFAULTS["bar_tint"] == "gray" and barstyle.tint() == "gray")
light, dark = barstyle.fill(False), barstyle.fill(True)
grey = [int(light[i:i + 2], 16) for i in (1, 3, 5)]
check("... a gray, dark over a light card", max(grey) - min(grey) < 12 and max(grey) < 110, light)
kit.config.save({"bar_tint": "slate"})
check("slate as a choice", barstyle.fill(False) != light and barpages.classes()["kc-slate"])
kit.config.save({"bar_tint": "gray"})

# --- -84's settings as -85's --------------------------------------------------------------------
real_stored = kit.config.stored_settings
for old, want in (({"slate": True, "day_glow": False}, {"page_tint": "plain"}), ({"topbar": True}, {})):
    saved = {}
    migrate.stored_settings, keep, migrate.save = lambda o=old: {**o, **saved}, migrate.save, saved.update
    try:
        migrate.run()
    finally:
        migrate.stored_settings, migrate.save = real_stored, keep
    check(f"from -84 {old}: capsules, ⋯ back on the card, dark gray and not Slate",
          saved.get("bar_style") == "capsule" and saved.get("tools_overlay") is True and "bar_tint" not in saved
          and all(saved.get(k) == v for k, v in want.items()) and ("page_tint" in saved) == bool(want), saved)
saved = {}
migrate.stored_settings, keep, migrate.save = lambda: {"bar_style": "classic", "tools_overlay": False}, migrate.save, saved.update
migrate.run()
migrate.stored_settings, migrate.save = real_stored, keep
check("a later start leaves what was chosen", not {"bar_style", "tools_overlay", "page_tint", "bar_tint"} & set(saved), saved)

# --- the battery number, early -----------------------------------------------------------------
now = time.time()


def minutes(m, *levels):
    m.minutes.clear()
    m.fast.clear()
    for i, level in enumerate(levels):
        m.minutes.append(readings.Sample(now - (len(levels) - 1 - i) * 60, 5, 200, level, False, False, 0))


m = mon.Monitor()
kit.config.save({"drain_last": None})
minutes(m, .80, .80)
check("first use ever: nothing to show yet", m.drain_estimate() == (None, False), m.drain_estimate())
minutes(m, .80, .80, .80, .79)
got, exact = m.drain_estimate()
check("... a number from the first 1 % (about 3 minutes; 10 and 2 % before)", got and not exact and got <= 100, (got, exact))
kit.config.save({"drain_last": 12.0})
minutes(m, .80, .80)
check("after that: the last session's at once, as an estimate", m.drain_estimate() == (12.0, False), m.drain_estimate())
minutes(m, .80, .80, .80, .79)
got, exact = m.drain_estimate()
check("... pulled towards this one's by each 1 %", 12 < got < 20 and not exact, (got, exact))
minutes(m, *[.80 - .01 * (i // 4) for i in range(17)])
got, exact = m.drain_estimate()
check("... and measured once it can be", exact and 10 < got < 20, (got, exact))
m.minutes.append(readings.Sample(now, 5, 200, .9, True, False, 0))
check("charging: no number", m.drain_estimate()[0] is None, m.drain_estimate())

# --- RWKV's drop-down ---------------------------------------------------------------------------
opened = []
mw.rwkv_dashboard = types.SimpleNamespace(
    open=lambda: opened.append(1), monitor=types.SimpleNamespace(current=("ready", "Ready")))
from kioku.custom.rwkv import rwkvlive  # noqa: E402

rwkvlive.open_page = lambda: opened.append(1)  # (-98: RWKV's page in Settings, t98.py; the fork's window up to -97)
real_mw, aqt.mw = aqt.mw, mw
names = [r[0] for r in rwkvpop.figures()]
check("RWKV: four figures", names[:3] == ["This Card", "Recall Today", "Answered Today"] and len(names) == 4, names)
menu = rwkvpop._build(mw)
menu._kc_fill()
text = " ".join(w.text() for w in menu.findChildren(QLabel))
check("... its state, and a row to RWKV's page", "Ready" in text
      and [a.text() for a in menu.actions() if a.text()] == ["RWKV Details…"], text[:200])
menu.actions()[-1].trigger()
check("... which opens it", opened == [1], opened)
kit.config.save({"rwkv_drop": False})
rwkvpop.show()
check("switched off: a tap opens RWKV's page at once", opened == [1, 1], opened)
kit.config.save({"rwkv_drop": True})
bar = types.SimpleNamespace(link_handlers={"rwkv": lambda: None})
rwkvpop._links([], bar)
check("the link in the top bar shows the drop-down", bar.link_handlers["rwkv"] is rwkvpop.show)
menu.deleteLater()

# --- menus: every tap counts, also twice in one place -------------------------------------------
hits = []
menus.show(mw, [("First", [("a", lambda: hits.append("a")), ("b", lambda: hits.append("b"))]),
                ("Second", lambda: hits.append("second"))], QPoint(40, 60))
QTest.qWait(80)
deep = []
for _i in range(6):  # into First, Back, into First, ... each in the same place
    menu = QApplication.activePopupWidget()
    if menu is None:
        break
    deep.append(menu.actions()[0].text())
    press_release(menu, menu.actionGeometry(menu.actions()[0]).center(), 40)
check("a menu's list and its Back, six taps in one place: six steps",
      len(deep) == 6 and all(a != b for a, b in zip(deep, deep[1:])), deep)
menu = QApplication.activePopupWidget()
if menu is not None:
    press_release(menu, menu.actionGeometry(menu.actions()[-1]).center(), 80)
check("... then a row runs once, and the menu closes", hits == ["second"] and QApplication.activePopupWidget() is None, hits)

menus.show(mw, [(f"Row {i}", lambda i=i: hits.append(i)) for i in range(40)], QPoint(40, 60))
QTest.qWait(80)
menu = QApplication.activePopupWidget()
touch = menu._kc_touch
hits.clear()
host = menu.windowHandle()
QTest.mousePress(host, LEFT, NONE, QPoint(120, 400))
seen = []
for i in range(1, 13):
    y = 400 - 5 * i
    QApplication.sendEvent(menu, QMouseEvent(QEvent.Type.MouseMove, QPointF(120, y), QPointF(menu.mapToGlobal(QPoint(120, y))),
                                             Qt.MouseButton.NoButton, LEFT, NONE))
    seen.append(touch.offset)
steps = [b - a for a, b in zip(seen, seen[1:])]
check("a long menu follows the finger, not a row at a time", seen[-1] > 30 and max(steps) <= 12, seen)
QTest.mouseRelease(host, LEFT, NONE, QPoint(120, 340))
QTest.qWait(60)
check("... and the drag runs no row", hits == [] and QApplication.activePopupWidget() is menu, hits)
menu.close()
env.settle()

# --- the pages: previews, palette, Remaining Time, Back ----------------------------------------
store = {}
mw.addonManager = types.SimpleNamespace(
    getConfig=lambda name: store.get(name), writeConfig=lambda name, conf: store.update({name: conf}),
    addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)})
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
told = []
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: told.append(changed),
                                      dashboard=types.SimpleNamespace(show=lambda: None))
prefs = env.preferences()
nav, phone = prefs.kioku_nav, prefs.kioku_phone
order = list(SECTIONS)
check("the Answer Bar's page right below the Top Bar's", order.index("Answer Bar") == order.index("Top Bar") + 1, order)
check("one Appearance page first", order[0] == "Appearance", order)


def row_texts(page):
    return [w.text() for w in page.scroll.widget().findChildren(QLabel) if w.text()]


page = phone.page_for("Appearance")
got = " ".join(row_texts(page))
check("style, colors and background together on it", all(k in phone.widgets for k in ("bar_style", "bar_tint", "page_tint", "accent")), got[:300])
look = page.outer.findChildren(lookpreview.LookPreview)
check("its live preview", len(look) == 1)


def shot(widget):
    widget.resize(360, max(120, widget.height()))
    return widget.grab().toImage()


if look:
    shot(look[0])
    first = shot(look[0])
    for key, v, w in (("bar_style", "classic", "capsule"), ("bar_tint", "slate", "gray"), ("page_tint", "plain", None)):
        was = kit.config.settings()[key]
        kit.config.save({key: v})
        look[0].refresh()
        check(f"... draws {key} {v} as it is", shot(look[0]) != first)
        kit.config.save({key: was})
    look[0].refresh()
    check("... and back", shot(look[0]) == first)

answer = phone.page_for("Answer Bar")
strips = (getattr(answer, "outer", None) or answer.scroll).findChildren(lookpreview.BarPreview)
check("the Answer Bar's page: one preview of the bar", len(strips) == 1, len(strips))
if strips:
    nav.open(getattr(answer, "outer", None) or answer.scroll, "Answer Bar")
    env.settle()
    a = shot(strips[0])
    kit.config.save({"bar_style": "classic"})
    strips[0].refresh()
    check("... drawn in the style in use, not always the old bar", shot(strips[0]) != a)
    kit.config.save({"bar_style": "capsule"})
    shown = strips[0].isVisible()
    phone.changed("bottombar", False)
    env.settle()
    check("... gone while the Answer Bar is off", shown and not strips[0].isVisible(), (shown, strips[0].isVisible()))
    phone.changed("bottombar", True)
    env.settle()
    check("... back with it", strips[0].isVisible())
    nav.back()
    env.settle()

# Back: the first tap, also beside the chevron and during the slide
kit.config.save({"slide_pages": True})
nav.open(phone.scroll)
QTest.qWait(400)
depth = len(nav.stack)
phone.go("Top Bar")
QTest.qWait(40)
sliding = slides.Slide._running is not None
nav_bar, button = nav.bar.widget, nav.bar.back
press_release(button, QPoint(6, button.height() // 2))
env.settle()
check("Back tapped while the page still slides in: goes back", sliding and len(nav.stack) == depth, (sliding, len(nav.stack), depth))
QTest.qWait(400)
phone.go("Top Bar")
QTest.qWait(400)
press_release(nav_bar, QPoint(min(70, button.geometry().right() + 14), nav_bar.height() - 4))
env.settle()
check("... tapped a little off the chevron: goes back", len(nav.stack) == depth, (len(nav.stack), depth))
QTest.qWait(400)
phone.go("Top Bar")
QTest.qWait(400)
press_release(nav_bar, QPoint(nav_bar.width() - 30, nav_bar.height() // 2))
env.settle()
check("... the bar's other end isn't Back", len(nav.stack) == depth + 1, (len(nav.stack), depth))
nav.back()
QTest.qWait(400)
kit.config.save({"slide_pages": False})

# scrolling draws the strip that came in, not every row again
page = phone.page_for("Appearance")
nav.open(page.outer, "Appearance")
env.settle()


class Painted(__import__("aqt.qt", fromlist=["QObject"]).QObject):
    n = 0

    def eventFilter(self, obj, event):  # noqa: N802
        if event.type() == QEvent.Type.Paint:
            Painted.n += 1
        return False


bar_ = page.scroll.verticalScrollBar()
rows = [w for w in page.scroll.widget().findChildren(QWidget) if w.isVisible()]
counter = Painted()
for w in rows:
    w.installEventFilter(counter)
Painted.n = 0
steps = 0
for v in range(0, min(200, bar_.maximum()), 10):
    bar_.setValue(v)
    env.settle()
    steps += 1
each = Painted.n / max(1, steps)
check(f"a scroll step draws few of the page's {len(rows)} widgets ({each:.1f} a step)", steps > 5 and each < len(rows) / 4, each)
for w in rows:
    w.removeEventFilter(counter)
nav.back()
env.settle()

# Remaining Time's settings
rows_ = nav.remaining_time
t = time.perf_counter()
rows_.open()
env.settle()
first_ms = (time.perf_counter() - t) * 1000
pages = rows_.pages
page = pages.page
got = " ".join(row_texts(page))
check("Remaining Time: one page", all(w in got for w in ("Show on Cards", "Fields", "Text Size", "Position", "Daily Goal")), got[:400])
nav.back()
env.settle()
t = time.perf_counter()
rows_.open()
env.settle()
again_ms = (time.perf_counter() - t) * 1000
check(f"... kept between openings ({first_ms:.0f} ms, then {again_ms:.0f})", pages.page is page)
fields0 = list(pages.conf["bar_fields"])
pages.open_fields()
env.settle()
extra = next(k for k in rtpages.FIELDS if k not in fields0)
name = rtpages.FIELDS[extra][0]
row = next(w for w in pages.fields.scroll.widget().findChildren(QWidget)
           if hasattr(w, "clicked") and w.accessibleName() == name)
for want in (True, False, True):
    press_release(row, QPoint(60, row.height() // 2))
    env.settle()
    check(f"a field's row, one tap: {'on' if want else 'off'}", (extra in pages.conf["bar_fields"]) == want, pages.conf["bar_fields"])
pages.commit()
saved_fields = rt_rwkv.config.get()["bar_fields"]
check("... saved, and the add-on told", extra in saved_fields and {"bar_fields"} in told, (saved_fields, told))
order_ = pages.order
keys = list(pages.conf["bar_fields"])
row_h = order_.height() / len(keys)
if order_._begin(order_.width() - 30, row_h * .5):
    for i in range(1, 9):
        order_._move(row_h * (.5 + 2.2 * i / 8))
    order_._end()
env.settle()
moved = pages.conf["bar_fields"]
check("the order by dragging a line", moved[0] == keys[1] and moved.index(keys[0]) == 2 and sorted(moved) == sorted(keys), (keys, moved))
nav.back()
env.settle()
pages.set({"bar_region": "right-column", "column_vertical": 95})
pages.commit()
check("a place saved for the box", rt_rwkv.config.get()["bar_region"] == "right-column"
      and rtpages.place_of("right-column", 95) == "br")
old = dict(pages.rt.config.get())
older = types.SimpleNamespace(get=lambda: {k: v for k, v in old.items() if k not in ("bar_snap", "bar_x", "bar_x_landscape")},
                              save=lambda conf: None, DEFAULTS=old)
trial = rtpages.Pages(nav, types.SimpleNamespace(config=older, addon=rt_rwkv.addon))
made = trial.build()
check("an add-on from before -85: the page without what it can't do", "Snap to the Edges" not in row_texts(made)
      and "Text Size" in row_texts(made))
made.outer.deleteLater()
prefs.close()
env.settle()


# --- the box dropped anywhere (bar.js) -----------------------------------------------------------
async def box():
    from playwright.async_api import async_playwright

    web = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
    text = {n: open(os.path.join(web, n), encoding="utf-8").read() for n in ("web/bar.css", "config.json")}
    base = {**json.loads(text["config.json"]), "bar_region": "right-column", "column_vertical": 50}
    drag = """async ([x, y, conf]) => {
      const now = Date.now() / 1000;
      rtBar.hide(); window.sent = [];
      rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9, done: 96, counts: [12, 3, 148],
        card_shown_at: now - 4, segments: [[10, 'rev', 3]], pace: 9.4, retention: .91, pred: .88}, {...conf});
      const row = document.querySelector('.rt-row'), r = row.getBoundingClientRect();
      const fx = r.left + r.width / 2, fy = r.top + r.height / 2;
      const fire = (type, px, py) => { const e = new Event(type, {bubbles: true, cancelable: true});
        e.touches = type === 'touchend' ? [] : [{clientX: px, clientY: py}]; e.changedTouches = [{clientX: px, clientY: py}];
        row.dispatchEvent(e); };
      fire('touchstart', fx, fy);
      for (let i = 1; i <= 8; i++) fire('touchmove', fx + (x - fx) * i / 8, fy + (y - fy) * i / 8);
      fire('touchend', x, y);
      for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
      const b = document.querySelector('.rt-row').getBoundingClientRect();
      return {box: [b.left, b.top, b.right, b.bottom].map(Math.round), sent: window.sent.map(s => JSON.parse(s.slice(14)))[0]};
    }"""
    async with async_playwright() as p:
        browser = await paths.launch(p)
        for w, h in ((462, 780), (1002, 400), (965, 1200)):
            ctx = await browser.new_context(viewport={"width": w, "height": h})
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.set_content("<html><head></head><body class='card'><div id=qa>Card</div></body></html>")
            await pg.evaluate("window.pycmd = m => { (window.sent = window.sent || []).push(m); }")
            await pg.add_style_tag(content=text["web/bar.css"])
            await pg.evaluate(rtaddon.bar_js(web))
            label, land = f"{w}x{h}", w > h
            here = (int(w * .42), int(h * .5))
            got = await pg.evaluate(drag, [*here, base])
            b = got["box"]
            mid = ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)
            inside = b[0] >= 7 and b[1] >= 7 and b[2] <= w - 7 and b[3] <= h - 7
            check(f"{label}: let go in the middle of the card, the box stays there", got["sent"]["region"] == "free-column"
                  and abs(mid[0] - here[0]) < 12 and abs(mid[1] - here[1]) < 14 and inside, got)
            check(f"{label}: ... kept for this way of holding the phone", got["sent"]["land"] == land and got["sent"]["x"] is not None, got)
            got = await pg.evaluate(drag, [*here, {**base, "bar_snap": True}])
            check(f"{label}: Snap to the Edges on: to the nearest side", got["sent"]["region"] == "left-column", got)
            got = await pg.evaluate(drag, [w - 14, h - 14, base])
            check(f"{label}: in the corner: the corner", got["sent"]["region"] == "right-column" and got["sent"]["vpos"] >= 90
                  and got["box"][3] <= h - 7 and got["box"][3] >= h - 20, got)
            check(f"{label}: no script error", not errs, errs)
            await ctx.close()
        await browser.close()


asyncio.run(box())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
