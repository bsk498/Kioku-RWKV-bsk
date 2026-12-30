"""-114: Remaining Time beside a long review: the estimate is put together once a card, the cards' histories are read ahead on
the collection's own thread, the session is saved every tenth answer and as Kioku is left, and what the add-on learns from the
review log waits until the first screen is done.

Needs KIOKU_APP and KIOKU_REAL. RT_ADDONS: another copy of addons/.
"""
import importlib
import json
import math
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

paths.fakes(real_aqt=True)
import aqt  # noqa: E402

SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
folder = tempfile.mkdtemp(prefix="t114-")
shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(folder, "rt_rwkv"), ignore=shutil.ignore_patterns("__pycache__", "user_files"))
sys.path.insert(0, folder)
aqt.mw = None
import rt_rwkv  # noqa: E402
E, S, T, TF, TR, P, TN, H, W, A = (importlib.import_module("rt_rwkv." + m) for m in (
    "estimate", "session", "timemodel", "timefit", "tracker", "predictions", "training", "histories", "rwkv", "averages"))  # (rt_rwkv.estimate is a function)

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


class Tasks:
    """Anki's task manager: the work runs, and lands, when the test says so."""

    def __init__(self):
        self.waiting = []

    def run_in_background(self, work, done=None, uses_collection=True):
        self.waiting.append((work, done))

    def land(self):
        while self.waiting:
            work, done = self.waiting.pop(0)
            out = []

            def run(work=work, out=out):
                try:
                    out.append((work(), None))
                except Exception as e:
                    out.append((None, e))
            t = threading.Thread(target=run)
            t.start()
            t.join()
            value, error = out[0]

            def result(value=value, error=error):
                if error:
                    raise error
                return value
            if done:
                done(types.SimpleNamespace(result=result, exception=lambda error=error: error))


# --- the estimate --------------------------------------------------------------------------------------------------

random.seed(114)
now, rows, firsts, ids = time.time(), [], {}, []
for day in range(20):
    at = now - (20 - day) * 86400
    for i in range(150):
        at += 10
        new = random.random() < .12 or not ids
        cid = len(ids) + 1 if new else random.choice(ids)
        if new:
            ids.append(cid)
        ease = 1 if random.random() < .12 else 3
        rid = int(at * 1000) + i
        rows.append((rid, cid, ease, 1 if new else 20, int(1000 * min(60, random.lognormvariate(2.4 if ease == 1 else 2.0, .5))), 0 if new else 1))
        firsts.setdefault(cid, rid)
MODEL = TF.train_from_revlog(rows, firsts)
main = threading.main_thread()
DUE = 1500
scores = {10_000 + 7 * i: round(random.uniform(.3, .99), 4) for i in range(DUE)}
W._rs = types.SimpleNamespace(
    _rwkv_review_queue_score_maps={1: scores}, _rwkv_review_queue_score_map_for_deck=lambda r, did: scores,
    _rwkv_review_queue_target_map_for_deck=lambda r, did: {}, current_reviewer_retrievability=lambda r, card: scores.get(card.id),
    current_reviewer_diagnostics=lambda *a, **k: None)


def history(cid, heavy=False):
    n = 2 + cid % 7
    return (n, n * (MODEL.mu + (3.0 if heavy else .3) * ((cid % 11) / 11 - .5)), cid % 4, 3 + cid % 90)


