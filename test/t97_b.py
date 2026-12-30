"""-97, the review's flip: the answer bar gets its new side with the card's, inert until the card is on screen
(together); what one step sends to a page goes as one script, and what the page shows already isn't sent
(onescript); no window is made for the save of an answer (quickgrade); Show Answer asks the engine nothing it was just
told (quickflip); auto advance and an edit don't come between a grade and the next card (between); the Remaining Time
add-on saves its session once the next card is up. The page's part, taps while the card isn't up among it, in WebKit
(else Chromium).
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t97_b.py
"""
import asyncio
import os
import re
import sys
import tempfile
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={"keep_awake": False})
import aqt.progress  # noqa: E402
import aqt.webview  # noqa: E402
from anki.cards import Card  # noqa: E402
from anki.collection import OpChanges  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QEvent, Qt, QTimer  # noqa: E402
from aqt.reviewer import Reviewer, V3CardInfo  # noqa: E402
from aqt.webview import AnkiWebView, AnkiWebViewKind  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.review import bottombar, onescript, quickflip, quickgrade, together  # noqa: E402
from kioku.custom.usage import pace  # noqa: E402

aqt.webview.sip = types.SimpleNamespace(isdeleted=lambda _w: False)  # (the pages here are no Qt widgets)


class Page:
    """A page's queue as Anki has it, with the kit's part; `sent`: the scripts that reached the page."""

    eval, evalWithCallback = AnkiWebView.eval, AnkiWebView.evalWithCallback
    _queueAction, _maybeRunActions = AnkiWebView._queueAction, AnkiWebView._maybeRunActions
    on_operation_did_execute = AnkiWebView.on_operation_did_execute

    def __init__(self, kind):
        self._kind, self._pendingActions, self._domDone, self.sent = kind, [], True, []

    def _evalWithCallback(self, js, cb):
        self.sent.append(js)

    def isVisible(self):
        return True

    def page(self):
        return types.SimpleNamespace(setBackgroundColor=lambda c: None)

    def take(self):
        sent, self.sent = self.sent, []
        return sent

    def __getattr__(self, name):
        if name.startswith("__") or name in ("_kc_early", "_kc_waits"):
            raise AttributeError(name)
        return lambda *a, **k: None


card_page, bar = Page(AnkiWebViewKind.MAIN), Page(AnkiWebViewKind.BOTTOM_TOOLBAR)
col = env.mw.col
did = col.decks.id("Test")
col.decks.set_current(did)
for i, front in enumerate(("q0", "q1 <img src=x.png>", r"q2 \(x\)")):
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"], note["Back"] = front, f"a{i}"
    col.add_note(note, did)
col.sched.describe_next_states = lambda states: ["<10m", "1d", "3d", "8d"]  # (the stock engine lacks the fork's states)


def reviewer(n=0):
    from anki.scheduler.v3 import QueuedCards, SchedulingContext, SchedulingStates

    card = Card(col, sorted(col.find_cards("deck:Test"))[n])
    qc = QueuedCards(new_count=12, learning_count=3, review_count=148)
    top = qc.cards.add()
    top.card.CopyFrom(card._to_backend_card())
    rev = Reviewer.__new__(Reviewer)
    rev.mw, rev.web, rev.bottom, rev.card = env.mw, card_page, types.SimpleNamespace(web=bar), card
    rev._v3 = V3CardInfo(queued_cards=qc, states=SchedulingStates(), context=SchedulingContext())
    card.start_timer()
    rev.state, rev._reps, rev._qa_update_id, rev._qa_transition_active = "transition", 0, 0, False
    rev._state_mutation = rev._rwkv_remaining_count_override = rev._desired_retention_override = None
    rev._scheduling_states_pending = rev.auto_advance_enabled = False
    rev._show_answer_timer = rev._show_question_timer = None
    rev._review_card_generation = 1
    rev._ensure_scheduling_states_ready = lambda reason: True
    rev._scheduling_states_are_populated = lambda: True
    rev._run_state_mutation_hook = lambda: None
    rev._mungeQA = lambda text: text
    env.mw.reviewer = rev
    card_page.take(), bar.take()
    return rev


env.mw.web, env.mw.bottomWeb, env.mw.state = card_page, bar, "review"
env.mw.toolbarWeb = getattr(env.mw, "toolbarWeb", None) or Page(AnkiWebViewKind.TOP_TOOLBAR)


def up(rev, side):
    """The page's message: the side is on screen."""
    done = rev._on_question_rendered if side == "question" else rev._on_answer_rendered
    done(rev._qa_update_id, rev.card.id)


def drawn(scripts, name):
    return [s for s in scripts if re.search(r"(?<!_)\b%s\(" % name, s)]


# --- the bar with the card ------------------------------------------------------------------------------
reviewer()._showAnswerButton()  # (a new page's first drawing sends the bar's settings, too)
rev = reviewer()
rev._showQuestion()
page, now = card_page.take(), bar.take()
check("a question: the card's page gets one script", len(page) == 1 and "_showQuestion(" in page[0], [p[:90] for p in page])
check("... and Show Answer goes with it, not when the card is up", len(drawn(now, "showQuestion")) == 1, [s[:90] for s in now])
said = "".join(now)
check("... inert before it's drawn, and nothing makes it active", "Active(false)" not in said
      and 0 <= said.find("setReviewerTransitionActive(true)") < said.find("showQuestion("), [s[:200] for s in now])
check("... for Anki the card isn't up", rev._qa_transition_active and not rev._question_rendered)
rev._showAnswer()
check("Show Answer before the card is up does nothing", rev.state == "question" and not card_page.take() and not bar.take())
up(rev, "question")
now = bar.take()
check("the card is up: the bar is only made active", now and "Active(false)" in now[0] and not drawn(now, "showQuestion"), now)

