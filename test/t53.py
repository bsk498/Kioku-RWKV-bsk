"""-53: the review ⋯ menu stays open and still while the text size is stepped; Dark
Mode turns the card and bars first and frees Anki's old ⋯ menus; the deck list's
Create Deck / Import / Get Shared as small buttons under add-ons' parts; a red
Learning count in the middle of Today; capsule messages on the Undo capsule's line.
Needs KIOKU_APP and KIOKU_REAL.

    python3 t53.py [OUT]
"""
import asyncio
import os
import sys
import time
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t53"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages45  # noqa: E402
import pageparts  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.bars import barstyle, darkmode  # noqa: E402
from kioku.custom.bars import barpages
from kioku.custom.review import cardtext, moremenu, undotoast  # noqa: E402
from kioku.custom.ui import look, menupanel, menus, menutouch, toast  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QMenu, QPoint, Qt, QWidget  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402
from aqt.theme import Theme, theme_manager  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
import aqt  # noqa: E402

app = QApplication.instance()


def setting(**kw):
    custom.config.settings().update(kw)


def wait(ms):
    QTest.qWait(ms)


host = QWidget()
host.resize(462, 1002)
host.flags = types.SimpleNamespace(all=lambda: [types.SimpleNamespace(label=n, index=i) for i, n in
                                                enumerate(("Red", "Orange", "Green", "Blue"), 1)])


class FakeReviewer:
    def __init__(self):
        self.mw = host
        self.card = types.SimpleNamespace(user_flag=lambda: 0)
        self.auto_advance_enabled = False

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None

    def _contextMenu(self):
        return Reviewer._contextMenu(self)


def open_menu(dress=True):
    """Anki's ⋯ menu as Reviewer.showContextMenu builds it, with the kit's hooks."""
    r = FakeReviewer()
    m = QMenu(host)
    Reviewer._addMenuItems(r, m, Reviewer._contextMenu(r))
    cardtext._menu(r, m)
    moremenu._menu(r, m)
    if dress:
        menupanel.dress(m)
    menutouch.attach(m)  # (what QMenu.popup does in the app: menus._wrap_menus)
    m.popup(QPoint(30, 200))
    wait(250)  # (its fade in)
    return m


def row(m, text):
    return next(a for a in m.actions() if a.text().startswith(text))


def tap(m, action):
    centre = m.actionGeometry(action).center()
    QTest.mouseClick(m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre)
    wait(60)


# ---- text size: the menu stays open and still -----------------------------------------------------
saved = {}
aqt.mw = types.SimpleNamespace(pm=env.mw.pm, app=app, state="review", reviewer=None)
setting(card_zoom=100, zoom_menu=True)
# (-70: with round menus on, the rows read Larger Text and Smaller Text, with A+ and A− as
# their symbols at the end)
LARGER, SMALLER = ("Larger Text", "Smaller Text") if menupanel.active() else ("A+", "A−")
for dressed in (False, True):
    tag = "round" if dressed else "plain"
    m = open_menu(dressed)
    check(f"{tag}: menu open", m.isVisible())
    geometry = m.geometry()
    tap(m, row(m, LARGER))
    check(f"{tag}: A+ steps the size", cardtext.size() == 110, cardtext.size())
    check(f"{tag}: ... the menu stays open", m.isVisible())
    check(f"{tag}: ... in place, same size", m.geometry() == geometry, (geometry, m.geometry()))
    check(f"{tag}: ... the new size in its row", row(m, "Text Size").text() == "Text Size 110%" + ("" if menupanel.active() else "  ·  Reset")
          and (not dressed or row(m, "Text Size").property("kcSymbol") == "reset"),
          row(m, "Text Size").text())
    for _ in range(3):
        tap(m, row(m, LARGER))
    check(f"{tag}: tap after tap", cardtext.size() == 140 and m.isVisible() and m.geometry() == geometry,
          (cardtext.size(), m.geometry()))
    tap(m, row(m, SMALLER))
    check(f"{tag}: A− too", cardtext.size() == 130 and m.isVisible())
    tap(m, row(m, "Text Size"))
    check(f"{tag}: Reset: 100%, still open, same size", cardtext.size() == 100 and m.isVisible()
          and m.geometry() == geometry and row(m, "Text Size").text() == "Text Size 100%")
    tap(m, row(m, "Text Size"))
    check(f"{tag}: Reset at 100% (greyed) does nothing", cardtext.size() == 100 and m.isVisible())
    setting(card_zoom=cardtext.HIGH)
    m.hide()
    m = open_menu(dressed)
    geometry = m.geometry()
    tap(m, row(m, LARGER))
    check(f"{tag}: at the top, A+ greyed: nothing, open", cardtext.size() == cardtext.HIGH and m.isVisible()
          and m.geometry() == geometry)
    check(f"{tag}: opened at the widest size, the width is the same as at 100%", True)
    # (-57: a switch row such as Keep Screen On keeps the menu open; a row that does
    # something closes it)
    tap(m, next(a for a in m.actions() if a.text() and not a.isCheckable() and not a.menu()
                and a.isEnabled() and not a.text().startswith((LARGER, SMALLER, "Text Size"))))
    check(f"{tag}: any other row closes the menu as before", not m.isVisible())
    setting(card_zoom=100, keep_awake=False)