class Bench:
    def __init__(self, heavy=False):
        self.tasks = Tasks()
        self.left = sorted(scores, key=scores.get)
        self.reviewer = types.SimpleNamespace(card=None, state="question", _review_card_generation=1, _rwkv_remaining_count_override=None,
                                              _v3=types.SimpleNamespace(counts=lambda: (0, (0, 0, len(self.left)))))
        col = types.SimpleNamespace(decks=types.SimpleNamespace(get_current_id=lambda: 1), crt=0,
                                    sched=types.SimpleNamespace(today=5, day_cutoff=now + 9000))
        self.mw = types.SimpleNamespace(col=col, state="review", reviewer=self.reviewer, taskman=self.tasks)
        self.tracker = TR.Tracker(lambda: 60, lambda c: scores.get(c.id))
        self.est = est = E.Estimator(self.mw, self.tracker)
        est.trainer.model = MODEL
        est.averages._values, est.averages._of_day = dict(A.DEFAULT_PRIORS), 5
        self.asked, self.drawn = [], []

        def read(col, cids):
            self.asked.append((threading.current_thread() is main, list(cids)))
            return {c: H.History(*history(c, heavy)) for c in cids}, {c: (5, 4) for c in cids}
        est.histories.read = read
        est.on_landed.append(lambda: self.drawn.append(est.snapshot(max_age=0, today=False)["remaining"]))
        self.tracker.session.start = now - 100
        self.show()

    def show(self):
        self.reviewer.card = types.SimpleNamespace(id=self.left[0], type=2, queue=2)
        self.reviewer._review_card_generation += 1

    def snap(self):
        return self.est.snapshot(max_age=0, today=False)

    def answer(self, ease=3):
        cid = self.left.pop(0)
        s = self.tracker.session
        s.answers.append(S.Answer(cid, "rev", ease, time.time(), 8.0, scores[cid], 7.5, 300.0, .1, .8, scores[cid], 8.0))
        self.est.answered(cid)
        self.show()


def mix(p, logs, common):
    good, bad = (min(math.exp(x + common), T.CAP_SECONDS) for x in logs)
    return p * good + (1 - p) * bad


def as_before(est, s, counts, pairs, at):
    """What the estimate was up to -113, card by card."""
    m, common = est.model, est.pace.terms(s, at)
    pri = est.averages.get()
    e_lrn = m.expected_seconds("lrn", hist_n=1, hist_sum=m.mu, **common)
    ranking, end, gone = pairs.ranking, pairs.end, pairs.answered
    order = [ranking.cards[i] for i in range(end) if i not in gone]
    if len(order) > H.MAX_SCORED_CARDS:
        order.sort(key=lambda x: (x[0] * 2654435761) & 0xFFFFFFFF)
    sample, rest = order[:H.MAX_SCORED_CARDS], order[H.MAX_SCORED_CARDS:]
    cl, extra = m.common_log(**common), pri["a_lapse"] * e_lrn
    logs = {c: m.card_logs("rev", *est.histories.of(c)) for c, _ in sample}
    per = [mix(p, logs[c], cl) + (1 - p) * extra for c, p in sample]
    if rest:
        good = sum(mix(1.0, x, cl) for x in logs.values()) / len(logs)
        bad = sum(mix(0.0, x, cl) for x in logs.values()) / len(logs) + extra
        per += [p * good + (1 - p) * bad for _, p in rest]
    n_new, n_lrn, n_rev = counts
    total = n_new * (m.expected_seconds("new", **common) + max(0.0, pri["a_new"] - 1.0) * e_lrn) + n_lrn * pri["a_lrn"] * e_lrn
    return (total + sum(per) + max(0, n_rev - len(per)) * (sum(per) / len(per))) * est.pace.factor(s)


for heavy in (False, True):
    b = Bench(heavy)
    b.snap()
    b.tasks.land()
    s, est = b.tracker.session, b.est
    worst = 0.0
    for i, counts in enumerate(((0, 0, 1500), (12, 3, 1400), (0, 1, 350), (2, 0, 90), (0, 0, 1700))):
        pairs = est._reviews_left(s, counts[2])[0]
        got = est._by_model(s, counts, est.averages.get(), pairs, .8, now + 600 * i, True)
        worst = max(worst, abs(got / as_before(est, s, counts, pairs, now + 600 * i) - 1))
    check("the same estimate as before" + (", with cards at the 60 s cap" if heavy else ""), worst < 1e-9, worst)

b = Bench()
sampled = [0]
sample_cards = H.sample_cards


def counted(pairs):
    sampled[0] += 1
    return sample_cards(pairs)


