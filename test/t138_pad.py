"""-138: the D-pad's two directions that don't scroll make a card's text larger and smaller while studying (input/padzoom.py,
padbindings.zoom_beside, review/cardtext.step): where they go among the owner's own buttons, what a stick that leans does, a button
held down, the controller held turned, the message that changes in place, Undo, how often the settings are written, All Changes off.

With Kioku's own gamepad.py; the place on the page in Chromium. Needs KIOKU_APP, KIOKU_REAL and Playwright (undo130).
"""
import copy
import dataclasses
import os
import random
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import aqt, b, check, col, done, ended, front, gamepad, gui_hooks, later, mw, press, said, undo  # noqa: E402

from aqt.qt import QApplication, QDialog  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom import config  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.input import padbindings, padinput, padturn, padzoom  # noqa: E402
from kioku.custom.review import cardtext  # noqa: E402
from kioku.custom.ui import toast  # noqa: E402

REVIEW, QUESTION, ANSWER = gamepad.REVIEW, gamepad.QUESTION, gamepad.ANSWER
IN, OUT = "kc-zoom-in", "kc-zoom-out"
CROSS = ("Up", "Down", "Left", "Right")
meta = mw.pm.meta
config.save({"pad_turned": False, "enabled": True, "card_zoom": 100})
STOCK, NAMES = copy.deepcopy(gamepad.DEFAULTS), [a.id for a in gamepad.ACTIONS]
padturn.install()
padinput._listen()


def kioku_as_it_comes():
    gamepad.ACTIONS[:] = [a for a in gamepad.ACTIONS if a.id in NAMES]
    for action in (IN, OUT):
        gamepad.ACTION_BY_ID.pop(action, None)
        gamepad.REPEATING.discard(action)
    gamepad.DEFAULTS.clear()
    gamepad.DEFAULTS.update(copy.deepcopy(STOCK))


def start(saved=None, again=False):
    """A start of the app: Kioku's own order first, then the kit's callbacks, as the hook has them."""
    kioku_as_it_comes()
    if not again:
        for key in (padbindings.ZOOM_KEY, padbindings.MENUS_KEY, padbindings.UNDO_KEY, gamepad.META_KEY):
            meta.pop(key, None)
        meta[padbindings.SCROLL_KEY] = True  # (seen to by an earlier version)
    if saved is not None:
        meta[gamepad.META_KEY] = saved
    gamepad._gamepads = gamepad.Gamepads()
    for step in (padzoom.register, padbindings.swap_menu_buttons, padbindings.scroll_upright, padbindings.undo_everywhere,
                 padbindings.zoom_beside):
        step()
    return gamepad._gamepads.settings


def with_these(**review):
    theirs = copy.deepcopy(STOCK)
    theirs[REVIEW].update({k.replace("_", "-"): v for k, v in review.items()})
    return {"version": gamepad.VERSION, "enabled": True, **theirs}


def does(s, *names):
    """What each button does on the question and on the answer; one word where it is the same."""
    out = {}
    for name in names or CROSS:
        both = [s.action_for(REVIEW, name, side) for side in (QUESTION, ANSWER)]
        out[name] = both[0] if both[0] == both[1] else tuple(both)
    return out


# --- where they go ------------------------------------------------------------------------------------------------------
USUAL = {"Up": "scroll-up", "Down": "scroll-down", "Left": OUT, "Right": IN}
s = start()
check("fresh: → zooms in, ← out, ↑ and ↓ scroll", does(s) == USUAL, does(s))
check("... each as one binding for both sides", (s.bindings[REVIEW][IN], s.bindings[REVIEW][OUT]) == (["Right"], ["Left"]), s.bindings[REVIEW])
check("... and it is what is stored", gamepad.load_settings(meta).bindings == s.bindings and meta.get(padbindings.ZOOM_KEY) is True)
check("elsewhere ← and → stay as they are", [s.action_for(gamepad.OTHER, n, gamepad.BOTH) for n in CROSS] == ["up", "down", "left", "right"])
check("every other button as Kioku has it", all(s.bindings[REVIEW][a] == STOCK[REVIEW][a] for a in STOCK[REVIEW]),
      {a: s.bindings[REVIEW][a] for a in STOCK[REVIEW] if s.bindings[REVIEW][a] != STOCK[REVIEW][a]})

