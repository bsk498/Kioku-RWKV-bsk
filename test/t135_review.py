"""-135, the review: Edit Previous Card (editlast.py; the capsule's Edit, undotoast.py; its row in ⋯, moremenu.py), a swipe
to the right on the question that shows the answer while Swipe to Grade is on (gestures.py), and flags, Mark and the
other actions of a card for taps, swipes and the menu of a held card (cardhold.py, ui/menupalette.py).

The first part is a review as it runs: the fork's own Reviewer, its Edit window with Anki's editor and all their
operations on a real collection, in a deck that RWKV orders and in one it doesn't. Played are the pages, and what the
stock engine lacks: the queue that is made in RWKV's order and thrown away by a flag, a mark or an edit, and its refusal
of a grade for a card that isn't first in it ("not at top of queue"). What RWKV hears of an operation is the fork's own.
The last part is in the page, in WebKit (else Chromium): the capsule and the swipes.
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t135_review.py
"""

import asyncio
import json
import os
import re
import sys
import time
import traceback
import types
import unittest.mock as mock
import weakref

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pageparts  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={"keep_awake": False, "swipe_left": "none", "undo_toast": True})
import aqt.editcurrent  # noqa: E402
import aqt.editor  # noqa: E402
import aqt.editor_legacy  # noqa: E402
import aqt.main  # noqa: E402
import aqt.progress  # noqa: E402
import aqt.reviewer  # noqa: E402
import aqt.rwkv_scheduler as rwkv  # noqa: E402
import aqt.taskman  # noqa: E402
import aqt.utils  # noqa: E402
from anki.errors import InvalidInput  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.flags import FlagManager  # noqa: E402
from aqt.main import AnkiQt  # noqa: E402
from aqt.qt import QAbstractButton, QApplication, QMenu, QPoint, QRect, QTimer, QWidget  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402
from aqt.rwkv import constants  # noqa: E402

from kioku import custom as kit  # noqa: E402
from kioku.custom.core import guard  # noqa: E402
from kioku.custom.review import ahead  # noqa: E402

mw, col, app = env.mw, env.mw.col, ui39.app


def spin(done=None, ms=4000):
    """The app runs until done() (or for this long)."""
    until = time.monotonic() + ms / 1000
    while time.monotonic() < until and not (done and done()):
        app.processEvents()
        time.sleep(0.002)
    return done is None or bool(done())


# --- the review's rig -------------------------------------------------------------------------------------------------


class Web(QWidget):
    """A page: what it is told is kept, what asks it something is answered a moment later."""

    def __init__(self, *args, **kwargs):
        parent = next((a for a in (*args, *kwargs.values()) if isinstance(a, QWidget)), None)
        super().__init__(parent)
        self.sent, self._pendingActions = [], []

    def eval(self, js):
        self.sent.append(js)

    def evalWithCallback(self, js, cb):  # noqa: N802
        self.sent.append(js)
        if cb:
            QTimer.singleShot(0, lambda: cb(None))

    def take(self):
        sent, self.sent = self.sent, []
        return "\n".join(sent)

    def __getattr__(self, name):
        if name.startswith("__") or name in ("_kc_early", "_kc_waits"):
            raise AttributeError(name)
        return lambda *a, **k: None


aqt.editor.EditorWebView = aqt.editor_legacy.EditorWebView = aqt.editor.NewEditorWebView = Web
aqt.webview.sip = types.SimpleNamespace(isdeleted=lambda _w: False)
type(mw).weakref = lambda self: weakref.proxy(self)
mw.web, mw.bottomWeb, mw.toolbarWeb = Web(mw), Web(mw), Web(mw)
mw.taskman, mw.progress = aqt.taskman.TaskManager(mw), aqt.progress.ProgressManager(mw)
mw.flags = FlagManager(mw)
mw.toolbar = types.SimpleNamespace(update_sync_status=lambda: None, link_handlers={})
mw.form.actionUndo = mw.form.actionRedo = types.SimpleNamespace(setText=lambda _t: None, setEnabled=lambda _e: None)
mw._background_op_count, mw._legacy_reset_in_progress, mw.stateShortcuts = 0, False, []
mw.setStateShortcuts = lambda _s: None
mw.update_undo_actions = lambda: gui_hooks.undo_state_did_change(mw.undo_actions_info())
for name in (
    "on_operation_did_execute",
    "on_focus_did_change",
    "undo_actions_info",
    "fade_in_webview",
    "fade_out_webview",
    "onEditCurrent",
    "_open_new_or_legacy_dialog",
    "undo",
    "prepare_card_text_for_display",
    "_add_play_buttons",
):
    setattr(mw, name, types.MethodType(getattr(AnkiQt, name), mw))
mw.deckBrowser = object()
gui_hooks.operation_did_execute.append(mw.on_operation_did_execute)
moves, errors, said, broke = [], [], [], []
sys.excepthook = lambda kind, error, trace: (broke.append(repr(error)), traceback.print_exception(kind, error, trace))
mw.moveToState = lambda state, *_a: (moves.append(state), setattr(mw, "state", state))
aqt.operations.show_exception = lambda parent, exception: errors.append(str(exception))
aqt.reviewer.aqt.operations.show_exception = aqt.operations.show_exception
aqt.reviewer.tooltip = aqt.utils.tooltip = lambda text, *a, **k: said.append(text)
front = [mw]
aqt.main.current_window = lambda: front[0]


