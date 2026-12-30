"""-124: Anki's windows that are a page with a row of buttons under it (pagewindows.py): Statistics, the card Preview, Card Types,
Card Info. One low row at the bottom, everything over it the page's, upright and sideways, and Anki's own buttons still doing their work.
Then a list whose window closed, and Browse's two style sheets in one go (ankiwindows.py).

    KIOKU_APP=… KIOKU_REAL=… python3 t124.py            (UI39_SCREEN and UI39_SAFE for another screen: 852x393 0,21 is the phone sideways;
                                                          T124_FONT=17: with a larger font of Qt's own)
"""
import os
import sys
import tempfile
import time
import types

sys.argv = ["t124.py", tempfile.mkdtemp(), "light", "none"]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS, COUNT = [], [0]


def check(name, ok, detail=""):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui43  # noqa: E402
from ui43 import col, env, mw  # noqa: E402
from aqt.qt import (QApplication, QBoxLayout, QCheckBox, QDialog, QDialogButtonBox, QMenu, QPushButton, QSize, Qt, QWidget)  # noqa: E402
import aqt.stats  # noqa: E402
import aqt.webview  # noqa: E402
from aqt.browser import previewer  # noqa: E402
from aqt.browser import card_info  # noqa: E402
from aqt.clayout import CardLayout  # noqa: E402
from anki.config import Config  # noqa: E402
import kioku.windows as windows  # noqa: E402
from kioku.custom.windows import ankiwindows, pagewindows, rowlist, sheet  # noqa: E402

if os.environ.get("T124_FONT"):  # (Qt's own font in this size: the phone's is larger than this computer's)
    font = QApplication.font()
    font.setPixelSize(int(os.environ["T124_FONT"]))
    QApplication.setFont(font)
Web = ui43.ui39.WebStub
Web.sizeHint = lambda self: QSize(400, 300)  # as Kioku's (webengine.py)
Web.setVisible = lambda self, v, _set=QWidget.setVisible: _set(self, True)
Web.hide = lambda self: None
mw.reviewer.revHtml = lambda: ""
mw.prepare_card_text_for_display = lambda t: t
card = col.get_card(col.find_cards("")[0])
_screen = QApplication.primaryScreen().size()
WIDE = _screen.width() > _screen.height()


def show(w):
    w.show()
    env.settle(12)
    return w


def wait(ms):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.004)


def close(w):
    w.close()
    env.settle()


def at(w, top):
    """w's place in the window: x, y, right, bottom."""
    p = w.mapTo(top, w.rect().topLeft())
    return p.x(), p.y(), p.x() + w.width(), p.y() + w.height()


def bar_of(w):
    return w.findChild(QWidget, pagewindows.BAR)


def room(w):
    """The window's own area: under the title bar, over the home indicator."""
    m = w.contentsMargins()
    return m.top(), w.height() - m.bottom()


def one_row(w, widgets, name):
    boxes = [at(x, w) for x in widgets if x.isVisible()]
    top, bottom = room(w)
    check(f"{name}: one low row along the bottom", boxes and max(b[3] for b in boxes) - min(b[1] for b in boxes) <= 52
          and bottom - 8 <= max(b[3] for b in boxes) <= bottom, (boxes, bottom))
    check(f"{name}: inside the screen, 16 from its sides", min(b[0] for b in boxes) >= 16 and max(b[2] for b in boxes) <= w.width() - 16, boxes)
    over = sorted(boxes)
    check(f"{name}: none over another", all(a[2] <= b[0] for a, b in zip(over, over[1:])), over)


def page_fills(w, web, name, under=70):
    top, bottom = room(w)
    x0, y0, x1, y1 = at(web, w)
    check(f"{name}: the page has the window's height but for the row", y0 <= top + 1 and y1 >= bottom - under and x1 - x0 >= w.width() - 2,
          ((x0, y0, x1, y1), (top, bottom)))


# --- Statistics ------------------------------------------------------------------------------------------------------------------
long = col.decks.id("Spanish::Listening Course, Parts 1 & 2")  # with it the row never fitted
col.decks.select(long)
saved, refreshed = [], []
aqt.stats.NewDeckStats.saveImage = lambda self: saved.append(1)
aqt.stats.NewDeckStats.refresh = lambda self: refreshed.append(self.deck_chooser.selected_deck_id)
picked = []
from aqt import deckchooser  # noqa: E402

