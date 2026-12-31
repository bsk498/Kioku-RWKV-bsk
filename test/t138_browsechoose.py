"""-138: choosing several cards in Browse (choosing.py, choosebar.py, listtaps.py): one is held, the others are tapped, and
the buttons in the card's place run Anki's own actions. In Cards and in Notes, over a search, a sort and an undo, with the
keys of a keyboard and of a game controller, on its side, on an iPad, beside the sidebar, and while a search still runs.
Anki's own Browse on its engine.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_browsechoose.py
"""
import os
import sys

os.environ["UI39_SCREEN"], os.environ["UI39_SAFE"] = "393x852", "59,34"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browse138 as rig  # noqa: E402
from browse138 import NONE, cards, check, chosen, col, custom, mw, opened, row_at, settle, shut, slow, tap, tap_row, turn  # noqa: E402

import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.browser import browser as anki_browse  # noqa: E402
from aqt.flags import FlagManager  # noqa: E402
from aqt.qt import QAbstractButton, QApplication, QEvent, QKeyEvent, QLabel, QMessageBox, QMouseEvent, QPoint, QPointF, QScroller, Qt, QWidget  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.browse import browseopen, listsort  # noqa: E402
from kioku.custom.ui import a11y, menus  # noqa: E402

HOLD = 700
KEY, SHIFT, CTRL = Qt.Key, Qt.KeyboardModifier.ShiftModifier, Qt.KeyboardModifier.ControlModifier
mw.flags = FlagManager(mw)


def texts(b):
    """What stands in the editor's place: its words, and its buttons by name."""
    place = b.form.verticalLayoutWidget
    return [w.text() for w in place.findChildren(QWidget) if isinstance(w, (QLabel, QAbstractButton)) and w.isVisible() and w.text()
            and not b.form.fieldsArea.isAncestorOf(w)]


def button(b, name):
    return next((w for w in b.form.verticalLayoutWidget.findChildren(QAbstractButton) if w.text() == name and w.isVisible()), None)


def push(b, name, wait=300):
    w = button(b, name)
    if w is not None:
        tap(b, w, w.width() / 2, w.height() / 2, wait=wait)
    return w


def opens(b, row):
    """A card is open, and it is this row's."""
    return chosen(b) == [row] and b.form.fieldsArea.isVisible() and b.editor.note is not None and b.editor.note.id == note_of(b, row) and button(b, "Done") is None


def note_of(b, row):
    return b.table._model.get_note(b.form.tableView.model().index(row, 0)).id


def choosing(b, rows):
    return chosen(b) == sorted(rows) and f"{len(rows):,} Selected" in texts(b) and not b.form.fieldsArea.isVisible() and button(b, "Done") is not None


def states(rows, b, what="queue"):
    return [col.db.scalar(f"select {what} from cards where id = ?", cards(b)[r]) for r in rows]


def undo(b):
    done = col.undo()
    gui_hooks.operation_did_execute(done.changes, None)
    settle(300)
    return done.operation


b = opened()
view = b.form.tableView

# --- hold one, tap the others ------------------------------------------------------------------------------------------
check("a card is open, and nothing to choose with", opens(b, 0), (chosen(b), texts(b)))
tap_row(b, 1)
check("a tap opens a card, as ever", opens(b, 1), chosen(b))
tap_row(b, 2, hold=HOLD)
check("a hold begins with that card alone, not with the one that is open", choosing(b, [2]), (chosen(b), texts(b)))
tap_row(b, 1)  # (it came along by itself until a hold took just what is held)
tap_row(b, 3)
tap_row(b, 5)
check("a tap adds a row", choosing(b, [1, 2, 3, 5]), (chosen(b), texts(b)))
tap_row(b, 2)
check("... and a second one takes it away", choosing(b, [1, 3, 5]), (chosen(b), texts(b)))
tap_row(b, 6, hold=HOLD)
check("a further hold is like a tap", choosing(b, [1, 3, 5, 6]), chosen(b))
tap_row(b, 6, hold=HOLD)
check("... both ways", choosing(b, [1, 3, 5]), chosen(b))
said = [b.windowTitle(), b._kc_line.text.text(), *texts(b)]
check("how many is said once", sum("3" in t for t in said) == 1 and b.windowTitle() == "Browse" and b._kc_line.text.text() == "600 cards", said)
check("the buttons, with Delete last", texts(b) == ["Select All", "3 Selected", "Done", "Suspend", "Flag", "Change Deck", "Add Tags",
                                                   "Remove Tags", "Set Due Date", "Mark", "Delete Notes"], texts(b))
sizes = [(w.text(), w.width(), w.height()) for w in b.form.verticalLayoutWidget.findChildren(QAbstractButton) if w.isVisible() and w.text()]
check("... each high enough for a finger", all(w >= 40 and h >= 44 for _t, w, h in sizes), sizes)
check("... and with its name for VoiceOver", all(button(b, t).accessibleName() == t for t in texts(b)[3:-1])
      and button(b, "Delete Notes").accessibleName() == "Delete 3 Notes", button(b, "Delete Notes").accessibleName())
for r in (1, 3, 5):
    tap_row(b, r)