s = start(with_these(scroll_up=["Right"], scroll_down=["Left"]))
check("scrolling is on → and ←: ↑ zooms in, ↓ out", does(s) == {"Up": IN, "Down": OUT, "Left": "scroll-down", "Right": "scroll-up"}, does(s))
s = start(with_these(scroll_up=["Up", "Right"], scroll_down=["Down", "Left"]))
check("all four scroll: they keep on, nothing zooms", does(s) == {"Up": "scroll-up", "Down": "scroll-down", "Left": "scroll-down",
                                                                "Right": "scroll-up"} and not s.bindings[REVIEW][IN], does(s))
s = start(with_these(scroll_up=[], scroll_down=["Left"]))
check("one scrolls sideways: the two of the other pair zoom", does(s) == {"Up": IN, "Down": OUT, "Left": "scroll-down", "Right": ""}, does(s))

s = start(with_these(undo=["Left"], replay=["Right", "R3"]))
check("← was Undo and no other button is: Undo goes to the first free one", does(s) == USUAL and s.bindings[REVIEW]["undo"] == ["L2"], s.bindings[REVIEW])
check("... and what has another button just leaves", s.bindings[REVIEW]["replay"] == ["R3"], s.bindings[REVIEW])
s = start(with_these(undo=["L1"], replay=["Left"], edit=["Right"], bury_card=["L2"], suspend_card=["R3"]))
check("two jobs, two free buttons", does(s) == USUAL and (s.bindings[REVIEW]["replay"], s.bindings[REVIEW]["edit"]) in ((["R2"], ["L3"]), (["L3"], ["R2"])),
      s.bindings[REVIEW])

import logging  # noqa: E402


class Told(logging.Handler):
    lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


padbindings.logger.addHandler(Told())
padbindings.logger.setLevel(logging.INFO)
full = with_these(replay=["Left"], bury_card=["L2"], suspend_card=["R2"], mark=["L3"], card_info=["R3"])
Told.lines.clear()
s = start(full)
check("nothing is free: it is left without a button", does(s) == USUAL and s.bindings[REVIEW]["replay"] == [], s.bindings[REVIEW])
check("... and the log says so", any("without a button" in line and gamepad.action_label("replay") in line for line in Told.lines), Told.lines)

s = start(with_these(undo=["L1"], replay=["Left@answer"]))
check("a job on the answer's half alone moves with that half", does(s) == USUAL and s.bindings[REVIEW]["replay"] == ["L2@answer"], s.bindings[REVIEW])
s = start(with_these(scroll_up=["Up@answer", "Right@question"], scroll_down=["Down@answer", "Left@question"]))
check("the question scrolls sideways, the answer upright: each its other two", does(s) == {
    "Up": (IN, "scroll-up"), "Down": (OUT, "scroll-down"), "Left": ("scroll-down", OUT), "Right": ("scroll-up", IN)}, does(s))

dice, wrong = random.Random(3), []
FOUR = ["L2", "R2", "L3", "R3"]
for _ in range(3000):
    kioku_as_it_comes()
    was = gamepad.Settings.from_dict(with_these())
    for _ in range(dice.randint(1, 7)):
        was.add(REVIEW, dice.choice(["undo", "replay", "edit", "scroll-up", "scroll-down", "good"]),
                dice.choice([*CROSS, *CROSS, *FOUR, "X"]) + dice.choice(["", "", "@question", "@answer"]))
    old = copy.deepcopy(was.bindings[REVIEW])
    s = start(was.to_dict())
    new, items = s.bindings[REVIEW], [i for of in s.bindings[REVIEW].values() for i in of]
    twice = any(gamepad.overlaps(x, y) for n, x in enumerate(items) for y in items[n + 1:])
    for side in (QUESTION, ANSWER):
        def on(bindings, wanted):
            return {i.partition("@")[0] for a, of in bindings.items() if a in wanted for i in of if gamepad.overlaps(i, i.partition("@")[0] + "@" + side)}
        scrolling = on(old, ("scroll-up", "scroll-down"))
        zooming = on(new, (IN, OUT)) & set(CROSS)
        room = [n for n in CROSS if n not in scrolling]
        pair = next((p for p in ({"Right", "Left"}, {"Up", "Down"}) if p <= set(room)), set(room) if len(room) == 2 else set())
        lost = [a for a in old if on(old, (a,)) and not on(new, (a,))]
        free = [n for n in FOUR if n not in on(new, new)]
        if twice or on(new, ("scroll-up", "scroll-down")) != scrolling or zooming != pair or (lost and len(free) > 1):
            wrong.append((side, old, new, lost, free))
