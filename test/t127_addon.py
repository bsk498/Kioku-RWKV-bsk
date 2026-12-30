"""-127, Remaining Time: what an Undo takes back, and that opening its dashboard waits for nothing the queue's work may hold.

- Undo of anything but an answer (a card buried, a note edited), with the card answered last on screen again: that card's
  answer stays in the session. Asked of a real collection; the undo of the answer itself still takes it off, and so do two
  of them before the next card shows.
- The dashboard closed while no profile is open lets go of its page, though its size can't be kept then.
- Nothing in it needs a Python newer than 3.9, which Anki on a computer can have.
- Opening the Session tab reads no review log on the main thread, nor the Predictions tab the logged predictions.
- Resetting the calibration chart leaves the other charts of the Predictions tab.
- 24-Hour Time counts in the dashboard too: the ETA, and since when a chart counts.
- After a profile switch the estimate doesn't go by the ranking of the other profile's cards.
- Scores of the fork's in a form the add-on doesn't know leave R out of the estimate, not the bar out of the review.
- The time model is trained, and past sessions are replayed with it, on Python 3.9 too (Anki on a computer).
- The bar hidden (Hide / show timer), the phone turned and the bar shown again: it is there. A line that wraps as the
  screen's edges change has its room on the card at once.

Needs KIOKU_APP and KIOKU_REAL (its wheel: stock Anki); Playwright for the bar. The add-on from ../addons (RT_ADDONS: another
copy), copied to a temporary folder so nothing is written there.

    python3 t127_addon.py
"""
import ast
import glob
import asyncio
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import rtaddon  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


paths.fakes()
sys.path.insert(0, os.path.join(paths.REAL, "wheel"))  # stock Anki, whole: its engine and the Python that goes with it
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
folder = tempfile.mkdtemp(prefix="t127-")
shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(folder, "rt_rwkv"), ignore=shutil.ignore_patterns("__pycache__", "user_files"))
sys.path.insert(0, folder)
from anki.collection import Collection  # noqa: E402
from anki.scheduler.v3 import CardAnswer  # noqa: E402
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402


def hook(name):
    """The stand-in's hooks are the ones other tests use; the rest are made as they are asked for."""
    made = gui_hooks.__dict__[name] = type(gui_hooks.main_window_did_init)()
    return made


gui_hooks.__getattr__ = hook
MAIN = threading.main_thread()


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

            thread = threading.Thread(target=run)
            thread.start()
            thread.join()
            value, error = got

            def result(value=value, error=error):
                if error:
                    raise error
                return value

            done(types.SimpleNamespace(result=result, exception=lambda error=error: error))


class Page:
    """The dashboard's web view: what each part of its page holds."""

    def __init__(self):
        self.parts = {}

    def eval(self, js):
        found = re.fullmatch(r'rtSet\(("[^"]*"), (".*")\)', js, re.S)
        if found:
            self.parts[json.loads(found[1])] = json.loads(found[2])

    def stdHtml(self, *args, **kwargs):
        pass

    def __getattr__(self, name):  # (its size and zoom)
        return lambda *args: 1.0


def collection(name, notes):
    col = Collection(os.path.join(folder, name + ".anki2"))
    did = col.decks.id("Audit")
    col.decks.select(did)
    model = col.models.by_name("Basic")
    for i in range(notes):
        note = col.new_note(model)
        note["Front"], note["Back"] = f"{name} {i}", "a"
        col.add_note(note, did)
    return col


store = {}
manager = types.SimpleNamespace(
    getConfig=lambda name: store.get("rt_rwkv"), writeConfig=lambda name, conf: store.update(rt_rwkv=conf),
    addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)},
    setWebExports=lambda *a: None, setConfigAction=lambda *a: None)
reviewer = types.SimpleNamespace(card=None, state="question", web=types.SimpleNamespace(eval=lambda js: None), _v3=None,
                                 _review_card_generation=0, _rwkv_remaining_count_override=None)
mw = types.SimpleNamespace(col=collection("one", 1), state="review", reviewer=reviewer, taskman=Tasks(), addonManager=manager,
                           progress=types.SimpleNamespace(single_shot=lambda ms, fn, *a: None))
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
addon = rt_rwkv.addon = rt_rwkv.Addon(mw)
addon.install()
config = importlib.import_module("rt_rwkv.config")
session = addon.tracker.session

# --- Undo with the card answered last on screen again -----------------------------------------------
col = mw.col


def shown():
    """The queue's first card, on screen as the reviewer shows it."""
    queued = col.sched.get_queued_cards().cards[0]
    card = col.get_card(queued.card.id)
    card.timer_started = time.time() - 3
    reviewer.card = card
    gui_hooks.reviewer_did_show_question(card)
    return card, queued.states


