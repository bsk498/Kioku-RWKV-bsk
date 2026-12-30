"""-126: two faults of the kit's windows. A closed editor's window was kept until another editor loaded a note
(editorahead._note_loaded), and VoiceOver said "selected" of the choice made when Custom Study or Fields was opened, not of
the one made since (ankiwindows). Anki's own windows, from ui43.py.

    KIOKU_APP=… KIOKU_REAL=… python3 t126_windows.py
"""
import gc
import os
import sys
import tempfile
import time
import weakref

sys.argv = [sys.argv[0], tempfile.mkdtemp(), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (sets up the stand-in, makes nothing with "none")

env = ui43.env
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QCoreApplication, QEvent, QPushButton, QScrollArea, QTimer  # noqa: E402

from kioku.custom.browse import editorahead  # noqa: E402
from kioku.custom.windows import parts  # noqa: E402

aqt.mw.deferred_delete_and_garbage_collect = lambda w: None  # (the stand-in's remembers the window it was given)
aqt.mw.progress.single_shot = lambda ms, fn, *a: QTimer.singleShot(0, fn)  # (a closed page's last call holds it for 5 s)
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


def close(w):
    w.close()
    w.deleteLater()
    env.settle()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    env.settle()


# --- a closed editor's window ------------------------------------------------------------------------------------
def add(loads):
    """Add, its editor told of a note so many times (the stand-in's page never answers), and closed.
    Gives whether Python's side of the window went as well."""
    w = ui43.addcards()
    w.show()
    env.settle(10)
    for _ in range(loads):
        gui_hooks.editor_did_load_note(w.editor)
    w._close()  # (Anki's; close() asks the page first)
    close(w)
    left = weakref.ref(w)
    del w
    until = time.time() + 2  # (Anki's timer that keeps a window on the screen holds it for 50 ms)
    while left() is not None and time.time() < until:
        env.settle()
        gc.collect()
    return left() is None


check("Add closed, no note loaded: let go", add(0))
editorahead._plan.opened.clear()
check("Add closed after its notes: let go as well", add(2))
last = editorahead._plan.opened.get(aqt.mw.state, [])
check("... its two notes counted as one editor", len(last) == 1, last)
add(1)
check("the next editor counted as another", len(last) == 2, last)


# --- the choice VoiceOver calls selected ------------------------------------------------------------------------------
def rows(w):
    page = w.findChild(QScrollArea, "kcPage")
    return [b for b in page.findChildren(QPushButton) if b.objectName() == "kcNav" and hasattr(b, "kc_tick")]


def said(kinds):
    return [i for i, b in enumerate(kinds) if b.accessibleName().endswith(", selected")]


cs = ui43.custom_study()
cs.show()
env.settle(10)
kinds = rows(cs)
check("Custom Study: the first kind is selected at first", len(kinds) == 6 and said(kinds) == [0], said(kinds))
for n in (5, 1):
    kinds[n].click()
    env.settle()
    check(f"... row {n + 1} tapped: only it is", said(kinds) == [n], [b.accessibleName() for b in kinds])
close(cs)

fd = ui43.fields()
fd.show()
env.settle(10)
check("Fields in the kit's look", fd.property(parts.DONE) is True)
sort = rows(fd)
check("Fields: the first field is the one sorted by", len(sort) == 1 and said(sort) == [0], [b.accessibleName() for b in sort])
fd.form.fieldList.setCurrentRow(1)
env.settle()
check("... the second isn't", said(sort) == [], [b.accessibleName() for b in sort])
sort[0].click()
env.settle()
check("... until it is chosen", fd.form.sortField.isChecked() and said(sort) == [0], [b.accessibleName() for b in sort])

print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} checks")
sys.exit(1 if FAILS else 0)
