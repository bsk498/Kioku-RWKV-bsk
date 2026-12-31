"""-70 polish of the Remaining Time add-on (addons/rt_rwkv):

- per card, with a real collection and the reviewer's hooks called as the reviewer calls them: calls to
  the collection on the main thread (22 a card before), page evals (3), bytes sent to the page (5195),
  reads on a background thread when no field shows them (2 calls and 5 queries a card), the fork's
  diagnostics asked for P(Again) at the flip; the estimate worked out again at the flip
- the pieces: the deck asked once per visit to the review screen, the fork's queue scores once a card,
  an answer's time cap once per deck, the predictions written on a thread of their own (a read waits for
  the write), the pass predictor's fit (the same weights, several times faster), today's reads only for
  the fields that show them and the answers' strip only for the strip
- the card's bar in Chromium: a side's box taller than the page (landscape at the largest size) fitted
  to it, 8 px in, and its size again in portrait; a pinch starts from the size drawn; ticks per minute
  with nothing turned into text at a tick; a learning step amber (Anki's --state-learn is Again's red);
  loaded once
- the dashboard on a phone: a full-width chart's text as large as a half-width chart's, half its x
  labels, the grid in iOS's line colour, a long table header wraps; a 365-day chart's last labels apart
- Preferences' Remaining Time pages: a change of theme while they are open restyles them; the first
  group where Preferences' own pages have theirs
- a computer without the kit: the settings build and follow a change of theme

Needs KIOKU_APP (ui39) and KIOKU_REAL (the per-card part, run in a process of its own); the add-on
from ../addons (RT_ADDONS: another copy), copied to a temporary folder so nothing is written there.

    python3 t70_rt.py
"""
import asyncio
import json
import os
import random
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

MODE = sys.argv[1] if len(sys.argv) > 1 else ""
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")


def copy_addon() -> str:
    tmp = tempfile.mkdtemp(prefix="t70rt-")
    shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(tmp, "rt_rwkv"),
                    ignore=shutil.ignore_patterns("__pycache__", "user_files"))
    return tmp


class AM:
    """The add-on manager, as far as the add-on's settings go."""

    def __init__(self):
        self.store = {}

    def getConfig(self, name):
        return self.store.get(name.split(".")[0])

    def writeConfig(self, name, conf):
        self.store[name.split(".")[0]] = conf

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": self.store.get(d)}

    def setWebExports(self, *a):
        pass

    def setConfigAction(self, *a):
        pass


