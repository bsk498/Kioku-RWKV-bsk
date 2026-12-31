"""-70 review screen: per card the kit asks Anki's engine for nothing it already has
(the bar's settings read once while a side is drawn, the Undo capsule's interval kept
from the buttons and its names once per language), sends the bar's settings only when
they differ, sends no script for the card's colour (the review page says it itself),
and starts no timer; the bar's tick runs only for what shows; in landscape the buttons
keep their outer rounding; scrolls and idle taps end before any style look-up; a
capsule message gives way to the Undo capsule and keeps inside the safe area; a
sound's end check isn't worked out twice; the ⋯ text size rows carry their symbols;
the kit's own edge swipe stays on in landscape; the settings preview drawn at the
bar's own scale, in its colours. Needs KIOKU_APP and KIOKU_REAL (ui39) and Playwright.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_review.py
"""
import asyncio
import collections
import json
import os
import re
import sys
import time
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pageparts  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("card_ahead", bar_style="classic")  # (card_ahead: one timer an answer, t84_more.py)

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={"keep_awake": False, "awake_review": True, "feedback_ticks": True})
from kioku import custom  # noqa: E402
from kioku.custom.bars import barpages, barstyle
from kioku.custom.input import gestures, landscape
from kioku.custom.review import askonce, awake, bottombar, cardedge, cardpage, cardtext, moremenu, undotoast
from kioku.custom.system import soundend
from kioku.custom.ui import look, menuplace, toast
import aqt  # noqa: E402
import aqt.utils  # noqa: E402
import anki._backend  # noqa: E402
import anki.lang  # noqa: E402
from anki.cards import Card  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QElapsedTimer, QMenu, QPointF, QRect, QRectF, QTimer  # noqa: E402
from aqt.reviewer import Reviewer, V3CardInfo  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

W, H = ui39.W, ui39.H


def setting(**kw):
    custom.config.save(kw)


# =============================================================================================
# 1. per card: the kit's part of a question, an answer and a tap of a button
# =============================================================================================
col = env.mw.col
model = col.models.by_name("Basic")
did = col.decks.id("Test")
col.decks.set_current(did)
for i in range(8):
    note = col.new_note(model)
    note["Front"], note["Back"] = f"q{i}", f"a{i}"
    col.add_note(note, did)


class Web:
    def __init__(self):
        self.calls = []

    def eval(self, js):
        self.calls.append(js)

    def evalWithCallback(self, js, cb):
        self.calls.append(js)

    def page(self):
        return types.SimpleNamespace(setBackgroundColor=lambda c: None)

    def isVisible(self):
        return True

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None


web, bottom = Web(), Web()
env.mw.web, env.mw.bottomWeb = web, bottom
env.mw.state = "review"

engine = collections.Counter()
real_run = anki._backend.RustBackend._run_command


def run_command(self, service, method, data):
    engine[(service, method)] += 1
    return real_run(self, service, method, data)


timers = collections.Counter()
real_single, real_start = QTimer.singleShot, QTimer.start
# (put back as they were: sip's methods read off the class no longer bind to an instance)
raw_single, raw_start = vars(QTimer)["singleShot"], vars(QTimer)["start"]


def single_shot(*a, **k):
    timers["singleShot"] += 1
    return real_single(*a, **k)


def timer_start(self, *a):
    timers["start"] += 1
    return real_start(self, *a)


LABELS = ["<10m", "1d", "3d", "8d"]


def describe(states):
    engine[("describe", 0)] += 1
    return list(LABELS)


col.sched.describe_next_states = describe  # (the stock engine can't work out the fork's states)


def fresh_reviewer():
    # (the stock Linux engine can't parse the fork's QueuedCards: the V3 info by hand)
    from anki.scheduler.v3 import QueuedCards, SchedulingContext, SchedulingStates

    cid = col.find_cards("deck:Test")[0]
    card = Card(col, cid)
    qc = QueuedCards(new_count=12, learning_count=3, review_count=148)
    top = qc.cards.add()
    top.card.CopyFrom(card._to_backend_card())
    top.queue = QueuedCards.NEW
    rev = Reviewer.__new__(Reviewer)
    rev.mw = env.mw
    rev.web = web
    rev.bottom = types.SimpleNamespace(web=bottom)
    rev._v3 = V3CardInfo(queued_cards=qc, states=SchedulingStates(), context=SchedulingContext())
    rev.card = card
    rev.card.start_timer()
    rev.state = "question"
    rev._state_mutation = None
    rev._scheduling_states_pending = False
    rev._review_card_generation = 1
    rev._rwkv_remaining_count_override = None
    rev._desired_retention_override = None
    rev.auto_advance_enabled = False
    rev._ensure_scheduling_states_ready = lambda reason: True
    return rev


rev = fresh_reviewer()
env.mw.reviewer = rev
gui_hooks.state_did_change("review", "overview")


def kit_only(hook):
    return [h for h in hook._hooks
            if (getattr(getattr(h, "fn", h), "__module__", "") or "").startswith("kioku.custom")]


