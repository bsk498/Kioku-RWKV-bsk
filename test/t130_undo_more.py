"""-130: the controller's Undo where two orders meet (settings/undo.py): what Anki makes one step of or none, what is kept in the
profile (ankivalues.py), light and dark with the shade between them, presses in quick succession, Settings made anew.
"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import (  # noqa: E402
    Saving, Theme, actions, ankis, app, aqt, b, check, col, deck, done, ended, front, gamepad, gui_hooks, later, mw, press, rt_rwkv, said, theme_manager, undo,
    web94,
)

from aqt.qt import QApplication, QMenu  # noqa: E402

from kioku.custom.bars import darkmode, tone  # noqa: E402
from kioku.custom.config import save, settings  # noqa: E402
from kioku.custom.review import cardtext  # noqa: E402
from kioku.custom.settings import ankivalues, prefskeep  # noqa: E402
from kioku.custom.settings.apply import apply_change  # noqa: E402


def order():
    return ["Anki" if isinstance(one, undo.Step) else one.name for one in undo._s.order]


# --- light, dark and the shade between them --------------------------------------------------------------------------------------------
def look():
    darkmode.finish_pending()
    return int(mw.pm.theme().value), theme_manager.night_mode, settings()["tone_level"]


def slid(to):
    with undo.called("Light to Dark"):
        undo.remember(["tone_level"])
    save({"tone_level": to})
    tone.apply()
    return look()


gui_hooks.theme_did_change.append(tone._theme_changed) if tone._theme_changed not in gui_hooks.theme_did_change._hooks else None
save({"tone_on": True, "tone_sun": False, "tone_level": 0, "light_before": None})
phone_dark = [False]
set_theme, mw.set_theme = mw.set_theme, lambda theme: (  # (Follow System too)
    mw.pm.set_theme(theme), setattr(theme_manager, "night_mode", theme == Theme.DARK or (theme == Theme.FOLLOW_SYSTEM and phone_dark[0])),
    gui_hooks.theme_did_change())
for start, to, theme in ((0, 80, Theme.LIGHT), (100, 20, Theme.DARK), (-1, 80, Theme.LIGHT), (-1, 20, Theme.DARK), (-1, 80, Theme.FOLLOW_SYSTEM),
                         (-1, 20, Theme.FOLLOW_SYSTEM), (100, 20, Theme.FOLLOW_SYSTEM)):
    phone_dark[0] = to < 50
    save({"light_before": None, "tone_level": start})
    mw.set_theme(theme)
    save({"tone_level": start})
    undo.forget()
    before = look()
    moved = slid(to)
    check(f"the slider from {start} to {to}, the theme {theme.name}: turned, one change", moved[1] is not before[1] and moved[2] == to and order() == ["Light to Dark"],
          moved, order())
    got = press()[0]
    check("... Undo: the shade and the theme as they were", got == ["Light to Dark undone"] and look() == before, got, look(), before)
    check("... and that was all", press()[0] == ["Nothing to undo"] and look() == before, said, look())
mw.set_theme(Theme.LIGHT)
save({"light_before": None, "tone_level": -1})
undo.forget()
sun, tone.sun_level = tone.sun_level, lambda *_a: 100
tone._s.update(sun=(None, -1), held=0.0)
before = look()
undo.remember(["tone_sun"], "Follow Sunrise and Sunset")
save({"tone_sun": True})
tone.apply()
check("the sun followed from the evening on: dark, one change", look()[1] and order() == ["Follow Sunrise and Sunset"], look(), order())
got = press()[0]
check("... Undo: light again", got == ["Follow Sunrise and Sunset undone"] and look() == before and not settings()["tone_sun"], got, look())
save({"tone_sun": True})
tone.apply()
look()
undo.remember(["tone_sun", "tone_level"], "Light to Dark")
save({"tone_sun": False, "tone_level": 20})
tone.apply()
check("(a shade by hand in the evening)", not look()[1])
tone.sun_level = lambda *_a: 0
tone._s["sun"] = (None, -1)
press()
check("... taken back the next morning: the sun's shade, which is light by then", not look()[1] and settings()["tone_sun"], look())
tone.sun_level = sun
save({"tone_sun": False, "tone_level": 0, "light_before": None})
undo.forget()
deck("Studied")
mw.set_theme(Theme.LIGHT)
save({"tone_level": 0})
tone._turn(True)
check("the sun's own turn isn't a change by hand", look()[1] and order() == ["Anki"] and press() == ([], ["Add Deck"]) and look()[1], order(), said, ankis)
mw.set_theme(Theme.LIGHT)
save({"tone_on": False, "tone_level": 0})

# --- what Anki makes one step of ----------------------------------------------------------------------------------------------------------
undo.forget()


def new_note(text):
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"] = text
    ended(col.add_note(note, 1))
    return note


one, two = new_note("one"), new_note("two")
editor = types.SimpleNamespace(note=one)


def typed(note, text):
    note["Back"] = text
    ended(col.update_note(note), types.SimpleNamespace(note=note))


undo.forget()
cardtext.bigger()
size = settings()["card_zoom"]
for i in range(4):
    typed(one, f"typed {i}")
check("a note typed in with pauses: one step", order() == ["Text Size", "Anki"], order())
got = [press() for _ in range(2)]
check("... one press for it, the next for the setting before it", got == [([], ["Update Note"]), (["Text Size undone"], [])], got)
typed(one, "a"), typed(two, "b"), typed(one, "c"), typed(one, "d")
check("two notes in turn: as many steps as Anki has", order() == ["Anki"] * 3, order())
got = [press()[1] for _ in range(3)]
check("...... so many presses", got == [["Update Note"]] * 3 and col.undo_status().undo == "Add Note", got)
undo.forget()
typed(one, "x"), cardtext.bigger(), typed(one, "y")
check("typed on after a setting: the note is the newest again", order() == ["Text Size", "Anki"] and press()[1] == ["Update Note"]
      and press()[0] == ["Text Size undone"], order())
undo.forget()

tag = new_note("tagged")
tag.tags = ["leech::x"]
ended(col.update_note(tag))
undo.forget()
ended(col.set_user_flag_for_cards(1, [tag.cards()[0].id]))
cardtext.bigger()
ended(col.tags.set_collapsed("leech", False), object())
ended(col.decks.set_collapsed(1, True, 0), object())
check("a tag or a deck folded: no step", order() == ["Anki", "Text Size"] and press()[0] == ["Text Size undone"], order())
undo.forget()

# --- presses in quick succession --------------------------------------------------------------------------------------------------------------
waiting, now_undone = [], mw.undo
mw.undo = lambda: waiting.append(now_undone)  # (in the background, as Anki's is)
deck("Older"), cardtext.bigger(), deck("Newer")
size = settings()["card_zoom"]
press(), press()
check("two presses before Anki's Undo has ended: its step, then the setting", len(waiting) == 1 and settings()["card_zoom"] == size - 10
      and said and said[0][0] == "Text Size undone", len(waiting), settings()["card_zoom"], said)
waiting.pop()()
check("... the older step is still there", order() == ["Anki"], order())
press()
check("... a third press: that one", len(waiting) == 1 and order() == [], len(waiting), order())
press()
check("... a fourth, with nothing left but what is being taken back: nothing", len(waiting) == 1 and said == [], len(waiting), said)
waiting.pop()()
undo.forget()
cardtext.bigger()
mw.state = "review"
col.undo_status()
gui_hooks.reviewer_will_answer_card((True, 3), None, None)
size = settings()["card_zoom"]
press()
check("a card answered, not saved yet: Undo is for that card", len(waiting) == 1 and settings()["card_zoom"] == size, len(waiting))
deck("(the answer)")
waiting.pop()()
check("... its step comes and goes", order() == ["Text Size"] and press()[0] == ["Text Size undone"], order())
gui_hooks.reviewer_will_answer_card((False, 3), None, None)
cardtext.bigger()
check("an answer that was stopped isn't waited for", press()[0] == ["Text Size undone"], said)
mw.state, mw.undo = "deckBrowser", now_undone
undo.forget()

menu, sub = QMenu(), QMenu()
menu.addAction("One")
sub.addAction("Two")
cardtext.bigger()
menu.popup(menu.pos()), sub.popup(sub.pos())
app.processEvents()
check("a menu and the list opened from it: both close", QApplication.activePopupWidget() is sub and press()[0] == ["Text Size undone"]
      and not menu.isVisible() and not sub.isVisible(), said)

told = []
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: told.append(set(changed or ())))
store = dict(rt_rwkv.config.DEFAULTS)
rt_rwkv.config.get = lambda: dict(store)
rt_rwkv.config.save = lambda conf: store.update(conf)

# --- Anki's rows in Settings --------------------------------------------------------------------------------------------------------------------
background_was = getattr(sys.modules["kioku"], "background", None)
sys.modules["kioku"].background = types.SimpleNamespace(refresh=lambda *_a: None)


# (the stand-in's Preferences is Anki's form with the kit's pages; how it reads and saves the collection is Anki's own)
Anki = aqt.preferences.Preferences


def opened():
    prefs = b.open()
    front[0] = prefs
    return prefs


def closed(prefs):
    prefs.update_collection(lambda: (prefs.update_profile(), prefs.update_global(), mw.pm.save()))
    prefs.hide()
    prefs.finished.emit(0)
    front[0] = mw
    b.pump()


def seconds():
    return col.get_preferences().scheduling.learn_ahead_secs


col.set_preferences(col.get_preferences())
undo.forget()
deck("Older thing of Anki's")
prefs = opened()
b.tap("Appearance")
motion = bool(mw.pm.reduce_motion())
b.tap("Reduce Motion")
b.settle()
check("(Reduce Motion, which the profile keeps)", bool(mw.pm.reduce_motion()) is not motion)
closed(prefs)
got = press()
check("... taken back with Settings closed, nothing older in its place", got == (["Reduce Motion undone"], []) and bool(mw.pm.reduce_motion()) is motion,
      got, mw.pm.reduce_motion())
check("... the next press goes on to that", press() == ([], ["Add Deck"]), said, ankis)

undo.forget()
prefs = opened()
b.tap("Sync and Backups")
auto = bool(mw.pm.auto_syncing_enabled())
b.tap("Sync on Open and Close")
b.settle()
closed(prefs)
check("(Sync on Open and Close, stored as Settings closes)", bool(mw.pm.auto_syncing_enabled()) is not auto)
check("... taken back", press()[0] == ["Sync on Open and Close undone"] and bool(mw.pm.auto_syncing_enabled()) is auto, said)

undo.forget()
before = seconds()
prefs = opened()
b.tap("Cards and Review")
b.row("Learn Ahead Limit").locator(".step i").last.tap()
b.settle()
closed(prefs)
check("(Learn Ahead Limit: one step of Anki's when Settings closes)", seconds() == before + 60 and order() == ["Learn Ahead Limit", "Anki"], seconds(), order())
prefs = opened()
b.tap("Cards and Review")
field = b.row("Learn Ahead Limit").locator("input")
later()
got = press()
b.settle()
check("... taken back with Settings open again: on its page too", got[1] == ["Preferences"] and seconds() == before
      and prefs.form.lrnCutoff.value() == before // 60 and field.input_value().startswith(str(before // 60)), got, seconds(), field.input_value())
prefs.form.dayOffset.setValue(prefs.form.dayOffset.value() + 1)
closed(prefs)
check("... and isn't saved again with another row", seconds() == before, seconds())
cardtext.bigger()
prefs = opened()
prefs.form.dayOffset.setValue(prefs.form.dayOffset.value() + 1)
closed(prefs)
check("Settings closed twice with a change: two steps", order()[-3:] == ["Anki", "Text Size", "Anki"], order())

# Anki's Theme, back on its row
undo.forget()
prefs = opened()
b.tap("Appearance")
prefs.form.theme.setCurrentIndex(int(mw.pm.theme().value))
prefs.form.theme.currentIndexChanged.connect(lambda i: mw.set_theme(Theme(i)))
b.row("Theme").locator("select").select_option(label="Dark")
b.settle()
check("(Theme: Dark)", mw.pm.theme() == Theme.DARK, mw.pm.theme())
got = press()
darkmode.finish_pending()
b.settle()
check("Undo of Theme: its row says so too", got[0][0].endswith("Theme undone") and mw.pm.theme() == Theme.LIGHT and prefs.form.theme.currentIndex() == 1
      and b.row("Theme").locator(".pick > span").inner_text() == "Light", got, prefs.form.theme.currentIndex())
b.row("Theme").locator("select").select_option(label="Dark")
b.settle()
check("... and Dark can be picked again", mw.pm.theme() == Theme.DARK)
mw.set_theme(Theme.LIGHT)
undo.forget()

# --- rows with a way back of their own --------------------------------------------------------------------------------------------------------
b.back()
b.tap("Answer Bar")
deck("Before the timebox")
undo.forget()
minutes = int(col.get_config("timeLim", 0)) // 60
b.row("Length").locator(".step i").last.tap()
b.settle()
check("Timebox: Anki's list for Undo isn't emptied", col.get_config("timeLim") == (minutes + 5) * 60 and col.undo_status().undo == "Add Deck", col.undo_status().undo)
got = press()
b.settle()
check("... Undo: stored, in Anki's own field, on its row", got[0] == ["Timebox Length undone"] and col.get_config("timeLim") == minutes * 60
      and prefs.form.timeLimit.value() == minutes, got, col.get_config("timeLim"), prefs.form.timeLimit.value())

nav = prefs.kioku_nav
b.back()
b.tap("Remaining Time")
pages = nav.remaining_time.pages
undo.forget()
fields = list(pages.conf["bar_fields"])
b.tap("Fields")
labels = [r for r in b.rows() if r][:3]
for label in labels:
    b.tap(label)
b.settle()
changed = list(pages.conf["bar_fields"])
got = [press()[0][0] for _ in labels]
check("three fields ticked quickly: one press for each, by name", len(set(got)) == 3 and pages.conf["bar_fields"] == fields and changed != fields,
      got, pages.conf["bar_fields"], fields)
pages.order.changed(list(reversed(fields))) if hasattr(pages.order, "changed") else pages._chose(list(reversed(fields)))
check("their order", press()[0] == ["Order of the Fields undone"] and pages.conf["bar_fields"] == fields, said)
b.back()
save({"rt_look": "panel"})
pages._set({"column_background": True})
pages.commit()
undo.forget()
for value in ("bars", "clear"):
    pages._own("rt_look", value)
press()
check("a background picked twice in a row: back to the first, whole", settings()["rt_look"] == "panel" and store["column_background"] is True,
      settings()["rt_look"], store["column_background"])

b.tap("Progress Line")
b.settle()
line = pages.conf["bar_progress"]
closed(prefs)
prefskeep.drop(now=True)
prefs = opened()
b.tap("Remaining Time")
check("(Settings made anew)", prefs.kioku_nav.remaining_time.pages is not pages and b.row("Progress Line").locator(".sw.on").count() == int(line))
got = press()
b.settle()
check("... Undo is seen on the page there is now", got[0] == ["Progress Line undone"] and store["bar_progress"] is not line
      and b.row("Progress Line").locator(".sw.on").count() == int(not line), got, store["bar_progress"])

# --- rows of Anki's in a Settings made anew --------------------------------------------------------------------------------------------------
def anew(prefs):
    closed(prefs)
    prefskeep.drop(now=True)  # (a sync, a setting changed elsewhere)
    return opened()


undo.forget()
b.back()
b.tap("Sync and Backups")
auto = bool(mw.pm.auto_syncing_enabled())
b.tap("Sync on Open and Close")
b.settle()
prefs = anew(prefs)
b.tap("Sync and Backups")
got = press()
b.settle()
check("Sync on Open and Close, undone in a Settings made anew: its switch goes back", got[0] == ["Sync on Open and Close undone"]
      and prefs.form.syncOnProgramOpen.isChecked() is auto and b.row("Sync on Open and Close").locator(".sw.on").count() == int(auto), got)
closed(prefs)
check("... and closing it stores that", bool(mw.pm.auto_syncing_enabled()) is auto and undo.newest() is None and order() == [], mw.pm.auto_syncing_enabled(), said)

deck("Before the length")
undo.forget(), undo.look_again()
prefs = opened()
b.tap("Answer Bar")
minutes = int(col.get_config("timeLim", 0)) // 60
b.row("Length").locator(".step i").last.tap()
b.settle()
closed(prefs)
check("Timebox: stored at once, so closing Settings is no step", order() == ["Timebox Length"] and not undo._s.begun, order())
check("... Undo right after it", press()[0] == ["Timebox Length undone"] and col.get_config("timeLim") == minutes * 60, said, ankis)
prefs = opened()
b.tap("Answer Bar")
b.row("Length").locator(".step i").last.tap()
b.settle()
prefs = anew(prefs)
b.tap("Answer Bar")
got = press()
b.settle()
check("... undone in a Settings made anew: its row, and Anki's field", got[0] == ["Timebox Length undone"] and prefs.form.timeLimit.value() == minutes
      and b.row("Length").locator("input").input_value().startswith(str(minutes) if minutes else "Off"), got, b.row("Length").locator("input").input_value())
prefs.form.dayOffset.setValue(prefs.form.dayOffset.value() + 1)
closed(prefs)
check("... it isn't stored again with another row", col.get_config("timeLim", 0) == minutes * 60)

# --- rows with text, and those of the app ------------------------------------------------------------------------------------------------------
undo.forget()
cardtext.bigger()
prefs = opened()
prefs.form.dayOffset.setValue(prefs.form.dayOffset.value() + 1)
closed(prefs)
check("(a step of Anki's from Settings)", order() == ["Text Size", "Anki"], order())
prefs = opened()
b.tap("Editing")


def typed_in(label, *texts):
    field = b.row(label).locator("input")
    for text in texts:
        field.fill(text)
        b.page.wait_for_timeout(300) if hasattr(b, "page") else b.settle()
        later()
    field.blur()
    b.settle()


typed_in("Default Search", "is", "is:due")
check("a search typed in with a pause: one change", order() == ["Text Size", "Anki", "Default Search"] and prefs.form.default_search_text.text() == "is:due", order())
prefs.form.lrnCutoff.setValue(prefs.form.lrnCutoff.value() + 1)  # (changed since, and not for Undo to know)
cutoff, offset = prefs.form.lrnCutoff.value(), prefs.form.dayOffset.value()
got = press()
b.settle()
check("... goes back first", got == (["Default Search undone"], []) and prefs.form.default_search_text.text() == "", got)
typed_in("Default Search", "is:new")
undo._s.order.pop()
got = press()
b.settle()
check("Anki's step undone under an open Settings: its row goes back, what was typed since stays", got == ([], ["Preferences"])
      and prefs.form.dayOffset.value() == offset - 1 and prefs.form.default_search_text.text() == "is:new" and prefs.form.lrnCutoff.value() == cutoff,
      got, prefs.form.dayOffset.value(), prefs.form.default_search_text.text(), prefs.form.lrnCutoff.value())
closed(prefs)
stored = col.get_preferences()
check("... and is saved", stored.editing.default_search_text == "is:new" and stored.scheduling.learn_ahead_secs == cutoff * 60
      and stored.scheduling.rollover == offset - 1, stored)

for page, label, read, change in (
    ("Appearance", "Check for Add-on Updates", mw.pm.check_for_addon_updates, lambda: b.tap("Check for Add-on Updates")),
    ("Sync and Backups", "Self-Hosted Server", mw.pm.custom_sync_url, lambda: typed_in("Self-Hosted Server", "http://127.0.0.1:1/")),
):
    undo.forget()
    cardtext.bigger()
    prefs = opened()
    b.tap(page)
    before = read()
    change()
    b.settle()
    closed(prefs)
    check(f"({label}: stored)", bool(read()) != bool(before) and order() == ["Text Size", label], read(), order())
    got = press()
    check("... taken back with Settings closed, not the setting before it", got[0] == [f"{label} undone"] and bool(read()) == bool(before), got, read())
    check("... which is the next", press()[0] == ["Text Size undone"], said)

undo.forget()
cardtext.bigger()
prefs = opened()
b.tap("Cards and Review") if "Again" not in b.rows() else None
keys = ankivalues._keys(prefs.form)
check("(Anki's answer keys: four fields)", len(keys) == 4, len(keys))
before = mw.pm.get_answer_key(3)
with undo.called("Good"):
    undo.act(keys[2], "text", "g")
prefs = anew(prefs)
check("an answer's key, undone in a Settings made anew", mw.pm.get_answer_key(3) == "g" and press()[0] == ["Good undone"]
      and (mw.pm.get_answer_key(3) or "") == (before or "") == ankivalues._keys(prefs.form)[2].text(), said, mw.pm.get_answer_key(3))
import anki.lang  # noqa: E402

infos = []
aqt.preferences.showInfo = lambda *a, **k: infos.append(a)
language = prefs.form.lang.currentIndex()
with undo.called("Language"):
    undo.act(prefs.form.lang, "pick", language + 1)
check("(Language)", anki.lang.langs[prefs.form.lang.currentIndex()][1] == mw.pm.meta["defaultLang"] and len(infos) == 1, infos)
got = press()
check("... undone: stored, on its row, and no second question", got[0] == ["Language undone"] and mw.pm.meta["defaultLang"] == anki.lang.langs[language][1]
      and prefs.form.lang.currentIndex() == language and len(infos) == 1, got, infos)
undo.act(prefs.form.fullSync, "set", True)
schema = col.schema_changed()
closed(prefs)
check("One-Way Sync Next Time, done as Settings closes: said, and nothing older in its place", press()[0][0].endswith("can't be undone any more")
      and order() == ["Text Size"], said, order())
prefskeep.drop(now=True)

# --- what Anki is still saving ----------------------------------------------------------------------------------------------------------------------
undo.forget()
deck("Oldest of these")
cardtext.bigger()
size = settings()["card_zoom"]
prefs = opened()
prefs.form.dayOffset.setValue(prefs.form.dayOffset.value() + 1)
offset = prefs.form.dayOffset.value()
Saving.waiting = []
now_undone, queue = mw.undo, []
mw.undo = lambda: queue.append(now_undone)
prefs.update_collection(lambda: None)
prefs.hide()
front[0] = mw
got = press()
check("Settings closed and not saved yet: Undo is for that", len(queue) == 1 and got == ([], []) and settings()["card_zoom"] == size, got)
got = press()
check("... a second press goes on to the setting before it", got[0] == ["Text Size undone"] and len(queue) == 1, got)
Saving.waiting.pop()()
queue.pop()()
check("... Anki takes back what was saved, and the order is right", ankis == ["Preferences"] and col.get_preferences().scheduling.rollover == offset - 1
      and order() == ["Anki"], ankis, order())
Saving.waiting = None
cardtext.bigger()
mw.state = "review"
gui_hooks.reviewer_will_answer_card((True, 3), None, None)
press()
got = press()
check("a card answered, not saved yet, two presses: that card, then the setting", len(queue) == 1 and got[0] == ["Text Size undone"], len(queue), got)
deck("(the answer)")
queue.pop()()
check("... the older step of Anki's is left alone", order() == ["Anki"] and ankis == ["Add Deck"], order(), ankis)
gui_hooks.reviewer_will_answer_card((True, 3), None, None)
undo._s.begun[0].at -= 10
check("an answer that never came: not waited for for ever", undo.newest() is None and order() == ["Anki"] and undo._s.begun == [], order())
for _ in range(100):
    gui_hooks.reviewer_will_answer_card((True, 3), None, None)
    ended(col.set_user_flag_for_cards(1 + _ % 2, [one.cards()[0].id]))
check("a long review keeps so many and no more", len(undo._s.order) == undo.MANY and undo._s.begun == [], len(undo._s.order))
mw.state, mw.undo = "deckBrowser", now_undone

# two decks opened in a row are two steps; one opened again, or a list folded, is none
undo.forget()
first, second = deck("First"), deck("Second")
undo.forget()
undo.change({"undo_toast": not settings()["undo_toast"]}, "Undo and Edit After Answering")
ended(col.set_user_flag_for_cards(3, [one.cards()[0].id]), object())
for which in (first, second, second, first):
    ended(col.decks.set_current(which), object())
ended(col.decks.set_collapsed(first, True, 0), object())
check("decks opened in a row: a step for each", order() == ["Undo and Edit After Answering"] + ["Anki"] * 4, order())
got = [press() for _ in range(5)]
check("... then the card, then the setting", [g[1] for g in got] == [["Select Deck"]] * 3 + [["Set Flag"], []] and got[4][0] == ["Undo and Edit After Answering undone"], got)

# --- what empties Anki's list without a word ------------------------------------------------------------------------------------------------------------
undo.forget()
deck("Gone with the list")
col.conf["emptied"] = 2
check("Anki's list emptied: said, and no Undo of Anki's begun", press() == (["Nothing to undo"], []) and undo._s.taken == [], said, ankis)
undo._s.taken = [undo.now() - 10]  # (an Undo that ended without a word)
deck("B"), cardtext.bigger(), deck("C")
mw.undo()
check("Anki's own Undo in its menu, after one that found nothing: its step leaves the order", order() == ["Anki", "Text Size"], order())
undo.forget()

# the phone asleep between two edits of a note: Anki goes by the clock on the wall
clock, gone = undo.now, [0.0]
undo.now = lambda: clock() + gone[0]
typed(one, "before")
gone[0] = 300
typed(one, "after")
check("a note edited before and after the phone slept: two steps, though Anki", order() == ["Anki", "Anki"] and undo.now.__name__ == "<lambda>", order())
undo.now = clock
from kioku.custom.core import clock as sleeping  # noqa: E402

check("... by a clock that goes on meanwhile", clock is sleeping.now)
undo.forget()

# --- the sun followed, and light or dark by hand ---------------------------------------------------------------------------------------------------------
sun = tone.sun_level


def shade():
    darkmode.finish_pending()
    return Theme(mw.pm.theme()), theme_manager.night_mode, settings()["tone_level"], tone.level()


def followed(level, stored, theme):
    """The sun's shade, what the slider had before, the theme that goes with the sun."""
    tone.sun_level = lambda *_a: level
    save({"tone_on": True, "tone_sun": False, "light_before": None})
    with tone.own_turn():
        mw.set_theme(theme)
    save({"tone_sun": True, "tone_level": stored})
    tone.hold(0.0)
    tone.apply()
    darkmode.finish_pending()
    undo.forget()


