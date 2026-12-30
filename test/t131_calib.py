"""-131: Settings › RWKV › Calibration (rwkvcalib.py), with real taps in Chromium (web94) and a real collection.

- The sums: groups of 5%, a review of the edge in the right one, how far off they are.
- The reviews of a range: days counted back from today, read a month at a time, today's added as they are now; reviews
  without a prediction counted apart; Remaining Time's own list where the fork kept nothing; none of another profile's.
- The page: its rows and graph, another range, a range chosen while one is read, on the screen as soon as it is.
"""
import math
import random
import sys
import time
import types
from concurrent.futures import Future

import web94  # (first: it puts Anki on the path)

import aqt  # noqa: E402
import kioku  # noqa: E402

from kioku.custom.rwkv import rwkvcalib as calib, rwkvlog  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
b = web94.Bench()
mw = b.env.mw
col, db = mw.col, mw.col.db


def at_once(task, on_done=None, args=None, **_k):
    done = Future()
    try:
        done.set_result(task(**(args or {})))
    except Exception as e:
        done.set_exception(e)
    if on_done is not None:
        on_done(done)
    return done


kioku.background = types.SimpleNamespace(refresh=lambda *_a: None)  # (Kioku's, for iOS)
mw.taskman.run_in_background = mw.taskman.with_progress = at_once
mw.update_undo_actions = mw.autosave = lambda *_a: None
theirs = []
mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: theirs.append(1), monitor=types.SimpleNamespace(current=("ready", "Context loaded"), folder=None))

# --- the sums ----------------------------------------------------------------------------------------------------------------------
groups = calib.grouped([(True, 0.0), (False, 0.049), (True, 0.05), (True, 0.92), (False, 0.93), (True, 1.0)])
check("groups of 5%: 0 and 100% are in the first and the last", [g[0] for g in groups] == [2, 1] + [0] * 16 + [2, 1], [g[0] for g in groups])
check("... remembered, and the sum expected", groups[18][1] == 1 and math.isclose(groups[18][2], 1.85), groups[18])
exact = [calib.NONE] * 20
exact[17], exact[18] = (100, 87, 87.0), (300, 279, 279.0)
check("exact: no error", calib.error(exact) == 0, calib.error(exact))
exact[17], exact[18] = (100, 77, 87.0), (300, 279, 279.0)
check("a quarter of them 10 points off: 5", math.isclose(calib.error(exact), 0.05), calib.error(exact))
check("no reviews: none", calib.error([calib.NONE] * 20) is None)

# --- what is read --------------------------------------------------------------------------------------------------------------------
rwkvlog.EXPECTED = rwkvlog.EXPECTED.replace(rwkvlog.TABLE, "temp.kc_p")
db.execute("create temp table kc_p (revlog_id integer not null, prediction real, source text, updated_at integer, sample_role text, "
           "fold_index integer, primary key (revlog_id, sample_role, fold_index, source))")
db.execute("delete from revlog")
end = int(time.time()) + 22 * 3600
type(col.sched).day_cutoff = property(lambda _s: end)
start, DAY = (end - 86400) * 1000, rwkvlog.DAY_MS
random.seed(4)


def answer(at, ease=3, p=None, kind=1):
    db.execute("insert into revlog values (?,?,-1,?,10,9,2500,4000,?)", at, at % 1000, ease, kind)
    if p is not None:
        db.execute("insert into temp.kc_p values (?,?,'rwkv_review',1,'final_fit',-1)", at, p)


