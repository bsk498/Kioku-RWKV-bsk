"""-92: code that did nothing taken out, and small fixes. A swipe on the answer never leaves the card while Swipe
to Grade is on (gestures, swipegrade), settings after Reset and a stored button height of 42 (settings/migrate), Processor
Cores' row (cards), Preferences opened again (prefskeep), Back behind the iPhone's text prompt (edgeback, backtap),
the hours between backups and kioku.log's last lines (battery), the start guard over an iOS update (safestart), the
Dark Mode fade (slate, motion), the shade while the sun waits (tone), a filtered deck's Delete (deckmenu), the review
menu over another card (moremenu), and the add-on's hours and predictions. Needs KIOKU_APP and KIOKU_REAL (ui39);
Playwright.

    python3 t92.py
"""
import asyncio
import importlib
import os
import platform
import sys
import tempfile
import threading
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(1, os.path.join(os.path.dirname(HERE), "addons"))
import pageparts  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.reviewer  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import clock, safestart
from kioku.custom.bars import covers, darkmode, tone
from kioku.custom.decks import deckmenu
from kioku.custom.input import backtap, edgeback, gestures
from kioku.custom.review import cardpage, moremenu, swipegrade, undotoast
from kioku.custom.settings import apply, migrate, prefskeep, warm
from kioku.custom.system import battery, logfile
from kioku.custom.ui import controls, nativeprompt

mw = env.mw

# --- what went --------------------------------------------------------------------------------------------------
gone = ("home_screen", "whole_redraw", "sharp_qt", "rwkv_next_family", "counts_style", "counts_size", "counts_nudge",
        "counts_bold", "answer_curve", "layout_rev")
check("settings that did nothing are gone", not [k for k in gone if k in kit.config.DEFAULTS])
check("... every switch without a row still exists", all(k in kit.config.DEFAULTS for k in migrate.NO_ROW),
      [k for k in migrate.NO_ROW if k not in kit.config.DEFAULTS])
check("... and every key that redraws something", all(k in kit.config.DEFAULTS for k in apply.LIVE_BOTTOM),
      [k for k in apply.LIVE_BOTTOM if k not in kit.config.DEFAULTS])
kit.config.save({"always_timer": True})
mw.pm.meta[kit.config.KEY]["counts_size"] = 30
migrate.run()
kit.config.save({"always_timer": False})
check("... a stored one is dropped", "counts_size" not in mw.pm.meta[kit.config.KEY])

# --- settings --------------------------------------------------------------------------------------------------
kit.config.save({"button_height": 42})
migrate.run()
check("a button height of 42 stays", kit.config.settings()["button_height"] == 42, kit.config.settings()["button_height"])
kit.config.reset()
kit.config.save({"left_handed": True})
migrate.run()
changed = {k: v for k, v in kit.config.settings().items() if v != kit.config.DEFAULTS.get(k)}
check("Reset, then one change: the next start changes nothing else", changed == {"left_handed": True}, changed)
kit.config.reset()
row = controls.PickerRow.__new__(controls.PickerRow)
row.options, row._key, row._show = {"0": "Automatic", "4": "4"}, "4", lambda: None
row.set_value(0)
check("Processor Cores: its row follows a reset", row._key == "0", row._key)

# --- Preferences opened again ---------------------------------------------------------------------------------------
prefs = env.preferences()
prefs.show()
env.settle()
nav = prefs.kioku_nav
nav.search.field.setText("timer")
nav.search.show()
nav.warm = warm.Warm(nav)
left = len(nav.warm.todo)
nav.warm.todo.clear()  # (closed before they were ready)
first = nav.warm
prefskeep.reopen(prefs)
check("Settings opens again without the last search", nav.search.field.text() == "")
check("... and goes on getting its pages ready", left > 0 and nav.warm is not first and len(nav.warm.todo) == left)
nav.warm.todo.clear()
nav.warm.whole = True
second = nav.warm
prefskeep.reopen(prefs)
check("... only when it had not finished", nav.warm is second)
prefs.hide()
env.settle()

# --- behind the iPhone's own text prompt --------------------------------------------------------------------------------
moved = []
real_mw = aqt.mw
aqt.mw = types.SimpleNamespace(state="review", moveToState=moved.append)
from kioku.custom.input import touch  # noqa: E402

real_front = touch._front_window
touch._front_window = lambda: None


class Native:
    def show(self, *args):
        self.done = args[-1]
        moved.append((edgeback.go_back(), backtap.edge_tap(10, 10)))
        from aqt.qt import QTimer

        QTimer.singleShot(20, lambda: moved.append(edgeback.go_back()))
        QTimer.singleShot(40, lambda: self.done("Heart"))
        return self

    def up(self, _shown):
        return True

    def away(self, _shown):
        pass