check("3000 others by chance: scrolling stays, both of a pair zoom, no button has two jobs, no job is lost while one is free",
      not wrong, len(wrong), wrong[:1])

s = start()
s.add(REVIEW, "undo", "Left")
gamepad.save_settings(mw.pm, s)
s = start(again=True)
check("changed afterwards in Controls…: stays so", does(s)["Left"] == "undo" and s.bindings[REVIEW][OUT] == [], does(s))
d = gamepad.ControlsDialog(mw, mw.pm)
d._defaults()
check("Restore Defaults has them", (d.summary(REVIEW, IN), d.summary(REVIEW, OUT)) == ("D-pad →", "D-pad ←"), d.summary(REVIEW, IN))
check("... beside the scroll ones in the list", [a for a in d.actions_in(REVIEW)][:9] == ["show-answer", "again", "hard", "good", "easy", "scroll-up",
                                                                                      "scroll-down", IN, OUT], d.actions_in(REVIEW))
check("... with plain names", [gamepad.action_label(a) for a in (IN, OUT)] == ["Zoom in (larger text)", "Zoom out (smaller text)"])
check("... and not under Elsewhere", not {IN, OUT} & set(d.actions_in(gamepad.OTHER)))
d.close()

# --- All Changes off ------------------------------------------------------------------------------------------------------
s = start()
s.add(REVIEW, IN, "R3")  # (a button of the owner's own besides)
gamepad.save_settings(mw.pm, s)
config.save({"enabled": False})
s = start(again=True)
check("All Changes off: Kioku's own list, and ← and → do nothing", [a.id for a in gamepad.ACTIONS] == NAMES and does(s)["Left"] == does(s)["Right"] == "", does(s))
d = gamepad.ControlsDialog(mw, mw.pm)
check("... Controls… opens, without them", not {IN, OUT} & set(d.actions_in(REVIEW)))
d.settings.add(REVIEW, "replay", "Left")
d.save()
d.close()
config.save({"enabled": True})
s = start(again=True)
check("... a button changed meanwhile stays, the other zooms again", does(s, "Left", "Right", "R3") == {"Left": "replay", "Right": IN, "R3": IN}, does(s))
start(again=False)
config.save({"enabled": False})
d = gamepad.ControlsDialog(mw, mw.pm)
check("switched off in the running app: not in Controls… either", not {IN, OUT} & set(d.actions_in(REVIEW)))
d.close()
config.save({"enabled": True})

# --- the presses --------------------------------------------------------------------------------------------------------------
mw.state, mw.reviewer = "review", types.SimpleNamespace(state="question", web=None, bottom=types.SimpleNamespace(web=None))
ran = []


def fresh():
    padzoom._waiting.clear()
    padturn._down.clear()
    pads = gamepad._gamepads = gamepad.Gamepads()
    pads.run = ran.append
    ran.clear()
    return pads


def dpad(pads, *held):
    for each in CROSS:  # (each change tells of all four)
        pads.button(each, each in held, "dpad:1")


def lands():
    """What a thumb that comes down on two directions takes to close the other one, and a little more."""
    QTest.qWait(80)