check("the last one taken away: it is over", chosen(b) == [] and texts(b) == ["Tap a card to see it here."], (chosen(b), texts(b)))
tap_row(b, 4)
check("... and a tap opens its card again", opens(b, 4), (chosen(b), texts(b)))
tap_row(b, 4, hold=HOLD)
check("the open card's own row held: it is the first of them", choosing(b, [4]), (chosen(b), texts(b)))
tap_row(b, 7)
push(b, "Done")
check("Done: none is chosen", chosen(b) == [] and button(b, "Done") is None and texts(b) == ["Tap a card to see it here."], (chosen(b), texts(b)))
tap_row(b, 2)
check("... and a tap opens its card", opens(b, 2), chosen(b))
b.search_for("deck:Rivers")
settle(300)
b.search_for("deck:Rivers card*1*")
settle(300)
b.form.tableView.selectionModel().clearSelection()
b.search_for("deck:Mountains")
settle(300)
first = chosen(b)
b.search_for("")
settle(300)
shut(b)
b = opened()
view = b.form.tableView
tap_row(b, 5, hold=HOLD)
check("the card that Anki opened by itself doesn't come along", first == [0] and choosing(b, [5]), (first, chosen(b)))

push(b, "Done")
shut(b)
b = opened(card=col.get_card(cards(b)[40]))
view = b.form.tableView
at = chosen(b)
tap_row(b, 5, hold=HOLD)
check("... nor does the one that Browse was opened for", len(at) == 1 and at != [5] and choosing(b, [5]), (at, chosen(b)))

# --- one alone, and its note changes -----------------------------------------------------------------------------------
stood = button(b, "Mark").mapTo(b, QPoint(0, 0)).y()
push(b, "Mark")
check("Mark with one chosen: the buttons stay where they are, without the editor", choosing(b, [5]) and button(b, "Unmark") is not None
      and button(b, "Unmark").mapTo(b, QPoint(0, 0)).y() == stood, (texts(b), stood))
push(b, "Unmark")

# --- a finger that scrolls ---------------------------------------------------------------------------------------------
port, window = view.viewport(), b.windowHandle()
at = [port.mapTo(b, QPoint(120, y)) for y in range(200, 80, -6)]
QTest.mousePress(window, rig.L, NONE, at[0])
for p in at[1:]:
    QTest.mouseMove(window, p)
    QTest.qWait(8)
QTest.mouseRelease(window, rig.L, NONE, at[-1])
while QScroller.scroller(port).state() != QScroller.State.Inactive:
    settle(100)
check("a scroll chooses nothing and drops nothing", chosen(b) == [5] and view.verticalScrollBar().value() > 0, (chosen(b), view.verticalScrollBar().value()))

# --- quick taps --------------------------------------------------------------------------------------------------------
for r in (6, 7):
    tap_row(b, r)


def quick(first, second):
    """Two taps soon after each other, as Qt makes them of a finger's: the second press is a double click."""
    for kind, y in (("Press", first), ("Release", first), ("DblClick", second), ("Release", second)):
        kind, held = getattr(QEvent.Type, f"MouseButton{kind}"), rig.L if kind != "Release" else Qt.MouseButton.NoButton
        everywhere = QPointF(view.viewport().mapToGlobal(QPoint(120, int(y))))
        QApplication.sendEvent(view.viewport(), QMouseEvent(kind, QPointF(120, y), everywhere, rig.L, held, NONE))
        QTest.qWait(40)
    settle(100)


row_at(b, 9)
quick(row_at(b, 8).y(), row_at(b, 8).y())
check("a row tapped twice, quickly: added, and taken away again", choosing(b, [5, 6, 7]), chosen(b))
low = view.visualRect(view.model().index(8, view.horizontalHeader().logicalIndex(0))).bottom()
quick(low - 4, low + 5)
check("two rows, quickly, with the line between them: both", choosing(b, [5, 6, 7, 8, 9]), chosen(b))

# --- all of them -------------------------------------------------------------------------------------------------------
push(b, "Select All")
check("Select All", len(chosen(b)) == 600 and "600 Selected" in texts(b) and not button(b, "Select All").isEnabled(), (len(chosen(b)), texts(b)[:3]))
tap_row(b, 0)
check("... then a tap leaves one out", chosen(b) == list(range(1, 600)) and "599 Selected" in texts(b) and button(b, "Select All").isEnabled(), (set(range(600)) - set(chosen(b)), texts(b)[:3]))
push(b, "Done")
b.form.actionSelectAll.trigger()
settle(100)
check("... and from Anki's menu it begins as well", "600 Selected" in texts(b), texts(b))
push(b, "Done")

# --- what the buttons do -------------------------------------------------------------------------------------------------
ran = []
for name in ("actionToggle_Suspend", "actionToggle_Mark", "actionChange_Deck", "actionAdd_Tags", "actionRemove_Tags", "action_set_due_date", "actionDelete",
             "actionRed_Flag", "actionBlue_Flag"):
    getattr(b.form, name).triggered.connect(lambda *_a, name=name: ran.append(name))
