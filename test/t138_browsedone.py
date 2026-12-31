"""-138: what was done with cards in Browse is said with Undo in the message (donemessage.py, toast.py), from the buttons over
the list as from Browse's menu: where it stands, what Undo brings back, and when it is gone or does nothing. And Delete
Notes' question (askdelete.py): when it asks, what it says, and what each answer does. Undo after the list was sorted or searched
meanwhile, which Anki counts among its steps but doesn't undo. Anki's own Browse on its engine.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_browsedone.py
"""
import os
import sys
import time

os.environ["UI39_SCREEN"], os.environ["UI39_SAFE"] = "393x852", "59,34"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browse138 as rig  # noqa: E402
from browse138 import cards, check, chosen, col, custom, message, mw, opened, settle, shut, slow, tap, tap_row, turn, words  # noqa: E402

import aqt.utils  # noqa: E402
from anki.collection import Config  # noqa: E402
from aqt.flags import FlagManager  # noqa: E402
from aqt.operations import CollectionOp  # noqa: E402
from aqt.qt import QAbstractButton, QApplication, QMessageBox, QPoint, Qt  # noqa: E402

from kioku.custom.browse import donemessage, listsort  # noqa: E402
from kioku.custom.ui import toast  # noqa: E402
from kioku.custom.windows import alertpanel  # noqa: E402

HOLD = 700
mw.flags = FlagManager(mw)


def button(b, name):
    return next((w for w in b.form.verticalLayoutWidget.findChildren(QAbstractButton) if w.text() == name and w.isVisible()), None)


def push(b, name, wait=400):
    w = button(b, name)
    tap(b, w, w.width() / 2, w.height() / 2, wait=wait)


def choose(b, *rows):
    if button(b, "Done") is not None:
        push(b, "Done", 50)
    tap_row(b, rows[0], hold=HOLD)
    for r in rows[1:]:
        tap_row(b, r)
    assert chosen(b) == sorted(rows), (chosen(b), rows)


def undo(wait=400):
    """A tap on the message's button."""
    label = message()
    at = QPoint(label.width() - toast.SHADOW - toast.PAD_X - 8, label.height() - toast.SHADOW - 20)
    rig.QTest.mousePress(label, Qt.MouseButton.LeftButton, pos=at)
    rig.QTest.mouseRelease(label, Qt.MouseButton.LeftButton, pos=at)
    settle(wait)


def menu(b, action):
    getattr(b.form, action).trigger()
    settle(400)


def queues(ids):
    return [col.db.scalar("select queue from cards where id = ?", c) for c in ids]


def notes(b):
    return col.db.scalar("select count() from notes"), len(cards(b)), col.db.scalar("select count() from cards")


def question():
    return next((w for w in QApplication.topLevelWidgets() if isinstance(w, QMessageBox) and w.isVisible()), None)


def said():
    box = question()
    return (box.text(), box.informativeText(), [w.text() for w in sorted(box.buttons(), key=lambda w: w.x())]) if box is not None else None


def answer(b, name):
    next(w for w in question().buttons() if w.text() == name).click()
    settle(500)
    b.activateWindow()  # (as iOS does)


b = opened()
view = b.form.tableView
b.search_for("deck:Rivers")
settle(300)

# --- suspended, buried ---------------------------------------------------------------------------------------------------
choose(b, 1, 2, 3)
ids = [cards(b)[r] for r in (1, 2, 3)]
push(b, "Suspend")
check("Suspend: how many, with Undo", words(message()) == ("3 cards suspended.", "Undo") and queues(ids) == [-1] * 3, (words(message()), queues(ids)))
if message() is None:  # (nothing further down could be tapped)
    rig.end()
box, top = message().geometry(), b.mapToGlobal(QPoint(0, 0)).y()
capsule = box.bottom() - toast.SHADOW - (box.height() - toast.SHADOW - message().above)
last = view.mapToGlobal(view.rect().bottomLeft()).y()
bar = view._kc_choosing.bar
check("... at the end of the list, clear of the buttons and of every other row", capsule > last - 24 and top + 852 - 34 < box.bottom() - toast.SHADOW < top + 852
      and capsule > bar.mapToGlobal(bar.rect().bottomLeft()).y() and abs(box.center().x() - (b.x() + 196)) < 3, (box, capsule, last))
low = view.rowAt(view.viewport().height() - 26)
tap(b, view.viewport(), 120, view.viewport().height() - 26)
check("... whose last row can still be tapped", chosen(b) == sorted([1, 2, 3, low]) and message() is not None, (chosen(b), low))
tap(b, view.viewport(), 120, view.viewport().height() - 26)
undo()
check("Undo: they are awake, still chosen, and the message is gone", queues(ids) == [0] * 3 and chosen(b) == [1, 2, 3] and button(b, "Suspend") is not None
      and words(message()) == ("Suspend undone", ""), (queues(ids), chosen(b), words(message())))