class Engine:
    """Kioku's engine, as far as its queue goes: made in RWKV's order when RWKV hands it one, else in its own for
    whoever asks, and thrown away by what changes a card, a note or the queues. Grades need the card first in it."""

    def __init__(self):
        self.queue, self.on, self.graded, self.sibling = None, True, [], None

    def due(self):
        """The cards still to come in RWKV's order: all first cards by note, then their siblings. In the engine's own it
        is the other way round. A card asked for as `sibling` comes first in both."""
        done = {c for c, _e in self.graded}
        due = [c for c in col.db.list("select id from cards where queue >= 0 order by ord, nid") if c not in done]
        if not self.on:
            due.reverse()
        return sorted(due, key=lambda c: c != self.sibling)

    def sort(self):
        """RWKV's scores are in."""
        self.queue = self.due()

    def asked(self, fetch_limit=1):
        from anki.scheduler.v3 import QueuedCards

        if self.queue is None:  # (RWKV hasn't sorted: the engine's order)
            self.queue = self.due()[::-1] if self.on else self.due()
        out = QueuedCards(new_count=len(self.queue))
        for cid in self.queue[:fetch_limit]:
            entry = out.cards.add()
            entry.card.CopyFrom(col.get_card(cid)._to_backend_card())
            entry.states.CopyFrom(col._backend.get_scheduling_states(cid))
        return out

    def behind(self, cid):
        self.queue = [cid, *(c for c in self.due() if c != cid)]

    def answer(self, plain, answer):
        if self.queue is not None and self.queue[:1] != [answer.card_id]:
            raise InvalidInput("not at top of queue", None, None, None)
        out = plain(answer)
        self.graded.append((answer.card_id, answer.rating + 1))
        self.queue = self.queue and self.queue[1:]
        return out


def in_stock(self, service, method, message, plain=type(col._backend)._run_command):
    """The fork's engine has functions of its own between Anki's: the same ones have other numbers in the stock one."""
    if service == 13:
        method = 3 if method == 6 else method - (4 if method < 28 else 5)
    return plain(self, service, method, message)


def scores(self, _message):
    """RWKV's scores for the queue go to the engine, or away: it makes the queue again when it is next asked."""
    engine.queue = None
    return b""


type(col._backend)._run_command = in_stock
type(col._backend).set_rwkv_review_queue_scores_raw = scores
type(col._backend).clear_rwkv_deck_count_scores = lambda self: None
ahead.READING_MS = 40
engine = Engine()
Sched = type(col.sched)
answer_card = Sched.answer_card
Sched.get_queued_cards = lambda self, *, fetch_limit=1, **_k: engine.asked(fetch_limit)
Sched.get_queued_cards_without_states = lambda self, *, fetch_limit=1, **_k: engine.asked(fetch_limit)
Sched.rebuild_queued_cards_preserving_current_card = lambda self, cid: engine.behind(cid)
Sched.answer_card = lambda self, answer: engine.answer(lambda a: answer_card(self, a), answer)


def dropped(changes, handler):
    if handler is not mw.reviewer if changes.study_queues else (changes.card or changes.note or changes.tag):
        engine.queue = None


gui_hooks.operation_did_execute.append(dropped)
nothing = lambda *_a, **_k: None  # noqa: E731
for name in (
    "configure_reviewer_backend_from_environment",
    "record_reviewer_answer",
    "refresh_answered_card_queue_score",
    "set_answer_rwkv_metadata",
    "update_reviewer_queue_intervening_reviews",
    "prepare_reviewer_queue_order",
    "request_rwkv_state_cache_recovery",
):
    setattr(rwkv, name, nothing)
rwkv.reviewer_queue_order_enabled = lambda _r: engine.on
rwkv.reviewer_queue_order_refresh_due = rwkv.reviewer_queue_order_refresh_before_next_card = lambda _r: False
rwkv.reviewer_queue_order_needs_intervening_review_refresh = rwkv.consume_reviewer_pruned_queue_scores = lambda _r: (
    False
)


def sorted_by_rwkv(rev, *args, on_finished=None, **kwargs):
    """RWKV scores the queue on another thread, and what waits for it goes on once it is in."""

    def done():
        engine.sort()
        setattr(rev, constants._RWKV_REVIEW_QUEUE_REFRESH_REQUIRED_ATTR, None)
        if on_finished:
            on_finished(True)

    QTimer.singleShot(20, done)


Reviewer._prepare_rwkv_queue_order_async = sorted_by_rwkv

note_type = col.models.by_name("Basic (and reversed card)")
did = col.decks.id("Test")
col.decks.set_current(did)
for i in range(30):
    new = col.new_note(note_type)
    new["Front"], new["Back"] = f"front {i}", f"back {i}"
    col.add_note(new, did)
mw.state = "review"
rev = mw.reviewer = Reviewer(mw)


def up():
    """The page's word that this side is on the screen."""
    if rev.state == "question":
        rev._on_question_rendered(rev._question_update_id, rev.card.id)
    elif rev.state == "answer":
        rev._on_answer_rendered(rev._answer_update_id, rev.card.id)


def drawn():
    """How often the card was drawn since this was asked last."""
    return len(re.findall(r"_show(?:Question|Answer)\(", mw.web.take()))


def next_up(before):
    ok = spin(
        lambda: rev.card is not None and rev.card.id != before and rev.state == "question" and not mw.progress.busy()
    )
    up()
    spin(ms=30)
    drawn()
    return ok


def turn():
    if rev.state == "question":
        rev._showAnswer()
        up()
    drawn()


def grade(ease=3):
    """The card on the screen is turned, read (ahead.py asks the queue for the next cards then) and graded: True once
    that has counted and the next one is there."""
    turn()
    spin(ms=ahead.READING_MS + 60)
    cid, errors[:] = rev.card.id, []
    rev._answerCard(ease)
    return next_up(cid) and not errors and engine.graded[-1] == (cid, ease)


def rest():
    """What was tapped has run, with RWKV's sort if it brought one."""
    spin(lambda: not mw.progress.busy() and rev.state != "transition")
    spin(ms=60)


def window():
    return aqt.dialogs.getInstance("EditCurrent")


def opened():
    spin(ms=20)
    front[0] = window() or mw
    return window()