b.search_for("deck:Rivers")
settle(300)
tap_row(b, 1)
push(b, "Suspend")  # (none there: nothing)
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
tap_row(b, 3)
push(b, "Suspend")
check("(the engine takes it)", not rig.failed, rig.failed)
check("Suspend: all of them, through Anki's action", states([1, 2, 3], b) == [-1] * 3 and ran == ["actionToggle_Suspend"], (states([1, 2, 3], b), ran))
check("... the choice stays, and the way back stands there", choosing(b, [1, 2, 3]) and button(b, "Unsuspend") is not None and button(b, "Suspend") is None, texts(b))
tap_row(b, 4)
settle(50)
check("one more that isn't suspended: Suspend again", button(b, "Suspend") is not None, texts(b))
push(b, "Suspend")
check("... and it is for all, whichever card is in use", states([1, 2, 3, 4], b) == [-1] * 4, states([1, 2, 3, 4], b))
push(b, "Unsuspend")
tap_row(b, 4)
push(b, "Suspend")
tap_row(b, 4)
tap_row(b, 3)
tap_row(b, 3)  # (suspended, and the one in use: Anki's own Suspend would wake them all)
check("(two of each, a suspended one in use, and Browse's menu says what the button does)", not b.form.actionToggle_Suspend.isChecked() and button(b, "Suspend") is not None and b.current_card.id == cards(b)[3],
      (b.form.actionToggle_Suspend.isChecked(), texts(b)))
push(b, "Suspend")
check("... also with a suspended one in use", states([1, 2, 3, 4], b) == [-1] * 4, states([1, 2, 3, 4], b))
push(b, "Unsuspend")
check("Unsuspend", states([1, 2, 3, 4], b) == [0] * 4 and button(b, "Suspend") is not None, states([1, 2, 3, 4], b))
check("Undo takes it back, and the buttons know", undo(b) and states([1, 2, 3, 4], b) == [-1] * 4 and button(b, "Unsuspend") is not None
      and choosing(b, [1, 2, 3, 4]), (states([1, 2, 3, 4], b), texts(b)))
for r in (1, 2, 3, 4):
    if col.get_card(cards(b)[r]).queue == -1:
        push(b, "Unsuspend")
ran.clear()
push(b, "Mark")
marked = [col.get_card(cards(b)[r]).note().has_tag("marked") for r in (1, 2, 3, 4)]
check("Mark: their notes, and Unmark after it", all(marked) and ran == ["actionToggle_Mark"] and button(b, "Unmark") is not None, (marked, ran, texts(b)))
push(b, "Unmark")
check("... which takes it off", not any(col.get_card(cards(b)[r]).note().has_tag("marked") for r in (1, 2, 3, 4)) and button(b, "Mark") is not None)

shown = []
keep, menus.show = menus.show, lambda parent, items, at, *a, **k: shown.append((items, at))


def flags():
    shown.clear()
    push(b, "Flag")
    return shown[0][0][0].choices if shown else []


red, blue = 1, 4
choices = flags()
check("Flag: Anki's flags side by side, none marked", [c.name for c in choices] == [f.label for f in mw.flags.all()] and not any(c.chosen for c in choices),
      [(c.name, c.chosen) for c in choices])
ran.clear()
choices[red - 1].run()
settle(300)
check("... a tap gives it to all", states([1, 2, 3, 4], b, "flags & 7") == [red] * 4 and ran == ["actionRed_Flag"] and choosing(b, [1, 2, 3, 4]),
      (states([1, 2, 3, 4], b, "flags & 7"), ran))
tap_row(b, 5)
tap_row(b, 4)  # (red, taken away: the card in use for Anki)
settle(50)
choices = flags()
check("one without it among them: it isn't marked", not any(c.chosen for c in choices), [(c.name, c.chosen) for c in choices])
choices[red - 1].run()
settle(300)
check("... and a tap gives it, whichever card is in use", states([1, 2, 3, 5], b, "flags & 7") == [red] * 4, states([1, 2, 3, 5], b, "flags & 7"))
choices = flags()
check("all have it: marked", [c.chosen for c in choices].index(True) == red - 1 and sum(c.chosen for c in choices) == 1, [(c.name, c.chosen) for c in choices])
choices[red - 1].run()
settle(300)
check("... and a tap takes it off", states([1, 2, 3, 5], b, "flags & 7") == [0] * 4 and states([4], b, "flags & 7") == [red], states([1, 2, 3, 4, 5], b, "flags & 7"))
menus.show = keep

asked = []
prompt = anki_browse.Browser._prompt_for_tags
anki_browse.Browser._prompt_for_tags = lambda _b, text: asked.append(text) or "coast"
push(b, "Add Tags")
tagged = [col.get_card(cards(b)[r]).note().tags for r in (1, 2, 3, 5)]
push(b, "Remove Tags")
after = [col.get_card(cards(b)[r]).note().tags for r in (1, 2, 3, 5)]
anki_browse.Browser._prompt_for_tags = prompt
check("Add Tags and Remove Tags: Anki's question, then their notes", len(asked) == 2 and tagged == [["coast"]] * 4 and after == [[]] * 4, (asked, tagged, after))
import aqt.studydeck  # noqa: E402