col.sched.suspend_cards(ids[:2])
push(b, "Suspend")
check("one of three wasn't yet: that one is said", words(message()) == ("1 card suspended.", "Undo"), words(message()))
push(b, "Unsuspend")
check("Unsuspend", words(message()) == ("3 cards unsuspended.", "Undo") and queues(ids) == [0] * 3, words(message()))
undo()
check("... and back", queues(ids) == [-1] * 3, queues(ids))
menu(b, "actionToggle_Suspend")
check("from the menu the same", words(message()) == ("3 cards unsuspended.", "Undo") and queues(ids) == [0] * 3, words(message()))
choose(b, 1, 2, 3)  # (Anki's Toggle Bury goes by the card in use, which is the last one tapped)
menu(b, "action_toggle_bury")
check("Bury, from the menu", words(message()) == ("3 cards buried.", "Undo") and min(queues(ids)) < -1, (words(message()), queues(ids)))
undo()
check("... and back", queues(ids) == [0] * 3 and words(message())[1] == "", (queues(ids), words(message())))
menu(b, "action_toggle_bury")
menu(b, "action_toggle_bury")
check("Unbury", words(message()) == ("3 cards unburied.", "Undo") and queues(ids) == [0] * 3, words(message()))
undo()
check("... and back", max(queues(ids)) < -1, queues(ids))
col.sched.unbury_cards(ids)
push(b, "Done")
tap_row(b, 4)
menu(b, "actionToggle_Suspend")
check("one open card, nothing being chosen", words(message()) == ("1 card suspended.", "Undo") and queues([cards(b)[4]]) == [-1], words(message()))
undo()
check("... and back", queues([cards(b)[4]]) == [0], queues([cards(b)[4]]))

# --- when it is over -------------------------------------------------------------------------------------------------------
choose(b, 1, 2)
ids = [cards(b)[r] for r in (1, 2)]
push(b, "Suspend")
act = message().button[1]
CollectionOp(b, lambda c: c.set_user_flag_for_cards(3, [cards(b)[9]])).run_in_background()
settle(300)
check("something else was done: the message is gone", message() is None, words(message()))
act()
settle(300)
check("... and a late tap takes nothing back", queues(ids) == [-1] * 2 and col.get_card(cards(b)[9]).user_flag() == 3, queues(ids))
push(b, "Unsuspend")
push(b, "Suspend")
act = message().button[1]
col.db.execute("update cards set mod = mod where id = 0")  # (Anki's engine then forgets its steps, as after a sync)
mw.update_undo_actions()
settle(50)
check("after a sync too", not col.undo_status().undo and message() is None, (col.undo_status().undo, words(message())))
act()
settle(300)
check("... with the same of a late tap", queues(ids) == [-1] * 2, queues(ids))
push(b, "Unsuspend")
aqt.utils.tooltip("Copied.", parent=b)
settle(50)
CollectionOp(b, lambda c: c.set_user_flag_for_cards(0, [cards(b)[9]])).run_in_background()
settle(300)
check("another message in its place isn't taken away", words(message())[0] == "Copied.", words(message()))

# --- Delete Notes, at once ---------------------------------------------------------------------------------------------------
before, all_of = notes(b), list(cards(b))
choose(b, 10, 11)
check("(two cards of one note)", len({col.get_card(all_of[r]).nid for r in (10, 11)}) == 1)
check("VoiceOver: how many notes", button(b, "Delete Notes").accessibleName() == "Delete 1 Note", button(b, "Delete Notes").accessibleName())
push(b, "Delete Notes")
check("all the cards of a note: it goes at once, and the message has Undo", question() is None and words(message()) == ("2 cards deleted.", "Undo")
      and notes(b)[0] == before[0] - 1, (said(), words(message()), notes(b)))
undo()
check("... which brings it back, into its place in the list", notes(b) == before and cards(b) == all_of and b.table._model.get_row(view.model().index(10, 0)).cells[0].text == "card 0005",
      (notes(b), before))
b._switch.toggle()
settle(400)
before = notes(b)
choose(b, *range(4))
for r in range(4, 20):
    b.table._view.selectionModel().select(view.model().index(r, 0), rig.anki_browse.QItemSelectionModel.SelectionFlag.Select | rig.anki_browse.QItemSelectionModel.SelectionFlag.Rows)
settle(50)
push(b, "Delete Notes")
check("twenty notes: at once", question() is None and notes(b)[0] == before[0] - 20 and words(message()) == ("40 cards deleted.", "Undo"), (said(), notes(b), words(message())))
undo()

