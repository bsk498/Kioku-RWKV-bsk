"""-138, the heat map's days by the indexes (custom/decks/heatdata.py): how much of the collection a read goes through, and
the same figures as a walk through all of its reviews and cards by hand gives, whatever happens between two reads: reviews,
undone ones, a sync that brings older ones or some from a clock that is ahead, cards swapped between decks or out in filtered
ones and back, a new day, another profile.

A number after the file's name is another seed for the random steps, a second one more of them.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_heatdata.py
"""

import collections
import datetime
import os
import random
import shutil
import sqlite3
import sys
import tempfile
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

SEED, TURNS = (*map(int, sys.argv[1:3]), *(138, 150)[len(sys.argv) - 1:])
DAY, tmp, rnd = 86400, tempfile.mkdtemp(), random.Random(SEED)
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={}, profileFolder=lambda: tmp))
NAMES = ("Letters", "Letters::Vowels", "Letters::Vowels::Long", "Numbers", "Colors", "Rivers")
DAYS = []


def opened(name):
    """Its day doesn't end while this runs."""
    col = Collection(os.path.join(tmp, name))
    DAYS.append(col.sched._timing_today())
    col.sched._timing_today = lambda: DAYS[0]
    return col


def collection(name, reviews):
    """60 cards a deck, all of them due some day, and the reviews of 900 days."""
    col = opened(name)
    ids, note = {n: int(col.decks.id(n)) for n in NAMES}, col.models.by_name("Basic")
    for n, did in ids.items():
        for i in range(60):
            new = col.new_note(note)
            new["Front"], new["Back"] = f"{n} {i}", "x"
            col.add_note(new, did)
    cards = col.db.list("select id from cards")
    for i, card in enumerate(cards):
        due = col.sched.today + (i * 7) % 800 - 20
        col.db.execute("update cards set queue=?, type=2, ivl=9, due=? where id=?", 2 if i % 9 else 3, due, card)
    now = col.sched.day_cutoff - DAY + 5 * 3600
    wrote(col, [rated(cards, now - rnd.random() * 900 * DAY, kind=rnd.choice((0, 1, 2, 3))) for _ in range(reviews)])
    wrote(col, [rated(cards, now - rnd.random() * 900 * DAY, ease=0, kind=4) for _ in range(300)])  # Set Due Date
    return col, ids, cards, now


def wrote(col, rows, here=False):
    """As a sync does it, or an answer given here, in Anki's own code: nothing in Python sees it."""
    col._backend.db_execute_many(f"insert or ignore into revlog values (?,?,{-1 if here else 0},?,1,1,2500,?,?)", rows)
    touch(col)


def touch(col):
    time.sleep(0.002)  # (the collection's time of change is in milliseconds)
    col.set_config("touched", rnd.random())


def rated(cards, when, card=None, ease=3, kind=1):
    return int(when * 1000), card or rnd.choice(cards), ease, rnd.randrange(1000, 20000), kind


