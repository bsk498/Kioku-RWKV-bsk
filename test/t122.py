"""-122: a list opened from the review's ⋯ menu stays at ⋯'s corner, three figures in the top bar's pill, AM/PM on the landscape clock.
(The editor's page, which iOS zoomed in: t117.py.) Needs KIOKU_APP, KIOKU_REAL and Playwright.

    python3 t122.py
"""
import asyncio
import os
import sys
import time
import types

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import paths  # noqa: E402
import screens84 as scr84  # noqa: E402
import ui39  # noqa: E402

env = ui39.Env(night=False)
from aqt.qt import QAction, QMenu, QPoint, QRect  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402
from PyQt6 import sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import batteryicon, todaypill
from kioku.custom.bars import phone as says
from kioku.custom.review import cardtext, moremenu
from kioku.custom.settings import apply, migrate, settings_ui, undo
from kioku.custom.ui import look as ui_look, menupanel, menuplace, menus
from kioku.custom.usage import choices, figures as ui_figures, monitor, readings, readout, usagepage, usagepop

mw = env.mw
W, H = (int(x) for x in os.environ["UI39_SCREEN"].split("x"))
menus._wrap_menus()

# --- a list in the place of a menu -------------------------------------------------------------------------------
mw.flags = types.SimpleNamespace(all=lambda: [types.SimpleNamespace(index=i, label=f"Flag {i}") for i in range(1, 8)])


class Review:
    auto_advance_enabled = False

    def __init__(self):
        self.mw, self.card = mw, types.SimpleNamespace(user_flag=lambda: 0, id=5)

    def _contextMenu(self):  # noqa: N802
        return Reviewer._contextMenu(self)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None


def panel(menu):
    g = menu.geometry()
    inset = ui_look.SHADOW if menu.property(ui_look.ROUND) is True else 0
    return QRect(g.x() + inset, g.y() + inset, g.width() - 2 * inset, g.height() - 2 * inset)


def opened(at):
    review, menu = Review(), QMenu(mw)
    Reviewer._addMenuItems(review, menu, review._contextMenu())
    cardtext._menu(review, menu)
    moremenu._menu(review, menu)
    menu.popup(at)
    QTest.qWait(60)
    return menu


def tap(menu, name):
    row = next(a for a in menu.actions() if a.text().split("\t")[0] == name)
    row.trigger()
    menu.hide()
    QTest.qWait(60)
    return menus._open[0]


def edges(rect):
    return {"left": rect.x(), "top": rect.y(), "right": rect.x() + rect.width(), "bottom": rect.y() + rect.height()}


for look in (True, False):
    kit.config.save({"round_menus": look})
    for at, (side, end) in ((QPoint(W - 24, H - 60), ("right", "bottom")), (QPoint(24, H - 60), ("left", "bottom")),
                            (QPoint(W - 24, 110), ("right", "top")), (QPoint(24, 110), ("left", "top"))):
        name = f"⋯ at the {end} {side}" + ("" if look else ", Anki's own look")
        menu = opened(at)
        first = edges(panel(menu))
        note = tap(menu, "Note")
        got = edges(panel(note))
        check(f"{name}: Note › is at that corner", (got[side], got[end]) == (first[side], first[end]), (first, got))
        check(f"{name}: ... and smaller, so the others moved", got["bottom"] - got["top"] < first["bottom"] - first["top"] - 40, got)
        seen = []
        for _ in range(3):  # there and back: nothing creeps
            note.actions()[0].trigger()
            note.hide()
            QTest.qWait(60)
            back = menu.isVisible() and edges(panel(menu)) == first
            note = tap(menu, "Note")
            seen.append((back, edges(panel(note)) == got))
        check(f"{name}: back and forth, both where they were", seen == [(True, True)] * 3, seen)
        card = (note.actions()[0].trigger(), note.hide(), QTest.qWait(60), tap(menu, "Card"))[-1]
        got = edges(panel(card))
        check(f"{name}: so is Card ›", (got[side], got[end]) == (first[side], first[end]), (first, got))
        card.hide()
        menu.hide()
        QTest.qWait(20)
kit.config.save({"round_menus": True})

# a deck's gear in the middle of the screen (menus.lists_in_place), with a list in its list
gear, sub, deep = QMenu(mw), QMenu("RWKV"), QMenu("More")
for text in ("Rename", "Options", "Export", "Delete"):
    gear.addAction(text)
