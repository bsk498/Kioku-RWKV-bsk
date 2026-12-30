"""-70 audit of the Remaining Time add-on's core (addons/rt_rwkv: __init__, session, estimate):

- the session file: an answer's save, still under way on its own thread when New session removed the
  file (or wrote the new session), wrote the old session back, and the next start continued it. Saves
  land in the order they were asked for. A save or the predictions' write whose thread can't start is
  written at once, raises nothing into the reviewer's hook and leaves no lock held.
- the reviewer's own operations: an answer's changes have `deck` set (asked of the stock engine), so
  the deck's name and the answers' time caps were forgotten at every answer (four calls to the
  collection a card). Kept now; a rename or an undo elsewhere, a preset's change (from anywhere), a
  reset (a sync), leaving the review screen and closing the profile still forget them.
- Distance from Edge (column_edge_offset) gone: a side's box always on the even 8 px border; an old
  stored value is read harmlessly, never sent, dropped at the next save (the bar, given one, ignores it).
- work beside the collection's tasks, with the fork's own TaskManager (one thread runs the tasks that
  use the collection: each answer, the RWKV queue's refresh, the deck list's counts, the sync): the pass
  predictor's fit, the time model's fit and the sessions' replay no longer hold up a task on the
  collection asked for after them; the reads still run there, mw.col is read only on the main thread,
  and the results still arrive.

Needs KIOKU_APP and KIOKU_REAL (the fork's Python with a stock engine; its wheel for the stock engine's
own answer). Each part runs in a process of its own; the add-on from ../addons (RT_ADDONS: another
copy), copied to a temporary folder so nothing is written there.

    python3 t70_audit_rt_core.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import rtaddon  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else ""
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")


def copy_addon() -> str:
    tmp = tempfile.mkdtemp(prefix="t70art-")
    shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(tmp, "rt_rwkv"),
                    ignore=shutil.ignore_patterns("__pycache__", "user_files"))
    return tmp


class AM:
    """The add-on manager, as far as the add-on's settings go."""

    def __init__(self):
        self.store = {}

    def getConfig(self, name):
        return self.store.get(name.split(".")[0])

    def writeConfig(self, name, conf):
        self.store[name.split(".")[0]] = conf

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": self.store.get(d)}

    def setWebExports(self, *a):
        pass

    def setConfigAction(self, *a):
        pass


def result(out) -> None:
    print("RESULT " + json.dumps(out))


