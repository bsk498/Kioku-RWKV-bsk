"""-126, Remaining Time: the card on screen as a session ends, the Accuracy tab after a retrain that gave no model, its files
written whole, the box's place in landscape while that is portrait's, and Reset These Settings.

Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the box. RT_ADDONS: another copy of addons/.
"""
import asyncio
import importlib
import json
import os
import shutil
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paths  # noqa: E402
import rtaddon  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


import ui39  # noqa: E402

env = ui39.Env(night=False, settings={})
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")
folder = tempfile.mkdtemp(prefix="t126-")
shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(folder, "rt_rwkv"), ignore=shutil.ignore_patterns("__pycache__", "user_files"))
sys.path.insert(0, folder)
import aqt  # noqa: E402

store = {}
env.mw.addonManager = types.SimpleNamespace(
    getConfig=lambda name: store.get("rt_rwkv"), writeConfig=lambda name, conf: store.update(rt_rwkv=conf),
    addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)})
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = env.mw
S, E, D, R, TR, TN, F = (importlib.import_module("rt_rwkv." + m) for m in (
    "session", "estimate", "dashboard", "dashboard.resets", "tracker", "training", "files"))  # (rt_rwkv.estimate is a function)
from rt_rwkv.dashboard import replay_part  # noqa: E402

replay_part.html = lambda dash: ""
from kioku.custom.rwkv import rtpages  # noqa: E402

# --- the session ends while a card is on screen --------------------------------------------------
card = types.SimpleNamespace(id=7, type=0, queue=0, current_deck_id=lambda: 1, time_limit=lambda: 60000, timer_started=0)


def shown_before(ago):
    """A tracker with four answers, and a new card on screen for that many seconds."""
    t = TR.Tracker(lambda: 60, lambda c: .8, pred_fn=lambda *a: (.9, "test"))
    was = time.time() - ago
    t.session.start = was - 100
    t.session.answers = [S.Answer(i, "rev", 3, was - 40 + 10 * i, 9.0, .9) for i in range(4)]
    t.on_show_question(card)
    t.session.last_answer_at = was - 5
    t.session.shown[card.id] = t.session.shown[card.id]._replace(at=was)
    t.session.preds[card.id] = 11.0
    card.timer_started = was
    return t


for name, ago, end, want in (("an hour later", 4000, lambda t: t.ensure(), 60), ("Reset Session", 20, lambda t: t.reset(), 0)):
    t = shown_before(ago)
    old = t.session
    t.on_show_answer(card)
    end(t)
    a = t.on_answer(card, 3)
    check(f"{name}: a session of its own", t.session is not old and t.session.done == 1 and old.done == 4)
    check(f"{name}: the card keeps its kind, R, prediction and time", (a.kind, a.p, a.p_pred, a.p_ans, a.pred_s) == ("new", .8, .9, .8, 11.0), a)
    check(f"{name}: ... and its row for the predictions", len(t.pending_predictions) == 1 and t.pending_predictions[0][3] == "new", t.pending_predictions)
    check(f"{name}: its time is Anki's, or only what came after", abs(a.active - want) < 2, a.active)
    start = t.session.start
    check(f"{name}: the session starts with it", start is not None and abs(time.time() - start - want) < 2, start)
    t.save()
    saved = F.read_json(TR.CURRENT_FILE)
    check(f"{name}: and is kept over a restart", bool(saved) and len(saved["answers"]) == 1, saved)

# --- the Accuracy tab and a retrain ---------------------------------------------------------------


class Tasks:
    def __init__(self):
        self.waiting = []

    def run_in_background(self, work, done=None, uses_collection=True):
        self.waiting.append((work, done))

    def land(self):
        while self.waiting:
            work, done = self.waiting.pop(0)
            try:
                value, error = work(), None
            except Exception as e:
                value, error = None, e

            def result(value=value, error=error):
                if error:
                    raise error
                return value
            done(types.SimpleNamespace(result=result, exception=lambda error=error: error))


def broken(*args):
    raise OSError("no review log")


def rows(n):
    first = time.time() - 40 * 86400
    all_ = [(int(1000 * (first + 60 * i)), i % 90 + 1, 1 if i % 9 == 0 else 3, 10, 4000 + 37 * (i % 200), 1) for i in range(n)]
    return lambda sql, *a: list(reversed(all_)) if "order by id desc" in sql else {r[1]: r[0] for r in reversed(all_)}.items() if "min(id)" in sql else []