real, aqt.studydeck.StudyDeck = aqt.studydeck.StudyDeck, lambda *_a, callback=None, **_k: callback(type("Ret", (), {"name": "Mountains"}))
ids = [cards(b)[r] for r in (1, 2, 3, 5)]
push(b, "Change Deck")
aqt.studydeck.StudyDeck = real
check("Change Deck: Anki's list of decks, then all of them", {col.get_card(c).did for c in ids} == {rig.SMALL}, [col.get_card(c).did for c in ids])
check("... they are still there, and chosen", choosing(b, [1, 2, 3, 5]), chosen(b))
undo(b)
due, dates = anki_browse.set_due_date_dialog, []
anki_browse.set_due_date_dialog = lambda parent, card_ids, config_key: dates.append(list(card_ids))
push(b, "Set Due Date")
anki_browse.set_due_date_dialog = due
check("Set Due Date: Anki's question, for them", [sorted(d) for d in dates] == [sorted(ids)], dates)
b.form.action_set_due_date.setEnabled(False)
check("what can't be done now is pale", not button(b, "Set Due Date").isEnabled() and button(b, "Suspend").isEnabled())
b.form.action_set_due_date.setEnabled(True)
check("... until it can", button(b, "Set Due Date").isEnabled())
b._line_edit().setFocus()
nids, much, ran[:] = {col.get_card(c).nid for c in ids}, len(cards(b)), []
push(b, "Delete Notes", 500)
yes = next((w for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible()), None)
if yes is not None:  # (their notes have cards that weren't chosen: t138_browsedone.py)
    next(w for w in yes.buttons() if w.text().startswith("Delete")).click()
    settle(500)
    b.activateWindow()  # (as iOS does)
check("Delete: their notes, as Anki does, wherever the cursor was", not col.db.scalar(f"select count() from notes where id in ({','.join(map(str, nids))})")
      and ran == ["actionDelete"], ran)
check("... choosing is over, and the next card is open", len(chosen(b)) == 1 and button(b, "Done") is None and b.form.fieldsArea.isVisible(), (chosen(b), texts(b)))
undo(b)
settle(300)
check("... and Undo brings them back", len(cards(b)) == much and all(c in cards(b) for c in ids), (len(cards(b)), much))

# --- a new list ----------------------------------------------------------------------------------------------------------
b.search_for("deck:Rivers")
settle(300)
tap_row(b, 1, hold=HOLD)
for r in (2, 3, 21, 22):
    tap_row(b, r)
ids = {cards(b)[r] for r in chosen(b)}
held = {cards(b)[r] for r in (1, 2, 3)}
b._line_edit().setText("card*000*")
b.onSearchActivated()
settle(400)
now = {cards(b)[r] for r in chosen(b)}
want = ids & set(cards(b))
check("a search that finds some of them: those stay chosen", now == want and held <= want < ids and choosing(b, chosen(b)), (len(now), len(want), texts(b)[:3]))
b.table._on_sort_column_changed(view.horizontalHeader().visualIndex(0), Qt.SortOrder.DescendingOrder)
settle(400)
check("a sort: the same cards at other places", {cards(b)[r] for r in chosen(b)} == want and choosing(b, chosen(b)), chosen(b))
one = cards(b)[chosen(b)[0]]
b.search_for(f"cid:{one} or deck:Mountains")
settle(400)
check("one of them found: it is still chosen", chosen(b) == [cards(b).index(one)] and choosing(b, chosen(b)), (chosen(b), texts(b)[:3]))
b.search_for("deck:Mountains")
settle(400)
check("none of them found: over, with the first card open", opens(b, 0), (chosen(b), texts(b)))
b.search_for("deck:Rivers")
settle(400)
tap_row(b, 4)
b.search_for("deck:Rivers card*00*")
settle(400)
check("one open card that is found again stays open", len(chosen(b)) == 1 and button(b, "Done") is None and b.form.fieldsArea.isVisible(), texts(b))
tap_row(b, 1, hold=HOLD)
check("... and doesn't come along at a hold", chosen(b) == [1], chosen(b))
push(b, "Done")

# --- Notes -----------------------------------------------------------------------------------------------------------------
b.search_for("deck:Rivers")
settle(300)
tap_row(b, 0, hold=HOLD)
tap_row(b, 1)
tap_row(b, 2)
kept = {col.get_card(cards(b)[r]).nid for r in (0, 1, 2)}
b._switch.toggle()
settle(500)
notes = {cards(b)[r] for r in chosen(b)}
check("to Notes: the notes of the chosen cards", b.table.is_notes_mode() and notes == kept and f"{len(kept)} Selected" in texts(b), (notes, kept, texts(b)[:3]))
tap_row(b, 9, hold=HOLD)
tap_row(b, 8)
rows = chosen(b)
push(b, "Suspend")
queues = set(col.db.list(f"select queue from cards where nid in ({','.join(str(cards(b)[r]) for r in rows)})"))
check("... a tap adds, and Suspend is for all their cards", {8, 9} <= set(rows) and queues == {-1} and button(b, "Unsuspend") is not None and choosing(b, rows),
      (rows, queues, texts(b)))
push(b, "Done")
check("... none is chosen: said for notes", texts(b) == ["Tap a note to see it here."], texts(b))
b._switch.toggle()
settle(500)

