"""-90: a long menu of Anki's own (the review ⋯ menu) follows the finger from its first opening (menus.py,
menutouch.attach), and the top capsule: round ends at every height, and a page that says how much room it takes
(web/bars/topsize.js). Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the bar.

    python3 t90.py
"""
import asyncio
import os
import sys
import types

sys.argv = [sys.argv[0]]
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


env = ui39.Env(night=False, settings={})
import aqt  # noqa: E402
from aqt.qt import QApplication, QEvent, QMenu, QMouseEvent, QPoint, QPointF, QRect, Qt, QTimer, QWidget  # noqa: E402

from kioku.custom.core import pages as kit_pages  # noqa: E402
from kioku.custom.review import cardtext  # noqa: E402
from kioku.custom.ui import menupanel, menuplace, menus, menutouch  # noqa: E402

menus._wrap_menus()
kind = QEvent.Type
ROOM = QRect(59, 0, 734, 372)
real_safe = menuplace.safe_rect
menuplace.safe_rect = lambda: ROOM  # (the phone on its side)


def send(menu, what, x, y):
    up = Qt.MouseButton.NoButton if what == kind.MouseButtonRelease else Qt.MouseButton.LeftButton
    QApplication.sendEvent(menu, QMouseEvent(what, QPointF(x, y), QPointF(menu.mapToGlobal(QPoint(int(x), int(y)))),
                                             Qt.MouseButton.LeftButton, up, Qt.KeyboardModifier.NoModifier))


def drag(menu, start, end, x=120):
    """The finger down, up the list in steps, held still, and lifted."""
    send(menu, kind.MouseButtonPress, x, start)
    step = -8 if end < start else 8
    for y in range(start + step, end, step):
        send(menu, kind.MouseMove, x, y)
    menu._kc_touch.samples = [(0.0, end)] * 2
    send(menu, kind.MouseButtonRelease, x, end)


def picture(menu):
    return menu.grab().toImage()


hits = []


def anki_menu():
    """What Anki's reviewer makes: a new QMenu at each opening, with the kit's symbols on known rows."""
    m = QMenu(aqt.mw)
    for name in ("Larger Text", "Smaller Text", "Text Size 100%", "Keep Screen On", "Dark Mode", "Remaining Time…", "Card", "Note",
                 "Options", "Card Info", "Previous Card Info", "Auto Advance", "Edit", "Set Due Date", "Undo", "Last Row"):
        m.addAction(name).triggered.connect(lambda _c=False, n=name: hits.append(n))
    return m


for how in ("popup", "exec"):
    menu = anki_menu()
    seen = {}

    def look(menu=menu, seen=seen):
        touch = menu._kc_touch
        seen.update(tall=touch.tall, extras=len(menupanel._extras(menu)), most=touch.most(), before=picture(menu))
        drag(menu, 260, 100)
        env.settle()
        seen.update(offset=touch.offset, after=picture(menu))
        touch.scroll_to(9999)
        rows = {a.text(): r for r, a in touch.rows}
        last = rows["Last Row"]
        seen["last"] = touch.room().contains(QPoint(120, int(last.center().y() - touch.offset)))
        y = last.center().y() - touch.offset
        send(menu, kind.MouseButtonPress, 120, y)
        send(menu, kind.MouseButtonRelease, 120, y)

    if how == "popup":
        menu.popup(QPoint(500, 300))
        env.settle()
        look()
    else:
        QTimer.singleShot(200, look)
        QTimer.singleShot(4000, menu.close)
        menu.exec(QPoint(500, 300))
    env.settle()
    check(f"{how}: the menu has rows with symbols and is longer than the screen", seen.get("tall") and seen["extras"] > 3 and seen["most"] > 100, seen)
    check(f"{how}: its first opening: a drag moves the list", seen["offset"] > 100, seen["offset"])
    check(f"{how}: ... and what is on the screen", seen["after"] != seen["before"])
    check(f"{how}: its last row comes into view, and a tap runs that row", seen["last"] and hits == ["Last Row"], (seen["last"], hits))
    check(f"{how}: ... and closes the menu", not menu.isVisible())
    hits.clear()

