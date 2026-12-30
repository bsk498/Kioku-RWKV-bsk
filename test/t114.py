"""-114: what the review of the whole kit found stuck, kept or read for nothing.

The two scripts that shared a name on the card's page, in Chromium; Browse opened and closed again; a sync asked while Anki
is busy; Review Heatmap's top-up; Select All in Browse; Settings opened before its page is ready; the Hours chart.
Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import asyncio
import gc
import os
import sys
import time
import types
import weakref

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "addons"))
sys._kc_autosync_test = True
import ui39  # noqa: E402

env = ui39.Env(settings={"profiling": False, "slide_pages": False})
import aqt  # noqa: E402
import browse84  # noqa: E402
import paths  # noqa: E402
from aqt.qt import QApplication, QEvent, Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.bars import turning  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.review import onescript  # noqa: E402
from kioku.custom.system import autosync, history  # noqa: E402

import kioku  # noqa: E402

kioku.background = types.SimpleNamespace(refresh=lambda *a: None)  # (closing Preferences asks for it)
app = QApplication.instance()
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- the card's page: what onescript.py and turning.py put there, side by side ----------------------------------

async def scripts():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        pg = await browser.new_page()
        await pg.evaluate("window.sent = []; window.bridgeCommand = (c) => { sent.push(c); }; 0;")
        await pg.evaluate(assets.load("review/onescript.js"))
        turning._s.side = "right"
        await pg.evaluate(turning.side_js())
        error = await pg.evaluate("(js) => { try { (0, eval)(js); return ''; } catch (e) { return String(e); } }", onescript.side(False, "question:1:2"))
        await pg.evaluate("bridgeCommand('updateToolbar')")
        check("the phone turned: the next card still says when it is in", not error and await pg.evaluate("sent") ==
              ["kc-in:question:1:2", "updateToolbar"], error, await pg.evaluate("sent"))
        check("... and the island's side is still known", await pg.evaluate("window.kcSide") == "right")
        await browser.close()

asyncio.run(scripts())


# --- Browse -----------------------------------------------------------------------------------------------------

def settle():
    env.settle()
    app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    env.settle()
    gc.collect()


browse84._fill(env.mw.col)
seen = []
for _ in range(5):
    b = browse84.opened(env)
    seen.append(weakref.ref(b))
    listed = getattr(b, "_kc_line", None) is not None
    b.close()
    env.settle()
    try:
        b.deleteLater()
    except RuntimeError:
        pass
    del b
    settle()
alive = sum(r() is not None for r in seen)
check("Browse opened and closed five times: at most the last one is still in memory", listed and alive <= 1, listed, alive)

b = browse84.opened(env)
table = b.table
model, picks = table._model, table._selection_model()
plain = type(picks).selectedRows


def rows():
    table._selected_rows = None
    return [(i.row(), i.column()) for i in table._selected()]


def stock():
    return [(i.row(), i.column()) for i in plain(picks)]


for what, do in (("nothing", table.clear_selection), ("all", table.select_all),
                 ("two stretches", lambda: (table.clear_selection(), table._select_rows([3, 4, 5, 9, 10]))),
                 ("the others", table.invert_selection)):
    do()
    check(f"chosen, {what}: the rows Qt names", sorted(rows()) == sorted(stock()), rows(), stock())
table.select_all()
gone = model._items[7]
model._rows[gone] = types.SimpleNamespace(is_disabled=True)
check("... without a card deleted meanwhile", sorted(rows()) == sorted(stock()) and (7, 0) not in rows(), len(rows()), len(stock()))
del model._rows[gone]


calls = []
table._selection_model = lambda: type("S", (), {"selectedRows": lambda s: calls.append(1) or picks.selectedRows(),
                                                "selection": lambda s: picks.selection()})()
rows()
check("... and Qt isn't asked for every row of a long list", not calls, calls)
del table._selection_model
b.close()
settle()

# --- the sync when Kioku is left ------------------------------------------------------------------------------------

working = [True]
quiet = []
read = []
mw = types.SimpleNamespace(
    state="deckBrowser", can_auto_sync=lambda: True, progress=types.SimpleNamespace(busy=lambda: working[0]), _background_op_count=0,
    media_syncer=types.SimpleNamespace(is_syncing=lambda: False), pm=types.SimpleNamespace(sync_auth=lambda: quiet.append(1)),
    col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: read.append(working[0]) or True)))
was, aqt.mw = aqt.mw, mw
held = []
autosync._hold = held.append
autosync.online = lambda: True
autosync.LEAVE_MS = 60
autosync._app_state(Qt.ApplicationState.ApplicationSuspended)
check("left while Anki is busy: the collection isn't waited for", read == [], read)
working[0] = False
QTest.qWait(150)
check("... and what changed goes up once it is free", quiet == [1] and held == [True, False], quiet, held)
autosync._app_state(Qt.ApplicationState.ApplicationActive)
quiet.clear(), held.clear(), read.clear()
working[0] = True
autosync._app_state(Qt.ApplicationState.ApplicationSuspended)
QTest.qWait(150)
check("still busy then: nothing, and no background time kept", quiet == [] and held == [True, False], quiet, held)
autosync._app_state(Qt.ApplicationState.ApplicationActive)
aqt.mw = was

# --- Review Heatmap's top-up ------------------------------------------------------------------------------------------

db = env.mw.col.db
HEAD = ("SELECT CAST(STRFTIME('%s', id / 1000 - 14400, 'unixepoch', 'localtime', 'start of day') AS int) AS day, COUNT() FROM revlog"
        " WHERE {} GROUP BY day ORDER BY day")
for name, cond in (("a deck's cards", "cid IN (SELECT id FROM cards WHERE did IN (1, 2))"), ("any card", "cid IN (SELECT id FROM cards)")):
    sql = history.newer_sql(history.shape_of(HEAD.format(cond)), 5, 10)
    plan = " / ".join(r[3] for r in db.all("explain query plan " + sql))
    check(f"the newest reviews of {name}: each looks up its own card", "LIST SUBQUERY" not in plan and "PRIMARY KEY (rowid=?)" in plan, plan)

# --- Settings, opened before its web page is ready ------------------------------------------------------------------

from kioku.custom.settings import webprefs  # noqa: E402

webprefs.make = lambda: None  # (it has begun, and is not up yet)
for coming in (True, False):
    webprefs._s["test"] = coming
    prefs = env.preferences()
    nav = prefs.kioku_nav
    check("Settings while its page is still coming: no page built for nothing" if coming else "... where the widgets draw it: they are got ready",
          (nav.web is None) and (getattr(nav, "warm", None) is None) == coming, nav.web, getattr(nav, "warm", None))
    prefs.close()
    settle()
webprefs._s["test"] = False

# --- the Hours chart -------------------------------------------------------------------------------------------------

was, aqt.mw = aqt.mw, None  # (its files only, not the add-on itself)
from rt_rwkv.dashboard import revstats  # noqa: E402

aqt.mw = was

now = int(time.time() * 1000)
cid = db.scalar("select min(id) from cards")
for i in range(30):
    db.execute("insert into revlog values(?,?,0,?,1,1,2500,4000,?)", now - 3_600_000 - i * 1000, cid, 1 + i % 4, i % 2)
asked = []
col = types.SimpleNamespace(sched=types.SimpleNamespace(day_cutoff=env.mw.col.sched.day_cutoff),
                            db=types.SimpleNamespace(all=lambda sql, *a: asked.append(sql) or db.all(sql, *a)))
hours = revstats.by_hour(col)
check("Hours: one read, all 30 answers", len(asked) == 1 and sum(hours.answers) == 30, len(asked), sum(hours.answers))

print("all passed" if not failed else f"FAILED {len(failed)}: {failed}")
sys.exit(1 if failed else 0)