for i in range(400):  # 200 days, two a day: 90% expected, 80% remembered
    answer(start - i * DAY // 2 - 5, 1 if i % 5 == 0 else 3, 0.9)
answer(start - 3 * DAY - 9, 3)  # without a prediction
answer(start - 3 * DAY - 8, 3, 0.5, kind=0)  # a learning step
answer(start, 3, 0.3)  # the last ms of yesterday
answer(start + 1, 1, 0.3)  # the first of today
got, without = calib.read_groups(col, start, 0)
check("all reviews before today: with a prediction 401, without 1, no learning step", calib.total(got)[0] == 401 and without == 1, calib.total(got), without)
check("... those of yesterday's last ms, not today's first", got[6][:2] == (1, 1), got[6])
week, _ = calib.read_groups(col, start, 7)
check("the last 7 days are today and the six before it", calib.total(week)[0] == 13, calib.total(week))
spans, select = [], rwkvlog.select
rwkvlog.select = lambda c, sql, *args: spans.append(args) or select(c, sql, *args)
year, _ = calib.read_groups(col, start, 365)
check("a year: a month at a time, without a gap", max(b_ - a for a, b_ in spans) <= 30 * DAY and all(x[0] == y[1] for x, y in zip(spans, spans[1:]))
      and spans[0][1] == start and spans[-1][0] == start - 364 * DAY and year == got, len(spans))
spans.clear()
left = iter((True, True, False))
calib.read_groups(col, start, 365, lambda: next(left))
check("... left out once nobody wants it", len(spans) == 2, len(spans))
rwkvlog.select = select
logged = rwkvlog.logged
rwkvlog.logged = lambda: [((start - 2 * DAY) // 1000, True, 0.72), ((start - 2 * DAY) // 1000 + 1, False, 0.74), (start // 1000 + 5, True, 0.7),
                          ((start - 40 * DAY) // 1000, True, 0.7)]
check("with predictions of the fork's, Remaining Time's list isn't asked", calib.read_groups(col, start, 30)[0][14] == calib.NONE)
db.execute("delete from temp.kc_p")
got, without = calib.read_groups(col, start, 30)
check("the fork kept nothing: Remaining Time's, of the range", calib.total(got)[:2] == (2, 1) and got[14][0] == 2, calib.total(got))
check("... and the rest without a prediction", without == 58, without)
rwkvlog.logged = logged

# --- the page ------------------------------------------------------------------------------------------------------------------------------
db.execute("delete from revlog")
for i in range(6000):
    p = min(0.99, max(0.06, random.betavariate(6, 1.3)))
    answer(start - 60_000 * (30 * i + 1), 3 if random.random() < p else 1, p)
for i in range(5):
    answer(start + 1000 * i + 1000, 3, 0.95)
answer(start + 9000, 3)
rwkvlog.forget()


def value(name):
    return b.row(name).locator(".v").inner_text()


p = b.open()
b.tap("RWKV")
check("RWKV's page leads to it", "Calibration" in b.rows(), b.rows())
b.tap("Calibration")
rows = b.rows()
check("its rows", rows[:7] == ["Range", "Predicted", "Remembered", "Difference", "Average Error", "Reviews", "Without a Prediction"], rows)
in90 = 89 * 48 + 5
check("the last 90 days, today with them", abs(int(value("Reviews").replace(",", "")) - in90) <= 1, value("Reviews"), in90)
check("... and today's one without a prediction", value("Without a Prediction") == "1", value("Without a Prediction"))
groups = calib.now.groups()
n, ok, e = calib.total(groups)
check("predicted, remembered, their difference", (value("Predicted"), value("Remembered")) == (f"{100 * e / n:.0f}%", f"{100 * ok / n:.0f}%")
      and value("Difference") == f"{100 * (ok - e) / n:+.1f} pts".replace("-", "−"), value("Predicted"), value("Remembered"), value("Difference"))
n9, ok9, _ = calib.add(groups[18], groups[19])
check("a table of the tenths", value("R 90–100%") == f"{100 * ok9 / n9:.0f}% of {n9:,}", value("R 90–100%"))
tall = b.view.evaluate("() => [...document.querySelectorAll('.pg:not(.off) img')].map(i => i.getBoundingClientRect().height).filter(h => h > 60)")
check("a graph, whole", len(tall) == 1 and round(tall[0]) == calib.Curve(calib.now.groups).height(), tall)


def pick(name):
    b.row("Range").locator("select").select_option(label=name)
    b.settle()


before = value("Reviews")
pick("Last 7 Days")
check("another range: its reviews", value("Reviews") == "293" and calib.now.days == 7, value("Reviews"))
waiting = []
mw.taskman.run_in_background = lambda task, on_done=None, args=None, **_k: waiting.append((task, on_done))
pick("Last 30 Days")
pick("All Reviews")
check("while it is read: nothing said of it", value("Reviews") == "–" and "Predicted" in b.rows(), value("Reviews"))
host = b.host
host.poll.stop()  # (its look once a second)
host.poll.start = lambda *_a: None
while waiting:
    at_once(*waiting.pop(0))
    b.pump()
check("the range chosen last is the one that is shown, as soon as it is read", value("Reviews") == "6,005", value("Reviews"))
check("... the other isn't kept", 30 not in calib.now.kept, list(calib.now.kept))
mw.taskman.run_in_background = at_once

# a read that fails: said, then tried again by itself
later = []
timer, calib.QTimer = calib.QTimer, types.SimpleNamespace(singleShot=lambda ms, fn: later.append((ms, fn)))
real_select = rwkvlog.select


def broken(c, sql, *a):
    if "materialized" in sql:
        raise RuntimeError("CollectionNotOpen")
    return real_select(c, sql, *a)


rwkvlog.select = broken
calib.now.kept.clear()
pick("Last 7 Days")
said = calib.Curve(calib.now.groups).empty()
check("the reviews can't be read: the graph says so", calib.now.failed and "couldn't be read" in said, calib.now.failed, said)
check("... and they are asked for again in a while", [ms for ms, _fn in later] == [calib.AGAIN_MS], later)
rwkvlog.select = real_select
later.pop()[1]()
b.pump()
check("... which shows them", value("Reviews") == "293" and not calib.now.failed, value("Reviews"))
rwkvlog.select = broken
calib.now.kept.clear()
calib.now.read(lambda: None)
for _ in range(9):
    if later:
        later.pop()[1]()
rwkvlog.select = real_select
check("... three times at most", not later and calib.now.failed, later)
calib.QTimer = timer

b.back()
b.tap("Files and Comparison")
check("the fork's own window is still a tap away", theirs == [1], theirs)
b.host.nav.prefs.close()
b.pump()

# another profile's reviews are never shown
calib.now.read(lambda: None)
check("(kept for this collection)", calib.now.groups() is not None)
was, aqt.mw.col = aqt.mw.col, types.SimpleNamespace()
check("another collection: nothing of the first", calib.now.groups() is None)
aqt.mw.col = was

print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
__import__("os")._exit(1 if failed else 0)