rev._showAnswer()
page, now = card_page.take(), bar.take()
check("the answer: its buttons go with it, inert", len(drawn(now, "showAnswer")) == 1 and "Active(false)" not in "".join(now)
      and now[0].find("Active(true)") < now[0].find("showAnswer("), [s[:120] for s in now])
rev._answerCard(3)
check("a grade before the answer is up does nothing", rev.state == "answer" and not bar.take())
up(rev, "answer")
now = bar.take()
check("... and once it's up they are only made active", "Active(false)" in "".join(now) and not drawn(now, "showAnswer"), now)

# what the bar shows changed in between: Anki's own call has the last word
rev = reviewer()
rev._showQuestion()
bar.take()
rev._rwkv_remaining_count_override = (1, types.SimpleNamespace(new_count=5, learning_count=1, review_count=9, review_limit=None))
rev._remaining = lambda: "5 + 1 + 9"
up(rev, "question")
now = drawn(bar.take(), "showQuestion")
check("other counts by the time the card is up: drawn again with them", len(now) == 1 and "5 + 1 + 9" in now[0], now)
rev = reviewer()
rev._showQuestion()
bar.take()
gui_hooks.operation_did_execute(OpChanges(card=True), None)
bar.take()
up(rev, "question")
check("an operation from elsewhere in between: drawn again", len(drawn(bar.take(), "showQuestion")) == 1)
rev = reviewer()
rev._showQuestion()
first = rev._qa_update_id
rev._showQuestion()
bar.take()
rev._on_question_rendered(first, rev.card.id)
check("the message of a side that was replaced: the bar stays inert", "Active(false)" not in "".join(bar.take()))
rev = reviewer()
rev._showQuestion()
up(rev, "question")
bar.take()
rev._showAnswerButton()
check("asked for at any other time, it is drawn", len(drawn(bar.take(), "showQuestion")) == 1)

# answer buttons that aren't final yet
for why, change in (("a custom scheduler at work", lambda r: setattr(r, "_state_mutation", object())),
                    ("states not there yet", lambda r: setattr(r, "_scheduling_states_are_populated", lambda: False))):
    rev = reviewer()
    rev._showQuestion()
    up(rev, "question")
    change(rev)
    bar.take()
    rev._showAnswer()
    check(f"{why}: the buttons come after the answer, as before", not drawn(bar.take(), "showAnswer"))
from aqt.rwkv import runtime_state, scheduling_states  # noqa: E402

rev = reviewer()
rev._showQuestion()
up(rev, "question")
bar.take()
asked = []
hook = lambda buttons, r, c: (asked.append(1), buttons)[1]  # noqa: E731
gui_hooks.reviewer_will_init_answer_buttons.append(hook)
had = runtime_state._reviewer_backend, scheduling_states._current_reviewer_prediction
runtime_state._reviewer_backend, scheduling_states._current_reviewer_prediction = object(), lambda *a: None
real_update = aqt.rwkv_scheduler.update_reviewer_scheduling_states
aqt.rwkv_scheduler.update_reviewer_scheduling_states = lambda states, r, c: states
rev._showAnswer()
check("RWKV has no answer for the card yet: the same, and no add-on was asked", not drawn(bar.take(), "showAnswer") and not asked, asked)
scheduling_states._current_reviewer_prediction = lambda *a: object()
up(rev, "answer")
check("... drawn when the answer is up", len(drawn(bar.take(), "showAnswer")) == 1 and len(asked) == 1, asked)
runtime_state._reviewer_backend, scheduling_states._current_reviewer_prediction = had
aqt.rwkv_scheduler.update_reviewer_scheduling_states = real_update
gui_hooks.reviewer_will_init_answer_buttons.remove(hook)
was, together.cost = together.cost, together.SLOW * 2
rev = reviewer()
rev._showQuestion()
up(rev, "question")
bar.take()
rev._showAnswer()
check("buttons that take long to work out come after the answer", not drawn(bar.take(), "showAnswer"))
together.cost = was

# a card the page has to wait for
for n, what in ((1, "a picture"), (2, "MathJax")):
    rev = reviewer(n)
    rev._showQuestion()
    page, now = card_page.take(), bar.take()
    side = f"question:{rev._qa_update_id}:{rev.card.id}"
    check(f"a card with {what}: the page is asked to say when it's in, the bar waits",
          "kcTell(" in page[0] and side in page[0] and not drawn(now, "showQuestion"), page[0][:200])
    gui_hooks.webview_did_receive_js_message((False, None), "kc-in:question:0:1", rev)
    check("... not for another side's message", not drawn(bar.take(), "showQuestion"))
    gui_hooks.webview_did_receive_js_message((False, None), "kc-in:" + side, rev)
    now = bar.take()
    check("... and is drawn, inert, when it does", len(drawn(now, "showQuestion")) == 1 and "Active(false)" not in "".join(now))
    up(rev, "question")
    check("... then only made active", not drawn(bar.take(), "showQuestion"))

# off, or in trouble: Anki's way
custom.config.save({"speed": False})
rev = reviewer()
rev._showQuestion()
page, now = card_page.take(), bar.take()
check("Speed off: the bar comes after the card", not drawn(now, "showQuestion") and not any(s.startswith("try{") for s in page), page)
up(rev, "question")
check("... by Anki's own call", len(drawn(bar.take(), "showQuestion")) == 1)
custom.config.save({"speed": True})
drawer, together._mine["question"] = Reviewer._showAnswerButton, None
Reviewer._showAnswerButton = lambda self: 1 / 0
rev = reviewer()
quiet = sys.excepthook
sys.excepthook = lambda *a: None
rev._showQuestion()
sys.excepthook = quiet
Reviewer._showAnswerButton, together._mine["question"] = drawer, drawer
check("an error while the bar is drawn early: the card is there all the same", "_showQuestion(" in "".join(card_page.take()) and together._off)
bar.take()
up(rev, "question")
check("... the bar comes with Anki's own call, and from then on only so", len(drawn(bar.take(), "showQuestion")) == 1 and not together._can(rev, "question"))
together._off = False