def answered():
    card, states = shown()
    col.sched.answer_card(col.sched.build_answer(card=card, states=states, rating=CardAnswer.AGAIN))
    gui_hooks.reviewer_did_answer_card(reviewer, card, 1)
    return card


def undone():
    """As aqt.operations.collection.undo tells it."""
    done = col.undo()
    gui_hooks.state_did_undo(done)
    return done.operation


card = answered()
again, _ = shown()
check("the deck's only card, answered Again, is on screen again", again.id == card.id and session.done == 1, session.done)
col.sched.bury_cards([card.id])
what = undone()
back, _ = shown()
check(f'undoing "{what}" brings it back and leaves its answer in the session', back.id == card.id and session.done == 1, session.done)
note = col.get_note(card.nid)
note["Front"] = "edited"
col.update_note(note)
what = undone()
shown()
check(f'undoing "{what}" leaves it too', session.done == 1, session.done)
what = undone()
shown()
check(f'undoing "{what}" takes it off', session.done == 0, session.done)

# two undone where no card is shown (the overview, or faster than the next card comes)
note = col.new_note(col.models.by_name("Basic"))
note["Front"], note["Back"] = "second", "a"
col.add_note(note, col.decks.id("Audit"))
first, second = answered(), answered()
undone(), undone()
back, _ = shown()
check("two answers undone at the deck's overview: neither counts once a card shows", first.id != second.id and back.id == first.id and session.done == 0,
      (first.id, second.id, back.id, session.done))

# --- the dashboard while the collection is busy -----------------------------------------------------
now = time.time()
os.makedirs(os.path.join(folder, "rt_rwkv", "user_files"), exist_ok=True)
with open(os.path.join(folder, "rt_rwkv", "user_files", "predictions.json"), "w", encoding="utf-8") as f:
    json.dump([[round(now - 9000 + i), .05 + i % 10 / 10, i % 4 > 0, "rev" if i % 3 else "lrn", 300.0 + i, .1, .9, .9]
               for i in range(120)], f)
answered()
dash = addon.dashboard
dash.web = page = Page()
reads = []  # on the main thread


class Log:
    """The collection's database, which notes who reads the review log."""

    def __init__(self, db):
        self.db = db

    def __getattr__(self, name):
        real = getattr(self.db, name)

        def ask(sql, *args):
            if "revlog" in sql and threading.current_thread() is MAIN:
                reads.append(sql)
            return real(sql, *args)

        return ask


mw.taskman.land()
real_db, col.db = col.db, Log(col.db)
dash._on_bridge("rt:tab:session")
check("the Session tab opens without a read of the review log on the main thread", not reads, reads)
mw.taskman.land()
session_tab = page.parts.get("tab-session", "") + page.parts.get("today-tile", "")
check("... and says what was studied today", "1 answer in total" in session_tab, session_tab[:900])
col.db = real_db

loaders = []
for name in ("session", "predictions", "dashboard", "dashboard.rwkv_tab"):  # (wherever it is asked for)
    try:
        module = importlib.import_module("rt_rwkv." + name)
    except ImportError:
        continue
    if hasattr(module, "load_predictions"):
        def load(real=module.load_predictions):
            loaders.append(threading.current_thread() is MAIN)
            return real()

        module.load_predictions = load
dash._on_bridge("rt:tab:rwkv")
mw.taskman.land()
check("the Predictions tab reads the logged predictions beside the main thread", loaders and not any(loaders), loaders)

# --- the Predictions tab's charts, one reset --------------------------------------------------------
CHARTS = ("Calibration", "Adjusted to You", "This Session", "Time to the Next Card")
tab = page.parts["tab-rwkv"]
check("the Predictions tab has its charts", all(name in tab for name in CHARTS), [name for name in CHARTS if name not in tab])
addon.tracker.pending_predictions.clear()  # (the answer just given: its time, in whole seconds, may be after the reset)
dash._on_bridge("rt:resetgraph:calibration")
mw.taskman.land()
tab = page.parts["tab-rwkv"]
check("after Reset it says there is nothing yet, and offers what was there", "No answers since" in tab and "rt:unreset:calibration" in tab, tab[:400])
check("... and the cards are still there", all(name in tab for name in CHARTS), [name for name in CHARTS if name not in tab])

