"""-127: the windows package taken apart into a module per window. What was found wrong on the way: colours of the theme
before in windows that were open as it changed (the add-ons list, the gamepad windows, a small card in Anki's look), Save in
an add-on's config (its keyboard shortcut, and the text of the field still being typed in), a symbol's grey after the shade
of the pages changed, and a crash: the theme changed with the gamepad's Controls open.

    KIOKU_APP=… KIOKU_REAL=… python3 t127_windows.py
"""

import json
import os
import subprocess
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0], tempfile.mkdtemp(), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (sets up the stand-in, makes nothing with "none")

env, mw = ui43.env, ui43.mw
import aqt  # noqa: E402
import aqt.addons  # noqa: E402
import aqt.operations.scheduling as scheduling  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import (
    QApplication,
    QDialogButtonBox,
    QKeySequence,
    QLabel,
    QLineEdit,
    QPalette,
    QProgressBar,  # noqa: E402
    QRadioButton,
    Qt,
    QVBoxLayout,
)
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.bars import quicktheme  # noqa: E402
from aqt.qt import QColor  # noqa: E402
from kioku.custom.ui import look
from kioku.custom.windows import ankiwindows  # noqa: E402
from kioku.custom.windows import glyphs

# (what the kit's other features ask for as the theme changes)
mw._kc_menu = mw.toolbarWeb = mw.kioku_nav = None
mw.web = mw.bottomWeb = types.SimpleNamespace(
    eval=lambda js: None, page=lambda: types.SimpleNamespace(setBackgroundColor=lambda c: None)
)
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


def pump(seconds=0.2):
    env.settle()
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
    env.settle()


def turn(night):
    """Light to dark or back, as Dark Mode does it: Qt's style stays the same one (bars/quicktheme.py)."""
    quicktheme._keep_style = True
    env.theme(night)
    quicktheme._keep_style = False
    gui_hooks.theme_did_change()
    pump()


def ink(label):
    """The colour a label's words are drawn in."""
    label.ensurePolished()
    return label.palette().color(QPalette.ColorGroup.Active, QPalette.ColorRole.WindowText).name()


def ground(widget, x=None, y=None):
    """The colour a widget has at a point (its middle's left, inside any rounded corner)."""
    image = widget.window().grab().toImage()
    at = widget.mapTo(widget.window(), widget.rect().topLeft())
    scale = image.devicePixelRatio()
    x, y = 24 if x is None else x, widget.height() // 2 if y is None else y
    return image.pixelColor(int((at.x() + x) * scale), int((at.y() + y) * scale)).name()


try:
    from kioku import gamepad
except ImportError:
    gamepad = None  # (not in this Kioku)
if os.environ.get("T127"):  # (one of this test's own runs: see "Controls open" below)
    dialog = gamepad.ControlsDialog(mw, mw.pm)
    dialog.show()
    pump()
    turn(True) if os.environ["T127"] == "dark" else env.theme(True)
    pump()
    print("still here", flush=True)
    os._exit(0)

# --- the add-ons list, open as the theme changes ------------------------------------------------------------------------
base = mw.pm.addonFolder()
for folder, meta in (("1771074083", {"name": "Review Heatmap"}), ("1322529746", {"name": "AnkiHub", "disabled": True})):
    os.makedirs(os.path.join(base, folder), exist_ok=True)
    open(os.path.join(base, folder, "__init__.py"), "w").close()
    with open(os.path.join(base, folder, "meta.json"), "w") as f:
        json.dump(meta, f)
ui43.ui39.stub_web_views()
manager = aqt.addons.AddonManager(mw)
kept, mw.addonManager = mw.addonManager, manager
dialog = aqt.addons.AddonsDialog(manager)
pump()


def names():
    return {
        label.text(): label
        for label in dialog.findChildren(QLabel)
        if label.isVisible() and label.text() in ("Review Heatmap", "AnkiHub")
    }


light, dark = look.palette(False), look.palette(True)
check(
    "the add-ons list: one that is off is grey",
    ink(names()["AnkiHub"]) == light["sub"] != ink(names()["Review Heatmap"]),
    ink(names()["AnkiHub"]),
)
turn(True)
check(
    "... in the dark theme's grey after a change",
    (ink(names()["AnkiHub"]), ink(names()["Review Heatmap"])) == (dark["sub"], dark["fg"]),
    (ink(names()["AnkiHub"]), ink(names()["Review Heatmap"])),
)
turn(False)
check("... and back", ink(names()["AnkiHub"]) == light["sub"], ink(names()["AnkiHub"]))
dialog.reject()
mw.addonManager = kept
pump()


