"""-98: Settings after a sync (its pages came up blank until Kioku was started again), RWKV's page and graphs
(rwkvlive.py, rwkvlog.py), the battery figure without "~", shorter graphs in the drop-downs, the profile's name in the top bar.
Settings' page runs in Chromium (web94)."""
import json
import sys
import time
import types
from concurrent.futures import Future

import web94  # (first: it puts Anki on the path)

import aqt
from aqt import gui_hooks
from aqt.qt import QLabel

import kioku
import kioku.custom as kc
from kioku.custom.usage import monitor as mon, readings, readout
from kioku.custom.bars import tabbar
from kioku.custom.rwkv import rwkvgraphs, rwkvlog, rwkvnow, rwkvpop
from kioku.custom.settings import prefskeep
from kioku.custom.ui import graph as ui_graph
from kioku.custom.usage import figures, usagepop

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
b = web94.Bench()
mw = b.env.mw
col = mw.col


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

# --- Settings opened again after what drops the kept one ------------------------------------------------------
theirs = []
mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: theirs.append(1), monitor=types.SimpleNamespace(current=("ready", "Context loaded"), folder=None))


def sync():
    gui_hooks.sync_will_start()
    gui_hooks.sync_did_finish()


def setting():
    kc.config.save({"rwkv_drop": not kc.config.on("rwkv_drop")})


def theme():
    prefskeep.drop(now=True)


for what, happens in (("a sync", sync), ("a changed setting", setting), ("a change of theme", theme), ("nothing", lambda: None)):
    p = b.open()
    first = b.host.web.isVisible() and bool(b.rows())
    p.close()
    b.pump()
    happens()
    b.pump()
    p = b.open()
    check(f"Settings after {what}: its page is there", first and b.host.web.isVisible() and "Appearance" in b.rows(),
          (first, b.host.shown, b.host.web.isVisible(), b.rows()[:4]))
    b.tap("Appearance")
    check("... and the page behind a row", b.host.web.isVisible() and len(b.rows()) > 5 and not p.kioku_nav.tabs.isVisible(), b.rows()[:4])
    p.close()
    b.pump()

# --- what is read ------------------------------------------------------------------------------------------------
TABLE = rwkvlog.TABLE
rwkvlog.EXPECTED = rwkvlog.EXPECTED.replace(TABLE, "temp.kc_p")
db = col.db
db.execute("create temp table kc_p (revlog_id integer not null, prediction real, source text, updated_at integer, sample_role text, "
           "fold_index integer, primary key (revlog_id, sample_role, fold_index, source))")
db.execute("delete from revlog")
# (the stock engine's day ends in 1970 for the fork's Python: the day here began two hours ago)
end = int(time.time()) + 22 * 3600
type(col.sched).day_cutoff = property(lambda _s: end)
start = (end - 86400) * 1000
LIVE, OURS = "rwkv_review", "rwkv_calibration_recompute"


def answer(at, card, ease=3, kind=1, **predicted):
    db.execute("insert into revlog values (?,?,-1,?,10,9,2500,4000,?)", at, card, ease, kind)
    for source, value in predicted.items():
        db.execute("insert into temp.kc_p values (?,?,?,1,'final_fit',-1)", at, value, source)