# ===================================================================== the session file (own process)
def save_mode() -> None:
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    from rt_rwkv import predictions as P, session as S, tracker as TR  # (no aqt here: the add-on's __init__ installs nothing)

    out = {}
    main = threading.main_thread()
    real_dumps = json.dumps
    slow = {"left": 0}

    class SlowJson:
        """json, the background saves' text made slowly (a phone busy drawing the next card)."""

        def __getattr__(self, k):
            return getattr(json, k)

        def dumps(self, *a, **k):
            if threading.current_thread() is not main and slow["left"] > 0:
                slow["left"] -= 1
                time.sleep(0.3)
            return real_dumps(*a, **k)

    TR.json = SlowJson()

    def tracker():
        return TR.Tracker(lambda: 60, lambda c: None)

    def answered(t, n=3, start=None):
        s = t.session
        s.start = start or time.time() - 100
        for i in range(n):
            s.answers.append(S.Answer(i + 1, "rev", 3, s.start + 10 * (i + 1), 5.0, 0.9))
        s.last_answer_at = s.answers[-1].at

    # New session (close, none started) just after an answer
    t = tracker()
    answered(t)
    slow["left"] = 1
    t.save(background=True)
    t.reset(start_now=False)
    time.sleep(0.7)
    out["closed_gone"] = not os.path.exists(TR.CURRENT_FILE)
    t2 = tracker()
    out["closed_not_restored"] = not t2.restore()
    t2.reset(start_now=False)  # (the next session ends: one it continued would be filed a second time)
    out["history_once"] = len(S.load_history())
    # New session started at once: the file keeps the new one, not the old one
    t = tracker()
    old = time.time() - 500
    answered(t, start=old)
    slow["left"] = 1
    t.save(background=True)
    t.reset()
    time.sleep(0.7)
    with open(TR.CURRENT_FILE, encoding="utf-8") as f:
        d = json.load(f)
    out["reset_new_kept"] = d["start"] != old and d["answers"] == []
    # two answers' saves, the first one slower: the second (newer) is what the file holds
    t = tracker()
    answered(t, 1)
    slow["left"] = 1
    t.save(background=True)
    answered(t, 1)  # (one answer more)
    t.save(background=True)
    time.sleep(0.7)
    with open(TR.CURRENT_FILE, encoding="utf-8") as f:
        out["newer_kept"] = len(json.load(f)["answers"]) == 2
    # no thread to be had: written at once, nothing raised into the reviewer's hook, no lock held
    real_start = threading.Thread.start

    def no_thread(self):
        raise RuntimeError("can't start new thread")

    threading.Thread.start = no_thread
    try:
        t = tracker()
        answered(t, 4)
        try:
            t.save(background=True)
            with open(TR.CURRENT_FILE, encoding="utf-8") as f:
                out["no_thread_saved"] = len(json.load(f)["answers"]) == 4
        except Exception as e:
            out["no_thread_saved"] = repr(e)
        flushed = []
        t.on_flush.append(lambda: flushed.append(1))
        t.pending_predictions = [[int(time.time()), 0.9, True, "rev", 300.0, 0.1, 0.9, 0.9]]
        t.flush_predictions(background=True)
        free = P._lock.acquire(timeout=2)
        if free:
            P._lock.release()
        out["no_thread_pred"] = free and flushed == [1] and len(P.load_predictions()) == 1
    finally:
        threading.Thread.start = real_start
    # a write that fails on its thread still lets the lock go
    real_write = P._write

    def failing(rows):
        raise OSError("disk full")

    P._write = failing
    t.pending_predictions = [[int(time.time()), 0.9, True, "rev", 300.0, 0.1, 0.9, 0.9]]
    t.flush_predictions(background=True)
    free = P._lock.acquire(timeout=2)
    if free:
        P._lock.release()
    P._write = real_write
    out["failed_write_lock_free"] = free
    result(out)


# ===================================================================== an answer's changes (stock engine)
def stockop_mode() -> None:
    """Answers a card with the stock engine and its own Python; prints the changes it reports."""
    sys.path.insert(0, os.path.join(paths.REAL, "wheel"))
    from anki.collection import Collection
    from anki.scheduler.v3 import CardAnswer

    tmp = tempfile.mkdtemp(prefix="t70art-")
    col = Collection(os.path.join(tmp, "c.anki2"))
    did = col.decks.id("Audit")
    col.decks.select(did)
    model = col.models.by_name("Basic")
    n = col.new_note(model)
    n["Front"], n["Back"] = "q", "a"
    col.add_note(n, did)
    cid = col.db.scalar("select id from cards")
    card = col.get_card(cid)
    card.start_timer()
    states = col._backend.get_scheduling_states(cid)
    changes = col.sched.answer_card(col.sched.build_answer(card=card, states=states, rating=CardAnswer.GOOD))
    result(sorted(f.name for f in changes.DESCRIPTOR.fields if f.name != "kind" and getattr(changes, f.name)))
    col.close()