def loaded(win):
    """The notes its page was given, since this was asked last."""
    return [int(n) for n in re.findall(r'(?:setNoteId\(|loadNote\(\{"nid": )(\d+)', win.editor.web.take())]


def types_in(win, text, ord=0):
    """Typing in a field of the Edit window, as its page tells it, and its save."""
    win.editor.onBridgeCmd(f"key:{ord}:{win.editor.note.id}:{text}")
    rest()


def back(win):
    """Back out of it, to the review."""
    win.close()
    spin(lambda: window() is None)
    front[0] = mw
    mw.on_focus_did_change(mw, win)
    rest()
    up()


def say(message):
    return pageparts.say(message, rev)


rev.show()
next_up(None)
check("rig: a grade counts, and the next card is RWKV's next", grade() and rev.card.id == engine.due()[0])

# --- Edit on the capsule ----------------------------------------------------------------------------------------------
for engine.on in (True, False):
    for side in ("question", "answer"):
        grade()
        last, shown = engine.graded[-1][0], rev.card
        if side == "answer":
            turn()
        nid = col.get_card(last).nid
        say("kc-undo:edit")
        win = opened()
        check(
            f"{'RWKV' if engine.on else 'Anki'} orders, the {side} is up: Edit opens Anki's Edit window with the"
            " answered card's note",
            nid != shown.nid
            and win
            and win.editor.note.id == nid
            and win.editor.card.id == last
            and win.windowTitle() == "Edit Previous Card",
            win and win.editor.note.id,
        )
        # (of two in a row the page shows the pictures and masks that come last, whichever note's they are)
        got = loaded(win)
        check("... its page is given that note alone, never the one on the screen", got == [nid], got)
        types_in(win, f"typed {engine.on} {side}")
        types_in(win, "more", 1)
        check("... what is typed is saved", col.get_note(nid).fields == [f"typed {engine.on} {side}", "more"])
        back(win)
        check(
            "... Back returns to the same card on the same side, which wasn't drawn again",
            (rev.card, rev.state) == (shown, side) and drawn() == 0 and window() is None,
            (rev.card.id, rev.state),
        )
        check("... the grade stayed", engine.graded[-1][0] == last and col.get_card(last).reps == 1)
        check(
            "... the next grade counts", grade(2) and engine.graded[-1] == (shown.id, 2), (errors, engine.graded[-2:])
        )
        check(
            "... and the card after it is the next one of that queue",
            rev.card.id == engine.due()[0],
            (rev.card.id, engine.due()),
        )
engine.on = True


def before_last():
    """A grade; then its card, and the one on the screen with its answer up."""
    grade()
    turn()
    return col.get_card(engine.graded[-1][0]), rev.card


# the edited note is also the note of the card on the screen
for side in ("question", "answer"):
    engine.sibling = next(c.id for c in rev.card.note().cards() if c.id != rev.card.id)
    engine.behind(rev.card.id)  # (it is next)
    grade()
    last, shown = col.get_card(engine.graded[-1][0]), rev.card
    if side == "answer":
        turn()
    check(f"a sibling is up, its {side}: same note", last.id != shown.id and last.nid == shown.nid)
    say("kc-undo:edit")
    win = opened()
    types_in(win, f"both cards {side}")
    drawn()
    win.close()
    spin(lambda: window() is None)
    front[0] = mw
    mw.on_focus_did_change(mw, win)
    rest()
    sent = mw.web.take()
    check(
        "... Back draws it again on its side, with the new text",
        (rev.card.id, rev.state) == (shown.id, side)
        and len(re.findall(rf"_show{side.title()}\(", sent)) == 1
        and f"both cards {side}" in sent,
        sent[:300],
    )
    up()
    check("... and its grade counts", grade(4) and engine.graded[-1] == (shown.id, 4), errors)
engine.sibling = None

# the note has gone meanwhile
from aqt.operations.note import remove_notes  # noqa: E402

last, shown = before_last()
col.remove_notes([last.nid])
said.clear()
say("kc-undo:edit")
check(
    "the note was deleted: a short message, no window",
    opened() is None and said == ["This card was deleted"] and not broke,
    (said, broke),
)
check("... and the grade of the card on the screen counts", grade() and engine.graded[-1][0] == shown.id, errors)
last, shown = before_last()
say("kc-undo:edit")
win = opened()
remove_notes(parent=win, note_ids=[last.nid]).run_in_background()
rest()
spin(lambda: window() is None, 1000)
check("deleted while it is open: the window closes", window() is None)
front[0] = mw
mw.on_focus_did_change(mw, win)
rest()
up()
check(
    "... the same card is up, and the next grade counts",
    rev.card.id == shown.id and grade() and engine.graded[-1][0] == shown.id,
    errors,
)

# a tag, and nothing at all
last, shown = before_last()
say("kc-undo:edit")
win = opened()
win.editor.note.tags = ["new_tag"]
win.editor._save_current_note()
rest()
back(win)
check(
    "a new tag: saved, the same side, nothing drawn, the grade counts",
    col.get_note(last.nid).tags == ["new_tag"]
    and rev.card.id == shown.id
    and rev.state == "answer"
    and drawn() == 0
    and grade(),
    errors,
)
last, shown = before_last()
say("kc-undo:edit")
back(opened())
check(
    "looked at and left: the same side, nothing drawn, the grade counts",
    rev.card.id == shown.id and rev.state == "answer" and drawn() == 0 and grade(),
    errors,
)

# the grade is tapped while the edit is still being saved
last, shown = before_last()
say("kc-undo:edit")
win = opened()
win.editor.onBridgeCmd(f"key:0:{last.nid}:saved late")
win.close()
front[0] = mw
rev._answerCard(3)
check(
    "a grade tapped while the edit is still being saved counts, and so does the edit",
    next_up(shown.id)
    and engine.graded[-1] == (shown.id, 3)
    and col.get_note(last.nid)["Front"] == "saved late"
    and window() is None,
    errors,
)
check("... and the next one", grade(), errors)

