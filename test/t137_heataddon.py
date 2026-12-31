"""-137, what the heat map (heatmap.py) does with the add-on whose place it took (heataddon.py), and its page in Settings.

- The add-on's settings are taken over once, on the collection's first opening, and never again.
- It isn't loaded while the app's own is shown on either screen; every other add-on is. With both off, or All Changes, it is.
- Its row in Add-ons says that it can go.
- Settings › Appearance › Decks › Heat Map in Anki's real window, as the web page and by its widgets: each row, and the decks left out.

    KIOKU_APP=… KIOKU_REAL=… python3 t137_heataddon.py
"""

import json
import os
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main135  # noqa: E402
import ui39  # noqa: E402
import web94  # noqa: E402

import aqt  # noqa: E402
import aqt.addons  # noqa: E402
import aqt.studydeck  # noqa: E402
from aqt.qt import QLabel, QPushButton  # noqa: E402

from kioku.custom import config  # noqa: E402
from kioku.custom.bars import accent  # noqa: E402
from kioku.custom.decks import heataddon  # noqa: E402
from kioku.custom.settings import settingsearch, undo, webprefs  # noqa: E402

FAILS, N = [], [0]
NAME = heataddon.NAMES[0]
wait, app = main135.wait, main135.app


def check(name, ok, *more):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *([] if ok else [str(m)[:700] for m in more]), flush=True)
    if not ok:
        FAILS.append(name)


# --- its settings ----------------------------------------------------------------------------------------------------------
THEIRS = {"colors": "ice", "mode": "months", "limdate": 0, "limhist": 0, "limfcst": 0, "limcdel": False, "limresched": True, "limdecks": [7, 9]}
PROFILE = {"display": {"deckbrowser": True, "overview": False, "stats": True}, "statsvis": False, "hotkeys": {}}
check("the add-on's settings as the app's", heataddon.taken_over(THEIRS, PROFILE) ==
      {"heat_color": "blue", "heat_span": "half", "heat_left_out": [7, 9], "heat_list": True, "heat_deck": False, "heat_figures": False},
      heataddon.taken_over(THEIRS, PROFILE))
check("... its own as they come: nothing that it doesn't say", heataddon.taken_over({"colors": "lime", "mode": "year", "limdecks": []}, {}) == {"heat_color": "green", "heat_span": "year"})
check("... never there", heataddon.taken_over(None, None) == {} == heataddon.taken_over({}, {"display": None}))
check("... of a kind it never had", heataddon.taken_over({"colors": "plaid", "mode": 3}, PROFILE | {"display": {}}) == {"heat_figures": False})

check("... each of its colors is one of the app's", set(heataddon.COLOURS.values()) <= set(accent.COLOURS) and len(set(heataddon.COLOURS.values())) == 4, heataddon.COLOURS)

mw = main135.start({"one_list": True, "rt_placed": True, "browse_behind": False})
col = mw.col
check("a first start without it: the app's own, and it may come yet", config.on("heat_list") and config.on("heat_deck") and config.value("heat_from_addon") is False)
for name in ("Algebra", "Algebra::Rings", "Botany", "Chess"):
    did = col.decks.id(name)
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"] = name
    col.add_note(note, did)
IDS = {n.name: int(n.id) for n in col.decks.all_names_and_ids()}

col.set_config("heatmap", {**THEIRS, "limdecks": [IDS["Chess"]]})
mw.pm.profile["heatmap"] = PROFILE
config.save({"heat_span": "half"})
heataddon._take_over(col)
check("it comes with a sync after something was chosen here: that stays", config.value("heat_color") == "green" and config.value("heat_left_out") == [])
config.save({"heat_span": "year"})
heataddon._take_over(col)
got = {k: config.value(k) for k in ("heat_color", "heat_span", "heat_left_out", "heat_list", "heat_deck", "heat_figures", "heat_from_addon")}
check("on an update, or with the first sync: taken over", got == {"heat_color": "blue", "heat_span": "half", "heat_left_out": [IDS["Chess"]], "heat_list": True, "heat_deck": False, "heat_figures": False, "heat_from_addon": True}, got)
check("... which Undo knows nothing of", undo.newest() is None, undo.newest())
config.save({"heat_color": "pink"})
heataddon._take_over(col)
check("... and what is chosen after it stays", config.value("heat_color") == "pink")
config.save({**{k: config.DEFAULTS[k] for k in heataddon.KEYS}})
heataddon._take_over(col)
check("... all of it as at first: that too", config.value("heat_color") == "green" and config.value("heat_left_out") == [])
config.save({"heat_from_addon": False})
broken = types.SimpleNamespace(get_config=lambda _k: {"limdecks": ["x"]})
heataddon._take_over(broken)
check("settings that can't be read stop nothing", config.on("heat_list"))
config.save({**{k: config.DEFAULTS[k] for k in heataddon.KEYS}, "heat_from_addon": False})
aqt.gui_hooks.collection_did_load(col)
check("it is as a profile opens that they are taken over", (config.value("heat_color"), config.value("heat_from_addon")) == ("blue", True), config.value("heat_color"))
defaults = {k: config.DEFAULTS[k] for k in ("heat_color", "heat_span", "heat_left_out", "heat_list", "heat_deck", "heat_figures", "heat_due")}
config.save({**defaults, "heat_from_addon": True})