# ===================================================================== per card (own process)
def bench() -> None:
    """Answers cards through the add-on's handlers with a real collection and the fork's RWKV
    lookups; prints RESULT {...}: per card, calls to the collection on the main thread, DB queries,
    work in the background, page evals and bytes, ms, the fork's diagnostics asked."""
    paths.fakes(real_aqt=True)
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    import anki._backend as B
    from anki.collection import Collection
    from anki.scheduler.base import SchedulerBase
    import aqt
    from concurrent.futures import ThreadPoolExecutor

    aqt.mw = None
    main = threading.main_thread()
    count = {"cmd": 0, "db": 0, "cmd_bg": 0, "db_bg": 0}
    inside = [0]
    _rc, _dc = B.RustBackend._run_command, B.RustBackend._db_command

    def rc(self, *a, **k):
        if threading.current_thread() is not main:
            count["cmd_bg"] += 1
        elif inside[0]:
            count["cmd"] += 1
        return _rc(self, *a, **k)

    def dc(self, *a, **k):
        if threading.current_thread() is not main:
            count["db_bg"] += 1
        elif inside[0]:
            count["db"] += 1
        return _dc(self, *a, **k)

    B.RustBackend._run_command, B.RustBackend._db_command = rc, dc
    # a day that ends at 4 am tomorrow (the stock engine here has no RWKV day of its own)
    lt = time.localtime()
    next_day = int(time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 4, 0, 0, 0, 0, -1)))
    if next_day <= time.time():
        next_day += 86400
    real_timing = SchedulerBase._timing_today

    def timing(self):
        real_timing(self)  # (the call it costs)
        return types.SimpleNamespace(days_elapsed=1000, next_day_at=next_day)

    SchedulerBase._timing_today = timing
    col = Collection(os.path.join(tmp, "c.anki2"))
    did = col.decks.id("Bench")
    col.decks.select(did)
    model = col.models.by_name("Basic")
    random.seed(5)
    for i in range(400):
        n = col.new_note(model)
        n["Front"], n["Back"] = f"q{i}", f"a{i}"
        col.add_note(n, did)
    cids = col.db.list("select id from cards order by id")
    rev = cids[:300]
    col.db.execute(f"update cards set type=2, queue=2, ivl=10, due={col.sched.today}, factor=2500, reps=5 "
                   f"where id in ({','.join(map(str, rev))})")
    cutoff = col.sched.day_cutoff
    rows, t = [], (cutoff - 31 * 86400) * 1000
    while t < (cutoff - 86400) * 1000 and len(rows) < 6000:
        ease = 1 if random.random() < 0.12 else random.choice((3, 3, 3, 2, 4))
        rows.append((t, random.choice(rev), -1, ease, 10, 5, 2500, random.randint(2000, 25000),
                     random.choice((1, 1, 1, 1, 0, 2))))
        t += random.randint(60000, 800000)
    col.db.executemany("insert into revlog (id,cid,usn,ease,ivl,lastIvl,factor,time,type) values (?,?,?,?,?,?,?,?,?)",
                       rows)
    import aqt.rwkv_scheduler as rs
    from aqt.rwkv import queue_context, runtime_state
    from aqt.rwkv_types import RwkvReviewerPrediction

    diag = [0]
    real_diag = rs.current_reviewer_diagnostics

    def counted_diag(*a, **k):
        diag[0] += 1
        return real_diag(*a, **k)

    rs.current_reviewer_diagnostics = counted_diag
    spent = [0.0]

    def timed(fn):
        t0 = time.perf_counter()
        inside[0] += 1
        try:
            return fn()
        finally:
            inside[0] -= 1
            spent[0] += 1000 * (time.perf_counter() - t0)

    class Pool:
        def __init__(self):
            self.ex = ThreadPoolExecutor(1)
            self.pending = []

        def run_in_background(self, work, done=None, uses_collection=True):
            self.pending.append((self.ex.submit(work), done))

        def pump(self):
            while self.pending:
                fut, done = self.pending.pop(0)
                fut.exception()
                if done:
                    timed(lambda: done(fut))

    evals = []

    class Web:
        def eval(self, js):
            evals.append(js)

        def evalWithCallback(self, js, cb):
            evals.append(js)

    reviewer = types.SimpleNamespace(card=None, state="question", _v3=None, _review_card_generation=0,
                                     _rwkv_remaining_count_override=None, web=Web(), _answeredIds=[])
    pool, single = Pool(), []
    mw = types.SimpleNamespace(col=col, state="review", reviewer=reviewer, taskman=pool, addonManager=AM(),
                               progress=types.SimpleNamespace(single_shot=lambda ms, fn, *a: single.append(fn)))
    reviewer.mw = mw
    import rt_rwkv
    from rt_rwkv import config as rtconfig, predictions as rtpredictions, session as rtsession

    aqt.mw = mw
    fields = os.environ.get("RT70_FIELDS")
    if fields:
        c = rtconfig.get()
        c["bar_fields"] = fields.split(",")
        c["bar_progress"] = True
        rtconfig.save(c)
    addon = rt_rwkv.Addon(mw)
    rt_rwkv.addon = addon
    addon.tracker.on_change.append(addon.bar.refresh)
    addon.tracker.on_flush.append(lambda: addon.est.predictor.retrain(mw))
    addon.est.on_landed.append(addon.bar.refresh)
    addon.est.trainer.retrain(force=True)
    pool.pump()
    pred_rows = [[int(time.time()) - 86400 * 30 + i * 100, round(random.random(), 4), random.random() < 0.85, "rev",
                  300.0, round(random.random() * 0.3, 4), round(random.random(), 4), round(random.random(), 4)]
                 for i in range(2000)]
    os.makedirs(os.path.dirname(rtpredictions.PREDICTIONS_FILE), exist_ok=True)
    with open(rtpredictions.PREDICTIONS_FILE, "w") as f:
        json.dump(pred_rows, f)
    scores = {cid: round(random.uniform(0.3, 0.99), 4) for cid in rev}
    runtime_state._rwkv_review_queue_score_maps[did] = scores
    runtime_state._rwkv_review_queue_score_config_keys[did] = queue_context._rwkv_review_queue_score_config_key(
        reviewer, did)
    runtime_state._rwkv_review_queue_target_maps[did] = {}
    s = addon.tracker.session
    s.start = time.time() - 150 * 9
    for i in range(150):
        s.answers.append(rtsession.Answer(rev[i % 300], "rev", 3, s.start + 9 * (i + 1), 9.0, 0.8, 8.5, 300.0, 0.1,
                                          0.8, 0.8, 8.0))
    s.last_answer_at = s.answers[-1].at
    s.trajectory = [rtsession.Point(9.0 * i, 3000.0, i) for i in range(150)]
    queue = list(rev[150:])
    reads = [0]
    real_reads = addon.est.today.start

    def counted_reads(*a, **k):
        reads[0] += 1
        return real_reads(*a, **k)

    addon.est.today.start = counted_reads

    def next_card():
        card = col.get_card(queue.pop(0))
        card.start_timer()
        reviewer._review_card_generation += 1
        reviewer._v3 = types.SimpleNamespace(counts=lambda n=len(queue) + 1: (0, [0, 0, n]))
        return card

    def settle():
        for fn in single:
            timed(fn)
        single.clear()
        pool.pump()
        time.sleep(0.002)
        pool.pump()

    card = next_card()
    reviewer.card = card
    timed(lambda: addon.on_show_question(card))
    settle()
    for k in count:
        count[k] = 0
    per = []
    flip_fresh = []
    for i in range(20):
        c0, m0, e0, d0, r0 = dict(count), spent[0], len(evals), diag[0], reads[0]
        q_snap = addon.est._kept and addon.est._kept[2]
        reviewer.state = "answer"
        p = scores.get(card.id)
        reviewer._rwkv_review_prediction = RwkvReviewerPrediction(
            card_id=card.id, retrievability=p if p is not None else 0.9, button_probabilities=(0.1, 0.1, 0.7, 0.1),
            review_card_generation=reviewer._review_card_generation)
        df0 = diag[0]
        timed(lambda: addon.on_show_answer(card))
        pool.pump()
        a_snap = addon.est._kept and addon.est._kept[2]
        flip_fresh.append(a_snap is not q_snap and a_snap is not None and a_snap.get("pagain") == 0.1)
        timed(lambda: addon.on_will_answer((True, 3), reviewer, card))
        time.sleep(0.003)
        col.db.execute("insert into revlog (id,cid,usn,ease,ivl,lastIvl,factor,time,type) values (?,?,?,?,?,?,?,?,?)",
                       int(time.time() * 1000), card.id, -1, 3, 20, 10, 2500, card.time_taken(), 1)
        col.db.execute("update cards set queue=-2 where id=?", card.id)
        timed(lambda: addon.on_answer(reviewer, card, 3))
        flip_diag = diag[0] - df0  # (while the fork's prediction is this card's: the flip to the answer)
        card = next_card()
        reviewer.card = card
        reviewer.state = "question"
        timed(lambda: addon.on_show_question(card))
        settle()
        d = {k: count[k] - c0[k] for k in count}
        d.update(ms=spent[0] - m0, evals=len(evals) - e0, bytes=sum(len(x) for x in evals[e0:]), diag=diag[0] - d0,
                 diag_flip=flip_diag, reads=reads[0] - r0)
        per.append(d)
    pool.ex.shutdown(wait=True)
    n = len(per)
    out = {k: sum(x[k] for x in per) / n for k in per[0]}
    ms_sorted = sorted(x["ms"] for x in per)
    out.update(median_ms=ms_sorted[n // 2], max_ms=ms_sorted[-1], flip_fresh=all(flip_fresh),
               segments=[json.loads(js[js.index("(") + 1:js.rindex("}, {") + 1]).get("segments") is not None
                         for js in evals if "rtBar.update(" in js][-1:])
    print("RESULT " + json.dumps(out))


def desktop() -> None:
    """A computer without the kit (RT_RWKV_TOUCH unset, Anki's own theme): the settings panel builds,
    and follows a change of theme with its colours (in place) and style sheet."""
    os.environ.pop("RT_RWKV_TOUCH", None)
    paths.fakes(real_aqt=True)
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    from aqt.qt import QApplication

    app = QApplication.instance() or QApplication([])
    import aqt
    from aqt import gui_hooks
    from aqt.theme import theme_manager

    aqt.mw = None
    import rt_rwkv
    from rt_rwkv import dashboard, device, settings
    from rt_rwkv.dashboard import page

    aqt.mw = types.SimpleNamespace(addonManager=AM(), col=None)
    out = {"touch": device.TOUCH or rt_rwkv.addon is not None}
    theme_manager.night_mode = False
    panel = settings.SettingsPanel(lambda changed=None: None)
    panel.load()
    app.processEvents()
    card = panel.pal.card
    out["light_card"] = card.name()
    sheet = panel.styleSheet()
    theme_manager.night_mode = True
    gui_hooks.theme_did_change()
    app.processEvents()
    out["dark_card"] = panel.pal.card.name()
    out["same_colour_object"] = panel.pal.card is card
    out["sheet_changed"] = panel.styleSheet() != sheet
    # the dashboard's window colour is the phone's only: nothing to do here, and nothing fails
    d = dashboard.Dashboard(None, None, None, lambda changed=None: None)
    try:
        d.on_theme_change()
        out["dashboard_theme_ok"] = True
    except Exception as e:
        out["dashboard_theme_ok"] = repr(e)
    out["desktop_css_as_before"] = ("--ui-sub:var(--fg-subtle" in page.styles().replace(" ", "")
                                    and "--ui-line:var(--border-subtle" in page.styles().replace(" ", ""))
    panel.close()
    print("RESULT " + json.dumps(out))


if MODE == "bench":
    bench()
    sys.exit(0)
if MODE == "desktop":
    desktop()
    sys.exit(0)


# ===================================================================== the test
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def run_mode(mode, extra_env=None, timeout=600):
    env = dict(os.environ, **(extra_env or {}))
    try:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), mode], capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, "timed out"
    for line in p.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[7:]), ""
    return None, (p.stdout[-1500:] + p.stderr[-1500:])


