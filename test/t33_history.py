"""Review Heatmap's history read, kept and topped up (history.py, dbreads.py), against a
real collection: after every change the kept answer must equal a full read."""
import os, random, sys, tempfile, time, types, logging

import paths

paths.fakes(real_aqt=True)
import anki.lang
anki.lang.set_lang("en_US")
import aqt
from anki.collection import Collection
from anki.dbproxy import DBProxy

from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.system import dbreads, history

tmp = tempfile.mkdtemp()
meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta, profileFolder=lambda: tmp), state="deckBrowser")
custom.core.start._backend_ready = True
stock = DBProxy._query
dbreads._patch(); dbreads._patch()
assert DBProxy._query is not stock and DBProxy._query.__wrapped__ is stock
kept = dbreads._history = history.History()
history.KEEP_S = 0.0   # a test collection reads in microseconds

col = Collection(os.path.join(tmp, "collection.anki2"))
raw = lambda sql, *a: col._backend.db_query(sql, list(a), False)   # past the wrapper, as the engine writes

# cards in four decks
dids = [col.decks.id(n) for n in ("A", "A::B", "C", "D")]
model = col.models.by_name("Basic")
cids = []
for i in range(120):
    note = col.new_note(model); note["Front"] = f"q{i}"; note["Back"] = "a"
    col.add_note(note, dids[i % 4]); cids += [c.id for c in note.cards()]

def heatmap_sql(offset=4, conds=()):
    # exactly as Review Heatmap's activity.py builds it
    lim = "WHERE " + " AND ".join(conds) if conds else ""
    return """\
SELECT CAST(STRFTIME('%s', id / 1000 - {}, 'unixepoch',
                     'localtime', 'start of day') AS int)
AS day, COUNT()
FROM revlog {}
GROUP BY day ORDER BY day""".format(offset * 3600, lim)

deck_set = "(%s)" % ", ".join(str(d) for d in dids[:2])
VARIANTS = [
    heatmap_sql(),
    heatmap_sql(conds=["ease >= 1"]),
    heatmap_sql(conds=[f"day >= {int(time.time()) - 200 * 86400}", "ease >= 1"]),
    heatmap_sql(conds=["cid IN (SELECT id FROM cards)"]),
    heatmap_sql(conds=["ease >= 1", f"cid IN (SELECT id FROM cards WHERE did IN {deck_set})"]),
]
for v in VARIANTS:
    assert history.shape_of(v) is not None, v
assert history.shape_of("SELECT id FROM revlog") is None
assert history.shape_of(heatmap_sql(conds=["type = 1"])) is None          # a condition it doesn't know: untouched

rng = random.Random(33)
now_ms = int(time.time() * 1000)
state = {"next": now_ms - 400 * 86400 * 1000}

def add_review(at=None):
    if at is None:
        state["next"] += rng.randint(1000, 9 * 3600 * 1000); at = state["next"]
    raw("insert or ignore into revlog (id,cid,usn,ease,ivl,lastIvl,factor,time,type) values (?,?,?,?,?,?,?,?,?)",
        at, rng.choice(cids), -1, rng.choice([0, 1, 2, 3, 4]), 1, 1, 2500, 5000, 1)

def check(label):
    for v in VARIANTS:
        want = raw(v)
        got = col.db.all(v)
        assert got == want, (label, v[-90:], got[-3:], want[-3:])
        assert all(type(r) is list for r in got)
        got.append("x")                      # a caller changing its copy must not reach what is kept

for _ in range(1500):
    add_review()
check("first")
assert (kept.counts.full, kept.counts.kept) == (len(VARIANTS), 0)
check("again")
assert kept.counts.kept == len(VARIANTS), kept.counts

ops = {"new": 0, "undo": 0, "old": 0, "old_del": 0, "move": 0, "card_del": 0, "tz": 0, "py_write": 0, "none": 0}
for step in range(400):
    r = rng.random()
    if r < 0.55:
        for _ in range(rng.randint(1, 4)): add_review()
        ops["new"] += 1
    elif r < 0.62:
        raw("delete from revlog where id = (select max(id) from revlog)"); ops["undo"] += 1   # an undone answer
        state["next"] += 1
    elif r < 0.69:
        add_review(state["next"] - rng.randint(86400_000, 300 * 86400_000)); ops["old"] += 1   # synced from another device
    elif r < 0.73:
        raw("delete from revlog where id = (select id from revlog order by random() limit 1)"); ops["old_del"] += 1
    elif r < 0.80:
        raw("update cards set did = ? where id = ?", rng.choice(dids), rng.choice(cids)); ops["move"] += 1
    elif r < 0.84:
        gone = cids.pop(rng.randrange(len(cids))); raw("delete from cards where id = ?", gone); ops["card_del"] += 1
    elif r < 0.88:
        os.environ["TZ"] = rng.choice(["America/New_York", "UTC", "Asia/Tokyo", "Europe/Berlin"]); time.tzset(); ops["tz"] += 1
    elif r < 0.91:
        col.db.execute("update revlog set ease = 3 where id = (select min(id) from revlog)"); ops["py_write"] += 1
    else:
        ops["none"] += 1
    check(f"step {step} {ops}")
    if step % 97 == 50:                      # Kioku leaves the front, comes back after a fresh start
        kept.save()
        assert os.path.exists(os.path.join(tmp, history.FILE))
        kept.entries.clear(); kept.path = ""
        check(f"after a restart at {step}")

s = vars(kept.counts)
print("operations:", ops)
print("answers: kept %d, topped up %d, full %d of %d asks" % (s["kept"], s["topped"], s["full"], s["kept"] + s["topped"] + s["full"]))
assert s["kept"] > 100 and s["topped"] > 300 and s["full"] > 100
assert not kept.off

# the profiling check, both ways
meta[custom.config.KEY] = {"profiling": True}   # a new dict: settings() notices a new object
logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
kept.checked = False
check("verified")
key = next(reversed(kept.entries))
kept.entries[key].rows[0][1] += 1    # a kept answer gone wrong
kept.checked = False
bad = next(v for v in VARIANTS if key.endswith(v))
got = col.db.all(bad)
assert got == raw(bad)                       # the read just made, not the kept answer it proved wrong
assert kept.off and not kept.entries and not os.path.exists(os.path.join(tmp, history.FILE))
assert col.db.all(bad) == raw(bad)           # off: the add-on's own read

# a slow read is named with its caller; other statements pass through
kept.off = False
dbreads.SLOW_S = 0.0
assert col.db.scalar("select count() from cards") == len(cids)
assert col.db.list("select id from cards limit 3") == [r[0] for r in raw("select id from cards limit 3")]
assert col.db.first("select ?, ?", 1, "a") == [1, "a"]
dbreads._say(); kept.save()
print("t33_history: ok")
