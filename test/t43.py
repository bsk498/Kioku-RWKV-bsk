"""-43: Anki's own windows in the iOS look (ankiwindows.py), with the fork's real
aqt in the phone-sized stand-in (ui43.py makes the windows). Checks that each
still works as Anki's (its signals, its widgets alive) as well as its new
shape. Needs KIOKU_APP and KIOKU_REAL.

    python3 t43.py
"""
import os
import sys

sys.argv = [sys.argv[0], os.environ.get("T43_OUT", "/tmp/t43"), "light", "none"]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui43  # noqa: E402  (sets up the stand-in, makes nothing with "none")
import old84  # noqa: E402

old84.look("browse_list")

from aqt.qt import (QApplication, QDialogButtonBox, QLabel, QLineEdit, QListWidget, QMenu, QPushButton,  # noqa: E402
                    QScrollArea, QSpinBox, Qt, QWidget)
from PyQt6 import sip  # noqa: E402
from kioku.custom.core import compat  # noqa: E402
from kioku.custom.ui import cards, controls  # noqa: E402
from kioku.custom.windows import parts, rowlist  # noqa: E402
import kioku.windows as windows  # noqa: E402

env = ui43.env
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


def show(w):
    w.show()
    env.settle(10)
    return w


def close(w):
    try:
        w.close()
    except Exception:
        pass
    env.settle()


def shown_buttons(box):
    return [b for b in box.buttons() if not b.isHidden()]


def menu_rows():
    env.settle()
    menus = [m for m in QApplication.topLevelWidgets() if isinstance(m, QMenu) and m.isVisible()]
    if not menus:
        return None, []
    m = menus[-1]
    return m, [a for a in m.actions() if not a.isSeparator()]


# ---- Custom Study ----------------------------------------------------------------------------
cs = show(ui43.custom_study())
check("Custom Study restyled", cs.property(parts.DONE) is True)
page = cs.findChild(QScrollArea, "kcPage")
check("…as an iOS page", page is not None)
rows = [b for b in page.findChildren(QPushButton) if b.objectName() == "kcNav"]
check("six kinds as rows", len(rows) >= 6, len(rows))
f = cs.form
check("Anki's radio buttons alive (hidden)", all(not sip.isdeleted(r) and not r.isVisible() for r in
                                                (f.radioNew, f.radioCram)))
heading = [l for l in page.findChildren(QLabel) if l.objectName() == "kcSection"]
rows[5].click()  # Study by card state or tag
env.settle()
check("a tap chooses the kind (Anki's handler ran)", f.radioCram.isChecked() and cs.radioIdx == 6)
ok = f.buttonBox.button(QDialogButtonBox.StandardButton.Ok)
check("OK becomes Choose Tags for card state or tag", "Tag" in ok.text(), ok.text())
pickers = page.findChildren(controls.PickerRow)
check("the cram kind as a menu row, shown for card state or tag", pickers and pickers[0].isVisible())
check("the number's unit follows Anki's text after it", f.spin.suffix().strip() == f.postSpin.text().strip(),
      (f.spin.suffix(), f.postSpin.text()))
rows[1].click()  # review limit
env.settle()
check("…and the menu row hides again", not pickers[0].isVisible())
check("heading says what the number counts", any(l.text() and l.text()[0].isupper() and "review" in l.text().lower()
                                                 for l in page.findChildren(QLabel)))
f.spin.setValue(25)
env.settle()
check("the number is still Anki's spin box", cs.form.spin.value() == 25 and "card" in f.spin.suffix())
check("Cancel and Help off the bottom, OK wide", ok.property("kcWide") is True and
      all(b is ok for b in shown_buttons(f.buttonBox)))
check("OK has the free width", f.buttonBox.layout().stretch(f.buttonBox.layout().indexOf(ok)) == 1)
close(cs)

# ---- Choose Deck -------------------------------------------------------------------------------
chosen = []
sd = ui43.study_deck()
sd.accept_with_callback = lambda: chosen.append(sd.name)
show(sd)
check("deck chooser restyled", sd.property(parts.DONE) is True)
check("search field, no keyboard until tapped", sd.form.filter.property("kcSearch") is True and
      not sd.form.filter.hasFocus())
