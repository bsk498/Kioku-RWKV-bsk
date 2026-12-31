"""-112: Browse with the card on top and the list under it (cardontop.py), its sidebar button beside Back (navbar.to_left), the
sidebar's rows nearer to each other and moved sideways only on purpose (sidepage.py), and the line about today in a pill (pagelook.py).

Anki's own Browse on its engine; the pages in Chromium, with a finger's touches.
"""
import asyncio
import math
import os
import sys
import time

os.environ.setdefault("UI39_SCREEN", "393x852")
os.environ.setdefault("UI39_SAFE", "59,34")
os.environ.setdefault("UI39_DPR", "3")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import browse84  # noqa: E402
import pages45  # noqa: E402
import paths  # noqa: E402
import aqt  # noqa: E402
import aqt.webview  # noqa: E402
import web94  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QCoreApplication, QItemSelectionModel, QLabel, QPoint, QPushButton, QRect, QSplitter, Qt, QWidget  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402


failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


def done():
    print(f"{len(failed)} failed: {failed}" if failed else "all passed")
    sys.stdout.flush()
    os._exit(1 if failed else 0)


from kioku.custom.config import save  # noqa: E402
from kioku.custom.browse import sidelook, sidepage, sidetree  # noqa: E402
from kioku.custom.ui import textsize  # noqa: E402

sidetree.AHEAD_MS = 60000


# --- the line about today -----------------------------------------------------------------------------------------------
async def deck_list(pg):
    look = """() => { const box = q => { const e = document.querySelector(q), r = e.getBoundingClientRect(), s = getComputedStyle(e);
            return [r.left, r.right, r.top, r.bottom, s.backgroundColor, parseFloat(s.borderTopLeftRadius)]; };
        return { today: box('#kc-today'), list: box('table.kc-decks'), pill: box('#studiedToday'), heat: box('#kc-heat'), text: box('#studiedToday span') }; }"""
    for night, tint in ((False, "accent"), (True, "accent"), (False, "plain"), (True, "plain"), (False, "sand"), (True, "day")):
        save({"page_tint": tint})
        env.theme(night)
        html = pages45.deck_list_page(env)
        # (462: the page at Text Size 85 %, as on the phone; at 100 % the line may take two)
        for wide, high in ((462, 1002),) + (((393, 852), (1002, 462)) if tint == "accent" else ()):
            await pg.set_viewport_size({"width": wide, "height": high})
            await pg.set_content(html)
            await pg.wait_for_timeout(120)
            got = await pg.evaluate(look)
            pill, name = got["pill"], f"{'dark' if night else 'light'}, {tint}, {wide} wide: "
            check(name + "the line about today is in a box of the other boxes' color",
                  pill[4] == got["list"][4] == got["today"][4] and pill[4] not in ("rgba(0, 0, 0, 0)", "transparent"), got)
            check(name + "... as wide as they are, and round at its ends", all(abs(pill[i] - got[k][i]) < 1 for i in (0, 1) for k in ("list", "today", "heat"))
                  and (pill[5] * 2 >= pill[3] - pill[2] - 1 or wide == 393 and pill[5] == 20), got)
            check(name + "... and as far from them as they are from each other", abs(pill[2] - got["list"][3] - 14) < 1.5
                  and abs(got["heat"][2] - pill[3] - 14) < 1.5 and abs(got["list"][2] - got["today"][3] - 14) < 1.5, got)
            check(name + "... its text in the middle", abs((got["text"][0] + got["text"][1]) - (pill[0] + pill[1])) < 2
                  and abs((got["text"][2] + got["text"][3]) - (pill[2] + pill[3])) < 3, got)
    save({"page_tint": "accent"})
    env.theme(False)


# --- the sidebar's rows under a finger -------------------------------------------------------------------------------------
HAS, OPEN, TOP, SEARCHES = 1, 2, 4, 8
LONG = "03_Differentiation_of_T_cells_and_where_each_of_them_goes"