# --- RWKV's counts, come while the answer is up ------------------------------------------------------------
from anki.scheduler.v3 import QueuedCards  # noqa: E402


def counted(side, back=0):
    """What the bar is told when RWKV has counted, with this side up."""
    rev = reviewer()
    rev._showQuestion()
    up(rev, "question")
    now = rev._review_card_generation
    rev._rwkv_remaining_count_override = (now, None)
    if side == "answer":
        rev._showAnswer()
        up(rev, "answer")
    bar.take()
    rev._finish_rwkv_remaining_count_refresh(card_id=rev.card.id, generation=now - back,
                                             counts=QueuedCards(new_count=12, learning_count=3, review_count=147))
    return bar.take()


got = counted("answer")
check("RWKV's counts, come while the answer is up: the bar gets them", len(got) == 1 and len(drawn(got, "kcCounts")) == 1
      and ">147<" in got[0] and "\\u2026" not in got[0], got)
got = counted("question")
check("... on the question Anki's own call does it, alone", len(got) == 1 and len(drawn(got, "setRemainingCounts")) == 1, got)
check("... those for a card before: nothing", counted("answer", 1) == [])

# --- one script per page and step ------------------------------------------------------------------------
w = Page(AnkiWebViewKind.MAIN)
with onescript.hold(w):
    for js in ("_setQAInteractionEnabled(false);", '_showQuestion("a", "b", "c", "d");', "_drawFlag(0);", "_drawMark(false);"):
        w.eval(js)
one = w.take()
check("a step's scripts go as one, in Anki's order, each by itself", len(one) == 1 and one[0].count("try{") == 4
      and [one[0].find(x) for x in ("_setQA", "_showQuestion", "_drawFlag", "_drawMark")] == sorted(
          one[0].find(x) for x in ("_setQA", "_showQuestion", "_drawFlag", "_drawMark")), one)
w.eval("_drawFlag(0);"), w.eval("_drawMark(false);")
check("a flag and a mark the page shows aren't sent again", not w.take())
w.eval("_drawFlag(3);")
check("... another flag is", w.take() == ["_drawFlag(3);"])
w.eval("window.x = 1; _drawFlag(0);"), w.take(), w.eval("_drawFlag(3);")
check("... and so is one after a script that may have changed it", w.take() == ["_drawFlag(3);"])
w._domDone = False
w.eval("_drawFlag(3);")
w._domDone = True
w._maybeRunActions()
check("a page that has just loaded knows none", w.take() == ["_drawFlag(3);"])
with onescript.hold(w):
    w.eval("_drawFlag(1);"), w.eval("alert(1)"), w.eval("_drawMark(true);")
check("a script that isn't Anki's or the kit's own stays by itself, in its place", w.take() == ["_drawFlag(1);", "alert(1)", "_drawMark(true);"])
with onescript.hold(w):
    w.eval("_drawFlag(2);"), w.evalWithCallback("getTypedAnswer();", lambda v: None)
    check("a script that wants an answer doesn't wait, nor what was before it", w.take() == ["_drawFlag(2);", "getTypedAnswer();"])
told = {}
for kind in ("MAIN", "TOP_TOOLBAR", "BOTTOM_TOOLBAR", "EDITOR"):
    w = Page(getattr(AnkiWebViewKind, kind))
    w.on_operation_did_execute(OpChanges(card=True), object())
    told[kind] = len(w.take())
check("an operation is told to the editor's page, not to three that don't listen", told == dict(MAIN=0, TOP_TOOLBAR=0, BOTTOM_TOOLBAR=0, EDITOR=1), told)
w = Page(AnkiWebViewKind.BOTTOM_TOOLBAR)
w.eval(onescript.NO_TIMEBOX)
known = onescript.shows(w, onescript.NO_TIMEBOX)
w.eval("setTimeboxProgress(12, 300, 2);")
check("the bar's page says whether a timebox runs, not the engine", known and not onescript.shows(w, onescript.NO_TIMEBOX))
w = Page(AnkiWebViewKind.MAIN)
onescript.later(w, "window.kcUndoToast && kcUndoToast({});")
check("the Undo capsule waits for the page's next script", not w.take())
w.on_operation_did_execute(OpChanges(card=True), None)
check("... at most until the operation is done", len(w.take()) == 1)

# --- the save's window -----------------------------------------------------------------------------------
from aqt.progress import ProgressDialog, ProgressManager  # noqa: E402

made = []


class Dialog(ProgressDialog):
    def __init__(self, parent):
        made.append(self)
        super().__init__(parent)


aqt.progress.ProgressDialog = Dialog
manager = ProgressManager(env.mw)
env.mw.progress, had = manager, env.mw.progress
env.mw.inMainThread = lambda: True
rev = reviewer()  # (between two cards)
manager.start(label="Saving", parent=env.mw)
check("an answer's save: running for Anki, no window made", manager.busy() == 1 and not made and manager.want_cancel() is False, made)
manager.finish()
check("... and over", manager.busy() == 0 and manager._win is None)
manager.start(label="Saving", parent=env.mw, max=7)
manager._showWin()
check("... one that takes long shows the window, as Anki set it up", len(made) == 1 and made[0].isVisible()
      and made[0].form.label.text() == "Saving" and made[0].form.progressBar.maximum() == 7
      and made[0].windowModality() == Qt.WindowModality.ApplicationModal,
      made and (made[0].isVisible(), made[0].form.label.text(), made[0].form.progressBar.maximum(), made[0].windowModality()))
manager.update(label="Still")
check("... and Anki goes on with that one", made[0].form.label.text() == "Still")
manager._shown = time.monotonic() - 5
manager.finish()
check("... until it closes it", manager._win is None and not made[0].isVisible())


def timers():
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    return len(env.mw.findChildren(QTimer))


before = timers()
for _ in range(3):
    manager.start(label="Saving", parent=env.mw)
    manager.finish()
