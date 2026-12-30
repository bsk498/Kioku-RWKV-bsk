"""-131, Remaining Time beside a real collection, its clock moved by hand:

- Save Data off: nothing new is kept of answers or sessions, and what is there stays. On again: kept again.
- A session with a beginning and no answer ends after the idle time, as one with answers does.
- An answer undone at the deck list is taken off its session although another deck's card shows next, and its row leaves
  the file of predictions wherever it stands in it.
- A sync that brings older reviews: the streak is counted anew with the next answer.
- A filtered deck's strip has the cards that passed, though they have gone back to their own decks.
- RWKV's counts landing after the flip reach the bar; so does the app coming back after the idle time.
- An app that is never closed learns on the next day all the same.
- The Accuracy tab: how many answers the time model learned from, and of how many; it follows each answer.

Needs KIOKU_REAL (its wheel: stock Anki). The add-on from ../addons (RT_ADDONS: another copy), copied to a temporary folder.
"""
import atexit
import importlib
import json
import os
import random
import re
import shutil
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, *detail):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else detail), flush=True)
    if not ok:
        FAILS.append(name)


paths.fakes()
sys.path.insert(0, os.path.join(paths.REAL, "wheel"))  # stock Anki, whole
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
folder = tempfile.mkdtemp(prefix="t131-")
atexit.register(shutil.rmtree, folder, True)
shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(folder, "rt_rwkv"), ignore=shutil.ignore_patterns("__pycache__", "user_files"))
sys.path.insert(0, folder)
from anki.collection import Collection  # noqa: E402
from anki.scheduler.v3 import CardAnswer  # noqa: E402
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402


def hook(name):
    made = gui_hooks.__dict__[name] = type(gui_hooks.main_window_did_init)()
    return made


gui_hooks.__getattr__ = hook
real_time, shift = time.time, [0.0]
time.time = lambda: real_time() + shift[0]
HOUR, DAY = 3600, 86400


class Tasks:
    """Work in the background: done on another thread, once land() is called."""

    def __init__(self):
        self.waiting = []

    def run_in_background(self, work, done=None, uses_collection=True):
        self.waiting.append((work, done))

    def land(self):
        while self.waiting:
            work, done = self.waiting.pop(0)
            got = []

            def run(work=work, got=got):
                try:
                    got[:] = [work(), None]
                except Exception as e:
                    got[:] = [None, e]

            t = threading.Thread(target=run)
            t.start()
            t.join()

            def result(got=got):
                if got[1]:
                    raise got[1]
                return got[0]

            done(types.SimpleNamespace(result=result, exception=lambda got=got: got[1]))


class Timers:
    def __init__(self):
        self.q = []

    def single_shot(self, ms, fn, *_a):
        self.q.append((ms, fn))

    def fire(self):
        while self.q:
            self.q.sort(key=lambda x: x[0])
            self.q.pop(0)[1]()


class Sched:
    """col.sched on the day of the moved clock."""

    def __init__(self, col):
        self._s, self._today, self._cut = col.sched, col.sched.today, col.sched.day_cutoff

    today = property(lambda self: self._today + self._days())
    day_cutoff = property(lambda self: self._cut + DAY * self._days())

    def _days(self):
        return max(0, int((time.time() - self._cut) // DAY) + 1)

    def __getattr__(self, name):
        return getattr(self._s, name)


store, sent = {}, []  # the settings; what the bar was told


def told(js):
    if "rtBar.update(" in js:
        sent.append(json.JSONDecoder().raw_decode(js.split("rtBar.update(", 1)[1])[0])


reviewer = types.SimpleNamespace(card=None, state="question", web=types.SimpleNamespace(eval=told), _v3=None, _review_card_generation=0,
                                 _rwkv_remaining_count_override=None)
mw = types.SimpleNamespace(
    col=None, state="deckBrowser", reviewer=reviewer, taskman=Tasks(), progress=Timers(), web=types.SimpleNamespace(eval=lambda js: None),
    addonManager=types.SimpleNamespace(
        getConfig=lambda name: store.get("rt_rwkv"), writeConfig=lambda name, conf: store.update(rt_rwkv=conf),
        addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)}, setWebExports=lambda *a: None,
        setConfigAction=lambda *a: None, allAddons=lambda: []))
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
P, C, S = (importlib.import_module("rt_rwkv." + m) for m in ("predictions", "config", "session"))


