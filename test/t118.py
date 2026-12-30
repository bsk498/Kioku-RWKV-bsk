"""-118: what the top bar's pill can show, narrower menus, and where ⋯ in the answer bar answers a tap (‹ › in the editor: t117.py).
Needs KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t118.py
"""
import asyncio
import json
import os
import sys
import time

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paths  # noqa: E402

FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import pages45  # noqa: E402
import screens84 as scr84  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import todaypill  # noqa: E402
from kioku.custom.ui import look, menupanel  # noqa: E402
from kioku.custom.usage import choices, monitor, readings, readout, usagepop  # noqa: E402

# --- the pill --------------------------------------------------------------------------------------------------
m = monitor.monitor


def reading(**k):
    s = readings.Sample(time.time(), 12.0, 431.6, 0.83, False, False, 0)
    for name, val in k.items():
        setattr(s, name, val)
    m.fast.clear()
    m.fast.append(s)


m.drain_estimate = lambda: (20.0, True)
WANT = {"cpu": "12%", "drain": "20%/h", "level": "83%", "left": "4 h", "mem": "432 MB", "heat": "Normal"}  # (two and three: t122.py)
check("every choice has its text here", set(WANT) == set(choices.BAR_CHOICES) - {"", *todaypill.MODES})  # (those: t119.py)
for mode, text in WANT.items():
    kit.config.save({"usage_bar": mode, "usage_pill": True})
    reading()
    check(f"pill: {mode}", readout.bar_text() == text, readout.bar_text())
    reading(cpu=None, mem=None, level=None, thermal=None)
    check(f"pill: {mode}, nothing read yet", readout.bar_text() and "None" not in readout.bar_html(), readout.bar_html())
    reading(charging=True)
    check(f"pill: {mode}, charging", (readout.CHARGING in readout.bar_text()) == (mode in ("drain", "left")), readout.bar_text())
kit.config.save({"usage_bar": "heat"})
levels = []
for t in range(4):
    reading(thermal=t)
    levels.append(readout._load())
check("pill: amber and red for a hot phone", levels == [0, 0, 1, 2], levels)
check("the drop-down's list offers them all", [r[0] for r in usagepop.rows()[0][1]] == list(choices.BAR_CHOICES.values()))
kit.config.save({"usage_bar": ""})

# --- menus -----------------------------------------------------------------------------------------------------
from aqt.qt import QApplication, QMenu, QWidget  # noqa: E402
from kioku.custom.ui import menus  # noqa: E402

app = QApplication.instance()
host = QWidget()
host.show()


def width(names, **props):
    menu = QMenu(host)
    app.setStyleSheet(menus._style(""))
    for n in names:
        menu.addAction(n)
    for k, v in props.items():
        menu.setProperty(k, v)
    menupanel.dress(menu)
    menu.ensurePolished()
    w = menu.sizeHint().width() - 2 * look.SHADOW
    rows = max(menu.fontMetrics().horizontalAdvance(n) for n in names)
    menu.deleteLater()
    return w, rows


SHORT, LONG = ["Edit", "Bury Card", "Info"], ["Previous Card Information", "Edit"]
new = width(SHORT), width(SHORT, kcIcons=True), width(LONG)
was = look.LEAST, look.END, look.END_ICON
look.LEAST, look.END, look.END_ICON = 186, 38, 50
old = width(SHORT), width(SHORT, kcIcons=True), width(LONG)
look.LEAST, look.END, look.END_ICON = was
print("     widths (short, with symbols, long):", [w for w, _ in old], "->", [w for w, _ in new])
check("menus: narrower", all(n[0] < o[0] for n, o in zip(new, old)))
check("menus: a long row still has its room", new[2][0] >= new[2][1] + 12 + look.END, new[2])


if os.environ.get("KC_SHOTS"):
    app.setStyleSheet(menus._style(""))  # (the widths as they are now)
    pic = QMenu(host)
    for n in ("Edit", "Flag Card\t›", "Bury Card", "Previous Card Info"):
        pic.addAction(n)
    pic.setProperty("kcIcons", True)
    menupanel.dress(pic)
    menupanel.mark_rows(pic)
    pic.popup(host.mapToGlobal(host.rect().topLeft()))
    env.settle(3)
    pic.grab().save(os.path.join(os.environ["KC_SHOTS"], "menu.png"))
    pic.hide()

# --- ⋯ in the answer bar -----------------------------------------------------------------------------------------
HIT = """() => {
  const b = document.getElementById('kc-more'); if (!b) return null;
  const r = b.getBoundingClientRect(), i = b.querySelector('svg').getBoundingClientRect(), y = (r.top + r.bottom) / 2;
  let from = null, to = null;
  for (let x = 0; x < innerWidth; x++) { const e = document.elementFromPoint(x, y); if (e && e.closest('#kc-more')) { from = from ?? x; to = x + 1; } }
  const ease = [...document.querySelectorAll('#middle button')].map(e => { const q = e.getBoundingClientRect();
    return [.02, .5, .98].every(f => { const at = document.elementFromPoint(q.left + q.width * f, q.top + q.height / 2); return at && e.contains(at); }); });
  const ed = document.getElementById('kc-edit'), q = ed.getBoundingClientRect(), t = document.elementFromPoint(q.left + q.width / 2, q.top + q.height / 2);
  return {tap: to - from, icon: i.left + i.width / 2, end: innerWidth - to, ease: ease.every(Boolean), n: ease.length, edit: !!(t && t.closest('#kc-edit'))};
}"""


async def bars():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await paths.launch(p)
        for style in ("capsule", "classic"):
            for places in ({}, {"pos_edit": "right"}, {"pos_more": "left"}):
                kit.config.save({"bar_style": style, "pos_edit": "left", "pos_more": "right", **places})
                html = scr84.Screens(False, dict(kit.config.settings())).answer_bar()
                for w, h in ((440, 140), (956, 90)):
                    pg = await b.new_page(viewport={"width": w, "height": h})
                    await pg.set_content(html)
                    await pg.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
                    await pg.evaluate(f"showAnswer({json.dumps(pages45.answer_buttons())})")
                    await pg.wait_for_timeout(250)
                    got = await pg.evaluate(HIT)
                    name = f"⋯: {style}, {w} wide, {places or 'usual places'}"
                    check(name, got and got["tap"] >= 44 and got["ease"] and got["n"] == 4 and got["edit"], got)
                    print("    ", got)
                    if os.environ.get("KC_SHOTS"):
                        await pg.screenshot(path=os.path.join(os.environ["KC_SHOTS"], f"bar-{style}-{w}-{len(places) and list(places)[0]}.png"))
                    await pg.close()
        await b.close()


asyncio.run(bars())
print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