for level, stored in ((0, 80), (0, 0), (0, -1), (20, -1), (100, 0), (100, 100)):
    followed(level, stored, Theme.DARK if level >= 50 else Theme.LIGHT)
    before = shade()
    darkmode.set_dark(level < 50)
    turned = shade()
    got = press()[0]
    check(f"the sun at {level}, the slider last at {stored}: Dark Mode by hand, Undo: as before, and the sun leads again",
          turned[1] != before[1] and got == ["Dark Mode undone"] and shade() == before and shade() == before, before, turned, got, shade())
followed(0, -1, Theme.LIGHT)
start = shade()
darkmode.set_dark(True)
by_hand = shade()
later()
undo.remember(["tone_sun", "tone_level"], "Light to Dark")
save({"tone_sun": False, "tone_level": 60})
apply_change({"tone_sun", "tone_level"})
check("(the slider moved after that)", shade()[2:] == (60, 60), shade())
turns = []
set_first, darkmode.show_first = darkmode.show_first, lambda night: (turns.append(night), set_first(night))
got = press()[0]
check("... Undo: dark as by hand, the sun waiting, without turning light in between", got == ["Light to Dark undone"] and shade() == by_hand and False not in turns,
      got, shade(), by_hand, turns)
darkmode.show_first = set_first
got = press()[0]
check("...... and once more: as the sun had it", got == ["Dark Mode undone"] and shade() == start, got, shade(), start)
cardtext.bigger()
later()
darkmode.set_dark(True)
shade()
tone.sun_level = lambda *_a: 100
tone.hold(0.0)  # (the evening has come)
tone.apply()
got = press()[0]
check("Dark Mode by hand in the day, Undo at night: the sun has it dark by now, so the change before it", got == ["Text Size undone"] and shade()[1], got, shade())
followed(0, -1, Theme.LIGHT)
deck("Answered")
later()
mw.state, tone.sun_level = "review", lambda *_a: 100
tone._sun_step()  # (evening comes while a card is up)
before = shade()
check("(the sun's turn waits for the next card)", tone._s["waiting"] and not before[1], before)
darkmode.set_dark(True)
check("(dark by hand on that card)", shade()[1])
got = press()
check("... Undo: that card light again, the sun's turn still waiting, the last answer left alone", got == (["Dark Mode undone"], []) and shade() == before
      and tone._s["waiting"] and order() == ["Anki"], got, shade(), before, order())