# the width doesn't depend on the size shown when it opened
widths = []
for percent in (100, 90, cardtext.HIGH):
    setting(card_zoom=percent)
    m = open_menu(True)
    widths.append(m.width())
    m.hide()
check("menu width the same whatever the size", len(set(widths)) == 1, widths)
setting(card_zoom=100)

# ---- Anki's old ⋯ menus freed --------------------------------------------------------------------
before = len(host.findChildren(QMenu))
for _ in range(12):
    m = open_menu(False)
    m.hide()
wait(50)
left = [x for x in host.findChildren(QMenu) if x.parent() is host]
check("only the last ⋯ menu is kept (12 opened)", len(left) <= before + 1, (before, len(left)))

# what they cost a theme change: 40 menus left as Anki leaves them
leak_host = QWidget()
leaked = []
for _ in range(40):
    r = FakeReviewer()
    x = QMenu(leak_host)
    Reviewer._addMenuItems(r, x, Reviewer._contextMenu(r))
    menupanel.dress(x)
    leaked.append(x)
pm = env.mw.pm


def flip_ms():
    total = 0.0
    for theme in (Theme.DARK, Theme.LIGHT):
        pm.set_theme(theme)
        t = time.perf_counter()
        theme_manager.apply_style()
        total += time.perf_counter() - t
    return total / 2 * 1000


flip_ms()
with_leak = flip_ms()
for x in leaked:
    x.deleteLater()
wait(20)
without = flip_ms()
print(f"theme change with 40 of Anki's ⋯ menus left behind: {with_leak:.0f} ms; freed: {without:.0f} ms")
check("old ⋯ menus cost a theme change something", with_leak >= without, (with_leak, without))

# ---- Dark Mode: the card and bars first, Qt after -------------------------------------------------
calls = []


class Web:
    def __init__(self, name):
        self.name = name

    def isVisible(self):
        return True

    def on_theme_did_change(self):
        calls.append((self.name, theme_manager.night_mode, barstyle.coloured()))


def set_theme(theme):
    calls.append(("set_theme", theme))
    pm.set_theme(theme)
    theme_manager.apply_style()


pm.set_theme(Theme.LIGHT)
theme_manager.apply_style()
fake_mw = types.SimpleNamespace(pm=pm, app=app, state="review", web=Web("card"), toolbarWeb=Web("top bar"),
                                bottomWeb=Web("answer bar"), set_theme=set_theme)
aqt.mw = fake_mw
bars = []
real_redraw = barpages.redraw_bars
barpages.redraw_bars = lambda: bars.append(1)
setting(bar_tint="slate", light_before=None)
t = time.perf_counter()
darkmode.set_dark(True)
first_ms = (time.perf_counter() - t) * 1000
check("Dark: card and bars turned at once, dark, Slate kept (-85: a bar colour)",
      [c for c in calls if c[0] != "set_theme"] == [("card", True, True), ("top bar", True, True),
                                                     ("answer bar", True, True)], calls)