# ===================================================================== the reviewer's operations (own process)
def ops_mode() -> None:
    stock = json.loads(os.environ["RT_AUDIT_ANSWER_CHANGES"])
    paths.fakes(real_aqt=True)
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    from anki.collection import Collection, OpChanges
    import anki.cards
    import aqt

    aqt.mw = None
    col = Collection(os.path.join(tmp, "c.anki2"))
    did = col.decks.id("Audit")
    col.decks.select(did)
    model = col.models.by_name("Basic")
    for i in range(40):
        n = col.new_note(model)
        n["Front"], n["Back"] = f"q{i}", f"a{i}"
        col.add_note(n, did)
    cids = col.db.list("select id from cards order by id")
    count = {"name": 0, "current": 0, "limit": 0}
    real_name, real_current, real_limit = col.decks.name, col.decks.get_current_id, anki.cards.Card.time_limit

    def name(*a, **k):
        count["name"] += 1
        return real_name(*a, **k)

    def current(*a, **k):
        count["current"] += 1
        return real_current(*a, **k)

    def time_limit(self):
        count["limit"] += 1
        return real_limit(self)

    col.decks.name, col.decks.get_current_id, anki.cards.Card.time_limit = name, current, time_limit

    class Web:
        def eval(self, js):
            pass

        def evalWithCallback(self, js, cb):
            pass

    class Pool:
        def run_in_background(self, work, done=None, uses_collection=True):
            pass  # (nothing in the background is looked at here)

    reviewer = types.SimpleNamespace(card=None, state="question", web=Web(), _v3=None, _review_card_generation=0,
                                     _rwkv_remaining_count_override=None)
    mw = types.SimpleNamespace(col=col, state="review", reviewer=reviewer, taskman=Pool(), addonManager=AM(),
                               progress=types.SimpleNamespace(single_shot=lambda ms, fn, *a: None))
    aqt.mw = mw
    import rt_rwkv

    addon = rt_rwkv.Addon(mw)
    rt_rwkv.addon = addon
    # (the RWKV numbers are the fork's, not looked at here)
    addon.est.rwkv.r_before_flip = lambda card: None
    addon.est.rwkv.p_again = lambda card: None
    addon.est.predict_pass = lambda *a: (None, "")
    answer_changes = OpChanges(**{k: True for k in stock})
    it = iter(cids)

    def study(n, changes=answer_changes, handler=reviewer, ago=None):
        """n cards as the reviewer goes through them: the question, the answer (its success callback),
        then the operation's changes (on_op_finished)."""
        for _ in range(n):
            card = mw.col.get_card(next(it))
            card.start_timer()
            if ago:
                card.timer_started = time.time() - ago
            reviewer.card = card
            addon.on_show_question(card)
            addon.on_answer(reviewer, card, 3)
            addon.on_operation(changes, handler)

    out = {}
    study(1)
    c0 = dict(count)
    study(10)
    out["per_card"] = {k: (count[k] - c0[k]) / 10 for k in count}
    s = addon.tracker.session
    # a rename elsewhere (the browser's sidebar): the next card has the new name
    deck = col.decks.get(did)
    deck["name"] = "Audit renamed"
    col.decks.save(deck)
    addon.on_operation(OpChanges(deck=True), None)
    study(1)
    out["rename_seen"] = s.deck == "Audit renamed"
    # a preset's time limit, changed in the deck's options (no initiator): the next answer's time cap
    conf = col.decks.config_dict_for_deck_id(did)
    conf["maxTaken"] = 2
    col.decks.update_config(conf)
    addon.on_operation(OpChanges(deck_config=True), None)
    study(1, ago=10)
    taken_2 = s.answers[-1].taken
    conf["maxTaken"] = 3
    col.decks.update_config(conf)
    addon.on_operation(OpChanges(deck_config=True), None)
    study(1, ago=10)
    taken_3 = s.answers[-1].taken
    # (from the reviewer too, should it ever change one)
    conf["maxTaken"] = 4
    col.decks.update_config(conf)
    addon.on_operation(OpChanges(deck_config=True), reviewer)
    study(1, ago=10)
    out["preset_caps"] = [taken_2, taken_3, s.answers[-1].taken]
    # the answers since: the cap kept (asked once after the change)
    c1 = count["limit"]
    study(3, ago=10)
    out["cap_kept"] = count["limit"] - c1 == 0 and s.answers[-1].taken == 4.0
    # an undo (no initiator, the deck's counts changed back): forgotten, and the card's answer undone
    n_before = len(s.answers)
    last = s.answers[-1].cid
    addon.tracker.on_undo()
    addon.on_operation(OpChanges(card=True, deck=True, study_queues=True), None)
    out["undo_forgets"] = addon._deck_name is None and addon.tracker._limits == {}
    card = col.get_card(last)
    card.start_timer()
    addon.on_show_question(card)
    out["undo_pops"] = len(s.answers) == n_before - 1
    # the undo of a new card's answer (no R, a predicted pass only): its prediction row goes with it
    addon.est.predict_pass = lambda *a: (0.6, "your average")
    card = col.get_card(next(it))
    card.start_timer()
    addon.on_show_question(card)
    addon.on_answer(reviewer, card, 3)
    rows_after = len(addon.tracker.pending_predictions)
    addon.tracker.on_undo()
    addon.on_operation(OpChanges(card=True, deck=True), None)
    card.start_timer()
    addon.on_show_question(card)
    out["undo_row"] = [rows_after, len(addon.tracker.pending_predictions)]
    addon.on_answer(reviewer, card, 3)  # (answered again)
    addon.est.predict_pass = lambda *a: (None, "")
    # the deck's last card answered: the screen goes to the overview; the next visit's first card has no
    # load time from that press (the time since it, here 20 s, was counted as one)
    card = col.get_card(next(it))
    card.start_timer()
    addon.on_show_question(card)
    addon.on_will_answer((True, 3), reviewer, card)
    addon.on_answer(reviewer, card, 3)
    addon.on_operation(answer_changes, reviewer)
    if addon.tracker.loads.pressed_at is not None:
        addon.tracker.loads.pressed_at -= 20  # (the press 20 s ago)
    addon.on_state_change("overview", "review")
    addon.on_state_change("review", "overview")
    loads = len(s.loads)
    card = col.get_card(next(it))
    card.start_timer()
    addon.on_show_question(card)
    out["no_stale_load"] = len(s.loads) == loads and s.shown[card.id][3] is None
    addon.on_answer(reviewer, card, 3)
    # a reset (after a sync: every change, no initiator)
    study(1)
    addon.est.rwkv.deck_id()  # (the estimate's own deck, on the review screen)
    every = OpChanges(**{f.name: True for f in OpChanges.DESCRIPTOR.fields if f.name != "kind"})
    addon.on_operation(every, None)
    out["reset_forgets"] = addon._deck_name is None and addon.tracker._limits == {} and addon.est.rwkv._deck is None
    # leaving the review screen, and closing the profile
    study(1)
    addon.est.rwkv.deck_id()
    addon.on_state_change("overview", "review")
    out["leave_forgets"] = addon._deck_name is None and addon.est.rwkv._deck is None
    mw.state = "overview"
    study(1)
    addon.on_profile_close()
    out["close_forgets"] = addon.tracker._limits == {} and addon.est.histories._kept == {}
    result(out)