start()
for turned, hand in ((False, {n: n for n in CROSS}), (True, {"Right": "Up", "Left": "Down", "Up": "Left", "Down": "Right"})):
    config.save({"pad_turned": turned})
    how = "held with A at the top" if turned else "held upright"
    for state in ("question", "answer"):
        mw.reviewer.state = state
        pads, got = fresh(), {}
        for each in CROSS:
            ran.clear()
            dpad(pads, each)
            dpad(pads)
            got[each] = ran[:]
        check(f"{how}, on the {state}: the D-pad by the hand", got == {n: [USUAL[hand[n]]] for n in CROSS}, got)
        for stick in ("left", "hat"):
            pads, got = fresh(), {}
            for each, (x, y) in {"Right": (1.0, 0.0), "Left": (-1.0, 0.0), "Up": (0.0, -1.0), "Down": (0.0, 1.0)}.items():
                ran.clear()
                pads.axes(stick, x, y)
                pads.axes(stick, 0.0, 0.0)
                got[each] = ran[:]
            check(f"... as a stick ({stick})", got == {n: [USUAL[hand[n]]] for n in CROSS}, got)
    # the stick is pushed along the card (in the hand: up), and leans
    pads = fresh()
    for lean in (0.0, .3, .55, .7, .55, .3):
        pads.axes("left", *((-.8, lean) if turned else (lean, -.8)))
        pads.axes("left", *((-.8, -lean) if turned else (-lean, -.8)))
    pads.axes("left", 0.0, 0.0)
    zooms = [a for a in ran if a in (IN, OUT)]
    check(f"{how}: a stick pushed to scroll that leans to a side doesn't zoom", not zooms and ran and not pads._held, ran)
    pads = fresh()  # (on its way it is far enough to the side first)
    for x, y in ((.45, -.35), (.55, -.45), (.6, -.8), (.1, -.9)):
        pads.axes("left", *((y, x) if turned else (x, y)))
    pads.axes("left", 0.0, 0.0)
    check("... nor one that goes there at a slant", ran == ["scroll-down" if turned else "scroll-up"], ran)
    pads = fresh()
    pads.axes("left", *((.3, .9) if turned else (.9, .3)))
    lands()  # (a direction that zooms waits a moment for one that scrolls)
    check("... pushed clearly to a side it does", ran == [IN], ran)
    pads.axes("left", 0.0, 0.0)
config.save({"pad_turned": False})

pads = fresh()
dpad(pads, "Up")
dpad(pads, "Up", "Right")
QTest.qWait(560)
check("a thumb that rolls from ↑ onto → scrolls on", set(ran) == {"scroll-up"} and len(ran) > 1, ran)
dpad(pads, "Right")
dpad(pads)
check("... and doesn't zoom as ↑ comes up first", IN not in ran and not pads._held and not padzoom._waiting, ran, pads._held)
dpad(pads, "Right")
lands()
check("... but the next press of → does", ran[-1] == IN, ran)
dpad(pads)

# a thumb that lands on two directions at once closes one of them a little sooner, or both in one report
wrong, short, alone = [], [], []
for turned, on_pad in ((False, {n: n for n in CROSS}), (True, {"Up": "Right", "Right": "Down", "Down": "Left", "Left": "Up"})):
    config.save({"pad_turned": turned})
    for scroll, side in ((a, z) for a in ("Up", "Down") for z in ("Left", "Right")):
        both = on_pad[scroll], on_pad[side]
        for first in ((), both[:1], both[1:]):
            for held, into in ((520, wrong), (4, short)):  # (held, or let go before the wait is over)
                pads = fresh()
                if first:
                    dpad(pads, *first)
                    QTest.qWait(8)
                dpad(pads, *both)
                QTest.qWait(held)
                dpad(pads)
                lands()
                if set(ran) != {USUAL[scroll]} or pads._held or padzoom._waiting:
                    into.append((turned, scroll, side, first, ran[:]))
        pads = fresh()
        dpad(pads, on_pad[side])
        dpad(pads)
        at_once = ran[:]
        lands()
        if not at_once == ran == [USUAL[side]]:
            alone.append((turned, side, at_once, ran[:]))