def by_hand(col, decks=()):
    """Every review and every card, one by one."""
    end, today = col.sched.day_cutoff, col.sched.today
    rows = col.db.all("select id, did, odid, queue, due, odue from cards")
    mine = {c for c, did, odid, *_ in rows if not decks or did in decks or odid in decks}
    done, due = collections.Counter(), collections.Counter()
    for when, card, ease, kind in col.db.execute("select id, cid, ease, type from revlog"):
        if ease > 0 and kind < 4 and when < end * 1000 and (not decks or card in mine):
            done[-((end * 1000 - 1 - when) // (DAY * 1000))] += 1
    for card, _did, _odid, queue, day, own in rows:
        if card in mine and queue in (2, 3) and 0 <= (own or day) - today <= heatdata.AHEAD:
            due[(own or day) - today] += 1
    return dict(done), dict(due)


def trees(col, ids):
    subs = {n: tuple(sorted(int(d) for d in col.decks.deck_and_child_ids(did))) for n, did in ids.items()}
    return {"every deck": (), "the whole tree": subs["Letters"], "a deck": subs["Numbers"], "an empty one": (999,), **extra}


extra = {}
store = heatdata.store
col, IDS, CARDS, NOW = collection("collection.anki2", 9000)


def same(name):
    off = []
    for which, decks in trees(col, IDS).items():
        got = store.read(col, decks)
        done, due = by_hand(col, decks)
        if (got.done, got.due) != (done, due):
            off.append((which, sorted(set(got.done.items()) ^ set(done.items()))[:4], sorted(set(got.due.items()) ^ set(due.items()))[:4]))
    check(name, not off, *off)


# --- how much a read goes through -------------------------------------------------------------------------------------
class Asked:
    """The collection's database; what is asked of it is remembered."""

    def __init__(self, db):
        self.db, self.asked = db, []

    def __getattr__(self, name):
        def ask(sql, *args):
            self.asked.append((sql, args))
            return getattr(self.db, name)(sql, *args)

        return ask


def steps(decks):
    """SQLite's own count of the steps a fresh read takes."""
    db = Asked(col.db)
    store.read(types.SimpleNamespace(db=db, sched=col.sched, get_config=col.get_config), decks)
    copy = os.path.join(tmp, "copy.anki2")
    for tail in ("", "-wal"):
        if os.path.exists(os.path.join(tmp, "collection.anki2") + tail):
            shutil.copy(os.path.join(tmp, "collection.anki2") + tail, copy + tail)
    con, n = sqlite3.connect(copy), [0]
    con.create_collation("unicase", lambda a, b: (a > b) - (a < b))
    con.set_progress_handler(lambda: n.__setitem__(0, n[0] + 1) or 0, 1)
    for sql, args in db.asked:
        con.execute(sql, args).fetchall()
    con.close()
    return n[0]


same("the reviews and the cards due of every day, as counted by hand")
KINDS = (("every deck", ()), ("a deck of 60 cards", (IDS["Numbers"],)), ("a deck and its subdecks", trees(col, IDS)["the whole tree"]))


def after_a_review():
    out = []
    for i, (_, decks) in enumerate(KINDS):
        store.read(col, decks)
        wrote(col, [rated(CARDS, max(NOW, col.db.scalar("select max(id) from revlog") / 1000) + 1 + i, IDS["Numbers"])])
        out.append(steps(decks))
    return out


few = after_a_review()
wrote(col, [rated(CARDS, NOW - rnd.random() * 900 * DAY) for _ in range(9000)])
for (which, _), was, took in zip(KINDS, few, after_a_review()):
    check(f"one more review: a log twice as long takes no longer to look at ({which})", took < was + 200, was, took)
check("... nor are all cards gone through for a small deck", few[1] < 6000, few)

# --- the same figures, whatever happened ------------------------------------------------------------------------------
cram, cram2 = int(col.decks.new_filtered("Cram")), int(col.decks.new_filtered("Letters::Cram 2"))
extra.update({"a filtered deck": (cram,), "another": (cram2,), "a deck and the filtered one": tuple(sorted((IDS["Colors"], cram)))})
OUT = "update cards set odid=did, odue=due, did=?, due=? where odid=0 and id=?"


def out(deck, cards, due=-100000):
    for card in cards:
        col.db.execute(OUT, deck, due, card)
    touch(col)


def deck_of(name, n):
    return col.db.list("select id from cards where did=? and odid=0 order by random() limit ?", IDS[name], n)


out(cram, deck_of("Numbers", 7))
same("cards out in a filtered deck count for their own deck, on the day they have there, and for the one they are in")
out(cram, deck_of("Colors", 5), due=col.sched.today + 3)
same("... also where their place in it looks like a day to come")
out(cram2, deck_of("Letters::Vowels", 6), due=col.sched.today)
same("... in a filtered deck that is a subdeck of theirs, once")
col.db.execute("update cards set odue=0 where id in (select id from cards where odid != 0 limit 4)")
touch(col)
same("... or without a day of their own")
col.db.execute("update cards set odue=? where id in (select id from cards where odid != 0 order by id desc limit 3)", col.sched.today - 4)
touch(col)
same("... or late there")
col.db.execute("update cards set queue=1, due=? where id in (select id from cards where odid != 0 limit 3)", int(NOW))
col.db.execute("update cards set queue=-1 where id in (select id from cards where odid = 0 limit 5)")
touch(col)
same("... being learned, and some suspended")
wrote(col, [rated(CARDS, NOW + 60 + i, card) for i, card in enumerate(col.db.list("select id from cards where odid != 0"))])
same("... and reviewed out there")


def home():
    col.db.execute("update cards set did=odid, due=case when odue != 0 then odue else ? end, odid=0, odue=0, queue=2 where odid != 0", col.sched.today)
    touch(col)


def undone():
    """The last one given here. (One that was synced can't be undone.)"""
    col._backend.db_execute_many("delete from revlog where usn = -1 and id = (select max(id) from revlog where usn = -1 and id < ?)", [(clock[0] * 1000,)])
    touch(col)


clock = [NOW + 1000]  # (goes on past every answer: no two ever have one id, as on the phone, where it is the millisecond)


def review(n=1, card=None, **what):
    wrote(col, [rated(CARDS, clock[0] + i, card, **what) for i in range(n)], here=True)
    clock[0] += n + 59


heatdata.time = types.SimpleNamespace(time=lambda: clock[0])


def ahead(seconds=200):
    """Synced from a device whose clock is ahead: the newest one there is, for some more answers given here."""
    wrote(col, [rated(CARDS, clock[0] + seconds + 0.5)])


home()
same("they are emptied out of them again")

# as many cards as before, and their ids come to the same sum: 1 and 4 for 2 and 3
own = col.db.list("select id from cards where did=? order by id", IDS["Rivers"])
sums = collections.defaultdict(list)
for i, a in enumerate(own):
    for b in own[i + 1:]:
        sums[a + b].append((a, b))
one, other = next(pairs for pairs in sums.values() if len(pairs) > 1)[:2]
review(3, one[0])
for to, those in (("Numbers", one), ("Colors", other)):
    col.set_deck(those, IDS[to])
touch(col)
same("two cards in one deck, two in another")
col.set_deck(one, IDS["Colors"]), time.sleep(0.002), col.set_deck(other, IDS["Numbers"])
same("... and swapped, both decks as large as before: their reviews go with them")

ahead()
review(1, deck_of("Numbers", 1)[0])
same("an answer, with a synced one from a clock that is ahead still the newest")
undone(), review(1, deck_of("Letters", 1)[0])
same("... that answer undone, and one in another deck instead")
undone(), review(1, ease=0, kind=4)
same("... or undone, and a due date set")
undone(), wrote(col, [rated(CARDS, NOW - 50 * DAY)])
same("... or undone, and an older one synced")
wrote(col, [rated(CARDS, clock[0] + 201 + i, ease=0, kind=4) for i in range(5)], here=True)  # (Anki has them follow the newest there is)
review(1, deck_of("Numbers", 1)[0])
same("due dates set for several cards, and an answer")
undone(), review(1, deck_of("Letters", 1)[0])
same("... only the answer undone, and one in another deck instead")
clock[0] += 200

heatdata.FEW = getattr(heatdata, "FEW", 0) and 40  # (both ways to add new ones)
CHANGES = {
    "a review": review,
    "many": lambda: review(90),
    "one undone": undone,
    "one undone and another in its place": lambda: (undone(), review()),
    "old ones deleted": lambda: (col.db.execute("delete from revlog where id in (select id from revlog order by random() limit 9)"), touch(col), store.forget()),  # (as dbreads.py)
    "a sync with older ones": lambda: wrote(col, [rated(CARDS, NOW - rnd.random() * 500 * DAY) for _ in range(20)]),
    "a sync with older and newer ones": lambda: (wrote(col, [rated(CARDS, NOW - rnd.random() * 30 * DAY)]), review(3)),
    "one from a clock that is ahead": ahead,
    "cards moved": lambda: (col.db.execute("update cards set did=? where odid=0 and id in (select id from cards order by random() limit 6)", IDS[rnd.choice(NAMES)]), touch(col)),
    "cards out": lambda: out(rnd.choice((cram, cram2)), deck_of(rnd.choice(NAMES), 4), rnd.choice((-100000, col.sched.today + 9))),
    "cards home": home,
    "cards gone": lambda: col.remove_notes(col.db.list("select nid from cards order by random() limit 2")),
    "other days": lambda: (col.db.execute("update cards set due = due + 3 where odid = 0 and queue = 2 and id % 5 = 0"), touch(col)),
}
off = []
for turn in range(TURNS):
    what = rnd.sample(list(CHANGES), rnd.choice((1, 1, 2)))
    for one in what:
        CHANGES[one]()
    for which, decks in rnd.sample(list(trees(col, IDS).items()), 3):  # (the others are read later, after more changes)
        got = store.read(col, decks)
        if (got.done, got.due) != by_hand(col, decks):
            off.append((turn, what, which))
check(f"{TURNS} turns of reviews, undos, syncs, moves and filtered decks: always as counted by hand", not off, len(off), off[:5])

was, day = store.read(col), DAYS[0]
DAYS[0] = type(day)(days_elapsed=day.days_elapsed + 1, next_day_at=day.next_day_at + DAY)
same("a new day, nothing studied")
check("... it is the next one", store.read(col).today == was.today + 1)
DAYS[0] = day
same("(and back)")

# --- another profile --------------------------------------------------------------------------------------------------
first, tmp_first, ids_first = by_hand(col), tmp, IDS
store.close()
col.close()
tmp = tempfile.mkdtemp()
extra.clear()
col, IDS, CARDS, NOW = collection("collection.anki2", 700)
same("another profile: its own days")
store.close()
col.close()
tmp, IDS = tmp_first, ids_first
col = opened("collection.anki2")
same("... and the first one again")
check("... which are its own", store.read(col).done == first[0] and store.read(col).due == first[1])

# --- today's date before anything was read ----------------------------------------------------------------------------
store.last = {}
clock_, zone = time.time, os.environ.get("TZ")
wrong = []
try:
    os.environ["TZ"] = "America/Denver"
    time.tzset()
    for hour, day_ in ((0, 6), (3, 6), (4, 7), (9, 7), (15, 7), (16, 7), (20, 7), (23, 7)):
        heatdata.time = types.SimpleNamespace(time=lambda at=datetime.datetime(2026, 5, 7, hour, 30).timestamp(): at)
        if store.today() != (datetime.date(2026, 5, day_) - datetime.date(1970, 1, 1)).days:
            wrong.append(hour)
finally:
    heatdata.time = time
    os.environ.pop("TZ") if zone is None else os.environ.__setitem__("TZ", zone)
    time.tzset()
check("before anything was read, today is the day by the clock, in the evening too", not wrong, "wrong at", wrong)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
