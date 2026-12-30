"""-69 settings pages clean-up: the back chevron drawn in the tint colour (no
stale image from -39), numbers in grey on the Phone pages too, headers, notes
and the large title in line with the rows' text, switches in line with the
other controls at the right, the gamepad windows' title bar, the back
chevron at the left of every title bar, no whole-window repaints at whole
pixels (sharp), notes that name only switches that exist, the answer bar
preview's highlight that moves nothing, lists that come back where they
were, Anki's grids kept by rows, Syncing's hidden rows, shortened search
subtitles, Anki's groups spaced as a Phone page's sections, choice chevrons
in line with the switches; buttons as action rows at the inset (Kioku's
sync server), stacked choices and fields under their label's text, long
choices shortened with …, notes under the card they explain, the resets
that ask first, a long window title kept to its name and numbers, the
gamepad windows without Close and the button picker as an alert.
Needs KIOKU_APP (ui39).

    python3 t69_settings.py
"""
import os
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("tidy_prefs")  # (Anki's own rows and names; -84's: t84_more.py)
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


from aqt.qt import (  # noqa: E402
    QApplication, QCheckBox, QColor, QComboBox, QFont, QFontMetrics, QFrame, QGroupBox, QImage, QLabel, QLineEdit, QPoint, QPushButton, QSpinBox, QWidget,
)
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.ui import cards, controls, fit, look, navbar, pictures, sheets  # noqa: E402
from kioku.custom.windows import gamepadlook, rowlist  # noqa: E402

env = ui39.Env(night=False)
LIGHT = look.palette(False)


def ink_x(widget, y0=0, y1=None):
    """The first column, from the left, with a pixel far from the widget's background."""
    img = widget.grab().toImage()
    y1 = img.height() if y1 is None else min(y1, img.height())

    def rgb(x, y):  # over white: a see-through widget's pixels
        c = img.pixelColor(x, y)
        a = c.alphaF()
        return [v * a + 255 * (1 - a) for v in (c.red(), c.green(), c.blue())]

    bg = rgb(0, max(y0, 0))
    for x in range(img.width()):
        for y in range(max(y0, 0), y1):
            if sum(abs(i - j) for i, j in zip(rgb(x, y), bg)) > 150:
                return x
    return None


def x_in(widget, ref):
    return widget.mapTo(ref, QPoint(0, 0)).x()


def colour(label):
    label.ensurePolished()
    return label.palette().color(label.foregroundRole()).name()