def some_rows():
    short = [[100 + i, SEARCHES, 1, f"Tag {i:02d}"] for i in range(60)]
    deep = [[7, SEARCHES, 1, LONG]]
    for n, name in ((6, "02_Lymphocytes"), (5, "02_Immunology"), (4, "#FirstAid"), (3, "#AK_Step1_v12")):
        deep = [[n, HAS | OPEN | SEARCHES, 1, name, deep]]
    return [[1, HAS | OPEN | TOP | SEARCHES, 0, "Tags", short[:22] + deep + short[22:]]]


async def sideways(ctx):
    pg = await ctx.new_page()
    await pg.set_viewport_size({"width": 314, "height": 690})
    await pg.add_init_script("window.sent = []; window.pycmd = m => { sent.push(JSON.parse(m.slice(4))); };")
    await pg.goto("data:text/html,<p>")
    await pg.set_content(sidelook.html(sidelook.look(), ""))
    await pg.evaluate("rows => kcs.show(rows, 1, 1, 0)", some_rows())
    touch = await ctx.new_cdp_session(pg)

    async def state():
        return await pg.evaluate("""() => { const a = document.querySelector('#every .all'), m = new DOMMatrix(getComputedStyle(a).transform);
            const n = [...document.querySelectorAll('.r')].find(r => r.lastChild.textContent.startsWith('03_')), l = n ? n.lastChild.getBoundingClientRect() : {};
            return { x: Math.abs(m.m41), y: document.getElementById('every').scrollTop, end: n ? l.right : null, high: l.top, sent: sent.splice(0).filter(m => m.do !== 'ready' && m.do !== 'shown') }; }""")

    async def swipe(dx, dy, at=(200, 400), steps=14, wait=0, stop=False):
        began = time.time()

        async def send(kind, ms, *points):
            """(The page goes by an event's own time: a flick is as fast on a busy computer.)"""
            await touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y} for x, y in points], "timestamp": began + ms / 1000})

        await send("touchStart", 0, at)
        if wait:
            await pg.wait_for_timeout(wait)
        for i in range(1, steps + 1):
            await send("touchMove", wait + 10 * i, (at[0] + dx * i / steps, at[1] + dy * i / steps))
            await pg.wait_for_timeout(10)
        if stop:
            await pg.wait_for_timeout(120)
        during = await state()
        await send("touchEnd", wait + 10 * steps + (130 if stop else 10))
        await pg.wait_for_timeout(560)
        # (it glides there, frame by frame: on a busy computer for longer)
        await pg.evaluate("""async () => { const at = document.querySelector('#every .all').style;
            for (let was = at.transform, same = 0; same < 3; was = at.transform) {
                await new Promise(requestAnimationFrame);
                same = at.transform === was ? same + 1 : 0; } }""")
        return during, await state()

    high = await pg.evaluate("() => [...document.querySelectorAll('.r')].slice(0, 3).map(r => r.getBoundingClientRect().height)")
    check("rows are twice their text high (they were three times)", high == [2 * textsize.px(16) + 4] + [2 * textsize.px(16)] * 2, high)

    async def to(top):
        await pg.evaluate("y => { document.getElementById('every').scrollTop = y; }", top)
        await pg.wait_for_timeout(60 if (await state())["x"] == 0 else 600)

    row = 2 * textsize.px(16)
    await to(30 * row)  # (short names only)
    for dx, dy in ((-120, 0), (120, 0), (-120, 25)):
        during, after = await swipe(dx, dy)
        check(f"every name in sight fits: a finger that goes {dx}, {dy} moves nothing sideways", during["x"] == after["x"] == 0 and after["sent"] == [], during, after)
    await to(8 * row)
    began = await state()
    check("(a name in sight that doesn't fit)", began["end"] > 320 and 0 < began["high"] < 690, began)
    for angle in (90, 70, 50, 40, 30):  # (from level: iOS took anything below 45 as sideways)
        dx, dy = -150 * math.cos(math.radians(angle)), -150 * math.sin(math.radians(angle))
        during, after = await swipe(dx, dy)
        check(f"a finger {angle} degrees from level: nothing goes sideways", during["x"] == after["x"] == 0 and after["sent"] == [], during, after)
        if angle > 45:  # (here in Chromium; iOS takes the upright part of any)
            check("... and the list scrolls", after["y"] - began["y"] > 25, began, after)
        await to(8 * row)
    needs = math.ceil(began["end"] + 14 - 314)
    during, after = await swipe(-60, 0, stop=True)
    check("a level one takes the rows along, from where it became clear", 40 <= during["x"] <= 50 and after["x"] == during["x"], during, after)
    check("... and isn't a tap", after["sent"] == [], after)
    during, after = await swipe(-190, 8, at=(290, 400))
    check("... as far as the longest name in sight needs, no further", abs(after["x"] - needs) < 1 and abs(after["end"] - 300) < 1.5, needs, during, after)
    during, after = await swipe(-60, -110)
    check("moved over, a slanted one still only goes up and down", during["x"] == after["x"] == needs and after["y"] > during["y"] - 1, during, after)
    during, after = await swipe(200, 0, at=(60, 400))
    check("... and a level one back brings it back", after["x"] == 0, during, after)
    during, after = await swipe(-60, 0, at=(290, 400), steps=5)
    check("a quick one goes on a little", during["x"] < after["x"] <= needs, during, after)
    await swipe(-190, 0, at=(290, 400))
    await pg.evaluate("y => { document.getElementById('every').scrollTop = y; }", 40 * row)
    await pg.wait_for_timeout(120)
    at_once = await state()
    await pg.wait_for_timeout(600)
    after = await state()
    check("scrolled on to names that fit: it goes back by itself, once the list stands still", abs(at_once["x"] - needs) < 1 and after["x"] == 0, at_once, after)
    await to(8 * row)
    await swipe(-190, 0, at=(290, 400))
    shut = some_rows()
    shut[0][4][22][1], shut[0][4][22][4:] = HAS | SEARCHES, []
    await pg.evaluate("rows => kcs.show(rows, 1, 2, 9)", shut)
    await pg.wait_for_timeout(600)
    after = await state()
    check("the row that holds the long name closed: back too", after["x"] == 0 and after["end"] is None, after)
    await pg.evaluate("rows => kcs.show(rows, 1, 3, 9)", some_rows())
    await to(0)
    for off, what in ((-12, "open"), (6, "open"), (14, "tap"), (60, "tap")):
        x, y = await pg.evaluate("() => { const b = document.querySelector('.r').children[1].getBoundingClientRect(); return [b.left, b.top + b.height / 2]; }")
        await pg.touchscreen.tap(x + off, y)
        await pg.wait_for_timeout(60)
        after = await state()
        check(f"a tap {off} px from an icon's left: {what}", [m["do"] for m in after["sent"]] == [what], after)
    during, after = await swipe(-100, 0, at=(200, 300), wait=560)
    check("a finger that rested first opened the menu, and moves nothing", during["x"] == after["x"] == 0
          and [m["do"] for m in during["sent"] + after["sent"]] == ["hold"], during, after)

    many = [[1, HAS | OPEN | TOP | SEARCHES, 0, "Tags", [[10 + i, SEARCHES, 1, f"#Source{i % 40}_{i:05d}_a_name_that_is_too_long_for_it"] for i in range(25600)]]]
    await pg.evaluate("rows => kcs.show(rows, 1, 4, 9)", many)
    await to(400000)
    took = await pg.evaluate("""() => { const t = (type, x) => new TouchEvent(type, { bubbles: true, touches: [new Touch({ identifier: 1, target: document.elementFromPoint(150, 300), clientX: x, clientY: 300 })] });
        const out = []; for (let i = 0; i < 7; i++) { document.elementFromPoint(150, 300).dispatchEvent(t('touchstart', 200)); const a = performance.now();
            document.elementFromPoint(150, 300).dispatchEvent(t('touchmove', 180)); out.push(performance.now() - a);
            document.dispatchEvent(new TouchEvent('touchend', { bubbles: true, touches: [] })); } return out.sort((a, b) => a - b); }""")
    check("25,600 tags open: finding out how far they go takes a quarter of a frame at most", took[0] < 4, took)
    await pg.close()


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 393, "height": 852}, has_touch=True)
        pg = await ctx.new_page()
        await deck_list(pg)
        await pg.close()
        await sideways(ctx)
        await browser.close()