real_native = nativeprompt.state.native
real_tap, backtap.edge_tap = backtap.edge_tap, lambda x, y: ""  # (before the alert is up: not asked here)
nativeprompt.state.native = Native()
answer = nativeprompt.ask("Name", "", "", False)
backtap.edge_tap = real_tap
check("a swipe back behind the prompt does nothing", moved[-1] == "" and answer == ("Heart", True), (moved, answer))
moved.clear()
check("... and works again after it", not nativeprompt.up() and edgeback.go_back() == "overview" and moved == ["overview"], moved)
nativeprompt.state.up = True
check("a tap at the edge neither", backtap.edge_tap(10, 10) == "")
nativeprompt.state.up, nativeprompt.state.native = False, real_native
touch._front_window, aqt.mw = real_front, real_mw

# --- battery: backups and the log -----------------------------------------------------------------------------------------
from anki.collection import Collection  # noqa: E402
from aqt.main import AnkiQt  # noqa: E402

real = AnkiQt.on_periodic_backup_timer, Collection.create_backup
now, looks, made = [100_000.0], [], [False]
real_now, clock.now = clock.now, lambda: now[0]
AnkiQt.on_periodic_backup_timer = lambda self: looks.append(Collection.create_backup(None))
Collection.create_backup = lambda self, *a, **k: made[0]
battery._backups = battery.Backups()
battery._patch_backups()
timer = AnkiQt.on_periodic_backup_timer
decks = types.SimpleNamespace(state="deckBrowser")
timer(decks)
now[0] += 5 * 60
timer(decks)
check("backups: after a look that made none, not every five minutes", looks == [False], looks)
now[0] += 30 * 60
made[0] = True
timer(decks)
check("... but within the hour, not after three", looks == [False, True], looks)
now[0] += 2.9 * 3600
timer(decks)
check("... and three hours after one that was made", len(looks) == 2)
now[0] += 0.2 * 3600
timer(decks)
check("... the next", len(looks) == 3)
AnkiQt.on_periodic_backup_timer, Collection.create_backup = real
clock.now = real_now

log = tempfile.NamedTemporaryFile("w", suffix=".log", delete=False)


class _Tee:
    def __init__(self):
        self._stream, self._log = open(os.devnull, "w"), log

    def write(self, text):
        self._log.write(text)

    def flush(self):
        self._log.flush()


def logged():
    return open(log.name).read()


real_out, real_steady, logfile.FLUSH_SECONDS = sys.stdout, safestart.steady, 0.4
tee = _Tee()
sys.stdout = tee
logfile._patch_tee()
sys.stdout = real_out
safestart.steady = lambda: False
tee.write("one\n")
tee.write("two\n")
start = logged()
safestart.steady = lambda: True
tee.write("three\n")
held = logged()
time.sleep(0.8)
after = logged()
tee.write("four\n")
tee.write("five\n")
tee.write("WARNING six\n")
check("kioku.log: every line at once while Kioku starts", start == "one\ntwo\n", start)
check("... then in batches, the last one written though nothing follows", held == start and after.endswith("three\n"), (held, after))
check("... a warning at once", logged().endswith("WARNING six\n"))
safestart.steady, logfile.FLUSH_SECONDS = real_steady, 2.0
logfile._log = None
for t in threading.enumerate():
    if isinstance(t, threading.Timer):
        t.cancel()
check("the start guard counts anew after an iOS update", safestart.key().split("|")[-1] == platform.release())

# --- colours ---------------------------------------------------------------------------------------------------------------
order = []
real = covers.take, darkmode.show_first, darkmode._then
covers.take = lambda: order.append("picture")
darkmode.show_first = lambda night: order.append(f"pages {night}")
darkmode._then = lambda work: order.append("windows")
darkmode.set_dark(True)
check("Dark Mode: the picture that fades is taken before the pages turn", order == ["picture", "pages True", "windows"], order)
covers.take, darkmode.show_first, darkmode._then = real

real_level = tone.level
tone.level = lambda: 70
tone._s["waiting"] = True
waiting = tone.current(False)
tone._s["waiting"] = None
check("the sun past the change of theme: this card keeps the light theme's last shade", waiting == tone.veil(tone.TURN - 1)
      and tone.current(False) is None and tone.current(True) == tone.veil(70), waiting)
tone.level = real_level

# --- decks and the review menu ------------------------------------------------------------------------------------------------
sent, freed = [], []
real = deckmenu._anki_menu, deckmenu._rows, deckmenu._eval
deckmenu._anki_menu = lambda did: types.SimpleNamespace(deleteLater=lambda: freed.append(did))
deckmenu._rows = lambda menu: ([{"text": "Delete", "group": "", "icon": "delete", "danger": True}], [None])
deckmenu._eval = sent.append
deckmenu._s["menu"] = None
plain = mw.col.decks.id("t92 plain")
lent = mw.col.decks.new_filtered("t92 filtered")
deckmenu._confirmed_delete(plain)
deckmenu._confirmed_delete(lent)
deckmenu._confirmed_delete(plain)
check("Delete on a filtered deck says its cards go back", "go back to their own decks" in sent[1]
      and "go back" not in sent[0], sent)