# ===================================================================== the fork's TaskManager (own process)
def taskman_mode() -> None:
    paths.fakes(real_aqt=True)
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    from aqt.qt import QApplication

    app = QApplication.instance() or QApplication([])
    import aqt

    aqt.mw = None
    from aqt.taskman import TaskManager
    import rt_rwkv  # noqa: F401
    import importlib

    E = importlib.import_module("rt_rwkv.estimate")
    P, TR, PP, TF, TE, H = (importlib.import_module("rt_rwkv." + m) for m in ("predictions", "tracker", "predictor", "timefit", "timeeval", "histories"))
    main = threading.main_thread()
    off_main = []
    now_ms = int(time.time() * 1000)
    rows = []
    for i in range(3000):  # (id, cid, ease, ivl, time, kind) newest first, as the query gives them
        rid = now_ms - i * 90000
        rows.append((rid, 1000 + i % 300, 3 if i % 7 else 1, 10, 4000 + (i * 37) % 9000, 1 if i % 5 else 0))
    firsts = [(1000 + c, now_ms - 3000 * 90000 + c) for c in range(300)]

    class DB:
        def all(self, sql, *args):
            if "order by id desc" in sql:
                return [list(r) for r in rows]
            if "min(id)" in sql:
                return list(firsts)
            return []  # (the scored cards' histories)

        def scalar(self, sql, *args):
            return len(rows)

    class MW:
        state = "deckBrowser"
        reviewer = None

        def __init__(self):
            self._col = types.SimpleNamespace(db=DB())

        @property
        def col(self):
            if threading.current_thread() is not main:
                off_main.append(1)
            return self._col

        def weakref(self):
            return self

    mw = MW()
    tm = TaskManager(mw)
    mw.taskman = tm
    est = E.Estimator(mw, TR.Tracker(lambda: 60, lambda c: None))

    def pump_until(cond, limit=20.0):
        t = time.time()
        while not cond() and time.time() - t < limit:
            app.processEvents()
            time.sleep(0.005)
        return cond()

    def collection_task_wait():
        """How long a task on the collection, asked for now (as the RWKV queue's refresh after an answer),
        waits to start."""
        t0 = time.perf_counter()
        return round(tm.run_in_background(lambda: time.perf_counter(), uses_collection=True).result(timeout=30) - t0, 3)

    out = {}
    SLOW = 0.6  # (a phone's fit)
    # the pass predictor, every 50th answer
    pred_rows = [[int(time.time()) - 86400 + i * 10, round(0.5 + (i % 50) / 100, 4), i % 6 != 0, "rev", 300.0, 0.1,
                  0.8, round(0.5 + (i % 50) / 100, 4)] for i in range(400)]
    P.save_predictions(pred_rows)
    real_train = PP.train

    def slow_train(*a):
        time.sleep(SLOW)
        return real_train(*a)

    PP.train = slow_train
    est.predictor.retrain(mw)
    out["predictor_wait"] = collection_task_wait()
    out["predictor_fit"] = pump_until(lambda: not est.predictor.training) and est.predictor.fit is not None
    # the time model's fit (the day's first opening)
    real_fit = TF.train_from_revlog

    def slow_fit(*a, **k):
        time.sleep(SLOW)
        return real_fit(*a, **k)

    TF.train_from_revlog = slow_fit
    est.histories._logs = {1005: (0.0, 0.0)}  # a scored card: its history is read with the review log
    est.trainer.retrain(force=True)
    out["retrain_wait"] = collection_task_wait()
    out["retrain_model"] = (pump_until(lambda: not est.trainer.busy) and est.model is not None and est.model.trained
                            and 1005 in est.histories._logs)
    # the sessions' replay (the dashboard's accuracy page)
    real_replay = TE.session_errors

    def slow_replay(*a, **k):
        time.sleep(SLOW)
        return real_replay(*a, **k)

    TE.session_errors = slow_replay
    got = []
    start = (now_ms - 200 * 90000) / 1000
    first = est.replay.get(est.model, [(start, start + 100 * 90)], got.append)
    out["replay_wait"] = collection_task_wait()
    out["replay_result"] = first is None and pump_until(lambda: bool(got)) and isinstance(got[0], dict) and bool(got[0])
    out["col_off_main"] = len(off_main)
    out["slow"] = SLOW
    tm._collection_executor.shutdown(wait=True)
    tm._no_collection_executor.shutdown(wait=True)
    result(out)


