"""-130: Remaining Time asks less of the main thread, with the same numbers: the ranking's order and sums are made where it
is ranked, a sitting's pace once an answer, the predictions log grows as text; a deck's page is told when RWKV's ranking is
there. Plain Python, without the app.
"""
import importlib
import json
import os
import random
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(os.path.dirname(HERE), "addons")]
sys.modules.setdefault("aqt", types.ModuleType("aqt")).mw = None
P, PR, R, H, S, PA, T, E, B, C = (importlib.import_module(f"rt_rwkv.{n}") for n in (
    "predictions", "predictor", "rwkv", "histories", "session", "pace", "timemodel", "estimate", "bar", "config"))
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


rnd = random.Random(130)

# --- the queue: as when it was walked for each estimate ----------------------------------------------------------------
wrong, before = [], None
for case in range(400):
    H.MAX_SCORED_CARDS = most = rnd.choice([5, 40, 400])
    n = rnd.randint(1, 700)
    items = sorted((rnd.choice([rnd.random(), .5]), cid) for cid in rnd.sample(range(1, 5000), n))
    ranking = R.ranking_of(items, before if case % 2 else None)
    before = ranking
    answered = {cid for _r, cid in rnd.sample(items, rnd.randint(0, min(n, 30)))} | {9999}
    count = rnd.randint(1, 900)
    old = [(cid, r) for r, cid in items if cid not in answered][:count]
    new = R.coming(ranking, count, answered)
    sample = old if len(old) <= most else sorted(old, key=lambda x: (x[0] * 2654435761) & 0xFFFFFFFF)[:most]
    got, after = H.sample_cards(new)
    if len(new) != len(old) or abs(new.sum_r - sum(r for _c, r in old)) > 1e-9 or got != sample or set(after) & set(got) or not set(after) <= set(old):
        wrong.append(case)
check("400 queues: the same cards, sums and sample as gone through one by one", not wrong, wrong[:5])

# --- a sitting ------------------------------------------------------------------------------------------------------------


def sitting_before(s, now):
    first, next_at = len(s.answers), now
    for i in range(len(s.answers) - 1, -1, -1):
        if next_at - s.answers[i].at > T.SITTING_BREAK:
            break
        first, next_at = i, s.answers[i].at - s.answers[i].active
    answers = s.answers[first:]
    pace = [T.log_seconds(1000 * (a.taken or a.active)) for a in answers if (a.taken or a.active) > 0]
    return pace[-T.PACE_WINDOW:], (now - next_at) / 60.0 if answers else 0.0


def answer(at):
    active = rnd.choice([0.0, rnd.uniform(1, 60)])
    return S.Answer(rnd.randint(1, 99), "rev", rnd.choice([1, 3]), at, active, .9, rnd.choice([None, rnd.uniform(1, 60)]), 300.0, .1, .8, .9, 8.0)


wrong = 0
for _ in range(200):
    s, pace, at = S.Session(), PA.Pace(), 1e9
    for _k in range(rnd.randint(0, 60)):
        at += rnd.choice([5, 60, 700, 4000])
        s.answers.append(answer(at))
        if rnd.random() < .2:
            s.answers.pop()  # (an answer taken back)
        for later in (0, 3, 5000):
            terms, (vals, minutes) = pace.terms(s, at + later), sitting_before(s, at + later)
            wrong += terms["pace_vals"][-T.PACE_WINDOW:] != vals or abs(terms["sitting_min"] - minutes) > 1e-9
        wrong += s.figures() != (s.seconds_per_answer(), s.active_seconds(), s.review_retention())
check("a sitting's pace and a session's figures, kept from one estimate to the next: the same", not wrong, wrong)

# --- the predictions log -----------------------------------------------------------------------------------------------------
folder = tempfile.mkdtemp()
P.PREDICTIONS_FILE = os.path.join(folder, "predictions.json")
PR.PREDICTOR_FILE = os.path.join(folder, "predictor.json")


def row(i):
    r = [1790000000 + i, rnd.choice([None, rnd.random()]), rnd.random() < .8, rnd.choice(["rev", "lrn", "new"]),
         rnd.choice([None, 312.4, 1e-7]), None, .8123, None]
    return r[:4] if rnd.random() < .2 else r


wrong, parsed = 0, []
plain_read, P.read_json = P.read_json, lambda path: (parsed.append(1), plain_read(path))[1]
for case in range(150):
    P.KEEP = rnd.choice([20, 60, 200])
    want = [row(i) for i in range(rnd.randint(1, P.KEEP))]
    P.save_json(P.PREDICTIONS_FILE, want)
    for _step in range(3):
        new = [P.Prediction(*(row(i) + [None] * 4)[:8]) for i in range(rnd.randint(1, 15))]
        want = (want + [list(x) for x in new])[-P.KEEP:]
        P.save_predictions(new)
        wrong += open(P.PREDICTIONS_FILE).read() != json.dumps(want)