# ---------------------------------------------------------------- per card, with a real collection
got, err = run_mode("bench")
check("per card: the run finished", got is not None, err)
if got:
    print(f"     per card: {got['ms']:.2f} ms on the main thread (median {got['median_ms']:.2f}, max "
          f"{got['max_ms']:.1f}), {got['cmd']:.2f} calls to the collection, {got['db']:.2f} DB queries, "
          f"{got['cmd_bg']:.2f} + {got['db_bg']:.2f} in the background, {got['evals']:.2f} page evals, "
          f"{got['bytes']:.0f} bytes")
    check("per card: at most 4 calls to the collection on the main thread (22 before)", got["cmd"] <= 4, got)
    check("per card: at most 1 DB query on the main thread (the card's history)", got["db"] <= 1.05, got)
    check("per card: no reads in the background when no field shows them (2 calls + 5 queries before)",
          got["cmd_bg"] + got["db_bg"] == 0 and got["reads"] == 0, got)
    check("per card: 2 page evals (3 before)", got["evals"] <= 2, got)
    check("per card: under 3000 bytes to the page (5195 before: the answers' strip, not shown)",
          got["bytes"] < 3000, got)
    check("at the flip: P(Again) read from the fork's prediction, its diagnostics not asked (they look up the "
          "deck's preset for a flag not used here: two calls to the collection, at least once a card before)",
          got["diag_flip"] == 0, got)
    check("the flip works the estimate out again (R and P(Again) at the flip, not the question's)",
          got["flip_fresh"], got)
    check(f"per card: {got['ms']:.1f} ms on the main thread (8.6 before; under 20 even on a busy machine)",
          got["ms"] < 20, got)