# --- 24-Hour Time -----------------------------------------------------------------------------------
TWELVE = re.compile(r"\d:\d\d (AM|PM)")
for wanted, on in (("the times are 12-hour ones", False), ("with 24-Hour Time on they are 24-hour ones", True)):
    config.save({**config.get(), "clock_24h": on})
    for key in ("session", "rwkv"):
        dash._on_bridge("rt:tab:" + key)
        dash._on_bridge("rt:reset" if key == "session" else "rt:resetgraph:calibration")
        if key == "session":
            answered()
            dash._on_bridge("rt:tab:session")
        mw.taskman.land()
    eta = re.search(r"Done At.{0,80}", page.parts["tab-session"], re.S)
    since = re.search(r"since [A-Z][^<]*", page.parts["tab-rwkv"])
    ok = eta and since and all(bool(TWELVE.search(found[0])) != on for found in (eta, since))
    check(wanted, ok, [found and found[0] for found in (eta, since)])

# --- the dashboard closed with no profile open --------------------------------------------------------
def no_profile(*_args):
    raise AssertionError("no profile")


sys.modules["aqt.utils"] = types.ModuleType("aqt.utils")
sys.modules["aqt.utils"].saveGeom = no_profile
let_go = []
dash.dialog, dash.web = types.SimpleNamespace(), types.SimpleNamespace(cleanup=lambda: let_go.append(True))
dash._on_close(0)
check("the dashboard closed with no profile open lets go of its page", let_go and dash.web is None and dash.dialog is None, let_go)

# --- a computer's Anki with Python 3.9 ----------------------------------------------------------------


def newer_than_39(path):
    """What of the file fails there: its grammar, "X | None" worked out as it runs, and arguments that came with 3.10."""
    with open(path, encoding="utf-8") as f:
        source = f.read()
    try:
        tree = ast.parse(source, feature_version=(3, 9))
    except SyntaxError as e:
        return [str(e)]
    nodes = list(ast.walk(tree))
    asides = [a for n in nodes for a in (getattr(n, "annotation", None), getattr(n, "returns", None)) if isinstance(a, ast.AST)]
    never_run = {id(n) for a in asides for n in ast.walk(a)} if "from __future__ import annotations" in source else set()
    found = [n for n in nodes if isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitOr) and id(n) not in never_run
             and any(isinstance(side, ast.Constant) and side.value is None for side in (n.left, n.right))]
    for n in nodes:
        if isinstance(n, ast.Call):
            name = getattr(n.func, "attr", getattr(n.func, "id", ""))
            late = {"dataclass": {"slots", "kw_only"}, "zip": {"strict"}}.get(name, {"key"} if name.startswith("bisect") else set())
            found += [n for k in n.keywords if k.arg in late]
    return [f"{os.path.basename(path)}:{n.lineno} {ast.unparse(n)[:70]}" for n in found]


late = [what for path in sorted(glob.glob(os.path.join(SRC, "rt_rwkv", "**", "*.py"), recursive=True)) for what in newer_than_39(path)]
check("the add-on's code is Python 3.9's", not late, late)

# --- another profile --------------------------------------------------------------------------------
# (the scores are made up: the fork's module is asked for them, a deck's by its id)
scheduler = types.SimpleNamespace(
    _rwkv_review_queue_score_maps={}, _rwkv_review_queue_score_map_for_deck=lambda reviewer, did: scores,
    _rwkv_review_queue_target_map_for_deck=lambda reviewer, did: {}, current_reviewer_retrievability=lambda reviewer, card: None,
    current_reviewer_diagnostics=lambda *a, **k: None)
for name in ("rwkv", "estimate"):
    try:
        module = importlib.import_module("rt_rwkv." + name)
    except ImportError:
        continue
    if hasattr(module, "_rs"):
        module._rs = scheduler
did = 1  # the Default deck, which every profile has
scores = {100 + i: .2 for i in range(50)}
addon.est.remaining_for(session, (0, 0, 10), did)
mw.taskman.land()
_, mean_r, source, _ = addon.est.remaining_for(session, (0, 0, 10), did)
check("the estimate goes by the queue's own R", source == "queue" and abs(mean_r - .2) < .001, (mean_r, source))
gui_hooks.profile_will_close()
col.close()
mw.col = collection("two", 1)
scores = {900 + i: .8 for i in range(50)}
_, mean_r, source, _ = addon.est.remaining_for(session, (0, 0, 10), did)
check("after a profile switch not by the other profile's", mean_r is None or abs(mean_r - .2) > .01, (mean_r, source))
mw.taskman.land()
_, mean_r, source, _ = addon.est.remaining_for(session, (0, 0, 10), did)
check("... but by its own, once ranked", source == "queue" and abs(mean_r - .8) < .001, (mean_r, source))

# --- scores of the fork's in another form -----------------------------------------------------------
scores = types.SimpleNamespace(of="cards")
reviewer._review_card_generation += 1  # (the next card: they are asked for again)
try:
    left, _, source, _ = addon.est.remaining_for(session, (0, 0, 10), did)