# the other Edit is as it was
grade()
mw.onEditCurrent()
win = opened()
check(
    "Edit Current still edits the card on the screen",
    win.editor.note.id == rev.card.nid and win.windowTitle() == "Edit Current",
    win.windowTitle(),
)
types_in(win, "edited on the screen")
win.close()
spin(lambda: window() is None)
drawn()
front[0] = mw
mw.on_focus_did_change(mw, win)
rest()
sent = mw.web.take()
check("... and that is drawn again", "edited on the screen" in sent, sent[:300])
up()
check("... its grade counts", grade(), errors)

# Anki's Edit window is there already; and its new editor (Preferences, off as Anki comes)
last, shown = before_last()
mw.onEditCurrent()
win = opened()
check("Edit Current is open: its page has the note on the screen", loaded(win) == [shown.nid])
say("kc-undo:edit")
got = loaded(win)
check(
    "... Edit Previous Card goes to the same window, and its page is given the answered card's note alone",
    opened() is win and win.editor.card.id == last.id and win.editor.note.id == last.nid and got == [last.nid],
    got,
)
types_in(win, "in the same window")
back(win)
check("... it is saved, and the grade counts", last.note()["Front"] == "in the same window" and grade(), errors)
last, shown = before_last()
with mock.patch.object(type(col), "experiment_enabled", lambda _self, _key: True):
    say("kc-undo:edit")
win = aqt.dialogs.getInstance("NewEditCurrent")
win.editor.onBridgeCmd("editorReady")
got = loaded(win)
check("the new editor: the answered card's note alone", win.editor.card.id == last.id and got == [last.nid], got)
rest()
win.close()
win.editor.onBridgeCmd("saved")
check("... Edit Current is itself again", mw.onEditCurrent() is None and loaded(opened()) == [shown.nid])
back(window())
check("... and the grade counts", grade(), errors)

# Browse's changes are still taken up
last, shown = before_last()
from aqt.editor import EditorMode  # noqa: E402

browse = types.SimpleNamespace(editorMode=EditorMode.BROWSER, card=last)
rev._refresh_needed = None
note = last.note()
note["Front"] = "from Browse"
check("a change from another window is the review's to take up", rev.op_executed(col.update_note(note), browse, False))
rev.refresh_if_needed()
rest()
up()
check("... and the grade counts", grade(), errors)

# --- Edit Previous Card in the review's ⋯ ---------------------------------------------------------------------------------
from kioku.custom.ui import menupalette, menus, symbols  # noqa: E402


def card_list():
    """The review's ⋯, with its Card › opened: its rows."""
    menu, got = QMenu(), []
    rev._addMenuItems(menu, rev._contextMenu())
    gui_hooks.reviewer_will_show_context_menu(rev, menu)
    row = next(a for a in menu.actions() if a.text() == "Card\t›")
    with mock.patch.object(menus, "in_place", lambda _parent, _menu, _title, items, **_k: got.extend(items)):
        row.trigger()
    return got


def texts(items):
    return [item and item[0] for item in items]


last, shown = before_last()
items = card_list()
names = texts(items)
check(
    "⋯ › Card has Edit Previous Card right under Previous Card Info, with a symbol",
    "Edit Previous Card" in names
    and names[names.index("Edit Previous Card") - 1] == "Previous Card Info"
    and symbols.for_row("Edit Previous Card"),
    names,
)
dict((i[0], i[1]) for i in items if i)["Edit Previous Card"]()
win = opened()
check("... it opens the answered card's note", win and win.editor.note.id == last.nid)
types_in(win, "from the menu")
back(win)
check(
    "... the same card and side after it, and the grade counts",
    rev.card.id == shown.id and rev.state == "answer" and drawn() == 0 and grade(),
    errors,
)
rev._answeredIds.clear()
check("nothing answered yet: no such row", "Edit Previous Card" not in texts(card_list()))
grade()
check("... after an answer it is there", "Edit Previous Card" in texts(card_list()))
rev._answeredIds[-1:] = [rev.card.id]
check("the card on the screen was the last one (undone): no such row", "Edit Previous Card" not in texts(card_list()))
rev._answeredIds[-1:] = [12345]
check("it was deleted: no such row", "Edit Previous Card" not in texts(card_list()) and not broke, broke)

# --- a held card: flags and Mark --------------------------------------------------------------------------------------


def held():
    """The rows the menu of a held card has now."""
    got = []
    with mock.patch.object(menus, "show", lambda _parent, items, _pos, **_k: got.extend(items)):
        say("kc-hold:menu")
    return got


turn()
rows = held()
flags = rows[0].choices
check(
    "holding the card: Anki's seven flags on top, by name, none marked",
    [c.name for c in flags] == [f.label for f in mw.flags.all()]
    and len(flags) == 7
    and not any(c.chosen for c in flags),
    flags,
)
check(
    "... each in Anki's own colour for it",
    len({c.colour for c in flags}) == 7 and flags[0].colour == mw.flags.get_flag(1).icon.current_color(False),
    [c.colour for c in flags],
)
check(
    "... then Mark, and the rows it had",
    texts(rows[1:])
    == ["Mark Note", None, "Edit Note", "Bury Card", "Suspend Card", None, "Card Info", "Select Text"],
    texts(rows[1:]),
)
shown = rev.card
flags[2].run()
rest()
check(
    "a tap on the third flags the card, on its side",
    col.get_card(shown.id).user_flag() == 3 and (rev.card.id, rev.state) == (shown.id, "answer"),
)
rows = held()
check(
    "... which the menu says", [c.chosen for c in rows[0].choices] == [False, False, True, False, False, False, False]
)
rows[0].choices[2].run()
rest()
check("... and a tap on that one takes it off", col.get_card(shown.id).user_flag() == 0)
rows[0].choices[0].run()
rest()
check(
    "a grade right after flagging counts, and the flag stays",
    grade() and engine.graded[-1][0] == shown.id and col.get_card(shown.id).user_flag() == 1,
    errors,
)
turn()
shown = rev.card
held()[1][1]()
rest()
check(
    "Mark marks the note, on its side",
    shown.note().has_tag("marked") and (rev.card.id, rev.state) == (shown.id, "answer"),
)
rows = held()
check("... and says Unmark then", rows[1][0] == "Unmark Note" and symbols.for_row("Unmark Note"), texts(rows[1:]))
rows[1][1]()
rest()
check("... which takes it off", not shown.note().has_tag("marked"))
held()[1][1]()
rest()
check("a grade right after marking counts", grade() and engine.graded[-1][0] == shown.id, errors)
rows, shown = held(), rev.card
grade()
rows[0].choices[0].run()
rows[1][1]()
rest()
check(
    "with another card on the screen since, the open menu does nothing to it",
    rev.card.user_flag() == 0 and not rev.card.note().has_tag("marked") and col.get_card(shown.id).user_flag() == 0,
)