got, err = run_mode("bench", {"RT70_FIELDS": "elapsed,remaining,eta,done,today,streak,pred"})
check("today's fields and the strip: the run finished", got is not None, err)
if got:
    print(f"     with today's fields and the strip: {got['ms']:.2f} ms, {got['cmd']:.2f} calls, "
          f"{got['cmd_bg']:.2f} + {got['db_bg']:.2f} in the background, {got['bytes']:.0f} bytes")
    check("today's fields and the strip: still read (in the background) and sent",
          got["reads"] > 0 and got["db_bg"] > 0 and got["segments"] == [True], got)
    check("today's fields and the strip: at most 4 calls a card on the main thread (22 before)", got["cmd"] <= 4, got)

# ---------------------------------------------------------------- a computer without the kit
got, err = run_mode("desktop", timeout=300)
check("without the kit: the settings panel builds (a computer's look)", got is not None and not got["touch"], err or got)
if got:
    check("without the kit: a change of theme recolours the panel (Anki's dark card)",
          got["light_card"] != got["dark_card"] and got["same_colour_object"] and got["sheet_changed"], got)
    check("without the kit: the dashboard's theme hook does nothing amiss", got["dashboard_theme_ok"] is True, got)
    check("without the kit: the dashboard's charts keep Anki's colours", got["desktop_css_as_before"], got)

# ---------------------------------------------------------------- the phone's Preferences (ui39)
os.environ["RT_RWKV_TOUCH"] = "1"
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QPoint  # noqa: E402

am = AM()
env.mw.addonManager = am
ADDONS = copy_addon()
sys.path.insert(0, ADDONS)
mw = aqt.mw
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
from rt_rwkv import bar as rtbar, config as rtconfig, predictions, predictor, timefit, tracker as tracking  # noqa: E402
from rt_rwkv.dashboard import charts  # noqa: E402

from rt_rwkv import rwkv  # noqa: E402
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: None)
env.mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: None)


def pump(seconds=0.2):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


# -- the deck: asked once per visit to the review screen, again after it changes
asked = []
fake_col = types.SimpleNamespace(decks=types.SimpleNamespace(get_current_id=lambda: asked.append(1) or 7))
fake_mw = types.SimpleNamespace(col=fake_col, state="review", reviewer=types.SimpleNamespace())
est = rwkv.Rwkv(fake_mw, lambda: 100, lambda: None)
ids = [est.deck_id() for _ in range(4)]
check("the deck being studied: asked once for four estimates on the review screen", ids == [7] * 4 and len(asked) == 1,
      (ids, len(asked)))
est.forget_deck()
est.deck_id()
fake_mw.state = "overview"
est.deck_id()
est.deck_id()
check("and again after the screen changes; every time off the review screen", len(asked) == 4, len(asked))

# -- P(Again): from the fork's prediction for this card and this showing of it, kept for the card
diag = []
real_rs = rwkv._rs
rwkv._rs = types.SimpleNamespace(current_reviewer_diagnostics=lambda r, c, fallback_source="": diag.append(c.id) or
                                     types.SimpleNamespace(button_probabilities=(0.3, 0.1, 0.5, 0.1)))
try:
    rv = types.SimpleNamespace(_review_card_generation=5, _rwkv_review_prediction=types.SimpleNamespace(
        card_id=11, review_card_generation=5, button_probabilities=(0.2, 0.1, 0.6, 0.1)))
    est = rwkv.Rwkv(types.SimpleNamespace(reviewer=rv, state="review"), lambda: 100, lambda: None)
    c11 = types.SimpleNamespace(id=11)
    got = [est.p_again(c11) for _ in range(3)]
    check("P(Again): the fork's prediction at the flip, without its diagnostics", got == [0.2] * 3 and not diag,
          (got, diag))
    rv._review_card_generation = 6  # the same card shown again (an Again, a learning step): not that prediction
    got = est.p_again(c11)
    check("P(Again): a prediction for an earlier showing isn't used (the diagnostics are asked)",
          got == 0.3 and diag == [11], (got, diag))
    est.p_again(c11)
    check("P(Again): and what they said is kept for the card", diag == [11], diag)
finally:
    rwkv._rs = real_rs

# -- the fork's queue scores: asked once a card, again when it installs new ones
asks = []
scores = {1: 0.9}
maps = {3: scores}
estimate_rs = types.SimpleNamespace(_rwkv_review_queue_score_maps=maps,
                                    _rwkv_review_queue_score_map_for_deck=lambda r, d: asks.append(d) or maps.get(d))
rwkv._rs = estimate_rs
try:
    rv = types.SimpleNamespace(_review_card_generation=1, _rwkv_remaining_count_override=None)
    est = rwkv.Rwkv(types.SimpleNamespace(reviewer=rv, state="review", col=None), lambda: 100, lambda: None)
    for _ in range(4):
        est.queue_scores(3)
    first = len(asks)
    rv._review_card_generation = 2
    est.queue_scores(3)
    maps[3] = dict(scores)  # the fork installs new scores
    est.queue_scores(3)
    est.changed_elsewhere()
    est.queue_scores(3)
    check("the fork's queue scores: once for four estimates of a card (it checks them with 3 calls and a hash "
          "of every preset)", first == 1, first)
    check("and again for the next card, new scores, a change elsewhere", len(asks) == 4, len(asks))