def anki_own(f, name):
    """Anki's method under the kit's wrappers (several may wrap one)."""
    while f.__globals__["__name__"].startswith("kioku.custom"):  # (functools.wraps gives a wrapper what it wraps' module)
        inner = getattr(f, "__wrapped__", None)
        for cell in f.__closure__ or ():
            v = cell.cell_contents
            if callable(v) and getattr(v, "__name__", "") == name:
                inner = v
        if inner is None:
            return None
        f = inner
    return f


fork_answer_button = anki_own(Reviewer._showAnswerButton, "_showAnswerButton")
fork_ease_buttons = anki_own(Reviewer._showEaseButtons, "_showEaseButtons")
check("Anki's own bar methods found under the kit's", fork_answer_button is not None and fork_ease_buttons is not None)

phases = collections.defaultdict(lambda: collections.defaultdict(float))
seen_evals = collections.defaultdict(list)


def measure(name, fn, count=True):
    web.calls.clear()
    bottom.calls.clear()
    engine.clear()
    timers.clear()
    t0 = time.perf_counter()
    fn()
    dt = time.perf_counter() - t0
    if not count:
        return
    rec = phases[name]
    rec["ms"] += dt * 1000
    rec["card evals"] += len(web.calls)
    rec["bar evals"] += len(bottom.calls)
    rec["bar bytes"] += sum(len(c) for c in bottom.calls)
    rec["engine"] += sum(engine.values())
    rec["timers"] += sum(timers.values())
    rec["n"] += 1
    seen_evals[name] += web.calls + bottom.calls


anki._backend.RustBackend._run_command = run_command
QTimer.singleShot, QTimer.start = single_shot, timer_start
try:
    CARDS = 6
    for i in range(CARDS):
        first = i == 0  # (the first card fills caches: not counted)
        rev.state = "question"
        measure("Q bar: Anki alone", lambda: fork_answer_button(rev), not first)
        measure("Q bar: kit + Anki", lambda: Reviewer._showAnswerButton(rev), not first)
        measure("Q hooks (kit)", lambda: [h(rev.card) for h in kit_only(gui_hooks.reviewer_did_show_question)],
                not first)
        rev.state = "answer"
        measure("A bar: Anki alone", lambda: fork_ease_buttons(rev), not first)
        measure("A bar: kit + Anki", lambda: Reviewer._showEaseButtons(rev), not first)
        measure("A hooks (kit)", lambda: [h(rev.card) for h in kit_only(gui_hooks.reviewer_did_show_answer)],
                not first)
        measure("answer hooks (kit)", lambda: (
            [h((True, 3), rev, rev.card) for h in kit_only(gui_hooks.reviewer_will_answer_card)],
            [h(rev, rev.card, 3) for h in kit_only(gui_hooks.reviewer_did_answer_card)]), not first)
        ui39.app.processEvents()
    # a setting the bar doesn't show, saved between cards (the card's text size, say)
    for i in range(CARDS - 1):
        rev.state = "question"
        custom.config.save({"card_zoom": 100 + (i % 2) * 10})
        measure("Q bar after an unrelated save", lambda: Reviewer._showAnswerButton(rev))
finally:
    anki._backend.RustBackend._run_command = real_run
    QTimer.singleShot, QTimer.start = raw_single, raw_start


def mean(name, key):
    rec = phases[name]
    return rec[key] / max(1, rec["n"])


print(f"per card, mean of {CARDS - 1} after the first:")
for name, rec in phases.items():
    n = rec["n"]
    print(f"  {name:30s} " + "  ".join(f"{k} {v / n:.3g}" for k, v in rec.items() if k != "n"))

q_kit, q_fork = mean("Q bar: kit + Anki", "engine"), mean("Q bar: Anki alone", "engine")
check("question: the bar with the kit asks the engine less than Anki's alone (its settings read once; "
      "-69: 2 more than Anki's)", q_kit < q_fork, (q_kit, q_fork))
a_kit, a_fork = mean("A bar: kit + Anki", "engine"), mean("A bar: Anki alone", "engine")
check("answer: the bar with the kit asks the engine less than Anki's alone (intervals' setting read once)",
      a_kit < a_fork, (a_kit, a_fork))
check("question: the bar's scripts are Anki's own (2), nothing of the kit's",
      mean("Q bar: kit + Anki", "bar evals") == mean("Q bar: Anki alone", "bar evals") == 2,
      (mean("Q bar: kit + Anki", "bar evals"), mean("Q bar: Anki alone", "bar evals")))
check("question shown: no script to the card (-69: the card's colour asked, about 400 bytes each)",
      mean("Q hooks (kit)", "card evals") == 0, seen_evals["Q hooks (kit)"][:2])
check("question shown: no Qt timer started (-69: the screen's 3 minutes started afresh)",
      mean("Q hooks (kit)", "timers") == 0, mean("Q hooks (kit)", "timers"))
check("answer shown: no Qt timer started (-69: again)", mean("A hooks (kit)", "timers") == 0,
      mean("A hooks (kit)", "timers"))
