"""-144: the zoom on the D-pad follows scrolling (input/padbindings.py). Scrolling put on other directions in Controls… took them
from the zoom, and the two that were free then did nothing. Here with Kioku's own Controls window, by its steps: one button at a
time; a D-pad left so by an earlier version; the row in Settings › Gestures with real taps, and its Undo. Needs KIOKU_APP, KIOKU_REAL
and Playwright (undo130).
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import b, check, done, gamepad, mw, press, undo  # noqa: E402

from kioku.custom.config import save  # noqa: E402
from kioku.custom.input import padbindings, padzoom  # noqa: E402

REVIEW, CROSS = gamepad.REVIEW, ("Up", "Down", "Left", "Right")
IN, OUT, UP, DOWN = "kc-zoom-in", "kc-zoom-out", "scroll-up", "scroll-down"
meta = mw.pm.meta
save({"pad_turned": False})
padbindings.install()
padzoom.register()


def start(*keep):
    for key in {padbindings.ZOOM_KEY, padbindings.ZOOM_AGAIN_KEY, padbindings.MOVES_KEY, gamepad.META_KEY} - set(keep):
        meta.pop(key, None)
    gamepad._gamepads = gamepad._gamepads or gamepad.Gamepads()
    padbindings.zoom_beside()
    padbindings.zoom_again()


def does():
    s, out = gamepad.load_settings(meta), {}
    for name in CROSS:
        both = [s.action_for(REVIEW, name, side) for side in (gamepad.QUESTION, gamepad.ANSWER)]
        out[name] = both[0] if both[0] == both[1] else tuple(both)
    return out


def controls(*steps):
    d = gamepad.ControlsDialog(mw, mw.pm)
    for what, action, item in steps:
        getattr(d.settings, what)(REVIEW, action, item)
        d.save()
    d.close()


UPRIGHT = {"Up": UP, "Down": DOWN, "Left": OUT, "Right": IN}
SIDEWAYS = {"Up": IN, "Down": OUT, "Left": DOWN, "Right": UP}
start()
check("at first: up and down scroll, the others zoom", does() == UPRIGHT, does())

# --- scrolling moved in Controls…, in each order of its steps
add, take = [("add", UP, "Right"), ("add", DOWN, "Left")], [("remove", UP, "Up"), ("remove", DOWN, "Down")]
for name, steps in {"added, then taken": add + take, "taken, then added": take + add, "one after the other": [add[0], take[0], add[1], take[1]]}.items():
    start()
    controls(*steps)
    check(f"scrolling moved to the sides ({name}): up and down zoom", does() == SIDEWAYS, does())
    check("... each one binding, and nothing is waiting", gamepad.load_settings(meta).bindings[REVIEW][IN] == ["Up"] and padbindings.MOVES_KEY not in meta,
          gamepad.load_settings(meta).bindings[REVIEW])
controls(("add", UP, "Up"), ("add", DOWN, "Down"), ("remove", UP, "Right"), ("remove", DOWN, "Left"))
check("... and back", does() == UPRIGHT, does())
start()
controls(*add)
check("all four scroll: the zoom waits", does() == {"Up": UP, "Down": DOWN, "Left": DOWN, "Right": UP} and meta.get(padbindings.MOVES_KEY), does())
controls(*take)
check("... also until Controls… is opened again", does() == SIDEWAYS, does())
start()
controls(("add", UP, "Right@answer"), ("add", DOWN, "Left@answer"), ("remove", UP, "Up"), ("remove", DOWN, "Down"), ("add", UP, "Up@question"),
         ("add", DOWN, "Down@question"))
check("moved on the answer alone", does() == {"Up": (UP, IN), "Down": (DOWN, OUT), "Left": (OUT, DOWN), "Right": (IN, UP)}, does())

# --- what is the owner's own stays
start()
controls(("remove", IN, "Right"), ("remove", OUT, "Left"))
check("the zoom taken off by hand: stays off", does()["Left"] == does()["Right"] == "", does())
start(padbindings.ZOOM_KEY, padbindings.ZOOM_AGAIN_KEY, gamepad.META_KEY)
check("... after the next start too", does()["Left"] == does()["Right"] == "", does())
start()
controls(("add", "undo", "Right"))
check("another job on a direction that zoomed stays there", does() == {**UPRIGHT, "Right": "undo"}, does())
start()
controls(("add", "replay", "Up"), ("add", "edit", "Down"), *add)
check("scrolling takes the zoom's while the others have jobs: those stay", does() == {"Up": "replay", "Down": "edit", "Left": DOWN, "Right": UP}, does())

# --- as an earlier version left it
start()
s = gamepad.load_settings(meta)
for what, action, item in add + take:
    getattr(s, what)(REVIEW, action, item)
gamepad.save_settings(mw.pm, s)
check("(up to -143: two that do nothing)", does() == {**SIDEWAYS, "Up": "", "Down": ""}, does())
start(padbindings.ZOOM_KEY, gamepad.META_KEY)
check("the first start of this version: they zoom", does() == SIDEWAYS, does())
check("... on the controller too", gamepad._gamepads.settings.action_for(REVIEW, "Up", gamepad.QUESTION) == IN)

# --- the row in Settings
start()
controls(*add)
b.open()
b.tap("Gestures")
row = b.row("D-pad Scrolls With")


def shown():
    return row.locator(".pick > span").inner_text()


def pick(label):
    row.locator("select").select_option(label=label)
    b.settle()


check("all four scroll: the row says Custom", shown() == "Custom", shown())
had = copy.deepcopy(gamepad.load_settings(meta).bindings)
pick("Up and Down")
check("Up and Down: those scroll, the sides zoom", does() == UPRIGHT and shown() == "Up and Down", does(), shown())
undo.look_again()
check("... Undo takes it back, and the row shows it", press()[0] == ["D-pad Scrolls With undone"] and gamepad.load_settings(meta).bindings == had
      and shown() == "Custom", does(), shown())
pick("Left and Right")
check("Left and Right: the other way", does() == SIDEWAYS and shown() == "Left and Right", does(), shown())
pick("Custom")
check("Custom isn't something to choose: nothing changes, and the row says what is so", does() == SIDEWAYS and shown() == "Left and Right", shown())
controls(("add", "undo", "Up"), ("remove", "undo", "L1"), ("add", UP, "L2"))
pick("Up and Down")
s = gamepad.load_settings(meta).bindings[REVIEW]
check("a job that was on the D-pad goes to a free button, scrolling on another button stays", does() == UPRIGHT and s["undo"] == ["R2"] and "L2" in s[UP], s)
check("nothing failed", not b.host.web.errors, b.host.web.errors)
done()