def head_and_card(view):
    """From the top of a page's view: the first row of the first header's ink, and the first card's top."""
    img = view.grab().toImage()
    w = img.width()

    def rgb(x, y):
        c = img.pixelColor(x, y)
        return c.red(), c.green(), c.blue()

    bg = rgb(w // 2, 1)
    card = QColor(LIGHT["card"])
    card = card.red(), card.green(), card.blue()
    head = None
    for y in range(img.height()):
        if rgb(w // 2, y) == card:
            return head, y
        if head is None and any(sum(abs(a - b) for a, b in zip(rgb(x, y), bg)) > 150
                                for x in range(look.INSET, look.INSET + 90)):
            head = y
    return head, None


def last_ink(widget):
    """The last column, from the left, with dark ink (a combo box's chevrons)."""
    img = widget.grab().toImage()
    last = None
    for x in range(img.width()):
        for y in range(img.height()):
            c = img.pixelColor(x, y)
            if c.alpha() > 128 and c.red() + c.green() + c.blue() < 600:
                last = x
                break
    return last


# --- the back chevron image: the tint colour, not a stale -39 picture ----------------------
check("images renamed since -39 (the cached black chevron is not used)", pictures.IMAGES != "39", pictures.IMAGES)
for night in (False, True):
    img = QImage(pictures.image("back", night))
    solid = [img.pixelColor(x, y) for x in range(img.width()) for y in range(img.height())
             if img.pixelColor(x, y).alpha() > 200]
    accent = QColor(look.palette(night)["accent"])
    blue = solid and all(abs(c.red() - accent.red()) < 40 and abs(c.blue() - accent.blue()) < 40 for c in solid)
    check(f"back chevron is the tint colour ({'dark' if night else 'light'})", bool(blue),
          [c.name() for c in solid[:3]])

prefs = env.preferences()
env.settle()
nav = prefs.kioku_nav
phone = prefs.kioku_phone

# --- the Phone pages -----------------------------------------------------------------------
nav.open(phone.scroll)
env.settle()
phone.go("Answer Bar")
env.settle()
bar_body = phone._pages["Answer Bar"].scroll.widget()
steppers = [w for w in bar_body.findChildren(controls.Stepper) if w.isVisible()]
check("Phone numbers in grey, as Anki's and Remaining Time's",
      steppers and colour(steppers[0].label) == LIGHT["sub"], steppers and colour(steppers[0].label))

switch = [c for c in bar_body.findChildren(QCheckBox) if c.isVisible()][0]
picker = [p for p in bar_body.findChildren(controls.PickerRow) if p.isVisible()][0]
switch_right = x_in(switch, bar_body) + look.SWITCH_W  # (the track is at the box's left)
stepper_right = x_in(steppers[0].buttons, bar_body) + steppers[0].buttons.width()
mark_right = x_in(picker.mark, bar_body) + picker.mark.width()
check("a switch is as wide as its track (no room for text it hasn't got)", switch.width() == look.SWITCH_W,
      switch.width())
check("switch, stepper and choice end at the same place", abs(switch_right - stepper_right) <= 1
      and abs(switch_right - mark_right) <= 2, (switch_right, stepper_right, mark_right))
nav.back()
env.settle()

# headers and notes in line with the rows' text
phone.go("Gestures")
env.settle()
body = phone._pages["Gestures"].scroll.widget()
header = [w for w in body.findChildren(QLabel, "kcSection") if w.isVisible()][0]
note = [w for w in body.findChildren(QLabel, "kcNote") if w.isVisible()][0]
row_label = [w for w in body.findChildren(QLabel) if w.property("kcRowLabel") and w.isVisible()] or [
    w for w in body.findChildren(QLabel) if w.isVisible() and w.objectName() not in ("kcSection", "kcNote", "kcLarge")]
row_label = row_label[0]
row_x = x_in(row_label, body) + ink_x(row_label)
head_x = x_in(header, body) + ink_x(header)
note_x = x_in(note, body) + ink_x(note)
check("section header in line with the rows' text", abs(head_x - row_x) <= 2, (head_x, row_x))
check("note in line with the rows' text", abs(note_x - row_x) <= 2, (note_x, row_x))
nav.back()
env.settle()


def page_notes(title):
    page = phone.page_for(title)
    return " ".join(w.text() for w in page.scroll.widget().findChildren(QLabel, "kcNote"))


check("Top Bar's note names no removed switch (Instant taps)", "Instant taps" not in page_notes("Top Bar"))
check("Touch's note names no removed switch (Faster touch)", "Faster touch" not in page_notes("Gestures"))

touch = phone.page_for("Gestures")
tlay = touch.layout
order = [tlay.itemAt(i).widget() for i in range(tlay.count()) if tlay.itemAt(i).widget() is not None]


def note_after(head):
    i = [k for k, w in enumerate(order) if isinstance(w, QLabel) and w.objectName() == "kcSection"
         and w.text() == head][0]
    w = order[i + 2] if i + 2 < len(order) else None
    return w.text() if isinstance(w, QLabel) and w.objectName() == "kcNote" else ""


check("Gestures: the note under the card it explains (Swipes)",
      note_after("Swipes").startswith("On the answer:"), note_after("Swipes"))
diag = phone.page_for("General")
resets = [b for b in diag.scroll.widget().findChildren(QPushButton, "kcAction") if b.text().startswith("Reset All")]
check("Reset All to Defaults…: red and '…' as it asks first (as Remaining Time's)",
      resets and resets[0].text().endswith("…") and resets[0].property("kcDanger"),
      resets and (resets[0].text(), resets[0].property("kcDanger")))

# (-70: Top Bar's first group has no header any more, iOS's Settings never repeating the page's
# title over it; Gestures and Touch starts with one, "Taps")
phone.go("Gestures")
env.settle()
phone_head, phone_card = head_and_card(phone._pages["Gestures"].scroll.viewport())
nav.back()
env.settle()

# the large title in line with the root list's text
nav.back()
env.settle()
root_body = nav.root.widget()
large = nav.root_page.large
action = [b for b in root_body.findChildren(QPushButton, "kcAction") if b.text() == "Check Database"][0]
nav.root.verticalScrollBar().setValue(0)
env.settle()
large_x = x_in(large, root_body) + ink_x(large)
action_x = x_in(action, root_body) + ink_x(action, 10, 40)
check("large title in line with the list's text", abs(large_x - action_x) <= 3, (large_x, action_x))

# the list comes back where it was left (-59), with the search field on it
bar = nav.root.verticalScrollBar()
bar.setValue(min(90, bar.maximum()))
kept = bar.value()
for title in ("Review", "Phone", "Syncing"):
    nav.open_title(title)
    env.settle()
    nav.back()
    env.settle()
check("root list back where it was left", kept > 0 and bar.value() == kept, (kept, bar.value()))
bar.setValue(0)
env.settle()

# --- Anki's pages ----------------------------------------------------------------------------
nav.open_title("Appearance")
env.settle()
page = nav.tabs.currentWidget()
pbody = page.widget() if hasattr(page, "widget") else page
group = [g for g in pbody.findChildren(QGroupBox) if g.isVisible() and g.title()][0]
labels = [w for w in group.findChildren(QLabel) if w.property("kcRowLabel") and w.isVisible()]
title_x = ink_x(group, 15, 45)
label_x = x_in(labels[0], group) + ink_x(labels[0])
check("Anki's group titles in line with their rows' text", abs(title_x - label_x) <= 2, (title_x, label_x))
title = group.title()
group.setTitle("Taps")  # the same ink as the Phone page's header
env.settle()
anki_head, anki_card = head_and_card(page.viewport())
group.setTitle(title)
check("Anki's first group title and card at a Phone page's height",
      (anki_head, anki_card) == (phone_head, phone_card) and phone_card, ((anki_head, anki_card), (phone_head, phone_card)))
track_right = max(x_in(c, pbody) + look.SWITCH_W for c in pbody.findChildren(QCheckBox) if c.isVisible())
ends = [x_in(c, pbody) + last_ink(c) for c in pbody.findChildren(QComboBox)
        if c.isVisible() and x_in(c, pbody) > 100]  # (not one stacked under its label)
check("choice chevrons end in line with the switches", ends and all(abs(e - track_right) <= 3 for e in ends),
      (ends, track_right))
nav.back()
env.settle()

nav.open_title("Review")
env.settle()
page = nav.tabs.currentWidget()
pbody = page.widget() if hasattr(page, "widget") else page
first_label = [w for w in pbody.findChildren(QLabel) if w.text().startswith("Next day starts at")]
row = first_label[0] if first_label else None
while row is not None and not row.property("kcRow"):
    row = row.parentWidget()
check("a grid Kioku stacked keeps label and number in one row (Next day starts at)",
      row is not None and row.findChild(QSpinBox) is not None)
spins = [s for s in pbody.findChildren(QSpinBox) if s.isVisible()]
check("Anki's numbers grey too", spins and colour(spins[0]) == LIGHT["sub"], spins and colour(spins[0]))
nav.back()
env.settle()

nav.open_title("Editing")
env.settle()
page = nav.tabs.currentWidget()
pbody = page.widget() if hasattr(page, "widget") else page
deck = [c for c in pbody.findChildren(QComboBox) if c.isVisible() and c.property("kcStacked")]
if deck:
    cut = []
    deck[0].setFixedWidth(deck[0].fontMetrics().horizontalAdvance(deck[0].currentText()) - 20)
    filt = deck[0]._kc_elide
    inner = type(filt).eventFilter
    type(filt).eventFilter = lambda self, obj, evt: cut.append(inner(self, obj, evt)) or cut[-1]
    deck[0].grab()  # (painted through the filter)
    type(filt).eventFilter = inner
    check("a stacked choice too long for its row is shortened with … (Default deck), not cut mid-word", True in cut, cut)
else:
    check("Editing stacks Default deck under its label", False)
nav.back()
env.settle()

nav.open_title("Syncing")
env.settle()
page = nav.tabs.currentWidget()
pbody = page.widget() if hasattr(page, "widget") else page
field = [e for e in pbody.findChildren(QLineEdit) if e.isVisible() and len(e.placeholderText()) > 20]
label = [w for w in pbody.findChildren(QLabel) if w.text().startswith("Self-hosted") and w.isVisible()]
check("a field with a long hint goes under its label, across the row (Self-hosted sync server)",
      field and label and field[0].mapTo(pbody, QPoint(0, 0)).y() >= label[0].mapTo(pbody, QPoint(0, 0)).y()
      + label[0].height() - 2 and field[0].width() >= fit.row_width() - 20,
      field and (field[0].geometry(), label and label[0].geometry()))
if field and label:
    fx = x_in(field[0], pbody) + ink_x(field[0])
    lx = x_in(label[0], pbody) + ink_x(label[0])
    check("... its hint where the label's text starts", abs(fx - lx) <= 2, (fx, lx))
lay = pbody.layout()
items = [lay.itemAt(i).widget() for i in range(lay.count())]
gaps = []
for i, w in enumerate(items):
    if isinstance(w, QFrame) and w.objectName() == "kcCard" and w.isHidden() and i > 0:
        gaps.append(items[i - 1] is not None and not items[i - 1].isHidden())
check("Syncing: a hidden group leaves no gap above the next", not any(gaps), gaps)
shown_cards = [w for w in pbody.findChildren(QFrame, "kcCard") if w.isVisible()]
check("Syncing: every card shown has a row shown",
      all(any(r.isVisible() for r in c.findChildren(QWidget) if r.property("kcRow")) for c in shown_cards))
nav.back()
env.settle()

nav.open_title("Advanced")
env.settle()
page = nav.tabs.currentWidget()
pbody = page.widget() if hasattr(page, "widget") else page
acts = {b.text(): b for b in pbody.findChildren(QPushButton) if b.property("kcRowAction")}
pair = [acts.get("Copy address"), acts.get("Use for this profile"), acts.get("Delete server data…")]
check("Kioku's sync server: Copy address, Use for this profile, Delete server data… each an action row",
      all(b is not None for b in pair), sorted(acts))
if all(b is not None for b in pair):
    rows = {b.parentWidget() for b in pair}
    xs = [x_in(b, pbody) + ink_x(b) for b in pair]
    check("... one row each, their text at the rows' inset", len(rows) == 3 and max(xs) - min(xs) <= 2
          and abs(xs[0] - (x_in(pair[0].parentWidget().parentWidget(), pbody) + look.INSET)) <= 3, xs)
nav.back()
env.settle()

# --- the search's shortened subtitles --------------------------------------------------------
if nav.search is not None:
    nav.search.field.setText("size")
    QTest.qWait(400)
    env.settle()
    rows = nav.search.card.frame.findChildren(QPushButton, "kcNav") if nav.search.card else []
    subs = [lb for r in rows for lb in r.findChildren(QLabel) if lb.property("kcSubtitle")]
    check("search finds the sizes", len(subs) >= 3, len(subs))
    subs = [lb for lb in subs if "Answer Bar" in str(lb.property("kcFull"))]
    fits = all(lb.fontMetrics().horizontalAdvance(lb.text()) <= lb.contentsRect().width() + 1 for lb in subs)
    full = all(str(lb.property("kcFull")).startswith("Phone › Answer Bar") for lb in subs)
    check("subtitles fit their rows, the whole path kept", fits and full,
          [(lb.text(), lb.property("kcFull")) for lb in subs[:2]])
    nav.search.field.setText("")
    QTest.qWait(300)
prefs.close()
env.settle()

# --- the gamepad windows: Kioku's title bar as everywhere ------------------------------------
from kioku import gamepad  # noqa: E402

gamepadlook._install()
d = gamepad.ControlsDialog(env.mw, env.mw.pm)
d.show()
env.settle(10)
titlebar = d.findChild(QWidget, sheets.TITLE_BAR)
check("gamepad Controls has Kioku's title bar", titlebar is not None)
if titlebar is not None:
    back = [b for b in titlebar.findChildren(QPushButton) if b.isVisible()][0]
    pic = back.grab().toImage()
    inside = pic.pixelColor(36, 22)  # right of the chevron: the capsule's white, before -69
    check("gamepad: Back is the plain chevron (no white capsule)",
          back.width() == 44 and (inside.alpha() == 0 or inside.name() == LIGHT["bg"]),
          (back.size(), inside.name(), inside.alpha()))
    x = ink_x(back)
    check("gamepad: the chevron at the button's left, as in Preferences", x is not None and x <= 6, x)
    title = titlebar.findChild(QLabel)
    title.ensurePolished()
    check("gamepad: the title 17 px in the text colour",
          title.font().pixelSize() == 17 and colour(title) == LIGHT["fg"], (title.font().pixelSize(), colour(title)))
lists = list(getattr(d, "lists", {}).values())
check("gamepad list rows end in the settings chevron",
      lists and lists[0].itemDelegate().row(lists[0].model().index(0, 0)).mark == "chevron")
d.close()
env.settle()
check("every title bar's chevron at the left (navbar rule)", "text-align: left" in sheets.title_bar(False))

f = QFont()
f.setPixelSize(17)
f.setWeight(QFont.Weight.DemiBold)
fm = QFontMetrics(f)
long_title = "Browse (1 of 30 cards selected)"
room = fm.horizontalAdvance("Browse (1 of 30)") + 4
check("a long title keeps its name and numbers (Browse (1 of 30)), not 'Browse (1 of 30 c…'",
      navbar._short_title(long_title, fm, room) == "Browse (1 of 30)", navbar._short_title(long_title, fm, room))
check("... and a title that fits is left whole", navbar._short_title(long_title, fm, 1000) == long_title)
check("... with no room for the numbers, the name", navbar._short_title(long_title, fm, fm.horizontalAdvance("Browse") + 2)
      == "Browse", navbar._short_title(long_title, fm, fm.horizontalAdvance("Browse") + 2))

# gamepad: Close goes (Back closes), the picker as an alert
d = gamepad.ControlsDialog(env.mw, env.mw.pm)
d.show()
env.settle(10)
shown = [b.text().replace("&", "") for b in d.findChildren(QPushButton) if b.isVisible()]
check("gamepad Controls: no Close beside Back", "Close" not in shown, shown)
restore = [b for b in d.findChildren(QPushButton) if b.text().replace("&", "") == "Restore Defaults"]
check("... Restore Defaults across the window as Add Keyboard Shortcut…",
      restore and restore[0].isVisible() and restore[0].parentWidget() is d
      and restore[0].width() == [b for b in d.findChildren(QPushButton) if b.text().startswith("Add Keyboard")][0].width(),
      restore and (restore[0].isVisible(), type(restore[0].parentWidget()).__name__))
lists = list(getattr(d, "lists", {}).values())
ctx = next(iter(d.lists)) if lists else None
aid = lists[0].item(0).data(256) if lists and lists[0].count() else "answer_good"
b = gamepad.BindingsDialog(d, ctx, aid)
b.show()
env.settle(10)
shown = [x.text().replace("&", "") for x in b.findChildren(QPushButton) if x.isVisible()]
check("gamepad binding window: no Close beside Back", "Close" not in shown, shown)
check("... its card as tall as its rows", b.list.height() == b.list.count() * rowlist.ROW,
      (b.list.height(), b.list.count()))
picker = gamepad.ButtonPicker(b, d, ctx, aid)
from kioku.custom.windows import alertpanel, alerts  # noqa: E402
if alerts.active():
    check("gamepad button picker drawn as the kit's alerts (rounded panel, not Kioku's square card)",
          bool(picker.property(alertpanel.ALERT)), picker.property(alertpanel.ALERT))
picker.close()
b.close()
d.close()
env.settle()

# --- a repaint after a scroll only at a fractional scale --------------------------------------
saved = os.environ.get("QT_SCALE_FACTOR")
os.environ["QT_SCALE_FACTOR"] = "1"
sharp_page = cards.Page("x")
check("whole pixels: no repaint after each scroll", not sharp_page.scroll.viewport().property("kcRepaint"))
os.environ["QT_SCALE_FACTOR"] = "0.85"
soft_page = cards.Page("y")
check("85%: a repaint when a scroll ends", bool(soft_page.scroll.viewport().property("kcRepaint")))
if saved is None:
    os.environ.pop("QT_SCALE_FACTOR", None)
else:
    os.environ["QT_SCALE_FACTOR"] = saved
_ = (scrolling, QApplication)

print(f"{N[0] - len(FAILS)}/{N[0]}")
sys.exit(1 if FAILS else 0)
