"""-131, the kit: where Remaining Time… leads, its page's new rows, and faults put right.

- ⋯ and ☰ › Remaining Time… open its dashboard; Open Dashboard and Reset Session… are the first rows of its page; Save Data.
- The controller while the iPhone's own text alert is up: nothing is answered behind it. In a menu taller than the screen the row
  it is on is lit and in view.
- The sun's turn to light or dark that waits for the next card comes when the review is left instead, and a theme that is right
  already isn't given the other's shade.
- Anki's message boxes are freed once they are answered.
- Settings: the Theme row, the slider and the palettes go together; Card Timer's place follows it; a search finds the list's own
  rows and the slider; an old profile's timer stays on its side.
- A look for a backup that falls into a review is made once that is over.

Needs KIOKU_APP, KIOKU_REAL and Playwright (undo130).
"""
import os
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import Theme, actions, app, aqt, b, check, col, done, gui_hooks, mw, rt_rwkv, theme_manager, undo  # noqa: E402

import kioku  # noqa: E402
from aqt.qt import QMenu, QMessageBox, QPoint, Qt, QTimer, sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.bars import darkmode, tone  # noqa: E402
from kioku.custom.config import DEFAULTS, save, settings  # noqa: E402
from kioku.custom.review import barlayout, moremenu, reviewmenu  # noqa: E402
from kioku.custom.rwkv import rwkvprefs  # noqa: E402
from kioku.custom.settings import migrate, palettes, webprefs  # noqa: E402
from kioku.custom.system import battery  # noqa: E402
from kioku.custom.ui import cards, menus, nativeprompt  # noqa: E402

kioku.background = types.SimpleNamespace(refresh=lambda *_a: None)  # (Kioku's, for iOS)
store = {}
manager = types.SimpleNamespace(getConfig=lambda _n: store.get("rt"), writeConfig=lambda _n, conf: store.update(rt=conf), addonFromModule=lambda n: n.split(".")[0],
                                addonMeta=lambda _d: {"config": store.get("rt")}, setWebExports=lambda *_a: None, allAddons=lambda: [])
mw.addonManager = manager
rt_rwkv.config._cache = None


def wait(s, until=lambda: False):
    end = time.monotonic() + s
    while time.monotonic() < end and not until():
        b.pump(1)
        time.sleep(0.01)


# --- Remaining Time… -----------------------------------------------------------------------------------------------------------------
shown, saved = [], []
rt_rwkv.addon = types.SimpleNamespace(
    dashboard=types.SimpleNamespace(show=lambda tab=None: shown.append(tab)), tracker=types.SimpleNamespace(reset=lambda: shown.append("reset")), on_settings_saved=saved.append,
    est=None, bar=None)


def tap(menu):
    row = next((a for a in menu.actions() if a.text() == "Remaining Time…"), None)
    row and row.trigger()
    return row


check("☰ in a review: Remaining Time… opens the dashboard", tap(reviewmenu.build(mw)) is not None and shown == ["session"], shown)
shown.clear()
menu = QMenu(mw)
menu.addAction("Anki's own")
mw.reviewer = types.SimpleNamespace(card=None, mw=mw, web=None, auto_advance_enabled=False)
moremenu._menu(mw.reviewer, menu)
check("⋯: the same", tap(menu) is not None and shown == ["session"], shown, [a.text() for a in menu.actions()])
shown.clear()
rt_rwkv.addon.dashboard, opened = None, rwkvprefs.open_remaining_time
rwkvprefs.open_remaining_time = lambda: shown.append("settings")
rwkvprefs.open_dashboard()
check("a dashboard that can't open: its settings", shown == ["settings"], shown)
rwkvprefs.open_remaining_time = opened
rt_rwkv.addon.dashboard = types.SimpleNamespace(show=lambda tab=None: shown.append(tab))

prefs = b.open()
nav = prefs.kioku_nav
b.tap("Remaining Time")
rows = [r for r in b.rows() if r != "Preview"]
check("its page begins with the dashboard and the session's reset", rows[:3] == ["Open Dashboard", "Reset Session…", "Show on Cards"], rows[:4])
check("... and ends with Save Data and the settings' own reset", rows[-2:] == ["Save Data", "Reset These Settings…"], rows[-3:])
shown.clear()
b.tap("Open Dashboard")
check("Open Dashboard", len(shown) == 1, shown)
b.tap("Save Data")
nav.remaining_time.pages.commit()
check("Save Data off: saved, and told", store["rt"]["save_data"] is False and any("save_data" in s for s in saved), store.get("rt", {}).get("save_data"), saved)
nav.back()
wait(0.2)

# --- Appearance's rows go together ---------------------------------------------------------------------------------------------------------
for fn, hook in ((tone._theme_changed, gui_hooks.theme_did_change), (tone._question, gui_hooks.reviewer_did_show_question), (tone._left, gui_hooks.state_did_change)):
    if fn not in hook._hooks:
        hook.append(fn)