# --- keys ------------------------------------------------------------------------------------------------------------------
tap_row(b, 3)
tap_row(b, 5, keys=CTRL)
check("a hardware keyboard: Cmd and a tap", choosing(b, [3, 5]), chosen(b))
tap_row(b, 8, keys=SHIFT)
check("... Shift and a tap: as far as there", choosing(b, [5, 6, 7, 8]) or choosing(b, [3, 5, 6, 7, 8]), chosen(b))
view.setFocus()
rows = chosen(b)
QTest.keyClick(view, KEY.Key_Down, SHIFT)
settle(50)
check("... Shift and Down: one more", len(chosen(b)) == len(rows) + 1 and choosing(b, chosen(b)), chosen(b))
push(b, "Done")


def pad(key):
    """A controller's button, as Kioku sends it."""
    for kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        QApplication.sendEvent(QApplication.focusWidget() or b, QKeyEvent(kind, key, NONE))
    settle(50)


tap_row(b, 2)
view.setFocus()
pad(KEY.Key_Down)
check("a controller: down opens the next card, as ever", opens(b, 3), chosen(b))
pad(KEY.Key_Return)
check("... A begins with it", choosing(b, [3]), (chosen(b), texts(b)[:3]))
pad(KEY.Key_Down)
pad(KEY.Key_Down)
frame = next((w for w in view.viewport().findChildren(QWidget) if w.isVisible()), None)
check("... down goes on and drops none, with a frame round the row", choosing(b, [3]) and view.currentIndex().row() == 5 and frame is not None
      and frame.geometry().contains(view.visualRect(view.currentIndex()).center()), (chosen(b), view.currentIndex().row(), frame and frame.geometry()))
pad(KEY.Key_Return)
check("... A picks it", choosing(b, [3, 5]), chosen(b))
pad(KEY.Key_Up)
pad(KEY.Key_Up)
pad(KEY.Key_Return)
check("... and takes one away", choosing(b, [5]), chosen(b))
reached, first = [], QApplication.focusWidget()
for _ in range(60):
    pad(KEY.Key_Tab)
    w = QApplication.focusWidget()
    if isinstance(w, QAbstractButton) and w.text():
        reached.append(w.text())
    if w is first or "Delete Notes" in reached:
        break
check("... the shoulder buttons go to the buttons too", {"Select All", "Done", "Suspend", "Delete Notes"} <= set(reached), reached)
button(b, "Suspend").setFocus(Qt.FocusReason.TabFocusReason)
button(b, "Suspend").click()
settle(300)
check("... and after one the keys are in the list again", states([5], b) == [-1] and view.hasFocus(), (states([5], b), QApplication.focusWidget()))
push(b, "Done")
check("... and it is gone with Done", not [w for w in view.viewport().findChildren(QWidget) if w.isVisible()] and view.hasFocus())

# --- Browse's menu ----------------------------------------------------------------------------------------------------------
col.sched.unsuspend_cards(cards(b)[:6])
col.sched.suspend_cards([cards(b)[3]])
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
tap_row(b, 3)  # (suspended, and the one in use)
settle(50)
b.form.actionToggle_Suspend.trigger()
settle(300)
check("Toggle Suspend in the menu does what the button says", states([1, 2, 3], b) == [-1] * 3 and b.form.actionToggle_Suspend.isChecked(), states([1, 2, 3], b))
b.form.actionToggle_Suspend.trigger()
settle(300)
check("... both ways", states([1, 2, 3], b) == [0] * 3, states([1, 2, 3], b))
b.form.actionToggle_Mark.trigger()
settle(300)
marks = [col.get_card(cards(b)[r]).note().has_tag("marked") for r in (1, 2, 3)]
check("... and Toggle Mark", all(marks) and b.form.actionToggle_Mark.isChecked() and button(b, "Unmark") is not None, (marks, texts(b)))
push(b, "Unmark")
col.sched.suspend_cards([cards(b)[4]])
marked = col.get_card(cards(b)[4]).note()
marked.add_tag("marked")
col.update_note(marked)
ticks = lambda: (b.form.actionToggle_Suspend.isChecked(), b.form.actionToggle_Mark.isChecked())  # noqa: E731
for name, step in (("the arrow keys", lambda: pad(KEY.Key_Down)), ("a keyboard's Cmd and Down", lambda: QTest.keyClick(view, KEY.Key_Down, CTRL))):
    push(b, "Done")
    tap_row(b, 1, hold=HOLD)
    tap_row(b, 2)
    tap_row(b, 3)
    view.setFocus()
    before = ticks()
    step()
    settle(50)
    check(f"{name} at a row that isn't chosen: the menu still goes by those that are", choosing(b, [1, 2, 3]) and b.current_card.id == cards(b)[4]
          and before == ticks() == (False, False) and button(b, "Suspend") is not None, (chosen(b), before, ticks()))
