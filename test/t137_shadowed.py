"""-137: an add-on's window that keeps something of its own under the name of one of Qt's functions (self.parent = mw, as Review
Heatmap's settings do; self.layout = QVBoxLayout()). Kioku and the kit call those functions of every open window as it opens and
each time the room on the screen changes, and got "'AnkiQt' object is not callable".

    KIOKU_APP=… KIOKU_REAL=… python3 t137_shadowed.py
"""

import contextlib
import enum
import os
import sys
import tempfile
import time
import traceback

sys.argv = [sys.argv[0], tempfile.mkdtemp(), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (sets up the stand-in, makes nothing with "none")

env, mw = ui43.env, ui43.mw
from aqt.qt import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFont,
    QFontMetrics,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPixmap,
    QPushButton,
    QScrollArea,
    QSize,
    QSpinBox,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    pyqtSignal,
)

from kioku import windows  # noqa: E402
from kioku.custom.windows import ownnames  # noqa: E402

FAILS, COUNT, RAISED = [], [0], []


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


def raised(kind, error, trace):
    RAISED.append(f"{kind.__name__}: {error} at {traceback.extract_tb(trace)[-1].name}")
    if traceback.extract_tb(trace)[0].name == "<module>":  # (this file's own mistake: it ends here)
        traceback.print_exception(kind, error, trace)


sys.excepthook = raised


def pump(seconds=0.2):
    env.settle()
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
    env.settle()


class Part(QWidget):
    """A widget inside the window that does the same."""

    def __init__(self, parent):
        super().__init__(parent)
        self.parent = parent


class Options(QDialog):
    """Two group boxes beside each other, too wide for a phone: what makes Kioku walk up from every layout."""

    def __init__(self, parent, own_layout=False):
        self.parent = parent  # (Review Heatmap: before Qt's own __init__)
        super().__init__(parent)
        self.setWindowTitle("Options")
        column = QVBoxLayout(self)
        if own_layout:
            self.layout = column
        row = QHBoxLayout()
        column.addLayout(row)
        for name in ("One group", "Another group"):
            group = QGroupBox(name)
            inside = QVBoxLayout(group)
            inside.addWidget(QCheckBox("Something with a rather long text beside its box"))
            part = Part(group)
            QHBoxLayout(part).addWidget(QLabel("Beside each other"))
            part.layout().addWidget(QSpinBox())
            inside.addWidget(part)
            row.addWidget(group)
        column.addWidget(QDialogButtonBox(QDialogButtonBox.StandardButton.Ok))


manager = next(w for w in (getattr(windows, n, None) for n in ("_manager", "manager", "MANAGER")) if w) if any(
    getattr(windows, n, None) for n in ("_manager", "manager", "MANAGER")) else env.manager
for own_layout in (False, True):
    what = "parent and layout" if own_layout else "parent"
    dlg = Options(mw, own_layout)
    kept = dict(vars(dlg))
    dlg.show()
    pump()
    check(f"{what} taken: the window opens", not RAISED and dlg.isVisible(), RAISED)
    RAISED.clear()
    check("... and fits the screen", dlg.width() <= windows._available().width(), dlg.width())
    groups = [g.mapTo(dlg, g.rect().topLeft()) for g in dlg.findChildren(QGroupBox)]
    check("... its two groups under each other", groups[0].x() == groups[1].x() and groups[0].y() < groups[1].y(), groups)
    try:
        manager._refit_all()
        pump()
        broke = list(RAISED)
    except Exception as e:
        broke = [repr(e)]
    check("... and is fitted again as the screen's room changes", not broke, broke)
    RAISED.clear()
    check("... with what it kept there still its own", {**vars(dlg), **kept} == vars(dlg) and dlg.parent is mw, dlg.parent)
    spin = dlg.findChild(QSpinBox)
    spin.parentWidget().parent = "mine"
    spin.setFocus()
    pump()
    check("... a number in it can take the focus", not RAISED, RAISED)
    RAISED.clear()
    dlg.close()
    pump()


# --- the same by other ways, and at other moments ------------------------------------------------------------------------
class Tabs(QDialog):
    """Pages with a layout of their own name, as many a tutorial has them."""

    def __init__(self, parent):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.tabs = QTabWidget()
        for i in range(3):
            page = QWidget()
            page.layout = QVBoxLayout(page)
            page.layout.addWidget(QLabel(f"Page {i}"))
            self.tabs.addTab(page, f"Tab {i}")
        self.layout.addWidget(self.tabs)