save({"tone_on": True, "tone_sun": False, "tone_level": 0, "light_before": None})
mw.set_theme(Theme.LIGHT)
nav.phone.go("Appearance")
wait(0.5)


def page():
    return b.view.evaluate("""() => { const p = [...document.querySelectorAll('.pg:not(.off)')].pop();
      const t = [...p.querySelectorAll('.row')].find(r => r.querySelector('.t') && r.querySelector('.t').textContent == 'Theme');
      return [t.innerText.split('\\n')[1], +p.querySelector('input[type=range]').value,
              [...p.querySelectorAll('.sws')].pop().querySelector('.g i').style.getPropertyValue('--c')]; }""")


def looks():
    darkmode.finish_pending()
    b.host.soon.start()
    want = ["Dark" if theme_manager.night_mode else "Light", settings()["tone_level"], palettes.accent_options()[0][2]]
    wait(3, lambda: page() == want)
    return page(), want


theme, slider = prefs.form.theme, nav.phone.widgets["tone_level"]
undo.act(theme, "pick", 2)
got, want = looks()
check("Theme, Dark picked: the slider and the accent's circles with it", theme_manager.night_mode and got == want, got, want)
undo.act(theme, "pick", 1)
looks()
undo.act(slider, "up", 85)
got, want = looks()
check("the slider let go at 85: Theme says Dark", theme_manager.night_mode and got == want, got, want)
undo.act(theme, "pick", 1)
got, want = looks()
check("Theme, Light picked: light again", not theme_manager.night_mode and got == want, got, want)

def boom(*_a, **_k):
    raise RuntimeError("wrapped C/C++ object of type WebView has been deleted")


webprefs._s["host"].retheme = boom
restyled, restyle = [], cards.restyle
cards.restyle = lambda w: (restyled.append(w), restyle(w))[1]
mw.set_theme(Theme.DARK)
b.pump()
cards.restyle = restyle
del webprefs._s["host"].retheme
check("an error in the page as the theme changes: the window is still given its colors", restyled and theme.currentText() == "Dark", len(restyled), theme.currentText())
mw.set_theme(Theme.LIGHT)
looks()

# --- the timer's place -----------------------------------------------------------------------------------------------------------------------
PLACE_KEYS = ("bar_style", "counts_at", "counts_at_side", "timer_at", "timer_at_side", "pos_timer")
save({k: DEFAULTS[k] for k in PLACE_KEYS})


def layout():
    """The places Layout's rows say, and those the bar has."""
    b.host.soon.start()
    wait(0.3)
    says = b.view.evaluate("""() => { const p = [...document.querySelectorAll('.pg:not(.off)')].pop();
      return [...p.querySelectorAll('.row')].filter(r => /^(Due Counts|Card Timer)/.test(r.innerText)).map(r => r.innerText.split('\\n').slice(0, 2).join(': ')); }""")
    return says, [f"{barlayout.ITEMS[i]}: {barlayout.PLACES[barlayout.where(i, side)]}" for side in (False, True) for i in barlayout.ITEMS]


nav.phone.go("Layout")
says, has = layout()
check("Layout: the counts and the timer are where it says", len(says) == 4 and says == has, says, has)
for new in ("classic", "capsule", "classic"):
    nav.phone.changed("bar_style", new)
    says, has = layout()
    check(f"... after the bars' style is {new}", says == has, says, has)
nav.phone.changed("bar_style", "capsule")
save({"pos_timer": "counts", "timer_at": settings()["timer_at"]})
migrate._timer_place({"pos_timer": "left"})
check("an old profile's timer at the left: there still, both ways round", settings()["pos_timer"] == "counts" and settings()["timer_at"] == settings()["timer_at_side"] == "left"
      and barlayout.where("timer", False) == barlayout.where("timer", True), [settings()[k] for k in ("pos_timer", "timer_at", "timer_at_side")])
save({"timer_at": "right"})
migrate._timer_place({"pos_timer": "left", "timer_at": "right"})
check("... a place chosen since is kept", settings()["timer_at"] == "right", settings()["timer_at"])
migrate._timer_place({"pos_timer": "counts"})
check("... and there is nothing to do a second time", settings()["timer_at"] == "right")

# --- the search ----------------------------------------------------------------------------------------------------------------------------------
search = next(v for v in vars(nav).values() if type(v).__name__ == "Search")
search.entries = None
titles = [e.title for e in search.index()]
check("a search finds the list's own rows and what a slider or a palette is called", {"Remaining Time", "Check Database", "Light to Dark", "Buttons and Links"} <= set(titles), titles)
prefs.close()
b.pump()

# --- the sun's turn -------------------------------------------------------------------------------------------------------------------------------
level = [0]
sun, tone.sun_level = tone.sun_level, lambda *_a: level[0]