def estimator(read):
    mw = types.SimpleNamespace(taskman=Tasks(), reviewer=None, state="deckBrowser",
                               col=types.SimpleNamespace(db=types.SimpleNamespace(all=read, scalar=lambda sql, *a: 900)))
    return mw, E.Estimator(mw, TR.Tracker(lambda: 0, lambda c: None))


for name, read, model in (("too few answers", rows(20), False), ("a read that failed", broken, False), ("enough answers", rows(900), True)):
    mw, est = estimator(read)
    told = []
    est.trainer.retrain(force=True)  # (the day's own, nobody waiting)
    est.trainer.retrain(force=True, on_done=lambda m: told.append(m))
    est.trainer.retrain(force=True, on_done=lambda m: 1 / 0)
    est.trainer.retrain(force=True, on_done=lambda m: told.append(m))
    mw.taskman.land()
    check(f"a retrain under way, {name}: whoever asked meanwhile is told once", len(told) == 2 and all((m is not None) == model for m in told), told)
    if os.path.exists(TN.MODEL_FILE):
        os.remove(TN.MODEL_FILE)
    est.trainer.model = None
    told.clear()
    est.trainer.retrain(force=True, on_done=lambda m: told.append(m))
    mw.taskman.land()
    check(f"a retrain of one's own, {name}: told once", len(told) == 1 and (told[0] is not None) == model and not est.trainer.busy, told)


def dashboard(read):
    mw, est = estimator(read)
    dash, sent = D.Dashboard(mw, est.tracker, est, lambda changed=None: None), []
    dash.web = types.SimpleNamespace(eval=sent.append, setMinimumHeight=lambda h: None, setMaximumHeight=lambda h: None,
                                     zoomFactor=lambda: 1.0, setFixedHeight=lambda h: None)
    return mw, est, dash, sent


def button(sent):
    return next((w for w in ("Training…", "Retrain Now") if sent and w in json.loads("[" + sent[-1][6:-1] + "]")[1]), sent[-1:])


mw, est, dash, sent = dashboard(rows(20))
dash._on_bridge("rt:retrain")
seen = button(sent)
mw.taskman.land()
check("Accuracy, Retrain Now with too few answers: the button comes back", (seen, button(sent)) == ("Training…", "Retrain Now"), (seen, button(sent)))
mw, est, dash, sent = dashboard(rows(20))
est.trainer.retrain(force=True)
dash._on_bridge("rt:tab:accuracy")
seen = button(sent)
mw.taskman.land()
check("Accuracy opened during the day's own retrain: the button comes back", (seen, button(sent)) == ("Training…", "Retrain Now"), (seen, button(sent)))

# a model from an earlier version makes itself new, once
mw, est, dash, sent = dashboard(rows(900))
est.trainer.retrain(force=True)
mw.taskman.land()
old = est.model
old.meta["holdout"]["eval_version"] = -1
mw.col.db.all = broken
tries = []
real = est.trainer.retrain
est.trainer.retrain = lambda *a, **k: tries.append(1) or (real(*a, **k) if len(tries) < 9 else None)
dash._on_bridge("rt:tab:accuracy")
mw.taskman.land()
check("Accuracy with an old model and a retrain that fails: tried once, not for ever", len(tries) == 1, len(tries))

# --- its files, with Kioku ended in the middle of writing ------------------------------------------
real_open = open


class Cut:
    """A file whose writer is ended after a few characters."""

    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()

    def write(self, text):
        self.f.write(text[:5])
        self.f.flush()
        raise SystemExit("ended")


def cut_open(path, mode="r", *a, **k):
    f = real_open(path, mode, *a, **k)
    return Cut(f) if "w" in mode else f