config.save({"pad_turned": False})
check("a thumb that lands on two directions, in one report or 8 ms apart, only scrolls, in both holds", not wrong, len(wrong), wrong[:3])
check("... a short tap on both too", not short, len(short), short[:3])
check("... and a short tap on one that zooms isn't lost", not alone, alone[:3])
# the same from a controller whose D-pad comes as the left stick, and from a stick that starts to the side: the lean is taken out of the next
# report, and that isn't the side let go
wrong, tapped = [], []
for turned in (False, True):
    config.save({"pad_turned": turned})
    for scroll, side in ((a, z) for a in (-1, 1) for z in (-1, 1)):
        def at(x, y, turned=turned):
            return (-y, x) if turned else (x, y)

        does_scroll = "scroll-up" if scroll < 0 else "scroll-down"
        for way in ([(side, 0), (side, scroll)], [(side, 0), (side, scroll), (0, scroll)], [(.3 * side, .1 * scroll), (.6 * side, .2 * scroll), (.7 * side, .6 * scroll), (.6 * side, .8 * scroll)],
                    [(side, scroll)], [(0, scroll), (side, scroll)]):
            pads = fresh()
            for x, y in way:
                pads.axes("left", *at(x, y))
                QTest.qWait(8)
            lands()
            pads.axes("left", 0.0, 0.0)
            lands()
            if set(ran) != {does_scroll} or pads._held or padzoom._landing or padzoom._waiting:
                wrong.append((turned, scroll, side, way, ran[:]))
        pads = fresh()
        pads.axes("left", *at(side, 0))
        QTest.qWait(8)
        pads.axes("left", 0.0, 0.0)
        if len(ran) != 1 or ran[0] not in (IN, OUT):
            tapped.append((turned, side, ran[:]))
config.save({"pad_turned": False})
check("... nor does it zoom as a stick that reports the side first", not wrong, len(wrong), wrong[:3])
check("... a tap to the side does", not tapped, tapped[:3])
pads = fresh()
dpad(pads, "Right")
pads.connected("1", "Pad", False)
QTest.qWait(600)
check("a controller that goes just then doesn't zoom on by itself", ran == [] and not pads._held, ran, pads._held)
dpad(pads, "Right")
dpad(pads)
check("... and once it is back → zooms again", ran == [IN], ran)

pads = fresh()
dpad(pads, "Right")
QTest.qWait(750)
dpad(pads)
n = len(ran)
QTest.qWait(250)
check("→ held goes on, and stops when let go", n >= 3 and set(ran) == {IN} and len(ran) == n, ran)

# a menu, Browse and its preview, the deck list
for what, window, state in (("a menu or another window (Browse's preview) in front", QDialog(), "review"), ("the deck list", mw, "deckBrowser")):
    front[0], mw.state = window, state
    pads = fresh()
    dpad(pads, "Right")
    dpad(pads, "Left")
    dpad(pads)
    check(f"{what}: ← and → as they were", ran == ["right", "left"], ran)
front[0], mw.state = mw, "review"

# --- what a press does ------------------------------------------------------------------------------------------------------------
undo.forget()
told, writes, messages = [], [], []
real_execute = mw.pm.db.execute
mw.reviewer.web = types.SimpleNamespace(eval=told.append)


class Db:
    def __getattr__(self, name):
        return getattr(kept_db, name)

    def execute(self, *args):
        writes.append(args[0])
        return kept_db.execute(*args)


kept_db, mw.pm.db = mw.pm.db, Db()
now = QApplication.instance()
aqt.utils.closeTooltip()


def message():
    label = aqt.utils._tooltipLabel
    return label.text() if label is not None and label.isVisible() else ""


def shown():
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, toast.Toast) and w.isVisible()]


# (undo130 stands in for aqt.utils.tooltip; here the kit's own message is wanted)
stand_in, aqt.utils.tooltip = aqt.utils.tooltip, lambda msg, period=3000, parent=None, **k: toast.tooltip(msg, period, parent, **k)
mw.progress = types.SimpleNamespace(timer=lambda ms, f, repeat, requiresCollection=True, parent=None: timer(ms, f, parent))