kept = timers() - before
speed_, quickgrade.speed.enabled = quickgrade.speed.enabled, lambda: False
manager.start(label="Saving", parent=env.mw)
manager.finish()
quickgrade.speed.enabled = speed_
made.pop()  # (without Speed the window is made, too)
check("Anki's two timers for the window end with the save (without Speed they stay, as in Anki)",
      (kept, timers() - before) == (0, 2), (kept, timers() - before))
manager.start(label="Saving", parent=env.mw)
manager.start(label="Another in it", parent=env.mw)
manager.finish()
check("... not before the last operation is over", manager._show_timer is not None and manager._show_timer.isActive())
manager.finish()
rev.state = "question"
manager.start(label="Other", parent=env.mw)
check("any other operation has its window from the start", len(made) == 2)
manager.finish()
aqt.progress.ProgressDialog = ProgressDialog
env.mw.progress = had

# --- Show Answer without the engine ---------------------------------------------------------------------
from concurrent.futures import ThreadPoolExecutor  # noqa: E402

from anki._backend import RustBackend  # noqa: E402
from aqt.main import AnkiQt  # noqa: E402
from aqt.taskman import TaskManager  # noqa: E402

for name in ("prepare_card_text_for_display", "_add_play_buttons"):
    setattr(env.mw, name, types.MethodType(getattr(AnkiQt, name), env.mw))
asked, marks, run_command = [], [], RustBackend._run_command


def command(self, *args):
    asked.append(args[:2])
    return run_command(self, *args)


def sent(js, _cb):
    marks.append(len(asked))
    card_page.sent.append(js)


def flip(n, between=lambda rev: None):
    """The answer's script, and how often the engine was asked before it went."""
    rev = reviewer(n)
    del rev._mungeQA  # Anki's own
    rev._showQuestion()
    up(rev, "question")
    between(rev)
    card_page.take(), asked.clear(), marks.clear()
    rev._showAnswer()
    i, js = next((i, js) for i, js in enumerate(card_page.take()) if "_showAnswer(" in js)
    bar.take()
    return js[js.index("_showAnswer("):], marks[i]


RustBackend._run_command, card_page._evalWithCallback = command, sent
for n, what in ((0, "a plain card"), (1, "a card with a picture")):
    text, times = flip(n)
    custom.config.save({"speed": False})
    plain, before = flip(n)
    custom.config.save({"speed": True})
    check(f"Show Answer, {what}: the engine isn't asked before the answer goes to the page", times == 0 and before >= 3, (times, before))
    check("... and the answer is Anki's", text.split("\n")[0] == plain.split("\n")[0], (text[:300], plain[:300]))
check("... after an operation from elsewhere it's asked again", flip(0, lambda rev: gui_hooks.operation_did_execute(OpChanges(deck_config=True), None))[1] >= 3)
check("... and after a new setting", flip(0, lambda rev: custom.config.save({}))[1] >= 3)
check("... and about another text", flip(1, lambda rev: setattr(rev.card._render_output, "answer_text", "<img src='a b.png'>"))[1] == 1)


def options(rev):
    conf = col.decks.config_dict_for_deck_id(did)
    conf["autoplay"] = False
    col.decks.update_config(conf)
    gui_hooks.operation_did_execute(OpChanges(deck_config=True), None)


plays = []
gui_hooks.reviewer_will_play_answer_sounds.append(lambda card, tags: plays.append(card.autoplay()))  # (what Anki was told)
flip(0, options)
check("... so new deck options count at once", plays == [False], plays)
RustBackend._run_command = run_command
del card_page._evalWithCallback

pool = types.SimpleNamespace(_on_closures_pending=lambda: None, run_on_main=lambda f: f(), _collection_executor=ThreadPoolExecutor(1),
                             _no_collection_executor=ThreadPoolExecutor(1))
got = []
for args, more in (((None, {"task": 7}, True), {}), ((None, {"task": 7}, False), {}), ((), {"args": {"task": 7}}),
                   ((), {"args": {"task": 7}, "uses_collection": False})):
    got.append(TaskManager.run_in_background(pool, lambda task: (task, quickflip.busy()), *args, **more).result())
try:
    TaskManager.run_in_background(pool, task=lambda: 1 / 0).result()
except ZeroDivisionError:
    got.append(quickflip.busy())
check("the collection is in use while a background task has it, also one that fails", got == [(7, True), (7, False)] * 2 + [False], got)
quickflip._running = 1
rev = reviewer()
rev._showQuestion()
check("... then the bar isn't drawn with the card (it could wait, and the card with it)", not drawn(bar.take(), "showQuestion"))
up(rev, "question")
check("... but once the card is up", len(drawn(bar.take(), "showQuestion")) == 1)


def waiting(deck):
    """Anki's engine, held for 60 ms."""
    time.sleep(0.06)
    return options_of(deck)


pace._session = pace.Session(time.monotonic(), 0, cards=2, next=[0.2], shown=[0.05])
was, options_of, col.decks.config_dict_for_deck_id = together.cost, col.decks.config_dict_for_deck_id, waiting
rev._showAnswer()
up(rev, "answer")
del col.decks.config_dict_for_deck_id
check("... a wait there doesn't count as slow buttons", len(drawn(bar.take(), "showAnswer")) == 1 and together.cost == was, (was, together.cost))
quickflip._running = 0
rev = reviewer()
rev._showQuestion()
up(rev, "question")
rev._showAnswer()
up(rev, "answer")
line = pace.summary(pace._session, time.monotonic(), 1.0, "")
check("the log says how long the buttons took, and how often they came with the answer", len(pace._session.buttons) == 2
      and re.search(r"answer buttons made in \d+ ms \(slowest [6-9]\d ms\), 1 times with the answer;", line), line)
pace._session = None
bar.take()