# ===================================================================== the side box's border (own process)
def edge_mode() -> None:
    """Distance from Edge (column_edge_offset) gone: an old stored value is read without an error and
    left out, never sent to the page, dropped at the next save; the bar given one (an older add-on's
    update) still draws a side's box on the 8 px border."""
    import asyncio

    tmp = copy_addon()
    sys.path.insert(0, tmp)
    am = AM()
    am.store["rt_rwkv"] = {"column_edge_offset": 25, "bar_region": "right-column"}  # (saved before -70)
    aqt = sys.modules["aqt"] = types.SimpleNamespace(mw=None)  # (no Anki here)
    from rt_rwkv import bar as B, config as C

    aqt.mw = types.SimpleNamespace(addonManager=am)

    out = {"default_gone": "column_edge_offset" not in C.DEFAULTS}
    try:
        conf = C.get()
        out["old_value_read"] = "column_edge_offset" not in conf and conf["bar_region"] == "right-column"
    except Exception as e:
        conf, out["old_value_read"] = dict(C.DEFAULTS), repr(e)
    out["not_sent"] = "column_edge_offset" not in B.display_conf(conf)
    C.save(conf)
    out["dropped_on_save"] = "column_edge_offset" not in am.store["rt_rwkv"]
    web = os.path.join(tmp, "rt_rwkv", "web")
    js = rtaddon.bar_js(os.path.join(tmp, "rt_rwkv"))
    css = open(os.path.join(web, "bar.css"), encoding="utf-8").read()

    async def draw():
        from playwright.async_api import async_playwright

        res = {}
        async with async_playwright() as p:
            browser = await paths.launch(p)
            for name, size, region in (("portrait right", (393, 852), "right-column"),
                                       ("portrait left", (393, 852), "left-column"),
                                       ("landscape right", (852, 393), "right-column"),
                                       ("landscape left", (852, 393), "left-column")):
                pg = await browser.new_page(viewport={"width": size[0], "height": size[1]})
                await pg.set_content(f"<html><head><style>{css} body{{margin:0}}</style></head>"
                                     "<body><div id=qa>card</div></body></html>")
                await pg.add_script_tag(content=js)
                now = await pg.evaluate("Date.now()/1000")
                data = {"now": now, "start": now - 600, "remaining": 1800, "card_seconds": 20, "done": 30,
                        "counts": [1, 2, 3], "card_shown_at": now - 12, "segments": None, "pace": 8.2,
                        "retention": 0.9, "pred": 0.8}
                page_conf = dict(C.DEFAULTS, bar_region=region, column_edge_offset=25)
                await pg.evaluate(f"rtBar.update({json.dumps(data)}, {json.dumps(page_conf)})")
                await pg.wait_for_timeout(120)
                res[name] = await pg.evaluate(
                    "(()=>{const r=document.getElementById('rt-bar').getBoundingClientRect();"
                    "return {left: r.left, right: innerWidth - r.right}})()")
                await pg.close()
            await browser.close()
        return res

    out["web"] = asyncio.run(draw())
    result(out)