# --- it isn't loaded ----------------------------------------------------------------------------------------------------------
base = mw.pm.addonFolder()
for folder, name in ((NAME, "Review Heatmap"), ("review_heatmap", "Review Heatmap from a File"), ("12345", "Another"), ("67890", "One That Is Off")):
    os.makedirs(os.path.join(base, folder), exist_ok=True)
    with open(os.path.join(base, folder, "__init__.py"), "w") as f:
        f.write(f"import builtins\nbuiltins.LOADED.append({folder!r})\n")
    with open(os.path.join(base, folder, "meta.json"), "w") as f:
        json.dump({"name": name, "disabled": folder == "67890"}, f)
import builtins  # noqa: E402

manager = aqt.addons.AddonManager(mw)


def loaded():
    builtins.LOADED = []
    for name in (*heataddon.NAMES, "12345", "67890"):
        sys.modules.pop(name, None)
    manager.loadAddons()
    return sorted(builtins.LOADED)


check("the add-on isn't loaded, from AnkiWeb or from a file, the others are", loaded() == ["12345"], builtins.LOADED)
check("... Anki's own list of them has it still", NAME in [a.dir_name for a in manager.all_addon_meta()] and "all_addon_meta" not in vars(manager))
config.save({"heat_list": False})
check("... nor with the heat map on a deck's page alone", loaded() == ["12345"], builtins.LOADED)


def row_note():
    ui39_dialog = aqt.addons.AddonsDialog(manager)
    wait(0.15)
    texts = [w.text() for w in ui39_dialog.findChildren(QLabel) if w.isVisible()]
    ui39_dialog.reject()
    wait(0.05)
    return texts


SAYS = "Built into Kioku now. You can delete this."
kept, mw.addonManager = mw.addonManager, manager
texts = row_note()
check("its row in Add-ons says so", texts.count(SAYS) == 2 and texts[texts.index("Review Heatmap") + 1] == texts[texts.index("Review Heatmap from a File") + 1] == SAYS, texts)
config.save({"heat_deck": False})
check("with both switched off it is loaded", loaded() == ["12345", *heataddon.NAMES], builtins.LOADED)
check("... and its row says nothing", SAYS not in row_note())
config.save({"heat_deck": True, "heat_list": True, "enabled": False})
check("with All Changes off too", loaded() == ["12345", *heataddon.NAMES] and not heataddon.replaced(NAME), builtins.LOADED)
config.save({"enabled": True})


def fails():
    raise ValueError


manager.allAddons, plain = fails, manager.allAddons
try:
    manager.loadAddons()
    check("a list of add-ons that can't be read fails as Anki's does", False)
except ValueError:
    check("a list of add-ons that can't be read fails as Anki's does", "all_addon_meta" not in vars(manager))
manager.allAddons = plain
mw.addonManager = kept

# --- its page in Settings: the web page ----------------------------------------------------------------------------------------
web94.FakeWeb.motion = "reduce"
PICKED = []


class Picker:
    """Anki's deck chooser: the deck a tap would pick."""

    def __init__(self, _mw, callback=None, **kwargs):
        PICKED.append(kwargs)
        self.name = NEXT[0]
        callback(self)


NEXT = [None]
aqt.studydeck.StudyDeck = Picker


def close():
    prefs = aqt.dialogs._dialogs["Preferences"][1]
    if prefs is not None:
        prefs.close()
    wait(0.3)