deep.addAction("One")
for text in ("Rescore", "Statistics"):
    sub.addAction(text)
sub.addMenu(deep)
gear.addMenu(sub)
gear.popup(QPoint(W - 40, 300))
QTest.qWait(60)
first = edges(panel(gear))
lists = [tap(gear, "RWKV")]
got = [edges(panel(lists[0]))]
lists.append(tap(lists[0], "More"))
got.append(edges(panel(lists[1])))
check("a deck's gear: its list, and that one's, at the gear's corner", all((g["right"], g["top"]) == (first["right"], first["top"]) for g in got),
      (first, got))
lists[1].hide()

# a menu that had to be shifted, one opened at no point, and a list with more rows than there is room for
safe = menuplace.safe_rect()
few, many = QMenu(mw), QMenu(mw)
few.addAction("One")
few._kc_from = None
menupanel.dress(few)
few.move(W - 200, 90)
few.show()
QTest.qWait(30)
at, right, bottom = menuplace.corner(few)
check("a menu opened at no point: the corner nearer to the screen's", (right, bottom) == (True, False), (at, right, bottom))
few.hide()
menus.show(mw, [(f"Row {i}", lambda: None) for i in range(40)], QPoint(W - 20, H - 60), corner=(True, True), back=lambda: None, title="Long")
QTest.qWait(80)
got = panel(menus._open[0])
check("a list too long for the screen: inside it, its right end kept", got.y() >= safe.y() and got.bottom() <= safe.bottom() and got.x() + got.width() == W - 20,
      (got, safe))
menus._open[0].hide()

# --- three figures ----------------------------------------------------------------------------------------------
m = monitor.monitor


def reading(**k):
    s = readings.Sample(time.time(), 12.0, 431.6, 0.83, False, False, 0)
    for name, val in k.items():
        setattr(s, name, val)
    m.fast.clear()
    m.fast.append(s)


def bar(*figures):
    kit.config.save({**dict.fromkeys(choices.BAR_KEYS, ""), **dict(zip(choices.BAR_KEYS, figures))})
    return readout.bar_text()


m.drain_estimate = lambda: (20.0, True)
ui_figures.time_left = lambda _m, _use=None: "about 4 h"
vars(todaypill._s).update(got=(143, 130, 3720000), until=time.time() + 9999)
kit.config.save({"usage_pill": True})
reading()
for figures, text in {("cpu", "drain", "minutes"): "12% · 20%/h · 62 min", ("cards", "correct", "minutes"): "143 · 91% · 62 min",
                      ("cpu", "level", "drain"): "CPU 12% · 83% · 20%/h", ("level", "correct"): "83% · ✓ 91%",
                      ("mem", "heat", "left"): "432 MB · Normal · 4 h", ("", "", "cards"): "143 cards", ("", "cpu", ""): "12%",
                      ("cpu", "cpu", "cpu"): "12%", ("gone", "cpu"): "12%", (): ""}.items():
    check(f"pill: {', '.join(figures) or 'none'}", bar(*figures) == text, readout.bar_text())
bar("drain", "left", "cpu")
reading(charging=True)
check("pill, charging: one bolt for the battery's use and its time", readout.bar_text() == f"{readout.CHARGING} · 12%", readout.bar_text())
bar("cpu", "level", "heat")
reading(cpu=None, level=None, thermal=None)
check("pill: dashes before the first reading, with their room", readout.bar_text() == "CPU – · –% · –" and readout._room(readout.bar_text()) == "CPU 88% · 88% · 88",
      (readout.bar_text(), readout._room(readout.bar_text())))
levels = []
for cpu, heat in ((5, 0), (70, 0), (5, 2), (70, 3), (130, 2)):
    reading(cpu=float(cpu), thermal=heat)
    levels.append(readout._load())
check("pill: tinted by the worse of CPU and heat", levels == [0, 1, 1, 2, 2], levels)
bar("cards", "minutes")
check("only what was studied: nothing timed, and counted", not choices.timed() and todaypill.wanted())
bar("cards", "cpu")
check("... with the CPU: timed and counted", choices.timed() and todaypill.wanted())
bar("cpu", "mem")
check("... neither: not counted", choices.timed() and not todaypill.wanted())
kit.config.save({"topbar": False})
check("no figures without the kit's top bar", choices.shown() == ())
kit.config.save({"topbar": True})