except Exception as e:
    left, source = 0, repr(e)
check("scores in a form it doesn't know: there is an estimate all the same, without them", left > 0 and source != "queue", (left, source))
mw.col.close()

# --- Python 3.9 -------------------------------------------------------------------------------------
# (run by one where there is one; what 3.9's dataclass and bisect don't take is refused on any)
OLD_PYTHON = '''
import bisect, dataclasses, random, sys
dataclass, left = dataclasses.dataclass, bisect.bisect_left
def of_39(cls=None, *, init=True, repr=True, eq=True, order=False, unsafe_hash=False, frozen=False):
    return dataclass(cls, init=init, repr=repr, eq=eq, order=order, unsafe_hash=unsafe_hash, frozen=frozen)
dataclasses.dataclass = of_39
bisect.bisect_left = lambda a, x, lo=0, hi=None: left(a, x, lo, len(a) if hi is None else hi)
sys.path.insert(0, sys.argv[1])
from rt_rwkv import timeeval, timefit
draw, at, rows, firsts = random.Random(1), 1_760_000_000_000, [], {}
for n in range(700):
    at += draw.randint(3000, 20000)
    firsts.setdefault(n % 90, at)
    rows.append((at, n % 90, draw.choice((1, 3, 3, 3)), 5, draw.randint(1500, 15000), 0 if n < 90 else 1))
model = timefit.train_from_revlog(rows, firsts)
start, end = rows[-100][0] / 1000, rows[-1][0] / 1000
print(model.trained, timeeval.session_errors(model, rows, firsts, [(start, end)])[start]["n"])
'''
ran = subprocess.run([shutil.which("python3.9") or sys.executable, "-c", OLD_PYTHON, folder], capture_output=True, text=True, timeout=120)
check("the time model is trained and past sessions replayed on Python 3.9", ran.stdout.split() == ["True", "100"], (ran.stdout, ran.stderr[-600:]))

# --- the bar hidden while the phone is turned -------------------------------------------------------
async def hidden():
    from playwright.async_api import async_playwright

    shown = {**config.DEFAULTS, "bar_fields": ["done"]}
    draw = f"rtBar.update({{now: Date.now() / 1000, start: 0, done: 5}}, {json.dumps(shown)})"
    async with async_playwright() as p:
        browser = await paths.launch(p)
        pg = await browser.new_page(viewport={"width": 393, "height": 700})
        with open(os.path.join(folder, "rt_rwkv", "web", "bar.css"), encoding="utf-8") as f:
            await pg.set_content(f"<style>{f.read()}</style><body>card</body>")
        await pg.evaluate(rtaddon.bar_js(os.path.join(folder, "rt_rwkv")))
        seen = "document.getElementById('rt-bar').offsetHeight > 0"
        for js in (draw, "rtBar.hide()"):
            await pg.evaluate(js)
        check("Hide / show timer hides the bar", not await pg.evaluate(seen))
        await pg.set_viewport_size({"width": 852, "height": 330})
        # (iOS tells the page of a turn with this, too)
        await pg.evaluate("window.dispatchEvent(new Event('orientationchange')); new Promise((then) => setTimeout(then, 900))")
        check("... it stays so as the phone is turned", not await pg.evaluate(seen))
        await pg.evaluate(draw)
        check("... and is there when it is shown again", await pg.evaluate(seen))

        line = {**shown, "bar_fields": ["done", "retention", "goal", "streak", "today", "avgp"], "bar_region": "bottom-center"}
        await pg.set_viewport_size({"width": 393, "height": 700})
        await pg.evaluate("new Promise((then) => setTimeout(then, 900))")
        await pg.evaluate(draw.replace(json.dumps(shown), json.dumps(line)))
        tall = await pg.evaluate("document.getElementById('rt-bar').offsetHeight")
        await pg.evaluate("for (const s of ['left', 'right']) document.documentElement.style.setProperty(`--kioku-safe-${s}`, '110px');"
                          "new Promise((then) => setTimeout(then, 1300))")
        now, pad = await pg.evaluate("[document.getElementById('rt-bar').offsetHeight, parseFloat(getComputedStyle(document.body).paddingBottom)]")
        check("a line that wraps once more as the screen's edges change: the card keeps clear of all of it", now > tall and pad >= now, (tall, now, pad))
        await browser.close()


asyncio.run(hidden())

shutil.rmtree(folder, ignore_errors=True)
print(f"\n{'FAILED ' + str(len(FAILS)) if FAILS else 'all passed'} ({N[0]} checks)")
sys.exit(1 if FAILS else 0)