# --- the question ------------------------------------------------------------------------------------------------------------
choose(b, 0)
push(b, "Select All")
push(b, "Delete Notes")
check("more than twenty: it asks", said() == ("Delete 300 Notes?", "Their 600 cards are deleted too. You can undo this until Kioku syncs or closes.",
                                              ["Cancel", "Delete Notes"]) and notes(b) == before, (said(), notes(b)))
answer(b, "Cancel")
check("Cancel: nothing happens, and they are still chosen", notes(b) == before and len(chosen(b)) == 300 and question() is None and button(b, "Done") is not None, notes(b))
push(b, "Delete Notes")
answer(b, "Delete Notes")
check("Delete Notes: they go, and the message has Undo", notes(b)[0] == before[0] - 300 and words(message()) == ("600 cards deleted.", "Undo"), (notes(b), words(message())))
undo()
check("... which brings all of them back", notes(b) == before, notes(b))
b._switch.toggle()
settle(400)
before = notes(b)
choose(b, 2, 4, 5)
push(b, "Delete Notes")
check("a card that wasn't chosen would go too: it asks, and says so", said() == (
    "Delete 2 Notes?", "Their 4 cards are deleted too, including 1 you didn't select. You can undo this until Kioku syncs or closes.", ["Cancel", "Delete Notes"]), said())
red = next(w for w in question().buttons() if w.text() == "Delete Notes")
check("... Cancel is what Return does, and the other one is red", question().defaultButton().text() == "Cancel" and red.property(alertpanel.DANGER) is True
      and red.width() == question().defaultButton().width(), question().defaultButton().text())
b.table.select_single_card(cards(b)[30])
answer(b, "Delete Notes")
check("... for none that weren't asked about", notes(b) == before, notes(b))
rig.textsize.FACTOR[0] = 1.3
choose(b, 6)
push(b, "Delete Notes")
at = {w.text(): w.y() for w in question().buttons()}
check("... with large type one above the other, Cancel last", at["Delete Note"] < at["Cancel"], at)
answer(b, "Cancel")
rig.textsize.FACTOR[0] = 0.85
choose(b, 6)
push(b, "Delete Notes")
check("one note", said() == ("Delete 1 Note?", "Its 2 cards are deleted too, including 1 you didn't select. You can undo this until Kioku syncs or closes.",
                             ["Cancel", "Delete Note"]), said())
answer(b, "Delete Note")
check("... goes", notes(b)[0] == before[0] - 1 and words(message()) == ("2 cards deleted.", "Undo") and len(chosen(b)) == 1 and button(b, "Done") is None, (notes(b), words(message())))
undo()
choose(b, 6)
menu(b, "actionDelete")
check("Delete in the menu, as a key does it: no question, and Undo as well", question() is None and notes(b)[0] == before[0] - 1
      and words(message()) == ("2 cards deleted.", "Undo"), (said(), notes(b), words(message())))
undo()
check("... and back", notes(b) == before, notes(b))

# --- other shapes --------------------------------------------------------------------------------------------------------------
turn(852, 393)
choose(b, 1, 2)
push(b, "Suspend")
box, bar = message().geometry(), view._kc_choosing.bar
check("on its side: under the list, beside the buttons", box.right() - toast.SHADOW < bar.mapToGlobal(QPoint(0, 0)).x() and box.x() + toast.SHADOW >= view.mapToGlobal(QPoint(0, 0)).x(),
      (box, bar.mapToGlobal(QPoint(0, 0))))
undo()
turn(820, 1180)
choose(b, 1, 2)
push(b, "Suspend")
box, bar = message().geometry(), view._kc_choosing.bar
check("an iPad: over the buttons, which stand under the list there", box.bottom() - toast.SHADOW <= bar.mapToGlobal(QPoint(0, 0)).y(), (box, bar.mapToGlobal(QPoint(0, 0))))
undo()
turn(393, 852)
push(b, "Done")

# --- the list in another order, or searched again, meanwhile ---------------------------------------------------------------------
def sort():
    tap(b, b._kc_line.first, b._kc_line.first.width() / 2, b._kc_line.first.height() / 2, wait=300)


def folded():
    """(as Anki's sidebar does it)"""
    CollectionOp(b, lambda c: c.set_config_bool(Config.Bool.COLLAPSE_TODAY, not c.get_config_bool(Config.Bool.COLLAPSE_TODAY))).run_in_background()