R.reset("load")
mw, est = estimator(rows(900))
est.trainer.retrain(force=True)
mw.taskman.land()
kept = {p: real_open(p, encoding="utf-8").read() for p in (R.RESETS_FILE, TN.MODEL_FILE)}
for path, write in ((R.RESETS_FILE, lambda: R.reset("sessions")), (TN.MODEL_FILE, lambda: (est.trainer.retrain(force=True), mw.taskman.land()))):
    F.open = cut_open
    try:
        write()
    except SystemExit:
        pass
    del F.open
    check(f"{os.path.basename(path)}: cut short while written, the one before stays", real_open(path, encoding="utf-8").read() == kept[path],
          real_open(path, encoding="utf-8").read()[:40])

# --- its settings page ----------------------------------------------------------------------------
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: None,
                                      tracker=types.SimpleNamespace(reset=lambda: None), dashboard=None, bar=types.SimpleNamespace(hidden=False))
prefs = env.preferences()
nav = prefs.kioku_nav
rt_rwkv.config.save({**rt_rwkv.config.get(), "bar_region": "right-column", "column_vertical": 95,
                     "bar_region_landscape": "left-column", "column_vertical_landscape": 5, "bar_fields": ["elapsed", "done"]})
pages = rtpages.Pages(nav, types.SimpleNamespace(config=rt_rwkv.config, addon=rt_rwkv.addon))
nav.open(pages.fresh(), "Remaining Time")
env.settle()
picked = {}
pages._place_sideways(types.SimpleNamespace(picker=lambda text, options, now, _none, chosen: picked.update({text: chosen})))
picked["Landscape"]("")
pages.commit()
conf = rt_rwkv.config.get()
check("Landscape, Same as Portrait: portrait's height too", (conf["bar_region_landscape"], conf["column_vertical_landscape"]) == ("", 95), conf)
picked["Landscape"]("tl")
pages.commit()
conf = rt_rwkv.config.get()
check("... and a place of its own keeps its own", conf["bar_region_landscape"] == "left-column" and conf["column_vertical_landscape"] == rtpages.PLACES["tl"][2], conf)

import aqt.utils  # noqa: E402

view, page = pages.views[0], pages.page
aqt.utils.askUser, real_ask = (lambda *a, **k: True), aqt.utils.askUser
pages._reset()
aqt.utils.askUser = real_ask
env.settle()
after = view.grab().toImage()
view.conf = lambda: dict(rt_rwkv.config.DEFAULTS)
check("Reset These Settings: the page sliding away draws the box with the defaults", after == view.grab().toImage())
check("... the defaults are saved", rt_rwkv.config.get()["bar_fields"] == rt_rwkv.config.DEFAULTS["bar_fields"])
check("... and the page is made again when next opened", pages.fresh() is not page.outer and pages.page is not page)


# --- the box in landscape (bar.js) ------------------------------------------------------------------
async def box():
    from playwright.async_api import async_playwright

    web = os.path.join(folder, "rt_rwkv")
    text = {n: open(os.path.join(web, n), encoding="utf-8").read() for n in ("web/bar.css", "config.json")}
    base = {**json.loads(text["config.json"]), "bar_region": "free-column", "column_vertical": 50, "column_vertical_landscape": 50, "bar_x": 30}
    draw = """async (conf) => {
      const now = Date.now() / 1000;
      rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9, done: 96, counts: [12, 3, 148],
        card_shown_at: now - 4, segments: [[10, 'rev', 3]], pace: 9.4, retention: .91, pred: .88}, conf);
      for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
      const b = document.querySelector('.rt-row').getBoundingClientRect();
      return 100 * (b.left + b.right) / 2 / window.innerWidth;
    }"""
    async with async_playwright() as p:
        browser = await paths.launch(p)
        pg = await (await browser.new_context(viewport={"width": 852, "height": 393})).new_page()
        await pg.set_content("<html><head></head><body class='card'><div id=qa>Card</div></body></html>")
        await pg.evaluate("window.pycmd = m => {}")
        await pg.add_style_tag(content=text["web/bar.css"])
        await pg.evaluate(rtaddon.bar_js(web))
        at = await pg.evaluate(draw, {**base, "bar_region_landscape": "", "bar_x_landscape": 50})
        check("landscape without a place of its own: as far across as in portrait", abs(at - 30) < 1, at)
        at = await pg.evaluate(draw, {**base, "bar_region_landscape": "free-column", "bar_x_landscape": 70})
        check("... with one: its own", abs(at - 70) < 1, at)
        await browser.close()


asyncio.run(box())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