deckchooser.DeckChooser.choose_deck = lambda self: picked.append(1)
w = show(aqt.stats.NewDeckStats(mw))
page_fills(w, w.form.web, "Statistics")
one_row(w, [w.form.deckArea.parentWidget()], "Statistics")
button = w.deck_chooser.deck
check("Statistics: the deck's name fits its place", button.fontMetrics().horizontalAdvance(button.text().replace("&&", "&")) <= button.width(),
      (button.text(), button.width()))
check("Statistics: its && is one &", "1 & 2" in button.text().replace("&&", "&") and "&&&" not in button.text(), button.text())
button.click()
check("Statistics: the row opens Anki's list of decks", picked == [1], picked)
share = [b for b in w.findChildren(QPushButton) if b.property("kcGlassIcon") == "share"]
check("Statistics: Save PDF is a button in the title bar, with its name", len(share) == 1 and share[0].isVisible()
      and share[0].accessibleName() == "Save PDF" and isinstance(share[0].parentWidget().parentWidget(), windows.TitleBar), share)
share[0].click()
check("Statistics: and saves", saved == [1], saved)
check("Statistics: no Close, no row of buttons left", not w.form.buttonBox.isVisible())
w.deck_chooser.selected_deck_id = ui43.did
env.settle()
check("Statistics: another deck chosen shows", "Cardiology" in button.text(), button.text())
close(w)
check("Statistics: closes as Anki's does", w.form.web is None)

# (a name so long that Kioku puts the deck's own row in a column before the kit has it)
col.decks.select(col.decks.id("Spanish::Listening Course, Parts 1 & 2::Cardiovascular Medicine::Physiology and Pathology"))
w = show(aqt.stats.NewDeckStats(mw))
one_row(w, [w.form.deckArea.parentWidget()], "Statistics, a very long deck name")
parts = [at(x, w) for x in w.form.deckArea.findChildren(QWidget) if x.isVisible() and x.height() > 8]
check("Statistics, a very long deck name: Deck, the name and the chevron beside each other",
      w.form.deckArea.layout().direction() == QBoxLayout.Direction.LeftToRight and all(a[2] <= b[0] + 1 for a, b in zip(sorted(parts), sorted(parts)[1:])), parts)
close(w)
col.decks.select(long)

# (an add-on's button in Statistics' row stays in reach)
from aqt import gui_hooks  # noqa: E402

own = []


def add_button(dlg):
    b = dlg.form.buttonBox.addButton("Export", QDialogButtonBox.ButtonRole.ActionRole)
    b.clicked.connect(lambda: own.append(1))


gui_hooks.stats_dialog_will_show.append(add_button)
w = show(aqt.stats.NewDeckStats(mw))
gui_hooks.stats_dialog_will_show.remove(add_button)
other = [b for b in w.form.buttonBox.buttons() if b.text() == "Export"][0]
check("Statistics: an add-on's button stays", other.isVisible() and at(other, w)[3] <= room(w)[1], at(other, w))
close(w)

# --- Preview ---------------------------------------------------------------------------------------------------------------------
moves = []


def preview(both=False, extra=False):
    col.set_config_bool(Config.Bool.PREVIEW_BOTH_SIDES, both)
    parent = types.SimpleNamespace(singleCard=True, card=card, has_previous_card=lambda: False, has_next_card=lambda: True,
                                   onPreviousCard=lambda: moves.append("prev"), onNextCard=lambda: moves.append("next"))
    p = previewer.BrowserPreviewer(parent, mw, lambda: moves.append("closed"))
    make = p._create_gui
    if extra:  # (as add-ons do it)
        def gui():
            make()
            b = p.bbox.addButton("Export", QDialogButtonBox.ButtonRole.ActionRole)
            b.clicked.connect(lambda: moves.append("export"))
            b.setShortcut("E")
        p._create_gui = gui
    p.open()
    p._updateButtons()
    return show(p)


p = preview()
side = bar_of(p).findChild(QCheckBox)
page_fills(p, p._web, "Preview")
one_row(p, [p._replay, side, p._prev, p._next], "Preview")
check("Preview: Anki's order, ‹ and › at the right", [at(x, p)[0] for x in (p._replay, side, p._prev, p._next)]
      == sorted(at(x, p)[0] for x in (p._replay, side, p._prev, p._next)) and at(p._next, p)[2] == at(bar_of(p), p)[2])