check("answer tapped: nothing asked of the engine (-69: the labels again and two names)",
      mean("answer hooks (kit)", "engine") == 0, mean("answer hooks (kit)", "engine"))
check("answer tapped: one script, the Undo capsule's", mean("answer hooks (kit)", "card evals") == 1
      and all("kcUndoToast" in js for js in seen_evals["answer hooks (kit)"]), seen_evals["answer hooks (kit)"][:2])
check("a save of a setting the bar doesn't show: its settings not sent again (-69: 1.2 KB each time)",
      not any("kcApply" in js for js in seen_evals["Q bar after an unrelated save"])
      and mean("Q bar after an unrelated save", "bar evals") == 2,
      [js[:60] for js in seen_evals["Q bar after an unrelated save"]][:4])

# the capsule's interval: the button's own label, kept as Anki drew it
engine.clear()
info = undotoast.info(rev, 3)
check("Undo capsule: the interval is the one on the button, not asked again", info["ivl"] == "3d"
      and engine[("describe", 0)] == 0, (info, dict(engine)))
from anki.scheduler.v3 import SchedulingStates  # noqa: E402

rev._v3.states = SchedulingStates()  # (new states since the buttons were drawn)
engine.clear()
info = undotoast.info(rev, 3)
check("... new scheduling since (a custom scheduler finishing late): asked again",
      engine[("describe", 0)] == 1 and info["ivl"] == "3d", dict(engine))

# its names: once per language
said = []
real_tr = undotoast.anki_text
undotoast.anki_text = lambda key, fallback: (said.append(key), real_tr(key, fallback))[1]
undotoast._words.clear()
undotoast.words()
once = len(said)
undotoast.words()
undotoast.info(rev, 1)
again = len(said) - once
real_lang = anki.lang.current_lang
anki.lang.current_lang = "de"
undotoast.words()
other = len(said) - once - again
anki.lang.current_lang = real_lang
undotoast.anki_text = real_tr
undotoast._words.clear()
check("Undo capsule: its names looked up once (4 buttons, Undo and, since -135, Edit), then kept", once == 6 and again == 0,
      (once, again))
check("... and again in another language", other == 6, other)

# =============================================================================================
# 2. the bar: its settings read once while a side is drawn, sent only when different
# =============================================================================================


class Conf:
    def __init__(self):
        self.reads = collections.Counter()
        self.data = {"timeLim": 0, "dueCounts": True, "estTimes": True, "other": 1}

    def get_immutable(self, key):
        self.reads[key] += 1
        return self.data[key]

    def __getitem__(self, key):
        return self.get_immutable(key)


class Decks:
    def __init__(self):
        self.reads = 0

    def config_dict_for_deck_id(self, did):
        self.reads += 1
        return {"did": did}


fake = types.SimpleNamespace(conf=Conf(), decks=Decks())
with askonce.read_once(fake):
    for _ in range(3):
        fake.decks.config_dict_for_deck_id(1)
        fake.conf["timeLim"], fake.conf["dueCounts"], fake.conf["estTimes"], fake.conf["other"]
    fake.decks.config_dict_for_deck_id(2)
bare = types.SimpleNamespace(conf=Conf(), decks=Decks())
del bare.conf.data["estTimes"]
missing = []
with askonce.read_once(bare):
    for _ in range(2):
        try:
            bare.conf["estTimes"]
            missing.append("read")
        except KeyError:
            missing.append("KeyError")
check("while a side is drawn: the deck's options read once per deck", fake.decks.reads == 2, fake.decks.reads)
check("... the timebox, due counts and intervals settings once", all(fake.conf.reads[k] == 1 for k in
                                                                     ("timeLim", "dueCounts")), fake.conf.reads)
check("... any other setting as asked (not kept)", fake.conf.reads["other"] == 3, fake.conf.reads)
check("... a missing one still raises KeyError, each time", missing == ["KeyError", "KeyError"], missing)
check("... afterwards nothing left on the objects", "get_immutable" not in vars(fake.conf)
      and "config_dict_for_deck_id" not in vars(fake.decks))
fake.decks.config_dict_for_deck_id(1)
check("... and the engine asked as before", fake.decks.reads == 3, fake.decks.reads)
try:
    with askonce.read_once(fake):
        raise ValueError
except ValueError:
    pass
check("... also after an error inside", "get_immutable" not in vars(fake.conf))
holder = types.SimpleNamespace(f=1)
with askonce.instead(holder, "f", 2):
    inside = holder.f
check("instead(): the value for the block, its own put back after", inside == 2 and holder.f == 1)

# a new bar: the card's time limit worked out once
count = [0]
real_limit = bottombar._seconds


def counted_limit(r):
    count[0] += 1
    return real_limit(r)


bottombar._seconds = counted_limit
html = Reviewer._bottomHTML(rev)
bottombar._seconds = real_limit
check("a new bar: the card's time limit worked out once (-69: twice, two engine calls each)",
      count[0] == 1 and "kcLimit" in html, count[0])