finally:
    rwkv._rs = real_rs

# -- an answer's time: Anki's, capped by the deck's preset, which is looked up once per deck
limits = []
tracker = tracking.Tracker(idle_minutes_fn=lambda: 0, current_p_fn=lambda c: None)


def fake_card(did, started):
    return types.SimpleNamespace(current_deck_id=lambda: did, timer_started=started,
                                 time_limit=lambda: limits.append(did) or 60000, time_taken=lambda: 1)


now = time.time()
t1 = tracker._taken(fake_card(1, now - 12.5))
t2 = tracker._taken(fake_card(1, now - 100))
tracker._taken(fake_card(2, now - 5))
check("an answer's time: Anki's seconds, capped by the preset (60 s)", abs(t1 - 12.5) < 0.2 and t2 == 60.0, (t1, t2))
check("an answer's time: the preset's cap looked up once per deck (twice a card before)", limits == [1, 2], limits)
tracker.forget_limits()
tracker._taken(fake_card(1, now - 3))
check("an answer's time: looked up again after presets change", limits == [1, 2, 1], limits)

# -- the predictions: every 50th answer written on a thread of its own; a read waits for the write
written, flushed = [], []
real_write = predictions._write


def slow_write(rows):
    time.sleep(0.4)
    written.append(len(rows))
    real_write(rows)


predictions._write = slow_write
try:
    tracker.on_flush.append(lambda: flushed.append(time.time()))
    tracker.pending_predictions = [[time.time(), 0.9, True, "rev", 100.0, 0.1, 0.9, 0.9]] * 50
    t0 = time.time()
    tracker.flush_predictions(background=True)
    took = time.time() - t0
    check(f"predictions: the answer doesn't wait for the write ({1000 * took:.0f} ms; it took up to 100 ms)",
          took < 0.2 and flushed and not written, (took, written, flushed))
    rows = predictions.load_predictions()
    check("predictions: a read started meanwhile waits for the write and gets the new rows",
          written == [50] and len(rows) == 50, (written, len(rows)))
finally:
    predictions._write = real_write

# -- the pass predictor's fit: the same weights as fitting every row (the add-on's fit before), faster
def reference_fit(xs, ys, ridge=1.0, iters=25):
    import math

    k = len(xs[0])
    w = [0.0] * k
    for _ in range(iters):
        grad = [0.0] * k
        hess = [[0.0] * k for _ in range(k)]
        for x, y in zip(xs, ys):
            z = sum(wi * xi for wi, xi in zip(w, x))
            p = 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))
            g, v = y - p, p * (1 - p)
            for i in range(k):
                grad[i] += g * x[i]
                for j in range(i, k):
                    hess[i][j] += v * x[i] * x[j]
        for i in range(k):
            for j in range(i):
                hess[i][j] = hess[j][i]
            if i:
                grad[i] -= ridge * w[i]
                hess[i][i] += ridge
        step = timefit.solve(hess, grad)
        w = [wi + si for wi, si in zip(w, step)]
        if max(abs(s) for s in step) < 1e-6:
            break
    return w


random.seed(3)
xs, ys = [], []
for i in range(6000):
    r = round(min(0.999, max(0.05, random.betavariate(8, 1.5))), 4)
    xs.append(predictor.features(r, random.choice(["rev"] * 8 + ["lrn", "new"])))
    ys.append(1.0 if random.random() < r * 0.95 else 0.0)
t0 = time.perf_counter()
w_ref = reference_fit(xs, ys)
t_ref = time.perf_counter() - t0
t0 = time.perf_counter()
w_new = predictor.fit_logistic(xs, ys)
t_new = time.perf_counter() - t0
check(f"pass predictor: the same weights as fitting every row (|dw| {max(abs(a - b) for a, b in zip(w_ref, w_new)):.1e})",
      max(abs(a - b) for a, b in zip(w_ref, w_new)) < 1e-9, (w_ref, w_new))
check(f"pass predictor: fitted {t_ref / max(t_new, 1e-6):.1f}x faster ({1000 * t_ref:.0f} -> {1000 * t_new:.0f} ms, "
      "6000 answers)", t_new * 2.5 < t_ref, (t_ref, t_new))
w_warm = predictor.fit_logistic(xs, ys, w=w_new)
check("pass predictor: from the first fit's weights, the same answer", max(abs(a - b) for a, b in zip(w_warm, w_new))
      < 1e-9, (w_new, w_warm))

# -- today's reads and the answers' strip: only for the fields and the strip that show them
conf = rtconfig.get()
check("the default fields need nothing of today's", not rtbar.needs_today(conf), conf["bar_fields"])
check("a field of today's needs them", rtbar.needs_today(dict(conf, bar_fields=["elapsed", "streak"])))
check("the strip needs them", rtbar.needs_today(dict(conf, bar_progress=True)))
snaps, sent = [], []


class SnapEst:
    def snapshot(self, max_age=0.25, today=True):
        snaps.append(today)
        return {"done": 1, "segments": [[10, "rev", 3]] * 400}