for old, new in {"both": ("cpu", "drain"), "level_drain": ("level", "drain"), "cpu_mem": ("cpu", "mem"), "cards_correct": ("cards", "correct")}.items():
    bar(old)
    before = choices.shown()
    migrate.run()
    stored = tuple(kit.config.value(k) for k in choices.BAR_KEYS)
    check(f"a pair chosen before (-121: {old}) is two figures", before == new and stored == (*new, "") and choices.shown() == new, (before, stored))
bar("cpu", "heat", "mem")
migrate.run()
check("three figures stay as they are at the next start", choices.shown() == ("cpu", "heat", "mem"), choices.shown())

check("a figure isn't offered twice", "cpu" in choices.offered("usage_bar") and "cpu" not in choices.offered("usage_bar_2")
      and list(choices.offered("usage_bar_3")) == ["", "mem", "level", "drain", "left", "cards", "correct", "minutes"], choices.offered("usage_bar_3"))

# the pill's drop-down › Settings: three lists, and it stays for the next one
shown, applied = [], []
own_show, own_apply = menus.show, apply.apply_change
apply.apply_change = undo.apply_change = applied.append
menus.show = lambda parent, rows, pos, back=None, **k: shown.append((rows, k.get("title")))
usagepop._at[0] = QPoint(60, 100)
bar("cpu", "", "minutes")
rows = usagepop.rows()
check("the drop-down's Settings names all three", [r[0] for r in rows[:3]] == ["First: CPU", "Second: None", "Third: Minutes Studied"], [r and r[0] for r in rows])
check("... the chosen one ticked, None first", [r[0] for r in rows[0][1] if r[2]] == ["CPU"] and rows[1][1][0][0] == "None" and rows[1][1][0][2], rows[:2])
next(r for r in rows[1][1] if r[0] == "Battery Use")[1]()
check("a pick is saved, put in the bar, and the list is there again",
      kit.config.value("usage_bar_2") == "drain" and applied == [{"usage_bar_2"}] and shown[-1][1] == "Settings" and shown[-1][0][1][0] == "Second: Battery Use",
      (applied, shown[-1:]))
menus.show, apply.apply_change, undo.apply_change = own_show, own_apply, own_apply
check("each of the three redraws the top bar", set(choices.BAR_KEYS) <= apply.LIVE_TOP and "status_ampm" in apply.LIVE_BATTERY)


# Preferences › Phone › Live Usage: three rows
class Phone:
    nav = None

    def __init__(self):
        self.widgets, self.rows = {}, []

    def choice(self, _card, key, text, options):
        from kioku.custom.ui.controls import PickerRow

        self.widgets[key] = row = PickerRow(text, options, str(kit.config.value(key)), None, lambda _v: None)
        self.rows.append(text)

    def switch(self, *_a):
        pass


from kioku.custom.ui import cards, controls  # noqa: E402

phone = Phone()
usagepage.build(cards.Page(), phone)
row = phone.widgets["usage_bar_3"]
check("Live Usage has the three rows, each with what is left to choose", phone.rows[:3] == ["First Figure", "Second Figure", "Third Figure"]
      and "cpu" not in row.options and "minutes" in row.options, (phone.rows, list(row.options)))
check("... in a drop-down menu of their own, not a page", len(choices.BAR_CHOICES) <= controls.PickerRow.MENU_LIMIT if hasattr(controls.PickerRow, "MENU_LIMIT")
      else len(choices.BAR_CHOICES) <= controls.MENU_LIMIT, len(choices.BAR_CHOICES))

# --- the clock ---------------------------------------------------------------------------------------------------
own_time, own_day = says.time, says.twenty_four
said = {}
for hour, minute in ((0, 5), (9, 41), (12, 0), (23, 59)):
    says.time = types.SimpleNamespace(localtime=lambda h=hour, n=minute: types.SimpleNamespace(tm_hour=h, tm_min=n))
    for ampm in (True, False):
        for day in (False, True):
            kit.config.save({"status_ampm": ampm})
            says.twenty_four = lambda day=day: day
            said[hour, ampm, day] = says.clock()