# its settings sent only when they differ
shots = []
env.mw.progress.single_shot = lambda ms, fn, *a: shots.append(ms)
bottom.calls.clear()
bottombar.push_live()
check("settings saved, the bar's unchanged: nothing sent (-69: 1.2 KB and a measure)",
      not bottom.calls and not shots, (len(bottom.calls), shots))
size = int(custom.config.settings()["timer_size"])
setting(timer_size=size + 2)
bottombar.push_live()
sent, measured = len(bottom.calls), len(shots)
bottombar.push_live()  # (the space under the bar: pushed as a bar setting and as the bars' space)
check("a bar setting changed: sent once and measured once, the second push nothing",
      sent == 1 and measured == 1 and len(bottom.calls) == 1 and len(shots) == 1,
      (sent, measured, len(bottom.calls), len(shots)))
setting(timer_size=size)
bottom.calls.clear()
Reviewer._showAnswerButton(rev)
check("... the next question after another change: sent with it", sum("kcApply" in js for js in bottom.calls) == 1,
      [js[:50] for js in bottom.calls])
env.mw.progress.single_shot = lambda ms, fn, *a: QTimer.singleShot(ms, fn)

# =============================================================================================
from kioku.custom.core import assets  # noqa: E402

# 3. the card's colour: said by the review page itself
# =============================================================================================
hooks = [getattr(h, "fn", h) for h in gui_hooks.reviewer_did_show_question._hooks]
check("no hook of cardedge's when a question shows", not any(getattr(h, "__module__", "") == "kioku.custom.review.cardedge"
                                                               for h in hooks) and not hasattr(cardedge, "_shown"))


class FakeReviewerContext:
    pass


FakeReviewerContext.__name__ = "Reviewer"
content = pageparts.part(FakeReviewerContext(), cardedge)
check("... the review page carries the look", assets.load("review/cardedge.js") in content.body)
content = pageparts.part(object(), cardedge)
check("... no other page", content.body == "")
check("gestures: a swipe that does nothing isn't sent", gestures.config().get("swipe", {}).get("left")
      == custom.config.settings()["swipe_left"])

# =============================================================================================
# 4. the ⋯ menu's text size rows; the screen's 3 minutes; the sound check; the edge swipe
# =============================================================================================


class R:
    pass


for round_ in (True, False):
    setting(round_menus=round_, zoom_menu=True)
    m = QMenu(env.mw)
    m.addAction("Edit")
    cardtext._menu(R(), m)
    rows = [a for a in m.actions() if not a.isSeparator()][:2]
    if round_:
        check("round ⋯ menu: Larger Text and Smaller Text end in their A+ and A− symbols (-69: none)",
              [a.text() for a in rows] == ["Larger Text", "Smaller Text"]
              and [a.property("kcSymbol") for a in rows] == ["text.larger", "text.smaller"],
              [(a.text(), a.property("kcSymbol")) for a in rows])
    else:
        check("plain menus: A+ and A− in front, as before", [a.text() for a in rows] ==
              ["A+  Larger Text", "A−  Smaller Text"] and rows[0].property("kcSymbol") is None,
              [a.text() for a in rows])
    m.deleteLater()
setting(round_menus=True)

setting(keep_awake=False, awake_review=True)
env.mw.state = "review"
awake._card()
t = awake._now.timer
QTest.qWait(40)
before = t.remainingTime()
starts = [0]


def counted_start(self, *a):
    starts[0] += 1
    return real_start(self, *a)


QTimer.start = counted_start
awake._card()
awake._card()
QTimer.start = raw_start
check("a card shown: the 3 minutes noted, the timer not started again (-69: twice a card)",
      starts[0] == 0 and t.isActive() and t.remainingTime() <= before, (starts[0], before, t.remainingTime()))
awake._now.card_at = awake.monotonic() - 60
awake._time_up()
check("... its time up, a card 1 minute in: it waits out the other 2 minutes",
      t.isActive() and 119_900 < t.interval() <= 120_001 and not awake._now.idle, (t.interval(), awake._now))
awake._now.card_at = awake.monotonic() - awake.IDLE_MS / 1000
awake._time_up()
check("... no card for 3 minutes: the screen may lock", awake._now.idle and not awake.wanted())
awake._card()
check("... the next card: kept on again", not awake._now.idle and awake.wanted())


class Player:
    def __init__(self):
        self._timer = QTimer()
        self._timer.setInterval(100)
        self._player = None
        self._on_done = None
        self.ends = False

    def play(self, tag, on_done):
        self._player = object()
        self._on_done = on_done
        self._timer.start()

    def _poll(self):
        if self.ends:
            self._timer.stop()
            self._player = None
            done, self._on_done = self._on_done, None
            if done is not None:
                done()

    def toggle_pause(self):
        pass

    def seek_relative(self, secs):
        pass


looks = []


def prop(native, name):
    looks.append(name)
    return {"duration": 4.0, "currentTime": 1.0, "rate": 1.0}[name]