if MODE == "save":
    save_mode()
    sys.exit(0)
if MODE == "edge":
    edge_mode()
    sys.exit(0)
if MODE == "stockop":
    stockop_mode()
    sys.exit(0)
if MODE == "ops":
    ops_mode()
    sys.exit(0)
if MODE == "taskman":
    taskman_mode()
    sys.exit(0)


# ===================================================================== the test
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def run_mode(mode, extra_env=None, timeout=300):
    env = dict(os.environ, **(extra_env or {}))
    try:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), mode], capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, "timed out"
    for line in p.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[7:]), ""
    return None, (p.stdout[-1500:] + p.stderr[-1500:])


# ---------------------------------------------------------------- the session file
got, err = run_mode("save")
check("session file: the run finished", got is not None, err)
if got:
    check("New session just after an answer: the file stays removed (the answer's save, still under way, "
          "wrote the old session back)", got["closed_gone"], got)
    check("New session just after an answer: the next start doesn't continue the old session (it was also "
          "filed in the history a second time when that one ended)", got["closed_not_restored"], got)
    check("New session just after an answer: the old session filed once", got["history_once"] == 1, got)
    check("New session started at once: the file holds the new session, not the answer's old one",
          got["reset_new_kept"], got)
    check("two answers' saves, the first slower: the file holds the newer", got["newer_kept"], got)
    check("no thread to be had: the session written at once, nothing raised into the reviewer's hook",
          got["no_thread_saved"] is True, got)
    check("no thread to be had: the predictions written, the predictor told, the lock not left held",
          got["no_thread_pred"], got)
    check("a predictions write that fails on its thread lets the lock go", got["failed_write_lock_free"], got)

