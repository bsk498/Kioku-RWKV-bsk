"""-124: Remaining Time's own work out of the way of the next card: the predictions kept are written once that card is up; the Accuracy
tab replays only the answers its sessions can depend on, with the same numbers; the RWKV tab's load chart puts each answer in its bar.

Needs KIOKU_APP and KIOKU_REAL.
"""
import bisect
import importlib
import os
import random
import shutil
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

paths.fakes(real_aqt=True)
import aqt  # noqa: E402

SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
folder = tempfile.mkdtemp(prefix="t124-")
shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(folder, "rt_rwkv"), ignore=shutil.ignore_patterns("__pycache__", "user_files"))
sys.path.insert(0, folder)
aqt.mw = None
import rt_rwkv  # noqa: E402
S, T, TF = (importlib.import_module("rt_rwkv." + m) for m in ("session", "timeeval", "timefit"))

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- the predictions kept ------------------------------------------------------------------------------------------------------------
flushed = []
Addon = next(c for c in vars(rt_rwkv).values() if isinstance(c, type) and hasattr(c, "_deferred_refresh"))
tracker = types.SimpleNamespace(pending_predictions=[], save_waiting=lambda: flushed.append("session"),
                                flush_predictions=lambda background=False: flushed.append(background))
addon = types.SimpleNamespace(bar=types.SimpleNamespace(refresh=lambda: flushed.append("box")), tracker=tracker, _took=lambda began: None)
for waiting, want in ((0, ["box", "session"]), (49, ["box", "session"]), (50, ["box", "session", True]), (51, ["box", "session", True])):
    flushed.clear()
    tracker.pending_predictions = [0] * waiting
    Addon._deferred_refresh(addon)
    check(f"{waiting} predictions kept, the next card up: " + ("written on a thread of its own, after the box" if waiting > 49 else "not yet"),
          flushed == want, flushed)
from aqt.qt import Qt  # noqa: E402

for state, want in ((Qt.ApplicationState.ApplicationInactive, []), (Qt.ApplicationState.ApplicationSuspended, [False])):
    flushed.clear()
    tracker.unsaved = 0
    Addon.on_app_state(addon, state)
    check(f"Kioku left, {state.name}: the predictions waiting are " + ("written before iOS stops it" if want else "left alone"), flushed == want, flushed)
source = open(os.path.join(SRC, "rt_rwkv", "tracker.py"), encoding="utf-8").read()
answer = source[source.index("def on_answer("):]
answer = answer[:answer.index("\n    def ", 10)]
check("... and not as an answer is given, while the next card is fetched", "flush_predictions" not in answer)

# --- the Accuracy tab's replay -------------------------------------------------------------------------------------------------------
DAY = 86400e3


def history(seed, days=12, per=90, cards=300):
    rng, rows, seen = random.Random(seed), [], {}
    for day in range(days):
        t = 1.70e12 + day * DAY
        for _ in range(per):
            t += rng.randint(4000, 20000)
            card = rng.randrange(cards)
            had = seen[card] = seen.get(card, -1) + 1
            took = rng.choice((60000, 60000, rng.randint(500, 59900))) if seed % 3 == 0 else rng.choice((rng.randint(2000, 25000),) * 20 + (60000,))
            rows.append((int(t), card, rng.choice((1, 3, 3, 3, 3, 3, 3, 4)), 10, took, rng.choice((0, 1, 1, 1, 2, 5)) if had else 0))
    first = {}
    for r in rows:
        first.setdefault(r[1], r[0])
    return rows, first


unequal, compared = [], 0
for seed in range(1, 25):
    rows, first = history(seed)
    model = TF.train_from_revlog(rows, first)
    if model is None:
        continue
    days = {}
    for r in rows:
        days.setdefault(int((r[0] - 1.70e12) // DAY), []).append(r[0] / 1000)
    spans = [(v[0], v[-1]) for _, v in sorted(days.items())]
    if seed % 2:
        rng = random.Random(seed)
        spans = [(a - rng.choice((0, 1.5, 5, 700)), a + (b - a) * rng.random()) for a, b in spans]
    before = (rows[0][0] / 1000 - 1e6, rows[0][0] / 1000 - 9e5)  # (a session before them all: everything is replayed)
    for n in (1, 3, 11):
        compared += 1
        if T.session_errors(model, rows, first, spans[-n:]) != T.session_errors(model, rows, first, [before] + spans[-n:]):
            unequal.append((seed, n))
check("Accuracy: the newest sessions' numbers are exactly those of a whole replay", compared >= 45 and not unequal, compared, unequal[:5])
steps = [0]
real = T.predict_unknown


def counted(*args):
    steps[0] += 1
    return real(*args)


T.predict_unknown = counted
T.session_errors(model, rows, first, spans[-1:])
T.predict_unknown = real
check("... without going through all of them", 0 < steps[0] < len(rows) // 3, steps[0], len(rows))

# --- the RWKV tab's load chart -------------------------------------------------------------------------------------------------------
loads = importlib.import_module("rt_rwkv.dashboard.loads_part")
source = open(loads.__file__, encoding="utf-8").read()
check("load chart: one look for each answer's bar", "counts[bisect.bisect_right(EDGES, max(ms, 0)) - 1] += 1" in source)
lbins = loads.EDGES
rng = random.Random(1)
values = [*lbins, -5, 0, 1e9, *(rng.uniform(-10, 2 * lbins[-1]) for _ in range(5000))]
check("... the same as the last limit it reaches", lbins == sorted(lbins) and lbins[0] == 0 and all(
    bisect.bisect_right(lbins, max(v, 0)) - 1 == max(j for j, edge in enumerate(lbins) if max(v, 0) >= edge) for v in values), lbins)

print("all passed" if not failed else f"FAILED {len(failed)}: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