# the menu itself
def menu_of(items, width, height, reading=False):
    """The menu as it opens on a screen of this size: its buttons side by side, and its rows."""
    with (
        mock.patch.object(menupalette.menuplace, "safe_rect", lambda *_a: QRect(0, 0, width, height)),
        mock.patch.object(menupalette.a11y, "reading", lambda: reading),
    ):
        menu = menus.show(mw, items, QPoint(20, 60)) or QApplication.activePopupWidget()
        spin(ms=30)
    return menu, [b for b in menu.findChildren(QAbstractButton) if b.isVisible()]


picked = []
choices = [
    menupalette.Choice(f.label, "flag", f.icon.current_color(False), f.index == 2, lambda i=f.index: picked.append(i))
    for f in mw.flags.all()
]
rows = [menupalette.Palette("Flag Card", choices), ("Mark Note", lambda: None), None, ("Card Info", lambda: None)]
for width, height, point, what in ((462, 893, 52, "Text Size 85 %"), (302, 584, 34, "Text Size 130 %")):
    menu, cells = menu_of(rows, width, height)
    below = menu.actionGeometry(menu.actions()[1]).height()
    check(
        f"{what}: seven in one row, on the screen, each no smaller than a row of the menu is high",
        len(cells) == 7
        and len({c.y() for c in cells}) == 1
        and menu.width() <= width + 2 * menupalette.SHADOW
        and min(c.height() for c in cells) >= below
        and min(c.width() for c in cells) >= min(point, below),
        (below, [(c.width(), c.height()) for c in cells]),
    )
    check(
        "... VoiceOver has their names, and which one is on",
        [c.accessibleName() for c in cells][:3] == ["Red", "Orange, selected", "Green"],
        [c.accessibleName() for c in cells],
    )
    cells[4].click()
    spin(lambda: picked, 1500)
    check("... a tap runs that one, and the menu has gone", picked == [5] and not menu.isVisible(), picked)
    picked.clear()
for reading, height, what in ((True, 893, "with VoiceOver on"), (False, 150, "on a screen too low for it")):
    menu, cells = menu_of(rows, 462, height, reading)
    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    check(
        f"{what}: one row that opens them as a list",
        not cells and labels[0].startswith("Flag Card"),
        (len(cells), labels),
    )
    menu.close()

# --- the new choices for taps and swipes ------------------------------------------------------------------------------
from kioku.custom.input import gestures  # noqa: E402
from kioku.custom.system import quietaudio  # noqa: E402

NEW = ("flag", "mark", "edit", "bury", "replay", "info")
check(
    "none of them is on by itself",
    not any(
        kit.config.DEFAULTS[k] in NEW
        for k in ("tap_question", "tap_left", "tap_center", "tap_right", "swipe_left", "swipe_right")
    ),
)
check("Suspend and Delete aren't offered", not any("spend" in v or "elete" in v for v in gestures.ACTIONS.values()))


def does(action, message="tap-left"):
    kit.config.save({"tap_left": action, "swipe_left": action})
    say("kc-gesture:" + message)
    rest()


turn()
shown = rev.card
for message in ("tap-left", "swipe-left"):
    does("flag", message)
    check(f"{message}: Red Flag flags the card", col.get_card(shown.id).user_flag() == 1 and rev.state == "answer")
    does("flag", message)
    check("... and takes it off", col.get_card(shown.id).user_flag() == 0)
does("flag")
check("... and a grade right after it counts", grade() and engine.graded[-1][0] == shown.id, errors)
turn()
shown = rev.card
does("mark")
check("Mark Note", shown.note().has_tag("marked") and rev.card.id == shown.id)
check("... and a grade right after it counts", grade() and engine.graded[-1][0] == shown.id, errors)
turn()
shown = rev.card
does("edit")
win = opened()
check("Edit Note opens the note on the screen", win and win.editor.note.id == shown.nid)
back(win)
replays, infos = [], []
rev.replayAudio = lambda: replays.append(rev.card.id)
rev.on_card_info = lambda: infos.append(rev.card.id)
with mock.patch.object(quietaudio, "off", lambda: False):
    does("replay")
does("info")
check("Replay Audio and Card Info are Anki's", replays == infos == [shown.id], (replays, infos))
said.clear()
with mock.patch.object(quietaudio, "off", lambda: True):
    does("replay")
check("... with Card Audio off it says so", replays == [shown.id] and said == ["Card Audio is off in Settings"], said)
shown = rev.card
does("bury")
next_up(shown.id)
check("Bury Card buries it, and the next one comes", col.get_card(shown.id).queue == -3 and rev.card.id != shown.id)
check("... whose grade counts", grade(), errors)
turn()
was, rev.state = rev.card.user_flag(), "transition"
for action in NEW:
    does(action)