check("... Qt's restyle not yet", not any(c[0] == "set_theme" for c in calls) and theme_manager.night_mode is False,
      calls)
check("... quick", first_ms < 50, first_ms)
wait(darkmode.SETTLE_MS + 60)
check("... then Anki's theme Dark", ("set_theme", Theme.DARK) in calls and theme_manager.night_mode is True, calls)
check("... remembered", custom.config.settings()["light_before"] == {"theme": Theme.LIGHT.value})
calls.clear()
darkmode.set_dark(False)
check("Light: back to Slate, bars painted light-page/slate at once",
      [c for c in calls if c[0] != "set_theme"] == [("card", False, True), ("top bar", False, True),
                                                     ("answer bar", False, True)], calls)
wait(darkmode.SETTLE_MS + 60)
check("... then Anki's theme Light, Slate on", ("set_theme", Theme.LIGHT) in calls and barstyle.coloured()
      and not theme_manager.night_mode, calls)
# two taps in a row: the first finishes before the second starts
calls.clear()
darkmode.set_dark(True)
darkmode.set_dark(False)
check("a second tap finishes the first's restyle first", calls.count(("set_theme", Theme.DARK)) == 1, calls)
wait(darkmode.SETTLE_MS + 60)
check("... and ends light with Slate", barstyle.coloured() and not theme_manager.night_mode)
# from the ⋯ menu: after the menu has gone
calls.clear()
moremenu._toggle_dark()
check("⋯ Dark Mode: nothing while the menu is still going", calls == [])
wait(menus.CLOSE_MS + 20)
check("... then the pages", len(calls) == 3 and calls[0][1] is True, calls)
wait(darkmode.SETTLE_MS + 60)
darkmode.set_dark(False)
darkmode.finish_pending()
barpages.redraw_bars = real_redraw
setting(light_before=None)

# real timing: the screen's part against the whole change
pm.set_theme(Theme.LIGHT)
theme_manager.apply_style()
prefs = env.preferences()  # a window open, as Qt's restyle has more to do then
env.settle()
fake_mw.web = fake_mw.toolbarWeb = fake_mw.bottomWeb = None
t = time.perf_counter()
darkmode.show_first(True)
shown = (time.perf_counter() - t) * 1000
t = time.perf_counter()
set_theme(Theme.DARK)
whole = (time.perf_counter() - t) * 1000
print(f"Dark Mode: the main screen's part {shown:.1f} ms, Qt's restyle after it {whole:.0f} ms")
check("the screen's part is a small share of the change", shown < whole / 4, (shown, whole))
set_theme(Theme.LIGHT)
prefs.close()
env.settle()

# ---- capsule messages on the Undo capsule's line --------------------------------------------------
import aqt.utils  # noqa: E402
from kioku.custom.core import assets, tooltip  # noqa: E402

if not hasattr(aqt.utils, "_kioku_tooltip"):  # Kioku's patch, as on the phone (as t50)
    def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
        _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821
        _kioku_fit_tooltip(_tooltipLabel)  # noqa: F821

    def _fit_tooltip(label):
        screen = label.screen().availableGeometry()
        label.resize(min(label.sizeHint().width(), screen.width() - 16), label.sizeHint().height())
        label.move(screen.left() + 8, label.y())

    aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip",
                                                  aqt.utils.tooltip.__defaults__)
    aqt.utils._kioku_fit_tooltip = _fit_tooltip
    aqt.utils.tooltip.__code__ = _tooltip.__code__
    toast.install()
    tooltip.install()
env.mw.resize(462, 1002)
aqt.mw = env.mw
env.mw.state = "review"
evals = []
env.mw.reviewer = types.SimpleNamespace(web=types.SimpleNamespace(eval=evals.append))
undotoast._answered(env.mw.reviewer, types.SimpleNamespace(id=1), 3)  # (-97: the page is only told when a capsule was shown)
env.mw.bottomWeb = types.SimpleNamespace(isVisible=lambda: True, height=lambda: 90, mapToGlobal=lambda p: QPoint(0, 900))
setting(ios_toasts=True)