gui_hooks.reviewer_did_show_question(None) if tone._question in gui_hooks.reviewer_did_show_question._hooks else tone._question()
check("... and it comes with the next card", shade()[1] and not tone._s["waiting"], shade())
mw.state = "deckBrowser"
followed(0, -1, Theme.LIGHT)
undo.remember(["tone_sun"], "Follow Sunrise and Sunset")
save({"tone_sun": False})
apply_change({"tone_sun"})
got = press()[0]
check("the sun no longer followed, Undo: followed at once", got == ["Follow Sunrise and Sunset undone"] and settings()["tone_sun"] and tone.held() == 0.0, got, tone.held())
tone.sun_level = sun
save({"tone_sun": False, "tone_level": -1, "light_before": None})
mw.set_theme(Theme.LIGHT)
save({"tone_level": -1})
undo.forget()
cardtext.bigger()
later()
for dark in (True, False):
    darkmode.set_dark(dark)
    darkmode.finish_pending()
    later()
size, got = settings()["card_zoom"], []
for _ in range(2):  # (before Qt's part of the first has come)
    said.clear()
    actions.run("undo")
    got += [m for m, _p in said]
check("dark, light again, Undo twice at once: both, and nothing older", got == ["Dark Mode undone"] * 2 and shade()[1] is False and settings()["card_zoom"] == size
      and order() == ["Text Size"], got, shade(), order())