# --- an add-on's config ---------------------------------------------------------------------------------------------------
class Manager:
    """What ConfigEditor asks of Anki's add-on manager."""

    saved = None

    def __getattr__(self, name):
        return lambda *a, **k: None

    def addonConfigHelp(self, addon):  # noqa: N802
        return ""

    def addon_meta(self, addon):
        return types.SimpleNamespace(human_name=lambda: "Deck Stats")

    def addonConfigDefaults(self, addon):  # noqa: N802
        return {}

    def _addon_schema(self, addon):
        return {}

    def writeConfig(self, addon, conf):  # noqa: N802
        self.saved = conf


holder = type("Holder", (ui43.QDialog,), {})(mw)
holder.mgr = manager = Manager()
editor = aqt.addons.ConfigEditor(holder, "x", {"greeting": "hello", "show": True})
pump()
save = editor.form.buttonBox.button(QDialogButtonBox.StandardButton.Ok)
field = next(e for e in editor._kc_form.page.scroll.findChildren(QLineEdit) if e.text() == "hello")
keys = QKeySequence("Ctrl+Return")
check(
    "Config: Save, by Anki's shortcut too",
    save.text() == "Save" and save.shortcut() == keys,
    (save.text(), save.shortcut().toString()),
)
editor.activateWindow()
field.setFocus()
field.setText("good morning")
pump(0.1)
check("... a field being typed in", editor.focusWidget() is field)
save.setShortcut(keys)  # (so that what follows is about the text alone)
QTest.keyClick(editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
if manager.saved is None:  # (no window has the keyboard here: the button as its shortcut works it)
    save.animateClick()
pump(0.4)
check(
    "... Save by the shortcut keeps what is typed in it",
    (manager.saved or {}).get("greeting") == "good morning",
    manager.saved,
)
editor.close()
holder.close()
pump()

# --- a small card with something in it that the kit makes no rows of ---------------------------------------------------------
card = scheduling.QDialog(mw)  # (a dialog of the module that makes Reposition and Reset)
card.setWindowTitle("Reset")
box = QVBoxLayout(card)
box.addWidget(QProgressBar())
buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
box.addWidget(buttons)
turn(True)
card.show()
pump()
other = buttons.button(QDialogButtonBox.StandardButton.Cancel)
rounded = card.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
as_dark = ground(other, 20)
turn(False)
as_light = ground(other, 20)
check(
    "a card left in Anki's look: its buttons follow the theme",
    rounded and as_dark != as_light and QColor(as_light).lightness() > 180,
    (rounded, card.property("kcAnkiPlain"), as_dark, as_light),
)
card.close()
pump()

# --- a symbol's grey while its button is off ----------------------------------------------------------------------------------
from aqt.qt import QColor, QIcon, QSize  # noqa: E402


def off_grey(night):
    image = glyphs.icon("more", night).pixmap(QSize(22, 22), QIcon.Mode.Disabled).toImage()
    scale = image.width() / 22
    return image.pixelColor(int(11 * scale), int(11 * scale))


def near(a, b):
    return all(abs(x - y) <= 3 for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))


real = look.palette
first = off_grey(False)
look.palette = lambda night: {**real(night), "faint": "#336699"}  # (another shade of the pages, bars/tone.py)
check(
    "a symbol's grey follows the pages' shade",
    near(first, QColor(light["faint"])) and near(off_grey(False), QColor("#336699")),
    (first.name(), off_grey(False).name()),
)
look.palette = real


# --- the gamepad windows, open as the theme changes ------------------------------------------------------------------------
def goes_on(how):
    """Controls open as the theme changes, in a process of its own: Kioku closed at once, from inside Qt. Its Restore Defaults,
    out of its button box, kept the style Qt had made it with, and that style was gone."""
    got = subprocess.run(
        [sys.executable, os.path.abspath(__file__)],
        env={**os.environ, "T127": how},
        capture_output=True,
        text=True,
        timeout=120,
    )
    check(
        f"Controls open as {'light turns dark' if how == 'dark' else 'Anki changes its style'}: Kioku goes on",
        "still here" in got.stdout,
        (got.returncode, got.stderr[-200:]),
    )
    return got.returncode == 0


if gamepad is not None and goes_on("dark") & goes_on("style"):
    controls = gamepad.ControlsDialog(mw, mw.pm)
    controls.show()
    pump()
    check("Controls: the page's light grey", ground(controls, 4, 90) == light["bg"], ground(controls, 4, 90))
    picker = gamepad.ButtonPicker(controls, controls, gamepad.REVIEW, "good")
    picker.show()
    pump()
    segment = next(r for r in picker.findChildren(QRadioButton) if not r.isChecked())
    before = ground(segment, 6)
    turn(True)
    check("... the dark theme's black after a change", ground(controls, 4, 90) == dark["bg"], ground(controls, 4, 90))
    now = ground(segment, 6)
    check(
        "the button picker over it: its segments dark as well", before == "#e3e3e8" and now == "#1c1c1e", (before, now)
    )
    turn(False)
    picker.close()
    controls.close()
    pump()