menu = anki_menu()
rows = menu.actions()
steps = []
cardtext.keep_open(menu, {rows[0]: lambda: steps.append(1)}, lambda: rows[2].setText(f"Text Size {100 + 10 * len(steps)}%"), rows[2])
menu.popup(QPoint(500, 300))
env.settle()
touch = menu._kc_touch
y = touch.rows[0][0].center().y()
before = picture(menu)
send(menu, kind.MouseButtonPress, 120, y)
send(menu, kind.MouseButtonRelease, 120, y)
env.settle()
check("Larger Text in a long menu: run, the menu open, its new size in it", steps == [1] and menu.isVisible() and picture(menu) != before, steps)
menu.close()
env.settle()

# every way a menu is dressed: the finger's filter is asked before the panel's
order = []
real_attach, real_dress = menutouch.attach, menupanel.dress
menutouch.attach = lambda m: (order.append("finger"), real_attach(m))[1]
menupanel.dress = lambda m: (order.append("panel"), real_dress(m))[1]
menu = anki_menu()
menu.popup(QPoint(500, 300))
env.settle()
menu.close()
check("the panel is put on first, then the finger", order[-1] == "finger" and "panel" in order, order)
menutouch.attach, menupanel.dress = real_attach, real_dress
menuplace.safe_rect = real_safe

# --- the top bar's height ------------------------------------------------------------------------------------
told = []


class Bar(QWidget):
    def _onHeight(self, h):  # noqa: N802
        told.append(h)
        self.setFixedHeight(h)


real_mw = aqt.mw
bar = Bar()
bar.resize(393, 35)
bar.setFixedHeight(35)
aqt.mw = types.SimpleNamespace(toolbarWeb=bar)
try:
    check("the top bar's page says its room: the view takes it", kit_pages._hear((False, None), "kctoph:47:462", None) == (True, None)
          and len(told) == 1 and bar.height() == told[0] > 35, told)
    kit_pages._hear((False, None), "kctoph:47:462", None)
    check("... once", len(told) == 1, told)
    kit_pages._hear((False, None), "kctoph:900:462", None)
    check("a height no bar has is not taken", len(told) == 1, told)
    check("a message of another kind goes on", kit_pages._hear((False, None), "kcnobody:1:2", None) == (False, None))
finally:
    aqt.mw = real_mw


async def pages():
    from playwright.async_api import async_playwright

    import screens84 as scr

    async with async_playwright() as p:
        browser = await paths.launch(p)
        s = scr.Screens(False, {"bar_style": "capsule"})
        for tall in (28, 32, 40):
            from kioku import custom as kit

            kit.config.save({"top_height": tall})
            for name, w, safe in (("upright", 462, 0), ("on its side", 1002, 69)):
                page = await browser.new_page(viewport={"width": w, "height": 36})
                html = "<script>window.__sent = [];</script>" + s.top("review") + (
                    "<script>window.pycmd = m => { window.__sent.push(m); return false; };</script>")
                await page.set_content(html)
                await page.evaluate("s => { for (const k of ['left', 'right']) document.documentElement.style.setProperty('--kioku-safe-' + k, s + 'px'); }", safe)
                await page.evaluate("() => { document.body.style.minHeight = '0px'; window.dispatchEvent(new Event('resize')); }")
                await page.wait_for_timeout(250)
                got = await page.evaluate("""() => { const h = document.querySelector('.header'), r = h.getBoundingClientRect(), c = getComputedStyle(h);
                    return {page: document.documentElement.offsetHeight, bottom: r.bottom, tall: r.height, round: parseFloat(c.borderTopLeftRadius),
                            sent: window.__sent.filter(m => String(m).startsWith('kctoph:'))}; }""")
                here = f"height {tall}, {name}"
                check(f"{here}: the ends are half circles", got["round"] >= got["tall"] / 2, got)
                said = int(got["sent"][-1].split(":")[1]) if got["sent"] else 0
                check(f"{here}: the page says its height, the capsule and its shadow inside", said == got["page"] and said >= got["bottom"] + 4, got)
                await page.evaluate("() => { document.body.style.minHeight = '800px'; window.dispatchEvent(new Event('resize')); }")
                await page.wait_for_timeout(120)
                more = await page.evaluate("window.__sent.filter(m => String(m).startsWith('kctoph:')).pop()")
                check(f"{here}: Anki's tall body changes nothing", int(more.split(":")[1]) == said, more)
                await page.close()
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
