"""-39: the iOS 26 look, in the phone-sized stand-in (ui39: the fork's real
aqt, Kioku's real window manager, a real profile and collection).

- every Preferences page Anki builds becomes a grouped list, Review too
  (Kioku's word-wrapped check box text no longer stops it);
- spin boxes get the − | + stepper, which steps Anki's own spin box and
  greys out at the ends; combo boxes open the kit's menu with the current
  choice ticked, and a choice there sets Anki's combo box;
- the Phone pages' choices open a menu and save the setting;
- Back after a choice list goes to the right page (the stack holds pages,
  not tab numbers that move);
- every window's title bar: 52 tall, a round back button with the chevron
  alone, no rule under it (pixels); the setting off brings Kioku's back;
- the switch, stepper and chevron images have iOS 26's sizes;
- the Preferences root has a large title and an empty bar title until it
  scrolls away.

    python3 t39.py [OUT]   (OUT: keep the images)
"""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39
from aqt.qt import (QApplication, QCheckBox, QComboBox, QDialog, QImage, QLabel, QMenu, QMouseEvent,
                    QPoint, QPointF, QPushButton, QRect, QScrollArea, QSpinBox, Qt, QVBoxLayout, QEvent)

out = sys.argv[1] if len(sys.argv) > 1 else None
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("ok  " if ok else "FAIL"), name, detail)


def open_menu():
    """The menu the kit opened last (menus.show keeps it), if it is showing."""
    ui39.app.processEvents()
    from kioku.custom.ui import menus

    m = menus._open[0] if menus._open else None
    try:
        return m if m is not None and m.isVisible() else None
    except RuntimeError:
        return None


def close_menus():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QMenu) and w.isVisible():
            w.close()
    ui39.app.processEvents()