def state(new):
    old, mw.state = mw.state, new
    gui_hooks.state_did_change(new, old)
    darkmode.finish_pending()


def sunny(at, theme):
    level[0] = at
    mw.state = "deckBrowser"
    tone._s["waiting"] = None
    with tone.own_turn():
        mw.set_theme(theme)
    save({"tone_on": True, "tone_sun": True, "tone_level": -1, "light_before": None})
    tone.hold(0.0)
    tone.apply()
    darkmode.finish_pending()


for name, first, then, dark in (("evening", 0, 100, True), ("morning", 100, 0, False)):
    sunny(first, Theme.DARK if first else Theme.LIGHT)
    state("review")
    level[0] = then
    tone._sun_step()
    check(f"{name} comes while a card is up: it waits", tone._s["waiting"] and theme_manager.night_mode is not dark, tone._s["waiting"], theme_manager.night_mode)
    state("overview")
    check("... the review is left: it comes", not tone._s["waiting"] and theme_manager.night_mode is dark, tone._s["waiting"], theme_manager.night_mode)
sunny(100, Theme.DARK)
right = tone.current()
tone._s["waiting"] = True
check("a theme that is the sun's already has the sun's own shade", tone.current() == right, tone.current(), right)
tone._s["waiting"] = None
tone.sun_level = sun
save({"tone_sun": False, "tone_level": -1})
mw.set_theme(Theme.LIGHT)
mw.state = "deckBrowser"

# --- the controller and the iPhone's own alert ---------------------------------------------------------------------------------------------------
from kioku import gamepad  # noqa: E402

ran = []
gamepad._target_window = lambda: ran.append("looked") or mw
nativeprompt.state.up = True
for action in ("answer", "undo", "good"):
    actions.run(action)
check("with the alert up, no button does anything", ran == [], ran)
nativeprompt.state.up = False
actions.run("undo")
check("... and they do again after it", ran != [], ran)

# --- a menu taller than the screen, walked ------------------------------------------------------------------------------------------------------------
picked = []
menus.show(mw, [(f"Row {i}", lambda i=i: picked.append(i)) for i in range(60)], QPoint(370, 100), title="Long")
QTest.qWait(80)
menu = menus._open[0]
touch = menu._kc_touch
check("(a long menu)", touch.tall and touch.held is None)


def in_view(action):
    rect, room = next(r for r, a in touch.rows if a is action), touch.room()
    return rect.top() - touch.offset >= room.top() - 1 and rect.bottom() - touch.offset <= room.bottom() + 1


bad = []
for key, times in ((Qt.Key.Key_Down, 45), (Qt.Key.Key_Up, 40)):
    for _ in range(times):
        QTest.keyClick(menu, key)
        if touch.held is not menu.activeAction() or not in_view(touch.held):
            bad.append((menu.activeAction().text(), touch.held and touch.held.text(), touch.offset))
check("each step: its row is lit and in view, down and up again", not bad and touch.offset < 400, bad[:3], len(bad), touch.offset)
at = menu.activeAction()
QTest.keyClick(menu, Qt.Key.Key_Return)
QTest.qWait(500)
check("... and Return picks it", picked and f"Row {picked[0]}" == at.text(), picked, at.text())

# --- message boxes -----------------------------------------------------------------------------------------------------------------------------------------
import aqt.utils as utils  # noqa: E402


def boxes():
    app.sendPostedEvents(None, 52)  # (DeferredDelete)
    return [w for w in app.topLevelWidgets() if isinstance(w, QMessageBox) and not sip.isdeleted(w)]


def press(text):
    def go():
        for w in boxes():
            for button in w.buttons() if w.isVisible() else ():
                if text in button.text().replace("&", ""):
                    button.click()
                    return
    QTimer.singleShot(30, go)


before, got = len(boxes()), []
for _ in range(3):
    press("OK")
    got.append(utils.showInfo("Hello", parent=mw) == QMessageBox.StandardButton.Ok)
    ask = utils.askUserDialog("Which?", ["One", "Two"], parent=mw)
    press("Two")
    got.append(ask.run() == "Two")
QTest.qWait(400)
check("message boxes: each answered, none left", all(got) and len(boxes()) == before, got, len(boxes()), before)

# --- the look for a backup -----------------------------------------------------------------------------------------------------------------------------------
later = []
mw.progress = types.SimpleNamespace(single_shot=lambda ms, fn, *_a: later.append(fn))
mw.on_periodic_backup_timer = lambda: later.append("looked")
battery._backups.held = False
battery._review_over("overview", "review")
check("a review left with no look held: nothing", later == [], later)
battery._backups.held = True
battery._review_over("overview", "deckBrowser")
check("... held, but no review left: nothing", later == [], later)
battery._review_over("overview", "review")
check("... held: made once the review is over", len(later) == 1, later)
done()
