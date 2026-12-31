"""-121: Browse's columns on a phone (browselist.py and its list*.py), the sidebar's width (sidewidth.py), Select All in ⋯ and narrower
menus. Anki's own Browse on its engine, at an iPhone's size, a finger through Qt's own scroller.

    python3 t121.py
"""
import os
import re
import sys
import time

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


import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import browse84  # noqa: E402
from aqt.qt import QApplication, QColor, QMenu, QPainter, QPixmap, QPoint, QPushButton, QScroller, Qt, QTimer  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.browse import listfit, listplaces, listsort  # noqa: E402
from kioku.custom.input import flicks, glide, scrolling  # noqa: E402
from kioku.custom.ui import look, menupanel, menus, symbols, textsize  # noqa: E402

col = env.mw.col
browse84._fill(col)
for i, c in enumerate(col.find_cards("")):  # (studied ones, with lapses of their own)
    if i % 4:
        card = col.get_card(c)
        card.type = card.queue = 2
        card.ivl, card.due, card.factor, card.reps, card.lapses = 9 + i, col.sched.today + i % 9, 2500, 3 * i, (i * 7) % 23
        col.update_card(card)


class Frames:  # (the screen's frames, which glide.py moves a flicked list with: t108.py)
    def __init__(self, call):
        self.timer, self.call, self.n = QTimer(env.mw), call, 0
        self.timer.setInterval(4)
        self.timer.timeout.connect(self.tick)

    def now(self):
        return time.monotonic()

    def run(self, yes):
        self.n = int(self.now() * 60)
        (self.timer.start if yes else self.timer.stop)()

    def tick(self):
        n = int(self.now() * 60)
        if n != self.n:
            self.n = n
            self.call((n + 1) / 60)


glide._state.frames = Frames
b = browse84.opened(env)
aqt.dialogs._dialogs["Browser"][1] = b
b.showSidebar(False)
table, model, view = b.table, b.table._model, b.form.tableView
fit, line, places, slide = b._kc_list, b._kc_line, b._kc_list.places, b._kc_list.slide
head, across, down = view.horizontalHeader(), view.horizontalScrollBar(), view.verticalScrollBar()
scrolling.scan(b)


def settle(ms=0):
    for _ in range(4):
        env.settle()
    if ms:
        QTest.qWait(ms)
        env.settle()


settle()
L, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


def finger(w, path, step=8, hold=0):
    win = b.windowHandle()
    at = [w.mapTo(b, QPoint(*p)) for p in path]
    QTest.mousePress(win, L, NONE, at[0])
    if hold:
        QTest.qWait(hold)
    for p in at[1:]:
        QTest.mouseMove(win, p)
        QTest.qWait(step)
    QTest.mouseRelease(win, L, NONE, at[-1])


def rest():
    scroller, end = QScroller.scroller(view.viewport()), time.time() + 6
    while time.time() < end and (scroller.state() != QScroller.State.Inactive or getattr(getattr(view, "_kc_glide", None), "going", False)):
        QTest.qWait(10)
    settle(flicks.DOUBLE_TAP_MS + 60)


def names():
    return [c.key for c in places.columns]