def click(widget, pos=None):
    pos = pos or QPointF(widget.width() / 2, widget.height() / 2)
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        ev = QMouseEvent(kind, pos, widget.mapToGlobal(pos), Qt.MouseButton.LeftButton,
                         Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(widget, ev)


from kioku.custom.ui import controls, navbar, pictures

# images at iOS 26's sizes (3x)
for name, size in (("switch-on", (189, 84)), ("chevron", (26, 42)), ("back", (36, 63)), ("plus", (42, 42))):
    img = QImage(pictures.image(name, False))
    check(f"image {name} {size}", (img.width(), img.height()) == size, (img.width(), img.height()))

for night in (False, True):
    tag = "dark" if night else "light"
    env = ui39.Env(night=night)
    prefs = env.preferences()
    nav = prefs.kioku_nav

    # root: large title, empty bar title, glass back, bar 52 tall
    import kioku.windows as kw

    bar = prefs.findChild(kw.TitleBar, kw.BAR_PROPERTY)
    check(f"{tag}: Preferences uses Kioku's bar", bar is not None and nav.bar.widget is bar)
    check(f"{tag}: bar 52 tall", bar.height() == 52, bar.height())
    back = nav.bar.back
    check(f"{tag}: back is the plain chevron (-59)", back.property("kcChevronBack") and back.text() == ""
          and back.width() == 44, (back.property("kcChevronBack"), back.text(), back.width()))
    check(f"{tag}: large title on the root", nav.root_page.large is not None and nav.root_page.large.text())
    title = bar.findChild(QLabel)
    check(f"{tag}: bar title empty at the root", title.text().strip() == "", repr(title.text()))
    img = env.shot(prefs, f"{tag}-t39-root", out)
    rule = [l for l in ui39.lines(img, QRect(0, 60, ui39.W, 70)) if l[0] == "h" and l[3] > 150]
    check(f"{tag}: no rule under the bar", not rule, rule)

    # every Anki page adopts
    tabs = nav.tabs
    names = {}
    for i in range(1, tabs.count()):
        page = tabs.widget(i)
        text = tabs.tabText(i)
        if text in ("Phone",) or page is None:
            continue
        nav.open(page)
        env.settle()
        inner = page.widget() if isinstance(page, QScrollArea) and page.widget() else page
        names[text] = bool(inner.property("kcAdopted"))
        nav.back()
        env.settle()
    labs = [t for t in names if not names[t]]
    check(f"{tag}: Anki's pages are lists (all but the web page)", len(labs) <= 1, names)
    check(f"{tag}: Review page is a list", prefs.form.tab_3.property("kcAdopted")
          or (isinstance(prefs.form.tab_3, QScrollArea) and prefs.form.tab_3.widget().property("kcAdopted"))
          or any(v for k, v in names.items() if k.startswith("Review")))

    # the Review page's spin box and stepper
    nav.open_title("Review")
    env.settle()
    spin = prefs.form.dayOffset
    holder = spin.parentWidget()
    buttons = getattr(holder, "kc_buttons", None)
    check(f"{tag}: spin box has the stepper", buttons is not None and spin.buttonSymbols() == QSpinBox.ButtonSymbols.NoButtons)
    start = spin.value()
    buttons.plus.click()
    check(f"{tag}: + steps Anki's spin box", spin.value() == start + 1, (start, spin.value()))
    spin.setValue(spin.minimum())
    env.settle()
    check(f"{tag}: − greys out at the minimum", not buttons.minus.isEnabled() and buttons.plus.isEnabled())
    switch_rows = [c for c in prefs.form.tab_3.findChildren(QCheckBox) if c.isVisible()]
    check(f"{tag}: Review's switches at the right edge", all(c.text() == "" for c in switch_rows) and switch_rows)
    img = env.shot(prefs, f"{tag}-t39-review", out)
    nav.back()
    env.settle()

    # Appearance: a combo opens the kit's menu; a choice sets it
    nav.open_title("Appearance")
    env.settle()
    combo = prefs.form.video_driver if hasattr(prefs.form, "video_driver") else prefs.findChildren(QComboBox)[0]
    combos = [c for c in prefs.form.appearanceTab.findChildren(QComboBox) if c.isVisible() and c.count() > 1]
    combo = combos[-1]
    click(combo)
    menu = open_menu()
    check(f"{tag}: a combo opens the kit's menu", menu is not None and menu.property("kcChecks") is True)
    if menu is not None:
        acts = [a for a in menu.actions() if not a.isSeparator()]
        ticked = [a.text() for a in acts if a.isChecked()]
        check(f"{tag}: current choice ticked", ticked == [combo.currentText()], (ticked, combo.currentText()))
        other = [a for a in acts if not a.isChecked()][0]
        want = other.text()
        other.trigger()
        close_menus()
        env.settle()
        check(f"{tag}: choosing sets Anki's combo", combo.currentText() == want, (combo.currentText(), want))
    nav.back()
    env.settle()

    # Phone: a choice row's menu saves the setting; Back after a choice list
    phone = prefs.kioku_phone
    nav.open_title("Phone")
    env.settle()
    phone.go("Taps on the Card")  # (-135: the swipes have too many choices for a menu now)
    env.settle()
    rows = [r for r in tabs.currentWidget().findChildren(controls.PickerRow) if r.isVisible()]
    row = [r for r in rows if r.title == "Tap"][0]
    row.click()
    menu = open_menu()
    check(f"{tag}: Tap opens a menu", menu is not None)
    acts = [a for a in menu.actions() if not a.isSeparator()]
    target = [a for a in acts if not a.isChecked()][0]
    target_text = target.text()
    menu_texts = [a.text() for a in acts]
    target.trigger()
    close_menus()
    env.settle()
    from PyQt6.QtTest import QTest
    QTest.qWait(60)  # (-49: a row's work runs once the menu has gone)
    from kioku.custom.config import settings

    key = [k for k, v in row.options.items() if v == target_text.replace("&&", "&")][0]
    check(f"{tag}: the choice is saved", settings().get("tap_question") == key, (settings().get("tap_question"), key))
    gestures = tabs.currentWidget()
    # a long list still opens a page; Back from it, then Back again, lands right
    long_row = controls.PickerRow("Long", {str(i): f"Choice {i}" for i in range(20)}, "1",
                               lambda r: phone.open_choices(r, lambda v: None), lambda v: None)
    check(f"{tag}: 20 choices open a page", not long_row.menu_mode)
    phone.open_choices(long_row, lambda v: None)
    env.settle()
    nav.back()
    env.settle()
    check(f"{tag}: Back from a choice list returns to its page", tabs.currentWidget() is gestures)
    phone.open_choices(long_row, lambda v: None)  # a second list replaces the first (removes a tab)
    env.settle()
    nav.back()
    env.settle()
    nav.back()
    env.settle()
    check(f"{tag}: and Back again to Phone", tabs.tabText(tabs.currentIndex()) == "Phone",
          tabs.tabText(tabs.currentIndex()))
    prefs.close()
    env.settle()

    # a window with Kioku's bar: glass back, no rule; the setting off: Kioku's own
    win = QDialog(env.mw)
    win.setWindowTitle("Card Info")
    QVBoxLayout(win).addWidget(QLabel("(info)"))
    win.show()
    env.settle()
    bar = win.findChild(kw.TitleBar, kw.BAR_PROPERTY)
    img = env.shot(win, f"{tag}-t39-window", out)
    rule = [l for l in ui39.lines(img, QRect(0, 60, ui39.W, 70)) if l[0] == "h" and l[3] > 150]
    check(f"{tag}: window bar has no rule", not rule, rule)
    check(f"{tag}: window back is the chevron", navbar._back_button(bar).property("kcChevronBack"))
    from kioku import custom

    custom.config.save({"navbar": False})
    navbar.apply_setting()
    env.settle()
    check(f"{tag}: off: Kioku's height and text back", kw.BAR_HEIGHT == 44 and
          navbar._back_button(bar).text().startswith("‹"))
    custom.config.save({"navbar": True})
    navbar.apply_setting()
    env.settle()
    check(f"{tag}: on again", kw.BAR_HEIGHT == 52 and navbar._back_button(bar).property("kcChevronBack"))
    win.close()
    env.settle()

failed = [n for n, ok in results if not ok]
print(f"{len(results) - len(failed)} of {len(results)} checks")
assert not failed, failed
print("t39: ok")