bmw = types.SimpleNamespace(state="review", reviewer=types.SimpleNamespace(web=types.SimpleNamespace(
    eval=lambda js: sent.append(js))))
b = rtbar.Bar(bmw, SnapEst(), "rt_rwkv")
b.refresh()
check("the bar without the strip: today's reads skipped, no answers sent",
      snaps == [False] and '"segments": null' in sent[-1], (snaps, sent[-1][:200]))
c = rtconfig.get()
c["bar_progress"] = True
rtconfig.save(c)
b.refresh()
check("the bar with the strip: today's reads, the answers sent", snaps[-1] is True and '"segments": [[' in sent[-1],
      (snaps, sent[-1][:200]))
c["bar_progress"] = False
rtconfig.save(c)

# -- the dashboard's charts: x labels
days = [f"Dec {i % 31 + 1}" for i in range(365)]
idx = charts.label_places(days, 340 / 365, True)
check("365-day chart: the last day named, and none over another",
      idx[-1] == 364 and all(b - a == idx[-1] - idx[-2] for a, b in zip(idx, idx[1:])) and (idx[-1] - idx[-2]) * 340 / 365 >= 36, idx)
check("a count's labels are round numbers", charts.label_places([str(i) for i in range(1, 97)], 3.6, False) == [9, 19, 29, 39, 49, 59, 69, 79, 89],
      charts.label_places([str(i) for i in range(1, 97)], 3.6, False))
check("... or every one, with room", charts.label_places([str(i) for i in range(1, 8)], 40, False) == list(range(7)))

# ---------------------------------------------------------------- the settings (the phone)
window, panel = rtaddon.settings_window()
pump()
firsts = {}
for i in range(len(panel.pages)):
    panel.open_page(i)
    pump(0.05)
    page = panel.page(i)
    f, name = page.first, page.entry.name
    if f is None:
        firsts[name] = None
    elif f.header is not None:
        firsts[name] = ("heading", f.header.mapTo(page.widget(), QPoint(0, 0)).y() + f.header.contentsMargins().top())
    else:
        firsts[name] = ("group", f.group.mapTo(page.widget(), QPoint(0, 0)).y())
    panel.header.back.emit()
    pump(0.05)
# Preferences' own pages (the kit's cards): margins 4 at the top; a first group without a heading 12 below
# that (16), a first heading's text 22 (26)
wrong = {k: v for k, v in firsts.items() if v is not None and v[1] != (26 if v[0] == "heading" else 16)}
check("each page's first group where Preferences' pages have theirs (16 px down; a heading's text 26)",
      not wrong and any(v for v in firsts.values()), firsts)

panel.open_page(0)
pump(0.5)  # (slid in)
page = panel.page(0)
pal = panel.pal
card_colour = pal.card
row = page.first.group.shown()[0]


def pixel_at(w, x, y):
    img = window.grab().toImage()
    p = w.mapTo(window, QPoint(x, y))
    return img.pixelColor(p.x(), p.y()).name()