H.sample_cards = counted
b.snap()
b.tasks.land()
early = [cids for on_main, cids in b.asked if on_main]
check("the first card: no history is waited for but its own", sum(map(len, early)) <= 1, [len(c) for c in early])
check("... which come from another thread, and it is drawn again", b.drawn and b.asked and len(b.drawn) >= 2, b.drawn)
after = b.snap()["remaining"]
check("... close to what it said first", abs(b.drawn[0] / after - 1) < .1, b.drawn[0], after)
b.tasks.land()
b.asked.clear()
sampled[0] = 0
CARDS = 200
for i in range(CARDS):
    b.snap()  # the question
    b.reviewer.state = "answer"
    b.snap()  # the flip
    b.reviewer._rwkv_remaining_count_override = (b.reviewer._review_card_generation, types.SimpleNamespace(
        new_count=0, learning_count=0, review_count=len(b.left)))
    b.snap()  # RWKV's counts landed
    b.tasks.land()
    b.reviewer.state = "question"
    b.answer(1 if i % 9 == 0 else 3)
H.sample_cards = sample_cards
check("200 cards: the reviews to come are gone through once a card, not at each of its estimates", sampled[0] <= 1.2 * CARDS, sampled[0])
waited = [c for on_main, c in b.asked if on_main]
check("... and no history is waited for", len(waited) <= .02 * CARDS, len(waited))
check("... but read ahead, many at a time", len(b.asked) < .2 * CARDS, len(b.asked))
b.asked.clear()
b.snap()
fresh = as_before(b.est, b.tracker.session, (0, 0, len(b.left)), b.est._reviews_left(b.tracker.session, len(b.left))[0], b.est._kept[1])
check("... and the estimate is still the same", abs(b.snap()["remaining"] / fresh - 1) < 1e-3, b.snap()["remaining"], fresh)

b = Bench()
b.snap()
b.tasks.waiting, held = [], b.tasks.waiting
b.tasks.waiting = held
b.tasks.land()
target = b.left[0]
b.est.histories.forget_collection()
b.snap()
b.answer()  # while its history is being read
b.tasks.land()
check("answered while it was read: the old history isn't kept", target not in b.est.histories._kept, b.est.histories._kept.get(target))
n = b.tracker.session.answers.pop().cid  # undone
b.left.insert(0, n)
b.show()
undone = b.snap()["remaining"]
b.tasks.land()
check("an answer taken back: its card counts again", len(b.est._reviews_left(b.tracker.session, len(b.left))[0]) == DUE)
b.mw.state = "overview"
b.est.histories.forget_collection()
b.asked.clear()
b.tracker.ensure()
b.mw.col.sched.counts = lambda: (0, 0, len(b.left))
b.est.deck_estimate()
check("the overview: no history is waited for", b.asked == [], len(b.asked))
b.tasks.land()
check("... they are read on another thread (and the page is told: t130_rt)", b.asked and not b.asked[0][0], len(b.asked))

# --- the session's file ----------------------------------------------------------------------------------------------

TR.CURRENT_FILE = os.path.join(folder, "current.json")
S.HISTORY_FILE = os.path.join(folder, "history.json")
P.PREDICTIONS_FILE = os.path.join(folder, "predictions.json")
t = TR.Tracker(lambda: 60, lambda c: None)
t.session.start = now
written = []
save = t.save
t.save = lambda background=False: (written.append(len(t.session.answers)), save(background=False))


def answered(n):
    for _ in range(n):
        t.session.answers.append(S.Answer(1, "rev", 3, time.time(), 8.0, .9, 7.5, 300.0, .1, .8, .9, 8.0))
        t.save_soon()
        t.save_waiting()


answered(9)
check("nine answers: not written yet", written == [], written)
answered(31)
check("... then every tenth", written == [10, 20, 30, 40], written)
answered(3)
t.left_review()
check("... and all of them as the review is left", written[-1] == 43 and not t.unsaved, written)

# --- the add-on ---------------------------------------------------------------------------------------------------------


class AM:
    def getConfig(self, name):
        return None

    def writeConfig(self, name, conf):
        pass

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": None}

    def allAddons(self):
        return []

    def isEnabled(self, name):
        return False


def fresh_addon():
    tasks, shots = Tasks(), []
    mw = types.SimpleNamespace(col=types.SimpleNamespace(sched=types.SimpleNamespace(today=5, day_cutoff=time.time() + 9000), crt=0,
                                                         db=types.SimpleNamespace(all=lambda *a: [])),
                               state="deckBrowser", reviewer=types.SimpleNamespace(card=None), taskman=tasks, addonManager=AM(),
                               progress=types.SimpleNamespace(single_shot=lambda ms, fn, *a: shots.append((ms, fn))))
    return rt_rwkv.Addon(mw), mw, tasks, shots