def collection(name, notes, decks=("Audit",)):
    col = Collection(os.path.join(folder, name + ".anki2"))
    for deck in decks:
        did = col.decks.id(deck)
        for i in range(notes):
            note = col.new_note(col.models.by_name("Basic"))
            note["Front"], note["Back"] = f"{deck} {i}", "a"
            col.add_note(note, did)
    col.db.execute("update cards set type=2, queue=2, ivl=10, due=0, factor=2500")
    col.decks.select(col.decks.id(decks[0]))
    return col


def settle():
    mw.progress.fire()
    mw.taskman.land()


def start(col, **conf):
    """The app opened, with this collection and nothing kept yet."""
    if rt_rwkv.addon is not None:
        gui_hooks.profile_will_close()
        for name in [n for n, h in gui_hooks.__dict__.items() if isinstance(h, type(gui_hooks.main_window_did_init))]:
            hook(name)
        mw.col.close()
    shutil.rmtree(os.path.join(folder, "rt_rwkv", "user_files"), ignore_errors=True)
    os.makedirs(os.path.join(folder, "rt_rwkv", "user_files"))
    store["rt_rwkv"] = conf
    C._cache = None
    mw.col, mw.state, reviewer.card = col, "deckBrowser", None
    mw.progress.q.clear()
    mw.taskman.waiting.clear()
    addon = rt_rwkv.addon = rt_rwkv.Addon(mw)
    addon.install()
    gui_hooks.profile_did_open()
    settle()
    return addon


def go(state):
    old, mw.state = mw.state, state
    gui_hooks.state_did_change(state, old)


def show():
    queued = mw.col.sched.get_queued_cards().cards
    card = mw.col.get_card(queued[0].card.id)
    card.timer_started = time.time() - 3
    card._states = queued[0].states
    reviewer.card, reviewer.state = card, "question"
    reviewer._review_card_generation += 1
    gui_hooks.reviewer_did_show_question(card)
    settle()
    return card


def study(deck=None):
    if deck:
        mw.col.decks.select(mw.col.decks.id(deck))
    go("overview")
    mw.progress.fire()
    go("review")
    return show()


def answer(ease=3):
    card = reviewer.card
    rating = (CardAnswer.AGAIN, CardAnswer.HARD, CardAnswer.GOOD, CardAnswer.EASY)[ease - 1]
    mw.col.sched.answer_card(mw.col.sched.build_answer(card=card, states=card._states, rating=rating))
    gui_hooks.reviewer_did_answer_card(reviewer, card, ease)
    return card


def leave():
    go("overview")
    mw.progress.fire()
    go("deckBrowser")
    settle()
    written()


def undo():
    done = mw.col.undo()
    gui_hooks.state_did_undo(done)
    gui_hooks.operation_did_execute(done.changes, None)


def written():
    """What the file of predictions holds, once the threads that write it are through."""
    with P._lock:
        pass
    return [p[0] for p in P.load_predictions()]


def elapsed():
    d = sent[-1]
    return (time.time() - d["start"]) / 60 if d["start"] else 0


# --- Save Data -----------------------------------------------------------------------------------------------------------------
importlib.import_module("rt_rwkv.session").FEWEST_TO_FILE = 2
addon = start(collection("save", 12), bar_fields=["done", "left"])
addon.est.predict_pass = lambda card, kind, r: (0.8, "you")  # (a prediction to keep, without RWKV)


def two():
    study()
    for _ in range(2):
        answer()
        show()
    leave()


check("Save Data is on to begin with", C.get()["save_data"] is True)
two()
kept = written()
check("... two answers, two rows", len(kept) == 2, kept)
addon.tracker.reset()
check("... and the session", len(S.load_history()) == 1, len(S.load_history()))
C.save({**C.get(), "save_data": False})
two()
check("Save Data off: the bar counts on", sent[-1]["done"] == 2, sent[-1]["done"])
check("... no row more, and those there stay", written() == kept, written())
addon.tracker.reset()
check("... and a session that ends isn't kept", len(S.load_history()) == 1, len(S.load_history()))
C.save({**C.get(), "save_data": True})
two()
addon.tracker.reset()
check("On again: the next answers are kept, and their session", len(written()) == 4 and len(S.load_history()) == 2, written(), len(S.load_history()))