sheet = panel.styleSheet()
before = (pal.card.name(), pixel_at(row, row.width() // 2, 2))
env.theme(True)
gui_hooks.theme_did_change()
pump()
after = (pal.card.name(), pixel_at(row, row.width() // 2, 2))
check("the settings open on a page, theme to dark: the page is drawn dark (-69: kept its light)",
      before == ("#ffffff", "#ffffff") and after == ("#1c1c1e", "#1c1c1e") and panel.styleSheet() != sheet, (before, after))
check("its colours changed in place (the controls holding one follow)", pal.card is card_colour)
env.theme(False)
gui_hooks.theme_did_change()
pump()
back = (pal.card.name(), pixel_at(row, row.width() // 2, 2))
check("and back to light", back == ("#ffffff", "#ffffff"), back)
window.close()
pump()

# ---------------------------------------------------------------- the card's bar, the dashboard (Chromium)
WEB = os.path.join(ADDONS, "rt_rwkv", "web")
JS = rtaddon.bar_js(os.path.join(ADDONS, "rt_rwkv"))
CSS = open(os.path.join(WEB, "bar.css"), encoding="utf-8").read()
ANKI = open(os.path.join(paths.APP, "app_packages", "_aqt", "data", "web", "css", "webview.css"), encoding="utf-8").read()
PORTRAIT, LANDSCAPE = (462, 788), (1002, 380)
BOX = ("(()=>{const e=document.getElementById('rt-bar'),r=e.getBoundingClientRect();"
       "return {l:r.left,t:r.top,r:r.right,b:r.bottom,h:r.height,vw:innerWidth,vh:innerHeight,"
       "font:e.style.getPropertyValue('--rt-font')}})()")
HELP = """
window.msgs = []; window.pycmd = function (m) { msgs.push(m); };
window.__o = 0; Object.defineProperty(window, 'orientation', { get: function () { return window.__o; } });
window.touch = function (type, pts) {
  var el = document.querySelector('#rt-bar .rt-row');
  function T(p, i) { return new Touch({ identifier: i + 1, target: el, clientX: p[0], clientY: p[1], pageX: p[0], pageY: p[1] }); }
  var ts = pts.map(T), gone = (type === 'touchend' || type === 'touchcancel');
  el.dispatchEvent(new TouchEvent(type, { touches: gone ? [] : ts, targetTouches: gone ? [] : ts,
    changedTouches: ts.length ? ts : [T([0, 0], 0)], bubbles: true, cancelable: true }));
};
window.mid = function () { var r = document.querySelector('#rt-bar .rt-field').getBoundingClientRect();
  return [r.left + Math.min(20, r.width / 2), r.top + r.height / 2]; };
"""
SEVEN = ["elapsed", "remaining", "eta", "total", "done", "pace", "retention"]


def data(now, done=30):
    return {"now": now, "start": now - 600, "remaining": 1800, "card_seconds": 20, "done": done, "counts": [1, 2, 3],
            "card_shown_at": now - 120, "pace": 8.2, "retention": 0.9, "pred": 0.6,
            "segments": [[10, "rev", 3], [10, "lrn", 3], [10, "rev", 1], [10, "new", 3]] * 3}


async def new_page(browser, size, conf, safe=0, orientation=0, clock=False, anki=False):
    ctx = await browser.new_context(viewport={"width": size[0], "height": size[1]}, has_touch=True)
    pg = await ctx.new_page()
    if clock:
        await pg.clock.install(time=1_800_000_000_000)
    await pg.set_content(f"<html><head><style>{ANKI if anki else ''}{CSS} body{{margin:0}}</style></head>"
                         "<body><div id=qa>card</div></body></html>")
    await pg.add_script_tag(content=HELP)
    await pg.evaluate(f"window.__o={orientation}; var s=document.documentElement.style;"
                      f"s.setProperty('--kioku-safe-left','{safe}px'); s.setProperty('--kioku-safe-right','{safe}px');")
    await pg.add_script_tag(content=JS)
    await card(pg, conf)
    return pg


async def card(pg, conf, done=30):
    now = await pg.evaluate("Date.now()/1000")
    await pg.evaluate(f"rtBar.update({json.dumps(data(now, done))}, {json.dumps(conf)})")
    await pg.wait_for_timeout(80)


async def web():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        base = rtbar.display_conf(rtconfig.get())

        # -- a side's box taller than the page: fitted to it, 8 px in; its size again where it fits
        conf = dict(base, bar_region="right-column", bar_region_landscape="right-column", bar_font_size=28,
                    bar_fields=SEVEN, bar_progress=True, column_background=True)
        pg = await new_page(browser, LANDSCAPE, conf, safe=59, orientation=90)
        box = await pg.evaluate(BOX)
        fitted = int(box["font"][:-2]) if box["font"] else 0
        check(f"landscape, seven fields and the strip at 28 px: drawn at {fitted} px, all of it 8 px inside the page "
              "(ran off the top and bottom before)", 9 <= fitted < 28 and box["t"] >= 7.5 and box["b"] <= box["vh"] - 7.5,
              box)
        await card(pg, conf, done=31)
        again = await pg.evaluate(BOX)
        check("landscape, fitted: the next card doesn't move it or change its size",
              again["font"] == box["font"] and abs(again["t"] - box["t"]) < 0.5, (box, again))
        await pg.evaluate("window.__o = 0")
        await pg.set_viewport_size({"width": PORTRAIT[0], "height": PORTRAIT[1]})
        await pg.wait_for_timeout(150)
        tall = await pg.evaluate(BOX)
        check("turned upright: its own size again (28 px), on the page", tall["font"] == "28px" and tall["t"] >= 7.5 and
              tall["b"] <= tall["vh"] - 7.5, tall)
        await pg.evaluate("window.__o = 90")
        await pg.set_viewport_size({"width": LANDSCAPE[0], "height": LANDSCAPE[1]})
        await pg.wait_for_timeout(150)
        side = await pg.evaluate(BOX)
        check("and sideways again: fitted again", side["font"] == box["font"] and side["b"] <= side["vh"] - 7.5, side)
        # a pinch starts from the size drawn: pinched in a little, smaller than drawn (it went from 28 before,
        # so a pinch in made the box no smaller, or larger)
        await pg.evaluate("msgs.length = 0")
        await pg.evaluate("(()=>{var p=mid(); touch('touchstart',[[p[0],p[1]],[p[0]+60,p[1]]]);"
                          "touch('touchmove',[[p[0]+6,p[1]],[p[0]+54,p[1]]]); touch('touchend',[]);})()")
        await pg.wait_for_timeout(100)
        sizes = [int(m.split(":")[-1]) for m in await pg.evaluate("msgs") if m.startswith("rt_rwkv:size:")]
        check(f"a pinch in on the fitted box: from the size drawn ({fitted} px) to smaller",
              sizes and sizes[-1] == round(fitted * 0.8), (fitted, sizes))
        await pg.context.close()

        # -- the tick: ticks and changes to the page per minute, and nothing turned into text at a tick
        conf = dict(base)
        pg = await new_page(browser, PORTRAIT, conf, clock=True)
        await pg.evaluate("""window.__n = {timeouts: 0, muts: 0, json: 0};
            var _st = window.setTimeout; window.setTimeout = function (f, ms) { window.__n.timeouts++; return _st(f, ms); };
            var _js = JSON.stringify; JSON.stringify = function () { window.__n.json++; return _js.apply(JSON, arguments); };
            new MutationObserver(function (m) { window.__n.muts += m.length; }).observe(document.getElementById('rt-bar'),
              {subtree: true, childList: true, characterData: true, attributes: true});""")
        await pg.clock.run_for(180_000)
        n = await pg.evaluate("window.__n")
        per_min = n["timeouts"] / 3
        check(f"the tick: {per_min:.0f} a minute (1 s while the bar changes, 5 s once it doesn't), "
              f"{n['muts'] / 3:.1f} changes to the page a minute", per_min <= 20 and n["muts"] / 3 <= 4, n)
        check("the tick: the settings not turned into text at every tick (-70: once a card)", n["json"] == 0, n)
        await pg.context.close()

        # -- answer colours as the settings show them: a learning step amber, not Again's red
        pg = await new_page(browser, PORTRAIT, dict(base, bar_progress=True), anki=True)
        cols = await pg.evaluate("""(()=>{const g=s=>{const e=document.querySelector('#rt-bar '+s);
            return e && getComputedStyle(e).backgroundColor}; return {lrn:g('.rt-progress i.lrn'),
            again:g('.rt-progress i.again'), pass:g('.rt-progress i.pass'), mid:g('.rt-dot.mid')}})()""")
        check("the strip: a learning step amber, Again red, a pass green (with Anki's colours on the page, where "
              "learning is Again's red)", cols["lrn"] == "rgb(245, 158, 11)" and cols["again"] == "rgb(229, 72, 77)"
              and cols["pass"] == "rgb(34, 165, 91)", cols)
        check("the prediction's dot at 50-80 %: amber as well", cols["mid"] == "rgb(245, 158, 11)", cols)
        # loaded twice (the reviewer's page set up again): one bar, the same one
        await pg.evaluate("window.__first = window.rtBar")
        await pg.add_script_tag(content=JS)
        one = await pg.evaluate("[window.rtBar === window.__first, document.querySelectorAll('#rt-bar').length,"
                                "typeof window.rtBarPreview, typeof window.rtBarFactory]")
        check("bar.js loaded twice: one bar; no preview left over", one == [True, 1, "undefined", "undefined"], one)
        await pg.context.close()

        # -- the dashboard: charts drawn as wide as they show, so their text has one size; lines in iOS's colours, a
        # long header wraps
        from rt_rwkv.dashboard import page as dash_page, parts

        labels = [f"Dec {i + 1}" for i in range(30)]
        table = parts.table(("Factor", "Effect on answer time"), [(f"Your pace this sitting (per unit of log-time) {i}", parts.pill(f"×1.0{i}")) for i in range(3)])
        measure = """(()=>{const out = {charts: []};
            document.querySelectorAll('svg.chart').forEach(s => {
              const vb = s.viewBox.baseVal.width, scale = s.getBoundingClientRect().width / vb;
              const boxes = [...s.querySelectorAll('.xlab')].map(t => t.getBoundingClientRect());
              out.charts.push({px: parseFloat(getComputedStyle(s.querySelector('.xlab')).fontSize) * scale, scale,
                over: boxes.some((b, i) => i && b.left < boxes[i - 1].right + 2),
                out: boxes.some(b => b.right > s.closest('.card').getBoundingClientRect().right || b.left < s.closest('.card').getBoundingClientRect().left),
                labels: boxes.length, grid: getComputedStyle(s.querySelector('.grid')).stroke});
            });
            const t = document.querySelectorAll('table.t')[0];
            out.table = {scroll: t.scrollWidth, client: t.clientWidth};
            return out; })()"""
        res = {}
        for night in (False, True):
            for width in (PORTRAIT[0], 1000):
                pg = await browser.new_page(viewport={"width": width, "height": 900})
                redrawn = charts.fit(width - 64, width > 900)
                body = (parts.card("Wide", charts.stacked_bars(labels, [("Review", "rev", [10 + i % 7 for i in range(30)])], charts.MINUTES))
                        + parts.card("Line", charts.line_chart(labels, [("Seconds", "accent", [8 + i % 5 for i in range(30)])], charts.SECONDS))
                        + parts.card("Table", table))
                await pg.set_content(f"<html class='{'night-mode' if night else ''}'><head><style>{ANKI}{dash_page.styles()}"
                                     f"</style></head><body><main><div class='tab on'>{body}</div></main></body></html>")
                res[(night, width)] = await pg.evaluate(measure)
                res[(night, width)]["redrawn"] = redrawn
                await pg.close()
        ph, wd = res[(False, PORTRAIT[0])], res[(False, 1000)]
        # (13 since -138: at Text Size 85 % the page's px are 0.85 points, and 11 of them were 9)
        check("dashboard: every chart's text is 13 px with the phone's styles, narrow and on its side (drawn 1 to 1)",
              all(abs(c["px"] - 13) < 0.4 for r in res.values() for c in r["charts"]), res)
        check("... no label over the next or out of its card", not any(c["over"] or c["out"] for r in res.values() for c in r["charts"]), res)
        check("... more of them with more room", wd["charts"][0]["labels"] > ph["charts"][0]["labels"], (ph, wd))
        check("... another width: drawn again, the same: not", wd["redrawn"] and not charts.fit(1000 - 64, True))
        dk = res[(True, PORTRAIT[0])]
        check("dashboard on a phone, dark: the grid in iOS's line colour", dk["charts"][0]["grid"] == "rgb(50, 50, 53)", dk)
        check("dashboard on a phone: a long header wraps; the table fits its card (it scrolled sideways, "
              "'Effect on answer time' cut off)", ph["table"]["scroll"] <= ph["table"]["client"] + 1, ph["table"])
        await browser.close()


asyncio.run(web())

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
