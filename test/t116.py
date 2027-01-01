"""-116: a game controller's A and B the other way round outside a review (B selects, A goes back), the buttons while studying as they
were. With Kioku's own gamepad.py: a fresh install, bindings saved before, bindings the user chose, Restore Defaults. Needs KIOKU_APP and
KIOKU_REAL (ui39).
"""
import copy
import os
import random
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402

env = ui39.Env(night=False)
from kioku import gamepad  # noqa: E402
from kioku.custom import config  # noqa: E402
from kioku.custom.input import padbindings, padinput, padturn  # noqa: E402

config.save({"pad_turned": False})  # (held upright, until the last part)

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


STOCK = copy.deepcopy(gamepad.DEFAULTS)
STOCK[gamepad.OTHER].update({"select": ["A"], "back": ["B", "View"]})
meta = env.mw.pm.meta


def start(saved=None, again=False):
    """A start of the app: Kioku's own order first, then the kit's callback."""
    if not again:
        meta.pop(padbindings.MENUS_KEY, None)
        meta.pop(gamepad.META_KEY, None)
    if saved is not None:
        meta[gamepad.META_KEY] = saved
    gamepad.DEFAULTS.clear()
    gamepad.DEFAULTS.update(copy.deepcopy(STOCK))
    gamepad._gamepads = gamepad.Gamepads()
    padbindings.swap_menu_buttons()
    return gamepad._gamepads.settings


def other(s, button):
    return s.action_for(gamepad.OTHER, button, gamepad.BOTH)


def studying(s):
    return [s.action_for(gamepad.REVIEW, b, side) for b in "ABXY" for side in (gamepad.QUESTION, gamepad.ANSWER)]


stock = gamepad.Settings.from_dict({})
stock.bindings = copy.deepcopy(STOCK)
REVIEW = studying(stock)

s = start()
check("fresh: B selects, A goes back", (other(s, "B"), other(s, "A")) == ("select", "back"), s.bindings)
check("fresh: View still goes back, Y still syncs", (other(s, "View"), other(s, "Y")) == ("back", "sync"))
check("fresh: studying as before", studying(s) == REVIEW, studying(s))

s = start(stock.to_dict())
check("saved in Kioku's order: B selects, A goes back", (other(s, "B"), other(s, "A")) == ("select", "back"), s.bindings)
check("... studying as before", studying(s) == REVIEW)
check("... and it is what is stored", gamepad.load_settings(meta).bindings == s.bindings)
s = start(again=True)
check("the next start leaves it", (other(s, "B"), other(s, "A")) == ("select", "back"), s.bindings)

s.add(gamepad.OTHER, "select", "A")
s.add(gamepad.OTHER, "back", "B")
gamepad.save_settings(env.mw.pm, s)
s = start(again=True)
check("set back by hand in Controls…: stays so", (other(s, "A"), other(s, "B")) == ("select", "back"), s.bindings)

mine = copy.deepcopy(STOCK)
mine[gamepad.OTHER].update({"select": ["X"], "back": ["A"], "sync": ["B"]})
s = start({"version": gamepad.VERSION, "enabled": True, **mine})
check("other buttons chosen before: untouched", [other(s, b) for b in "XAB"] == ["select", "back", "sync"], s.bindings)

s = start({**stock.to_dict(), "enabled": False})
check("controllers off stay off", s.enabled is False)

d = gamepad.ControlsDialog(env.mw, env.mw.pm)
d._defaults()
check("Restore Defaults: B selects, A goes back", d.summary(gamepad.OTHER, "select") == "B" and d.summary(gamepad.OTHER, "back").startswith("A"),
      d.summary(gamepad.OTHER, "select"), d.summary(gamepad.OTHER, "back"))
d.close()

# the press itself, on the deck list and in a review
pads, ran = gamepad.instance(), []
pads.run = ran.append
pads.settings.enabled = True
for state in ("deckBrowser", "review"):
    env.mw.state = state
    for b in "BA":
        pads.button(b, True)
        pads.button(b, False)
env.mw.state = "deckBrowser"
check("presses: deck list B selects, A goes back; in a review A shows the answer", ran[:2] == ["select", "back"] and ran[-1] == "show-answer", ran)

# --- -128: the D-pad's up and down scroll the card, left and right are free (-122 to -127 had all four) ---------------------------------
from aqt.qt import QPoint, QScroller, Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.input import scrolling  # noqa: E402


def scrolls(s):
    return [s.action_for(gamepad.REVIEW, b, side) for b in ("Left", "Right", "Down", "Up") for side in (gamepad.QUESTION, gamepad.ANSWER)]


def upright(saved=None, again=False):
    if not again:
        meta.pop(padbindings.SCROLL_KEY, None)
    start(saved, again=again)
    padbindings.scroll_upright()
    return gamepad.instance().settings