asyncio.run(pages())

# --- Browse -----------------------------------------------------------------------------------------------------------------
class Web(web94.FakeWeb):
    def cleanup(self):
        pass


aqt.webview.AnkiWebView = Web
sidepage.AnkiWebView, sidepage.possible, sidepage.failed = Web, lambda: True, ""
browse84._fill(env.mw.col)


def native(label):
    alone = Qt.ApplicationAttribute.AA_DontCreateNativeWidgetSiblings
    QCoreApplication.setAttribute(alone, True)
    label.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)
    ui39.native(label)
    QCoreApplication.setAttribute(alone, False)


def begin(wide=ui39.W, high=ui39.H):
    global b, form, table, split, card, search, line
    b = browse84.opened(env)
    aqt.dialogs._dialogs["Browser"][1] = b  # (as when Anki opens it)
    b.centralWidget().setMinimumWidth(1)  # (Kioku's own, on a phone)
    b.showSidebar(False)
    form, table, split, search = b.form, b.form.tableView, b.form.splitter, b.form.searchEdit
    line = b._kc_line
    b.resize(wide, high)
    env.settle()
    card = next(w for w in b.findChildren(QLabel) if w.text() == "(editor)")
    native(card)
    form.fieldsArea.hide()  # (one that is made this late gets its place as it is shown)
    env.settle()
    form.fieldsArea.show()
    env.settle()