rev.state = "answer"
check(
    "while the next card is on its way they do nothing",
    rev.card.user_flag() == was
    and window() is None
    and not rev.card.note().has_tag("marked")
    and len(replays) == len(infos) == 1
    and rev.card.queue >= 0,
)
del rev.replayAudio, rev.on_card_info

# --- a swipe to the right ---------------------------------------------------------------------------------------------


def swiped(message, side):
    """What this message from the card's page does with that side up."""
    grade()
    if side == "answer":
        turn()
    moves.clear()
    say("kc-gesture:" + message)
    out = moves[-1] if moves else "answer" if side == "question" and rev.state == "answer" else ""
    mw.state = "review"
    if rev.state == "answer":
        up()
    drawn()
    return out


def leaves(message="swipe-right"):
    """Whether it leaves a deck's page for the list, and whether that page listens at all."""
    moves.clear()
    pageparts.say("kc-gesture:" + message, pageparts.screen("Overview", mw=mw))
    out, mw.state = moves == ["deckBrowser"], "review"
    return out, "kc-gesture:swipe" in pageparts.part("Overview", gestures).body


SWIPES = {"swipes": True, "swipe_grade": True, "swipe_right": "", "swipe_left": "none"}
kit.config.save(SWIPES)
check(
    "nobody chose, Swipe to Grade on: a swipe to the right shows the answer",
    swiped("swipe-right", "question") == "answer",
)
check(
    "... from the left edge it goes back to the list, on both sides",
    swiped("swipe-edge", "question") == swiped("swipe-edge", "answer") == "deckBrowser",
)
kit.config.save({"edge_back": False})
check(
    "... not with Swipe From the Edge to Go Back off, which the card's page hears of at once",
    not gestures.config()["edge"]
    and "input.gestures.push_config" in [s.run for s in kit.settings.apply.wanted(["edge_back"])],
)
kit.config.save({"edge_back": True})
check("... on again: again", gestures.config()["edge"] is True)
check("... a deck's page keeps its swipe back", leaves() == (True, True), leaves())
check("... and to the left nothing", leaves("swipe-left")[0] is False)
kit.config.save({"swipe_grade": False})
check(
    "Swipe to Grade off: back to the list, as ever",
    swiped("swipe-right", "question") == swiped("swipe-right", "answer") == "deckBrowser" and leaves() == (True, True),
)
for grading in (True, False):
    kit.config.save({"swipe_grade": grading, "swipe_right": "decks"})
    check(
        f"Deck List chosen, Swipe to Grade {'on' if grading else 'off'}: that",
        swiped("swipe-right", "question") == "deckBrowser" and leaves()[0] and not gestures.config()["edge"],
    )
    kit.config.save({"swipe_right": "show"})
    check(
        "... Show Answer chosen: that, and a deck's page still goes back",
        swiped("swipe-right", "question") == "answer" and leaves() == (True, True),
    )
    kit.config.save({"swipe_right": "none"})
    check("... None chosen: nothing", swiped("swipe-right", "question") == "" and leaves() == (False, False), leaves())
kit.config.save({**SWIPES, "swipe_left": "show"})
check(
    "Swipe Left can show the answer too",
    swiped("swipe-left", "question") == "answer" and leaves("swipe-left")[0] is False,
)
kit.config.save(SWIPES)
check("nothing went wrong on the way", not broke, broke)
own = [n for n in guard._caught if any(m in n for m in ("editlast", "undotoast", "cardhold", "moremenu", "gestures"))]
check("... nor was anything of this caught and only logged", not own, own)

# --- Settings › Gestures ----------------------------------------------------------------------------------------------
kit.config.save(SWIPES)
front[0] = mw
prefs = env.preferences()
phone = prefs.kioku_phone
prefs.kioku_nav.open_title("Phone")
env.settle()


def page_of(title):
    phone.go(title)
    env.settle()
    from kioku.custom.ui import controls

    return {r.title: r for r in prefs.kioku_nav.tabs.currentWidget().findChildren(controls.PickerRow)}


def says(row):
    return row.options[row.value()]


rows = page_of("Gestures")
right, left = rows["Swipe Right"], rows["Swipe Left"]
check(
    "Settings: with nothing chosen and Swipe to Grade on, Swipe Right says Show Answer",
    says(right) == "Show Answer",
    says(right),
)
phone.changed("swipe_grade", False)
check("... with Swipe to Grade switched off it says Deck List, at once", says(right) == "Deck List", says(right))
phone.changed("swipe_grade", True)
check("... and nothing was stored for it", says(right) == "Show Answer" and kit.config.settings()["swipe_right"] == "")
WANT = [
    "Nothing",
    "Show Answer",
    "Again",
    "Hard",
    "Good",
    "Easy",
    "Undo",
    "Red Flag",
    "Mark Note",
    "Edit Note",
    "Bury Card",
    "Replay Audio",
    "Card Info",
    "Tools Menu",
    "Deck Overview",
    "Deck List",
]
check(
    "... both swipes have the same choices, Show Answer and the new ones among them",
    list(left.options.values()) == list(right.options.values()) and sorted(left.options.values()) == sorted(WANT),
    list(left.options.values()),
)
right._chosen("decks")
phone.changed("swipe_grade", False)
phone.changed("swipe_grade", True)
check(
    "... a choice stays, whatever Swipe to Grade is",
    says(right) == "Deck List"
    and kit.config.settings()["swipe_right"] == "decks"
    and gestures.swipe("right") == "decks",
    says(right),
)
kit.config.save(SWIPES)
rows = page_of("Taps on the Card")
check(
    "Taps: the answer's thirds have the new ones",
    all(
        {"Red Flag", "Mark Note", "Edit Note", "Bury Card", "Replay Audio", "Card Info"}
        <= set(rows[k].options.values())
        and "Show Answer" not in rows[k].options.values()
        for k in ("Left", "Center", "Right")
    ),
)
check(
    "... the question's tap is as it was",
    list(rows["Tap"].options.values()) == ["Show Answer", "Nothing", "Undo", "Tools Menu"],
    list(rows["Tap"].options.values()),
)
prefs.hide()