says.time, says.twenty_four = own_time, own_day
check("the landscape clock with AM and PM", [said[h, True, False] for h in (0, 9, 12, 23)] == ["12:05\u00a0AM", "9:41\u00a0AM", "12:00\u00a0PM", "11:59\u00a0PM"], said)
check("... without, as up to -121", [said[h, False, False] for h in (0, 9, 12, 23)] == ["12:05", "9:41", "12:00", "11:59"], said)
check("... on a 24-hour phone never", {said[23, a, True] for a in (True, False)} == {"23:59"}, said)
check("on to start", kit.config.DEFAULTS["status_ampm"] is True)
kit.config.save({"status_ampm": True})

# --- an editor's page that is zoomed after all (editorfixed.py; the rest: t117.py) ---------------------------------
from kioku.custom.bars import floating  # noqa: E402
from kioku.custom.browse import editorfixed  # noqa: E402
from kioku.custom.core import assets  # noqa: E402

calls, scroll = [], types.SimpleNamespace(minimumZoomScale=0.85, contentOffset=types.SimpleNamespace(x=31.0, y=120.0),
                                          setZoomScale_=lambda z: calls.append(("zoom", z)), setContentOffset_=lambda p: calls.append(("at", p)))
own_native, editorfixed.LOOK_MS = floating._native, 20
floating._native = lambda: types.SimpleNamespace(prop=getattr, Point=lambda x, y: (x, y))
looks = []


class Web:
    def page(self):
        return types.SimpleNamespace(_web=types.SimpleNamespace(webview=types.SimpleNamespace(scrollView=scroll)))

    def evalWithCallback(self, js, done):  # noqa: N802
        looks.append(js)
        done([1.4, 280.0, 462, 60.0, "anki-editable 13px"])


class Editor:
    web = Web()


editor = Editor()
for _ in range(3):  # (a note loaded three times in a moment: one look)
    editorfixed._loaded(editor)
QTest.qWait(80)
check("an editor's page that is zoomed after all: its own size again, from its left edge, where it was", calls == [("zoom", 0.85), ("at", (0, 120.0))]
      and looks == [assets.load("browse/editorlook.js")], (calls, len(looks)))
editorfixed._loaded(editor)
editor.web = None  # (closed meanwhile)
QTest.qWait(80)
check("... closed meanwhile: nothing asked", len(looks) == 1, len(looks))
floating._native = own_native

# --- ☰ › Edit › More: Kioku's own menu, filled again at each opening -----------------------------------------------
# (up to -121 its second opening raised an error, and ⋯ after it took the menu away for the rest of the session)
from aqt import gui_hooks  # noqa: E402

source = open(os.path.join(ui39.APP_DIR, "kioku", "patches.py"), encoding="utf-8").read()
patches = types.ModuleType("kioku.patches")
patches.__package__ = "kioku"
exec(source[source.index("def _patch_review_menu("):source.index("def _patch_browser_columns(")], patches.__dict__)

own_hooks = list(gui_hooks.reviewer_will_show_context_menu._hooks)
gui_hooks.reviewer_will_show_context_menu._hooks[:] = [cardtext._menu, moremenu._menu]
edit = mw.form.menuEdit = QMenu(mw)


class Whole(Review):
    _addMenuItems = Reviewer._addMenuItems

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: lambda *a, **k: None


mw.reviewer = Whole()
was = list(gui_hooks.main_window_did_init._hooks)
patches._patch_review_menu()
new = [h for h in gui_hooks.main_window_did_init._hooks if h not in was]
for hook in new:
    hook()
    gui_hooks.main_window_did_init.remove(hook)
more = next(a for a in edit.actions() if a.menu() is not None).menu()
raised, own_hook = [], sys.excepthook
sys.excepthook = lambda *a: (raised.append(repr(a[1])), own_hook(*a))
mw.state = "review"
counts = []
for _ in range(3):
    edit.popup(QPoint(20, 60))
    more.popup(QPoint(60, 90))
    QTest.qWait(40)
    counts.append((len(more.actions()), len(more._kc_stay)))
    more.hide()
    edit.hide()
    QTest.qWait(20)
check("☰ › Edit › More opens again and again, the same each time", not raised and len(set(counts)) == 1 and counts[0][0] > 5, (raised, counts))
for _ in range(2):
    menu = opened(QPoint(W - 24, H - 60))
    menu.hide()
    QTest.qWait(40)