class Page:
    """Settings as the web page, in Anki's real window."""

    def __init__(self):
        main135.stand_in(web94.FakeWeb)
        webprefs._s.update(test=True, failed="", host=None)
        webprefs.make()
        self.pump()

    def pump(self, seconds=0.12):
        end_ = time.monotonic() + seconds
        while time.monotonic() < end_:
            host = webprefs._s["host"]
            if host is not None and host.alive():
                host.web.pump()
            wait(0.01)

    def open(self):
        mw.onPrefs()
        self.pump(0.3)
        self.prefs = aqt.dialogs._dialogs["Preferences"][1]
        return self

    @property
    def view(self):
        return webprefs._s["host"].web.view

    def top(self):
        return self.view.locator(".pg:not(.off)").last

    def row(self, name):
        return self.top().locator(".row", has=self.view.get_by_text(name, exact=True)).first

    def tap(self, name, seconds=0.25):
        self.row(name).tap()
        self.pump(seconds)

    def texts(self):
        return self.top().inner_text()

    def value(self, name):
        return self.row(name).inner_text().split("\n")[-1].strip()


for name in heataddon.NAMES:
    sys.modules.pop(name, None)
from kioku.custom.settings import prefskeep  # noqa: E402

web = Page().open()
found = web.prefs.kioku_nav.search.index()
found = web.prefs.kioku_nav.search.entries
for word, title in (("heat map", "Heat Map"), ("streak", "Streak and Averages"), ("days shown", "Days Shown"), ("left out", "Decks Left Out")):
    hits = [e.title for e in settingsearch.matches(found, word)]
    check(f"search: {word}", title in hits, hits)
web.prefs.kioku_phone.go("Heat Map")
web.pump(0.5)
rows = [t.strip() for t in web.top().locator(".row .t").all_inner_texts()]
check("the page's rows", rows[:2] == ["Under the Deck List", "On a Deck's Page"] and {"Days Shown", "Cards Due on Days Ahead", "Streak and Averages", "Decks Left Out"} <= set(rows), rows)
high = [r.bounding_box()["height"] for r in (web.row(n) for n in rows)]
check("... a finger can hit", min(high) >= 44, high)
web.tap("Cards Due on Days Ahead")
check("a switch", config.value("heat_due") is False)
config.save({"heat_due": True})
for name, key in (("Under the Deck List", "heat_list"), ("On a Deck's Page", "heat_deck"), ("Streak and Averages", "heat_figures")):
    before = {k: config.value(k) for k in config.DEFAULTS if k.startswith("heat_")}
    web.tap(name)
    changed = [k for k, v in before.items() if config.value(k) != v]
    check(f"... {name}: its own", changed == [key], changed)
    web.tap(name)
check("no deck left out: None", web.value("Decks Left Out") == "None", web.value("Decks Left Out"))
web.tap("Decks Left Out", 0.4)
check("... its page: one row to add one", [t.strip() for t in web.top().locator(".row .t").all_inner_texts()] == ["Leave Out a Deck…"], web.texts())
web.tap("Leave Out a Deck…", 0.4)
check("the chooser closed with nothing chosen: still there, nothing changed", config.value("heat_left_out") == [] and PICKED and "Leave Out a Deck…" in web.texts(), PICKED)
NEXT[0] = "Algebra"
web.tap("Leave Out a Deck…", 0.5)
check("one chosen: left out, back on the page before, which says 1", config.value("heat_left_out") == [IDS["Algebra"]] and web.value("Decks Left Out") == "1", config.value("heat_left_out"), web.texts())
web.tap("Decks Left Out", 0.4)
NEXT[0] = "Algebra"
web.tap("Leave Out a Deck…", 0.5)
check("the same one again: once", config.value("heat_left_out") == [IDS["Algebra"]])
web.tap("Decks Left Out", 0.4)
NEXT[0] = "Algebra::Rings"
web.tap("Leave Out a Deck…", 0.5)
web.tap("Decks Left Out", 0.4)
listed = [t.strip() for t in web.top().locator(".row .t").all_inner_texts()]
check("both listed, a subdeck with its deck's name", listed == ["Algebra", "Algebra › Rings", "Leave Out a Deck…"], listed)
ticked = lambda: web.row("Algebra").get_attribute("aria-checked")  # noqa: E731
check("... each with a tick", ticked() == "true", ticked())
web.tap("Algebra")
check("a tap counts it again", config.value("heat_left_out") == [IDS["Algebra::Rings"]] and ticked() == "false", config.value("heat_left_out"), ticked())
web.tap("Algebra")
check("... another leaves it out, its row still there", sorted(config.value("heat_left_out")) == sorted([IDS["Algebra"], IDS["Algebra::Rings"]]) and ticked() == "true", ticked())
web.prefs.kioku_nav.back()
web.pump(0.4)
check("... the row before says 2", web.value("Decks Left Out") == "2", web.value("Decks Left Out"))
check("the page says nothing of the add-on", "Review Heatmap" not in web.texts(), web.texts())
col.decks.remove([IDS["Algebra"]])
web.tap("Decks Left Out", 0.4)
check("decks deleted since aren't listed", "Algebra" not in web.texts(), web.texts())
prefskeep.changed()
close()
sys.modules[NAME] = types.ModuleType(NAME)
web.open()  # (a new Preferences on the same web page)
web.prefs.kioku_phone.go("Heat Map")
web.pump(0.5)
check("... nor counted", web.value("Decks Left Out") == "None", web.value("Decks Left Out"))
check("the add-on was loaded at the start: the page says what it takes for it to go", "is left out from the next time Kioku starts" in web.texts(), web.texts())
close()
del sys.modules[NAME]
config.save({"heat_left_out": [IDS["Botany"]]})

