"""-127, the kit's look (custom/ui) and Live Usage (custom/usage): what was mended while they were put in order. Slides,
Anki's pages as rows, numbers, menus and their symbols, title bars, the kit's pictures, graphs and the profiling log.
Needs KIOKU_APP and KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t127_ui.py
"""

import gc
import os
import pathlib
import re
import sys
import tempfile
import time
import types
import weakref

sys.argv = [sys.argv[0], tempfile.mkdtemp(prefix="t127u-"), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (the stand-in with Anki's windows, first; it makes nothing with "none")

# isort: split
import aqt.utils as utils  # noqa: E402
from aqt.qt import (  # noqa: E402
    QAction,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QImage,
    QLabel,
    QLineEdit,
    QMenu,
    QPainter,
    QPoint,
    QPushButton,
    QRectF,
    Qt,
    QVBoxLayout,
    QWidget,
    sip,
)
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as custom  # noqa: E402
import kioku.windows as windows  # noqa: E402
from kioku.custom.core import patch  # noqa: E402
from kioku.custom.ui import (  # noqa: E402
    adopt,
    adoptplan,
    controls,
    fit,
    look,
    menus,
    navbar,
    pictures,
    slides,
    symbols,
)
from kioku.custom.usage import charts, figures, profilelog, sampler, stalls  # noqa: E402

env, mw = ui43.env, ui43.mw
started = ui43.ui39.LOG.tell()  # (what the stand-in lacks is logged as it starts)
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


def page(*widgets):
    """A page as Anki has them: one column."""
    w = QWidget()
    box = QVBoxLayout(w)
    for each in widgets:
        box.addWidget(each)
    return w


# --- slides -------------------------------------------------------------------------------------
custom.config.save({"slide_pages": True})


def shown_host():
    host = QWidget()
    host.resize(300, 400)
    host.show()
    QTest.qWait(50)
    return host


host = shown_host()
slides.slide_between(host, lambda: None, True)
sip.delete(host)  # (closed before its slide has begun)
check("a window closed as its page slides: Settings doesn't wait for that slide", slides.Slide._running is None)
QTest.qWait(400)
check(
    "a window closed as its page slides: no slide is left running", slides.Slide._running is None, slides.Slide._running
)
host, switched = shown_host(), []
try:
    slides.slide_between(host, lambda: switched.append(1), True)
except RuntimeError as e:
    switched.append(e)
check("... and the next page opens", switched == [1], switched)
QTest.qWait(400)
host.hide()

held = []
for where in ("custom", "addons"):
    for path in pathlib.Path(__file__).resolve().parent.parent.joinpath(where).rglob("*.py"):
        made = re.findall(r"destroyed(?:\.connect\(|,)\s*(?:lambda|partial).*", path.read_text(encoding="utf-8"))
        held += [f"{path.name}: {line}" for line in made]
check("no function made on the spot is all that `destroyed` calls (it could end the app)", not held, held)

# --- Anki's pages as rows -----------------------------------------------------------------------
group = QGroupBox("Reviews")
lines = QVBoxLayout(group)
box = QCheckBox("Show play buttons on cards with audio")
lines.addWidget(box)
w = page(group)
adopt.adopt_page(w)
check(
    "a switch on one of Anki's pages: VoiceOver has its name",
    (box.accessibleName() or box.text()) == "Show play buttons on cards with audio",
    (box.accessibleName(), box.text()),
)

grid_box = QGroupBox("Order")
grid = QGridLayout(grid_box)
preset, empty = QLabel("Preset"), QComboBox()  # (filled later: a QComboBox without items is false in Python)
grid.addWidget(preset, 0, 0)
grid.addWidget(empty, 1, 0)  # (stacked: too wide for the phone)
grid._kc_pos = {id(preset): (0, 0), id(empty): (0, 1)}  # where they were (windows/ankiwindows)
holding = page(grid_box)
found = [row for _kind, (_box, rows) in adoptplan.plan_page(holding) or [] for row in rows]
check("a choice with nothing in it yet stays in its label's row", len(found) == 1 and found[0][1] is empty, found)

form_box = QGroupBox("Panel")
form = QFormLayout(form_box)
across = [QCheckBox("Show the panel"), QPushButton("Reset"), QLabel("It is drawn over the cards.")]
for each in across:
    form.addRow(each)
holding = page(form_box)
found = [row for _kind, (_box, rows) in adoptplan.plan_page(holding) or [] for row in rows]
check(
    "what an add-on puts across a form's row is in one row, once",
    found == [[each] for each in across],
    [[type(w).__name__ for w in row] for row in found],
)

box = QCheckBox("Synchronisierungsserverzertifikatsprüfungseinstellungen aktivieren")  # (a word as wide as the row)
row = adopt.make_row([box])
check(
    "a switch beside a word that leaves it no room: under its name, or the page is wider than the phone",
    isinstance(row.layout().itemAt(0).layout(), QVBoxLayout),
    (row.minimumSizeHint().width(), fit.row_width()),
)

field = QLineEdit()
row = adopt.make_row([QPushButton("&Find && Replace"), field])
check(
    "a field beside the button that names it: the name as its placeholder, with its &",
    field.placeholderText() == "Find & Replace",
    field.placeholderText(),
)

# --- numbers and choices ------------------------------------------------------------------------
number = controls.Stepper(5, 0, 10)
number.setEnabled(False)
number.set_value(6)
dim, off = (
    number.plus.icon().pixmap(14, 14).toImage(),
    controls.QIcon(pictures.pixmap("plus-off", False)).pixmap(14, 14).toImage(),
)
check("a number that can't be changed, shown again: its − and + stay dim", dim == off and not number.plus.isEnabled())

choice = QComboBox()
choice.addItems(["Short", "A choice with a much longer name than there is room for in its row"])
fit.follow_choice(choice, 300)
fit.follow_choice(choice, 160)  # (the row laid out again, narrower)
choice.setCurrentIndex(1)
check(
    "a long choice made: its box no wider than its row has room for",
    choice.minimumWidth() <= 160,
    choice.minimumWidth(),
)

# --- reading a page leaves nothing behind -------------------------------------------------------
inner = QWidget()
QGridLayout(inner).addWidget(QLabel("Again"), 0, 0)
kept = weakref.ref(inner)
outer = page(QGroupBox("Delays"))
QVBoxLayout(outer.findChild(QGroupBox)).addWidget(inner)
adoptplan.plan_page(outer)
sip.delete(outer)
del inner, outer
gc.collect()
check("reading a page keeps none of its widgets once it is gone", kept() is None, kept())

# --- menus --------------------------------------------------------------------------------------
menus._wrap_menus()  # (as the main window's init does)
menu = QMenu(mw)
menu.addAction("One")
menu.addAction("Two")
at = []
for _ in range(3):
    menu.popup(QPoint(120, 300))
    env.settle()
    at.append((menu.pos().x(), menu.pos().y()))
    menu.close()
    env.settle()
check("an add-on's menu opened again and again: at the same place", len(set(at)) == 1, at)
check("... its panel where it was asked for", at[0] == (120 - look.SHADOW, 300 - look.SHADOW), at[0])

tools, sub = QAction("Tools", mw), QMenu(mw)
sub.addAction("Check Database")
tools.setMenu(sub)
menus.show(mw, [tools], QPoint(20, 200))
env.settle()
tools.setMenu(None)  # (its add-on makes its menu anew while the list is open)
raised, hook = [], sys.excepthook
sys.excepthook = lambda *e: raised.append(e[1])
menus._open[0].actions()[0].trigger()
env.settle()
sys.excepthook = hook
menus._open[0].hide()
check("a row whose submenu was taken away meanwhile: no error window", not raised, raised)

symbols._by_label.clear()
real = utils.tr.actions_forget_card
try:
    utils.tr.actions_forget_card = None  # (an update named it otherwise)
    symbols._by_label.clear()
    kept = [symbols.for_row(str(getattr(utils.tr, name)())) for name in ("studying_bury_card", "actions_card_info")]
finally:
    utils.tr.actions_forget_card = real
    symbols._by_label.clear()
check("a translation an update renamed: Anki's other rows keep their symbols", kept == ["eye.slash", "info"], kept)

canvas = QImage(60, 60, QImage.Format.Format_ARGB32_Premultiplied)
canvas.fill(Qt.GlobalColor.white)
p = QPainter(canvas)
p.setClipRect(QRectF(0, 0, 60, 30))  # (the panel's: a row half scrolled out of sight)
symbols.draw(p, "copy", 19, 19, Qt.GlobalColor.black)
p.end()
under = [(x, y) for y in range(31, 60) for x in range(60) if canvas.pixelColor(x, y).lightness() < 200]
check("Create Copy's symbol stays inside the menu's panel", not under, under[:4])

check(
    "a menu's row with a real & in its name",
    menus._no_mnemonic("Pharm && &Micro") == "Pharm && Micro",
    menus._no_mnemonic("Pharm && &Micro"),
)

# --- title bars ---------------------------------------------------------------------------------
window = QWidget()
window.setWindowTitle("Statistics")
bar = windows.TitleBar(window)
custom.config.save({"navbar": False})
wide = bar._right.sizeHint().width()
navbar.unstyle(bar)
title = next(t for t in bar.findChildren(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly))
check(
    "Windows switched off: the title in Kioku's own style again",
    not title.property("kcBarTitle"),
    title.property("kcBarTitle"),
)
back = bar.findChild(QPushButton)
check(
    "... and its right side as wide as Back, as Kioku has it",
    bar._right.width() == back.sizeHint().width() or bar._right.minimumWidth() == back.sizeHint().width(),
    (bar._right.minimumWidth(), back.sizeHint().width(), wide),
)
custom.config.save({"navbar": True})
window.deleteLater()

# --- the kit's pictures -------------------------------------------------------------------------
folder, tempfile.tempdir = tempfile.tempdir, tempfile.mkdtemp()  # (as after an update: none drawn yet)
getattr(QImage, "save")  # noqa: B009  (looked up once: in the class's own dictionary from now on)
whole = vars(QImage)["save"]


def cut_short(self, path, *_args):
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n")  # (Kioku closed, or the phone full)
    return False


try:
    QImage.save = cut_short
    pictures.image("chevron", False)
    QImage.save = whole
    read = QImage(pictures.image("chevron", False))
    check("a picture's file cut short: drawn again at the next start", not read.isNull(), read.size())
finally:
    QImage.save = whole
    tempfile.tempdir = folder

# --- graphs -------------------------------------------------------------------------------------
raised = []
hook, sys.excepthook = sys.excepthook, lambda *e: raised.append(e[1])


def broken(*_args):
    raise ValueError("a reading that can't be drawn")


chart = charts.Chart("CPU", "accent", broken, figures.pct, 50, 180)
chart.resize(300, 130)
chart.show()
env.settle()
chart.hide()
slider = controls.Slider(5, 0, 10)
slider.resize(200, 40)
real, controls.palette = controls.palette, broken
slider.show()
env.settle()
slider.hide()
controls.palette = real
sys.excepthook = hook
check("a graph or a slider that can't be drawn: no error window", not raised, raised)

# --- the profiling log --------------------------------------------------------------------------
made, now = sampler.Sampler(lambda: 0), time.monotonic()
made.first = made.first._replace(at=now - 90, threads={1: ("engine", 0.0)})
made.last = made.first._replace(at=now - 30, threads={1: ("engine", 30.0)})  # (half a core, in the one minute read)
line = next((text for text in made.report() if text.startswith("CPU by thread")), "")
check("the profiling report: a thread's share is of the time between its readings", line.endswith("engine 50%"), line)

wrote, plain, profilelog.write = [], profilelog.write, lambda text: wrote.append(text)
was, stalls._watchdog = stalls._watchdog, types.SimpleNamespace()
owner = type("RustBackend", (), {"_run_command": lambda self, service, method, input: time.sleep(0.06) or b""})
sys.modules["anki._backend"], own = types.SimpleNamespace(RustBackend=owner), sys.modules["anki._backend"]
try:
    stalls.time_backend()

    def asks_for_a_note():
        return owner()._run_command(1, 2, b"")

    asks_for_a_note()
finally:
    sys.modules["anki._backend"], stalls._watchdog, profilelog.write = own, was, plain
check(
    "a slow call of the engine names who made it, not the kit's own wrapper",
    len(wrote) == 1 and ": t127_ui:" not in wrote[0] and "asks_for_a_note" in wrote[0].split(": ")[1].split(" ← ")[0],
    wrote,
)


class Screen:
    def draw(self):
        return self.read()

    def read(self):
        return stalls.main_stack()


@patch.around(Screen, "draw")
def drawn(plain, self):
    return plain(self)


def draws_the_screen():
    return Screen().draw()


held = draws_the_screen()
check(
    "a stall names who asked, not the kit's own wrapper",
    held.count(" ← ") == 4 and held.endswith("… test/t127_ui:draws_the_screen"),
    held,
)

errors = [t for t in ui43.ui39.LOG.getvalue()[started:].splitlines() if t.startswith("ERROR") and "paintEvent" not in t]
check("nothing else went wrong meanwhile", not errors, errors)
print(f"{N[0] - len(FAILS)}/{N[0]}")
sys.stdout.flush()
os._exit(bool(FAILS))
