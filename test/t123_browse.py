"""-123: Browse on a phone: there before its cards are found (browseopen.py), opened for a card, Delete after a tap in the list's head and
after a search (browseside.py), the count after a delete, and the list on the phone's side (browselist.py). Anki's own Browse on its
engine, with 3,000 cards.

    KIOKU_APP=… KIOKU_REAL=… python3 t123_browse.py
"""
import os
import sys
import threading
import time

os.environ["UI39_SCREEN"], os.environ["UI39_SAFE"] = "393x852", "59,34"
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
import browse84  # noqa: E402
from anki.collection import AddNoteRequest  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.browser import browser as anki_browse  # noqa: E402
from aqt.browser.table import state  # noqa: E402
from aqt.qt import QApplication, QPoint, QRect, Qt  # noqa: E402
from aqt.taskman import TaskManager  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.browse import browseopen, listfit, listsort  # noqa: E402
from kioku.custom.decks import sidebar  # noqa: E402
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.ui import textsize  # noqa: E402

check("on unless it is turned off", custom.config.DEFAULTS["browse_behind"] is True)
custom.config.save({"browse_behind": True})
textsize.FACTOR[0] = 0.85
mw, col = env.mw, env.mw.col
deck, model = col.decks.id("Big"), col.models.by_name("Basic")
notes = []
for i in range(3000):
    note = col.new_note(model)
    note["Front"], note["Back"] = f"card {i:04d}", "x"
    notes.append(AddNoteRequest(note, deck))
col.add_notes(notes)
col.decks.select(deck)
b = browse84.opened(env)
b.closeWithCallback(lambda: None)


def settle(ms=0):
    for _ in range(4):
        env.settle()
    if ms:
        QTest.qWait(ms)
        env.settle()


settle(300)
mw.taskman = TaskManager(mw)
mw.taskman.with_progress = lambda task, on_done=None, parent=None, label=None, immediate=False, uses_collection=True, title="Anki": (
    mw.taskman.run_in_background(task, on_done, uses_collection=uses_collection))
mw.update_undo_actions = lambda: None
mw._increase_background_ops = lambda: gui_hooks.backend_will_block()
mw._decrease_background_ops = lambda: gui_hooks.backend_did_block()
QApplication.instance().focusWindowChanged.connect(scrolling._window_activated)  # (as scrolling._start does at the app's start)
aqt.dialogs._dialogs["Browser"][0] = anki_browse.Browser
L, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


def tap(b, w, x, y, hold=0):
    window, at = b.windowHandle(), w.mapTo(b, QPoint(x, y))
    QTest.mousePress(window, L, NONE, at)
    if hold:
        QTest.qWait(hold)
    QTest.mouseRelease(window, L, NONE, at)
    settle(60)


def opened(**how):
    aqt.dialogs._dialogs["Browser"][1] = None
    b = aqt.dialogs.open("Browser", mw, **how)
    settle(600)
    anki_browse.current_window = aqt.utils.current_window = lambda: b
    return b


def place(b):
    """The chosen row's top, the list's height."""
    view = b.form.tableView
    at = b.table._model.index(view.currentIndex().row(), view.horizontalHeader().logicalIndex(0))
    return view.visualRect(at).y(), view.viewport().height()


# --- opened for a card -----------------------------------------------------------------------------------------------------------------
ids = col.find_cards("deck:Big", col.get_browser_column("noteFld"))
for n, behind in ((5, True), (1500, True), (2990, True), (1500, False), (2990, False)):
    custom.config.save({"browse_behind": behind})
    b = opened(card=col.get_card(ids[n]))
    y, height = place(b)
    check(f"opened for card {n} of 3,000{'' if behind else ', searched first as Anki does'}: it is in sight in the list", b.card.id == ids[n] and b.form.tableView.currentIndex().row() == n
          and 0 <= y < height - 20, (b.form.tableView.currentIndex().row(), y, height))
    b.closeWithCallback(lambda: None)
    settle(300)