# --- a session without an answer ---------------------------------------------------------------------------------------------------
col = collection("idle", 40)
addon = start(col, bar_fields=["elapsed", "done"])
study()
leave()
begun = addon.tracker.session.start
shift[0] += 5 * 60
study()
check("a deck opened and left, again five minutes later: the same session", addon.tracker.session.start == begun)
leave()
shift[0] += 10 * HOUR
study()
answer()
show()
check("... and ten hours later: a new one", elapsed() < 1 and addon.tracker.session.start > begun + 9 * HOUR, f"{elapsed():.0f} min")
leave()
addon.tracker.reset()
shift[0] += 5 * HOUR
study()
check("New Session, a deck opened five hours later: it starts there", elapsed() < 1, f"{elapsed():.0f} min")

# --- the app comes back to a card after the idle time ------------------------------------------------------------------------------
from aqt.qt import Qt  # noqa: E402

app_state = Qt.ApplicationState
answer()
show()
check("(an answer in it)", sent[-1]["done"] == 1)
seen = len(sent)
addon.on_app_state(app_state.ApplicationInactive)
addon.on_app_state(app_state.ApplicationSuspended)
shift[0] += 60
addon.on_app_state(app_state.ApplicationActive)
settle()
check("back after a minute: nothing to say", len(sent) == seen, len(sent) - seen)
addon.on_app_state(app_state.ApplicationSuspended)
shift[0] += 2 * HOUR
addon.on_app_state(app_state.ApplicationActive)
settle()
check("back after two hours, the card still up: the bar starts anew at once", len(sent) > seen and sent[-1]["done"] == 0, sent[-1]["done"], len(sent) - seen)

# --- the counts land after the flip ----------------------------------------------------------------------------------------------------
for state, said in (("question", True), ("answer", True), ("transition", False)):
    reviewer.state = state
    seen = len(sent)
    addon._counts_landed(reviewer)
    check(f"RWKV's counts landing on the {state}: " + ("the bar has them" if said else "left to the next card"), (len(sent) > seen) is said)
reviewer.state = "question"

# --- undone at the deck list -------------------------------------------------------------------------------------------------------------
shift[0] = 0.0  # (Anki's engine writes its log by the real clock)
col = collection("undo", 5, ("A", "B"))
addon = start(col, bar_fields=["done", "retention"])
addon.est.predict_pass = lambda card, kind, r: (0.8, "you")


def one(ease=3):
    """An answer, and the second it was given in."""
    time.sleep(1.05)
    answer(ease)
    return round(addon.tracker.session.answers[-1].at)


def answers():
    return [round(a.at) for a in addon.tracker.session.answers]


study("A")
first = one(1)
show()
second = one()
leave()
check("two answers in deck A, both kept", written() == answers() == [first, second], written(), answers())
undo()
study("B")
check("the newer one undone at the deck list, then deck B: one is left, and one row", written() == answers() == [first], written(), answers())
third = one()
show()
leave()
check("the next answer comes after it", written() == answers() == [first, third], written(), answers())
study("A")
show()
check("nothing undone: every answer stays", answers() == [first, third], answers())
leave()
while mw.col.db.scalar("select count() from revlog"):  # (choosing a deck is a step of Undo's too)
    undo()
study("B")
check("both undone, the newer one's card on screen: none", written() == answers() == [], written(), answers())

# (the row wherever it stands)
rows = [[1000 + 10 * i, i, 1, 3, 0.9, 0.8] + [None] * 4 for i in range(3)]
for gone in (0, 1, 2, None):
    P.save_text(P.PREDICTIONS_FILE, json.dumps(rows))
    P.take_back(5 if gone is None else rows[gone][0])
    with P._lock:
        text = P.read_text(P.PREDICTIONS_FILE)
    check(f"take_back: row {gone}", json.loads(text) == [r for i, r in enumerate(rows) if i != gone], text)
P.save_text(P.PREDICTIONS_FILE, json.dumps(rows[:1]))
P.take_back(1000)
with P._lock:
    text = P.read_text(P.PREDICTIONS_FILE)
check("... the only one", json.loads(text) == [], text)
P.save_predictions([rows[1]])
check("... and rows can be added again", json.loads(P.read_text(P.PREDICTIONS_FILE)) == [rows[1]])