def fire(shots, least=0):
    now_, shots[:] = [x for x in shots if x[0] >= least], [x for x in shots if x[0] < least]
    for _, fn in now_:
        fn()


os.makedirs(os.path.dirname(TN.MODEL_FILE), exist_ok=True)
MODEL.meta["trained_at"] = time.time() - 86400 * 2
with open(TN.MODEL_FILE, "w", encoding="utf-8") as f:
    f.write(MODEL.to_json())
with open(A.PRIORS_FILE, "w", encoding="utf-8") as f:
    json.dump({"day": 4, "crt": 0, "priors": {**A.DEFAULT_PRIORS, "t_rev": 11.0}}, f)
random.seed(3)
with open(P.PREDICTIONS_FILE, "w", encoding="utf-8") as f:
    json.dump([[now - 9000 + i, .8, random.random() < .8, "rev", 300.0, .1, .8, round(random.uniform(.5, .98), 3)] for i in range(400)], f)

addon, mw, tasks, shots = fresh_addon()
addon.on_profile_open()
check("Kioku opens: the review log isn't read with the first screen", tasks.waiting == [], len(tasks.waiting))
check("... the model and yesterday's averages are there", addon.est.model is not None and addon.est.averages.get()["t_rev"] == 11.0
      and tasks.waiting == [], len(tasks.waiting))
check("... and it is read a few seconds later", any(5000 <= ms <= 15000 for ms, _ in shots), [ms for ms, _ in shots])
fire(shots, 5000)
busy = len(tasks.waiting)
tasks.land()
check("... then", busy >= 2 and addon.est.predictor.fit is not None, busy)
fit = addon.est.predictor.fit

addon, mw, tasks, shots = fresh_addon()
addon.on_profile_open()
check("the next start has the pass predictor at once", addon.est.predictor.fit is not None and addon.est.predictor.fit["w"] == fit["w"])
mw.state = "review"
fire(shots, 5000)
check("a review begun meanwhile isn't disturbed", tasks.waiting == [], len(tasks.waiting))
mw.state = "overview"
addon.on_state_change("overview", "review")
fire(shots, 1000)
check("... it follows once the review is left", len(tasks.waiting) >= 1, len(tasks.waiting))

addon, mw, tasks, shots = fresh_addon()
os.remove(TN.MODEL_FILE)
addon.on_profile_open()
mw.state = "review"
fire(shots, 5000)
check("nothing learnt yet, the very first time: learnt also during a review", len(tasks.waiting) >= 1, len(tasks.waiting))
addon, mw, tasks, shots = fresh_addon()
addon.on_profile_open()
addon.on_profile_close()
mw.col = None
fire(shots, 5000)
check("the profile closed before that: nothing", tasks.waiting == [], len(tasks.waiting))

from aqt.qt import Qt  # noqa: E402

addon, mw, tasks, shots = fresh_addon()
t = addon.tracker
t.session.start = now
t.session.answers.append(S.Answer(1, "rev", 3, time.time(), 8.0, .9, 7.5, 300.0, .1, .8, .9, 8.0))
t.save_soon()
t.save_waiting()
if os.path.exists(TR.CURRENT_FILE):
    os.remove(TR.CURRENT_FILE)
seen = getattr(addon, "on_app_state", lambda state: None)
seen(Qt.ApplicationState.ApplicationActive)
early = os.path.exists(TR.CURRENT_FILE)
seen(Qt.ApplicationState.ApplicationInactive)
check("Kioku left in the middle of a review: written before iOS stops it", not early and os.path.exists(TR.CURRENT_FILE))
was = os.path.getmtime(TR.CURRENT_FILE) if os.path.exists(TR.CURRENT_FILE) else 0
seen(Qt.ApplicationState.ApplicationSuspended)
check("... once", was and os.path.getmtime(TR.CURRENT_FILE) == was)

print("all passed" if not failed else f"FAILED {len(failed)}: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