# "Grade by swiping?" answered: the card's page hears what Swipe Right does now
kit.config.save({"swipe_grade_asked": False})
turn()
asked = []
with mock.patch("aqt.utils.ask_user_dialog", lambda text, callback, **k: asked.append(callback)):
    say("kc-grade:good")
mw.web.take()
asked[0](1)
sent = mw.web.take()
check(
    "the first swipe's question answered with Not Now: the page knows that Swipe Right leaves again",
    re.search(r'kcGestures\(.*"right": ?"decks"', sent),
    sent,
)
kit.config.save({**SWIPES, "swipe_grade_asked": True})

# --- in the card's page -----------------------------------------------------------------------------------------------
from kioku.custom.review import cardhold, cardpage, swipegrade, undotoast  # noqa: E402

PAGE = """<!doctype html><html><head><meta name=viewport content="width=device-width, minimum-scale=1">
<style>body { margin: 0; font: 20px sans-serif; } #qa { height: 1200px; }</style>%s</head><body class=card>
<script>window.msgs = []; window.pycmd = m => msgs.push(m);
document.addEventListener("click", () => msgs.push("kc-a click on the card"));
const put = h => { document.getElementById("qa").innerHTML = h; };
function _showQuestion(h) { put(h); } function _showAnswer(h) { put(h); }</script><div id=qa></div>%s</body></html>"""
FINGER = """async ([points, ms, during]) => {
  const [x0, y0] = points[0], el = document.elementFromPoint(x0, y0) || document.body;
  const send = (k, [x, y]) => { const t = new Touch({identifier: 1, target: el, clientX: x, clientY: y});
    el.dispatchEvent(new TouchEvent(k, {bubbles: true, cancelable: true, touches: k === "touchend" ? [] : [t],
      changedTouches: [t]})); };
  send("touchstart", points[0]);
  if (during) { eval(during); }
  for (const p of points.slice(1)) { await new Promise(r => setTimeout(r, ms / points.length)); send("touchmove", p); }
  await new Promise(r => setTimeout(r, ms / points.length));
  send("touchend", points[points.length - 1]);
}"""
BOX = """(sel) => { const r = document.querySelector(sel).getBoundingClientRect();
  return [r.left, r.right, r.top, r.bottom]; }"""