b.form.actionToggle_Suspend.trigger()
settle(300)
check("... Toggle Suspend does what the button says", states([1, 2, 3], b) == [-1] * 3, states([1, 2, 3], b))
push(b, "Unsuspend")
pad(KEY.Key_Up)
pad(KEY.Key_Down)
b.form.actionToggle_Mark.trigger()
settle(300)
marks = [col.get_card(cards(b)[r]).note().has_tag("marked") for r in (1, 2, 3)]
check("... Toggle Mark too", all(marks), marks)
push(b, "Unmark")
marked.load()
marked.remove_tag("marked")
col.update_note(marked)
col.sched.unsuspend_cards([cards(b)[4]])
col.sched.suspend_cards([cards(b)[5]])
tap_row(b, 5)
settle(50)
mixed = b.form.actionToggle_Suspend.isChecked()
push(b, "Done")
tap_row(b, 5)
check("... after it the menu goes by the open card again", not mixed and b.form.actionToggle_Suspend.isChecked(), (mixed, b.form.actionToggle_Suspend.isChecked()))
col.sched.unsuspend_cards([cards(b)[5]])

# --- while a search runs -----------------------------------------------------------------------------------------------------
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
slow[0] = 0.5
b.search_for("deck:Rivers card*00*")
settle(80)
tap_row(b, 4, wait=30)
running = browseopen.waits(b)
check("a tap on the old list while a search runs is in at once", running and choosing(b, [1, 2, 4]), (running, chosen(b), texts(b)[:3]))
ids = {cards(b)[r] for r in chosen(b)}
settle(800)
check("... and is still chosen when the new one comes", {cards(b)[r] for r in chosen(b)} == ids & set(cards(b)) and len(ids & set(cards(b))) == 3
      and choosing(b, chosen(b)), (chosen(b), texts(b)[:3]))
b.search_for("deck:Rivers")
settle(80)
push(b, "Done", 30)
over = button(b, "Done") is None and chosen(b) == []
settle(800)
check("Done while a search runs: it is over, and stays over", over and button(b, "Done") is None and len(chosen(b)) <= 1, (over, chosen(b), texts(b)))
tap_row(b, 0)
slow[0] = 1.2  # (longer than the hold: one that is still on as the new list comes takes nothing)
b.search_for("deck:Rivers card*00*")
settle(80)
tap_row(b, 3, hold=HOLD)
tap_row(b, 0, wait=0)
running = browseopen.waits(b)
settle(800)
slow[0] = 0.5
check("begun while a search runs", running and len(chosen(b)) == 2 and choosing(b, chosen(b)), (chosen(b), texts(b)[:3]))
ids = {cards(b)[r] for r in chosen(b)}
col.sched.unsuspend_cards(list(ids))
view._kc_choosing.again()
settle(50)
b.search_for("deck:Rivers")
settle(80)
push(b, "Suspend", 1500)
# (it was done as the new cards came: with none of the chosen ones among them, to the first of those)
check("Suspend while a search runs: nothing", all(col.get_card(c).queue != -1 for c in ids) and {cards(b)[r] for r in chosen(b)} == ids
      and button(b, "Suspend").isEnabled(), ([col.get_card(c).queue for c in ids], texts(b)))


def acts():
    """How many of the eight can be tapped, and whether the two over them can."""
    return sum(w.isEnabled() for w in view._kc_choosing.bar.buttons), button(b, "Select All").isEnabled() and button(b, "Done").isEnabled()


had = acts()
b.search_for("deck:Rivers card*00*")
settle(80)
search = acts()
settle(800)
came = acts()
listsort.sort_by(b, "cardDue")
settle(80)
sort = acts()
settle(800)
b.search_for("deck:(")
settle(80)
wrong = acts()
settle(800)
check("what would change cards is pale while a search or a sort runs, not Select All and Done", had == (8, True) == came and search == sort == wrong == (0, True),
      (had, search, came, sort, wrong))
check("... and comes back after one that failed", acts() == (8, True) and rig.warned, (acts(), rig.warned))
from aqt import rwkv_scheduler  # noqa: E402


def prepare(_mw, search):
    rig.time.sleep(0.4)
    if "bad" in search:
        raise ValueError("no values")
    return "ready"


kept = {name: getattr(rwkv_scheduler, name) for name in ("search_needs_rwkv_scores", "prepare_browser_retrievability_scores", "RwkvStatsPreparationStatus")}
rwkv_scheduler.search_needs_rwkv_scores = lambda _mw, search: "card" in search
rwkv_scheduler.prepare_browser_retrievability_scores, rwkv_scheduler.RwkvStatsPreparationStatus = prepare, type("Is", (), {"READY": "ready"})
b.search_for("deck:Rivers card*")
settle(80)
first = acts(), browseopen.waits(b)
settle(500)
then = acts(), browseopen.waits(b)
settle(800)
check("... from the start of one that needs RWKV's values first", first == ((0, True), False) and then == ((0, True), True) and acts() == (8, True), (first, then, acts()))
rig.failed.clear()
b.search_for("bad card*")
settle(80)
first = acts()
settle(800)
check("... which fail: Anki says so, and they are back", first == (0, True) and rig.failed == ["no values"] and acts() == (8, True), (first, rig.failed, acts()))
b.search_for("bad card*")
settle(50)
b.search_for("deck:Rivers")
settle(1200)
check("... or are dropped for another search", acts() == (8, True) and not browseopen.waits(b), acts())
for name, plain in kept.items():
    setattr(rwkv_scheduler, name, plain)
listsort.sort_by(b, "noteFld")
settle(800)