# --- Kioku's sync server: a field that is stored as the finger leaves it, rows that are off while it starts again --------------------------------------
from concurrent.futures import Future  # noqa: E402

from kioku import syncserver  # noqa: E402

ran, jobs, waits = [], [], [False]


def job(task, on_done=None, args=None, uses_collection=True):
    def run():
        done = Future()
        done.set_result(task())
        if on_done:
            on_done(done)

    jobs.append(run) if waits[0] else run()


kept = mw.taskman, syncserver.start, syncserver.stop, syncserver.storage_used, syncserver.save_settings
mw.taskman = types.SimpleNamespace(run_in_background=job)
syncserver.start, syncserver.stop = lambda s: ran.append((s.port, s.username, s.password)), lambda: None
syncserver.storage_used, syncserver.save_settings = lambda: 0, lambda pm, s: pm.meta.__setitem__(syncserver.META_KEY, dict(vars(s)))
mw.pm.meta[syncserver.META_KEY] = {"enabled": True, "listen": "local", "port": 8080, "username": "kioku", "password": "first-password"}
undo.forget()
prefskeep.drop(now=True)
prefs = opened()
b.tap("General")
b.settle()
typed_in("Password", "second-password")
stored = mw.pm.meta[syncserver.META_KEY]
check("(the server's password typed)", stored["password"] == "second-password" == ran[-1][2] and len(order()) == 1, stored, ran, order())
got = press()[0]
b.settle()
stored = mw.pm.meta[syncserver.META_KEY]
check("... undone: on its row, stored, and the server has it", got[-1].endswith("Password undone") and stored["password"] == "first-password" == ran[-1][2]
      and b.row("Password").locator("input").input_value() == "first-password" and order() == [], got, stored, ran[-1:], order())