soundend.patch_class(Player, prop)
p = Player()
p.play("q.mp3", lambda: None)
on_play = len(looks)
looks.clear()
p._poll()
mid = len(looks)
looks.clear()
p.ends = True


def next_sound():
    p.ends = False
    p.play("a.mp3", lambda: None)


p._on_done = next_sound
p._poll()
ended_next = len(looks)
looks.clear()
p.ends = True
p._on_done = None
p._poll()
ended_last = len(looks)
p._timer.stop()
check("a sound playing: each check sets the next from its position", on_play == 3 and mid == 3, (on_play, mid))
check("a sound ended and the next began: its check set once, by its start (-69: twice)", ended_next == 3,
      ended_next)
check("the last sound ended: nothing more asked", ended_last == 0, ended_last)


class NSArrayLike(list):
    def objectAtIndex(self, i):
        return self[i]


class Rec:
    def __init__(self, name):
        self.objc_class = types.SimpleNamespace(name=name)
        self.v = {"delaysTouchesBegan": False, "delaysTouchesEnded": True, "isEnabled": True}


class View:
    n = 0

    def __init__(self, recs, superview=None):
        View.n += 1
        self.ptr = types.SimpleNamespace(value=View.n)
        self.gestureRecognizers, self.superview, self.rootViewController = recs, superview, None


uikit_pan, kit_pan = Rec("UIScreenEdgePanGestureRecognizer"), Rec("KCBackSwipe")
gate = Rec("_UISystemGestureGateGestureRecognizer")
window = View(NSArrayLike([gate, kit_pan]), View(NSArrayLike([uikit_pan])))
import kioku_platform  # noqa: E402

real_key = getattr(kioku_platform, "key_window", None)
kioku_platform.key_window = lambda: window
kw = types.ModuleType("kioku_platform.webview")
kw.prop = lambda obj, name: getattr(obj, name, None)


def send_message(obj, name, *args, restype=None, argtypes=None):
    if name.startswith("set"):
        key = {"setDelaysTouchesBegan:": "delaysTouchesBegan", "setDelaysTouchesEnded:": "delaysTouchesEnded",
               "setEnabled:": "isEnabled"}[name]
        obj.v[key] = args[0]
        return None
    return obj.v[name]


saved_modules = {k: sys.modules.get(k) for k in ("rubicon", "rubicon.objc", "rubicon.objc.runtime",
                                                 "kioku_platform.webview")}
sys.modules["kioku_platform.webview"] = kw
sys.modules["rubicon"] = types.ModuleType("rubicon")
sys.modules["rubicon.objc"] = types.ModuleType("rubicon.objc")
runtime = types.ModuleType("rubicon.objc.runtime")
runtime.send_message = send_message
sys.modules["rubicon.objc.runtime"] = runtime
real_platform = sys.platform
sys.platform = "ios"
try:
    landscape.undelay_gates()
finally:
    sys.platform = real_platform
    for k, v in saved_modules.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v
    if real_key is None:
        del kioku_platform.key_window
    else:
        kioku_platform.key_window = real_key
check("landscape's edge gates: UIKit's own edge pan switched off, as before", not uikit_pan.v["isEnabled"])
check("... the kit's swipe from the edge to go back stays on (-69: switched off 1.5 s after start)",
      kit_pan.v["isEnabled"], kit_pan.v)

# =============================================================================================
# 5. capsule messages: give way to the Undo capsule; inside the safe area's sides
# =============================================================================================
if not hasattr(aqt.utils, "_kioku_tooltip"):  # Kioku's patch, as on the phone
    def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
        _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821
        _kioku_fit_tooltip(_tooltipLabel)  # noqa: F821

    def _fit_tooltip(label):
        screen = label.screen().availableGeometry()
        label.resize(min(label.sizeHint().width(), screen.width() - 16), label.sizeHint().height())
        label.move(screen.left() + 8, label.y())

    aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip",
                                                  aqt.utils.tooltip.__defaults__)
    aqt.utils._kioku_fit_tooltip = _fit_tooltip
    aqt.utils.tooltip.__code__ = _tooltip.__code__
    toast.install()
    from kioku.custom.core import tooltip  # noqa: E402

    tooltip.install()
del env.mw.bottomWeb
env.mw.resize(W, H)
env.mw.show()
env.settle()
setting(ios_toasts=True, undo_toast=True)
rev.web = Web()
aqt.utils.tooltip("Card buried.", period=3000, parent=env.mw)
env.settle()
shown = toast.is_toast(aqt.utils._tooltipLabel)
undotoast._answered(rev, rev.card, 3)
check("an answer while a capsule message shows: it gives way to the Undo capsule (-69: one over the other)",
      shown and aqt.utils._tooltipLabel is None and any("kcUndoToast" in js for js in rev.web.calls),
      (shown, aqt.utils._tooltipLabel))