custom.config.save({"browse_behind": True})
b = opened()
view, fit, line = b.form.tableView, b._kc_list, b._kc_line
check("opened without one: from the first row", view.verticalScrollBar().value() == 0 and fit.listed)

# --- Delete after a tap in the head -------------------------------------------------------------------------------------------------------
for name, button in (("Sort", line.sort), ("the first column's name", line.first)):
    tap(b, view.viewport(), 100, 80)
    tap(b, button, button.width() // 2, button.height() // 2)
    popup = QApplication.activePopupWidget()
    if popup is not None:
        popup.close()
        settle(300)
    tapped = b.table.len_selection(), type(b.focusWidget()).__name__
    if not tapped[0]:
        tap(b, view.viewport(), 100, 80)
        tap(b, button, button.width() // 2, button.height() // 2)
    was = col.note_count()
    b.form.actionDelete.trigger()
    settle(600)
    check(f"a tap on {name}, then Delete: the chosen card goes", col.note_count() == was - 1, (was, col.note_count(), tapped))

for name, button in (("the first column's name", line.first), ("Sort", line.sort)):
    b.form.searchEdit.setFocus()
    tap(b, button, button.width() // 2, button.height() // 2)
    popup = QApplication.activePopupWidget()
    if popup is not None:
        popup.close()
        settle(200)
    check(f"the search field's keyboard goes with a tap on {name}", b.focusWidget() is view, type(b.focusWidget()).__name__)
tap(b, line.first, 5, line.first.height() // 2)  # (the order as it was)
b.form.searchEdit.setFocus()
b.search_for("deck:Big front:card*2*")
settle(300)
b.form.searchEdit.setFocus()
was, chosen = col.note_count(), b.table.len_selection()
if not chosen:
    b.table.select_single_card(b.table._model._items[0])
    settle(300)
    b.form.searchEdit.setFocus()
b.form.actionDelete.trigger()
settle(600)
check("after a search, the cursor still in its field: Delete in the menu deletes the chosen card", col.note_count() == was - 1, (was, col.note_count()))
sidebar_tablet, sidebar.tablet = sidebar.tablet, lambda: True
b.table.select_single_card(b.table._model._items[0])
settle(300)
b.form.searchEdit.setFocus()
was = col.note_count()
if isinstance(b.focusWidget(), type(b.form.tableView)):
    print("     (no focus in the search field here)")
else:
    b.form.actionDelete.trigger()
    settle(500)
    check("...on an iPad, where a keyboard's Delete is likely, Anki's guard stays", col.note_count() == was, (was, col.note_count()))
sidebar.tablet = sidebar_tablet

# --- the count ------------------------------------------------------------------------------------------------------------------------------
b.search_for("deck:Big front:card*01*")
settle(300)
n = b.table.len()
view.setFocus()
view.selectAll()
settle(100)
what = view._kc_choosing  # (-138: the number stands over what can be done with them, t138_browsechoose.py)
check("Select All: it is said", what.bar.isVisible() and what.bar.count.text() == f"{n} Selected" and "selected" not in line.text.text(),
      (n, what.bar.count.text(), line.text.text()))
b.form.actionDelete.trigger()
settle(900)
check("...all deleted: it no longer does", not what.bar.isVisible() and "selected" not in line.text.text() and b.table.len_selection() == 0, line.text.text())

# --- on its side ------------------------------------------------------------------------------------------------------------------------------


def turn(w, h):
    ui39.windows._screen_available = lambda: QRect(0, 0, w, h)
    ui39.windows._manager._available_changed(ui39.windows._available())
    settle(300)


b.search_for("deck:Big")
settle(300)
b.showSidebar(False)
settle(300)
table = b.table
table.select_single_card(table._model._items[1500])
settle(500)
turn(852, 393)
view.scrollTo(table._model.index(1500, view.horizontalHeader().logicalIndex(0)), view.ScrollHint.PositionAtTop)
settle(500)
top = view.rowAt(3)
row = view.rowAt(80)
tap(b, view.viewport(), 100, 80, hold=900)
settle(400)
# (that one alone: the open one came along until -138)
check("sideways, another card held: it is chosen, and the list stays a list at its place", fit.listed and table.len_selection() == 1
      and abs(view.rowAt(3) - top) <= 1, (fit.listed, table.len_selection(), top, view.rowAt(3)))
want = view.rowAt(60)
tap(b, view.viewport(), 100, 60)
settle(600)
check("...and the next tap chooses the card under the finger", view.currentIndex().row() == want and abs(want - top) < 6, (want, view.currentIndex().row()))
b.search_for("nothing_like_this")
settle(300)
check("...a search that finds nothing leaves it a list too", fit.listed)
turn(393, 852)
check("upright again: a list", fit.listed)
keep = listfit._phone
listfit._phone = lambda: False  # (an iPad)
view.window().resize(1100, 800)
fit.apply()
check("a wide window on an iPad has the table, as before", (view.width() < listfit.NARROW) == bool(fit.listed), (view.width(), fit.listed))
listfit._phone = keep

b.closeWithCallback(lambda: None)
settle(300)

# --- there before its cards are found ---------------------------------------------------------------------------------------------------
SEARCHED = []  # (what, on the main thread, found)
slow = [0.3]
for kind in (state.CardState, state.NoteState):
    def wrap(kind=kind, real=kind.find_items):
        def find_items(self, search, order, back):
            time.sleep(slow[0])
            found = real(self, search, order, back)
            SEARCHED.append((search, threading.current_thread() is threading.main_thread(), len(found)))
            return found

        kind.find_items = find_items

    wrap()
warned = []
anki_browse.showWarning = lambda text, *a, **k: warned.append(text)


def begun(ms=0, **how):
    """Opened, its first search still running unless `ms` is long."""
    SEARCHED.clear()
    aqt.dialogs._dialogs["Browser"][1] = None
    b = aqt.dialogs.open("Browser", mw, **how)
    if ms:
        QTest.qWait(ms)
    anki_browse.current_window = aqt.utils.current_window = lambda: b
    return b


def shut(b):
    b.closeWithCallback(lambda: None)
    settle(400)


setup_editor = anki_browse.Browser.setupEditor


def setupEditor(b):  # noqa: N802
    """The stand-in's editor, showing and hiding its part of the window as Anki's does."""
    setup_editor(b)
    b.editor.note = None

    def set_note(note, hide=True, focusTo=None):  # noqa: N803
        b.editor.note = note
        if note or hide:
            b.form.fieldsArea.setVisible(bool(note))

    b.editor.set_note = set_note


anki_browse.Browser.setupEditor = setupEditor
total = len(col.find_cards("deck:Big"))
slow[0] = 1.5
b = begun(100)
check("no empty fields to type in meanwhile", b.isVisible() and not b.form.fieldsArea.isVisible())
turn(852, 393)
turn(393, 852)
check("...nor after the phone was turned there and back", browseopen.waits(b) and not b.form.fieldsArea.isVisible(), browseopen.waits(b))
head, said = b._kc_line.text.text(), b._kc_parts.said.text()
check("Browse is there while its cards are still looked for, and says nothing about none", b.isVisible() and b.table.len() == 0 and browseopen.waits(b)
      and head == "" and said != "No Results", (b.isVisible(), b.table.len(), head, said))
settle(1500)
slow[0] = 0.3
check("...then they are in the list, from one search, not on the main thread", b.table.len() == total and not browseopen.waits(b)
      and SEARCHED == [("deck:current", False, total)] and f"{total:,}" in b._kc_line.text.text(), (b.table.len(), total, SEARCHED, b._kc_line.text.text()))
shut(b)

ids = col.find_cards("deck:Big", col.get_browser_column("noteFld"))
b = begun(100, card=col.get_card(ids[1200]))
listsort.sort_by(b, "cardDue")
settle(900)
check("sorted by something else meanwhile: still the card it was opened for", b.card is not None and b.card.id == ids[1200], (b.card and b.card.id, ids[1200]))
listsort.sort_by(b, "noteFld")
settle(900)
shut(b)

b = begun(900, card=col.get_card(ids[1200]))
settle(200)
check("...and its note is in the editor", b.form.fieldsArea.isVisible() and b.editor.note is not None and b.editor.note.id == b.card.nid)
y, height = place(b)
check("opened for a card: it is chosen and in sight once they are", b.card is not None and b.card.id == ids[1200] and 0 <= y < height - 20
      and all(not main for _s, main, _n in SEARCHED), (b.card and b.card.id, ids[1200], y, height, SEARCHED))
shut(b)

b = begun()
b.search_for("deck:Big front:card*77*")
want = len(col.find_cards("deck:Big front:card*77*"))
settle(800)
check("another search right after it opened (Anki's Statistics): only that one is run", b.table.len() == want
      and [s[0] for s in SEARCHED] == ["deck:Big front:card*77*"], (b.table.len(), want, SEARCHED))
shut(b)

b = begun(100)
b.search_for("deck:Big front:card*77*")
settle(900)
check("another search while the first one runs: what the first finds late is dropped", b.table.len() == want, (b.table.len(), want, SEARCHED))
shut(b)

b = begun(100)
b.on_table_state_changed(True)
settle(1200)
check("Notes chosen meanwhile: the notes are listed", b.table.is_notes_mode() and b.table.len() == len(col.find_notes("deck:current")), (b.table.is_notes_mode(), b.table.len()))
b.on_table_state_changed(False)
settle(900)
shut(b)

b = begun(100)
b.closeWithCallback(lambda: None)
settle(800)
check("closed meanwhile: nothing more happens to it", not [x for x in ui39.LOG.getvalue().splitlines() if x.startswith("ERROR") and "toast" not in x])


def words(context):
    context.search = "deck:Big front:card*5*"


gui_hooks.browser_will_search.append(words)
b = begun(1200)
settle(200)
gui_hooks.browser_will_search.remove(words)
want = len(col.find_cards("deck:Big front:card*5*"))
check("an add-on that changes the search gets the cards of its own", b.table.len() == want, (b.table.len(), want, SEARCHED))
shut(b)


def given(context):
    context.ids = list(ids[:7])


gui_hooks.browser_will_search.append(given)
b = begun(1200)
settle(200)
gui_hooks.browser_will_search.remove(given)
check("...one that brings the cards has them shown", b.table.len() == 7, b.table.len())
shut(b)

first = browseopen.Behind  # (-138: every search of the window's is its)
begin, first.ask = first.ask, lambda *_a: 1 / 0
b = begun(100)
check("should it fail, Anki searches as before", b.table.len() == total, b.table.len())
first.ask = begin
shut(b)
text = ui39.LOG.getvalue()
check("...and the log says so", "a search of Browse in the background" in text)
ui39.LOG.truncate(0)
ui39.LOG.seek(0)

search = anki_browse.SearchNode
default, anki_browse.Browser._default_search = anki_browse.Browser._default_search, lambda self, card=None: self.search_for("deck:(")
b = begun(1200)
settle(200)
check("a search that is no search: Anki's own message, and an empty list", bool(warned) and b.table.len() == 0 and not browseopen.waits(b), (warned, b.table.len()))
anki_browse.Browser._default_search = default
b.search_for("deck:Big")
settle(500)
check("...and the next one works", b.table.len() == total, b.table.len())
shut(b)

bad = [x for x in ui39.LOG.getvalue().splitlines() if x.startswith("ERROR") and "toast" not in x]
check("no errors in the log", not bad, bad[:5])
print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