RIGHT, EDGE = [[100, 300], [160, 300], [240, 300]], [[10, 300], [80, 300], [180, 300]]
LEFT = RIGHT[::-1]


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)

        async def opened_page(width=462, height=1002):
            ctx = await browser.new_context(viewport={"width": width, "height": height}, has_touch=True, is_mobile=True)
            content = pageparts.part(rev, cardpage, gestures, swipegrade, undotoast, cardhold)
            page = await ctx.new_page()
            page.on("pageerror", lambda e: check("page: no script errors", False, str(e)))
            await page.set_content(PAGE % (content.head, content.body))
            await page.evaluate("_showQuestion('<p>question</p>')")
            return page

        async def heard(page, start="kc-"):
            got = await page.evaluate("msgs.splice(0)")
            return [m for m in got if m.startswith(start) and not m.startswith("kc-undo-line")]

        async def swiped_on(page, points, ms=160, during=""):
            await page.evaluate("msgs.length = 0")
            await page.evaluate(FINGER, [points, ms, during])
            await page.wait_for_timeout(30)
            return await heard(page, "kc-gesture")

        # swipes to the right
        page = await opened_page()
        check(
            "page: a swipe to the right on the question asks for Show Answer",
            await swiped_on(page, RIGHT) == ["kc-gesture:swipe-right"]
            and gestures.config()["swipe"]["right"] == "show",
        )
        check("page: ... one from the left edge goes back", await swiped_on(page, EDGE) == ["kc-gesture:swipe-edge"])
        check(
            "page: ... one begun on the answer before the question came does nothing",
            await swiped_on(page, RIGHT, during="_showQuestion('<p>next</p>')") == [],
        )
        await page.evaluate("document.getElementById('qa').setAttribute('inert', '')")
        check("page: ... nor one while the card is still inert", await swiped_on(page, RIGHT) == [])
        await page.evaluate("document.getElementById('qa').removeAttribute('inert')")
        check(
            "page: ... nor a slow one, or one that goes down as much",
            await swiped_on(page, RIGHT, 800) == []
            and await swiped_on(page, [[100, 300], [160, 340], [240, 390]]) == [],
        )
        await page.evaluate("_showAnswer('<p>answer</p>')")
        got = await swiped_on(page, RIGHT)
        check("page: on the answer it is a grade and nothing else", got == [], got)
        check("page: ... from the left edge it goes back", await swiped_on(page, EDGE) == ["kc-gesture:swipe-edge"])

        # two swipes in a row, as Anki brings the answer: the card is inert until it is on the screen
        await page.evaluate("window.__kiokuZoom = 1")  # (Kioku's: the page's own scale, not one zoomed in)
        ANSWER = """([ms]) => { const qa = document.getElementById("qa"); qa.setAttribute("inert", "");
          _showAnswer("<p>answer</p>"); setTimeout(() => qa.removeAttribute("inert"), ms); }"""

        async def grades(before, points=RIGHT, slow=30, first=RIGHT):
            """What a swipe this many ms after the answer was asked for grades, the answer up after `slow` ms."""
            await page.wait_for_timeout(250)  # (the card has glided back after the last swipe)
            await page.evaluate("_showQuestion('<p>question</p>')")
            if first:
                await swiped_on(page, first)
            await page.evaluate("msgs.length = 0")
            await page.evaluate(ANSWER, [slow])
            await page.wait_for_timeout(before)
            await page.evaluate(FINGER, [points, 100, ""])
            return [m for m in await heard(page, "kc-grade") if m != "kc-grade:tick"]

        got = [await grades(at) for at in (0, 60, 150)] + [await grades(at, slow=400) for at in (300, 450, 550)]
        check("page: a second swipe right behind the one that showed the answer grades nothing", got == [[]] * 6, got)
        got = [await grades(550), await grades(1000, slow=400), await grades(550, LEFT)]
        check(
            "page: ... one made once the answer has been up for a moment does",
            got == [["kc-grade:good"], ["kc-grade:good"], ["kc-grade:again"]],
            got,
        )
        got = [await grades(0, slow=60, first=None), await grades(90, first=None)]
        check(
            "page: ... with Show Answer tapped only the one before it is up is too early",
            got == [[], ["kc-grade:good"]],
            got,
        )
        await grades(0)
        got = await grades(60, first=None)
        check(
            "page: ... and the next card, its answer tapped, is swiped as soon as it is up",
            got == ["kc-grade:good"],
            got,
        )
        kit.config.save({"swipe_right": "show"})
        await page.evaluate(f"kcGestures({json.dumps(gestures.config())}); _showQuestion('q')")
        check(
            "page: chosen by hand, it does the same from anywhere",
            await swiped_on(page, EDGE) == ["kc-gesture:swipe-right"],
        )
        kit.config.save({**SWIPES, "swipe_grade": False})
        await page.evaluate(f"kcGestures({json.dumps(gestures.config())}); kcGrade({{on: false}})")
        check(
            "page: Swipe to Grade off, nothing chosen: back, from both",
            gestures.config()["swipe"]["right"] == "decks"
            and await swiped_on(page, EDGE)
            and await swiped_on(page, RIGHT) == ["kc-gesture:swipe-right"],
        )
        kit.config.save(SWIPES)

        # the capsule
        def capsule(name="Good", ivl="4d", ms=60000, edit="Edit", undo="Undo"):
            return f"kcUndoToast({json.dumps(dict(name=name, ivl=ivl, color='#5ea446', edit=edit, undo=undo, ms=ms))})"

        for width, height, name, ivl, point, what in (
            (462, 1002, "Good", "4d", 52, "Text Size 85 %"),
            (302, 655, "Again", "1.2mo", 34, "Text Size 130 %"),
            (302, 655, "Wiederholen", "12.5mo", 34, "Text Size 130 %, a long name"),
        ):
            page = await opened_page(width, height)
            await page.evaluate(capsule(name, ivl))
            await page.wait_for_timeout(250)
            box, edit, undo = [
                await page.evaluate(BOX, s) for s in ("#kc-undo", "#kc-undo .kc-edit", "#kc-undo .kc-undo")
            ]
            check(
                f"{what}: name, interval, Edit and Undo on the screen",
                box[0] >= 8
                and box[1] <= width - 8
                and box[0] < edit[0] < edit[1] <= undo[0] < undo[1] <= box[1]
                and box[3] - box[2] == 34,
                (box, edit, undo),
            )
            tall = await page.evaluate(
                """([half]) => ["edit", "undo"].map(n => { const b = document.querySelector("#kc-undo .kc-" + n),
              r = b.getBoundingClientRect(), x = (r.left + r.right) / 2, y = (r.top + r.bottom) / 2;
              return [y - half + .5, y + half - .5].every(at => document.elementFromPoint(x, at) === b); })""",
                [point / 2],
            )
            check("... each 44 points high for the finger", tall == [True, True], tall)
            for button, message in (("edit", "kc-undo:edit"), ("undo", "kc-undo")):
                await heard(page)
                r = await page.evaluate(BOX, f"#kc-undo .kc-{button}")
                await page.touchscreen.tap((r[0] + r[1]) / 2, (r[2] + r[3]) / 2)
                await page.wait_for_timeout(60)
                up_now = await page.evaluate("document.getElementById('kc-undo').classList.contains('kc-on')")
                got = await heard(page)
                check(
                    f"... {button.title()} says so and puts it away; the card hears nothing",
                    got == [message] and not up_now,
                    got,
                )
                await page.evaluate(capsule(name, ivl))
                await page.wait_for_timeout(250)
            r = await page.evaluate(BOX, "#kc-undo .kc-ivl")
            await page.touchscreen.tap((r[0] + r[1]) / 2, (r[2] + r[3]) / 2)
            await page.wait_for_timeout(60)
            check("... a tap beside them isn't one on the card", await heard(page) == [])
            spoken = await page.evaluate("document.querySelector('#kc-undo .kc-edit').getAttribute('aria-label')")
            check("... VoiceOver says which card", spoken == "Edit Previous Card", spoken)
        # how long it stays
        page = await opened_page()
        shows = "document.getElementById('kc-undo').classList.contains('kc-on')"

        async def stays(points, ms=500, after=0):
            """Still there 700 ms after it came for 400, with this touch 100 ms after it came?"""
            await page.evaluate(capsule(ms=400))
            await page.wait_for_timeout(100)
            await page.evaluate(FINGER, [points, ms, ""])
            await page.wait_for_timeout(after)
            return await page.evaluate(shows)

        r = await page.evaluate(capsule()) or await page.evaluate(BOX, "#kc-undo .kc-ivl")
        on_it = [[(r[0] + r[1]) / 2, (r[2] + r[3]) / 2]] * 2
        check(
            "a finger on it: it stays as long, and goes its time after",
            await stays(on_it) is True and await stays(on_it, after=700) is False,
        )
        check("... one on the card doesn't keep it", await stays([[200, 400]] * 2) is False)
        await browser.close()


asyncio.run(pages())
check("nothing went wrong on the way", not broke, broke)
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
