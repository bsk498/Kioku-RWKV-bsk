"""-137, what the heat map counts (custom/decks/heatdata.py), beside a real collection: the reviews of each day as a plain
walk through the review log counts them, whatever happened to it since the last look, and the same numbers as Browse and
Remaining Time give.

    KIOKU_APP=… KIOKU_REAL=… python3 t137_heatdata.py
"""

import collections
import dataclasses
import datetime
import importlib
import json
import os
import random
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS, N = [], [0]


def check(name, ok, *detail):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else detail), flush=True)
    if not ok:
        FAILS.append(name)


import paths  # noqa: E402

paths.fakes(real_aqt=True)
import anki.lang  # noqa: E402

anki.lang.set_lang("en_US")
import aqt  # noqa: E402
import engine137  # noqa: E402

engine137.by_name()
from anki.collection import Collection  # noqa: E402

from kioku.custom.decks import heatdata  # noqa: E402

DAY, tmp, rnd = 86400, tempfile.mkdtemp(), random.Random(7)
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={}, profileFolder=lambda: tmp))
open(os.path.join(tmp, heatdata.RETIRED), "w").write("{}")
col = Collection(os.path.join(tmp, "collection.anki2"))
db, store = col.db, heatdata.store
names = ("Letters", "Letters::Vowels", "Letters::Vowels::Long", "Numbers", "Colors")
IDS = {name: int(col.decks.id(name)) for name in names}
note = col.models.by_name("Basic")
CARDS = {}
for name, did in IDS.items():
    for i in range(12):
        n = col.new_note(note)
        n["Front"], n["Back"] = f"{name} {i}", "x"
        col.add_note(n, did)
        CARDS.setdefault(name, []).append(int(n.card_ids()[0]))
every = [c for cards in CARDS.values() for c in cards]
now = col.sched.day_cutoff - DAY + 5 * 3600


def wrote(rows):
    """As an answer or a sync does it, in Anki's own code: nothing in Python sees it."""
    col._backend.db_execute_many("insert or ignore into revlog values (?,?,0,?,1,1,2500,?,?)", rows)
    col.set_config("touched", rnd.random())


def rated(when, card=None, ease=3, kind=1):
    return int(when * 1000), card or rnd.choice(every), ease, rnd.randrange(1000, 20000), kind


wrote([rated(now - rnd.random() * 900 * DAY, kind=rnd.choice((0, 1, 2, 3))) for _ in range(4000)])
wrote([rated(now - rnd.random() * 900 * DAY, ease=0, kind=4) for _ in range(200)])  # Set Due Date, Forget
wrote([rated(now - rnd.random() * 900 * DAY, ease=0, kind=5) for _ in range(200)])  # rescheduled
wrote([rated(now - (300 + rnd.random() * 20) * DAY, card=77) for _ in range(30)])  # (of cards that are gone)
for i, card in enumerate(every):
    db.execute("update cards set queue=2, type=2, ivl=9, due=? where id=?", col.sched.today + (i * 7) % 60 - 9, card)


def with_subdecks(name):
    return tuple(sorted(int(d) for d in col.decks.deck_and_child_ids(IDS[name])))