class Sized(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.width, self.height, self.windowTitle = 640, 480, "Sized"
        self.resize(self.width, self.height)
        QVBoxLayout(self).addWidget(QTextEdit())


class Small(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.size = (300, 200)
        QVBoxLayout(self).addWidget(QLabel("A few words"))


class Property(Options):
    def __init__(self, parent):
        self._mw = parent
        super().__init__(parent)

    parent = property(lambda self: self._mw, lambda self, _new: None)


class InClass(Options):
    parent = None
    layout = "none"


class Switch(QWidget):
    """Drawn by the add-on itself, by numbers it keeps."""

    seen = []

    def __init__(self, parent):
        super().__init__(parent)
        self.width, self.height, self.parent = 52, 32, mw

    def resizeEvent(self, event):  # noqa: N802
        Switch.seen.append((self.height / 2 + self.width, isinstance(self.parent, type(mw)), bool(self.parent)))


def moment(what, do):
    try:
        do()
        pump()
    except Exception as e:  # noqa: BLE001
        RAISED.append(repr(e))
    check(what, not RAISED, RAISED)
    RAISED.clear()


keyboard = lambda: (manager._relayout_windows(), manager._recenter_cards())  # noqa: E731
for kind, name in ((Tabs, "tabs whose pages keep their layout"), (Sized, "width, height and windowTitle"), (Small, "size, on a small window"),
                   (Property, "a property parent"), (InClass, "parent and layout in the class")):
    dlg = kind(mw)
    moment(f"{name}: the window opens", dlg.show)
    in_class = {k: v for c in type(dlg).__mro__ if c.__module__ == "__main__" for k, v in vars(c).items()}
    if kind is Tabs:
        moment("... another tab is tapped", lambda: dlg.tabs.setCurrentIndex(1))
    moment("... the keyboard comes", keyboard)
    moment("... it gets another size", lambda: QWidget.resize(dlg, 380, 700))
    moment("... another title", lambda: dlg.setWindowTitle("Another"))
    moment("... the screen's room changes", manager._refit_all)
    check("... it fits the screen", QWidget.width(dlg) <= windows._available().width(), QWidget.width(dlg))
    check("... its class is as it was", in_class == {k: v for c in type(dlg).__mro__ if c.__module__ == "__main__" for k, v in vars(c).items()})
    check("... and nothing of it is changed", not any(type(v) is ownnames._Name for v in vars(dlg).values()))
    dlg.close()
    pump()
over = Options(mw)
over.show()
pump()
child = QDialog(over)
QVBoxLayout(child).addWidget(QLabel("Opened from it"))
moment("a window opened from such a window", child.show)
moment("... the screen's room changes", manager._refit_all)
child.close()
over.close()
pump()
dlg = Options(mw)
switch = Switch(dlg)
dlg.findChild(QVBoxLayout).addWidget(switch)
moment("a widget that counts with its own width and height", dlg.show)
check("... has them as they were", Switch.seen and set(Switch.seen) == {(68.0, True, True)} and (switch.width, switch.height) == (52, 32), Switch.seen)
dlg.close()
pump()


# --- what an add-on's own code sees meanwhile: just what it put there -----------------------------------------------------
class Mode(enum.Enum):
    A = 1


class Dot(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.size = QSize(52, 32)

    def sizeHint(self):  # noqa: N802
        return self.size


class DotBox(QCheckBox):
    def __init__(self, parent):
        super().__init__("A box", parent)
        self.size = QSize(80, 40)

    def sizeHint(self):  # noqa: N802
        return self.size


class Picture(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWordWrap(True)
        self.pixmap = QPixmap(100, 200)
        self.pixmap.fill()

    def resizeEvent(self, event):  # noqa: N802
        self.setPixmap(self.pixmap)


class Everything(QWidget):
    """Under Qt's names: a font, None, a truth value, a list, an enum's value, a signal and a function of its own."""

    window = pyqtSignal(int)
    seen = []

    def __init__(self, parent):
        super().__init__(parent)
        self.font, self.x, self.hasFocus, self.actions, self.style = QFont("Arial", 21), None, False, [1, 2], Mode.A
        self.y = lambda: "mine"
        self.inner = QLabel("inside", self)

    def resizeEvent(self, event):  # noqa: N802
        QFontMetrics(self.font)
        if self.x is not None:
            self.x.move(0, 0)
        self.inner.setHidden(self.hasFocus)
        self.actions += [3]
        self.window.emit(1)
        Everything.seen.append((self.style is Mode.A, self.y(), self.actions, getattr(super(), "width")() == event.size().width(), super().width()))


class Keeps(QWidget):
    """Sets them anew while it is fitted."""

    pos = None

    def __init__(self, parent):
        super().__init__(parent)
        self._w, self.parent, self.toolTip = 0, parent, "old"

    width = property(lambda self: self._w, lambda self, new: setattr(self, "_w", new))

    def resizeEvent(self, event):  # noqa: N802
        self.width, self.toolTip = event.size().width(), "new"
        self.parent.room = event.size().width()
        Keeps.pos = (event.size().width(), event.size().height())


class Holder(QDialog):
    """And plain widgets of Qt's that it has put something on."""

    def __init__(self, parent, *kinds):
        super().__init__(parent)
        column = QVBoxLayout(self)
        self.parts = [kind(self) for kind in kinds]
        for part in self.parts:
            column.addWidget(part)
        self.note = QLabel("A note")
        self.note.text, self.note.pixmap = "its text", QPixmap(8, 8)
        self.page = QWidget()
        self.page.layout = QVBoxLayout(self.page)
        self.page.layout.addWidget(self.note)
        self.page.event = "an event"  # (which Qt looks up in the class for every event)
        column.addWidget(self.page)

    def resizeEvent(self, event):  # noqa: N802
        self.page.layout.setSpacing(4)
        self.note.setPixmap(self.note.pixmap)
        self.note.setText(self.note.text)


def sizes_of(dlg):
    return [(type(w).__name__, w.objectName(), QWidget.geometry(w).getRect()) for w in dlg.findChildren(QWidget)]


@contextlib.contextmanager
def nothing(*_args):
    yield


of_qts = {c: dict(vars(c)) for c in (QWidget, QLabel, QDialog, QCheckBox)}
kinds = (Dot, DotBox, Picture, Everything, Keeps)
dlg = Holder(mw, *kinds)
moment("windows whose code uses what it keeps under Qt's names", dlg.show)
moment("... the screen's room changes", manager._refit_all)
moment("... the keyboard comes", keyboard)
dot, box, picture, everything, keeps = dlg.parts
check("a size of its own is its size hint", box.sizeHint() == QSize(80, 40) and type(dot.size) is QSize and QWidget.size(dot).height() >= 32, QWidget.size(dot))
check("a picture is shown in its size", QLabel.pixmap(picture).height() == 200 and QWidget.height(picture) >= 200, QWidget.height(picture))
check("an enum's value, a function and a list are its own, and super() is Qt's", Everything.seen and all(s[:2] == (True, "mine") and s[2] is everything.actions and s[3] for s in Everything.seen), Everything.seen)
true = QWidget.width(keeps)
check("what it sets meanwhile stays: by a property, on the object it keeps, in its class, on itself",
      (keeps.width, dlg.room, Keeps.pos, keeps.toolTip) == (true, true, (true, QWidget.height(keeps)), "new") and "width" not in vars(keeps),
      (keeps.width, dlg.room, Keeps.pos, keeps.toolTip, true))
check("a plain label's and page's too", (dlg.note.text, type(dlg.note.pixmap), type(dlg.page.layout), dlg.page.event) == ("its text", QPixmap, QVBoxLayout, "an event"))
check("Qt's classes are as they were", all({k: v for k, v in vars(c).items() if k in was} == was for c, was in of_qts.items()))
check("... and nothing of the kit's is left in any class", not [
    (c.__name__, n) for c in {k for w in [dlg, *dlg.findChildren(QWidget)] for k in type(w).__mro__} for n, v in vars(c).items() if type(v) is ownnames._Name])
dlg.close()
pump()
got = []
for fits in (ownnames.callable_names, nothing):  # (kinds whose fitting takes none of the names they keep)
    kept, ownnames.callable_names = ownnames.callable_names, fits
    dlg = Holder(mw, Dot, DotBox, Everything)
    dlg.page.layout, dlg.page.event = QWidget.layout(dlg.page), None
    del dlg.page.layout, dlg.page.event, dlg.note.text, dlg.note.pixmap
    dlg.resizeEvent = lambda _event: None
    dlg.show()
    pump()
    got.append(sizes_of(dlg))
    RAISED.clear()
    dlg.close()
    pump()
    ownnames.callable_names = kept
check("... each part as large as without the kit's hand in it", got[0] == got[1], [(a, b) for a, b in zip(*got) if a != b][:3])


class Closing(QDialog):
    """Its Close button is self.close."""

    def __init__(self, parent):
        super().__init__(parent)
        column = QVBoxLayout(self)
        column.addWidget(QTextEdit())
        self.close = QPushButton("Close")
        column.addWidget(self.close)
        self.resize(900, 900)


dlg = Closing(mw)
moment("a window whose Close button is self.close", dlg.show)
back = dlg.findChild(windows.TitleBar).findChild(QPushButton)
moment("... a tap on Back", back.click)
check("... closes it", not dlg.isVisible())


class Saves(QDialog):
    """Asks for what it keeps by name, as it is fitted and as it closes."""

    kept = {"font": "Arial", "style": "dark", "cursor": 2, "update": True, "width": 300, "layout": "wide"}

    def __init__(self, parent):
        super().__init__(parent)
        QVBoxLayout(self).addWidget(QTextEdit())
        self.seen = []
        for name, value in self.kept.items():
            setattr(self, name, value)

    def look(self):
        self.seen.append({name: getattr(self, name) for name in self.kept})

    def resizeEvent(self, _event):  # noqa: N802
        self.look()

    def closeEvent(self, event):  # noqa: N802
        self.look()
        event.accept()


dlg = Saves(mw)
moment("a window that keeps its choices by name", dlg.show)
opened = len(dlg.seen)
moment("... a tap on Back", dlg.findChild(windows.TitleBar).findChild(QPushButton).click)
check("... it has its own, as it is fitted and as it closes", opened and len(dlg.seen) == opened + 1 and all(s == Saves.kept for s in dlg.seen), dlg.seen)


def parts_with(value):
    """A window of Qt's own parts beside a page of the add-on's, which has the value under names Qt looks up."""
    dlg = QDialog(mw)
    column, page = QVBoxLayout(dlg), QWidget()
    inner = QVBoxLayout(page)
    area, tabs, many = QScrollArea(), QTabWidget(), QWidget()
    rows = QVBoxLayout(many)
    for n in range(30):
        rows.addWidget(QCheckBox(f"Row {n}"))
    area.setWidget(many)
    for part in (area, tabs, QTextEdit(), QLineEdit(), QComboBox(), QLabel("Some words"), QPushButton("A button")):
        inner.addWidget(part)
    for title in ("One", "Two"):
        tab = QWidget()
        QVBoxLayout(tab).addWidget(QLabel(f"Tab {title}"))
        tabs.addTab(tab, title)
    column.addWidget(page)
    for name in ("minimumSizeHint", "event", "resizeEvent") if value else ():
        setattr(page, name, value)
    dlg.show()
    pump()
    manager._refit_all()
    pump()
    got = sizes_of(dlg)
    dlg.close()
    pump()
    return got


got = parts_with(None), parts_with("a word")
check("a plain page's words under names Qt looks up leave the other parts as they are", got[0] == got[1], [(a, b) for a, b in zip(*got) if a != b][:4])


def grown(own):
    """A small window that shows more: where its middle is, from the screen's."""
    dlg = QDialog(mw)
    column = QVBoxLayout(dlg)
    if own:
        dlg.layout = column
    more = QLabel("A line\n" * 12)
    column.addWidget(QLabel("A few words"))
    column.addWidget(more)
    column.addWidget(QDialogButtonBox(QDialogButtonBox.StandardButton.Ok))
    more.hide()
    dlg.show()
    pump()
    before = QWidget.height(dlg)
    more.show()
    dlg.adjustSize()
    pump()
    box = QWidget.geometry(dlg)
    dlg.close()
    pump()
    return box.height() > before, box.getRect()


check("a small window with a layout of its own stays in the middle as it grows", grown(True) == grown(False) and grown(True)[0], (grown(True), grown(False)))


class Group(QGroupBox):
    pass


class Row(QHBoxLayout):
    pass


dlg = QDialog(mw)  # (one name, on a plain widget and on kinds made of it)
column = QVBoxLayout(dlg)
page, group, row = QWidget(), Group("A group"), Row()
page.parent = group.parent = row.parent = ("not", "a function")
row.addWidget(QCheckBox("A box"))
QVBoxLayout(group).addLayout(row)
QVBoxLayout(page).addWidget(group)
column.addWidget(page)
moment("one name on a plain widget, on a kind of it and on a layout", dlg.show)
moment("... the screen's room changes", manager._refit_all)
check("... is theirs", page.parent == group.parent == row.parent == ("not", "a function"))
dlg.close()
pump()
check("nothing else was raised", not RAISED, RAISED)
print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed" if FAILS else f"all {COUNT[0]} checks passed")
sys.exit(1 if FAILS else 0)
