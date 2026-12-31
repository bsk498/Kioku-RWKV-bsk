"""Anki's Browse with its searches in the background, for t138_browse*.py: ui39's window with Anki's real task manager, a deck
of 600 cards ("card 0000" …) and one of 40, searches that take as long as `slow[0]`, an editor that shows and hides its part and
calls back when Anki's does, and the kit's own messages (`message`).

    import browse138 as rig      (after UI39_SCREEN is set)
"""
import os
import re
import sys
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import engine137  # noqa: E402
import ui39  # noqa: E402

engine137.by_name()
import aqt.utils  # noqa: E402

# Kioku has Anki's tooltip() call one of its own, before the kit goes in (kioku/patches.py)
aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip", aqt.utils.tooltip.__defaults__)
aqt.utils._kioku_fit_tooltip = lambda _label: None


def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
    _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821


aqt.utils.tooltip.__code__ = _tooltip.__code__
env = ui39.Env(night=os.environ.get("BROWSE138_DARK") == "1")
import aqt  # noqa: E402
import aqt.editor  # noqa: E402
import aqt.operations  # noqa: E402
import browse84  # noqa: E402
from anki.collection import AddNoteRequest  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.browser import browser as anki_browse  # noqa: E402
from aqt.browser.table import state  # noqa: E402
from aqt.qt import QApplication, QPoint, QRect, Qt, QTimer  # noqa: E402
from aqt.taskman import TaskManager  # noqa: E402
from aqt.undo import UndoActionsInfo  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.ui import textsize  # noqa: E402

custom.config.save({"browse_behind": True})
textsize.FACTOR[0] = 0.85
mw, col = env.mw, env.mw.col
two = col.models.by_name("Basic (and reversed card)")
BIG, SMALL = col.decks.id("Rivers"), col.decks.id("Mountains")
col.add_notes([AddNoteRequest(note, deck) for deck, n, word in ((BIG, 300, "card"), (SMALL, 20, "peak")) for i in range(n)
               for note in [col.new_note(two)] if not note.fields.__setitem__(slice(None), [f"{word} {i:04d}", f"back {n - i:04d}"])])
col.decks.select(BIG)
NOTE = col.get_browser_column("noteFld")
L, NONE = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier


def settle(ms=0):
    for _ in range(4):
        env.settle()
    if ms:
        QTest.qWait(ms)
        env.settle()


browse84.opened(env).closeWithCallback(lambda: None)
settle(200)
mw.taskman = TaskManager(mw)
mw.taskman.with_progress = lambda task, on_done=None, parent=None, label=None, immediate=False, uses_collection=True, title="Anki": (
    mw.taskman.run_in_background(task, on_done, uses_collection=uses_collection))
mw.update_undo_actions = lambda: gui_hooks.undo_state_did_change(UndoActionsInfo.from_undo_status(col.undo_status()))
running = [0]


def _more():
    running[0] += 1
    if running[0] == 1:
        gui_hooks.backend_will_block()


def _less():
    running[0] -= 1
    if not running[0]:
        gui_hooks.backend_did_block()


mw._increase_background_ops, mw._decrease_background_ops = _more, _less  # (as aqt.main counts them)
QApplication.instance().focusWindowChanged.connect(scrolling._window_activated)
aqt.dialogs._dialogs["Browser"][0] = anki_browse.Browser

SEARCHED = []  # (what, on the main thread, how many found)
slow = [0.0]
for kind in (state.CardState, state.NoteState):
    def wrap(kind=kind, real=kind.find_items):
        def find_items(self, search, order, back):
            time.sleep(slow[0])
            found = real(self, search, order, back)
            SEARCHED.append((search, threading.current_thread() is threading.main_thread(), len(found)))
            return found

        kind.find_items = find_items

    wrap()
warned, failed = [], []
anki_browse.showWarning = lambda text, *a, **k: warned.append(text)
anki_browse.show_exception = aqt.operations.show_exception = lambda parent=None, exception=None: failed.append(str(exception))
setup_editor = anki_browse.Browser.setupEditor


def setupEditor(b):  # noqa: N802
    setup_editor(b)
    b.editor.note = None

    def set_note(note, hide=True, focusTo=None):  # noqa: N803
        b.editor.note = note
        if note or hide:
            b.form.fieldsArea.setVisible(bool(note))

    b.editor.set_note = set_note
    b.editor.widget = b.form.fieldsArea
    aqt.editor.Editor = type(b.editor)  # (Browser asks for it after a change of a note, and shows the editor again)


anki_browse.Browser.setupEditor = setupEditor


def opened(ms=500, **how):
    aqt.dialogs._dialogs["Browser"][1] = None
    b = aqt.dialogs.open("Browser", mw, **how)
    anki_browse.current_window = aqt.utils.current_window = lambda: b
    settle(ms)
    return b


def shut(b):
    b.closeWithCallback(lambda: None)
    settle(300)


def tap(b, w, x, y, hold=0, keys=NONE, wait=60):
    window, at = b.windowHandle(), w.mapTo(b, QPoint(int(x), int(y)))
    QTest.mousePress(window, L, keys, at)
    if hold:
        QTest.qWait(hold)
    QTest.mouseRelease(window, L, keys, at)
    settle(wait)


def row_at(b, row):
    """Where a row is in the list, brought into sight."""
    view = b.form.tableView
    index = view.model().index(row, view.horizontalHeader().logicalIndex(0))
    view.scrollTo(index)
    return view.visualRect(index).center()


def tap_row(b, row, **how):
    at = row_at(b, row)
    tap(b, b.form.tableView.viewport(), 120, at.y(), **how)


def message():
    """The kit's capsule on the screen."""
    label = aqt.utils._tooltipLabel
    return label if getattr(label, "kcToast", False) and label.isVisible() else None


def words(label):
    """What it says, and the name of its button."""
    text = re.sub("[\u2068\u2069]|&nbsp;", "", label.text() if label is not None else "")
    says, _, button = text.partition("<span")
    return says, re.sub("^[^>]*>|<.*", "", button)


def cards(b):
    return list(b.table._model._items)


def chosen(b):
    """The rows that are chosen, as Qt has them."""
    return sorted(i.row() for i in b.form.tableView.selectionModel().selectedRows())


def turn(w, h):
    ui39.windows._screen_available = lambda: QRect(0, 0, w, h)
    ui39.windows._manager._available_changed(ui39.windows._available())
    settle(300)


class Beat:
    """The longest the main thread stood still, in ms."""

    def __enter__(self):
        self.worst, self.last = 0.0, time.perf_counter()
        self.timer = QTimer()
        self.timer.timeout.connect(self.tick)
        self.timer.start(3)
        return self

    def tick(self):
        now = time.perf_counter()
        self.worst, self.last = max(self.worst, (now - self.last) * 1e3), now

    def __exit__(self, *_a):
        self.tick()
        self.timer.stop()


def end():
    bad = [x for x in ui39.LOG.getvalue().splitlines() if x.startswith("ERROR")]
    check("no errors in the log", not bad, bad[:5])
    print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed")
    sys.stdout.flush()
    os._exit(1 if FAILS else 0)