answer(start + 1000, 11, **{LIVE: .9, OURS: .5})
answer(start + 2000, 12, ease=1, **{OURS: .4})
answer(start + 3000, 13, kind=0, **{LIVE: .7})  # a learning card
answer(start + 4000, 14)
answer(start + 5000, 15, ease=2)
answer(start + 6000, 16, ease=0, kind=4)  # rescheduled by hand: no answer
answer(start, 21, **{LIVE: .8})  # the last ms of yesterday
answer(start - 5, 22, ease=1, **{LIVE: .6})
answer(start - 28 * rwkvlog.DAY_MS - 5, 23, **{LIVE: .7})
answer(start - 29 * rwkvlog.DAY_MS - 5, 24, **{LIVE: .7})  # 30 days ago: not shown
rwkvlog._seen[14] = (start + 4400, .77)
rwkvlog.logged = lambda: [((start + 5000) // 1000 + 1, True, .66), ((start - 3 * rwkvlog.DAY_MS) // 1000, True, .5)]
rows = rwkvlog.read_today(col, start)
check("today: every answer, a review or not, remembered or not", [r[1:4] for r in rows] == [
    (11, True, True), (12, True, False), (13, False, True), (14, True, True), (15, True, True)], rows)
check("what RWKV expected: as the card was answered, else worked out since, as seen here, or as the add-on kept it",
      [r[4] for r in rows] == [.9, .4, .7, .77, .66], rows)
days = rwkvlog.read_days(col, start)
check("the days before: reviews, remembered and expected, 29 of them", [(d[0], d[1], d[2], round(d[3], 2)) for d in days]
      == [(29, 1, 1, .7), (1, 2, 1, 1.4)], days)

told = []
check("nothing is known before the first read", not rwkvlog.known() and rwkvlog.today() == [] and rwkvnow.percent(None) == "–")
rwkvlog.read(lambda: told.append(1), with_days=True)
check("read, and told", told == [1] and rwkvlog.known() and len(rwkvlog.today()) == 5 and len(rwkvlog.cards()) == 4)
check("the last of the days is today, as it is now", rwkvlog.days()[-1][:3] == (0, 4, 3), rwkvlog.days())
check("remembered and expected", rwkvnow.percent(rwkvlog.remembered(rwkvlog.cards())) == "75%"
      and rwkvnow.percent(rwkvlog.expected(rwkvlog.cards())) == "68%")

# an answer now: there at once, not twice after the next read, and gone when it is undone
real_recall, rwkvnow.recall = rwkvnow.recall, lambda _reviewer, card: .81
before = types.SimpleNamespace(id=31, type=2)
gui_hooks.reviewer_did_show_question(before)
gui_hooks.reviewer_did_answer_card(None, types.SimpleNamespace(id=31, type=3), 1)
check("an answer is on the graph at once, as a review forgotten", rwkvlog.cards()[-1] == (False, .81), rwkvlog.cards()[-1])
now = int(time.time() * 1000)
answer(now, 31, ease=1)
rwkvlog.read(lambda: None)
mine = [r for r in rwkvlog.today() if r[1] == 31]
check("... once, with what was expected, after the next read", len(mine) == 1 and mine[0][4] == .81, mine)
db.execute("delete from revlog where id = ?", now)
rwkvlog.read(lambda: None)
check("... and gone when it is undone", not any(r[1] == 31 for r in rwkvlog.today()))
gui_hooks.reviewer_did_show_question(types.SimpleNamespace(id=32, type=1))
gui_hooks.reviewer_did_answer_card(None, types.SimpleNamespace(id=32, type=2), 3)
check("a learning step isn't a review", rwkvlog.today()[-1][1:3] == (32, False) and len(rwkvlog.cards()) == 4, rwkvlog.today()[-1])
rwkvnow.recall = real_recall
rwkvlog.read(lambda: None)

# one read at a time; what is asked for meanwhile comes after it, the days too
waiting = []
mw.taskman.run_in_background = lambda task, on_done=None, args=None, **_k: waiting.append((task, on_done))
order = []
rwkvlog.read(lambda: order.append("a"))
rwkvlog.read(lambda: order.append("b"), with_days=True)
rwkvlog.read(lambda: order.append("c"))
rwkvlog.kept.days = []
check("asked again while it reads: one read", len(waiting) == 1, len(waiting))
while waiting:
    at_once(*waiting.pop(0))
check("... each is told, the days read after it", order[:3] == ["a", "b", "c"] and len(rwkvlog.kept.days) == 2, (order, rwkvlog.kept.days))
mw.taskman.run_in_background = at_once

# --- how RWKV is ---------------------------------------------------------------------------------------------------
states = {}
for kind, said in (("ready", "Context loaded"), ("loading", "Preparing"), ("disabled", "RWKV is disabled"), ("error", "State files are missing.")):
    mw.rwkv_dashboard.monitor.current = (kind, said)
    states[kind] = rwkvnow.state()[1]
check("its state in a word, an error as the fork says it", states == {
    "ready": "Ready", "loading": "Getting Ready…", "disabled": "Off in Every Preset", "error": "State files are missing."}, states)
mw.rwkv_dashboard.monitor.current = ("loading", "Preparing")
rwkvnow._progressed("", 430, 1000)
check("how far it is, while it gets ready", rwkvnow.state() == ("loading", "Getting Ready, 43%"), rwkvnow.state())
rwkvnow._progressed("", 1000, 1000)
check("... and not once it is there", rwkvnow.state()[1] == "Getting Ready…")
mw.rwkv_dashboard.monitor.current = ("ready", "Context loaded")

# --- the page in Settings, and the drop-down ----------------------------------------------------------------------
kc.config.save({"rwkv_drop": True})
p = b.open()
b.tap("RWKV")
got = b.rows()
check("RWKV's page: how it is, today, 30 days, its settings, the fork's window last",
      [n for n in ("Status", "Model", "Last Saved", "Predicted", "Remembered", "Answered", "Processor Cores", "Files and Comparison") if n not in got] == []
      and got[-1] == "Files and Comparison", got)
text = b.top().inner_text()
check("... with today's figures", "Ready" in text and "75%" in text and "68%" in text, text[:400])
tall = b.view.evaluate("""() => [...document.querySelectorAll('.pg:not(.off) img')].map(i => i.getBoundingClientRect().height).filter(h => h > 60)""")
check("... and its two graphs whole", [round(h) for h in tall] == [rwkvgraphs.Cards().height(), rwkvgraphs.Days().height()], tall)
timers = [t for t in (getattr(p.kioku_nav.tabs.currentWidget(), "kc_live", None),) if t is not None]
check("... watched while it is on the screen", timers and timers[0].timer.isActive(), timers)
mw.rwkv_dashboard.monitor.current = ("error", "State files are missing.")
by = time.monotonic() + 6
while time.monotonic() < by and "State files are missing." not in b.top().inner_text():
    b.pump(1)
    time.sleep(.05)
check("... so a change of its state shows by itself", "State files are missing." in b.top().inner_text())
mw.rwkv_dashboard.monitor.current = ("ready", "Context loaded")
b.tap("Files and Comparison")
check("the last row opens the fork's own window", theirs == [1], theirs)
b.back()
check("left: nothing watches any more", not timers[0].timer.isActive())
p.close()
b.pump()

asked = []
real_all, db.all = db.all, lambda *a, **k: (asked.append(a[0]), real_all(*a, **k))[1]
mw.taskman.run_in_background = lambda task, on_done=None, args=None, **_k: waiting.append((task, on_done))
menu = rwkvpop._build(mw)
menu._kc_fill()
names = [r[0] for r in rwkvpop.figures()]
check("the drop-down: four figures, known already: nothing is read on the main thread", names[:2] == ["This Card", "Recall Today"]
      and names[3] == "Predicted Today" and asked == [], (names, asked))
mw.taskman.run_in_background = at_once
db.all = real_all
said = " ".join(w.text() for w in menu.findChildren(QLabel))
check("... its state, and a row to RWKV's page", "Ready" in said and [a.text() for a in menu.actions() if a.text()] == ["RWKV Details…"], said[:200])
graph = menu.findChild(rwkvgraphs.Cards)
check("... the last reviews under them, no taller than a usage graph", graph is not None and graph.height() <= 62, graph and graph.height())
image = graph.grab().toImage()
blue, red = (rwkvgraphs._ink(c).rgb() for c in (rwkvgraphs.PREDICTED, rwkvgraphs.FORGOTTEN))
seen = {image.pixel(x, y) for x in range(image.width()) for y in range(image.height())}
check("... a dot for a review, a ring for a forgotten one", blue in seen and red in seen)
menu.actions()[-1].trigger()
b.pump()
check("RWKV Details… opens that page", b.host.web.isVisible() and "Processor Cores" in b.rows(), b.rows())
aqt.dialogs._dialogs["Preferences"][1].close()
b.pump()
menu.deleteLater()

# where the fork keeps them no more: today's answers as before, without a word about it but one line in the log
rwkvlog.EXPECTED = rwkvlog.EXPECTED.replace("temp.kc_p", "temp.gone")
rwkvlog.forget()
rwkvlog.logged = lambda: []
rows = rwkvlog.read_today(col, start)
check("no such table: the answers without what was expected", len(rows) == 5 and {r[4] for r in rows} == {None}, rows)
check("... and the graph says so", (rwkvlog.read(lambda: None), rwkvgraphs.Cards().empty())[1] == "No predictions for today's reviews", rwkvgraphs.Cards().empty())

rwkvlog.EXPECTED = rwkvlog.EXPECTED.replace("temp.gone", "temp.kc_p")
kept = [r[4] for r in rwkvlog.read_today(col, start)]
rwkvlog.kept.table_at -= 61
check("... which is asked for again a minute later", set(kept) == {None} and rwkvlog.read_today(col, start)[0][4] == .9, kept)

# --- the battery's figure and the graphs in the readout's drop-down ---------------------------------------------------
kc.config.save({"usage_bar": "drain"})
mon.monitor.drain_estimate = lambda: (11.6, False)
mon.monitor.minutes.append(readings.Sample(time.time(), 5, 200, .8, False, False, 0))
texts = [readout.bar_text(), figures.summary(mon.monitor), figures.drain_figure(mon.monitor, [9.0]), json.dumps(figures.figures(mon.monitor))]
check('an estimate is its number, without "~"', texts[0] == "12%/h" and not any("~" in t for t in texts), texts)
heights = usagepop.CHART_H + ui_graph.SMALL_HEAD
check("each graph of the drop-down with its title: 56 px (72 up to -97)", heights == 56, heights)

# --- the profile's name in the top bar --------------------------------------------------------------------------------
check("the profile's name goes to the top bar", tabbar._now()[3] == mw.pm.name and bool(mw.pm.name), tabbar._now())
kc.config.save({"top_profile": False})
check("... or not, as Settings says", tabbar._now()[3] == "", tabbar._now())
kc.config.save({"top_profile": True})
p = b.open()
b.tap("Top Bar")
check("... with a switch for it", "Profile Name" in b.rows(), b.rows())
p.close()
b.pump()

errors = [e for w in web94.FakeWeb.made for e in w.errors]
check("no error in the page", errors == [], errors)
web94.stop()
if failed:
    print(web94.ui39.LOG.getvalue()[-3000:])
print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.exit(1 if failed else 0)