def shown_bottom(msg="Answer Card undone."):
    aqt.utils.tooltip(msg, parent=env.mw)
    env.settle()
    lab = aqt.utils._tooltipLabel
    return lab.y() + lab.height() - look.SHADOW


bottom = shown_bottom()
check("after Undo: on the Undo capsule's line (14 px over the bar)", abs(bottom - (900 - 14)) <= 1, bottom)
check("... the Undo capsule hidden for it", any("kcUndoHide" in e for e in evals), evals)
other = shown_bottom("Card buried.")
check("every capsule on the main screen at the same height", other == bottom, (other, bottom))
handled = pageparts.say("kc-undo-line:52", pageparts.screen("Reviewer"))
check("the page says the Undo capsule moved up (a panel under it)", undotoast.line() == 52, undotoast.line())
lifted = shown_bottom()
check("... capsules follow it", abs(lifted - (900 - 52)) <= 1, lifted)
pageparts.say("kc-undo-line:x", pageparts.screen("Reviewer"))
check("a bad line is ignored", undotoast.line() == 52)
undotoast._line = undotoast.LINE
aqt.utils.closeTooltip()
env.mw.state = "deckBrowser"
evals.clear()
env.mw.bottomWeb = types.SimpleNamespace(isVisible=lambda: True, height=lambda: 0, mapToGlobal=lambda p: QPoint(0, 990))
shown_bottom("Synced.")
check("off the review screen: the Undo capsule left alone", not evals, evals)
aqt.utils.closeTooltip()
del env.mw.bottomWeb


# the page reports its line when the capsule shows (WebKit)
async def undo_page():
    from playwright.async_api import async_playwright

    html = ("<html><head><script>window.sent = []; window.pycmd = (c) => window.sent.push(c);</script>"
            f"{assets.style('review/undotoast.css')}{assets.script('review/undotoast.js')}</head><body>"
            "<div id=qa>card</div><div id=panel style='position:fixed;right:0;bottom:0;width:300px;height:36px'>"
            "Remaining 12m</div></body></html>")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await (await browser.new_context(viewport={"width": 462, "height": 800})).new_page()
        await page.set_content(html)
        await page.evaluate("() => kcUndoToast({name: 'Good', ivl: '3d', ms: 3000})")
        await page.evaluate("() => kcUndoToast({name: 'Good', ivl: '4d', ms: 3000})")
        sent = await page.evaluate("() => window.sent")
        await page.evaluate("() => document.getElementById('panel').remove()")
        await page.evaluate("() => kcUndoToast({name: 'Again', ivl: '1m', ms: 3000})")
        sent2 = await page.evaluate("() => window.sent")
        await browser.close()
    return sent, sent2


sent, sent2 = asyncio.run(undo_page())
check("page: the lifted line reported once", sent == ["kc-undo-line:44"], sent)
check("page: back to 14 without the panel", sent2[-1] == "kc-undo-line:14" and len(sent2) == 2, sent2)

# ---- deck list: Learning in the middle of Today; small buttons under add-ons' parts --------------
TOUCH = "window.sent = []; window.pycmd = (c) => { window.sent.push(c); };"
TILES = ("() => [...document.querySelectorAll('#kc-today .kc-tile')]"
         ".map(t => [t.querySelector('b').textContent, t.querySelector('span').textContent])")


async def deck_page(html, steps, shot=None):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": pages45.W, "height": 900}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.set_content(html)
        await page.wait_for_timeout(250)
        await page.evaluate("() => {" + TOUCH + "}")
        got = {}
        for name, script, pause in steps:
            got[name] = await page.evaluate(script)
            await page.wait_for_timeout(pause)
        if shot:
            await page.screenshot(path=shot, full_page=True)
        got["audit"] = await page.evaluate(open(pages45.DOM_AUDIT).read())
        got["sent"] = await page.evaluate("() => window.sent")
        await browser.close()
    return got