# --- the streak after a sync -------------------------------------------------------------------------------------------------------------
col = collection("streak", 8)
addon = start(col, bar_fields=["streak", "today_cards"])
study()
answer()
show()
check("the first answer today: a streak of 1", sent[-1]["streak"] == 1, sent[-1]["streak"])
noon = (col.sched.day_cutoff - DAY / 2)
col.db.executemany("insert into revlog values (?,?,?,?,?,?,?,?,?)",
                   [(int((noon - d * DAY) * 1000), reviewer.card.id, -1, 3, 10, 5, 2500, 6000, 1) for d in range(1, 7)])
everything = types.SimpleNamespace(**{k: True for k in ("card", "deck", "config", "deck_config", "study_queues", "note", "note_text")})
gui_hooks.operation_did_execute(everything, None)
answer()
show()
check("a sync brings the six days before: 7", sent[-1]["streak"] == 7, sent[-1]["streak"])

# --- the strip of a filtered deck -------------------------------------------------------------------------------------------------------
col = collection("cram", 6)
f = col.sched.get_or_create_filtered_deck(0)
f.name, f.config.reschedule = "Cram", True
f.config.search_terms[0].search, f.config.search_terms[0].limit = "deck:Audit", 50
cram = col.sched.add_or_update_filtered_deck(f).id
addon = start(col, bar_fields=["done"], bar_progress=True)
col.decks.select(cram)
study()
for ease in (3, 1, 3):
    answer(ease)
    show()
check("a filtered deck: a piece for each answer", [e for _s, _k, e in sent[-1]["segments"]] == [3, 1, 3], sent[-1]["segments"])

# --- an app that is never closed -------------------------------------------------------------------------------------------------------
rnd = random.Random(5)
col = collection("days", 40)
cids = list(col.find_cards(""))


def past(end, n):
    at, rows = int((end - n * 20) * 1000), []
    for _ in range(n):
        at += rnd.randint(8000, 20000)
        rows.append((at, rnd.choice(cids), -1, rnd.choice((1, 3, 3, 3)), 10, 5, 2500, rnd.randint(2000, 15000), 1))
    col.db.executemany("insert or ignore into revlog values (?,?,?,?,?,?,?,?,?)", rows)


for d in range(30, 0, -1):
    past(time.time() - d * DAY, 60)
col.sched = Sched(col)
addon = start(col, bar_fields=["remaining"])
model = addon.est.model
check("(a time model is learned as the app opens)", model is not None and model.meta["n_train"] >= 1700, model and model.meta["n_train"])
check("it knows how many answers there are in all", model.meta["in_log"] == col.db.scalar("select count() from revlog where ease between 1 and 4"),
      model.meta.get("in_log"))
study()
leave()
settle()
check("the same day: it isn't learned again", addon.est.model is model)
shift[0] += DAY
past(time.time() - 60, 120)
study()
leave()
settle()
check("the next day, the app still open: learned anew once a review is left",
      addon.est.model is not model and addon.est.model.meta["n_train"] == model.meta["n_train"] + 120,
      addon.est.model.meta["n_train"], model.meta["n_train"])
model = addon.est.model
shift[0] += DAY
past(time.time() - 60, 120)
addon.on_app_state(app_state.ApplicationActive)
settle()
check("... or as the app is come back to", addon.est.model is not model and addon.est.model.meta["n_train"] == model.meta["n_train"] + 120)

# --- the Accuracy tab ---------------------------------------------------------------------------------------------------------------------
from rt_rwkv.dashboard import accuracy_tab  # noqa: E402


def said(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]*>", " ", html))


model = addon.est.model
n = model.meta["n_train"]
check("Accuracy: how many answers it learned from", f"Learned from your {n:,} answers" in said(accuracy_tab._said(model)), accuracy_tab._said(model))
model.meta["in_log"] = 5 * n
check("... of a longer history, how many of how many", f"your newest {n:,} of {5 * n:,} answers" in said(accuracy_tab._said(model)), accuracy_tab._said(model))
tab = said(accuracy_tab._answers_card(model.meta["holdout"], model))
check("... and why the number it is tested on stands still", f"it was tested on your newest {model.meta['holdout']['n']:,} answers, the last 15%" in tab
      and "so that number stops near 9,000" in tab, tab)

