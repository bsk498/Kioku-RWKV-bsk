"""-145: a controller without sticks that reports its D-pad as the right stick (input/padstick.py). Kioku scrolls with that one and
hears nothing else of it: the zoom did nothing and Controls… didn't take a press. Here the reports are those of such a D-pad, with
Kioku's own Controls windows, held turned and upright; then a real right stick, which stays as Kioku has it. Needs KIOKU_APP,
KIOKU_REAL and Playwright (undo130).
"""
import logging
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import app, b, check, done, front, gamepad, mw  # noqa: E402

from aqt.qt import QDialog  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.config import save, settings  # noqa: E402
from kioku.custom.input import padbindings, padinput, padturn, padzoom  # noqa: E402

try:
    from kioku.custom.input import padstick
except ImportError:  # (the kit before: what this is about)
    padstick = None

save({"pad_turned": False, "enabled": True, "card_zoom": 100})
padzoom.install(), padturn.install(), padinput._listen()
if padstick is not None:
    padstick.install()
padzoom.register()
padbindings.scroll_upright(), padbindings.zoom_beside(), padbindings.zoom_again()

lines = []
told = logging.Handler()
told.emit = lambda record: lines.append(record.getMessage())
logging.getLogger("kioku.custom.input").addHandler(told)
logging.getLogger("kioku.custom.input").setLevel(logging.INFO)

AT = {"Right": (1.0, 0.0), "Left": (-1.0, 0.0), "Up": (0.0, -1.0), "Down": (0.0, 1.0)}  # (down is +, as Kioku's own reader has it)
HAND = {"Right": "Up", "Down": "Right", "Left": "Down", "Up": "Left"}  # held with A at the top
REVIEW = gamepad.REVIEW
mw.state, mw.reviewer = "review", types.SimpleNamespace(state="question", web=None, bottom=types.SimpleNamespace(web=None))
ran, scrolled, moved = [], [], []
pads = None


def connected(real_run=False):
    """A controller that has just been connected; what it does is noted down."""
    global pads
    pads = gamepad._gamepads = gamepad.Gamepads()
    pads.connected("1", "Pad", True)
    for noted in (ran, scrolled, moved, lines):
        noted.clear()
    pads.actions.scroll = lambda pages, smooth=True: ran.append(f"step {pages}")
    pads.actions.scroll_pixels = scrolled.append
    pads.actions.deck = moved.append
    return pads


def push(x, y, wait=120):
    pads.axes("right", x, y)
    QTest.qWait(wait)


def press(name, wait=120):
    push(*AT[name], wait)
    push(0.0, 0.0, 10)


# --- while studying ---------------------------------------------------------------------------------------------------------
for turned in (True, False):
    save({"pad_turned": turned, "card_zoom": 100})
    held = "held with A at the top" if turned else "held upright"
    as_held = {(HAND.get(n) if turned else n): n for n in AT}  # in the hand: on the controller
    connected()
    press(as_held["Up"])
    check(f"{held}: up scrolls the card up, evenly as the right stick does", scrolled and all(s < 0 for s in scrolled) and not ran, scrolled, ran)
    check("... and stops as it is let go", not pads._scroller.isActive() and pads._scroll_speed == 0)
    scrolled.clear()
    press(as_held["Down"])
    check("... down scrolls down", scrolled and all(s > 0 for s in scrolled) and not ran, scrolled, ran)
    scrolled.clear()
    press(as_held["Right"])
    larger = settings()["card_zoom"]
    press(as_held["Left"]), press(as_held["Left"])
    check("... right makes the text larger, left smaller", larger > 100 > settings()["card_zoom"] and not scrolled, larger, settings()["card_zoom"])
    save({"card_zoom": 100})
    push(*AT[as_held["Right"]], 900)
    push(0.0, 0.0, 10)
    check("... held down it goes on", settings()["card_zoom"] > larger, settings()["card_zoom"])
    save({"card_zoom": 100})
    a, c = AT[as_held["Down"]], AT[as_held["Right"]]
    push(*a)
    push(a[0] + c[0], a[1] + c[1])
    push(*a)
    check("... a thumb that rolls onto right while it scrolls: no zoom, and it scrolls on", settings()["card_zoom"] == 100
          and pads._scroller.isActive(), settings()["card_zoom"])
    push(0.0, 0.0)
    check("nothing stays held", not pads._held and not padturn._down and not pads._scroller.isActive(), pads._held, padturn._down)

# --- Controls… ----------------------------------------------------------------------------------------------------------------
for turned in (True, False):
    save({"pad_turned": turned})
    connected()
    controls = gamepad.ControlsDialog(mw, mw.pm)
    controls.pads = pads
    bindings = gamepad.BindingsDialog(controls, REVIEW, "replay")
    got = {}
    for name in AT:
        picker = gamepad.ButtonPicker(bindings, controls, REVIEW, "replay")
        press(name, 10)
        got[name] = picker.button_name
        picker.reject()
    check(f"Controls… hears all four{', as they are held' if turned else ''}", got == (HAND if turned else {n: n for n in AT}), got)
    check("... the card behind it stays", not scrolled and not ran and not pads._scroller.isActive(), scrolled, ran)