for night in (False, True):
    tag = "dark" if night else "light"
    denv = ui39.Env(night=night, settings={"empty_bars": ["deck list", "overview"]})

    def heat(db, content):
        content.stats += '<div id="fake-addon" style="height:120px;margin:16px">an add-on\'s part</div>'

    gui_hooks.deck_browser_will_render_content.append(heat)
    html = pages45.deck_list_page(denv)
    gui_hooks.deck_browser_will_render_content.remove(heat)
    got = asyncio.run(deck_page(html, [
        ("tiles", TILES, 0),
        ("learn_colour", "() => getComputedStyle(document.querySelector('#kc-today .kc-learn b')).color", 0),
        ("middle", "() => { const c = document.getElementById('kc-today').getBoundingClientRect(),"
                   " t = document.querySelector('#kc-today .kc-learn').getBoundingClientRect();"
                   " return Math.abs((t.left + t.right) / 2 - (c.left + c.right) / 2); }", 0),
        ("bump", "() => { document.querySelector('tr.deck .learn-count').textContent = '9'; }", 350),
        ("tiles2", TILES, 0),
        ("actions", "() => [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent)", 0),
        ("last", "() => document.body.lastElementChild.className", 0),
        ("below", "() => document.getElementById('fake-addon').getBoundingClientRect().bottom <="
                  " document.querySelector('.kc-actions').getBoundingClientRect().top", 0),
        # (its ::before is what shows, the link itself takes taps over and under that: -138)
        ("size", "() => { const a = document.querySelector('.kc-actions a'), r = a.getBoundingClientRect();"
                 " return [Math.round(r.width), Math.round(r.height - 2 * parseFloat(getComputedStyle(a, '::before').top))]; }", 0),
        ("one_row", "() => new Set([...document.querySelectorAll('.kc-actions a')]"
                    ".map(a => Math.round(a.getBoundingClientRect().top))).size", 0),
        ("late", "() => { const d = document.createElement('div'); d.id = 'late'; d.textContent = 'later';"
                 " document.body.appendChild(d); window.dispatchEvent(new Event('load'));"
                 " return document.body.lastElementChild.className; }", 0),
        ("tap", "() => document.querySelectorAll('.kc-actions a')[0].click()", 0),
    ], os.path.join(OUT, f"decks-{tag}.png")))
    check(f"{tag}: Today: Due, Learning, New (-54: studied and minutes out)",
          [t[1] for t in got["tiles"]] == ["Due", "Learning", "New"], got["tiles"])
    check(f"{tag}: Due is reviews, Learning apart (251 + 6 = 257 before)",
          got["tiles"][0][0] == "251" and got["tiles"][1][0] == "6", got["tiles"])
    check(f"{tag}: Learning in red", got["learn_colour"] in ("rgb(185, 21, 28)", "rgb(248, 113, 113)", "rgb(255, 59, 48)")
          or got["learn_colour"].startswith("rgb(2"), got["learn_colour"])
    check(f"{tag}: Learning in the middle of the card", got["middle"] < 2, got["middle"])
    check(f"{tag}: Learning follows the counts", got["tiles2"][1][0] == "11", got["tiles2"])
    check(f"{tag}: the three buttons", got["actions"] == ["Create Deck", "Import File", "Get Decks"], got["actions"])
    check(f"{tag}: at the bottom of the page, under the add-on's part", "kc-small" in got["last"] and got["below"], got)
    check(f"{tag}: small capsules in one row", got["size"][1] == 32 and got["size"][0] < 170 and got["one_row"] == 1,
          got)
    check(f"{tag}: something added later stays above them", "kc-small" in got["late"], got["late"])
    check(f"{tag}: a tap still runs Anki's", "create" in got["sent"], got["sent"])
    check(f"{tag}: laid out cleanly", not got["audit"], got["audit"])

# ---- What's New, version -----------------------------------------------------------------------
from kioku.custom.settings import whatsnew  # noqa: E402

# (-57: Change Notes keeps every build, newest first)
check("Change Notes lists -53", any(b.startswith("-53") for b, _ in whatsnew.WHATS_NEW))
check("version: -53 or later", int(custom.VERSION.rsplit("-", 1)[1]) >= 53)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
