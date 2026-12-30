"""-119: today's studying in the top bar's pill (todaypill.py), on a real collection's review log. Needs KIOKU_APP and KIOKU_REAL.

    python3 t119.py
"""
import concurrent.futures
import os
import re
import sys
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
FAILS = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False)
from aqt import gui_hooks  # noqa: E402
import kioku.custom as kit  # noqa: E402
from kioku.custom.bars import todaypill  # noqa: E402
from kioku.custom.usage import choices, monitor, readout  # noqa: E402

mw, col = env.mw, env.mw.col
READS, SENT = [], []


def background(task, done=None, uses_collection=True):
    READS.append(uses_collection)
    f = concurrent.futures.Future()
    try:
        f.set_result(task())
    except Exception as e:  # noqa: BLE001
        f.set_exception(e)
    done(f)


mw.taskman.run_in_background = background
mw.toolbarWeb = types.SimpleNamespace(eval=SENT.append)
todaypill.AFTER_MS = 5
monitor.in_front = lambda: True  # (Kioku in front)


def engine(name, answer):
    """A command of the stock engine by its own number (make_real.sh: the app's Python has the fork's numbers, off by some)."""
    source = open(os.path.join(os.environ["KIOKU_REAL"], "wheel", "anki", "_backend_generated.py")).read()
    service, method = re.search(rf"def {name}_raw\(.*?_run_command\((\d+), (\d+)", source, re.S).groups()
    answer.ParseFromString(col._backend._run_command(int(service), int(method), b""))
    return answer


from anki import generic_pb2, scheduler_pb2  # noqa: E402

CUTOFF = engine("sched_timing_today", scheduler_pb2.SchedTimingTodayResponse()).next_day_at
type(col.sched).day_cutoff = property(lambda self: CUTOFF)
check("the day's end from the engine", 0 < CUTOFF - time.time() <= 86400, CUTOFF)
new = col.new_note(col.models.by_name("Basic"))
new.fields[0] = "q"
col.add_note(new, col.decks.id("Default"))
CARD = new.card_ids()[0]
col.db.execute("delete from revlog")
start = (int(col.sched.day_cutoff) - 86400) * 1000


def log(at, ease, ms, kind=1):
    col.db.execute("insert into revlog values (?,?,0,?,1,1,2500,?,?)", at, CARD, ease, ms, kind)


def pill(mode):
    kit.config.save({"usage_bar": mode, "usage_pill": True})
    readout.apply()
    return readout.bar_text()


def later():
    end = time.monotonic() + .15
    while time.monotonic() < end:
        env.settle(1)
        time.sleep(.005)


check("offered", all(m in choices.BAR_CHOICES for m in todaypill.MODES))
todaypill._forget()
kit.config.save({"usage_bar": "cards"})
check("before the first read: a dash, with room for figures", readout.bar_text() == "– cards" and "88 cards" in readout.bar_html(), readout.bar_html())
got = [pill(m) for m in todaypill.MODES]
check("nothing studied yet", got == ["0 cards", "–%", "0 min"], got)
log(start - 5000, 3, 60000)  # yesterday
log(start + 5000, 0, 0, 4)  # set by hand: no answer
log(start + 6000, 3, 30000)
check("one answer", pill("cards") == "1 card", pill("cards"))
for i in range(8):
    log(start + 10000 + i, 1 if i < 2 else 3, 30000, i % 3)
got = [pill(m) for m in todaypill.MODES]
check("cards, % correct, minutes", got == ["9 cards", "78%", "4 min"], got)
said = " ".join(re.sub("[\u2068\u2069]", "", engine("studied_today", generic_pb2.String()).val).split())
check("as Anki counts them", said.startswith("Studied 9 cards in 4.5 minutes"), said)
check("in the background, beside the collection's own work", READS and not any(READS))

pill("cards")
fast = lambda: monitor.monitor._timers.get("fast")  # noqa: E731
check("no timed readings for it", choices.shown() == ("cards",) and (fast() is None or not fast().isActive()))
SENT.clear()
READS.clear()
for i in range(3):
    log(start + 20000 + i, 3, 1000)
    gui_hooks.reviewer_did_answer_card(None, None, 3)
later()
check("three quick answers: one read, and the bar told", len(READS) == 1 and len(SENT) == 1 and "12 cards" in SENT[0], (READS, SENT))
col.db.execute("delete from revlog where id = ?", start + 20002)
gui_hooks.state_did_undo(None)
later()
check("an undo takes it back", readout.bar_text() == "11 cards", readout.bar_text())
todaypill._s.until = time.time() - 1
check("the next day: not yesterday's", readout.bar_text() == "– cards", readout.bar_text())
pill("cpu")
READS.clear()
gui_hooks.reviewer_did_answer_card(None, None, 3)
later()
check("the pill on something else: nothing read, its readings timed", not READS and fast() is not None and fast().isActive(), READS)
pill("")
print("FAILED: " + ", ".join(FAILS) if FAILS else "all passed")
sys.stdout.flush()
os._exit(bool(FAILS))