MEANWHILE = {
    "nothing": lambda: None,
    "a tap on the first column's name": sort,
    "another one, which turns it round": sort,
    "Notes shown": lambda: b._switch.click(),
    "a column more": lambda: next(do for name, do, _on in listsort.choices(b) if name == "Created")(),
    "searched again": lambda: b.search_for("deck:Rivers"),
    "a part of the sidebar folded": folded,
}
aqt.utils.closeTooltip()
b.table._state.sort_column = "cardDue"  # (so that the first tap sorts, and the second one turns it round)
for name, does in MEANWHILE.items():
    if b.table.is_notes_mode():
        b._switch.click()
        settle(400)
    b.search_for("deck:Rivers")
    settle(200)
    before = notes(b)
    nid = col.get_card(cards(b)[4]).nid
    choose(b, *[r for r, c in enumerate(cards(b)) if col.get_card(c).nid == nid])
    push(b, "Delete Notes")
    gone = notes(b)[0] == before[0] - 1
    does()
    settle(300)
    there, searches = words(message()), len(rig.SEARCHED)
    if there[1]:
        undo(600)
    found = col.find_notes("deck:Rivers") if b.table.is_notes_mode() else col.find_cards("deck:Rivers")
    check(f"a note deleted, then {name}: Undo brings it back, and its rows", gone and there == ("2 cards deleted.", "Undo") and notes(b)[::2] == before[::2]
          and sorted(cards(b)) == sorted(found), (gone, there, notes(b), before, len(found)))
    check("... the list is searched once more only if it was meanwhile", len(rig.SEARCHED) - searches == (name in ("a tap on the first column's name", "Notes shown", "searched again")),
          len(rig.SEARCHED) - searches)
if b.table.is_notes_mode():
    b._switch.click()
    settle(400)
before, nid = notes(b), col.get_card(cards(b)[4]).nid
choose(b, *[r for r, c in enumerate(cards(b)) if col.get_card(c).nid == nid])
push(b, "Delete Notes")
slow[0] = .6
b.table._state.sort_column = "cardDue"
sort()
searches = len(rig.SEARCHED)
undo(100)
early = len(rig.SEARCHED) == searches
settle(1800)
slow[0] = 0
check("... tapped while the list is still being sorted", early and notes(b) == before and len(set(cards(b))) == before[1], (early, notes(b), before))

# ... but never what is newer, though Anki calls it the same
choose(b, 1, 2)
first = [cards(b)[r] for r in (1, 2)]
push(b, "Suspend")
act = message().button[1]
sort()
others = [c for c in cards(b) if c not in first][:3]
choose(b, *[cards(b).index(c) for c in others[:2]])
push(b, "Suspend")
act()
settle(400)
check("two Suspends with a sort between: the first one's late Undo takes neither back", queues(first + others) == [-1] * 4 + [0], queues(first + others))
sort()
undo()
check("... the second one's only its own, after a sort too", queues(first + others) == [-1, -1, 0, 0, 0], queues(first + others))
col.sched.unsuspend_cards(others)
choose(b, *[cards(b).index(c) for c in others[:2]])
push(b, "Suspend")
act = message().button[1]
CollectionOp(b, lambda c: (c.sched.suspend_cards(others[2:]), time.sleep(.3))[0]).run_in_background()  # (an add-on's)
time.sleep(.15)
act()
settle(700)
check("a newer one that Anki hasn't told of yet: the tap does nothing", queues(first + others) == [-1] * 5, queues(first + others))
aqt.utils.closeTooltip()
col.sched.unsuspend_cards(others)
choose(b, *[cards(b).index(c) for c in others[:2]])
col.sched.suspend_cards([others[2]])
push(b, "Suspend")
act = message().button[1]
b.undo()
time.sleep(.15)
act()
settle(500)
check("Undo from the menu a moment before: the tap doesn't undo one more", queues(first + others) == [-1, -1, 0, 0, -1], queues(first + others))
col.sched.unsuspend_cards(first + others)

# --- what Anki does as well --------------------------------------------------------------------------------------------------
heard = []
op = CollectionOp(b, lambda c: c.sched.suspend_cards(others)).success(lambda out: heard.append(out.count))
donemessage._listen("suspend_cards", op, others)
op.run_in_background()
settle(300)
check("an operation that does something of its own at its end still does it", heard == [3] and words(message()) == ("3 cards suspended.", "Undo"), (heard, words(message())))
undo()

# --- closed meanwhile, turned off -------------------------------------------------------------------------------------------------
choose(b, 1, 2)
ids = [cards(b)[r] for r in (1, 2)]
push(b, "Suspend")
act = message().button[1]
shut(b)
taken = []
mw.undo = lambda: taken.append(1)
act()
check("Browse closed as Undo was tapped: the main window's", taken == [1], taken)
col.sched.unsuspend_cards(ids)
custom.config.save({"ios_toasts": False})
b = opened()
view = b.form.tableView
choose(b, 1, 2)
aqt.utils.closeTooltip()
push(b, "Suspend")
check("without the capsules: silent, as Anki is", aqt.utils._tooltipLabel is None and queues(ids) == [-1] * 2, aqt.utils._tooltipLabel)
custom.config.save({"ios_toasts": True})
slow[0] = 0
shut(b)
rig.end()