def box(w):
    at = w.mapTo(b, QPoint(0, 0))
    return QRect(at.x(), at.y(), w.width(), w.height())


def ios_view(label=None):
    label = label or card
    at, window = [0, 0], label.windowHandle()
    while window is not None and window is not b.windowHandle():
        at = [at[0] + window.x(), at[1] + window.y()]
        window = window.parent()
    return QRect(*at, *(int(v) for v in ui39.native_frame(label)[2:]))


def choose(*rows):
    table.clearSelection()
    for r in rows:
        table.selectionModel().select(table.model().index(r, 0), QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
    env.settle()


env.mw.toolbarWeb = None
begin()
choose(3)
top = box(card)
check("upright: the card on top, the list under it", top.bottom() < box(table).top() and card.isVisible() and table.isVisible(), top, box(table))
check("... the search field over both, the count right over the list", box(search).bottom() <= top.top() and top.bottom() < box(line).top()
      and box(line).bottom() <= box(table).top() + 1, box(search), top, box(line), box(table))
check("... all as wide as the page", all(abs(box(w).left() - 16) <= 1 and abs(box(w).right() - (ui39.W - 17)) <= 1 for w in (card, table, search)),
      box(card), box(table), box(search))
check("... the card clear of the keyboard, the list with room for five rows and more", top.bottom() < 852 - 336 and box(table).height() > 5 * 49, top, box(table))
check("... and iOS's view of the editor is where the editor is", ios_view() == top, ios_view(), top)
check("Anki finds its two parts: the first is the list's, the second the card's", split.widget(0).isAncestorOf(table) and split.widget(1).isAncestorOf(card)
      and not split.widget(1).isAncestorOf(table))
bar_between = next(split.handle(i) for i in (0, 1) if split.handle(i).isVisible())
check("one bar between the two", box(bar_between).top() > top.bottom() - 1 and box(bar_between).bottom() < box(line).top() + 1, box(bar_between))

# several, or none
place, said = box(table), next((w for w in b.findChildren(QLabel) if "selected" in w.text() or "No Results" in w.text() or w.text() == ""
                                and form.verticalLayoutWidget.isAncestorOf(w)), None)
shown = table.verticalScrollBar().value()
choose(3, 4, 6)
check("several chosen: the rows stay where they are", box(table) == place and table.verticalScrollBar().value() == shown, box(table), place)
what = table._kc_choosing.bar  # (-138: with their number stands what can be done with them; t138_browsechoose.py)
check("... and the card's place says how many", not card.isVisible() and not said.isVisible() and what.isVisible() and what.count.text() == "3 Selected"
      and box(what) == top, what.count.text(), box(what), top)
choose(5)
check("one again: the card, in its place", card.isVisible() and not said.isVisible() and box(card) == top and box(table) == place, box(card), top)
choose()
check("none: how to see one", said.isVisible() and said.text() == "Tap a card to see it here.", said.text())
b.search_for("tag:nothing_has_this")
env.settle()
check("nothing found says so", said.isVisible() and said.text() == "No Results" and not card.isVisible(), said.text())
b.search_for("")
env.settle()
check("found again: a card is chosen, and there", card.isVisible() and not said.isVisible() and box(card) == top, box(card), top)
b.table.toggle_state(True, "")
env.settle()
b.on_all_or_selected_rows_changed()
choose()
check("notes are called notes", said.isVisible() and said.text() == "Tap a note to see it here.", said.text())
b.table.toggle_state(False, "")
env.settle()
choose(3)

# the sidebar's button
from kioku.windows import TitleBar  # noqa: E402

bar = b.findChild(TitleBar)
buttons = {w.accessibleName(): w for w in bar.findChildren(QPushButton)}
back, side = buttons["Back"] if "Back" in buttons else bar.findChildren(QPushButton)[0], buttons["Sidebar"]


def in_bar(w):
    at = w.mapTo(bar, QPoint(0, 0))
    return QRect(at.x(), at.y(), w.width(), w.height())


check("the sidebar's button is beside Back, left of the title", in_bar(back).right() < in_bar(side).left() < 80 and in_bar(side).right() < in_bar(bar._title).left(),
      in_bar(back), in_bar(side), in_bar(bar._title))
check("... with ⋯ alone at the right, 12 from the edge", in_bar(buttons["More"]).right() == bar.width() - 13, in_bar(buttons["More"]), bar.width())
check("... and the title in the middle", abs(in_bar(bar._title).center().x() - bar.width() / 2) <= 1 and bar._title.text().startswith("Browse ("), in_bar(bar._title),
      bar._title.text())
zone = bar._kc_back_tap
check("Back's part of the bar ends before it", zone.on_zone(4, 20) and zone.on_zone(55, 20) and not zone.on_zone(in_bar(side).left(), 20)
      and not zone.on_zone(in_bar(side).center().x(), 30))
tapped = []
bar._kc_back_tap.button.clicked.connect(lambda *_: tapped.append("back"))
QTest.mouseClick(side, Qt.MouseButton.LeftButton)
env.settle()
check("a tap on it opens the sidebar", not b.sidebarDockWidget.isHidden() and tapped == [], tapped)
check("... which moves the card and the list aside together", box(card).left() > 290 and box(card).left() == box(table).left() and ios_view() == box(card),
      box(card), box(table), ios_view())
choose(3, 4)
check("... several chosen beside it: nothing jumps", box(table).top() == place.top() and what.isVisible() and box(what).left() == box(table).left(), box(table), place)
choose(3)
QTest.mouseClick(side, Qt.MouseButton.LeftButton)
env.settle()
check("... and another closes it", b.sidebarDockWidget.isHidden() and box(card) == top and ios_view() == top and box(table) == place, box(card), ios_view(), box(table))


# turned
def turn(wide, high):
    """The phone turned: Kioku fits its windows to the screen."""
    ui39.windows._screen_available = lambda: QRect(0, 0, wide, high)
    b.setGeometry(0, 0, wide, high)
    env.settle()


turn(852, 393)
check("sideways: as Anki has it, the list with the search field over it, the card beside them", split.orientation() == Qt.Orientation.Horizontal
      and box(table).right() < box(card).left() and box(search).right() < box(card).left() and box(search).bottom() < box(table).top()
      and box(card).top() < box(table).top(), box(search), box(table), box(card))
check("... Anki's own places for them, and iOS's view with the card", split.widget(1) is form.verticalLayoutWidget and split.widget(0) is form.widget
      and ios_view() == box(card), ios_view(), box(card))
choose(3, 4)
check("... several chosen: what can be done with them beside the list", what.isVisible() and not card.isVisible() and box(what).left() > box(table).right()
      and what.count.text() == "2 Selected", box(table), box(what))
choose()
check("... none: the list has all the room, as ever", not form.verticalLayoutWidget.isVisible() and box(table).width() > 700, box(table))
choose(3, 4)
turn(ui39.W, ui39.H)
check("upright again, with several chosen: the room is there, and says so", box(table).top() > 400 and what.isVisible() and what.count.text() == "2 Selected"
      and box(what).bottom() < box(table).top(), box(table), box(what))
choose(3)
check("... and one: the card on top", box(card).bottom() < box(table).top() and card.isVisible() and ios_view() == box(card), box(card), box(table), ios_view())

# the bar between the two, and the heights kept
split.setSizes([250, 470])
env.settle()
asked = split.sizes()
heights = box(card).height(), box(table).height()
check("(the bar moved: a smaller card)", heights[0] < top.height() - 40 and heights[1] > place.height() + 40, heights)
closed = b
b._closeWindow()
env.settle()
begin()
choose(3)
check("closed and opened: the heights it was left with", abs(box(card).height() - heights[0]) <= 3 and abs(box(table).height() - heights[1]) <= 3,
      heights, box(card), box(table))
# what Anki reads without this: the list first
key = next(k for k in env.mw.pm.profile if k.startswith("editor3") or "editor3" in k)
plain = QSplitter(Qt.Orientation.Vertical)
for _ in range(2):
    plain.addWidget(QWidget())
plain.resize(300, sum(asked) + plain.handleWidth())
plain.restoreState(env.mw.pm.profile[key])
check("what is saved has the list first, as Anki wants it", abs(plain.sizes()[0] - asked[1]) <= 12 and abs(plain.sizes()[1] - asked[0]) <= 12, plain.sizes(), asked)
QTest.mouseDClick(next(split.handle(i) for i in (0, 1) if split.handle(i).isVisible()), Qt.MouseButton.LeftButton)
env.settle()
check("a double tap on the bar makes them alike", abs(split.sizes()[0] - split.sizes()[1]) <= 2, split.sizes())

# the setting
from kioku.custom.settings import apply  # noqa: E402


def switch(on):
    save({"card_on_top": on})
    apply.apply_change({"card_on_top"})
    env.settle()


switch(False)
check("the setting off: Anki's order, at once", box(table).bottom() < box(card).top() and box(search).bottom() < box(table).top()
      and split.widget(1) is form.verticalLayoutWidget and ios_view() == box(card), box(search), box(table), box(card), ios_view())
choose(3, 4)
what = table._kc_choosing.bar
check("... and its ways: several chosen, what can be done with them under the list", what.isVisible() and box(table).bottom() < box(what).top(), box(table), box(what))
choose()
check("... none: the list has all the room", box(table).bottom() > 800, box(table))
switch(True)
choose(3)
check("... on again", box(card).bottom() < box(table).top() and box(search).bottom() <= box(card).top() and ios_view() == box(card), box(card), box(table))
env.theme(True)
gui_hooks.theme_did_change()
env.settle()
choose()
said = next(w for w in b.findChildren(QLabel) if w.text() == "Tap a card to see it here.")
grab = said.grab().toImage()
light = max(grab.pixelColor(x, y).lightness() for x in range(0, grab.width(), 1) for y in range(grab.height() // 2 - 12, grab.height() // 2 + 12))
check("dark: the text is light", light > 110, light)
b._closeWindow()
env.settle()
check("closed: nothing left of it on the window", "widget" not in split.__dict__ and "saveState" not in split.__dict__)
done()