def plain(decks=()):
    """The same by hand."""
    end, home = col.sched.day_cutoff, {c: (d, o) for c, d, o in db.execute("select id, did, odid from cards")}
    days = collections.Counter()
    for when, card, ease, kind in db.execute("select id, cid, ease, type from revlog"):
        if ease > 0 and kind < 4 and (not decks or set(home.get(card, (0, 0))) & set(decks)):
            days[-((end * 1000 - 1 - when) // (DAY * 1000))] += 1
    # (not a day ahead: with a day that starts at 9, the reviews made here at 9 are in the next one while it is earlier than that)
    return {day: count for day, count in days.items() if day <= 0}


asked = []
real = heatdata._read
heatdata._read = lambda db_, starts, cards, above, last, few: asked.append(above) or real(db_, starts, cards, above, last, few)


def same(name, decks=(), whole=None):
    """Counted as by hand; whole: whether the log had to be gone through for it."""
    asked.clear()
    got = store.read(col, decks).done
    ok = got == plain(decks) and (whole is None or whole == (0 in asked))
    check(name, ok, "read from", asked, sorted(set(got.items()) ^ set(plain(decks).items()))[:6])


vowels, letters, numbers = with_subdecks("Letters::Vowels"), with_subdecks("Letters"), with_subdecks("Numbers")
same("every deck's reviews, day by day", whole=True)
check("... the add-on's kept answers of before are gone from the profile", not os.path.exists(os.path.join(tmp, heatdata.RETIRED)))
check("(what was rescheduled is among the log, and isn't counted)", sum(plain().values()) < db.scalar("select count() from revlog"))
same("a deck's, its subdecks' among them", letters, True)
same("... one of those", vowels, True)
asked.clear()
state = store.read(col)
check("asked again: nothing is read", store.read(col) is state and not asked)

wrote([rated(now + i) for i in range(5)])
same("five more reviews: only those are read", whole=False)
same("... a deck's too", letters, False)
wrote([rated(now + 60, ease=0, kind=4)])
same("a card rescheduled counts for nothing", whole=False)
db.execute("delete from revlog where id = (select max(id) from revlog)")
db.execute("delete from revlog where id = (select max(id) from revlog)")
col.set_config("touched", 1)
same("a review undone", whole=True)
db.execute("delete from revlog where id in (select id from revlog order by id limit 40)")
col.set_config("touched", 2)
same("old ones deleted", whole=True)
wrote([rated(now - rnd.random() * 100 * DAY) for _ in range(30)])
same("a sync brings some into the past", whole=True)
wrote([rated(now - 40 * DAY)] + [rated(now + 90)])
same("... and a new one with them", whole=True)
wrote([rated(now + 95), rated(now + 96)])
store.read(col)
db.execute("delete from revlog where id = (select max(id) from revlog)")
wrote([rated(now - 41 * DAY)])
same("the newest undone and an older one synced in: as many as before", whole=True)
db.execute("delete from revlog where id >= (select max(id) from revlog)")
wrote([rated(now - 42 * DAY), rated(now + 97)])
same("... and with a new one on top", whole=True)

store.read(col, numbers), store.read(col, letters)
db.execute("update cards set did=? where id in (?,?)", IDS["Numbers"], *CARDS["Letters"][:2])
col.set_config("touched", 3)
same("two cards moved to another deck: their reviews go with them", letters, True)
same("... to there", numbers, True)
filtered = int(col.decks.new_filtered("Cram"))
db.execute("update cards set odid=did, odue=due, did=?, due=-100000 where id in (?,?,?)", filtered, *CARDS["Numbers"][:3])
col.set_config("touched", 4)
same("cards out in a filtered deck are still their own deck's", numbers)
same("... and the filtered deck's while they are there", (filtered,))
col.decks.set_current(IDS["Numbers"])
for name, decks, search in (("every deck", (), ""), ("their own deck", numbers, "deck:current"), ("the filtered one", (filtered,), "deck:Cram"),
                            ("the rest, their deck left out", numbers, f"-did:{','.join(map(str, numbers))}")):
    dues = heatdata.less(store.read(col), store.read(col, decks)).due if "rest" in name else store.read(col, decks).due
    off = [(d, dues.get(d, 0)) for d in range(0, 60) if len(col.find_cards(f"prop:due={d} {search}")) != dues.get(d, 0)]
    check(f"... due on the days they have in their own, as Browse says: {name}", not off, off[:5])
check("(three are out in it)", db.scalar("select count() from cards where odue > 0") == 3)
db.execute("update cards set did=odid, due=odue, odid=0, odue=0 where odid > 0")
col.set_config("touched", 5)

for hour in (0, 9, 23, 4):
    prefs = col.get_preferences()
    prefs.scheduling.rollover = hour
    col.set_preferences(prefs)
    same(f"the next day starts at {hour}", whole=None if hour == 4 else True)
    today = datetime.date.fromtimestamp(col.sched.day_cutoff - DAY)
    check("... and today has the date it began on", store.read(col).today == (today - datetime.date(1970, 1, 1)).days)

# midnight, and nothing studied: only the clock is another
was, clock = store.read(col), col.sched._timing_today()
col.sched._timing_today = lambda: type(clock)(days_elapsed=clock.days_elapsed + 1, next_day_at=clock.next_day_at + DAY)
now_ = store.read(col)
check("a new day: yesterday's reviews are yesterday's, and what was due tomorrow is due today", now_.today == was.today + 1 and
      now_.done == {d - 1: n for d, n in was.done.items()} and all(now_.due.get(d - 1, 0) == n for d, n in was.due.items() if d > 0), now_.today - was.today)
del col.sched._timing_today
check("(and back)", store.read(col) == was)

# without some decks
part = heatdata.less(store.read(col), store.read(col, letters))
by_hand = plain()
for day, count in plain(letters).items():
    by_hand[day] -= count
check("decks left out: all the reviews but theirs", part.done == {d: n for d, n in by_hand.items() if n}, len(part.done))

# the file
store.save()
size = os.path.getsize(store.path)
store.path, store.kept, store.last = "", {}, {}
same("Kioku started again: nothing is read anew", whole=False)
check("... from a small file", 0 < size < 60_000, size)
store.close()
check("the profile closed: nothing of it is left", (store.path, store.kept, store.last) == ("", {}, {}))
for bad in ("{", '{"v": 1, "kept": {"14400|": [["a"], 1]}}', json.dumps({"v": 99, "kept": {}}), "[]"):
    open(os.path.join(tmp, heatdata.FILE), "w").write(bad)
    store.path = ""
    same(f"a file that can't be read ({bad[:12]}…): counted anew", whole=True)
    store.kept, store.last = {}, {}

# a write from Python (dbreads.py sees it): as many reviews as before, and the newest is the same
dbreads = importlib.import_module("kioku.custom.system.dbreads")
dbreads._patch()
store.read(col)
db.execute("update revlog set ease = 0, type = 4 where id in (select id from revlog where ease > 0 order by id limit 25)")
same("reviews changed by an add-on, no more and no fewer", whole=True)
some = db.list("select id from revlog where ease > 0 order by id limit 25")
store.read(col)
db.executemany("update revlog set ease = 0, type = 4 where id = ?", [(i,) for i in some])
same("... or many at once", whole=True)
store.save()
store.path, store.kept, store.last = "", {}, {}
db.execute("update revlog set ease = 3, type = 1 where id in (select id from revlog where ease = 0 order by id limit 25)")
same("... or before the heat map was read since the start", whole=True)
store.read(col)
last = store.known()
db.execute("update revlog set ease = 2 where id = (select max(id) from revlog)")
check("... what was last known is there to be shown meanwhile, and today with it", store.known() is last and store.today() == last.today and not store.kept)
same("... and read anew then", whole=True)
store.read(col)
db.execute("with old as (select 1) select count() from revlog, old")
check("... a read that begins with \"with\" costs nothing", store.kept and store.last)

# two at a time: a drawing on the main thread while the decks are being counted
for turn in range(12):
    wrote([rated(now + 200 + turn * 10 + i) for i in range(6)])
    both = [threading.Thread(target=lambda: store.read(col)) for _ in range(4)]
    [t.start() for t in both], [t.join() for t in both]
same("read by several at once, each new review is counted once", whole=False)
first = db.first
wrote([rated(now + 400 + i) for i in range(3)])
def and_then(sql, *args):  # noqa: E302
    """More reviews come in between the read's two questions."""
    got = first(sql, *args)
    if "max(id), 0)" in sql:
        db.first = first
        wrote([rated(now + 420 + i) for i in range(4)])
    return got
db.first = and_then  # noqa: E305
store.read(col)
col.set_config("touched", rnd.random())
same("reviews that come in while it reads are counted once")

# Kioku left while the decks are being counted
stop, errors = threading.Event(), []
def leaving():  # noqa: E302
    while not stop.is_set():
        store.changed = True
        try:
            store.save()
        except Exception as e:  # noqa: BLE001
            errors.append(e)
leaves = threading.Thread(target=leaving)  # noqa: E305
leaves.start()
for turn in range(150):
    wrote([rated(now + 600 + turn)])
    for decks in ((), letters, vowels, numbers):
        store.read(col, decks)
stop.set(), leaves.join()
check("the file is written while the days are read: no error", not errors, len(errors), errors[:1])


class Meanwhile(dict):
    """A deck's days: as they are written, another thread puts what it has read into the store."""

    def items(self):
        store.kept[f"{len(store.kept)} more"] = next(iter(store.kept.values()))
        return super().items()


held = dict(store.kept)
store.kept = {k: dataclasses.replace(v, days=Meanwhile(v.days)) for k, v in held.items()}
store.changed = True
try:
    store.save()
    check("... whenever that is", True)
except RuntimeError as e:
    check("... whenever that is", False, e)
store.kept, store.changed = held, True
store.save()
kept = json.load(open(store.path))["kept"]
same("... and it holds what is right", letters)

# as others count
heat = store.read(col)
days = sorted(heat.done, reverse=True)[:6] + rnd.sample(sorted(heat.done), 12)
cards_on = collections.defaultdict(set)
for when, card in db.execute("select id, cid from revlog where ease > 0 and type < 4"):
    cards_on[-((col.sched.day_cutoff * 1000 - 1 - when) // (DAY * 1000))].add(card)
there = set(every)
off = [d for d in days if set(map(int, col.find_cards(f"prop:rated={d}"))) != cards_on[d] & there]
check("Show Cards: Browse finds the cards of just that day's reviews", not off, off)
off = [d for d in range(0, 50) if len(col.find_cards(f"prop:due={d}")) != heat.due.get(d, 0)]
check("... and just the cards due on a day ahead", not off and sum(heat.due.values()) > 20, off)
col.decks.set_current(IDS["Letters"])
own = store.read(col, letters)
off = [d for d in range(0, 50) if len(col.find_cards(f"prop:due={d} deck:current")) != own.due.get(d, 0)]
check("... of the deck whose page it is", not off and own.due, off)
out = ",".join(map(str, letters))
rest = heatdata.less(heat, own)
off = [d for d in range(0, 50) if len(col.find_cards(f"prop:due={d} -did:{out}")) != rest.due.get(d, 0)]
check("... or of all but the decks left out", not off and rest.due, off)

sys.path.insert(0, os.path.join(HERE, "..", "addons"))
import re  # noqa: E402

source = open(os.path.join(HERE, "..", "addons", "rt_rwkv", "today.py"), encoding="utf-8").read()
space = {"DAY": DAY, "STREAK_DAYS": 800, "RATED_SQL": "(type in (0, 1, 2, 3) and ease > 0)"}
exec(re.search(r"def read_streak.*?\n\n\n", source, re.S)[0], space)  # noqa: S102
for gap in (None, 0, 1, 5, 30):
    if gap is not None:
        db.execute("delete from revlog where id >= ? and id < ?", *(1000 * (col.sched.day_cutoff - (gap + k) * DAY) for k in (1, 0)))
        col.set_config("touched", rnd.random())
    ours, theirs = heatdata.figures(store.read(col).done).current, space["read_streak"](col, col.sched.day_cutoff - DAY)
    check(f"the streak is Remaining Time's (without the day {gap} days ago)" if gap is not None else "the streak is Remaining Time's", ours == theirs, ours, theirs)

F = heatdata.figures
check("figures of nothing", F({}) == (0, 0, 0, 0))
check("... the longest streak is an older one", F({0: 5, -1: 5, -5: 5, -6: 5, -7: 5}) == (5, 62, 3, 2), F({0: 5, -1: 5, -5: 5, -6: 5, -7: 5}))
check("... of one day", F({0: 7}) == (7, 100, 1, 1))
check("... a streak goes on while today has none yet", F({-1: 5, -2: 5, -3: 5, -9: 1}) == (4, 40, 3, 3), F({-1: 5, -2: 5, -3: 5, -9: 1}))
check("... and is over the day after", F({-2: 5, -3: 5}).current == 0 and F({-2: 5, -3: 5}).longest == 2)

# the date of today, anywhere
for zone in ("UTC", "America/Los_Angeles", "Pacific/Kiritimati", "Asia/Kathmandu", "America/St_Johns", "Australia/Lord_Howe"):
    os.environ["TZ"] = zone
    time.tzset()
    wrong = []
    for start in range(0, 366, 3):
        day = datetime.date(2026, 1, 1) + datetime.timedelta(days=start)
        for hour in (0, 4, 12, 23):
            end = datetime.datetime.combine(day + datetime.timedelta(days=1), datetime.time(hour)).timestamp()
            if heatdata._date(int(end), hour) != (day - datetime.date(1970, 1, 1)).days:
                wrong.append((day, hour))
    check(f"today's date in {zone}, all year", not wrong, wrong[:5])

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