def with_these(**review):
    theirs = copy.deepcopy(STOCK)
    theirs[gamepad.REVIEW].update({k.replace("_", "-"): v for k, v in review.items()})
    return {"version": gamepad.VERSION, "enabled": True, **theirs}


UPRIGHT = [""] * 4 + ["scroll-down"] * 2 + ["scroll-up"] * 2
s = upright()
check("fresh: ↓ and ↑ scroll, ← and → are free", scrolls(s) == UPRIGHT, s.bindings)
check("... the answers as before", studying(s) == REVIEW)
check("... and outside a review ← and → as before", (other(s, "Left"), other(s, "Right")) == ("left", "right"))
s = upright(with_these(scroll_down=["Down", "Left"], scroll_up=["Up", "Right"]))
check("as -122 to -127 saved them: ← and → are free again", scrolls(s) == UPRIGHT and gamepad.load_settings(meta).bindings == s.bindings, s.bindings)
s = upright(with_these(scroll_down=["Left"], scroll_up=["Right"], undo=["Down"], replay=["Up@answer"], edit=["L1"]))
check("↓ and ↑ had other jobs: they scroll, and ← and → have those", scrolls(s) == ["undo"] * 2 + ["", "replay"] + UPRIGHT[4:]
      and s.bindings[gamepad.REVIEW]["edit"] == ["L1"], s.bindings)
s = upright(with_these(undo=["Left"]))
check("← has a job of its own: it keeps it", scrolls(s) == ["undo"] * 2 + UPRIGHT[2:], s.bindings)
s = upright(with_these(scroll_down=[], scroll_up=["Up@answer"], undo=["Left"], replay=["Down"]))
check("... and what is on ↓ then stays there, not lost", scrolls(s) == ["undo"] * 2 + ["", ""] + ["replay"] * 2 + ["scroll-up"] * 2, s.bindings)
s = upright(with_these(scroll_up=["Up@question"], replay=["Up@answer"], edit=["Right@question"]))
check("a job on one side of the card moves to the free side", scrolls(s)[2:4] == ["edit", "replay"] and scrolls(s)[6:] == ["scroll-up"] * 2, s.bindings)
s = upright(with_these(scroll_up=["Down", "Right"], scroll_down=["Up", "Left"]))
check("↑ and ↓ the other way round: stays so, ← and → are free", scrolls(s) == [""] * 4 + ["scroll-up"] * 2 + ["scroll-down"] * 2, s.bindings)
s = upright(with_these(scroll_up=["Up", "Left"], scroll_down=["Down", "Right"]))
check("← and → the other way round: free too", scrolls(s) == UPRIGHT, s.bindings)

one = with_these(undo=["Down"], replay=["Left@answer"])
one["review"]["scroll-down"] = ["Left@question"]
s = upright(one)
check("no room for a scroll action among the user's own: nothing changes", s.bindings[gamepad.REVIEW] == gamepad.Settings.from_dict(one).bindings[gamepad.REVIEW], s.bindings)

# whatever is saved: it stays as it is, or no job is without a button, ↑ and ↓ are never dead, ← and → never scroll; and no button has two jobs
dice, wrong, kept = random.Random(1), [], 0
for _ in range(3000):
    was = gamepad.Settings.from_dict(with_these())
    for _ in range(dice.randint(1, 5)):
        action = dice.choice(["undo", "replay", "edit", "scroll-up", "scroll-down"])
        was.add(gamepad.REVIEW, action, dice.choice(["Up", "Down", "Left", "Right"]) + dice.choice(["", "", "@question", "@answer"]))
    old = was.bindings[gamepad.REVIEW]
    s = upright(was.to_dict())
    new = s.bindings[gamepad.REVIEW]
    items = [i for of in new.values() for i in of]
    if any(gamepad.overlaps(a, b) for n, a in enumerate(items) for b in items[n + 1:]):
        wrong.append((old, new))
    elif new == old:  # (with nothing to do, or no room)
        kept += any("scroll" in a for a in scrolls(s)[:4])
    elif {a for a in old if old[a]} - {a for a in new if new[a]} or "" in scrolls(s)[4:] or any("scroll" in a for a in scrolls(s)[:4]):
        wrong.append((old, new))
check("3000 others by chance: none loses anything, and hardly one still scrolls with ← or →", not wrong and kept < 100, kept, len(wrong), [{a: i for a, i in each.items() if set("".join(i)) & set("UDL") and i} for each in wrong[0]] if wrong else "")
s = upright()
s.add(gamepad.REVIEW, "undo", "Down")
gamepad.save_settings(env.mw.pm, s)
s = upright(again=True)
check("changed afterwards in Controls…: stays so", s.action_for(gamepad.REVIEW, "Down", gamepad.QUESTION) == "undo", s.bindings)