# --- between a grade and the next card -------------------------------------------------------------------
conf = col.decks.config_dict_for_deck_id(did)
conf["answerAction"], conf["waitForAudio"] = 0, False  # (Bury Card, Anki's first choice)
env.mw.progress, env.mw.app = manager, types.SimpleNamespace(focusWidget=lambda: env.mw)


def spin(ms):
    until = time.monotonic() + ms / 1000
    while time.monotonic() < until:
        ui39.app.processEvents()
        time.sleep(0.002)


def in_time(rev, seconds):
    conf["secondsToShowAnswer"] = seconds
    col.decks.update_config(conf)
    rev._showAnswer()
    up(rev, "answer")


def late(steps):
    """Auto advance's time for an answer runs out while `steps` go on: how often it rang, and what it buried."""
    buried, rung = [], []
    rev = reviewer()
    rev.auto_advance_enabled, rev.bury_current_card = True, lambda: buried.append(rev.card.id)
    rev._on_show_question_timeout = lambda: (rung.append(1), Reviewer._on_show_question_timeout(rev))
    rev._showQuestion()
    up(rev, "question")
    in_time(rev, 0.01)
    if steps < 0:  # (graded and saved: RWKV sorts before the next card)
        rev.state = "transition"
    elif steps:  # (the answer's save, and the next card)
        rev.state = "transition"
        manager.start(parent=env.mw)
        spin(30)
        manager.finish()
        rev.card = Card(col, sorted(col.find_cards("deck:Test"))[1])
        rev._showQuestion()
    if steps > 1:
        up(rev, "question")
    if steps > 2:
        in_time(rev, 5 if steps == 3 else 0)
    spin(150)
    return len(rung), buried


def sound(graded):
    """The answer's sound outlasts its time, then ends by itself, or because the card was graded: what was buried."""
    buried, rev, player = [], reviewer(), types.SimpleNamespace(current_player=1, queue_is_empty=lambda: True, play_tags=lambda tags: None)
    rev.auto_advance_enabled, rev.bury_current_card = True, lambda: buried.append(rev.card.id)
    conf["waitForAudio"], aqt.reviewer.av_player, was = True, player, aqt.reviewer.av_player
    rev._showQuestion()
    up(rev, "question")
    in_time(rev, 0.01)
    spin(50)
    if graded:
        rev.state, rev.card = "transition", Card(col, sorted(col.find_cards("deck:Test"))[1])
        rev._showQuestion()
    player.current_player = None
    rev._on_av_player_did_end_playing()
    spin(180)
    conf["waitForAudio"], aqt.reviewer.av_player = False, was
    return buried


check("auto advance buries a card whose time is up", late(0) == (1, sorted(col.find_cards("deck:Test"))[:1]))
for steps, what in ((-1, "nor the graded one while RWKV sorts"), (1, "before it's on screen"), (2, "its question on screen"), (3, "its answer on screen, with its own time"),
                    (4, "its answer on screen, with no time set")):
    got = late(steps)
    check(f"... graded meanwhile, not the next card, {what}", got == (1, []), got)
check("... when its sound ends, if that lasts longer", sound(False) == sorted(col.find_cards("deck:Test"))[:1])
check("... not the next card, when the grade ended the sound", not sound(True))

held, told, shown = [], [], []


class Save:
    """The operation that saves a grade; it ends when the test says so."""

    def __init__(self, **_kw):
        held.append(self)

    def success(self, fn):
        self.ok = fn
        return self

    def failure(self, fn):
        self.failed = fn
        return self

    def run_in_background(self, initiator):
        manager.start(parent=env.mw)

    def end(self, how, *args):
        manager.finish()
        how(*args)


def answered():
    """A review with its first card's answer up."""
    rev = reviewer()
    cards, rev.taken = iter(sorted(col.find_cards("deck:Test"))[1:]), []

    def take():
        rev.card, rev._v3 = Card(col, next(cards)), v3
        rev.taken.append(rev.card.id)

    v3, rev._get_next_v3_card, rev._get_rwkv_undo_restored_card = rev._v3, take, lambda: False
    rev._previous_card_info = rev._card_info = types.SimpleNamespace(set_card=lambda card: None)
    rev._answeredIds, rev._refresh_needed = [], None
    rev._showQuestion()
    up(rev, "question")
    rev._showAnswer()
    up(rev, "answer")
    card_page.take(), bar.take()
    return rev


def grading():
    """... and just graded: the grade is being saved."""
    rev = answered()
    rev._answerCard(3)
    card_page.take(), bar.take()
    return rev, held[-1]


def changed(rev, what):
    """An operation from elsewhere has ended."""
    rev._refresh_needed = what
    rev.refresh_if_needed()


from aqt.deckbrowser import DeckBrowser  # noqa: E402
from aqt.overview import Overview  # noqa: E402
from aqt.reviewer import RefreshNeeded  # noqa: E402

aqt.reviewer.answer_card, answer_card = Save, aqt.reviewer.answer_card
aqt.rwkv_scheduler.prepare_reviewer_queue_order, prepare = lambda r: None, aqt.rwkv_scheduler.prepare_reviewer_queue_order  # (the fork's engine)
aqt.operations.show_exception, show_exception = lambda **kw: shown.append(kw["exception"]), aqt.operations.show_exception
col.sched.state_is_leech, env.mw.fade_in_webview = lambda state: False, lambda: None
gui_hooks.reviewer_did_answer_card.append(lambda r, card, ease: told.append(card.id))
rev, save = grading()
first = rev.card.id
changed(rev, RefreshNeeded.QUEUES), changed(rev, RefreshNeeded.NOTE_TEXT)
check("a reset or an edit while a grade is saved: neither the next card nor the graded one again", rev.state == "transition" and rev.card.id == first
      and not rev.taken and not card_page.take() and not told, (rev.state, rev.taken, told))