# --- a finger that is down as the new list comes ---------------------------------------------------------------------------


def under(row, late, down):
    """The finger comes down `late` ms into a search of 500 ms, and is lifted after `down`."""
    had, y, w = chosen(b), row_at(b, row).y(), b.windowHandle()
    b.search_for("deck:Rivers card*" if row % 2 else "deck:Rivers card*0*")
    QTest.qWait(late)
    old = {cards(b)[r] for r in had}
    QTest.mousePress(w, rig.L, NONE, view.viewport().mapTo(b, QPoint(120, y)))
    waits = browseopen.waits(b)
    QTest.qWait(down)
    came = not browseopen.waits(b)
    QTest.mouseRelease(w, rig.L, NONE, view.viewport().mapTo(b, QPoint(120, y)))
    settle(100)
    settle(700)
    return waits, came, {cards(b)[r] for r in chosen(b)} == old & set(cards(b))


push(b, "Done")
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
want = (True, True, True)
got = [under(4, 440, 160), under(3, 300, 330), under(4, 300, 900)]  # (QScroller holds a press back for 120 ms)
check("a finger that is down as the new list comes takes no card of it, tapping or holding", got == [want] * 3, got)
slow[0] = 0
rows = chosen(b)
tap_row(b, 4)
check("... the next tap does", chosen(b) == sorted([*rows, 4]), (rows, chosen(b)))
slow[0] = 0.5
b.search_for("deck:Mountains")
settle(80)
push(b, "Select All", 1000)
check("Select All while a search runs: those that are found", len(chosen(b)) == 40 and "40 Selected" in texts(b), (len(chosen(b)), texts(b)[:3]))
slow[0] = 0
push(b, "Done")

# --- other shapes ------------------------------------------------------------------------------------------------------------
b.search_for("deck:Rivers")
settle(300)
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
b.showSidebar(True)
settle(300)
strip = row_at(b, 3)
tap(b, view.viewport(), 12, strip.y())  # (the list has moved aside: only its left edge is in sight)
check("beside the open sidebar a tap still chooses", chosen(b) == [1, 2, 3], chosen(b))
b.showSidebar(False)
settle(300)
turn(852, 393)
before = b.form.splitter.sizes()
check("on its side: the choice is the same", choosing(b, [1, 2, 3]), (chosen(b), texts(b)[:3]))
place = b.form.verticalLayoutWidget
inside = all(place.rect().contains(w.geometry()) for w in place.findChildren(QAbstractButton) if w.isVisible() and w.parent().parent() is place)
low = button(b, "Delete Notes")
check("... the buttons are beside the list, all of them in sight", inside and place.x() >= b.form.widget.width()
      and low.mapTo(b, low.rect().bottomRight()).y() <= b.height(), (place.geometry(), low.mapTo(b, low.rect().bottomRight())))
view.selectionModel().clearSelection()
settle(100)
check("... none chosen there: Anki's list alone", not place.isVisible() and chosen(b) == [], (place.isVisible(), chosen(b)))
tap_row(b, 2)
check("... a tap opens a card beside it", opens(b, 2) and place.isVisible(), (chosen(b), place.isVisible()))
at = b.form.splitter.sizes()
tap_row(b, 3, hold=HOLD)
tap_row(b, 2)
tap_row(b, 5)
check("... a hold begins there too", choosing(b, [2, 3, 5]) and place.isVisible(), (chosen(b), texts(b)[:3]))
push(b, "Done")
tap_row(b, 1)
check("... and the two parts have the widths they had", b.form.splitter.sizes() == at, (at, b.form.splitter.sizes()))
turn(820, 1180)
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
check("an iPad: the buttons under the list, where the editor is", choosing(b, [1, 2]) and button(b, "Flag").mapTo(b, QPoint(0, 0)).y()
      > view.mapTo(b, view.rect().bottomLeft()).y() and all(w.height() >= 44 for w in view._kc_choosing.bar.buttons), (chosen(b), texts(b)[:3]))
push(b, "Done")
turn(393, 852)
tap_row(b, 1, hold=HOLD)
tap_row(b, 2)
check("upright again", choosing(b, [1, 2]), (chosen(b), texts(b)[:3]))
b.search_for("deck:Rivers nothinglikethis")
settle(300)
check("nothing found at all: over, and said", chosen(b) == [] and texts(b) == ["No Results"] and b.windowTitle().startswith("Browse"), (chosen(b), texts(b)))
shut(b)

# --- larger type ---------------------------------------------------------------------------------------------------------------
from kioku.custom.browse import choosebar  # noqa: E402

fits = {}
for factor in (0.8, 0.85, 1.0, 1.3, 1.6):
    full = round(choosebar.TEXT * factor)
    for room in (62, 77, 104):  # (beside the list, the same with large type, upright)
        size = choosebar._size(b.font().family(), full, room)
        words = [w for _a, name, _s in choosebar.BUTTONS for w in name.split()] + ["Unsuspend"]
        lines = 1 if choosebar._widest(b.font().family(), size, [name for _a, name, _s in choosebar.BUTTONS]) <= room else 2
        high = choosebar.symbols.SIZE + choosebar.UNDER + lines * choosebar.QFontMetrics(choosebar._font(b.font().family(), size)).height()
        fits[factor, room] = choosebar._widest(b.font().family(), size, words) <= room and high <= choosebar.TALL and size >= choosebar.SMALL