d = gamepad.ControlsDialog(env.mw, env.mw.pm)
d._defaults()
check("Restore Defaults: ↓ and ↑", d.summary(gamepad.REVIEW, "scroll-down") == "D-pad ↓"
      and d.summary(gamepad.REVIEW, "scroll-up") == "D-pad ↑", d.summary(gamepad.REVIEW, "scroll-down"), d.summary(gamepad.REVIEW, "scroll-up"))
check("Scroll up and down come right after the answers", d.actions_in(gamepad.REVIEW)[:8]
      == ["show-answer", "again", "hard", "good", "easy", "scroll-up", "scroll-down", "undo"], d.actions_in(gamepad.REVIEW)[:8])
check("... every action once, Elsewhere as Kioku has it", sorted(d.actions_in(gamepad.REVIEW)) == sorted(a.id for a in gamepad.ACTIONS if gamepad.REVIEW in a.contexts)
      and d.actions_in(gamepad.OTHER)[0] == "undo")

# a finger on the list: it scrolls, and a tap opens the row under it
d.show()
QTest.qWait(50)
scrolling.scan(d)
rows, asked = d.lists[gamepad.REVIEW], []
d.edit = lambda context, action: asked.append(action)
view, x = rows.viewport(), 120
QTest.mousePress(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(x, 400))
for y in range(390, 90, -15):
    QTest.mouseMove(view, QPoint(x, y))
    QTest.qWait(8)
QTest.mouseRelease(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(x, 100))
glide = QScroller.scroller(view)
for _ in range(100):  # (a tap on a list that still glides stops it, as iOS's do)
    if glide.state() == QScroller.State.Inactive:
        break
    QTest.qWait(50)