save.end(save.ok, OpChanges())
check("... the grade brings the next card, and all hear of it", told == [first] and len(rev.taken) == 1 and rev.state == "question", (told, rev.taken))
rev, save = grading()
rev._prepare_rwkv_queue_order_then_next_card = lambda *a, **k: None  # (RWKV sorts before the next card)
aqt.rwkv_scheduler.reviewer_queue_order_enabled, order = lambda r: True, aqt.rwkv_scheduler.reviewer_queue_order_enabled
aqt.rwkv_scheduler.reviewer_queue_order_refresh_before_next_card, before = lambda r: True, aqt.rwkv_scheduler.reviewer_queue_order_refresh_before_next_card
save.end(save.ok, OpChanges())
rev._answerCard(3)  # (a tap too many)
manager.start(parent=env.mw)
changed(rev, RefreshNeeded.NOTE_TEXT)
check("... an edit while RWKV sorts before the next card doesn't draw the graded one again", rev.state == "transition" and not card_page.take())
rev.nextCard()
check("... and RWKV's next card comes, whatever else is running", len(rev.taken) == 1 and rev.state == "question", rev.taken)
manager.finish()
aqt.rwkv_scheduler.reviewer_queue_order_enabled, aqt.rwkv_scheduler.reviewer_queue_order_refresh_before_next_card = order, before

rev, save = grading()
manager.start(parent=env.mw)
save.end(save.failed, ValueError("no"))
check("a grade that can't be saved: the error and the next card, whatever else is running", len(shown) == 1 and len(rev.taken) == 1, (shown, rev.taken))
manager.finish()
rev, save = grading()
rev.card.id = 1
changed(rev, RefreshNeeded.QUEUES)
check("the graded card has been deleted: the next card, as before", len(rev.taken) == 1)
manager.finish()
rev, save = grading()
rev._advance_card_generation()
changed(rev, RefreshNeeded.QUEUES)
check("the review left and opened again while a grade is saved: its first card comes", len(rev.taken) == 1)
manager.finish()
rev, save = grading()
save.end(lambda: None)
changed(rev, RefreshNeeded.QUEUES)
check("a grade whose end went wrong holds nothing back", len(rev.taken) == 1)
rev = answered()
no = lambda go, r, card: (False, go[1])  # noqa: E731
gui_hooks.reviewer_will_answer_card.append(no)
rev._answerCard(3)
gui_hooks.reviewer_will_answer_card.remove(no)
manager.start(parent=env.mw)
rev.state, rev._qa_transition_active = "transition", True
changed(rev, RefreshNeeded.QUEUES)
check("... nor does one that wasn't accepted", len(rev.taken) == 1)
manager.finish()
custom.config.save({"speed": False})
rev, save = grading()
changed(rev, RefreshNeeded.QUEUES)
check("Speed off: Anki's way", len(rev.taken) == 1)
manager.finish()
custom.config.save({"speed": True})

# a card taken out of the queue stays on screen until RWKV has sorted
aqt.rwkv_scheduler.reviewer_queue_order_enabled = lambda r: True
first, columns = sorted(col.find_cards("deck:Test"))[0], "queue, due, ivl, flags, mod"
row = col.db.first(f"select {columns} from cards where id = ?", first)
for side, what, change in (("question", "buried", "queue = -3"), ("answer", "suspended", "queue = -1"),
                           ("question", "rescheduled", "due = due + 5, ivl = 5"),
                           ("question", "flagged", "flags = 2"), ("answer", "edited", "mod = mod + 9")):
    rev, sorts = answered(), []
    rev._prepare_rwkv_queue_order_then_next_card = lambda **k: sorts.append(k)
    if side == "question":
        rev._showQuestion()
        up(rev, side)
    card_page.take(), bar.take()
    col.db.execute(f"update cards set {change} where id = ?", first)
    changed(rev, RefreshNeeded.QUEUES)
    page, now, saves = "".join(card_page.take()), "".join(bar.take()), len(held)
    if side == "question":
        rev._showAnswer()
    rev._answerCard(3)
    if what in ("flagged", "edited"):
        check(f"a card only {what} works on", (rev.state == "answer" if side == "question" else len(held) == saves + 1)
              and len(sorts) == 1 and "Active(true)" not in now, (rev.state, now))
        if rev.state == "transition":  # (the answer's grade)
            manager.finish()
    else:
        check(f"a card {what} with its {side} up: nothing on it works any more, and it stays until the next card",
              rev.state == "transition" and rev._qa_transition_active and "Active(true)" in now and "_clearQA" not in page
              and not bar.take() and len(held) == saves and len(sorts) == 1, (rev.state, page, now, sorts))
        rev.nextCard()
        check("... which comes", len(rev.taken) == 1 and rev.state == "question")
    col.db.execute(f"update cards set ({columns}) = (?, ?, ?, ?, ?) where id = ?", *row, first)

# a review left open overnight: the engine takes no grade for a card that came yesterday
env.mw._check_day_rollover, manager.timer = lambda: None, lambda *a, **k: None  # (the timer for the day after)
for side, what, undone, passed in (("question", "a question", False, True), ("answer", "an answer", False, True), ("answer", "a card an undo has brought back", True, True),
                                   ("answer", "the same day", False, False)):
    rev, sorts = answered(), []
    rev._prepare_rwkv_queue_order_then_next_card = lambda **k: sorts.append(k)
    if side == "question":
        rev._showQuestion()
        up(rev, side)
    card_page.take(), bar.take()
    today, rev._rwkv_undo_restored_card_active = col.sched.day_cutoff, undone
    env.mw._last_day_cutoff = today - 86400 * passed
    AnkiQt._check_day_rollover(env.mw)
    now, saves = "".join(bar.take()), len(held)
    if side == "question":
        rev._showAnswer()
    rev._answerCard(3)
    if passed:
        check(f"a new day with {what} up: nothing on the card works any more, and it stays until RWKV has sorted",
              rev.state == "transition" and "Active(true)" in now and not bar.take() and len(held) == saves and len(sorts) == 1
              and env.mw._last_day_cutoff == today, (rev.state, now, len(held) - saves, sorts))
        rev.nextCard()
        check("... for the next card", len(rev.taken) == 1 and rev.state == "question")
    else:
        check("... the same day: it works on", len(held) == saves + 1 and not sorts and "Active(true)" not in now, (rev.state, now, sorts))
        manager.finish()