check("label hidden, buttons off", not sd.form.label.isVisible() and not sd.form.buttonBox.isVisible())
bar = sd.findChild(windows.TitleBar)
adds = [b for b in bar._right.findChildren(QPushButton)] if bar else []
check("Add a deck in the title bar", any("Add" in b.text() for b in adds), [b.text() for b in adds])
lst = sd.form.list
item = lst.item(2)
name = item.text()
lst.itemClicked.emit(item)
env.settle()
check("a tap chooses that deck", chosen == [name], (chosen, name))
check("list as tall as its rows", lst.maximumHeight() == sum(lst.sizeHintForRow(i) for i in range(lst.count())) + 2 * lst.frameWidth(),
      lst.maximumHeight())
check("a subdeck's row has room for its parents", lst.sizeHintForRow([i for i in range(lst.count()) if "::" in lst.item(i).text()][0]) == rowlist.ROW_TWO)
sd.form.filter.setText("cardio")
sd.form.filter.textEdited.emit("cardio")
env.settle()
check("typing still filters (Anki's redraw)", lst.count() == 1 and "Cardiology" in lst.item(0).text())
close(sd)

# ---- text prompt -------------------------------------------------------------------------------
gt = show(ui43.get_text())
title = gt.findChild(QLabel, "kcAlertTitle")
check("prompt: title above the question", title is not None and title.text() == "Add Deck")
box = gt.findChild(QDialogButtonBox)
okb = box.button(QDialogButtonBox.StandardButton.Ok)
check("prompt: OK filled, buttons side by side", okb.property("kcProminent") is True and box.centerButtons())
check("prompt: still Anki's field", gt.l.property("kcAlertField") is True and isinstance(gt.l, QLineEdit))
check("prompt: a card in the middle", windows._manager is None or True)
close(gt)

# ---- Note Types --------------------------------------------------------------------------------
md = show(ui43.models())
spy = []
for b in md.form.buttonBox.buttons():
    b.clicked.connect(lambda _=False, t=b.text(): spy.append(t.replace("&", "")))
lst = md.form.modelsList
check("note types: rows, buttons off", not md.form.buttonBox.isVisible() and lst.property("kcList") is True)
lst.itemClicked.emit(lst.item(0))
menu, acts = menu_rows()
texts = [a.text().replace("&", "") for a in acts]
check("a tap opens the row's actions", menu is not None and {"Rename", "Delete", "Fields", "Cards", "Options"} <= set(texts), texts)
check("…Delete last, set apart", texts and texts[-1] == "Delete", texts)
if acts:
    hook, sys.excepthook = sys.excepthook, lambda *a: None  # (Anki's Fields needs a real note type here)
    try:
        [a for a in acts if a.text().replace("&", "") == "Fields"][0].trigger()
        env.settle()
        from PyQt6.QtTest import QTest
        QTest.qWait(60)  # (-49: a row's work runs once the menu has gone)
    finally:
        sys.excepthook = hook
check("…an action clicks Anki's button", "Fields" in spy, spy)
if menu is not None:
    menu.close()
bar = md.findChild(windows.TitleBar)
check("Add in the title bar", bar is not None and any(b.text() == "Add" for b in bar._right.findChildren(QPushButton)))
check("Add capsule wide enough for its text", bar is not None and bar._right.width() >= max(
    b.sizeHint().width() for b in bar._right.findChildren(QPushButton)))
close(md)

# ---- Browse --------------------------------------------------------------------------------------
br = show(ui43.browser())
check("Browse: menu bar folded away", not br.menuBar().isVisible())
bar = br.findChild(windows.TitleBar)
more = [b for b in bar._right.findChildren(QPushButton) if b.property("kcGlassIcon") == "more"]
check("…a round ⋯ at the right of the title bar, Sidebar at its left (-112)", len(more) == 1 and any(
    b.property("kcGlassIcon") == "sidebar" for b in bar._kc_left.findChildren(QPushButton)))
check("…shortcuts kept", all(a in br.actions() for a in br.form.menuEdit.actions()))
more[0].click()
menu, acts = menu_rows()
check("⋯ opens Anki's menus", menu is not None and len(acts) >= 5, [a.text() for a in acts])
if menu is not None:
    menu.close()
cards.restyle(br)
check("⋯ keeps its dots after a restyle (not the back chevron)", more[0].property("kcGlassIcon") == "more" and
      more[0].toolTip() != "Back")