check("every name fits its button, with small and with large type", all(fits.values()), [k for k, v in fits.items() if not v])

b, cut = opened(), {}
tap_row(b, 1, hold=HOLD)
bar = b.form.tableView._kc_choosing.bar


def needs(w):
    return choosebar.QFontMetrics(w.font()).horizontalAdvance(w.text())


for shape in ((393, 852), (852, 393)):
    turn(*shape)
    b.form.splitter.setSizes([9999, 1] if shape[0] > shape[1] else b.form.splitter.sizes())  # (the list as wide as it gets beside them)
    for factor in (0.8, 0.85, 1.0, 1.15, 1.3, 1.4, 1.6):
        rig.textsize.FACTOR[0] = factor
        bar.restyle()
        settle(20)
        for n in (3, 60, 370, 1234, 40600):
            bar.say(n, 50000)
            settle(10)
            says = bar.count.text()
            whole = all(w.width() >= needs(w) for w in (bar.all, bar.count, bar.done)) and bar.done.width() >= 44
            apart = bar.all.geometry().right() < bar.count.x() and bar.count.geometry().right() < bar.done.x() and bar.done.geometry().right() < bar.width()
            cut[shape, factor, n] = whole and apart and says in (f"{n:,} Selected", f"{n:,}") and (factor > 1 or n > 1234 or says.endswith("Selected")), says
check("Select All, the number and Done are whole, upright and on its side, with any type", all(ok for ok, _s in cut.values()), {k: v for k, v in cut.items() if not v[0]})
check("... the number alone where there is no room for more", {k[0] for k, v in cut.items() if v[1].isdigit() or "," in v[1] and "S" not in v[1]} == {(393, 852), (852, 393)},
      {k: v[1] for k, v in cut.items() if "S" not in v[1]})
rig.textsize.FACTOR[0] = 0.85
bar.restyle()
turn(393, 852)
shut(b)

# --- an action that Anki no longer has -------------------------------------------------------------------------------------------
from tools.ipa import points  # noqa: E402

listed = str([line for file, line, _what in points.listed() if file.endswith(("forms/browser_qt6.py", "browser/browser.py"))])
names = [n for n in ("actionSelectAll", *[action for action, _n, _s in choosebar.BUTTONS]) if f"self.{n} = " not in listed and f"self.form.{n}." not in listed]
check("the build looks for every action the buttons run", not names, names)
check("... and finds them", not (away := [line for line in points.check(os.environ["KIOKU_APP"]) if "Browse" in line]), away)
b = opened()
tap_row(b, 1)


class Without:
    """Something of Anki's without some of its names, and with others in their place."""

    def __init__(self, whole, *gone, **other):
        self.__dict__.update(whole=whole, gone=gone, **other)

    def __getattr__(self, name):
        if name in self.gone:
            raise AttributeError(name)
        return getattr(self.whole, name)


less = Without(b.form, "actionSelectAll", "actionDelete", "actionToggle_Mark")
bar = choosebar.Bar(Without(b.form.tableView._kc_choosing, browser=Without(b, form=less)))
bar.say(1, 600)
bar.name()
check("without some of them the other buttons are there, and Select All", [w.text() for w in bar.buttons] == ["Suspend", "Flag", "Change Deck", "Add Tags", "Remove Tags", "Set Due Date"]
      and all(w.isEnabled() for w in (*bar.buttons, bar.all, bar.done)), [(w.text(), w.isEnabled()) for w in (*bar.buttons, bar.all, bar.done)])
bar.all.click()
settle(100)
check("... which does what it says", len(chosen(b)) == 600, len(chosen(b)))
shut(b)

# --- VoiceOver ---------------------------------------------------------------------------------------------------------------
b, said = opened(), []
reading, a11y.reading, say, a11y.say = a11y.reading, lambda: True, a11y.say, said.append
tap_row(b, 1)
tap_row(b, 2, hold=HOLD)
tap_row(b, 4)
tap_row(b, 2)
push(b, "Suspend")
check("VoiceOver hears how many, once for each change", [t for t in said if "Selected" in t] == ["1 Selected", "2 Selected", "1 Selected"], said)
a11y.reading, a11y.say = reading, say
undo(b)
shut(b)

# --- off -----------------------------------------------------------------------------------------------------------------------
custom.config.save({"long_press_select": False})
b = opened()
tap_row(b, 1)
tap_row(b, 3, hold=HOLD)
check("turned off: a hold is a tap", opens(b, 3), chosen(b))
tap_row(b, 5, keys=CTRL)
check("... and several are said as before, without buttons", chosen(b) == [3, 5] and texts(b) == ["2 cards selected"] and "2 selected" in b._kc_line.text.text(),
      (chosen(b), texts(b), b._kc_line.text.text()))
turn(852, 393)
check("... on its side the list has all the room then", chosen(b) == [3, 5] and not b.form.verticalLayoutWidget.isVisible(), chosen(b))
turn(393, 852)
shut(b)
custom.config.save({"long_press_select": True})
rig.end()