def tap(key):
    c = next(c for c in places.columns if c.key == key)
    finger(line.names, [(line.names.left() + c.x - slide.x + c.wide // 2, line.names.height() // 2)] * 2)
    settle(30)


def values(key, n=8):
    c = next(c for c in places.columns if c.key == key)
    return [c.text(model.get_row(model.index(i, 0))) for i in range(n)]


def lapses(order):
    return [col.get_card(c).lapses for c in order]


# --- the head and the places -------------------------------------------------------------------------------------------
check("the first column's name over the rows, the others' under it", line.first.text() == "Sort Field ↑"
      and [c.name for c in places.columns] == ["Card Type", "Deck", "Due"], (line.first.text(), names()))
check("each in its own place, all in the width there is", places.over == 0 and across.maximum() == 0
      and all(a.x + a.wide + listplaces.GAP == z.x for a, z in zip(places.columns, places.columns[1:]))
      and places.columns[-1].x + places.columns[-1].wide == view.viewport().width() - listplaces.RIGHT,
      [(c.key, c.x, c.wide) for c in places.columns])
check("the head stands over the list", line.geometry().bottom() < view.geometry().top() + 2 and view.height() > 245, view.height())
before = col.get_config("activeCols"), col.get_config("sortType")

# --- sorted by what isn't among Anki's columns ----------------------------------------------------------------------------
view.selectRow(40)
settle(700)
check("a card far down is chosen", down.value() > 0)
listsort.sort_by(b, "cardLapses")
settle(700)
got = values("cardLapses")
check("sorted by lapses: how many, on each card, most first", got == [str(n) for n in lapses(model._items[:8])]
      and lapses(model._items) == sorted(lapses(model._items), reverse=True) and int(got[0]) > 0, got)
check("... its name is there too, with which way", places.columns[-1].name == "Lapses ↓" and places.columns[-1].sorted, names())
check("... the first column's name has lost its arrow", line.first.text() == "Sort Field")
check("... the list starts at its top, the card is still chosen", down.value() == 0 and table.len_selection() == 1)
check("... Anki's own columns are as they were", col.get_config("activeCols") == before[0] and model.len_columns() == 4
      and model.columnCount() == 4 and all(len(r.cells) == 4 for r in model._rows.values()))
tap("cardLapses")
got = values("cardLapses")
check("a tap on the name turns it round", got == [str(n) for n in lapses(model._items[:8])] and got[0] == "0"
      and places.columns[-1].name == "Lapses ↑", got)
tap("cardDue")
check("a tap on another sorts by that", table._state.sort_column == "cardDue" and names() == ["template", "deck", "cardDue"], names())
line.first.click()
settle(30)
check("and on the first column's name", table._state.sort_column == "noteFld" and line.first.text().startswith("Sort Field "))
for key in ("cardMod", "cardReps", "difficulty", "originalPosition", "noteCrt", "noteTags", "note"):
    listsort.sort_by(b, key)
    settle()
    c = next((c for c in places.columns if c.key == key), None)
    wide = max((places._width(c, c.text(model.get_row(model.index(i, 0)))) for i in range(5)), default=0)
    check(f"by {key}: shown, with room", c is not None and c.sorted and (c.words or wide <= c.wide) and slide.sees(c), names())

# --- which columns ------------------------------------------------------------------------------------------------------------
listsort.sort_by(b, "cardLapses")
settle()
view.selectRow(2)
settle()
chosen = table.get_selected_card_ids()
rows = {r[0]: r for r in listsort.choices(b)}
check("Columns: Anki's, the shown ones ticked", len(rows) == len(model.columns) and {n for n, r in rows.items() if r[2]}
      == {"Sort Field", "Card Type", "Due", "Deck"}, [n for n, r in rows.items() if r[2]])
for name in ("Interval", "Reviews", "Lapses", "Tags"):
    rows[name][1]()
    settle()
check("... more of them: Anki's own now", col.get_config("activeCols") == ["noteFld", "template", "cardDue", "deck", "cardIvl", "cardReps",
                                                                          "cardLapses", "noteTags"], col.get_config("activeCols"))
check("... text first, then dates and numbers", names() == ["template", "deck", "noteTags", "cardDue", "cardIvl", "cardReps", "cardLapses"], names())
check("... the chosen card stays chosen", table.get_selected_card_ids() == chosen)
check("... wider than the phone: the bar across has what is over", places.over > 0 and across.maximum() == places.over, (places.over, across.maximum()))
check("... one column to Qt still", [head.isSectionHidden(i) for i in range(8)] == [False] + [True] * 7)
check("... and the one it is sorted by is in sight", slide.sees(places.columns[-1]) or slide.x > 0, (slide.x, places.over))

# --- sideways -----------------------------------------------------------------------------------------------------------------------
slide.go(0)
settle()
port = view.viewport()
finger(port, [(300 - 8 * i, 150 + i // 4) for i in range(16)])
rest()
check("a swipe across moves the columns, not the list", slide.x > 40 and across.value() == slide.x and down.value() == 0, (slide.x, down.value()))
check("... and chooses nothing", table.get_selected_card_ids() == chosen)
at = slide.x
finger(port, [(200 + (i % 3), 230 - 8 * i) for i in range(16)])
rest()
check("one up moves the list, not the columns, though it isn't straight", down.value() > 60 and slide.x == at, (down.value(), slide.x, at))
finger(port, [(200, 100), (200, 100)])
settle(800)
check("a tap chooses a card and leaves the columns where they are", table.len_selection() == 1 and slide.x == at == across.value(), (slide.x, at))
for name, go in (("the next card", b.onNextCard), ("a search", b.search), ("another order", table._reverse)):
    go()
    settle(60)
    check(f"... so does {name}", slide.x == min(at, places.over) == across.value(), (slide.x, at, places.over))
finger(line.names, [(200 + 8 * i, 12) for i in range(12)])
settle()
check("a finger on the names moves them too, and sorts nothing", slide.x < at and table._state.sort_column == "cardLapses", (slide.x, at))
slide.go(10 ** 6)
settle()
last = places.columns[-1]
check("no further than the last column", slide.x == places.over and last.x + last.wide - slide.x == port.width() - listplaces.RIGHT)

# --- a flick goes on (glide.py), and a tap after it counts ---
slide.go(0)
view.scrollToTop()
settle()
finger(port, [(330 - 14 * i, 150) for i in range(12)])
let = slide.x
rest()
check("a flick across goes on after the finger lifts", slide.x > let or let == places.over, (let, slide.x, places.over))
finger(port, [(200, 200), (200, 200)])
settle(100)
check("... and a tap after it chooses its card", view.currentIndex().row() == view.indexAt(QPoint(200, 200)).row() >= 0)
at = down.value(), slide.x
finger(port, [(200 + i % 3, 250 - 14 * i) for i in range(12)])
rest()
check("... a flick up after that moves only the list", down.value() > at[0] and slide.x == at[1], (at, down.value(), slide.x))

# --- several chosen by a hold, and a hold on a name ------------------------------------------------------------------------------------
view.scrollToTop()
finger(port, [(200, 30), (200, 30)])
settle(600)
finger(port, [(200, 90), (201, 90)], hold=700)
settle(100)
check("a hold takes a card, and that alone", table.len_selection() == 1, table.len_selection())  # (the open one came along until -138)
finger(port, [(200, 150)] + [(200 + i, 150 + 2 * i) for i in range(12)], hold=700)
rest()
check("... another one adds its own, also when the finger moves on after it", table.len_selection() == 2, table.len_selection())
shown = []
keep, menus.show = menus.show, lambda _p, items, *a, **k: shown.append(items)
finger(line.names, [(60, 12), (60, 12)], hold=600)
line.menu()
menus.show = keep
was = col.get_config("activeCols")
QTest.qWait(600)
finger(line.names, [(60, 12)] + [(60 + i % 2, 12 + i // 9) for i in range(20)] + [(60, 26)], hold=700)
settle(60)
check("a hold on a name, by a finger that trembles: the list of columns stays and nothing in it is chosen",
      bool(menus._open) and menus._open[0].isVisible() and col.get_config("activeCols") == was, col.get_config("activeCols"))
if menus._open:
    menus._open[0].hide()
settle()
check("a hold on a name asks which columns", len(shown) == 2 and [r[0] for r in shown[0]] == sorted(rows, key=str.lower), shown[:1])
check("Sort has them too", [r[0] for r in shown[1][:3]] == ["Show Cards", "Show Notes", "Columns"] and shown[1][3] is None)

# --- Cards and Notes, and a wide screen ---------------------------------------------------------------------------------------------------
listsort.sort_by(b, "cardEase")
settle()
dict((r[0], r[1]) for r in listsort.modes(b))["Show Notes"]()
settle()
check("notes: their own columns and order, by the day they were made at first", table.is_notes_mode()
      and next(c for c in places.columns if c.sorted).key == "noteCrt" and line.first.text() == "Sort Field", names())
listsort.sort_by(b, "cardLapses")
settle()
check("... by lapses", values("cardLapses", 1)[0] not in ("", "0") and places.columns[-1].name == "Lapses ↓", values("cardLapses", 3))
dict((r[0], r[1]) for r in listsort.modes(b))["Show Cards"]()
settle()
check("cards again as they were", next(c for c in places.columns if c.sorted).key == "cardEase")
listfit.NARROW = 300
fit.apply()
settle()
check("a wide screen: Anki's table with all its columns", not head.isHidden() and not any(head.isSectionHidden(i) for i in range(head.count()))
      and head.count() == 8 and line.isHidden())
view.viewport().repaint()
check("... whose rows have only them", all(len(r.cells) == 8 and not hasattr(r, "kc_more") for r in
                                           [model.get_row(model.index(i, 0)) for i in range(3)]))
listfit.NARROW = 700
fit.apply()
settle()
check("the list again", values("cardEase", 1)[0] and fit.listed)

# --- the table's header keeps up with the columns -------------------------------------------------------------------------------------------


def header_is_right():
    return head.count() == model.len_columns() and head.length() == sum(head.sectionSize(i) for i in range(head.count()))


def everywhere():
    """A tap at any place of a row's width finds the row, and the bar has what is over."""
    return all(view.indexAt(QPoint(x, 30)).isValid() for x in range(4, port.width() - 1, 12)) and across.maximum() == places.over


def wide(yes):
    listfit.NARROW = 300 if yes else 700
    fit.apply()
    settle()


def column(name):
    next(r for r in listsort.choices(b) if r[0] == name)[1]()
    settle()


listsort.sort_by(b, "difficulty")
settle()
column("Ease")
dict((r[0], r[1]) for r in listsort.modes(b))["Show Notes"]()
settle()
dict((r[0], r[1]) for r in listsort.modes(b))["Show Cards"]()
settle()
check("a column more, then Notes and back: taps and swipes reach everything", header_is_right() and everywhere(),
      (head.length(), across.maximum(), places.over))
wide(True)
check("... as a table: its header has the columns there are, the sort stays", header_is_right() and head.count() == 9
      and table._state.sort_column == "difficulty" == col.get_config("sortType"), (head.count(), table._state.sort_column))
wide(False)
check("... and the list again", everywhere() and table._state.sort_column == "difficulty")
for name in ("Ease", "Reviews", "Tags"):
    column(name)
wide(True)
view.viewport().repaint()
check("fewer columns, then a table: none that doesn't exist", header_is_right() and head.count() == 6 and not head.isHidden(), head.count())
head.moveSection(head.visualIndex(3), 0)  # (Deck to the front, in the table)
settle()
wide(False)
check("the first column is the one put first", places.first == "deck" and line.first.text() == "Deck")
view.selectRow(5)
settle()
b.onLastCard()
settle()
check("Last Card is in sight", port.rect().intersects(view.visualRect(model.index(59, head.logicalIndex(0)))), down.value())
b.onFirstCard()
settle()
check("First Card too", down.value() == 0, down.value())
wide(True)
head.moveSection(head.visualIndex(0), 0)
settle()
wide(False)
# more columns than the layout that was kept here, chosen on a computer
b.closeWithCallback(lambda: None)
settle(100)
here = col.get_config("activeCols")
col.set_browser_card_columns([*here, "cardMod", "noteMod", "noteCrt"])
b = browse84.opened(env)
aqt.dialogs._dialogs["Browser"][1] = b
b.showSidebar(False)
table, model, view = b.table, b.table._model, b.form.tableView
fit, line, places, slide = b._kc_list, b._kc_line, b._kc_list.places, b._kc_list.slide
head, across, down, port = view.horizontalHeader(), view.horizontalScrollBar(), view.verticalScrollBar(), view.viewport()
scrolling.scan(b)
settle()
check("columns from a computer: taps and swipes reach everything", len(places.columns) >= 8 and places.over > 0 and everywhere(),
      (across.maximum(), places.over))
wide(True)
sizes = [head.sectionSize(i) for i in range(head.count() - 1)]
check("... and none of them has the list's width in the table", header_is_right() and max(sizes) <= 200, sizes)
wide(False)
for key in ("cardMod", "noteMod", "noteCrt"):
    table._on_column_toggled(False, key)
settle()

# --- the value is always the shown column's own -------------------------------------------------------------------------------------------------
from aqt import gui_hooks  # noqa: E402

listsort.sort_by(b, "cardReps")
settle()
model._block_updates = True  # (as while a search waits for its scores)
table._state.sort_column = "cardEase"
fit.apply()
check("another order that waits: no numbers of the one before", set(values("cardEase")) == {""}, values("cardEase"))
model._block_updates = False
model.mark_cache_stale()
fit.apply()
check("... its own when it is there", all(values("cardEase")), values("cardEase"))


def fill(item, _notes, row, active):
    if "kcTest" in active:
        row.cells[active.index("kcTest")].text = f"hub {item % 10}"


from aqt.browser.table import Column as AnkiColumn, Columns  # noqa: E402

gui_hooks.browser_did_fetch_row.append(fill)
model.columns["kcTest"] = AnkiColumn(key="kcTest", cards_mode_label="Hub", notes_mode_label="Hub", sorting_cards=Columns.SORTING_ASCENDING,
                                     sorting_notes=Columns.SORTING_ASCENDING, uses_cell_font=False, alignment=Columns.ALIGNMENT_START)
table._state.sort_column = "kcTest"
model.mark_cache_stale()
fit.apply()
check("an add-on's column too, when it isn't among the shown ones", all(v.startswith("hub ") for v in values("kcTest"))
      and "kcTest" not in table._state.active_columns, values("kcTest"))
gui_hooks.browser_did_fetch_row.remove(fill)
del model.columns["kcTest"]
listsort.sort_by(b, "cardReps")
settle()
deck = next(c for c in places.columns if c.key == "deck")
rows = [model.get_row(model.index(i, 0)) for i in range(60)]
row = max(rows, key=lambda r: places._width(deck, deck.text(r)))
full = min(places._width(deck, deck.text(row)), listplaces.MOST)
check("a text column has room for the longest there is, up to a limit", places.widest["deck"] == full, (places.widest, full))
pic = QPixmap(500, 60)
p = QPainter(pic)
deck.wide = places.widest["deck"] = 30  # (as if all before had short names)
deck.said.clear()
asked = [places.draw(p, row, 30, 20, 0, (QColor("black"), QColor("black"))) for _ in range(2)]
p.end()
check("a longer one that comes later asks for its room, once", asked == [False, True] and places.widest["deck"] == full, (asked, places.widest))
places.known = None  # (what they were made for: with 30, which only this test did)
fit.apply()
check("... and gets it", next(c.wide for c in places.columns if c.key == "deck") >= min(full, listplaces.LEAST))
sizes = [int(re.search(r"font-size: ([\d.]+)px", w.styleSheet()).group(1).split(".")[0]) for w in (line.first, line.text, line.sort)]
check("the head's names have one size", abs(sizes[0] - places.fonts[2].pixelSize()) <= 1 and sizes[0] <= sizes[1] <= sizes[2], (sizes, places.fonts[2].pixelSize()))

spread = listplaces.spread
check("places: what is over goes to the last text", spread([(50, True), (60, True), (40, False)], 300) == ([(0, 50), (64, 182), (260, 40)], 0))
check("places: text makes way", spread([(150, True), (150, True), (40, False)], 300)[1] == 0
      and [w for _x, w in spread([(150, True), (150, True), (40, False)], 300)[0]] == [116, 116, 40])
check("places: and is over at the least", spread([(150, True), (150, True), (200, False)], 300)[1] == 76 + 76 + 200 + 28 - 300)
check("places: none, one", spread([], 300) == ([], 0) and spread([(40, False)], 300) == ([(0, 300)], 0))

# --- ⋯ -----------------------------------------------------------------------------------------------------------------------------------------
shown.clear()
menus.show = lambda _p, items, *a, **k: shown.append(items)
b._kc_more.click()
menus.show = keep
top = shown[0]
check("⋯: Select All comes first", top[0] is b.form.actionSelectAll and top[1] is None and [r[0] for r in top[2:6]]
      == ["Sort By", "Columns", "Show Cards", "Show Notes"], top[:6])
check("... and is in Edit as before", b.form.actionSelectAll in b.form.menuEdit.actions())
top[0].trigger()
settle()
check("... it chooses all", table.len_selection() == 60 and view._kc_choosing.bar.count.text() == "60 Selected", line.text.text())  # (-138: said there)

# --- the menus -----------------------------------------------------------------------------------------------------------------------------------------
app = QApplication.instance()


def wide(names, icons=False, ticks=False):
    menu = QMenu(b)
    for n in names:
        menu.addAction(n).setCheckable(ticks)
    menupanel.dress(menu)
    menu.setProperty("kcIcons", icons)
    menu.setProperty("kcChecks", ticks)
    menu.style().unpolish(menu)
    menu.style().polish(menu)
    menu.ensurePolished()
    w, text = menu.sizeHint().width() - 2 * look.SHADOW, max(menu.fontMetrics().horizontalAdvance(n) for n in names)
    menu.deleteLater()
    return w, text


LONG = "Previous Card Information"
w, text = wide([LONG])
check("menus: as wide as the longest row and its margins", w == text + 12 + 12 + look.END, (w, text))
w, text = wide([LONG], ticks=True)
check("... with ticks too, without the room Qt adds for them twice", w == text + 12 + look.CHECKS + look.END + 4, (w, text))  # (4: Qt's least)
w, text = wide([LONG], icons=True)
check("... and with symbols", w == text + 12 + 12 + look.END_ICON and look.END_ICON - symbols.SIZE >= 8, (w, text))
check("short rows: 126 points", wide(["Edit", "Info"])[0] == 12 + 12 + look.LEAST + look.END == 126, wide(["Edit", "Info"]))

# --- the sidebar's width ---------------------------------------------------------------------------------------------------------------------------------
from kioku import windows  # noqa: E402
from kioku.custom.browse import sidewidth  # noqa: E402

profile, dock = aqt.mw.pm.profile, b.sidebarDockWidget


def button():  # (Kioku's, in the title bar)
    bar = b.findChild(windows.TitleBar)
    next(w for w in bar.findChildren(QPushButton)
         if w.accessibleName() == "Sidebar").click()
    settle(30)


def pull(to):
    x, y = dock.x() + dock.width() + 8, dock.y() + dock.height() // 2
    by, win = to - dock.width(), b.windowHandle()
    QTest.mousePress(win, L, NONE, QPoint(x, y))
    for i in range(1, 7):
        QTest.mouseMove(win, QPoint(x + by * i // 6, y))
        QTest.qWait(8)
    QTest.mouseRelease(win, L, NONE, QPoint(x + by, y))
    settle(30)


def turn(w, h):
    from aqt.qt import QRect

    ui39.windows._screen_available = lambda: QRect(0, 0, w, h)
    ui39.windows._manager._available_changed(ui39.windows._available())
    settle(60)


check("the sidebar: nothing is kept yet", sidewidth._kept() == {} and dock.isHidden())
button()
check("... its button shows it four fifths wide, as before", abs(dock.width() - int(b.width() * .8)) <= 2 and sidewidth._kept() == {}, dock.width())
pull(240)
check("... pulled narrower", abs(dock.width() - 240) <= 3 and sidewidth._kept() == {"up": dock.width()}, (dock.width(), sidewidth._kept()))
at = dock.width()
button()
button()
check("... hidden and shown: as wide as it was left", dock.width() == at, (dock.width(), at))
b.showSidebar(False)
b.showSidebar(True)
settle(30)
check("... by Anki's own way too", dock.width() == at, (dock.width(), at))
finger(dock, [(60, 200), (20, 200)])
settle()
check("... a finger in the sidebar itself keeps nothing", sidewidth._kept() == {"up": at})
turn(852, 393)
pull(300)
side = dock.width()
check("on its side: a width of its own", sidewidth._kept() == {"up": at, "side": side} and side != at, (sidewidth._kept(), side))
turn(393, 852)
check("upright again: the one from before", dock.width() == at, (dock.width(), at))
turn(852, 393)
check("and on its side again", dock.width() == side, (dock.width(), side))
turn(393, 852)
from kioku.custom.decks import sidebar  # noqa: E402

keep, sidebar.tablet = sidebar.tablet, lambda: True  # (an iPad's narrow window beside another app)
profile[sidewidth.KEPT] = {"up": at, "side": 700}
b.showSidebar(False)
button()
check("an iPad's narrow window: no wider than Kioku has it, and the cards still make way", b.width() < 600
      and abs(dock.width() - int(b.width() * .8)) <= 2 and b.form.centralwidget.minimumWidth() == 1, dock.width())
sidebar.tablet = keep
profile[sidewidth.KEPT] = {"up": at, "side": side}
b.showSidebar(False)
settle()
b.closeWithCallback(lambda: None)
settle(100)
b = browse84.opened(env)
dock = b.sidebarDockWidget
settle()
button()
check("Browse opened anew: as wide as it was left", dock.width() == at and aqt.mw.pm.profile[sidewidth.KEPT]["up"] == at, (dock.width(), at))
del aqt.mw.pm.profile[sidewidth.KEPT]
b.showSidebar(False)
button()
check("with none kept: as Kioku has it", abs(dock.width() - int(b.width() * .8)) <= 2, dock.width())

print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