def timer(ms, func, parent):
    from aqt.qt import QTimer

    t = QTimer(parent if hasattr(parent, "winId") else None)
    t.setSingleShot(True)
    t.timeout.connect(func)
    t.start(ms)
    return t


pads = gamepad._gamepads = gamepad.Gamepads()
dpad(pads, "Right")
dpad(pads)
check("one press: a step larger", cardtext.size() == 110 and told[-1].rstrip().endswith("(1.1);"), cardtext.size(), told[-1:])
check("... the size is said", message() == "Text Size 110%", message())
first = aqt.utils._tooltipLabel
dpad(pads, "Right")
QTest.qWait(400 + 6 * 110)
dpad(pads)
grown = cardtext.size()
check("held down it grows on", 150 <= grown <= 200, grown)
check("... in one message that changes in place", shown() == [first] and message() == f"Text Size {grown}%", len(shown()), message())
check("... and nothing is written meanwhile", writes == [], len(writes))
QTest.qWait(cardtext.REST_MS + 150)
check("... once it rests", len(writes) == 1, len(writes))
check("... then the message goes", (QTest.qWait(cardtext.SAID_MS + toast.FADE_OUT_MS + 200), message())[1] == "", message())
aqt.utils.tooltip = stand_in
got = press()
check("Undo takes all of it back at once", got[0] == ["Text Size undone"] and cardtext.size() == 100, got, cardtext.size())
check("... and then nothing of it is left", press() == (["Nothing to undo"], []) or not said, said)

aqt.utils.tooltip = lambda msg, period=3000, parent=None, **k: toast.tooltip(msg, period, parent, **k)
undo.forget()
dpad(pads, "Left")
dpad(pads)
ended(col.set_config("x", 7))
ended(col.decks.add_normal_deck_with_name("Peaks"))
check("a step not written down yet is older than what came after it", isinstance(undo._s.order[-1], undo.Step), undo._s.order)
check("... and Undo can take it back all the same", undo.newest() is None and len(undo._s.order) == 2, undo._s.order)
undo.forget()

config.save({"card_zoom": cardtext.HIGH - 10})
writes.clear()
told.clear()
for _ in range(4):
    dpad(pads, "Right")
    dpad(pads)
check("the end is said", cardtext.size() == cardtext.HIGH and message() == f"Text Size {cardtext.HIGH}%  ·  Largest", message())
check("... and past it nothing is done", len(told) == 1, len(told))
config.save({"card_zoom": cardtext.LOW + 10})
for _ in range(3):
    dpad(pads, "Left")
    dpad(pads)
check("... at the small end too", cardtext.size() == cardtext.LOW and message() == f"Text Size {cardtext.LOW}%  ·  Smallest", message())
one = shown()
dpad(pads, "Right")
dpad(pads)
check("... still one message, no narrower", shown() == one and one[0].width() >= one[0].widest > 0, len(shown()))
writes.clear()
cardtext._app_state(None)
check("Kioku leaves the front in between: written at once", len(writes) == 1 and not cardtext._rest.isActive(), len(writes))
cardtext._app_state(None)
check("... and only once", len(writes) == 1, len(writes))

config.save({"ios_toasts": False})
plain = []
toast._anki = lambda msg, *a: plain.append(msg)
aqt.utils.closeTooltip()
dpad(pads, "Right")
dpad(pads)
check("with Anki's own messages it is one of those", plain == [f"Text Size {cardtext.size()}%"], plain)
config.save({"ios_toasts": True, "enabled": False})
was, n = cardtext.size(), len(told)
dpad(pads, "Right")
dpad(pads)
check("All Changes switched off in a review: the press does nothing", cardtext.size() == was and len(told) == n)
config.save({"enabled": True, "card_zoom": 100})
aqt.utils.tooltip = stand_in
aqt.utils.closeTooltip()