# --- learned at 22:00, studied through the next days: a model under 20 hours old in the morning is replaced in the evening ---------------
shift[0] = 0.0
col = collection("night", 40)
cids = list(col.find_cards(""))
cut = col.sched.day_cutoff
shift[0] = cut - 6 * HOUR - real_time()
for d in range(30, 0, -1):
    past(time.time() - d * DAY, 60)
col.sched = Sched(col)
addon = start(col, bar_fields=["remaining"])
ages = []
for hours in (8, 13, 20, 32, 37, 44):  # after the day's first end
    addon.on_app_state(app_state.ApplicationSuspended)
    shift[0] = cut + (hours - 4) * HOUR - real_time()
    past(time.time() - 60, 100)
    addon.on_app_state(app_state.ApplicationActive)
    settle()
    study()
    leave()
    settle()
    ages.append(round((time.time() - addon.est.model.meta["trained_at"]) / HOUR))
check("an app left open, opened in the evening first: learned anew each evening", ages[2] == 0 and ages[5] == 0 and max(ages) < 20, ages)

# --- undone or not: whose answer it was --------------------------------------------------------------------------------------------------
shift[0] = 0.0
col = collection("again", 1, ("A", "B"))
addon = start(col, bar_fields=["done"])
addon.est.predict_pass = lambda card, kind, r: (0.8, "you")
study("A")
first = one(1)  # (Again: the same card comes back)
show()
one()
leave()
undo()
study("B")
check("the same card answered twice within a minute, the second undone at the deck list: the first stays", written() == answers() == [first], written(), answers())
leave()
out = col.decks.rename(col.decks.id("B"), "B2")
gui_hooks.operation_did_execute(out, None)
undo()
study("A")
check("a deck's new name undone, then the card answered last: its answer stays", written() == answers() == [first], written(), answers())

# --- a filtered deck after another one -----------------------------------------------------------------------------------------------------
col = collection("both", 6, ("Audit", "Other"))
f = col.sched.get_or_create_filtered_deck(0)
f.name, f.config.reschedule = "Cram", True
f.config.search_terms[0].search, f.config.search_terms[0].limit = "deck:Audit", 4
cram = col.sched.add_or_update_filtered_deck(f).id
addon = start(col, bar_fields=["done"], bar_progress=True)
study("Other")
for ease in (3, 1, 3):
    answer(ease)
    show()
leave()
col.decks.select(cram)
study()
check("a filtered deck opened after another deck: its strip is empty", sent[-1]["segments"] == [], sent[-1]["segments"])
answer(3)
show()
check("... and then has its own answer", len(sent[-1]["segments"]) == 1, sent[-1]["segments"])

def cram_deck(name, notes=8):
    """A filtered deck open, in a collection with another deck."""
    global addon, col
    col = collection(name, notes, ("Audit", "Other"))
    made = col.sched.get_or_create_filtered_deck(0)
    made.name, made.config.reschedule = "Cram", True
    made.config.search_terms[0].search, made.config.search_terms[0].limit = "deck:Audit", notes
    did = col.sched.add_or_update_filtered_deck(made).id
    addon = start(col, bar_fields=["done"], bar_progress=True)
    col.decks.select(did)
    study()
    return did


def strip():
    return [e for _s, _k, e in sent[-1]["segments"]], sent[-1]["done"]


did = cram_deck("card_up")
answer(3)
show()
addon.tracker.reset()
settle()
answer(1)
show()
check("a filtered deck, New Session with a card up: its answer is in the strip", strip() == ([1], 1), strip())
answer(3)
show()
check("... and the next one", strip() == ([1, 3], 2), strip())
leave()
study("Other")
leave()
col.decks.select(did)
study()
check("another deck opened and left without an answer: the strip is as it was", strip() == ([1, 3], 2), strip())
addon.tracker.save()
kept = S.session_from_dict(json.loads(json.dumps(S.session_to_dict(addon.tracker.session))))
check("... over a restart too", [a.deck for a in kept.answers] == ["Cram", "Cram"] and kept.deck == "Cram", [a.deck for a in kept.answers])
old = S.session_to_dict(addon.tracker.session)
for a in old["answers"]:
    del a["deck"]