rev = answered()
env.mw.state, env.mw._last_day_cutoff = "overview", 0
AnkiQt._check_day_rollover(env.mw)
check("... no review open: nothing", rev.state == "answer")
env.mw.state = "review"
del manager.timer
aqt.rwkv_scheduler.reviewer_queue_order_enabled = order

# changes made while another window is in front
there = object()
for small in (OpChanges(card=True), OpChanges(card=True, note=True, note_text=True)):
    rev = answered()
    rev.op_executed(OpChanges(card=True, study_queues=True), there, False)
    waited = rev._refresh_needed
    rev.op_executed(small, there, False)
    kept = waited is rev._refresh_needed is RefreshNeeded.QUEUES and not rev.taken
    rev.refresh_if_needed()
    check(f"a card suspended in Browse, then another {'edited' if small.note else 'flagged'}: the next card when it's closed",
          kept and len(rev.taken) == 1 and rev._refresh_needed is None, (waited, rev.taken))
rev = answered()
rev.op_executed(OpChanges(card=True), rev, True)
check("... a flag set in the review itself does no more than before", not card_page.take() and not rev.taken and rev._refresh_needed is None)
rev.op_executed(OpChanges(card=True), there, True)
page = card_page.take()
check("... nor one from elsewhere with the review in front", not rev.taken and rev.state == "answer" and rev._refresh_needed is None
      and not [p for p in page if "_drawFlag" not in p and "opacity" not in p], page)
rev.op_executed(OpChanges(card=True), there, False)
check("... nor one that finds nothing waiting", rev._refresh_needed is RefreshNeeded.FLAG)

# a note or a flag saved while a review opens
rev = reviewer()
rev.card = None
for what in (RefreshNeeded.NOTE_TEXT, RefreshNeeded.FLAG):
    changed(rev, what)
rev.state = "question"  # (as the review before left it)
rev._redraw_current_card()
check("a note or a flag saved before a review has its first card: nothing to do", rev._refresh_needed is None and not card_page.take())
errors, quiet, sys.excepthook = [], sys.excepthook, lambda kind, *a: errors.append(kind)
own = types.MethodType(AnkiQt.on_operation_did_execute, env.mw)
gui_hooks.operation_did_execute.append(own)
env.mw.reviewer = types.SimpleNamespace(op_executed=lambda *a: 1 / 0)
for _ in range(2):
    gui_hooks.operation_did_execute(OpChanges(), None)
check("an error in what the main window does after an operation is shown, and it hears of the next one", errors == [ZeroDivisionError] * 2, errors)
gui_hooks.operation_did_execute.remove(own)
own = types.MethodType(AnkiQt.on_focus_did_change, env.mw)
gui_hooks.focus_did_change.append(own)
was, env.mw.state = env.mw.state, None
for name, cls, state in (("reviewer", Reviewer, "review"), ("overview", Overview, "overview"), ("deckBrowser", DeckBrowser, "deckBrowser")):
    screen = cls.__new__(cls)
    screen.mw, screen.card, screen.state, screen._refresh_needed = env.mw, types.SimpleNamespace(load=lambda: 1 / 0), "question", RefreshNeeded.FLAG
    screen.refresh = lambda: 1 / 0
    setattr(env.mw, name, screen)
    env.mw.state, _ = state, errors.clear()
    for _ in range(3):  # (each box that is closed brings the focus back)
        gui_hooks.focus_did_change(env.mw, None)
    once = list(errors)
    screen._refresh_needed = RefreshNeeded.FLAG
    gui_hooks.focus_did_change(env.mw, None)
    check(f"... an error as a window is closed over {state}: one box, not one after the other, and the next change is heard of",
          once == [ZeroDivisionError] and len(errors) == 2, (once, errors))
gui_hooks.focus_did_change.remove(own)
sys.excepthook, env.mw.state = quiet, was
aqt.reviewer.answer_card, aqt.operations.show_exception = answer_card, show_exception
aqt.rwkv_scheduler.prepare_reviewer_queue_order = prepare
del col.sched.state_is_leech
env.mw.progress = had
bar.take()