gone = sip.isdeleted(more)
edit.popup(QPoint(20, 60))
QTest.qWait(40)
row = next((a for a in edit.actions() if a.text().split("\t")[0] == "More" and a.isVisible()), None)
if row is not None:
    row.trigger()
    edit.hide()
    QTest.qWait(80)
check("... and still opens after ⋯", not gone and not raised and menus._open[0].isVisible()
      and {"Larger Text", "Card", "Note"} <= {a.text().split("\t")[0] for a in menus._open[0].actions()},
      (gone, raised, row, [a.text() for a in menus._open[0].actions()]))  # (the kit's own list, in the place of the menu)
menus._open[0].hide()
sys.excepthook = own_hook
gui_hooks.reviewer_will_show_context_menu._hooks[:] = own_hooks
mw.state = "deckBrowser"

# --- the bar, drawn ----------------------------------------------------------------------------------------------
BOXES = """() => { const out = {}, one = (name, e) => { if (!e || !e.offsetWidth) { return; } const r = e.getBoundingClientRect(); out[name] = [r.left, r.right]; };
  one('menu', document.getElementById('kc-menu')); one('pill', document.getElementById('kc-usage')); one('rwkv', document.getElementById('rwkv'));
  one('status', document.getElementById('kc-status'));
  const links = [...document.querySelectorAll('.toolbar .hitem')].map(e => { const g = document.createRange(); g.selectNodeContents(e); return g.getBoundingClientRect(); }).filter(r => r.width);
  links.forEach((r, i) => { out['link' + i] = [r.left, r.right]; });
  const t = document.querySelector('#kc-usage .kc-u-text');
  return {out, text: t && t.innerText.replace(/\\u00a0/g, ' '), cls: document.documentElement.className, size: getComputedStyle(document.getElementById('kc-usage')).fontSize}; }"""
TRIOS = {"numbers": ("cards", "correct", "minutes"), "phone": ("cpu", "level", "drain"), "long": ("cpu", "mem", "left")}
FULL = {"numbers": "143 · 91% · 62 min", "phone": "14% · 87% · 19%/h", "long": "14% · 912 MB · 4 h"}
MOST = {"numbers": "1,143 · 91% · 90 min", "phone": "112% · 100% · 100%/h", "long": "112% · 1312 MB · 12 h"}  # (upright, the third may go)


async def bars():
    from playwright.async_api import async_playwright

    says.battery = lambda *_a: (.87, 1, False)
    says.network = lambda: "wifi"

    async def one(browser, page, size, where, text, must):
        ctx, pg = await scr84.open_frame(browser, page, 1)
        await pg.wait_for_timeout(150)
        got = await scr84.frame_of(pg, "top").evaluate(BOXES)
        await ctx.close()
        rows = sorted(got["out"].values())
        clear = all(a[1] <= b[0] + .5 for a, b in zip(rows, rows[1:])) and rows[0][0] >= 0 and rows[-1][1] <= size[0]
        check(f"{where}: {text}, {must} of them whole, on nothing else", clear and float(got["size"][:-2]) >= 10.3
              and got["text"].replace("CPU ", "") in [" · ".join(text.split(" · ")[:n]) for n in range(must, 4)], got)

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for upright, size in ((True, (462, 1002, 69)), (False, (1002, 462, 0))):
            scr84.W, scr84.H, scr84.SAFE_TOP = size
            batteryicon._hidden_now = lambda upright=upright: upright
            for style in ("light", "classic"):
                night, base = scr84.THEMES[style]
                for state in ("deckBrowser", "review"):
                    where, frames = f"{'upright' if upright else 'sideways'}, {style}, {'studying' if state == 'review' else 'the decks'}", []
                    for texts, much in ((FULL, False), (MOST, True)):
                        vars(todaypill._s).update(got=(1143, 1040, 5400000) if much else (143, 130, 3720000), until=time.time() + 9999)
                        m.drain_estimate = lambda much=much: (100.0 if much else 19.0, True)
                        ui_figures.time_left = lambda _m, _use=None, much=much: "about 12 h" if much else "about 4 h"
                        for name, trio in TRIOS.items():
                            s = scr84.Screens(night, {**base, **dict(zip(choices.BAR_KEYS, trio)), "usage_pill": True})
                            reading(cpu=112.0, mem=1312.0, level=1.0) if much else reading(cpu=14.0, mem=912.0, level=.87)  # (just taken)
                            must = 2 if much and upright and state == "review" else 3
                            frames.append(one(browser, s.frame(s.top(state), s.decks()), size, where, texts[name], must))
                    await asyncio.gather(*frames)
        await crowded(browser)
        await browser.close()