picker = gamepad.ButtonPicker(bindings, controls, REVIEW, "replay")
press("Left", 10)
picker._ok()
controls.settings.add(REVIEW, "replay", picker.chosen)
controls.save()
check("... and the button that is chosen so does its job", pads.settings.action_for(REVIEW, "Left", gamepad.QUESTION) == "replay")
controls.settings.remove(REVIEW, "replay", picker.chosen)
controls.settings.add(REVIEW, "kc-zoom-out", "Left")
controls.save()
bindings.close(), controls.close()

# --- elsewhere ------------------------------------------------------------------------------------------------------------------
save({"pad_turned": False})
connected()
mw.state = "deckBrowser"
for name in AT:
    press(name, 10)
check("the deck list: it goes from deck to deck", moved == ["right", "left", "up", "down"] and not scrolled, moved, scrolled)
keys = []
window = QDialog(mw)
window.keyPressEvent = lambda e: keys.append(e.key())
window.show()
front[0] = window
press("Down", 10)
check("a window or a menu: as the arrow keys", keys == [0x01000015], keys)
front[0] = mw
window.close()
mw.state = "review"

# --- a real right stick ------------------------------------------------------------------------------------------------------------
connected()
save({"card_zoom": 100})
for y in (0.08, 0.3, 0.7, 1.0, 1.0, 0.96):
    push(0.02, y, 20)
push(0.02, 1.0)
check("a stick that is pushed down scrolls, as Kioku has it", scrolled and all(s > 0 for s in scrolled) and not ran, scrolled, ran)
for x, y in ((0.3, 0.1), (1.0, 0.0), (1.0, 0.0), (0.4, 0.0), (0.0, 0.0), (1.0, 0.0)):
    push(x, y)
check("... to a side it does nothing, also as fast as a button", settings()["card_zoom"] == 100 and not pads._held, settings()["card_zoom"])
push(0.0, 0.0)
controls = gamepad.ControlsDialog(mw, mw.pm)
controls.pads = pads
picker = gamepad.ButtonPicker(controls, controls, REVIEW, "replay")
press("Up", 10)
check("... and Controls… leaves it out", picker.button_name is None, picker.button_name)
picker.reject(), controls.close()
connected()
push(0.6, 0.0, 15)
push(0.9, 0.0, 15)
push(1.0, 0.0)
push(0.3, 0.0, 15)
push(0.0, 0.0)
check("a stick pushed aside so fast that it is there at once: seen by the next report, no zoom", settings()["card_zoom"] == 100
      and not pads._held, settings()["card_zoom"])
if padstick is not None:
    said = [line for line in lines if "right stick" in line]
    check("the log says how it is taken", len(said) == 2 and "a D-pad (0.60" in said[0] and "a stick (0.90" in said[1], said)
    connected()
    press("Right")
    check("another controller is looked at anew", settings()["card_zoom"] > 100, settings()["card_zoom"])
mw.state = "deckBrowser"
connected()
padinput._pad.dpad = False
for y in (0.6, 1.0, 0.4, 0.0):
    push(0.0, y, 15)
QTest.qWait(80)
check("... nor does it press a button meanwhile", moved == [], moved)
padinput._pad.own_at.clear()
padinput._relay(["down"], b"pressesBegan:withEvent:")
QTest.qWait(160)
check("... and a D-pad that only iOS tells of is still heard", ("press", "Down") in pads._held, pads._held)
padinput._relay(["down"], b"pressesEnded:withEvent:")
QTest.qWait(160)
connected()
press("Down", 15)
check("a D-pad's first press counts, however short", moved == ["down"], moved)

# --- while it is held ----------------------------------------------------------------------------------------------------------------
for what in ("another controller connects", "All Changes goes off"):
    for state, name in (("deckBrowser", "Down"), ("review", "Right"), ("review", "Down")):
        mw.state = state
        connected()
        save({"card_zoom": 100})
        push(*AT[name], 80)
        pads.connected("2", "Other", True) if what.startswith("another") else save({"enabled": False})
        push(0.0, 0.0)
        for noted in (ran, scrolled, moved):
            noted.clear()
        zoom = settings()["card_zoom"]
        QTest.qWait(700)
        check(f"{name} held ({state}) as {what}: it ends when it is let go", not pads._held and not pads._scroller.isActive()
              and not ran and not scrolled and not moved and settings()["card_zoom"] == zoom, pads._held, ran, scrolled, moved, settings()["card_zoom"])
        pads.button("Down", True, "left"), pads.button("Down", False, "left")
        check("... and the left stick's directions go on", state == "deckBrowser" or ran, ran)
        save({"enabled": True})
mw.state = "review"

# --- All Changes off ---------------------------------------------------------------------------------------------------------------
save({"enabled": False, "card_zoom": 100})
connected()
press("Down")
check("All Changes off: Kioku's own right stick", scrolled and not ran and not pads._held, scrolled, ran)
app.processEvents()
done()