check("a session kept by an older build: its answers are its deck's", [a.deck for a in S.session_from_dict(old).answers] == ["Cram", "Cram"])
check("... but for those that -131 knew to be another's", [a.deck for a in S.session_from_dict({**old, "deck_from": 1}).answers] == ["", "Cram"])
addon.on_app_state(app_state.ApplicationSuspended)
shift[0] += 10 * HOUR
addon.on_app_state(app_state.ApplicationActive)
settle()
answer(3)
show()
check("back after ten hours to a card: its answer is in the new strip", strip() == ([3], 1), strip())
shift[0] = 0.0

# --- the correction of R, learned from where it was -----------------------------------------------------------------------------------------
predictor = importlib.import_module("rt_rwkv.predictor")
rnd = random.Random(1)
rows = [[i, round(min(0.999, rnd.betavariate(60, 1)), 4), True, "rev", 300, None, 0.9, None] for i in range(250)]
last = predictor.train(rows)["w"]
for i in range(400):
    r = min(0.999, rnd.betavariate(30, 1))
    rows.append([250 + i, round(r, 4), rnd.random() < r, "rev", 300, None, 0.9, None])
rows = [[*row[:7], row[1]] for row in rows]
cold, warm = predictor.train(rows)["w"], predictor.train(rows, last)["w"]
check("after a first stretch that was all passed: the same as learned from nothing", max(abs(a - b) for a, b in zip(cold, warm)) < 1e-2, cold, warm)

# --- the dashboard, its page a recorder ----------------------------------------------------------------------------------------------------
from rt_rwkv import formats as F  # noqa: E402
from rt_rwkv.dashboard import charts, hours_tab, predictor_part as PP, resets  # noqa: E402

RT = importlib.import_module("rt_rwkv.dashboard.rwkv_tab")
col = collection("board", 12)
addon = start(col, bar_fields=["done"])
addon.est.predict_pass = lambda card, kind, r: (0.8, "you")
dash, drawn = addon.dashboard, {}


def page(js):
    got = re.match(r"rtSet\((.*)\)$", js, re.S)
    if got:
        key, html = json.loads(f"[{got[1]}]")
        drawn[key] = said(html)


dash.dialog, dash.web = None, types.SimpleNamespace(
    eval=page, stdHtml=lambda *a, **k: None, zoomFactor=lambda: 1.0, setMinimumHeight=lambda h: None, setMaximumHeight=lambda h: None, setFixedHeight=lambda h: None)
dash._tab_opened("session")
settle()
study()
drawn.clear()
answer()
show()
check("the open Session tab follows an answer", re.search(r"Answers 1 ", drawn.get("tab-session", "")) is not None, drawn)
undo()
show()
settle()
check("... and its undo", re.search(r"Answers 0 ", drawn.get("tab-session", "")) is not None, drawn)
leave()
C.save({**C.get(), "save_data": False})
study()
answer()
leave()  # (no card came after it)
check("the deck's last card answered: the open Session tab has it", re.search(r"Answers 1 ", drawn["tab-session"]) is not None, drawn["tab-session"][:200])
C.save({**C.get(), "save_data": True})
addon.tracker.reset()
study()
for _ in range(6):
    time.sleep(0.2)
    gui_hooks.reviewer_will_answer_card((True, 3), reviewer, reviewer.card)
    answer()
    show()
leave()
dash._tab_opened("rwkv")
settle()


def steps():
    return "Step by Step" in drawn["tab-rwkv"]


check("(RWKV's tab has the last cards step by step)", steps(), drawn["tab-rwkv"][-200:])
dash._on_bridge("rt:resetgraph:calibration")
settle()
check("Reset: without them, and Show All beside it", not steps() and "Show All" in drawn["tab-rwkv"], drawn["tab-rwkv"][:200])
dash._on_bridge("rt:unreset:calibration")
settle()
check("Show All brings them back", steps() and "Show All" not in drawn["tab-rwkv"], drawn["tab-rwkv"][:200])
addon.tracker.reset()
settle()
check("New Session: the open RWKV tab shows it", "Passed of 6 answers" not in drawn["tab-rwkv"], drawn["tab-rwkv"])

now = time.time()
P.save_text(P.PREDICTIONS_FILE, "[]")
P.save_predictions([[int(now - 9 * DAY + i * 600), 0.9, True, "rev", 2600.0, 0.1, 0.9, 0.9] for i in range(300)]
                   + [[int(now - 3600 + i * 60), 0.9, True, "rev", 350.0, 0.1, 0.9, 0.9] for i in range(20)])