setting(ios_toasts=False)
aqt.utils.tooltip("Card buried.", period=3000, parent=env.mw)
env.settle()
anki_label = aqt.utils._tooltipLabel
undotoast._answered(rev, rev.card, 3)
check("... Anki's own tooltip (capsules off) sits elsewhere and stays", anki_label is not None
      and aqt.utils._tooltipLabel is anki_label)
aqt.utils.closeTooltip()
setting(ios_toasts=True)

real_safe = menuplace.safe_rect
long_msg = "The sync was interrupted. Your reviews are safe; it will try again when Kioku comes back."
for name, safe in (("portrait", QRect(0, 59, W, H - 59 - 34)), ("landscape", QRect(59, 0, W - 118, H - 21))):
    menuplace.safe_rect = lambda safe=safe: safe
    aqt.utils.tooltip(long_msg, period=3000, parent=env.mw)
    env.settle()
    lab = aqt.utils._tooltipLabel
    m = look.SHADOW
    left, right = lab.x() + m, lab.x() + lab.width() - m
    lo, hi = max(toast.SIDE, safe.left()), min(W - toast.SIDE, safe.right() + 1)
    check(f"capsule message, {name}: within the safe area's sides and the 24 px margins ({lo}..{hi})",
          lo <= left and right <= hi and abs((left + right) / 2 - (lo + hi) / 2) <= 1, (left, right))
    aqt.utils.closeTooltip()
menuplace.safe_rect = real_safe

# =============================================================================================
# 7. in the pages: the bar (Slate, landscape, tick), the card's colour, taps and swipes
# =============================================================================================
import pages45  # noqa: E402

WEB = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web")


def read(rel):
    with open(os.path.join(WEB, rel), encoding="utf-8") as f:
        return f.read()


def bar_page(slate_on):
    setting(bar_tint="slate" if slate_on else "theme")
    with barpages.forced_night():  # (as the phone draws a bar with Slate on: in night mode)
        html = pages45.bottom_bar_page(env)
    head = barpages.head() + barpages.style()
    if barstyle.coloured():
        head += f"<script>{barpages.look_js()}</script>"
    return html.replace("</head>", head + "</head>", 1)


def with_sides(html, left, right, bottom_):
    """The page as Kioku pads it (its safe area's sides), the timers counted from the start."""
    style = (f"<style>html {{ --kioku-safe-left: {left}px; --kioku-safe-right: {right}px; "
             f"--kioku-safe-bottom: {bottom_}px; padding-left: var(--kioku-safe-left); "
             "padding-right: var(--kioku-safe-right); }</style>")
    html = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + f"<script>{TICKS}</script>", html, count=1)
    return html.replace("</head>", style + "</head>", 1)


TICKS = """
window.__msgs = [];
window.pycmd = window.bridgeCommand = function (m) { window.__msgs.push(m); };
window.__ticks = new Set();
(function () {
  var si = window.setInterval, ci = window.clearInterval;
  window.setInterval = function (f, ms) { var id = si.apply(window, arguments); if (ms >= 1000) { window.__ticks.add(id); } return id; };
  window.clearInterval = function (id) { window.__ticks.delete(id); return ci.apply(window, arguments); };
})();
"""
def rgb(hex_):
    h = hex_.lstrip("#")
    return "rgb(%d, %d, %d)" % tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


RADII = """() => [...document.querySelectorAll('#middle button')].filter(b => b.offsetWidth).map(b => {
  const c = getComputedStyle(b);
  return [c.borderTopLeftRadius, c.borderTopRightRadius, c.borderBottomRightRadius, c.borderBottomLeftRadius];
})"""

CARD_PAGE = f"""<!doctype html>
<html class="" dir="ltr" data-bs-theme="light"><head><title>t</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>{read('css/webview.css')}</style><style>{read('css/reviewer.css')}</style>
<script>
window.__msgs = [];
window.bridgeCommand = window.pycmd = function (m, cb) {{ window.__msgs.push(m); if (cb) cb(null); return false; }};
</script></head>
<body class="isMac">
<script>{read('js/webview.js')}</script>
<script>{read('js/reviewer.js')}</script>
<div id="_mark" hidden>&#x2605;</div><div id="_flag" hidden>&#x2691;</div>
<div id="qa" dir="auto"></div>
{assets.script("review/cardedge.js")}
</body></html>"""

TOUCH = """
window.__msgs = []; window.pycmd = function (m) { window.__msgs.push(m); };
window.__gcs = 0;
(function () { var g = window.getComputedStyle;
  window.getComputedStyle = function () { window.__gcs++; return g.apply(window, arguments); }; })();
window._showQuestion = function () {}; window._showAnswer = function () {};
window.__touch = function (id, x0, y0, x1, y1, between) {
  var el = document.getElementById(id);
  function ev(type, touches, changed) {
    var e = new Event(type, { bubbles: true });
    Object.defineProperty(e, "touches", { value: touches });
    Object.defineProperty(e, "changedTouches", { value: changed });
    return e;
  }
  var a = { clientX: x0, clientY: y0 }, b = { clientX: x1, clientY: y1 };
  window.__msgs = []; window.__gcs = 0;
  el.dispatchEvent(ev("touchstart", [a], [a]));
  (between || []).forEach(function (f) { window[f](); });
  el.dispatchEvent(ev("touchend", [], [b]));
  return { msgs: window.__msgs, styles: window.__gcs };
};
"""