server, waits[0] = prefs.kioku_advanced.server, True
with undo.called("Port"):
    undo.act(server.port, "set", 9090)
check("(another port: its rows are off while the server starts again)", not server.port.isEnabled() and order() == ["Port"], order())
got = press()[0]
check("Undo meanwhile: said that it can't be, and kept", got == ["Port can't be undone just now"] and order() == ["Port"] and server.port.value() == 9090, got, order())
waits[0] = False
while jobs:
    jobs.pop(0)()
got = press()[0]
check("... then it is undone", got[-1] == "Port undone" and server.port.value() == 8080 == mw.pm.meta[syncserver.META_KEY]["port"] and order() == [], got, server.port.value())
cardtext.bigger()
with undo.called("Port"):
    undo.act(server.port, "set", 9091)
server.port.setEnabled(False)
press()
undo._s.order[-1].tried -= undo.OFF_S + 1
got = press()[0]
check("a row that stays off: said once more, and the way is free for the change before it", got == ["Port can't be undone any more"] and order() == ["Text Size"], got, order())
closed(prefs)
prefskeep.drop(now=True)
mw.taskman, syncserver.start, syncserver.stop, syncserver.storage_used, syncserver.save_settings = kept
del mw.pm.meta[syncserver.META_KEY]

# --- Anki at something for long ---------------------------------------------------------------------------------------------------------------------------
undo.forget()
cardtext.bigger()
clock, gone = undo.now, [0.0]
undo.now = lambda: clock() + gone[0]
gui_hooks.reviewer_will_answer_card((True, 3), None, None)
gui_hooks.backend_will_block()
gone[0] = 30
check("a card answered while a search keeps Anki busy: still to come", undo.newest() is None and undo.anki_can() and order() == ["Text Size", "Anki"], order())
gui_hooks.backend_did_block()
ended(col.set_user_flag_for_cards(4, [one.cards()[0].id]))
check("... and saved, in its place", order() == ["Text Size", "Anki"] and undo._s.begun == [], order())
ended(col.set_user_flag_for_cards(5, [one.cards()[0].id]))
queue, now_undone = [], mw.undo
mw.undo = lambda: queue.append(now_undone)
press()
gui_hooks.backend_will_block()
gone[0] = 60
gui_hooks.backend_did_block()
queue.pop()()
mw.undo = now_undone
check("Anki's Undo that took long: one step gone, not two", order() == ["Text Size", "Anki"] and undo._s.taken == [], order(), undo._s.taken)
gui_hooks.reviewer_will_answer_card((True, 3), None, None)
gone[0] = 90
check("... idle for as long: that answer isn't coming", undo.newest() is None and order() == ["Text Size", "Anki"], order())
undo.now = clock
undo.forget()

# --- an update of Anki's that has moved what Preferences is saved with -----------------------------------------------------------------------------------
hooks = (gui_hooks.undo_state_did_change, gui_hooks.state_did_undo, gui_hooks.operation_did_execute, gui_hooks.reviewer_will_answer_card)
had, moved = [list(hook._hooks) for hook in hooks], aqt.preferences.set_preferences
del aqt.preferences.set_preferences
try:
    undo.install()
    problem = ""
except AttributeError as e:
    problem = str(e)
check("that is told, and Undo still knows Anki's steps", "set_preferences" in problem and all(len(hook._hooks) == len(old) + 1 for hook, old in zip(hooks, had)), problem)
for hook, old in zip(hooks, had):
    hook._hooks[:] = old
aqt.preferences.set_preferences = moved

# a control that is gone, of a value that nobody else can put back
undo.forget()
deck("Oldest")


def gone():
    raise undo.Gone


undo.add("Local Server", lambda: None, gone, "x")
got = press()
check("what can't go back any more: said so, nothing older taken in its place", got == (["Local Server can't be undone any more"], []) and order() == ["Anki"], got, order())
check("nothing failed", not b.host.web.errors, b.host.web.errors)
web94.stop()
done()