# ---------------------------------------------------------------- the reviewer's operations
stock, err = run_mode("stockop")
check("the stock engine answered a card", stock is not None, err)
if stock:
    check(f"an answer's changes have `deck` set (the deck's counts for today): {', '.join(stock)}", "deck" in stock,
          stock)
    got, err = run_mode("ops", {"RT_AUDIT_ANSWER_CHANGES": json.dumps(stock)})
    check("the reviewer's operations: the run finished", got is not None, err)
    if got:
        pc = got["per_card"]
        print(f"     per card: deck's name asked {pc['name']:.1f}, current deck {pc['current']:.1f}, time cap "
              f"{pc['limit']:.1f} (1, 1, 1 before: four calls to the collection)")
        check("per card: the deck's name kept for the visit (asked at every card: each answer forgot it)",
              pc["name"] == 0 and pc["current"] == 0, pc)
        check("per card: the answers' time cap kept per deck (looked up at every answer)", pc["limit"] == 0, pc)
        check("a deck renamed elsewhere: the next card has the new name", got["rename_seen"], got)
        check("a preset's time limit changed (deck options; the reviewer's own, should it ever): the next "
              "answer capped by it", got["preset_caps"] == [2.0, 3.0, 4.0], got["preset_caps"])
        check("the answers after a preset's change: its cap asked once", got["cap_kept"], got)
        check("an undo (no initiator): the deck's name and the time caps forgotten", got["undo_forgets"], got)
        check("an undo: the undone answer taken off when its card shows again", got["undo_pops"], got)
        check("the undo of a new card's answer (a predicted pass, no R): its logged row taken off too (the "
              "answer was logged twice)", got["undo_row"][1] == got["undo_row"][0] - 1, got["undo_row"])
        check("the deck's last card answered, the next visit soon after: its first card has no load time from "
              "that press (20 s counted as one before)", got["no_stale_load"], got)
        check("a reset (after a sync): the deck's name, the time caps and the deck forgotten", got["reset_forgets"],
              got)
        check("leaving the review screen: the deck's name and the deck forgotten", got["leave_forgets"], got)
        check("closing the profile: the time caps and the cards' histories forgotten", got["close_forgets"], got)

# ---------------------------------------------------------------- beside the collection's tasks
got, err = run_mode("taskman")
check("the fork's TaskManager: the run finished", got is not None, err)
if got:
    slow = got["slow"]
    print(f"     a task on the collection asked for just after waited: pass predictor {got['predictor_wait']} s, "
          f"time model {got['retrain_wait']} s, sessions' replay {got['replay_wait']} s (each fit {slow} s here: "
          f"the whole fit before)")
    check("every 50th answer: the RWKV queue's refresh doesn't wait for the pass predictor's write, read and fit "
          "(none uses the collection)", got["predictor_wait"] < slow / 2, got)
    check("the pass predictor's fit still arrives", got["predictor_fit"], got)
    check("the day's first opening: the sync, the deck list's and the overview's counts don't wait for the time "
          "model's fit (only for its read of the review log)", got["retrain_wait"] < slow / 2, got)
    check("the time model still trained and installed, the scored cards' terms with it", got["retrain_model"], got)
    check("the dashboard's accuracy page: the sessions' replay runs beside the collection's tasks",
          got["replay_wait"] < slow / 2, got)
    check("the sessions' replay still arrives", got["replay_result"], got)
    check("mw.col read only on the main thread (the training and the replay read it on theirs)",
          got["col_off_main"] == 0, got)

# ---------------------------------------------------------------- the side box's border
got, err = run_mode("edge")
check("Distance from Edge gone: the run finished", got is not None, err)
if got:
    check("Distance from Edge gone: not a setting any more (config.json)", got["default_gone"], got)
    check("an old stored Distance from Edge: read without an error and left out", got["old_value_read"] is True, got)
    check("an old stored Distance from Edge: not sent to the page", got["not_sent"], got)
    check("an old stored Distance from Edge: dropped at the next save", got["dropped_on_save"], got)
    w = got["web"]
    print("     a side's box from the screen's edge, given an old 25 %: " + ", ".join(
        f"{k} {v['right' if 'right' in k else 'left']:.1f} px" for k, v in w.items()) +
          " (portrait 106.2 and landscape 221.0 px before)")
    for k, v in w.items():
        gap = v["right" if "right" in k else "left"]
        check(f"the {k} box on the 8 px border, an old Distance from Edge given ({gap:.1f} px)",
              abs(gap - 8) < 0.6, v)

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