async def crowded(browser):
    """Found in review: the due counts in the top bar, a figure that fits again, the page's name beside three figures."""
    import aqt
    import pages45

    batteryicon._hidden_now = lambda: True
    m.drain_estimate = lambda: (19.0, True)
    vars(todaypill._s).update(got=(143, 130, 3720000), until=time.time() + 9999)

    async def drawn(size, state, trio, cpu, mem=612.0, below=(), **more):
        scr84.W, scr84.H, scr84.SAFE_TOP = size
        reading(cpu=cpu, mem=mem, level=.87)
        s = scr84.Screens(False, {**scr84.THEMES["light"][1], **dict(zip(choices.BAR_KEYS, trio)), "usage_pill": True, **more})
        ctx, pg = await scr84.open_frame(browser, s.frame(s.top(state), s.decks(), *([s.answer_bar(), 120] if below else [])), 1)
        await pg.wait_for_timeout(150)
        return ctx, scr84.frame_of(pg, "top")

    was = pages45.QUESTION
    for counts, cpu in (((12, 8, 143), 14.0), ((20, 45, 1312), 14.0), ((20, 45, 312), 112.0)):
        pages45.QUESTION = "<span class=new-count>%d</span> + <span class=learn-count>%d</span> + <span class=review-count><u>%d</u></span>" % counts
        ctx, top = await drawn((462, 1002, 69), "review", ("cpu", "level", "drain"), cpu, below=True, counts_at="top")
        got = await top.evaluate(BOXES)
        got["counts"] = await top.evaluate("document.getElementById('kc-tcounts').innerText.replace(/\\s+/g, ' ')")
        await ctx.close()
        links = [v for k, v in got["out"].items() if k.startswith("link")]
        check(f"the due counts {counts} in the top bar too: the links are there, clear of RWKV",
              got["counts"].strip() == "%d %d %d" % counts and len(links) == 5 and all(b - a > 5 for a, b in links) and max(b for _, b in links) <= got["out"]["rwkv"][0] + .5, got)
    pages45.QUESTION = was

    ctx, top = await drawn((462, 1002, 69), "review", ("cpu", "level", "mem"), 14.0, 1012.0)
    said = [(await top.evaluate(BOXES))["text"].replace("CPU ", "")]
    sent = []
    aqt.mw.toolbarWeb = types.SimpleNamespace(eval=sent.append)
    for much in (988.0, 987.0, 1012.0):
        reading(cpu=14.0, mem=much, level=.87)
        readout.push()
        await top.evaluate("() => { const own = window.kcFitTop; window.__fits = 0; window.kcFitTop = () => { window.__fits++; own(); }; }")
        await top.evaluate(sent.pop())
        await asyncio.sleep(.1)  # (fitted before the next frame)
        said.append(((await top.evaluate(BOXES))["text"].replace("CPU ", ""), await top.evaluate("window.__fits > 0")))
    del aqt.mw.toolbarWeb
    await ctx.close()
    check("a third figure left out for want of room comes back when it fits", said == ["14% · 87%", ("14% · 87% · 988 MB", True), ("14% · 87% · 987 MB", False),
                                                                                     ("14% · 87%", True)], said)

    for cpu in (14.0, 112.0):
        ctx, top = await drawn((393, 852, 59), "deckBrowser", ("cpu", "level", "correct"), cpu)
        await top.evaluate("window.kcBar(true, 'Cardiology and Nephrology', true, '')")
        got = await top.evaluate("""() => { const r = document.getElementById('kc-name').getBoundingClientRect(), t = document.querySelector('#kc-usage .kc-u-text');
          return [r.width, t.innerText.replace(/\\u00a0/g, ' '), document.documentElement.className]; }""")
        await ctx.close()
        check(f"Text Size 100 %, three figures, CPU {cpu:.0f} %: the page's name has room beside them", got[0] >= 40 and got[1].count("·") == 2, got)


asyncio.run(bars())
print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
