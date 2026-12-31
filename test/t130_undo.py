"""-130: the controller's Undo on any screen, for a setting too (settings/undo.py, input/padundo.py), and its button outside a
review (padbindings.undo_everywhere).

Settings is the web page with real taps, Anki's side its real collection. Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import copy
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import (  # noqa: E402
    DeckId, Theme, actions, ankis, app, aqt, b, check, col, deck, done, ended, front, gamepad, gui_hooks, later, mw, press, rt_rwkv, said,
    target, theme_manager, undo, web94,
)

from aqt.qt import QApplication, QDialog, QLineEdit, QMenu, QMessageBox, QTextEdit, QVBoxLayout  # noqa: E402

from kioku.custom.bars import darkmode  # noqa: E402
from kioku.custom.config import DEFAULTS, save, settings  # noqa: E402
from kioku.custom.decks import covers  # noqa: E402
from kioku.custom.input import padbindings, padundo  # noqa: E402
from kioku.custom.review import awake, cardtext, reviewmenu  # noqa: E402

# --- on the main screen --------------------------------------------------------------------------------------------------
check("nothing done yet: said so", press() == (["Nothing to undo"], []), said, ankis)
reviewmenu._flip("undo_toast")
check("a setting changed in ☰, taken back by the controller, and named", settings()["undo_toast"] is False
      and press() == (["Undo and Edit After Answering undone"], []) and settings()["undo_toast"] is True, said)
check("... once", press() == (["Nothing to undo"], []), said)

a = deck("A")
reviewmenu._flip("undo_toast")
two = deck("B")
later()
reviewmenu._flip("swipe_grade")
was = settings()["swipe_grade"]
got = [press() for _ in range(5)]
check("Anki's changes and the settings', newest first", got == [
    (["Swipe to Grade undone"], []), ([], ["Add Deck"]), (["Undo and Edit After Answering undone"], []), ([], ["Add Deck"]), (["Nothing to undo"], [])], got)
check("... each as it was", settings()["swipe_grade"] is not was and settings()["undo_toast"] is True
      and not {"A", "B"} & {d.name for d in col.decks.all_names_and_ids()})

a = deck("A::C")
ended(col.decks.reparent([a], DeckId(0)))
cardtext.bigger()
ended(col.decks.set_collapsed(a, not col.decks.get(a)["collapsed"], 0), mw)  # (a deck folded: Anki's Undo doesn't know it)
ended(col.set_config("x", 5))
check("what Anki's Undo doesn't know doesn't come between", press() == (["Text Size undone"], []) and settings()["card_zoom"] == 90, said, ankis)
check("a deck moved out to the main list goes back", press()[1] == ["Rename Deck"] and col.decks.name(a) == "A::C", ankis, col.decks.name(a))
cardtext.bigger()
ended(col.decks.rename(col.decks.get(a), "A::D"))
ended(col.decks.rename(col.decks.get(a), "A::E"))
check("the same thing done twice in Anki: both come first", [press()[1], press()[1], press()[0]] == [["Rename Deck"]] * 2 + [["Text Size undone"]])

for _ in range(3):
    cardtext.bigger()
check("tapped three times: one change", press()[0] == ["Text Size undone"] and settings()["card_zoom"] == 90, settings()["card_zoom"])
cardtext.bigger(), later(), cardtext.bigger()
check("... with a pause between: two", press() and settings()["card_zoom"] == 100 and press() and settings()["card_zoom"] == 90, settings()["card_zoom"])
cardtext.bigger(), later(), cardtext.smaller()
undo._s.order.pop(0)
save({"card_zoom": 90})
awake.toggle()
now = awake.wanted()
check("Keep Screen On", press()[0] == ["Keep Screen On undone"] and awake.wanted() is not now)

root = DeckId(a)
covers._options_menu.__globals__["_wanted"]()
cover_was = settings()["covers"]
undo.change({"covers": {"1": "red"}}, "Cover Color")
check("a deck's cover color", press()[0] == ["Cover Color undone"] and settings()["covers"] == cover_was)

save({"drain_last": 3.2, "empty_bars": ["overview"]})
check("what the kit saves by itself isn't taken back", press()[0] != ["Setting undone"], said)
undo.forget()

# light and dark
mw.pm.set_theme(Theme.LIGHT)
save({"tone_level": 20, "tone_on": True})
darkmode.set_dark(True)
darkmode.finish_pending()
check("(Dark Mode on)", theme_manager.night_mode and mw.pm.theme() == Theme.DARK)
got = press()
darkmode.finish_pending()
check("Dark Mode taken back: light, with the shade from before", got[0] == ["Dark Mode undone"] and not theme_manager.night_mode
      and mw.pm.theme() == Theme.LIGHT and settings()["tone_level"] == 20 and settings()["light_before"] is None, got, settings()["tone_level"])

# a sync empties Anki's list: what was on it doesn't hide the settings before it
undo.forget()
cardtext.bigger()
deck("S")
col.conf["emptied"] = 1  # (as the old way of saving does it too, without a word)
check("after a sync: the setting, not Anki's empty list", press() == (["Text Size undone"], []), said, ankis)

# --- in a review ------------------------------------------------------------------------------------------------------------
mw.state = "review"
undo.forget()
col.undo_status().undo or deck("R1")
deck("R2")
check("in a review with no setting changed: Anki's Undo as Kioku has it", press() == ([], ["Add Deck"]), said, ankis)
reviewmenu._flip("undo_toast")
check("... a switch just flipped in the review's menu goes first", press()[0] == ["Undo and Edit After Answering undone"], said)
mw.state = "deckBrowser"
undo.forget()
save({"enabled": False})
runs = []
plain_main, gamepad.Actions._in_main = gamepad.Actions._in_main, lambda self, action: runs.append(action)
press()
check("All Changes off: Kioku's own", runs == ["undo"], runs)
save({"enabled": True})
actions.run("sync")
check("the other buttons are left alone", runs == ["undo", "sync"], runs)
gamepad.Actions._in_main = plain_main

# --- windows: what is typed first ---------------------------------------------------------------------------------------------
d = QDialog()
box, line, text = QVBoxLayout(d), QLineEdit(), QTextEdit()
box.addWidget(line), box.addWidget(text)
d.show()
front[0] = d
reviewmenu._flip("undo_toast")
in_use = QApplication.focusWidget
for field, read in ((line, line.text), (text, text.toPlainText)):
    field.setFocus()
    app.processEvents()
    QApplication.focusWidget = staticmethod(lambda f=field: f)
    field.insert("typed") if field is line else field.insertPlainText("typed")
    check(f"{type(field).__name__}: what was typed goes first", press() == ([], []) and read() == "" and settings()["undo_toast"] is False, read(), said)
check("... then the setting", press()[0] == ["Undo and Edit After Answering undone"] and said[0][1] is d, said)
reviewmenu._flip("undo_toast")
menu = QMenu(d)
menu.addAction("One")
menu.popup(d.pos())
app.processEvents()
check("an open menu closes first", QApplication.activePopupWidget() is menu and press()[0] == ["Undo and Edit After Answering undone"] and not menu.isVisible(), said)
reviewmenu._flip("undo_toast")
front[0] = QMessageBox(d)
check("a question on the screen: nothing", press() == ([], []) and settings()["undo_toast"] is False, said)
front[0] = d
press()
d.undo = lambda: runs.append("browse")
deck("W")
press()
check("Browse: its own Undo", runs[-1] == "browse", runs)
QApplication.focusWidget = in_use
d.close()
front[0] = mw
undo.forget()

page = web94.browser().new_page()
page.set_content("<div id=host></div><script>const r = host.attachShadow({mode: 'open'}); r.innerHTML = '<div contenteditable id=f></div>';</script>")
check("a page with no field in use: on to the newest change", page.evaluate(padundo.FIELD) == "")
page.evaluate("host.shadowRoot.getElementById('f').focus()")
check("... a note's empty field too", page.evaluate(padundo.FIELD) == "")
page.keyboard.type("abc")
check("... typed in it: that goes", page.evaluate(padundo.FIELD) == "typed" and page.evaluate("host.shadowRoot.getElementById('f').textContent") == "")
page.close()

# --- Settings, open ----------------------------------------------------------------------------------------------------------
told = []
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: told.append(set(changed or ())))
store = dict(rt_rwkv.config.DEFAULTS)
rt_rwkv.config.get = lambda: dict(store)
rt_rwkv.config.save = lambda conf: store.update(conf)
prefs = b.open()
nav = prefs.kioku_nav
front[0] = prefs


def on_page(name):
    return b.row(name).locator(".sw.on").count() == 1


def pressed():
    out = press()
    b.settle()
    return out


b.tap("Appearance")
check("(its switch is on)", on_page("Dark Opening Screen"))
b.tap("Dark Opening Screen")
check("a switch on the page, tapped", not on_page("Dark Opening Screen") and settings()["opening_dark"] is False)
check("... Undo turns it on again there, by the row's name", pressed() == (["Dark Opening Screen undone"], [])
      and on_page("Dark Opening Screen") and settings()["opening_dark"] is True and said[0][1] is prefs, said)
b.row("Style").locator("select").select_option(label="Classic")
b.settle()
size = settings()["looks"]
check("(the other bar style)", settings()["bar_style"] == "classic")
got = pressed()
check("the bar style, with the look that goes with it", got[0] == ["Bars › Style undone"] and settings()["bar_style"] == "capsule"
      and b.row("Style").locator(".pick > span").inner_text() == "Capsule", got, settings()["bar_style"])
b.back()

b.tap("Cards and Review")
cutoff, before = b.row("Learn Ahead Limit"), prefs.form.lrnCutoff.value()
cutoff.locator(".step i").last.tap()
b.settle()
check("(one of Anki's own rows)", prefs.form.lrnCutoff.value() == before + 1, prefs.form.lrnCutoff.value())
got = pressed()
check("... back in its own control, and on the page", got[0] == ["Learn Ahead Limit undone"] and prefs.form.lrnCutoff.value() == before
      and str(before) in cutoff.locator("input").input_value(), got, cutoff.locator("input").input_value())
cutoff.locator(".step i").last.tap()
b.settle()
b.back()

b.tap("Remaining Time")
pages = nav.remaining_time.pages
b.tap("Progress Line")
line_was = bool(rt_rwkv.config.DEFAULTS["bar_progress"])
check("(a row of Remaining Time's)", pages.conf["bar_progress"] is not line_was)
got = pressed()
check("... Undo: saved, told, and on the page", got[0] == ["Progress Line undone"] and bool(store["bar_progress"]) is line_was
      and on_page("Progress Line") is line_was and "bar_progress" in told[-1], got, store["bar_progress"], told)
look = settings()["rt_look"]
other = next(k for k in ("panel", "clear", "bars") if k != look)
pages._own("rt_look", other)
check("... its background, which is the kit's", undo.newest() is not None and settings()["rt_look"] == other)
pressed()
check("...... with the add-on's part of it", settings()["rt_look"] == look and store["column_background"] == rt_rwkv.config.DEFAULTS["column_background"])
b.back()

# reset, and closed
aqt.utils.askUser = lambda *a, **k: True
save({"accent": "rose", "card_zoom": 130})
kept = settings()
phone = nav.phone
phone.page_for("General")
phone.reset_all()
check("(everything reset)", settings()["card_zoom"] == DEFAULTS["card_zoom"])
got = pressed()
check("Reset taken back: every setting as it was", got[0] == ["Reset undone"] and {k: settings()[k] for k in DEFAULTS} == {k: kept[k] for k in DEFAULTS},
      got, {k for k in DEFAULTS if settings()[k] != kept[k]})
b.tap("Appearance")
b.tap("Dark Opening Screen")
prefs.hide()
front[0] = mw
check("Settings closed: its last change goes back from the main screen", press()[0] == ["Dark Opening Screen undone"] and settings()["opening_dark"] is True, said)
check("... Anki's own rows are Anki's from then on (its Undo has them)", press()[0] == [] and prefs.form.lrnCutoff.value() == before + 1, said)
check("nothing failed", not b.host.web.errors, b.host.web.errors)

# --- the button ----------------------------------------------------------------------------------------------------------------
gamepad._target_window = target
REVIEW, OTHER, BOTH = gamepad.REVIEW, gamepad.OTHER, gamepad.BOTH
meta = mw.pm.meta
stock = copy.deepcopy(gamepad.DEFAULTS)
stock[OTHER] = {"select": ["B"], "back": ["A", "View"], "sync": ["Y"], "up": ["Up"], "down": ["Down"], "left": ["Left"],
                "right": ["Right"], "previous": ["L1"], "next": ["R1"]}


def start(change=lambda bindings: None, saved=True, again=False):
    if not again:
        meta.pop(padbindings.UNDO_KEY, None)
        meta.pop(gamepad.META_KEY, None)
        gamepad.DEFAULTS.clear()
        gamepad.DEFAULTS.update(copy.deepcopy(stock))
        if saved:
            mine = copy.deepcopy(stock)
            change(mine)
            meta[gamepad.META_KEY] = {"version": gamepad.VERSION, "enabled": True, **mine}
    padbindings.undo_everywhere()
    s = gamepad.load_settings(meta)
    return {name: s.action_for(OTHER, name, BOTH) for name in gamepad.BUTTON_NAMES if s.action_for(OTHER, name, BOTH)}, s


for name, saved in (("a fresh install", False), ("buttons saved before", True)):
    does, s = start(saved=saved)
    check(f"{name}: L1 undoes on every screen, L2 is Previous Item", does["L1"] == "undo" and does["L2"] == "previous" and does["R1"] == "next"
          and s.action_for(REVIEW, "L1", gamepad.QUESTION) == "undo" and does["B"] == "select" and does["Y"] == "sync", does)
check("Restore Defaults has it too", gamepad.Settings.from_dict({}).bindings[OTHER]["undo"] == ["L1"]
      and gamepad.Settings.from_dict({}).bindings[OTHER]["previous"] == ["L2"])
s.remove(OTHER, "undo", "L1")
s.add(OTHER, "previous", "L1")
gamepad.save_settings(mw.pm, s)
check("changed back in Controls…: that stays", start(again=True)[0]["L1"] == "previous")


def case(name, change, right):
    does, _s = start(change)
    check(name, right(does), does)


case("Undo has a button there already: nothing changes", lambda m: m[OTHER].update(undo=["R3"]), lambda d: d["L1"] == "previous" and d["R3"] == "undo")
case("Undo on X while studying: X, as it is free", lambda m: m[REVIEW].update(undo=["X"], hard=["L1@answer"]), lambda d: d["X"] == "undo" and d["L1"] == "previous")
case("on Y, which syncs there: the first free one", lambda m: m[REVIEW].update(undo=["Y"], easy=["L1@answer"]), lambda d: d["Y"] == "sync" and d["X"] == "undo")
case("the user's own job on L1: it stays", lambda m: m[OTHER].update({"previous": [], "add": ["L1"]}), lambda d: d["L1"] == "add" and d["X"] == "undo")
case("L2 taken: Previous Item keeps L1", lambda m: m[OTHER].update({"study": ["L2"]}), lambda d: d["L1"] == "previous" and d["L2"] == "study" and d["X"] == "undo")
case("Previous Item on two buttons: it keeps the other", lambda m: m[OTHER].update({"previous": ["L1", "L3"]}), lambda d: d["L1"] == "undo" and d["L3"] == "previous" and "L2" not in d)
case("no button free: nothing changes", lambda m: m[OTHER].update({"add": ["X", "L2", "R2", "L3", "R3", "Menu", "L1"], "previous": []}), lambda d: "undo" not in d.values())

web94.stop()
done()