check("Preview: 44 high each", all(x.height() == 44 for x in (p._replay, side, p._prev, p._next)),
      [x.height() for x in (p._replay, side, p._prev, p._next)])
check("Preview: names for VoiceOver", [x.accessibleName() for x in (p._replay, p._prev, p._next)] == ["Replay Audio", "Previous", "Next"],
      [x.accessibleName() for x in (p._replay, p._prev, p._next)])
check("Preview: Back Side Only in full", side.text() == "Back Side Only" and side.sizeHint().width() <= side.width(), side.size())
check("Preview: ‹ off with nothing before", not p._prev.isEnabled() and p._next.isEnabled())


def ink(b, night=False):
    """How far the button's symbol is from what is behind it."""
    from aqt.qt import QIcon

    image = b.icon().pixmap(b.iconSize(), QIcon.Mode.Normal if b.isEnabled() else QIcon.Mode.Disabled).toImage()
    solid = [image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height()) if image.pixelColor(x, y).alpha() > 200]
    return abs(solid[len(solid) // 2].lightness() - (54 if night else 255))


check("Preview: ...and it looks off", ink(p._prev) < ink(p._next) / 2, (ink(p._prev), ink(p._next)))
p._next.click()
env.settle()
check("Preview: › shows the answer", p._state == "answer", p._state)
p._next.click()
check("Preview: › then goes to the next card", moves == ["next"], moves)
played = []
previewer.replay_audio = lambda c, q: played.append(q)
p._replay.click()
check("Preview: Replay plays the answer's sound", played == [False], played)
side.click()
env.settle()
check("Preview: Back Side Only is Anki's setting", col.get_config_bool(Config.Bool.PREVIEW_BOTH_SIDES) and p._show_both_sides)
image = p.grab().toImage()
x0, y0, x1, y1 = at(side, p)
fill = image.pixelColor(x0 + 10, (y0 + y1) // 2)
check("Preview: ...and filled while on", fill.blue() > 200 and fill.red() < 90, fill.name())
keys = [x.shortcut().toString() for x in (p._replay, side, p._prev, p._next)]
check("Preview: the shortcuts stay", keys == ["R", "B", "Left", "Right"], keys)
# the phone turned, or Kioku fitting the window again: still one row
manager = windows._manager if hasattr(windows, "_manager") else None
windows._fit_children(p, windows._available())
env.settle()
one_row(p, [p._replay, side, p._prev, p._next], "Preview, fitted again")
close(p)
check("Preview: closes", moves[-1] == "closed" and p._web is None, moves)

moves.clear()
p = preview(extra=True)
more = [b for b in bar_of(p).findChildren(QPushButton) if b.property("kcGlassIcon") == "more"]
check("Preview: an add-on's button is behind ⋯", len(more) == 1 and more[0].isVisible())
one_row(p, [p._replay, bar_of(p).findChild(QCheckBox), more[0], p._prev, p._next], "Preview with an add-on's button")
side = bar_of(p).findChild(QCheckBox)
check("Preview: ...and Back Side Only still in full", p.width() < 380 or side.sizeHint().width() <= side.width(), (side.sizeHint().width(), side.width()))
more[0].click()
env.settle()
menus = [m for m in QApplication.topLevelWidgets() if isinstance(m, QMenu) and m.isVisible()]
rows = [a for m in menus for a in m.actions() if a.text() == "Export"]
check("Preview: ...in a menu", len(rows) == 1, [a.text() for m in menus for a in m.actions()])
if rows:
    at_menu = menus[0].geometry()
    check("Preview: ...on the screen, over the row", at_menu.bottom() <= more[0].mapToGlobal(more[0].rect().topLeft()).y() + 20  # (the panel's shadow)
          and at_menu.top() >= 0, at_menu.getRect())
    rows[0].trigger()
    menus[0].close()
wait(500)
check("Preview: ...and works", "export" in moves, moves)
from PyQt6.QtTest import QTest  # noqa: E402

moves.clear()
p.activateWindow()
QTest.keyClick(p, Qt.Key.Key_E)
env.settle()
check("Preview: ...and so does its key", moves == ["export"], moves)
close(p)

# --- Card Types --------------------------------------------------------------------------------------------------------------------
note = col.get_note(col.find_notes("")[0])
c = show(CardLayout(mw, note, ord=0, parent=mw))
shown = [b for b in bar_of(c).findChildren(QPushButton) if b.isVisible()]
check("Card Types: Add Field, Flip and Save", [b.text() for b in sorted(shown, key=lambda b: at(b, c)[0])] == ["Add Field", "Flip", "Save"],
      [b.text() for b in shown])
one_row(c, shown, "Card Types")
check("Card Types: Help and Cancel are off", not [b for b in c.findChildren(QPushButton) if b.isVisible() and b.text() in ("Help", "Cancel")])
left, right = c.tform.template_box, c.pform.preview_box
if WIDE:
    check("Card Types sideways: side by side", at(left, c)[2] <= at(right, c)[0], (at(left, c), at(right, c)))
    check("Card Types sideways: room for some lines", c.tform.edit_area.viewport().height() >= 2 * c.tform.edit_area.fontMetrics().height(),
          c.tform.edit_area.viewport().height())
else:
    check("Card Types: the preview under the template, both as wide as the screen", at(left, c)[3] <= at(right, c)[1]
          and left.width() >= c.width() - 40 and right.width() >= c.width() - 40, (at(left, c), at(right, c)))
for b in (c.tform.front_button, c.tform.back_button, c.tform.style_button, c.pform.preview_front, c.pform.preview_back):
    check(f"Card Types: {b.text()} in full", b.sizeHint().width() <= b.width(), (b.sizeHint().width(), b.width()))
c.tform.style_button.click()
env.settle()
check("Card Types: Styling has no Add Field, as in Anki", not c.add_field_button.isVisible() and c.current_editor_index == 2)
c.tform.front_button.click()
env.settle()
check("Card Types: and Front has it again", c.add_field_button.isVisible())
before = (c.model["tmpls"][0]["qfmt"], c.model["tmpls"][0]["afmt"])
[b for b in shown if b.text() == "Flip"][0].click()
check("Card Types: Flip flips", c.model["tmpls"][0]["qfmt"] != before[0], before)
did = []
CardLayout.accept, accept = lambda self: did.append(1), CardLayout.accept
c2 = show(CardLayout(mw, note, ord=0, parent=mw))
[b for b in bar_of(c2).findChildren(QPushButton) if b.text() == "Save"][0].click()
check("Card Types: Save is Anki's", len(did) <= 1 and c2.isVisible())
CardLayout.accept = accept

# (Add Field, from the row: its own OK and Cancel along the bottom)
c.add_field_button.click()
env.settle(12)
added = [x for x in QApplication.topLevelWidgets() if isinstance(x, QDialog) and x.isVisible() and x.parentWidget() is c]
check("Card Types: Add Field opens", len(added) == 1, added)
if added:
    box = added[0].findChild(QDialogButtonBox)
    names = {b.text().replace("&", ""): at(b, added[0]) for b in box.buttons() if b.isVisible()}
    check("Add Field: OK as wide as the window, at its bottom", "OK" in names and names["OK"][3] >= room(added[0])[1] - 20
          and names["OK"][2] - names["OK"][0] >= added[0].width() - 60, (names, room(added[0])))
    added[0].reject()
    env.settle()


# (a Cloze note's own choice of card, and an add-on's button)
def with_button(layout):
    b = QPushButton("Configure Note Types")
    b.clicked.connect(lambda: did.append("own"))
    layout.buttons.insertWidget(0, b)


cloze = col.new_note(col.models.by_name("Cloze"))
cloze.fields[0] = "{{c1::a}} {{c2::b}} {{c3::c}}"
col.add_note(cloze, 1)
gui_hooks.card_layout_will_show.append(with_button)
c3 = show(CardLayout(mw, cloze, ord=1, parent=mw))
gui_hooks.card_layout_will_show.remove(with_button)
LEAST = 100 if min(_screen.width(), _screen.height()) >= 390 else 40
for when in ("", ", fitted again"):
    if when:
        windows._fit_children(c3, windows._available())
        env.settle()
    check(f"Card Types, Cloze{when}: the preview's page has room", c3.preview_web.height() >= LEAST, c3.preview_web.height())
choice = c3.pform.cloze_number_combo
check("Card Types, Cloze: the choice of card is in the first row, in the greyed template's place", choice.isVisible() and not c3.topAreaForm.templatesBox.isVisible()
      and abs(at(choice, c3)[1] - at(c3.topAreaForm.templateOptions, c3)[1]) < 14 and choice.height() >= 44, (at(choice, c3), choice.height()))
choice.setCurrentIndex(2)
env.settle()
check("Card Types, Cloze: and works", c3.ord == 2, c3.ord)
shown = [b for b in bar_of(c3).findChildren(QPushButton) if b.isVisible()]
one_row(c3, shown, "Card Types with an add-on's button")
check("Card Types with an add-on's button: it is behind ⋯, the others in full", not [b for b in shown if b.text() == "Configure Note Types"]
      and [b for b in shown if b.property("kcGlassIcon") == "more"] and all(b.width() >= b.sizeHint().width() for b in shown if b.text()),
      [(b.text(), b.width(), b.sizeHint().width()) for b in shown])
for b in shown:
    if b.property("kcGlassIcon") == "more":
        b.click()
env.settle()
rows = [(m, a) for m in QApplication.topLevelWidgets() if isinstance(m, QMenu) and m.isVisible() for a in m.actions() if a.text() == "Configure Note Types"]
check("Card Types: ...in its menu", len(rows) == 1)
if rows:
    rows[0][1].trigger()
    rows[0][0].close()
wait(500)
check("Card Types: ...and works", "own" in did, did)

# (Anki keeps the divider in the profile: not the kit's way round)
import aqt.utils  # noqa: E402

aqt.utils.saveSplitter(c3.mainArea, "CardLayoutMainArea")
c3.cleanup = lambda: None
c3.hide()
c3.deleteLater()
kept, ankiwindows.NEEDS["CardLayout"] = ankiwindows.NEEDS["CardLayout"], ("not_there",)
c4 = show(CardLayout(mw, note, ord=0, parent=mw))
ankiwindows.NEEDS["CardLayout"] = kept
check("Card Types in Anki's own look afterwards: its halves are Anki's way round", c4.mainArea.orientation() == Qt.Orientation.Horizontal)
c4.cleanup = lambda: None
c4.hide()
c4.deleteLater()
for x in (c2, c):
    x.cleanup = lambda: None
    x.hide()
    x.deleteLater()
env.settle()

# --- Card Info ---------------------------------------------------------------------------------------------------------------------


class QWebEngineView(Web):  # (Kioku knows a page by this name, and doesn't put its window in a scroll area)
    pass


card_info.AnkiWebView = QWebEngineView
info = card_info.BrowserCardInfo(mw)
info.set_card(card)
info.show()
env.settle(12)
d = info._dialog
check("Card Info: no Close under the page", not [b for b in d.findChildren(QDialogButtonBox) if b.isVisible()])
page_fills(d, d.web, "Card Info", under=2)
close(d)

# --- dark, and Anki changed ----------------------------------------------------------------------------------------------------------
from aqt.theme import theme_manager  # noqa: E402

p = preview()
theme_manager.night_mode = True
ankiwindows.restyle_all()
env.settle()
x0, y0, x1, y1 = at(p._replay, p)
check("...in dark too: ‹ looks off", ink(p._prev, True) < ink(p._next, True) / 2, (ink(p._prev, True), ink(p._next, True)))
dark = p.grab().toImage().pixelColor((x0 + x1) // 2, y0 + 5)
check("the theme changed while it is open: the row too", dark.lightness() < 110, dark.name())
theme_manager.night_mode = False
ankiwindows.restyle_all()
close(p)

# --- a list's window closed while its height was still to be set (an error window, December 27) ---------------------------------------
from aqt.qt import QListWidget, QVBoxLayout  # noqa: E402
from PyQt6 import sip  # noqa: E402
from kioku.custom.core import guard  # noqa: E402

raised = []
sys.excepthook = lambda kind, error, tb: raised.append(f"{kind.__name__}: {error}")
dlg = QDialog(mw)
box = QVBoxLayout(dlg)
view = QListWidget()
box.addWidget(view)
rowlist.look(view, current=lambda: None)
dlg.show()
env.settle()
view.addItems(["Latin", "Korean"])
dlg.close()
sip.delete(dlg)
env.settle()
check("a list filled as its window closes: no error", sip.isdeleted(view) and not raised, raised)
raised.clear()
# (and whatever else the kit does a moment too late: logged, no error window; its other errors still show)
from aqt.qt import QTimer  # noqa: E402

guard._no_gone_windows()
guard._no_gone_windows()  # (once)
space = {"__name__": "kioku.custom.made_up", "view": view}
exec("def late():\n    view.model()\ndef wrong():\n    raise RuntimeError('something else')", space)
QTimer.singleShot(0, space["late"])
env.settle()
check("the kit's work for a closed window: no error window, and Diagnostics has it", not raised and "made_up.late" in guard.status(),
      (raised, guard.status()))
gone = {"__name__": "somebodys_addon", "view": view}
exec("def paint():\n    view.setStyleSheet('color: red')", gone)
wrapped = QWidget.setStyleSheet
space_t = {"__name__": "kioku.custom.ui.textsize", "real": wrapped}
exec("def scaled(self, sheet):\n    return real(self, sheet)", space_t)
QWidget.setStyleSheet = space_t["scaled"]  # (as textsize._wrap_qt does for everyone)
QTimer.singleShot(0, gone["paint"])
env.settle()
check("somebody else's, by way of the kit's setStyleSheet: still shows", len(raised) == 1, raised)
raised.clear()
exec("def restyle():\n    view.setStyleSheet('')", space)
QTimer.singleShot(0, space["restyle"])
env.settle()
check("the kit's own by the same way: logged, under its own name", not raised and "made_up.restyle" in guard.status(), (raised, guard.status()))
QWidget.setStyleSheet = wrapped
QTimer.singleShot(0, space["wrong"])
QTimer.singleShot(0, lambda: view.model())  # (not the kit's)
env.settle()
check("any other error still shows, and only once", len(raised) == 2 and raised[0] == "RuntimeError: something else", raised)

for name, what in (("BrowserPreviewer", "Preview"), ("NewDeckStats", "Statistics"), ("CardLayout", "Card Types")):
    kept = ankiwindows.NEEDS[name]
    ankiwindows.NEEDS[name] = (*kept, "not_there")
    w = (preview() if name == "BrowserPreviewer" else show(aqt.stats.NewDeckStats(mw)) if name == "NewDeckStats"
         else show(CardLayout(mw, note, ord=0, parent=mw)))
    check(f"{what} not as expected: Anki's own buttons", bar_of(w) is None and any(
        b.isVisible() for b in w.findChildren(QPushButton) if not isinstance(b.parentWidget(), windows.TitleBar)))
    ankiwindows.NEEDS[name] = kept
    if name == "CardLayout":
        w.cleanup = lambda: None
        w.hide()
    else:
        close(w)

# --- Browse's two style sheets in one go ----------------------------------------------------------------------------------------------
import browse84  # noqa: E402

sets = []
put = QWidget.setStyleSheet


def counted(self, sheet, _put=put):
    if type(self).__name__ == "Browser":
        sets.append(sheet)
    return _put(self, sheet)


QWidget.setStyleSheet = counted
from aqt.browser.browser import Browser  # noqa: E402

RULE = "QWidget#an_addons { color: red; }"
made = Browser.__init__


def made_with_a_rule(self, *args, **kwargs):  # (an add-on that adds a rule of its own once Browse is made)
    made(self, *args, **kwargs)
    put(self, self.styleSheet() + RULE)


b = browse84.opened(env)
env.settle(12)
rule = b.property("kcOwnStyle") or ""
check("Browse opened: styled once", len(sets) == 1, [len(s) for s in sets])
check("... with Kioku's own rule and the kit's", rule and b.styleSheet() == rule + sheet.extra(False), (len(rule), len(b.styleSheet())))
from aqt.theme import Theme, theme_manager  # noqa: E402
from kioku.custom.bars import strip  # noqa: E402

strip._behind_top_bar = lambda *_a: None  # (browse84's top bar is a mock: its parents never end)
mw.pm.set_theme(Theme.DARK)
theme_manager.apply_style()
env.settle(12)
check("... and in the dark theme: Kioku's rule once, the kit's dark", b.styleSheet() == rule + sheet.extra(True)
      and b.styleSheet().count(rule) == 1, len(b.styleSheet()))
b.closeWithCallback(lambda: None)
env.settle(12)
Browser.__init__ = made_with_a_rule
import aqt  # noqa: E402

aqt.dialogs._dialogs["Browser"][1] = None
b = browse84.opened(env)
env.settle(12)
check("... a rule an add-on puts after it stays", b.styleSheet().count(RULE) == 1 and b.styleSheet().count(sheet.extra(True)) == 1,
      (b.styleSheet().count(RULE), b.styleSheet().count(sheet.extra(True))))
Browser.__init__ = made
QWidget.setStyleSheet = put

print(f"{COUNT[0] - len(FAILS)}/{COUNT[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