# --- what Settings says ---------------------------------------------------------------------------------------------------------------
class Page:
    """Settings › Gestures without its rows: the notes."""

    def __init__(self):
        self.notes, self.nav = [], None

    def note(self, text):
        self.notes.append(text)

    def __getattr__(self, _name):
        return lambda *_a, **_k: self


def note():
    from kioku.custom.settings.pages import fingers

    page = Page()
    fingers.gestures(page, page)
    return next((n for n in page.notes if "controller" in n), "")


# (in words: → is the controller's own arrow in the same note, and is up in the hand of one held on its side)
start()
for turned in (False, True):
    config.save({"pad_turned": turned})
    check("Settings says what the D-pad does, in either hold" if turned else "Settings says what the D-pad does",
          padzoom.told() == "While you study, up and down on the D-pad scroll the card, and right and left make its text larger and smaller, "
          "as you hold it. ", padzoom.told())
    check("... and no arrow in that note means two things", note().count("→") == note().count("←") == 1 and "↑" not in note() and "↓" not in note()
          and padzoom.told() in note(), note())
config.save({"pad_turned": False})
start(with_these(scroll_up=["Right"], scroll_down=["Left"]))
check("... the other way round where it is", "right and left on the D-pad scroll the card, and up and down make" in padzoom.told(), padzoom.told())
start(with_these(scroll_up=["Up", "Right"], scroll_down=["Down", "Left"]))
check("... and nothing that isn't so", padzoom.told() == "" and "D-pad" not in note(), padzoom.told(), note())
start()

# --- the place on the page ---------------------------------------------------------------------------------------------------------------
import web94  # noqa: E402

PAGE = """<!doctype html><meta name=viewport content="width=device-width"><style>body { margin: 20px; font: 20px sans-serif; }</style>
<div id=qa style="zoom: 1"><p id=a></p><img id=pic width=300 height=700 style="background: #ccc"><p id=b></p></div>
<script>for (const [id, n] of [["a", 400], ["b", 900]]) document.getElementById(id).innerHTML =
  Array.from({length: n}, (_, i) => "<span>" + id + i + "</span> river lake").join(" ");</script>"""


def to(page, z):
    page.evaluate(assets.load("review/cardtext.js", ZOOM=z))


page = web94.browser().new_page(viewport={"width": 393, "height": 852})
page.set_content(PAGE)
top = page.evaluate("() => { scrollTo(0, 0); return scrollY; }")
to(page, 1.5)
check("at the top of a card nothing scrolls", page.evaluate("scrollY") == top == 0)
to(page, 1)
for where, y in (("in the text", 1500), ("on a picture", 0), ("far down", 9000)):
    if not y:
        y = page.evaluate("() => { const r = document.getElementById('pic').getBoundingClientRect(); return Math.round(scrollY + r.top - 100); }")
    page.evaluate("y => scrollTo(0, y)", y)
    mark = page.evaluate("""() => { const y = innerHeight * .4, c = document.caretRangeFromPoint(innerWidth / 2, y);
      const n = c.startContainer; const e = n.nodeType === 3 ? n.parentNode : document.elementFromPoint(innerWidth / 2, y);
      window.mark = n.nodeType === 3 ? (() => { const r = document.createRange(); const o = Math.min(c.startOffset, n.length - 1);
        r.setStart(n, o); r.setEnd(n, o + 1); return () => r.getBoundingClientRect().top; })()
        : (() => { const r = e.getBoundingClientRect(), f = (y - r.top) / r.height; return () => { const s = e.getBoundingClientRect(); return s.top + f * s.height; }; })();
      return window.mark(); }""")
    far = 0
    for z in (1.1, 1.2, 1.3, 1.4, 1.3, 1.2, 1.1, 1, .9, .8):
        to(page, z)
        far = max(far, abs(page.evaluate("window.mark()") - mark))
    check(f"{where}: the line in the middle stays where it is", far < 45, far)
    to(page, 1)
page.set_content("<!doctype html><p>no card here</p>")
to(page, 1.2)
check("a page without a card: no error", page.evaluate("document.documentElement.style.getPropertyValue('--kc-zoom')") == "1.2")
page.close()

done()