# --- by its widgets ----------------------------------------------------------------------------------------------------------
webprefs._s.update(test=False, host=None)
main135.stand_in(ui39.WebStub)
config.save({"web_settings": False})
mw.onPrefs()
wait(0.4)
prefs = aqt.dialogs._dialogs["Preferences"][1]
prefs.kioku_phone.go("Heat Map")
wait(0.6)
body = prefs.kioku_nav.tabs.currentWidget()
names = [w.accessibleName() for w in body.findChildren(QPushButton) if w.isVisible() and w.accessibleName()]
labels = [w.text() for w in body.findChildren(QLabel) if w.isVisible()]
check("widgets: the same rows", {"Under the Deck List", "On a Deck's Page", "Days Shown", "Streak and Averages"} <= set(labels) | set(names), labels, names)
go_on = next(w for w in body.findChildren(QPushButton) if (w.accessibleName() or "").startswith("Decks Left Out"))
check("widgets: ... and how many are left out", go_on.accessibleName() == "Decks Left Out, 1", go_on.accessibleName())
NEXT[0] = "Chess"
go_on.click()
wait(0.6)
body = prefs.kioku_nav.tabs.currentWidget()
next(w for w in body.findChildren(QPushButton) if "Leave Out a Deck" in ((w.accessibleName() or "") + w.text())).click()
wait(0.6)
body = prefs.kioku_nav.tabs.currentWidget()
go_on = next((w for w in body.findChildren(QPushButton) if (w.accessibleName() or "").startswith("Decks Left Out")), None)
check("widgets: one more, and the row before says 2", len(config.value("heat_left_out")) == 2 and go_on is not None and go_on.accessibleName() == "Decks Left Out, 2",
      config.value("heat_left_out"), go_on and go_on.accessibleName())
close()
config.save({"ankimobile": False})
mw.onPrefs()
wait(0.4)
prefs = aqt.dialogs._dialogs["Preferences"][1]
tab = prefs.kioku_phone
texts = {w.text() for w in tab.scroll.findChildren(QLabel) + tab.scroll.findChildren(QPushButton)}
check("Kioku's tabs: a group of its own on Phone, without the decks", tab.nav is None and {"Under the Deck List", "Streak and Averages"} <= texts and "Decks Left Out" not in texts,
      tab.nav is None, sorted(t for t in texts if "eat" in t))
close()

# --- what is kept --------------------------------------------------------------------------------------------------------------
from aqt import gui_hooks  # noqa: E402
from aqt.qt import Qt  # noqa: E402

from kioku.custom.decks import heatdata  # noqa: E402

store = heatdata.store
store.read(col)
file = store.path
if os.path.exists(file):
    os.remove(file)
store.changed = True
app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationActive)
check("(Kioku comes to the front: nothing is written)", not os.path.exists(file))
app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationInactive)
check("Kioku leaves the front: the days are kept", os.path.exists(file))
check("... and the profile's closing ends them", store.close in gui_hooks.profile_will_close._hooks)
config.save({"heat_from_addon": True, "heat_color": "pink"})
config.reset()
check("all settings as at first: the add-on's aren't taken over again", config.value("heat_from_addon") is True and config.value("heat_color") == "green")
web94.stop()
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