def gesture_page():
    setting(taps=True, tap_question="show", tap_left="none", tap_center="none", tap_right="none", swipes=True,
            swipe_left="none", swipe_right="decks", tools_overlay=True)
    ours = pageparts.part("Reviewer", cardpage, gestures)
    return (f"<!doctype html><html><head>{ours.head}<script>{TOUCH}</script></head><body>"
            '<div id="qa"><p id="text" style="margin:0;height:600px">Question</p><button id="btn">b</button>'
            '<div id="wide" style="overflow-x:auto;width:200px"><div style="width:900px;height:40px">wide</div></div></div>'
            '<div id="panel" style="position:fixed;bottom:0;left:0;width:100px;height:50px">panel</div>'
            f"{ours.body}</body></html>")


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": 220}, device_scale_factor=2)

        # --- the bar: Slate's counts, landscape's corners, the tick ------------------------
        for slate_on in (True, False):
            html = bar_page(slate_on)
            for orient, sides in (("portrait", (0, 0, 34)), ("landscape", (59, 59, 21))):
                page = await ctx.new_page()
                await page.set_content(with_sides(html, *sides))
                await page.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
                await page.wait_for_timeout(60)
                theme = "Slate" if slate_on else "light"
                tag = f"{theme} {orient}"
                ans = await page.evaluate("""() => { const c = getComputedStyle(document.getElementById('ansbut'));
                    return [c.borderTopLeftRadius, c.borderTopRightRadius]; }""")
                await page.evaluate(f"showAnswer({json.dumps(pages45.answer_buttons())})")
                await page.wait_for_timeout(30)
                radii = await page.evaluate(RADII)
                inner = radii[1][0]
                if orient == "portrait":
                    check(f"{tag}: the outer corners square at the screen's edge",
                          radii[0][0] == radii[0][3] == radii[3][1] == radii[3][2] == "0px" and ans == ["0px", "0px"]
                          and inner != "0px", (radii, ans))
                else:
                    check(f"{tag}: the outer corners keep their rounding, 59 points from the edge (-69: square)",
                          radii[0][0] == radii[0][3] == radii[3][1] == radii[3][2] == inner != "0px"
                          and ans == [inner, inner], (radii, ans))
                if slate_on and orient == "portrait":
                    # the tick: only for what shows
                    run = "() => window.__ticks.size"
                    await page.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
                    shown = await page.evaluate(run)
                    await page.evaluate("kcApply({vars: {}, classes: {'kc-hide-timer': true}, always: false})")
                    hidden = await page.evaluate(run)
                    await page.evaluate("kcApply({vars: {}, classes: {'kc-hide-timer': false}, always: false})")
                    back = await page.evaluate(run)
                    check("the card timer shown: the bar ticks once a second", shown == 1, shown)
                    check("... Timer hidden: no tick (-69: once a second to its limit), at once",
                          hidden == 0, hidden)
                    check("... shown again: ticking again at once", back == 1, back)
                    await page.evaluate("""setTimeboxProgress(10, 600, 3);
                        kcApply({vars: {}, classes: {'kc-hide-timer': true, 'kc-hide-timebox': true,
                                 'kc-no-tbline': true}, always: false});""")
                    await page.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
                    box_off = await page.evaluate(run)
                    await page.evaluate("kcApply({vars: {}, classes: {'kc-no-tbline': false}, always: false})")
                    box_line = await page.evaluate(run)
                    check("a timebox with its text and line hidden: no tick (-69: once a second all session)",
                          box_off == 0, box_off)
                    check("... its line shown: ticking", box_line == 1, box_line)
                await page.close()

        # --- the card's colour: from the page, after Anki's card is in place -----------------
        page = await ctx.new_page()
        await page.set_content(CARD_PAGE)
        plain = '<div class="q">What is <b>2 + 2</b>?</div>'
        dark = '<style>.card { background-color: rgb(10, 20, 30); }</style>' + plain

        async def question(n, html):
            c = f"question:{n}:1700000000001"
            await page.evaluate(f"_showQuestion({json.dumps(html)}, {json.dumps(html)}, 'card card1', {json.dumps(c)})")
            await page.wait_for_function("c => window.__msgs.includes('qaPresented:' + c)", arg=c, timeout=5000)
            await page.wait_for_timeout(80)
            return await page.evaluate("window.__msgs")

        msgs = await question(1, plain)
        said = [m for m in msgs if m.startswith("kc-cardbg:")]
        check("card colour: said by the page once the card is on screen",
              len(said) == 1 and msgs.index(said[0]) > msgs.index("qaPresented:question:1:1700000000001"), msgs)
        msgs = await question(2, plain)
        check("... the same colour on the next card: nothing said",
              len([m for m in msgs if m.startswith("kc-cardbg:")]) == 1, msgs)
        msgs = await question(3, dark)
        check("... a dark card: its colour", msgs[-1] == "kc-cardbg:" + "rgb(10, 20, 30)"
              or "kc-cardbg:" + "rgb(10, 20, 30)" in msgs, msgs[-3:])
        # a fault while the look is checked (here: when it says the colour)
        await page.evaluate("""() => { window.__pycmd = window.pycmd;
            window.pycmd = window.bridgeCommand = function (m, cb) {
              if (m.indexOf('kc-cardbg:') === 0) { throw new Error('x'); }
              return window.__pycmd(m, cb);
            }; }""")
        await question(4, dark.replace("10, 20, 30", "40, 50, 60"))
        await page.evaluate("() => { window.pycmd = window.bridgeCommand = window.__pycmd; }")
        try:
            msgs = await question(5, plain)
            alive = True
        except Exception as e:  # (Anki's queue stopped: no card after it)
            alive, msgs = repr(e), []
        check("... a fault in the look never stops Anki's queue (the next card still shows, and says its colour)",
              alive is True and msgs[-1].startswith("kc-cardbg:"), (alive, msgs[-3:]))
        await page.close()

        # --- taps and swipes --------------------------------------------------------------
        page = await ctx.new_page()
        await page.set_content(gesture_page())
        touch = "([id, a, b, c, d, between]) => window.__touch(id, a, b, c, d, between)"
        mid = W // 2
        await page.evaluate("window._showQuestion()")
        got = await page.evaluate(touch, ["text", mid, 100, mid, 101])
        check("question side: a tap on the card shows the answer", got["msgs"] == ["kc-gesture:tap-question"], got)
        got = await page.evaluate(touch, ["text", mid, 300, mid + 4, 100])
        check("a scroll: nothing, and no style looked up (-69: each element's up the page)",
              got["msgs"] == [] and got["styles"] == 0, got)
        got = await page.evaluate(touch, ["btn", 10, 10, 10, 10])
        check("a button in the card: its own, not a tap", got["msgs"] == [], got)
        got = await page.evaluate(touch, ["kc-tools", 10, 10, 10, 10])
        check("the Tools button: its own, not a tap", got["msgs"] == [], got)
        got = await page.evaluate(touch, ["panel", 10, 200, 10, 200])
        check("a panel floating over the card: its own", got["msgs"] == [], got)
        got = await page.evaluate(touch, ["text", 300, 100, 120, 110])
        check("a swipe left that does nothing: nothing sent, no style looked up", got["msgs"] == []
              and got["styles"] == 0, got)
        got = await page.evaluate(touch, ["text", 120, 100, 300, 110])
        check("a swipe right (to the decks): sent", got["msgs"] == ["kc-gesture:swipe-right"], got)
        got = await page.evaluate(touch, ["wide", 30, 20, 180, 20])
        check("a swipe on something that scrolls sideways: its own", got["msgs"] == [], got)
        await page.evaluate("window._showAnswer()")
        got = await page.evaluate(touch, ["text", mid, 100, mid, 101])
        check("answer side, no tap zone set: nothing, and no style looked up", got["msgs"] == []
              and got["styles"] == 0, got)
        setting(swipe_left="undo", tap_center="again")
        await page.evaluate(f"kcGestures({json.dumps(gestures.config())})")
        got = await page.evaluate(touch, ["text", 300, 100, 120, 110])
        check("a swipe left set in settings: sent at once", got["msgs"] == ["kc-gesture:swipe-left"], got)
        got = await page.evaluate(touch, ["text", mid, 100, mid, 101])
        check("a centre tap set: sent", got["msgs"] == ["kc-gesture:tap-center"], got)
        # -97: the next side came between the finger's coming down and its lifting
        for sides in (["_showQuestion"], ["_showAnswer"], ["_showQuestion", "_showAnswer"]):
            taps = [await page.evaluate(touch, ["text", mid, 100, mid, 101, between]) for between in (sides, [])]
            swipe = await page.evaluate(touch, ["text", 300, 100, 120, 110, sides])
            check(f"the card turned under the finger ({', '.join(sides)}): nothing; the next tap counts", [taps[0]["msgs"], swipe["msgs"]] == [[], []]
                  and taps[1]["msgs"] == ["kc-gesture:tap-" + ("center" if sides[-1] == "_showAnswer" else "question")], (taps, swipe))
        await page.evaluate("document.getElementById('qa').setAttribute('inert', '')")  # (Anki's way while the next side comes)
        taps = [await page.evaluate(touch, ["text", mid, 100, mid, 101])]
        await page.evaluate("document.getElementById('qa').removeAttribute('inert')")
        taps.append(await page.evaluate(touch, ["text", mid, 100, mid, 101]))
        check("a tap that begins while the next side is on its way: nothing; the next one counts",
              [t["msgs"] for t in taps] == [[], ["kc-gesture:tap-center"]], taps)
        await page.close()
        await browser.close()


asyncio.run(pages())

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