P.save_json(resets.RESETS_FILE, {"load": now - DAY})
loads = said(RT.html(*RT.given(dash))).split("Time to the Next Card")[1]
check("the load times' own Reset of -130 is kept to", "20 cards" in loads, loads[:300])
resets.show_all("calibration")
loads = said(RT.html(*RT.given(dash))).split("Time to the Next Card")[1]
check("... until Show All", "320 cards" in loads, loads[:300])
C.save({**C.get(), "save_data": False})
P.save_predictions([])
P.save_text(P.PREDICTIONS_FILE, "[]")
addon.tracker.reset()
off = said(RT.html(*RT.given(dash)))
check("nothing kept and Save Data off: the tab says so", "Save Data" in off, off[:300])

# --- the charts ------------------------------------------------------------------------------------------------------------------------------
line = charts.line_chart([str(i) for i in range(10)], [("A", "rev", [0.8] * 4 + [0.82] + [None] * 5)], charts.PERCENT)
at = dict(re.findall(r'<text x="([\d.]+)" y="[\d.]+" class="(?:val|vlab|end)[^"]*">([^<]*)', line))
check("a line that ends early: a picture with a name for VoiceOver", 'role="img"' in line and "aria-label" in line and "82%" in line, line[:300])
low, high = (float(x) for x in (min(re.findall(r'class="ylab">(\d+)%', line), key=float), max(re.findall(r'class="ylab">(\d+)%', line), key=float)))
check("... and a change of 2 points doesn't fill its axis", high - low >= 10, low, high)
ticks = charts.stacked_bars(["a", "b"], [("A", "rev", [12000, 23456])], charts.COUNT)
check("a count: 20K on the axis, whole where it is tapped", ">20K<" in ticks and "23,456" in ticks and "23.456K" not in ticks, ticks[:400])
check("a drop of 2.4 points has a minus sign, no hyphen", (F.signed(-2.4, 1), F.signed(3), F.signed(-0.02, 1)) == ("−2.4", "+3", "0.0"), F.signed(-2.4, 1))
for most, axis in ((1, ["0", "1"]), (2, ["0", "1", "2"]), (9, ["0", "5", "10"]), (3, ["0", "1", "2", "3"])):
    bars = charts.stacked_bars(["a", "b"], [("Cards", "accent", [0, most])])
    named = re.findall(r'class="ylab">([^<]*)', bars)
    check(f"{F.many(most, 'card')} at most: whole cards on the axis", named == axis, named)
one = PP.card_of([P.Prediction(at=1, r=0.9, passed=True, kind="rev", load_ms=None, p_again=0.1, predicted=0.92, r_before=0.9)], True, 500, True)
check("one prediction: no band is explained that isn't drawn", "pale band" not in one and "1 in all" in one, said(one))
for bins in (1, 2):
    several = PP.card_of([P.Prediction(at=i, r=0.9, passed=i % 9 > 0, kind="rev", load_ms=None, p_again=0.1, predicted=0.92 - 0.2 * (i % bins), r_before=0.9)
                          for i in range(1, 91)], True, 500, True)
    check(f"ninety with {F.many(bins, 'dot')}: it is drawn and explained, or neither", ('class="wash"' in several) == ("pale band" in several) == (bins == 2), said(several))
    check("... a tap says how many were passed", re.search(r"<title>\d+ answers\nPredicted 92%\nPassed \d+%", several) is not None, re.findall(r"<title>([^<]*)", several))
check("a correlation below zero has the same minus sign", "−0.12" in accuracy_tab._metrics(dict.fromkeys((k for _n, k, _f in accuracy_tab.METRICS), -0.12), dict.fromkeys((k for _n, k, _f in accuracy_tab.METRICS), 0.0)))
for h24, says in ((False, r"\d+[ap]<"), (True, r"\d+:00<")):  # (which hours are named depends on their width)
    hours = hours_tab.html(col, 90, h24)
    check(f"Hours with the {'24' if h24 else '12'}-hour clock", re.search(rf'class="xlab">{says}', hours) is not None, re.findall(r'class="xlab">([^<]*)', hours))

print(f"{N[0] - len(FAILS)} of {N[0]} passed", FAILS or "")
mw.col.close()
os._exit(bool(FAILS))