# --- the add-on's session --------------------------------------------------------------------------------
pkg = types.ModuleType("rt_rwkv")  # (its modules without starting the add-on)
pkg.__path__ = [os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")]
sys.modules["rt_rwkv"] = pkg
from rt_rwkv import tracker as rt_tracker  # noqa: E402

rt_tracker.CURRENT_FILE = os.path.join(tempfile.mkdtemp(), "current.json")
t = rt_tracker.Tracker(lambda: 0, lambda c: None)
t.session.start = time.time()
for _ in range(rt_tracker.SAVE_EVERY):
    t.save_soon()
check("Remaining Time: an answer isn't written before the next card", t.unsaved and not os.path.exists(rt_tracker.CURRENT_FILE))
t.save_waiting()
for _ in range(100):
    if os.path.exists(rt_tracker.CURRENT_FILE):
        break
    time.sleep(0.02)
check("... but once it's up", os.path.exists(rt_tracker.CURRENT_FILE) and not t.unsaved)
t.save_soon()
t.left_review()
check("... or the review is left", not t.unsaved)

# --- the pages -------------------------------------------------------------------------------------------
JS = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web", "js")
CALLS = "<script>window.msgs = []; window.pycmd = window.bridgeCommand = m => { msgs.push(m); };</script>"
EASE = "<table><tr>" + "".join(f"<td><button data-ease={i} onclick='pycmd(\"ease{i}\");'>{i}</button></td>" for i in range(1, 5)) + "</tr></table>"


def read(*name):
    with open(os.path.join(JS, *name), encoding="utf-8") as file:
        return file.read()


async def pages(p):
    from aqt.reviewer import ReviewerBottomBar

    browser = await paths.launch(p)
    pg = await browser.new_page(viewport={"width": 393, "height": 120})
    mw = types.SimpleNamespace(col=types.SimpleNamespace(conf={"timeLim": 0}))
    wc = types.SimpleNamespace(head="", body=bottombar.bottom_html(types.SimpleNamespace(mw=mw, card=None)))
    together._page_content(wc, ReviewerBottomBar.__new__(ReviewerBottomBar))
    await pg.set_content(f"<!doctype html><html><body>{CALLS}<script>{read('vendor', 'jquery.min.js')}</script>"
                         f"<script>{read('reviewer-bottom.js')}</script>{wc.body}</body></html>")
    said = lambda: pg.evaluate("msgs.splice(0).filter(m => m.startsWith('ease') || m === 'ans' || m === 'edit')")  # noqa: E731
    early = "h => { setReviewerTransitionActive(true); showAnswer(h); }"
    await pg.evaluate(early, EASE)
    good = await pg.locator("[data-ease='3']").bounding_box()
    x, y = good["x"] + good["width"] / 2, good["y"] + good["height"] / 2
    await pg.mouse.click(x, y)
    gap = await pg.locator("[data-ease='2']").bounding_box()
    await pg.mouse.click((gap["x"] + gap["width"] + good["x"]) / 2, y)
    await pg.evaluate("document.querySelector('[data-ease=\"3\"]').click()")
    check("a tap before the answer is on screen: nothing, on a button or between two", await said() == [])
    await pg.mouse.move(x, y)
    await pg.mouse.down()
    await pg.evaluate("setReviewerTransitionActive(false)")
    await pg.mouse.up()
    check("... nor when the finger was down before it and up after it", await said() == [])
    await pg.mouse.click(x, y)
    check("the next tap works, once", await said() == ["ease3"])
    # a finger that goes down on one side and up on the other (the bar can be active a moment before it has the answer's buttons)
    press = """([html, down]) => { showQuestion("<button id=ansbut onclick='pycmd(\\"ans\\");'>Show Answer</button>", 60);
      if (down) { document.getElementById("ansbut").dispatchEvent(new PointerEvent("pointerdown", {bubbles: true})); }
      showAnswer(html);
      document.querySelector("[data-ease='3']").dispatchEvent(new MouseEvent("click", {bubbles: true, cancelable: true, detail: 1})); }"""
    await pg.evaluate(press, [EASE, True])
    check("a finger down on Show Answer and up on a button that came there: nothing", await said() == [])
    await pg.evaluate(press, [EASE, False])
    check("... a tap without a finger (VoiceOver) works", await said() == ["ease3"])
    held = """between => { const b = document.querySelector("[data-ease='3']");
      b.dispatchEvent(new PointerEvent("pointerdown", {bubbles: true}));
      eval(between);
      document.querySelector("[data-ease='3']").dispatchEvent(new MouseEvent("click", {bubbles: true, cancelable: true, detail: 1})); }"""
    again = f"showAnswer({EASE!r});"
    await pg.evaluate(held, f"setReviewerTransitionActive(true); {again} setReviewerTransitionActive(false);")
    check("... a finger held while another card's answer came: nothing", await said() == [])
    await pg.evaluate(held, again)
    check("... the same buttons drawn again under it: counts", await said() == ["ease3"])
    # RWKV's count, there only once the answer is up
    line = "document.getElementById('kc-counts').textContent.replace(/\\s/g, '')"
    text = "<span class=new-count>12</span> + <span class=learn-count>3</span> + <span class=review-count>%s</span><span class=review-limit></span>"
    await pg.evaluate("m => { showQuestion(m, 60); showAnswer('<i>buttons</i>'); }",
                      f"<button id=ansbut>Show Answer<span class=stattxt>{text % '…'}</span></button>")
    was = await pg.evaluate(line)
    await pg.evaluate("t => kcCounts(t)", text % 147)
    check("RWKV's count comes into the line while the answer is up", [was, await pg.evaluate(line)] == ["12+3+…", "12+3+147"],
          (was, await pg.evaluate(line)))
    # the timer: from when the card is up
    await pg.evaluate("m => { setReviewerTransitionActive(true); showQuestion(m, 60); time = 5; updateTime(); }", "<button id=ansbut onclick='pycmd(\"ans\");'>Show Answer</button>")
    await pg.evaluate("setReviewerTransitionActive(false)")
    check("a question's timer starts when the card is up", await pg.evaluate("[time, maxTime, document.getElementById('time').textContent]") == [0, 60, "0:00"],
          await pg.evaluate("[time, maxTime, document.getElementById('time').textContent]"))

    card = await browser.new_page()
    wc = types.SimpleNamespace(head="", body="")
    onescript._page_content(wc, Reviewer.__new__(Reviewer))
    await card.set_content(f"<!doctype html><html><head>{CALLS}{wc.head}</head><body></body></html>")
    cmds = "() => { ['updateToolbar', 'repaintNeeded', 'qaPresented:question:1:2'].forEach(m => bridgeCommand(m)); return msgs.splice(0); }"
    await card.evaluate(onescript.side(True, "question:1:2"))
    check("the card's page says that a side is in, once, and keeps the two messages nobody needs",
          await card.evaluate(cmds) == ["kc-in:question:1:2", "qaPresented:question:1:2"] and await card.evaluate(cmds) == ["qaPresented:question:1:2"])
    await card.evaluate(onescript.side(False, ""))
    check("... and sends them where Python does something with them", await card.evaluate(cmds) == ["updateToolbar", "repaintNeeded", "qaPresented:question:1:2"])
    await browser.close()


from playwright.async_api import async_playwright  # noqa: E402


async def main():
    async with async_playwright() as p:
        await pages(p)


asyncio.run(main())
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