# --- the sync window: measured when something in it changed, not with every step of its spinner ------------------
from aqt.progress import ProgressDialog  # noqa: E402

import kioku.windows as windows  # noqa: E402

measured = []
card_size = windows._card_size
windows._card_size = lambda *a: measured.append(1) or card_size(*a)
sync = ProgressDialog(mw)
sync.form.progressBar.setRange(0, 0)
sync.form.label.setText("Checking…")
sync.setWindowTitle("Syncing")
sync.show()
pump(0.5)
step, before, low = sync._kc_alert.step, len(measured), sync.height()
pump(0.8)
check(
    "the sync window's spinner turns, the window isn't measured for it",
    sync._kc_alert.step != step and len(measured) == before,
    (step, sync._kc_alert.step, len(measured) - before),
)
sync.form.label.setText("Optimizing presets: 3/10 (30%) | elapsed: 1m 02s | remaining: 2m 40s, and one more line of it")
pump(0.4)
check("... a longer text: measured, and the window grows", len(measured) > before and sync.height() > low, sync.height())
windows._card_size = card_size
sync.cancel()
pump(0.4)


# --- the rows of Anki's lists ---------------------------------------------------------------------------------------------
from aqt.qt import QListWidget, QWidget  # noqa: E402

from kioku.custom.windows import rowlist  # noqa: E402

around = QWidget()  # (never shown: Kioku would make a window of its own of the list)
listed = QListWidget(around)
listed.addItems(["Basic [30 notes]", "Cloze [1204 notes]"])
listed.resize(361, 104)
rowlist.look(listed, opens=True)
seen = listed.grab().toImage()


def inked(x0, x1, y0, y1):
    """Whether anything is drawn in this part of the list."""
    scale = seen.devicePixelRatio()
    at = lambda x, y: seen.pixelColor(int(x * scale), int(y * scale)).lightness()  # noqa: E731
    return any(abs(at(x, y) - at(4, 26)) > 40 for x in range(x0, x1) for y in range(y0, y1))


check(
    "a list's rows say their names, how many notes, and that they open",
    all(inked(16, 60, y, y + 40) and inked(200, 320, y, y + 40) and inked(334, 346, y, y + 40) for y in (6, 58)),
)

# --- a name that an update moved: what needs it goes without, and nothing else does ---------------------------------------------
import aqt.browser.table  # noqa: E402
import aqt.deckchooser  # noqa: E402
import aqt.notetypechooser  # noqa: E402
import kioku  # noqa: E402
import kioku.windows  # noqa: E402

from kioku.custom.core import start  # noqa: E402
from kioku.custom.windows import browsewindow, choosers, gamepadlook  # noqa: E402


class Controls:
    def actions_in(self, context):
        return ["again", "easy", "undo", "scroll-up", "scroll-down"]


class Chooser:
    def _update_button_label(self):
        pass


def without(owner, name, value=None):
    """owner.name taken out, or value in its place; what to give back."""
    kept = getattr(owner, name, None)
    delattr(owner, name) if value is None else setattr(owner, name, value)
    return owner, name, kept


hooks = list(gui_hooks.theme_did_change._hooks)
adapted = kioku.windows.ADAPTERS["Browser"]
moved = [
    without(kioku, "gamepad", types.SimpleNamespace(ControlsDialog=Controls, REVIEW="review")),
    without(aqt.deckchooser, "DeckChooser"),
    without(aqt.notetypechooser, "NotetypeChooser", Chooser),
    without(aqt.browser.table, "CellRow"),
]
for step in (gamepadlook._install, choosers.install, browsewindow.install):
    start.run("test", step)
check(
    "Kioku without its button picker: Scroll up and down still after the answers",
    Controls().actions_in("review")[2:4] == ["scroll-up", "scroll-down"],
    Controls().actions_in("review"),
)
check(
    "... and the windows it has follow the theme",
    any(getattr(h, "fn", h) is gamepadlook._restyle for h in gui_hooks.theme_did_change._hooks[len(hooks) :]),
)
check(
    "Anki without its deck chooser: a note type's name is cut to its row",
    hasattr(Chooser._update_button_label, "_kc_by"),
)
check("Anki without its cells: Browse's style sheets in one go", kioku.windows.ADAPTERS["Browser"] is not adapted)
gui_hooks.theme_did_change._hooks[:] = hooks
kioku.windows.ADAPTERS["Browser"] = adapted
for owner, name, value in moved:
    setattr(owner, name, value)

print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} checks")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