check("Controls…: a finger scrolls the list", rows.verticalScrollBar().value() > 150 and not asked, rows.verticalScrollBar().value(), asked)
rows.verticalScrollBar().setValue(0)
at = rows.visualItemRect(rows.item(6)).center()
QTest.mouseClick(view, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
QTest.qWait(300)
check("... a tap opens Scroll down", asked == ["scroll-down"], asked)
d.close()



def fresh():
    """No controller has been touched yet."""
    padinput._pad = padinput._Pad()


# held, it goes on scrolling
padturn.install()
padinput._listen()
fresh()
s = upright()
pads, ran = gamepad.instance(), []
pads.run = ran.append
env.mw.state = "review"
pads.button("Down", True, "dpad:1")
QTest.qWait(700)
pads.button("Down", False, "dpad:1")
n = len(ran)
QTest.qWait(300)
check("↓ held scrolls on, and stops when let go", n >= 3 and set(ran) == {"scroll-down"} and len(ran) == n, ran)

# iOS's keyless presses: copies of what the controller reports, or all there is
BEGAN, ENDED = padinput.SELECTORS[0], padinput.SELECTORS[2]


def pressed(kind, own=None):
    ran.clear()
    if own:
        pads.button(own, True, "dpad:1")
    padinput._relay([kind], BEGAN)
    QTest.qWait(30)
    if own:
        pads.button(own, False, "dpad:1")
    padinput._relay([kind], ENDED)
    QTest.qWait(200)
    return list(ran)


check("a direction both report counts once", pressed("up", "Up") == ["scroll-up"], ran)
check("... and nothing stays held", not pads._held, pads._held)
fresh()
check("the controller says nothing of its D-pad: iOS's presses do", pressed("down") == ["scroll-down"] and pressed("up") == ["scroll-up"], ran)
check("... and nothing stays held", not pads._held, pads._held)
check("... its other presses are dropped as before", pressed("select") == [] and pressed("menu") == [])
fresh()
first = pressed("down", "Down")
check("the very first press, from both: once", first == ["scroll-down"], first)
fresh()
ran.clear()
for y in (1.0, 0.0):  # the left stick, as iOS may pass it on too
    pads.axes("left", 0.0, y)
    padinput._relay(["down"], BEGAN if y else ENDED)
    QTest.qWait(30)
QTest.qWait(200)
check("a flick of the left stick that both report: once", ran == ["scroll-down"] and not pads._held, (ran, pads._held))
QTest.qWait(450)
check("... and a D-pad only iOS reports still works after the stick", pressed("down") == ["scroll-down"], ran)

# --- -129: held with A at the top, → on the controller is up and ← is down -------------------------------------------------------------
import logging  # noqa: E402

HAND = {"Right": "up", "Left": "down", "Up": "left", "Down": "right"}  # on the controller: in the hand


def press(name, how):
    """One press as the controller, its left stick or only iOS reports it."""
    ran.clear()
    x, y = {"Right": (1.0, 0.0), "Left": (-1.0, 0.0), "Up": (0.0, -1.0), "Down": (0.0, 1.0)}[name]
    for on in (True, False):
        if how == "dpad":  # (each change tells of all four)
            for each in HAND:
                pads.button(each, on and each == name, "dpad:1")
        elif how == "press":
            padinput._relay([name.lower()], BEGAN if on else ENDED)
            QTest.qWait(120)
        else:
            pads.axes(how, x * on, y * on)
    return list(ran)


class Told(logging.Handler):
    lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


padinput.logger.addHandler(Told())
padinput.logger.setLevel(logging.INFO)
for held, wanted in ((False, lambda name: name.lower()), (True, HAND.get)):
    config.save({"pad_turned": held})
    where = "held with A at the top" if held else "held upright"
    for how in ("dpad", "left", "hat", "press"):
        fresh()
        env.mw.state = "review"
        got = {name: press(name, how) for name in HAND}
        check(f"{where}, {how}: a card scrolls by the hand", got == {n: ["scroll-" + wanted(n)] if wanted(n) in ("up", "down") else [] for n in HAND}, got)
        env.mw.state = "deckBrowser"
        fresh()
        got = {name: press(name, how) for name in HAND}
        check(f"{where}, {how}: ... and the deck list moves by it", got == {n: [wanted(n)] for n in HAND}, got)
        check("... nothing stays held", not pads._held and not padturn._down, pads._held, padturn._down)
env.mw.state = "review"
check("the answers' buttons are the same either way", [padturn.in_hand(b) for b in gamepad.BUTTON_NAMES if b not in HAND] == [b for b in gamepad.BUTTON_NAMES if b not in HAND])
check("kioku.log says what → is", any(line == "controller: first Right (Up as it is held), from dpad: scroll-up" for line in Told.lines), Told.lines)

pads.axes("right", 0.0, 0.3)  # (on its way: a stick, and not a D-pad sent as one, t145_padstick.py)
pads.axes("right", 0.0, 0.0)
speeds = {}
for name, (x, y) in {"Right": (1.0, 0.0), "Left": (-1.0, 0.0), "Up": (0.0, -1.0), "Down": (0.0, 1.0)}.items():
    pads.axes("right", x, y)
    speeds[name] = pads._scroll_speed
    pads.axes("right", 0.0, 0.0)
check("the right stick scrolls by the hand too", speeds == {"Right": -1.0, "Left": 1.0, "Up": 0, "Down": 0} and not pads._scroller.isActive(), speeds)

pads.button("Right", True, "dpad:1")
config.save({"pad_turned": False})
pads.button("Right", False, "dpad:1")
check("switched while one is down: it comes up all the same", not pads._held and not padturn._down and pads._repeat_button is None, pads._held)
config.save({"pad_turned": True})
ran.clear()
pads.axes("left", 1.0, 0.0)
config.save({"pad_turned": False})
for x in (0.9, 0.95, 1.0, 0.0):
    pads.axes("left", x, 0.0)
check("... a stick held through it goes on as one press", ran == ["scroll-up"] and not pads._held, ran, pads._held)
config.save({"pad_turned": True})

# scrolling put on → and ← by hand in -128, for a controller held turned
by_hand = with_these()
by_hand["review"].update({"scroll-up": ["Right"], "scroll-down": ["Left"]})
meta["kioku_custom_pad_scroll_upright"] = True  # (as -128 left it)
upright(by_hand)
pads = gamepad.instance()
pads.run = ran.append
got = {name: press(name, "dpad") for name in HAND}
check("scrolling set to → and ← by hand before: the top one scrolls up, the bottom one down",
      got == {"Right": ["scroll-up"], "Left": ["scroll-down"], "Up": [], "Down": []}, got)

# Kioku's own way from the press to the card
scripts = []
env.mw.web = type("Web", (), {"eval": lambda _self, js: scripts.append(js)})()
pads.run = pads.actions.run
for name in HAND:
    press(name, "dpad")
del env.mw.web
check("the card's page: → on the controller scrolls it up, ← down, the others nothing",
      len(scripts) == 2 and "innerHeight * -0.4" in scripts[0] and "innerHeight * 0.4" in scripts[1], scripts)

d = gamepad.ControlsDialog(env.mw, env.mw.pm)
picker = gamepad.ButtonPicker(d, d, gamepad.REVIEW, "scroll-up")
pads.button("Right", True, "dpad:1")
pads.button("Right", False, "dpad:1")
check("Controls… names it as it is held", picker.pressed.text() == "D-pad ↑" and picker.candidate() == "Up", picker.pressed.text())
picker.reject()
d.close()
env.mw.state = "deckBrowser"

print("FAILED: " + ", ".join(failed) if failed else "all passed")
sys.stdout.flush()
os._exit(bool(failed))