check("... and each menu read goes with the next", freed == [plain, lent], freed)
deckmenu._anki_menu, deckmenu._rows, deckmenu._eval = real
deckmenu._s["menu"] = None

ran = []
rev = types.SimpleNamespace(card=types.SimpleNamespace(id=1))
rows = moremenu._for_card(rev, [("Bury", lambda: ran.append("bury"), None), None, ("Flag", [("Red", lambda: ran.append("red"), True)])])
rows[0][1]()
rows[2][1][0][1]()
rev.card = types.SimpleNamespace(id=2)
rows[0][1]()
rows[2][1][0][1]()
check("Card › and Note › act on the card they were opened over, no other", ran == ["bury", "red"]
      and rows[0][2] is None and rows[2][1][0][2] is True, (ran, rows))

kit.config.save({"undo_toast": False})
wc = pageparts.part(aqt.reviewer.Reviewer.__new__(aqt.reviewer.Reviewer), undotoast)
kit.config.save({"undo_toast": True})
check("the Undo capsule can be turned on in the middle of a review", "kcUndoToast" in wc.head)

# --- the add-on ------------------------------------------------------------------------------------------------------------------
aqt.mw = None  # (its modules alone, the add-on not started)
timedata = importlib.import_module("rt_rwkv.timedata")
os.environ["TZ"] = "America/New_York"
time.tzset()
at = [time.mktime((2026, month, 15, 9, 30, 0, 0, 0, -1)) for month in (1, 7)]
examples, _mu = timedata.build_examples([(int(t * 1000), i, 3, 1, 5000, 1) for i, t in enumerate(at)], {})
sines = [x[0][-2:] for x in examples]
check("an answer's hour is the hour it was, winter and summer", all(abs(a - b) < 1e-9 for a, b in zip(*sines)), sines)
tracking = importlib.import_module("rt_rwkv.tracker")
aqt.mw = real_mw
tracker = tracking.Tracker(lambda: 0, lambda c: None)
wrote = []
tracker.flush_predictions = lambda background=False: wrote.append(background)
tracker.left_review()
check("predictions are written as the review is left", wrote == [True], wrote)

# --- a swipe on the answer, on a card wider than the screen -------------------------------------------------------------------------
TOUCH = """async (dx) => {
  const el = document.getElementById('t');
  const at = (type, x) => el.dispatchEvent(new TouchEvent(type, {bubbles: true, cancelable: true,
    touches: type === 'touchend' ? [] : [new Touch({identifier: 1, target: el, clientX: x, clientY: 200})],
    changedTouches: [new Touch({identifier: 1, target: el, clientX: x, clientY: 200})]}));
  at('touchstart', 120); at('touchmove', 120 + dx / 2); at('touchmove', 120 + dx); at('touchend', 120 + dx);
}"""


async def swipes():
    from playwright.async_api import async_playwright

    kit.config.save({"swipes": True, "swipe_right": "decks", "swipe_left": "none", "swipe_grade_asked": True})
    got = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 393, "height": 700}, has_touch=True, is_mobile=True)
        for grade in (True, False):
            kit.config.save({"swipe_grade": grade})
            reviewer = aqt.reviewer.Reviewer.__new__(aqt.reviewer.Reviewer)
            page_ = pageparts.part(reviewer, cardpage, gestures, swipegrade)
            page = await ctx.new_page()
            await page.set_content(
                f"<!doctype html><html><head><meta name=viewport content='width=device-width, minimum-scale=1'>{page_.head}</head>"
                "<body class=card><script>window.msgs = []; window.pycmd = m => msgs.push(m);"
                "function _showQuestion() {} function _showAnswer() {}</script>"
                f"<div id=qa><p id=t style='width: 900px; height: 300px'>wide</p></div>{page_.body}</body></html>")
            for side in ("Question", "Answer"):
                await page.evaluate(f"msgs.length = 0; _show{side}()")
                await page.evaluate(TOUCH, 140)
                got[grade, side] = await page.evaluate("msgs.filter(m => /^kc-(gesture|grade)/.test(m))")
        await browser.close()
    return got


got = asyncio.run(swipes())
check("Swipe to Grade on: a swipe on a wide answer goes nowhere", got[True, "Answer"] == [], got)
check("... on the question it goes back, as set", got[True, "Question"] == ["kc-gesture:swipe-right"], got)
check("... and off, on both", got[False, "Answer"] == got[False, "Question"] == ["kc-gesture:swipe-right"], got)

print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