check("the log after 450 writes: byte for byte what it was before", not wrong, wrong)
check("... without reading it as lists", not parsed, len(parsed))
for name, text in (("no file", None), ("an empty one", "[]"), ("one cut off", "[[1, 2"), ("something else", '{"a": 1}')):
    os.path.exists(P.PREDICTIONS_FILE) and os.remove(P.PREDICTIONS_FILE)
    if text is not None:
        open(P.PREDICTIONS_FILE, "w").write(text)
    P.save_predictions([row(1), row(2)])
    check(f"... {name}: starts anew", len(json.load(open(P.PREDICTIONS_FILE))) == 2)
P.KEEP = 5
P.save_predictions([row(i) for i in range(9)])
check("... more rows at once than are kept: the newest", len(json.load(open(P.PREDICTIONS_FILE))) == 5)

# --- the pass predictor ---------------------------------------------------------------------------------------------------------
P.KEEP = 20000
P.save_json(P.PREDICTIONS_FILE, [[i, r := rnd.uniform(.4, .99), rnd.random() < r, "rev", None, None, None, None] for i in range(1000)])
fits = []
PR.in_background = lambda mw, work, done, **k: (fits.append(1), done(types.SimpleNamespace(result=work)))
predictor = PR.PassPredictor()
predictor.retrain(None, 3)
check("no fit yet: it learns from what there is", len(fits) == 1 and predictor.fit is not None)
for _ in range(6):
    predictor.retrain(None, 3)
check("a review left after three answers, six times: no fit", len(fits) == 1, len(fits))
predictor.retrain(None, 3)
check("... until they are twenty", len(fits) == 2, len(fits))
predictor.retrain(None, 50)
check("fifty answers: at once, as before", len(fits) == 3, len(fits))


def started():
    """Kioku opened again: the fit kept, and what came after it."""
    again = PR.PassPredictor()
    assert again.load()
    return again


check("Kioku opened again: nothing new since the fit", started().unlearned == 0 and PR.read_json(PR.PREDICTOR_FILE)["fit"]["until"] == 999)
for sitting in range(4):  # (seven answers, then the app is closed)
    P.save_predictions([[1000 + 7 * sitting + i, .8, True, "rev", None, None, None, None] for i in range(7)])
    predictor = started() if not sitting else predictor
    predictor.retrain(None, 7)
    predictor = PR.PassPredictor()
    predictor.load()
check("short sittings add up over the app's starts: a fit after twenty, one", len(fits) == 4 and predictor.unlearned == 7, len(fits), predictor.unlearned)
opened, reads = open, []
P.open = lambda path, *a, **k: reads.append(path) or opened(path, *a, **k)
P.read_text = lambda path: reads.append("all") or None
check("... counted from the file's end", started().unlearned == 7 and reads == [P.PREDICTIONS_FILE], reads)
del P.open
for name, text in (("gone", None), ("empty", ""), ("no rows", "[]"), ("cut off", "[[10"), ("odd", "[[x, 1], [5]]")):
    os.path.exists(P.PREDICTIONS_FILE) and os.remove(P.PREDICTIONS_FILE)
    text is None or opened(P.PREDICTIONS_FILE, "w").write(text)
    check(f"... a log that is {name}: 0, and no error", P.logged_after(900, 20) == 0)

# --- a deck's page ----------------------------------------------------------------------------------------------------------------
told, est = [], types.SimpleNamespace(deck_estimate=lambda counts=None: {"counts": (0, 0, 9), "remaining": 600.0 if counts is None else 900.0,
                                                                         "avgp": None if counts is None else .65})
mw = types.SimpleNamespace(state="overview", web=types.SimpleNamespace(eval=told.append))
C.get = lambda: dict(C.DEFAULTS)
bar = B.Bar(mw, est, "rt_rwkv") if hasattr(B, "Bar") else None
content = types.SimpleNamespace(table="")
bar.on_overview(None, content)
check("a deck's page: the estimate there is", "About <b>10m" in content.table and "expected recall" not in content.table, content.table)
bar.landed()
check("RWKV's ranking is there: the text on the page is changed, nothing drawn again", len(told) == 1 and B.FINISH in told[0]
      and "15m" in told[0] and "expected recall" in told[0], told)
est.deck_estimate = lambda counts=None: {"counts": (0, 0, 0), "remaining": 0, "avgp": None}
bar.on_overview(None, types.SimpleNamespace(table=""))
bar.landed()
check("nothing due: nothing to change", len(told) == 1, told)
mw.state = "deckBrowser"
bar.landed()
check("another screen: nothing", len(told) == 1, told)
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.exit(1 if failed else 0)