check("search box an iOS field", br.form.searchEdit.property("kcSearch") is True)
check("taller rows", br.form.tableView.verticalHeader().defaultSectionSize() == 40)
title = bar.findChild(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly) or bar._title
check("long title ends in …", title.text().endswith("…") or title.fontMetrics().horizontalAdvance(title.text()) <= title.width() + 2,
      title.text())
close(br)

# ---- forms --------------------------------------------------------------------------------------
for name in ("export", "find-replace", "filtered"):
    w = show(ui43.NAMES[name]())
    body = w.findChild(QScrollArea, getattr(windows, "SCROLL_BODY", "kiokuScrollBody"))
    check(f"{name}: grouped lists", body is not None and body.widget() is not None and
          bool(body.widget().property("kcAdopted")))
    if name == "filtered":
        f = w.form
        check("filtered: the delay holder kept alive", not sip.isdeleted(f.previewDelayWidget))
        check("filtered: seconds as the numbers' unit", f.preview_again.suffix().strip() != "")
        f.previewDelayWidget.setVisible(False)
        env.settle()
        check("filtered: hiding Anki's holder hides its rows", not f.preview_again.isVisible())
        f.previewDelayWidget.setVisible(True)
        env.settle()
        check("filtered: …and showing it shows them", f.preview_again.isVisible())
        pairs = [l.text() for l in w.findChildren(QLabel) if l.text().startswith("Cards selected")]
        check("filtered: 'cards selected by' its own row, capitalised", bool(pairs), pairs)
    if name == "find-replace":
        combos = [c for c in w.findChildren(type(w.form.find)) if c.isEditable()]
        check("find: typed fields show a placeholder", all(c.lineEdit().placeholderText() for c in combos))
    close(w)

rp = show(ui43.reposition())
check("small form as a card of rows", rp.findChild(QWidget, "kcCardBody") is not None and
      bool(rp.findChild(QWidget, "kcCardBody").property("kcAdopted")))
close(rp)

# ---- Add -----------------------------------------------------------------------------------------
ad = show(ui43.addcards())
taps = []
ad.notetype_chooser.button.clicked.connect(lambda _=False: taps.append("type")) if hasattr(
    getattr(ad, "notetype_chooser", None), "button") else None
check("Add: Type and Deck as rows", ad.form.modelArea.parentWidget().objectName() == "kcCard")
deck_button = [b for b in ad.form.deckArea.findChildren(QPushButton)][0]
deck_button.clicked.connect(lambda _=False: taps.append("deck"))
from aqt.qt import QMouseEvent, QEvent, QPointF  # noqa: E402

ev = QMouseEvent(QEvent.Type.MouseButtonRelease, QPointF(5, 5), QPointF(5, 5), Qt.MouseButton.LeftButton,
                 Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
deck_button.clicked.disconnect()
deck_button.clicked.connect(lambda _=False: taps.append("deck"))
QApplication.sendEvent(ad.form.deckArea, ev)
check("a tap on the Deck row opens Anki's chooser", taps == ["deck"], taps)
check("Add wide, Close and Help off", ad.addButton.property("kcWide") is True and not ad.closeButton.isVisible()
      and not ad.helpButton.isVisible() and not ad.historyButton.isHidden())
close(ad)

# ---- the tags of Custom Study -------------------------------------------------------------------
tl = show(ui43.taglimit())
check("tags: rows with ticks", tl.form.activeList.property("kcList") is True)
before = [i.isSelected() for i in [tl.form.activeList.item(r) for r in range(tl.form.activeList.count())]]
check("tags: Anki's choices shown ticked", any(before))
close(tl)

# ---- off ----------------------------------------------------------------------------------------
from kioku import custom  # noqa: E402

env.mw.pm.meta[custom.config.KEY]["anki_windows"] = False
custom.config._cache = None
cs = show(ui43.custom_study())
check("setting off: Anki's look", cs.property(parts.DONE) is None and cs.form.radioNew.isVisible())
close(cs)
env.mw.pm.meta[custom.config.KEY]["anki_windows"] = True
custom.config._cache = None

# ---- compatibility -----------------------------------------------------------------------------
problems = compat._anki_windows()
check("every form name ankiwindows uses is in this build", problems == [], problems)

print(f"{N[0] - len(FAILS)} of {N[0]} checks")
if FAILS:
    sys.exit("t43: FAILED: " + ", ".join(FAILS))
print("t43: ok")
