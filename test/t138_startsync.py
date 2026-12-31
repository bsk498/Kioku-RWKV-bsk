"""-138, the sync nobody tapped: at the start (system/startsync.py) and when Kioku is back (system/autosync.py) it is
asked first whether there is anything to sync (system/syncask.py). Anki's real main window and engine (main135.py)
against Anki's own sync server behind a slow relay (sync138.py), with a second device on the same account:

- the start with nothing new: no window, one request, the collection free while AnkiWeb thinks, what Anki and RWKV do
  after the start's sync once and in its order, the media sync as Anki's settings say, Sync's dot;
- something here, something there, a full sync, a login that ran out, an error of AnkiWeb's: Anki's own sync, once;
- no connection, one that stands still, a slow answer: no window, asked again, made up for at the next return;
- another deck tapped before the answer: no window with nothing new, and what changed here is never lost;
- a review opened, Sync tapped or the profile closed before the answer; the last deck's cards; All Changes off;
- a second profile in the same run, and back while Anki's engine still answers from memory: AnkiWeb is asked;
- back after a while: the same, without a warning, and again a little later when there was no answer;
- no answer at first and something changed here meanwhile: the sync comes as soon as AnkiWeb answers, without a window
  or a warning before that, and over a review only if nothing is answered in it;
- a sync over a review waits until RWKV has sorted for it, and ends at the deck list if its deck is gone;
- a message of AnkiWeb's that the quiet sync got is shown when back;
- a progress window that begins under the opening screen outlives it; the opening screen goes when its pages have drawn,
  and at once for the profile chooser.

RWKV isn't there: its step after the sync is counted. Needs KIOKU_APP and KIOKU_REAL.

    python3 t138_startsync.py
"""

import os
import shutil
import sys
import tempfile
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:1200], flush=True)
    if not ok:
        FAILS.append(name)


sys._kc_autosync_test = True
os.environ["QT_QPA_PLATFORM"] = "offscreen"
import main135  # noqa: E402
import ui39  # noqa: E402
from sync138 import Server  # noqa: E402

import aqt  # noqa: E402
import aqt.sync  # noqa: E402
from anki._backend import RustBackend  # noqa: E402
from anki.collection import Collection  # noqa: E402
from anki.dbproxy import DBProxy  # noqa: E402
from anki.errors import NetworkError  # noqa: E402
from aqt import gui_hooks, rwkv_scheduler  # noqa: E402
from aqt.operations.deck import set_current_deck  # noqa: E402
from aqt.progress import ProgressManager  # noqa: E402
from aqt.qt import QApplication, QDialog, QMainWindow, Qt, QTimer  # noqa: E402
from PyQt6 import sip  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.system import autosync, lastdeck, opening, openingscreen, startsync, syncask  # noqa: E402

aqt.utils.current_window.__code__ = ui39._load_kioku("patches")._current_window.__code__  # (as on the phone)

server = Server()
mw = main135.start({"heat_list": False})
wait, pm = main135.wait, mw.pm
told = []  # what the user would see, and what Anki does, in order


def tell(what):
    return lambda *_a, **_k: told.append(what)


# --- what is watched --------------------------------------------------------------------------------------------------
show_window = ProgressManager._showWin
ProgressManager._showWin = lambda self: (told.append("window"), show_window(self))[1]
start_progress = ProgressManager.start


def start(self, *args, **kwargs):
    if kwargs.get("label"):
        told.append(f"progress {kwargs['label']}")
    return start_progress(self, *args, **kwargs)


ProgressManager.start = start
aqt.sync.show_warning = lambda text, **_k: told.append("warning: " + str(text).split("\n")[0])
aqt.sync.showText = lambda text, **_k: told.append("message")
aqt.sync.tooltip = tell("tooltip")
aqt.sync.full_sync = lambda _mw, _out, on_done: (told.append("full sync"), on_done(False))
unhurried = []  # each time RWKV's step comes: may its window wait Anki's 0.6 s?
rwkv_scheduler.finish_rwkv_state_cache_startup = lambda _mw: (told.append("rwkv"), unhurried.append(opening._unhurried))
rwkv_scheduler.refresh_rwkv_state_after_sync = lambda _mw, done=None: (told.append("rwkv refresh"), done and done())
mw.maybe_check_for_addon_updates = tell("updates")
sync, hows = mw._sync_collection_and_media, []
mw._sync_collection_and_media = lambda after, **how: (hows.append(how), sync(after, **how))[1]
refreshed = mw._refresh_after_sync
mw._refresh_after_sync = lambda: (told.append("refresh"), refreshed())
mw.toolbar.set_sync_status = lambda status: told.append(f"dot {int(status.required)}")
CHECKING = f"progress {aqt.sync.tr.sync_checking()}"
SEEN = (CHECKING, "window", "tooltip", "refresh")


def quiet():
    """Nothing the user would see of a sync."""
    return not any(t in SEEN or t.startswith("warning") for t in told)


def media():
    return "begin" in server.asked


def cards():
    return [p for p in server.asked if p == "meta"]


# --- two devices, one account -----------------------------------------------------------------------------------------
path = pm.collectionPath()
elsewhere = os.path.join(tempfile.mkdtemp(prefix="kc-other-"), "c.anki2")


def close():
    if mw.col is None:
        return
    auto, pm.profile["autoSync"] = pm.profile.get("autoSync"), False
    closed = []
    mw.unloadProfile(lambda: closed.append(1))
    if not wait(10, lambda: closed):
        raise RuntimeError("the profile didn't close")
    pm.profile["autoSync"] = auto


def add(col, text):
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"], note["Back"] = text, text
    col.add_note(note, 1)


def full(col, upload):
    """(The stock engine opens the collection again by itself; the fork's asks for a handle of its own.)"""
    col.close_for_full_sync()
    col.full_upload_or_download(auth=auth, server_usn=None, upload=upload)
    col.db = DBProxy(col._backend, on_rollback=lambda: None)


def other(work, *, upload=False):
    """The other device does something and syncs."""
    server_delay, server.delay = server.delay, 0
    col = Collection(elsewhere, RustBackend())
    if col.sync_collection(auth, False).required:
        full(col, upload=False)
    work(col)
    if upload:
        full(col, upload=True)
    else:
        col.sync_collection(auth, False)
    col.close()
    server.delay = server_delay


close()
col = Collection(path, RustBackend())
add(col, "one")
auth = col.sync_login("a", "b", server.url)
col.sync_collection(auth, False)
full(col, upload=True)
col.close()
KEY = auth.hkey


def login():
    pm.set_sync_key(KEY)
    pm.set_sync_username("a")
    pm.set_custom_sync_url(server.url)
    pm.profile.update(autoSync=True, syncMedia=True, networkTimeout=3)


login()
real_timeout = type(pm).network_timeout
type(pm).network_timeout = lambda self: 3


def fresh(**settings):
    """The app starts anew: an engine that remembers nothing."""
    kit.config.save({"auto_sync": True, "resume_deck": "off", **settings})
    lastdeck._first = startsync._first = True
    mw.backend = RustBackend()
    autosync._state = autosync.State()
    server.asked.clear()
    told.clear()


def begin(until=lambda: "rwkv" in told and main135.idle(mw), seconds=12, **settings):
    fresh(**settings)
    mw.loadProfile()
    done = wait(seconds, until)
    wait(0.3)
    return done


# --- the start: nothing new -------------------------------------------------------------------------------------------
server.delay = 0.8
fresh()
mw.loadProfile()
check(
    "the start asks, and RWKV waits for the answer",
    wait(0.5, lambda: cards()) and "rwkv" not in told,
    (server.asked, told),
)
t0 = time.monotonic()
mw.col.db.scalar("select count() from cards")
check("... the collection is free meanwhile", time.monotonic() - t0 < 0.2, time.monotonic() - t0)
wait(6, lambda: "updates" in told)
wait(0.4)
check("nothing new: no window, no message, no redraw", not any(t in told for t in SEEN), told)
check(
    "... what comes after the start's sync, once and in Anki's order",
    [t for t in told if t in ("rwkv", "updates")] == ["rwkv", "updates"],
    told,
)
check("... RWKV's window only if it takes a while", unhurried == [True], unhurried)
check("... Sync's dot says so", "dot 0" in told, told)
check("... with one request for the cards", len(cards()) == 1, server.asked)
check("... and the media sync goes its way", wait(4, media), server.asked)
wait(4, lambda: not mw.media_syncer.is_syncing())
close()
server.delay = 0
pm.profile["syncMedia"] = False
begin()
wait(0.7)
check("media sync off in Anki: none", not media() and "rwkv" in told, server.asked)
pm.profile["syncMedia"] = True
close()

# --- ... and something ------------------------------------------------------------------------------------------------
server.delay = 0.3
other(lambda c: add(c, "from elsewhere"))
begin()
check(
    "a card from elsewhere: Anki's own sync, once",
    told.count(CHECKING) == 1 and mw.col.card_count() == 2,
    (told, mw.col.card_count()),
)
order = [t for t in told if t in (CHECKING, "rwkv", "refresh", "updates")]
check(
    "... then RWKV, the screens, the updates",
    order == [CHECKING, "rwkv", "refresh", "updates"] and hows[-1] == {"refresh_rwkv_state": False},
    (told, hows),
)
close()
col = Collection(path, RustBackend())
add(col, "from here")
col.close()
begin()
check(
    "a card added here: Anki's own sync at once, nothing asked before",
    told.count(CHECKING) == 1 and len(cards()) == 1 and told.count("rwkv") == 1,
    (told, server.asked),
)
check("... and it is sent", not autosync.local_changes(mw.col))
close()


def new_kind(c):
    kind = c.models.by_name("Basic")
    c.models.add_field(kind, c.models.new_field("Extra"))
    c.models.update_dict(kind)


other(new_kind, upload=True)
begin()
check("a full sync: Anki asks about it", told.count("full sync") == 1 and told.count("rwkv") == 1, told)
close()
col = Collection(path, RustBackend())
col.sync_collection(auth, False)
full(col, upload=False)
col.close()

# --- ... and no answer ------------------------------------------------------------------------------------------------
server.delay = 0
server.how = "500"
begin()
check(
    "the start, an error of AnkiWeb's: Anki's own sync and its warning, once",
    told.count(CHECKING) == 1
    and [t for t in told if t.startswith("warning")]
    and all(t.startswith("warning: AnkiWeb encountered") for t in told if t.startswith("warning"))
    and told.count("rwkv") == 1,
    told,
)
close()
real_again, autosync.AGAIN_MS = autosync.AGAIN_MS, 400
real_tries, autosync.BUSY_TRIES = autosync.BUSY_TRIES, 2  # (3 seconds)
server.how = "drop"
begin()
check(
    "no connection: no window and no warning, and what follows the start's sync at once",
    quiet() and [t for t in told if t in ("rwkv", "updates")] == ["rwkv", "updates"],
    told,
)
asked = len(cards())
check("... asked again", wait(3, lambda: len(cards()) > asked), server.asked)
server.how = "pass"
check("... until there is one, still without a word", wait(3, lambda: "dot 0" in told) and quiet(), told)
check("... RWKV once, and nothing left to make up for", told.count("rwkv") == 1 and not autosync._state.attention, told)
wait(4, lambda: main135.idle(mw) and not mw.media_syncer.is_syncing())
close()
server.how = "silent"
startsync.PATIENCE_S = 1
t0 = time.monotonic()
begin()
took = time.monotonic() - t0
check("a connection that stands still: the start goes on after the patience", "rwkv" in told and 1 < took < 3, took)
wait(9, lambda: autosync._state.attention)
check(
    "... no window over what is in use and no warning, then or later; made up for at the next return",
    quiet() and told.count("rwkv") == 1 and autosync._state.attention,
    (told, vars(autosync._state)),
)
server.how = "pass"
close()
server.delay = 2
begin()
check("an answer after the patience, nothing new: RWKV before it", quiet() and "dot 0" not in told, told)
wait(6, lambda: "dot 0" in told)
check("... and only Sync's dot after it", "dot 0" in told and quiet() and told.count("rwkv") == 1, told)
wait(4, lambda: not mw.media_syncer.is_syncing())
close()
other(lambda c: add(c, "over a slow connection"))
begin()
count = mw.col.card_count()
wait(6, lambda: CHECKING in told)
server.delay = 0
wait(12, lambda: "refresh" in told)
check(
    "... something new: Anki's own sync then, once",
    told.count(CHECKING) == 1 and told.count("rwkv") == 1 and mw.col.card_count() == count + 1,
    (told, count),
)
wait(4, lambda: main135.idle(mw))
close()
startsync.PATIENCE_S, server.delay = 10, 0
autosync.AGAIN_MS, autosync.BUSY_TRIES = real_again, real_tries
real_online, autosync.online = autosync.online, lambda: False
col = Collection(path, RustBackend())
add(col, "on a plane")
col.close()
begin()
check(
    "iOS says there is no connection, and something waits to be sent: no window and no warning either",
    quiet() and told.count("rwkv") == 1 and autosync.local_changes(mw.col),
    told,
)
autosync.online = real_online
close()
begin()
check("... sent at the next start", told.count(CHECKING) == 1 and not autosync.local_changes(mw.col), told)
close()
server.how = "403"
begin()
check(
    "a login that ran out: Anki says so and forgets it",
    told.count(CHECKING) == 1
    and any(t.startswith("warning") for t in told)
    and not pm.sync_auth()
    and told.count("rwkv") == 1,
    told,
)
server.how = "pass"
close()
login()

# --- two decks --------------------------------------------------------------------------------------------------------
DECKS = {}


def two_decks(c):
    for name in ("Spanish", "Rivers"):
        DECKS[name] = c.decks.id(name)
        for i in range(4):
            note = c.new_note(c.models.by_name("Basic"))
            note["Front"], note["Back"] = f"{name} {i}", str(i)
            c.add_note(note, DECKS[name])
    options = c.decks.config_dict_for_deck_id(DECKS["Spanish"])
    options["new"]["perDay"] = 999
    c.decks.update_config(options)
    c.decks.select(DECKS["Spanish"])


def settled():
    """Closed, and nothing left to send or to fetch."""
    close()
    send()


def send(work=lambda _col: None):
    """This device's collection syncs, by itself and at once."""
    server_delay, server.delay = server.delay, 0
    col = Collection(path, RustBackend())
    work(col)
    col.sync_collection(auth, False)
    col.close()
    server.delay = server_delay


def tap(name):
    """A deck in the list."""
    op = set_current_deck(parent=mw, deck_id=DECKS[name]).success(lambda _out: mw.onOverview())
    op.run_in_background(initiator=mw.deckBrowser)


def there(front):
    """The other device finds a note with it."""
    found = []
    other(lambda c: found.extend(c.find_notes(f'"Front:{front}"')))
    return len(found) == 1


other(two_decks)
settled()

# --- a deck tapped before the answer ----------------------------------------------------------------------------------
mw.toolbar.update_sync_status = lambda: aqt.sync.get_sync_status(mw, mw.toolbar.set_sync_status)  # (as Anki's)
mw.toolbar.redraw = lambda: mw.toolbar.update_sync_status()  # (the deck list asks as it opens: that answer comes late)
server.delay = 0.6
fresh()
mw.loadProfile()
wait(0.3)
tap("Rivers")
wait(4, lambda: "updates" in told)
wait(1.5)
check(
    "another deck tapped before the answer, nothing new: its page, and no window over it",
    quiet() and mw.state == "overview" and told.count("rwkv") == 1,
    (told, mw.state),
)
dots = lambda: [t for t in told if t.startswith("dot")]  # noqa: E731
check("(Anki's own look, from before the tap, says that there is nothing)", "dot 0" in told, told)
wait(4, lambda: dots()[-1] == "dot 1")
check(
    "... Sync's dot says in the end that the tap left something to send",
    autosync.local_changes(mw.col) and dots()[-1] == "dot 1",
    told,
)
mw.toolbar.update_sync_status = mw.toolbar.redraw = lambda: None
settled()

# --- ... and what was changed here is never lost ----------------------------------------------------------------------
State = Qt.ApplicationState
real_hold, autosync._hold = autosync._hold, lambda _on: None
server.delay = 0.5


def changed(front):
    """A start with nothing new, and a card added before AnkiWeb has said so."""
    fresh()
    mw.loadProfile()
    wait(0.2)
    add(mw.col, front)
    wait(4, lambda: "updates" in told)
    wait(1.2)
    return quiet() and autosync.local_changes(mw.col)


def leave():
    autosync._app_state(State.ApplicationInactive)
    autosync._app_state(State.ApplicationSuspended)


check("a card added before the answer: no window either", changed("one for the road"), told)
real_leave, autosync.LEAVE_MS = autosync.LEAVE_MS, 50
leave()
wait(8, lambda: not autosync.local_changes(mw.col))
check("... it goes when Kioku is left, quietly", quiet() and there("one for the road"), told)
autosync._app_state(State.ApplicationActive)
settled()  # (the other device's own sync is news for this one)
check("(another)", changed("one for the end"), told)
done = []
mw.unloadProfile(lambda: done.append(1))
wait(10, lambda: done)
check("... it goes as the profile closes", there("one for the end"), told)
settled()
autosync.LEAVE_MS = 60_000
check("(another)", changed("one for the night"), told)
leave()
wait(0.3)
ended = tempfile.mkdtemp(prefix="kc-ended-")
for name in os.listdir(os.path.dirname(path)):
    if name.startswith("collection.anki2"):
        shutil.copy(os.path.join(os.path.dirname(path), name), ended)
close()
for name in os.listdir(ended):  # (iOS has ended Kioku before the quiet sync: this is what is on the disk)
    shutil.copy(os.path.join(ended, name), os.path.dirname(path))
shutil.rmtree(ended, ignore_errors=True)
begin()
wait(4, lambda: "refresh" in told)
check(
    "... it goes at the next start if iOS ended Kioku first",
    told.count(CHECKING) == 1 and there("one for the night"),
    told,
)
autosync._hold, autosync.LEAVE_MS = real_hold, real_leave
settled()

# --- used before the answer -------------------------------------------------------------------------------------------
cid = lambda: mw.col.find_cards("")[0]  # noqa: E731


def review(on):
    mw.moveToState("overview")
    if on:
        mw.moveToState("review")


def drawn():
    """The card's page, which says when it has drawn a side."""
    rev = mw.reviewer
    if mw.state != "review" or rev.card is None:
        return
    if rev.state == "question" and not rev._question_rendered:
        rev._on_question_rendered(rev._question_update_id, rev.card.id)
    elif rev.state == "answer" and not rev._answer_rendered:
        rev._on_answer_rendered(rev._answer_update_id, rev.card.id)


page = QTimer()
page.timeout.connect(drawn)
page.start(20)


def grade():
    """The card that is up, answered: how many answers that made."""
    before = mw.col.db.scalar("select count() from revlog")
    wait(0.1)
    mw.reviewer._showAnswer()
    wait(0.1)
    mw.reviewer._answerCard(4)
    wait(0.3)
    return mw.col.db.scalar("select count() from revlog") - before


def shown():
    """The card on the screen, if it is one to answer."""
    rev = mw.reviewer
    up = mw.state == "review" and rev.card and rev.state == "question" and rev._question_rendered
    return rev.card.id if up and not rev._answer_actions_are_blocked() else None


for auto in (True, False):
    server.delay = 0
    other(lambda c: add(c, f"while a review waits {auto}"))
    server.delay = 0.8
    fresh(auto_sync=auto)
    mw.loadProfile()
    wait(0.3)
    count = mw.col.card_count()
    review(True)
    name = "a review before the answer" + ("" if auto else " (Sync When You Leave and Come Back off)")
    check(f"{name}: RWKV loads at once", told.count("rwkv") == 1 and mw.state == "review", (told, mw.state))
    check("(one card of it answered)", grade() == 1)
    wait(3)
    check("... and the sync stays out of it", CHECKING not in told and mw.col.card_count() == count, told)
    review(False)
    wait(8, lambda: "refresh" in told)
    # (the stock engine doesn't say that cards came: Anki is told to bring RWKV up to date with them, as with Sync)
    check(
        "... it comes when the review is over, once; RWKV follows what it brings",
        told.count(CHECKING) == 1 and mw.col.card_count() == count + 1 and told.count("rwkv") == 1 and hows[-1] == {},
        (told, hows),
    )
    wait(2, lambda: main135.idle(mw))
    close()

server.delay = 0.6
fresh()
mw.loadProfile()
wait(0.2)
review(True)
wait(3, lambda: "dot 0" in told)
review(False)
wait(1.5)
check("... with nothing new, no sync at all after it", CHECKING not in told and told.count("rwkv") == 1, told)
close()


# --- a review opened before the answer, and nothing answered in it yet ------------------------------------------------
def study(cards, then="Spanish"):
    """The other device answers that many of them."""

    def work(c):
        c.decks.select(DECKS["Spanish"])
        for _ in range(cards):
            c.sched.answerCard(c.sched.getCard(), 4)
        c.decks.select(DECKS[then])

    other(work)


latest = [0]  # the cards of ready() are newer


def reviews():
    """How often a card of ready() has been answered, the most."""
    each = "select count() n from revlog where cid > ? group by cid"
    return mw.col.db.scalar(f"select max(n) from ({each})", latest[0]) or 0


def left_to_do():
    return sum(mw.col.sched.counts())


def ready(cards):
    """Kioku as it was closed, with that many cards to study in Spanish."""

    def work(c):
        c.decks.select(DECKS["Spanish"])
        while sum(c.sched.counts()) > 0:
            c.sched.answerCard(c.sched.getCard(), 4)
        latest[0] = c.db.scalar("select max(id) from cards")
        for i in range(cards):
            note = c.new_note(c.models.by_name("Basic"))
            note["Front"], note["Back"] = f"word {time.time_ns()}", str(i)
            c.add_note(note, DECKS["Spanish"])

    settled()
    send(work)


for quick in (False, True):
    ready(4)
    study(3, then="Rivers")
    server.delay = 0.6
    fresh()
    mw.loadProfile()
    wait(0.2)
    review(True)
    wait(0.1)
    old = shown()
    name = "a review just opened, AnkiWeb has something" + (", quickly" if quick else "")
    check(f"{name}: (a card is up, of the four)", old is not None and left_to_do() == 4, (old, mw.state))
    pressed = [0]

    def press(pressed=pressed):
        """Show Answer and Easy, while Anki syncs."""
        if CHECKING in told and "refresh" not in told:
            pressed[0] += 1
            mw.reviewer._showAnswer()
            mw.reviewer._answerCard(4)
        return "refresh" in told

    mw.col._rwkv_sync_changes_pending = True  # (the stock engine doesn't say that reviews came)
    if quick:  # (its window is still up as Anki would draw the next card, and nothing gives the main one the focus)
        wait(3, lambda: autosync._state.known)
        server.delay = 0.02
    wait(8, press)
    wait(1.2)
    check(
        f"{name}: synced at once, and RWKV follows",
        [t for t in told if t in ("rwkv", CHECKING, "rwkv refresh", "refresh")]
        == ["rwkv", CHECKING, "rwkv refresh", "refresh"],
        told,
    )
    check(
        "... the card that is left is on the screen, and its deck is still this one",
        shown() is not None
        and shown() != old
        and left_to_do() == 1
        and mw.col.decks.selected() == DECKS["Spanish"]
        and mw.reviewer.card.current_deck_id() == DECKS["Spanish"],
        (shown(), old, mw.state, mw.reviewer.state, left_to_do(), mw.col.decks.selected()),
    )
    check("... what was pressed meanwhile answered nothing", pressed[0] and reviews() == 1, (pressed, reviews()))
    check("... and it can be answered", grade() == 1 and reviews() == 1 and mw.state == "overview", mw.state)
ready(3)
study(3)
server.delay = 0.6
fresh()
mw.loadProfile()
wait(0.3)
review(True)
wait(0.1)
check("(three cards)", left_to_do() == 3 and shown())
wait(8, lambda: "refresh" in told)
wait(1.2)
check(
    "... none is left: the deck's page",
    mw.state == "overview" and left_to_do() == 0 and told.count(CHECKING) == 1 and reviews() == 1,
    (mw.state, told),
)


def back_up(name):
    """Whatever came of that sync, the card is there again."""
    wait(8, lambda: "refresh" in told)
    wait(0.6)
    check(
        f"... {name}: the card is up again, and can be answered",
        told.count(CHECKING) == 1 and shown() and grade() == 1,
        (told, mw.state, mw.reviewer.state),
    )


ready(3)
study(1)
server.delay = 0.6
fresh()
mw.loadProfile()
wait(0.3)
review(True)
wait(5, lambda: autosync._state.known)
server.how = "drop"
back_up("the connection is lost as it begins")
server.how = "pass"
ready(3)


def more_fields(c):
    kind = c.models.by_name("Basic")
    c.models.add_field(kind, c.models.new_field("More"))
    c.models.update_dict(kind)


other(more_fields, upload=True)
fresh()
mw.loadProfile()
wait(0.3)
review(True)
back_up("a full sync, which is asked about and cancelled")
check("(asked)", told.count("full sync") == 1, told)
close()
col = Collection(path, RustBackend())
col.sync_collection(auth, False)
full(col, upload=False)
col.close()
ready(2)
server.how = "403"
fresh()
mw.loadProfile()
wait(0.3)
review(True)
wait(3)
check(
    "a login that ran out isn't said over a review", CHECKING not in told and shown() and autosync._state.waiting, told
)
review(False)
wait(5, lambda: "refresh" in told)
check("... but after it", told.count(CHECKING) == 1 and any(t.startswith("warning") for t in told), told)
server.how = "pass"
wait(1, lambda: main135.idle(mw))
login()
ready(2)
study(2)
server.delay = 0.8
fresh()
mw.loadProfile()
wait(0.2)
review(True)
box = QDialog(mw)
box.show()
box.activateWindow()
wait(3)
check("a window over the review (Edit): neither", CHECKING not in told and autosync._state.waiting, told)
box.close()
review(False)
wait(8, lambda: "refresh" in told)
check("... the sync when the review is over", told.count(CHECKING) == 1, told)
settled()
server.delay = 0.6

fresh()
mw.loadProfile()
wait(0.2)
mw.on_sync_button_clicked()
check(
    "Sync tapped before the answer: Anki's own at once, RWKV before it",
    [t for t in told if t in ("rwkv", CHECKING)] == ["rwkv", CHECKING],
    told,
)
wait(8, lambda: "refresh" in told)
wait(1.5)
check(
    "... and the late answer does nothing more",
    told.count(CHECKING) == 1 and told.count("rwkv") == 1 and told.count("updates") == 1,
    told,
)
wait(2, lambda: main135.idle(mw))
close()

fresh()
mw.loadProfile()
wait(0.2)
done = []
told.clear()
mw.unloadProfile(lambda: done.append(1))
wait(8, lambda: done)
wait(1)
check(
    "closed before the answer: nothing of the start's follows, and the sync as it closes is Anki's as it is",
    done and "rwkv" not in told and told.count(CHECKING) == 1,
    (done, told),
)

# --- the last deck's cards --------------------------------------------------------------------------------------------
ready(2)
server.delay = 0.8
states = []
note_state = lambda new, _old: states.append((new, "dot 0" in told and "rwkv" in told))  # noqa: E731
gui_hooks.state_did_change.append(note_state)
begin(until=lambda: mw.state == "review", resume_deck="cards")
gui_hooks.state_did_change.remove(note_state)
check(
    "Last Deck's Cards: the deck's page until the answer is there and RWKV has loaded, then its cards",
    ("review", True) in states and ("review", False) not in states and CHECKING not in told,
    (states, told),
)
ready(2)
fresh(resume_deck="cards")
mw.loadProfile()
wait(0.4)
check("(the deck's page, and its cards to come)", mw.state == "overview" and "rwkv" not in told, (mw.state, told))
mw.moveToState("deckBrowser")
tap("Rivers")
wait(12, lambda: "updates" in told)
wait(1.5)
check(
    "... another deck tapped before that: its page stays",
    mw.state == "overview" and mw.col.decks.selected() == DECKS["Rivers"],
    (mw.state, mw.col.decks.selected()),
)
settled()

# --- another profile in the same run ----------------------------------------------------------------------------------
server.delay = 0.2
begin()
wait(3, lambda: "dot 0" in told)
close()  # (as Switch Profile does: the engine stays, and it remembers for five minutes that nothing was new)
other(lambda c: add(c, "from elsewhere, a moment ago"))
told.clear()
mw.loadProfile()
wait(6, lambda: "updates" in told and main135.idle(mw))
check(
    "a profile opened again in the same run: Anki's own sync, which asks AnkiWeb",
    told.count(CHECKING) == 1 and len(mw.col.find_notes('"Front:from elsewhere, a moment ago"')) == 1,
    told,
)
close()

# --- off --------------------------------------------------------------------------------------------------------------
begin(enabled=False)
kit.config.save({"enabled": True})
check(
    "All Changes off: Anki's own sync, as without the kit", told.count(CHECKING) == 1 and told.count("rwkv") == 1, told
)
close()
pm.profile["autoSync"] = False
begin()
check(
    "Anki's automatic sync off: nothing asked, all else as it is",
    not server.asked and [t for t in told if t in ("rwkv", "updates")] == ["rwkv", "updates"],
    told,
)
pm.profile["autoSync"] = True
close()

# --- coming back ------------------------------------------------------------------------------------------------------
clock = [1000.0]
autosync.clock = types.SimpleNamespace(now=lambda: clock[0])
autosync._hold = lambda _on: None
autosync.online = lambda: True


def back(minutes=6):
    autosync._app_state(State.ApplicationInactive)
    clock[0] += minutes * 60
    autosync._app_state(State.ApplicationActive)


def opened():
    """The app has been open for a while, and its engine hasn't asked AnkiWeb lately."""
    pm.profile["autoSync"] = False
    begin()
    pm.profile["autoSync"] = True
    told.clear()
    server.asked.clear()


resets = []
gui_hooks.operation_did_execute.append(lambda *_a: resets.append(1))
server.delay = 0.6
opened()
resets.clear()
back()
wait(0.3)
check("back after six minutes: a sync may be on its way", autosync.coming(), vars(autosync._state))
wait(3, lambda: "dot 0" in told)
wait(0.3)
check(
    "... nothing new: no window, no message, no redraw", not any(t in told for t in SEEN) and not resets, (told, resets)
)
check(
    "... one request, the dot, the media sync",
    len(cards()) == 1 and "dot 0" in told and wait(4, media),
    (server.asked, told),
)
check("... and nothing waits any more", not autosync.coming() and not autosync._state.attention)
wait(4, lambda: not mw.media_syncer.is_syncing())
server.delay = 0
other(lambda c: add(c, "in those five minutes"))
add(mw.col, "changed here since")
told.clear()
back()
wait(6, lambda: "refresh" in told)
check(
    "something changed here: synced at the next return, whatever the engine remembers",
    told.count(CHECKING) == 1 and not autosync.local_changes(mw.col),
    told,
)
wait(2, lambda: main135.idle(mw))
close()
server.delay = 0.3
opened()
other(lambda c: add(c, "while away"))
count = mw.col.card_count()
back()
wait(6, lambda: "refresh" in told)
check(
    "a card from elsewhere: Anki's own sync, once", told.count(CHECKING) == 1 and mw.col.card_count() == count + 1, told
)
wait(2, lambda: main135.idle(mw))
close()

server.delay = 0.6
for after in (0.1, 1.0):
    settled()
    opened()
    mw.moveToState("deckBrowser")
    wait(0.3)
    deck = "Rivers" if mw.col.decks.selected() == DECKS["Spanish"] else "Spanish"
    back()
    mw.deckBrowser.refresh()  # (an overdue timer of Anki's, as after a while away)
    wait(after)
    tap(deck)
    wait(4)
    check(
        f"another deck tapped {after} s after coming back, nothing new: no window",
        quiet() and mw.state == "overview" and len(cards()) == 1 and autosync.local_changes(mw.col),
        (told, server.asked),
    )
    check("... and nothing is on its way any more", not autosync.coming() and not autosync._state.attention)
settled()
server.delay = 0.3

ready(2)
opened()
other(lambda c: add(c, "and once more"))
server.delay = 0.8
back()
wait(0.3)
review(True)
grade()
wait(2.5)
check("a review with an answer in it: no window over it", CHECKING not in told and mw.state == "review", told)
review(False)
wait(8, lambda: "refresh" in told)
check("... the sync when it is over", told.count(CHECKING) == 1, told)
wait(2, lambda: main135.idle(mw))
close()

opened()
review(True)
other(lambda c: add(c, "during a review"))
back()
wait(2.5)
check(
    "a review that was open before Kioku was left: nothing over it, answered or not",
    CHECKING not in told and mw.state == "review" and autosync._state.waiting,
    told,
)
review(False)
wait(8, lambda: "refresh" in told)
check("... the sync when it is over", told.count(CHECKING) == 1, told)
wait(2, lambda: main135.idle(mw))
ready(3)
opened()
study(2)
server.delay = 0.8
back()
wait(0.3)
review(True)
wait(0.1)
old = shown()
wait(8, lambda: "refresh" in told)
wait(1.2)
check(
    "a review opened since, nothing answered: synced at once, and the card that is left is up",
    told.count(CHECKING) == 1 and old and shown() not in (None, old) and left_to_do() == 1 and reviews() == 1,
    (told, old, shown(), mw.state),
)
settled()

# --- ... while Anki's engine still answers from memory ----------------------------------------------------------------
server.delay = 0
autosync.LEAVE_MS = 50
opened()
add(mw.col, "before leaving")
autosync._app_state(State.ApplicationInactive)
clock[0] += 12
autosync._app_state(State.ApplicationSuspended)
check("(the quiet sync on leaving)", wait(5, lambda: "dot 0" in told) and "meta" in server.asked, told)
wait(0.2)
asks, real_ask = [], syncask.ask
syncask.ask = lambda *args, **kwargs: (asks.append(clock[0]), real_ask(*args, **kwargs))[1]
clock[0] += getattr(autosync, "MEMORY_S", 302) - 0.5  # (five minutes after leaving, not yet after that sync)
autosync._app_state(State.ApplicationActive)
wait(1.5)
check(
    "back while Anki's engine would answer from memory: not asked yet, and nothing to see",
    asks == [] and quiet() and not autosync.coming(),
    (asks, told),
)
clock[0] += 1
wait(1.5)
check("... asked as soon as that is over", asks == [clock[0]] and quiet(), (asks, told))
settled()


def back_soon(work=lambda: None):
    """Left with something to send, and back while the engine still remembers that."""
    opened()
    mw.moveToState("deckBrowser")
    add(mw.col, f"left {time.time_ns()}")
    autosync._app_state(State.ApplicationInactive)
    clock[0] += 12
    autosync._app_state(State.ApplicationSuspended)
    wait(5, lambda: not autosync.local_changes(mw.col) and not autosync._state.running)
    asks.clear()
    told.clear()
    clock[0] += getattr(autosync, "MEMORY_S", 302) - 0.5
    autosync._app_state(State.ApplicationActive)
    wait(0.2)
    work()
    wait(0.3)
    clock[0] += 1
    wait(1.5)


back_soon(lambda: tap("Rivers" if mw.col.decks.selected() == DECKS["Spanish"] else "Spanish"))
check(
    "... a deck tapped in between: no window for that",
    quiet() and asks == [] and autosync.local_changes(mw.col) and mw.state == "overview",
    (asks, told),
)
leave()
check("... it goes when Kioku is left", wait(5, lambda: not autosync.local_changes(mw.col)) and quiet(), told)
autosync._app_state(State.ApplicationActive)
syncask.ask = real_ask
settled()

# --- ... with a message of AnkiWeb's ----------------------------------------------------------------------------------
sync_collection = Collection.sync_collection


def with_message(self, *args):
    out = sync_collection(self, *args)
    out.server_message = "AnkiWeb closes tonight"
    return out


Collection.sync_collection = with_message
opened()
add(mw.col, "sent with a message")
leave()
wait(5, lambda: not autosync.local_changes(mw.col) and not autosync._state.running)
check("a message that the quiet sync got: not shown behind the user's back", "message" not in told and quiet(), told)
clock[0] += 20
autosync._app_state(State.ApplicationActive)
wait(1.2)
check("... nor at a short return", "message" not in told and quiet(), told)
back()
wait(6, lambda: "refresh" in told)
check("... but at the next one after a while", told.count("message") == 1 and told.count(CHECKING) == 1, told)
Collection.sync_collection = sync_collection
wait(2, lambda: main135.idle(mw))
settled()
autosync.LEAVE_MS = real_leave

server.delay = 0
autosync.AGAIN_MS = 300
opened()
other(lambda c: add(c, "after a tunnel"))
server.how = "drop"
back()
wait(1.6)
check(
    "no connection: no window and no warning, and it is asked again",
    len(cards()) >= 2
    and not any(t in told or t.startswith("warning") for t in told if t in SEEN or t.startswith("warning")),
    (told, server.asked),
)
server.how = "pass"
wait(6, lambda: "refresh" in told)
check("... until there is one", told.count(CHECKING) == 1 and not autosync._state.attention, told)
wait(2, lambda: main135.idle(mw))
close()
opened()
server.how = "drop"
back()
wait(1.2)
clock[0] += 60
wait(0.6)
asked = len(cards())
wait(1)
check(
    "... not for ever: at the next return, however short the time away",
    len(cards()) == asked and autosync._state.attention,
    (server.asked, vars(autosync._state)),
)
server.how = "pass"
server.asked.clear()
back(0.1)
wait(2, lambda: "dot 0" in told)
check(
    "... which finds nothing new",
    len(cards()) == 1 and not autosync._state.attention and CHECKING not in told,
    (server.asked, told),
)
close()


# --- no answer at first, and something is changed here before there is one --------------------------------------------
def warned():
    return any(t.startswith("warning") for t in told)


def late(seconds=0.4):
    """iOS says at first that there is no connection."""
    t0 = time.monotonic()
    autosync.online = lambda: time.monotonic() - t0 > seconds


def came():
    """How many answers there are to the cards of ready(): the other device's too."""
    return mw.col.db.scalar("select count() from revlog where cid > ?", latest[0])


def left_open(cards, then="Rivers", how="pass", at_first=lambda: None):
    """Four cards to study, the app open at the deck list; the other device answers some of them. Back after an hour."""
    ready(4)
    opened()
    mw.moveToState("deckBrowser")
    wait(0.3)
    study(cards, then)
    told.clear()
    server.asked.clear()
    server.delay, server.how = 0.1, how
    at_first()
    back(60)


def change():
    """Something is changed here, and Spanish is the open deck again."""
    for name in ("Rivers", "Spanish"):
        tap(name)
        wait(0.3)


autosync.AGAIN_MS = real_again
for tapped in (0.2, 2.0):
    left_open(3, at_first=late)
    wait(tapped)
    tap("Rivers")
    wait(4 - tapped, lambda: "refresh" in told)
    check(
        f"back, no connection for 0.4 s, a deck tapped after {tapped} s: the sync comes, once",
        told.count(CHECKING) == 1 and came() == 3 and not warned(),
        (told, came(), server.asked),
    )
    wait(2, lambda: main135.idle(mw))
ready(4)
study(3)
col = Collection(path, RustBackend())
add(col, "unsent")
col.close()
fresh()
late()
mw.loadProfile()
wait(4, lambda: "refresh" in told)
check(
    "the start, something unsent and no connection for 0.4 s: the sync comes, once",
    told.count(CHECKING) == 1 and came() == 3 and not autosync.local_changes(mw.col) and not warned(),
    (told, server.asked),
)
wait(2, lambda: main135.idle(mw))
autosync.online = lambda: False
left_open(3)
wait(0.2)
tap("Rivers")
wait(2.5)
check("no connection: looked for again, and nothing is sent for it", not server.asked and quiet(), (server.asked, told))
autosync.online = lambda: True
wait(3, lambda: "refresh" in told)
check("... the sync comes with it", told.count(CHECKING) == 1 and came() == 3, told)
wait(2, lambda: main135.idle(mw))

autosync.AGAIN_MS = 300
left_open(3, how="drop")
wait(0.2)
tap("Rivers")
wait(1.6)
check(
    "AnkiWeb hangs up, a deck tapped: asked again, no window and no warning",
    len(server.asked) >= 4 and quiet() and mw.state == "overview",
    (server.asked, told),
)
server.delay, server.how = 0.4, "pass"
wait(3, lambda: autosync._state.known)
server.how = "drop"
wait(3, lambda: "refresh" in told)
check("... it hangs up again as the sync begins: no warning", told.count(CHECKING) == 1 and not warned(), told)
asked = len(server.asked)
wait(1.5)
check("... asked again after that", len(server.asked) > asked and told.count(CHECKING) == 1 and not warned(), told)
mw.on_sync_button_clicked()
wait(3, warned)
check("... Sync tapped then: Anki's own sync, and its warning", told.count(CHECKING) == 2 and warned(), told)
wait(1, lambda: main135.idle(mw))
server.how = "pass"

left_open(3, how="drop")
wait(0.2)
tap("Rivers")
wait(0.5)
clock[0] += 60
wait(1)
asked = len(server.asked)
wait(1)
check("... not for ever", len(server.asked) == asked and autosync._state.attention, vars(autosync._state))
back(0.1)
wait(1)
check(
    "... the next return, still without a connection: no window and no warning",
    quiet() and mw.state == "overview",
    told,
)
server.how = "pass"
wait(4, lambda: "refresh" in told and main135.idle(mw))
check(
    "... the sync comes once there is one", came() == 3 and told.count(CHECKING) == 1 and not warned(), (told, came())
)
autosync._state.tried = ("", False)
gui_hooks.collection_will_temporarily_close(mw.col)
aqt.sync.handle_sync_error(mw, NetworkError("gone", None, None, None))
check("a full sync that such a sync led to: its warning, always", warned(), told)
wait(0.5)

left_open(3, how="silent")
wait(0.2)
tap("Rivers")
wait(4.5)
check("AnkiWeb stays silent, a deck tapped: no window and no warning", quiet() and mw.state == "overview", told)
server.how = "pass"
wait(6, lambda: "refresh" in told)
check("... the sync comes once it answers", told.count(CHECKING) == 1 and came() == 3 and not warned(), told)
wait(2, lambda: main135.idle(mw))

left_open(1, how="drop")
wait(0.2)
review(True)
grade()
server.how = "pass"
wait(2)
check("no answer at first, a review with an answer in it: nothing over it", CHECKING not in told and quiet(), told)
review(False)
wait(4, lambda: "refresh" in told)
check("... the sync when it is over", told.count(CHECKING) == 1 and came() == 2 and not warned(), (told, came()))
wait(2, lambda: main135.idle(mw))
left_open(3, how="drop")
wait(0.2)
change()
review(True)
wait(0.1)
old = shown()
server.how = "pass"
wait(4, lambda: "refresh" in told)
wait(1.2)
check(
    "... with none in it: synced at once, and the card that is left is up",
    told.count(CHECKING) == 1 and old and shown() not in (None, old) and left_to_do() == 1 and not warned(),
    (told, old, shown(), mw.state),
)

# --- ... over a review that isn't settled, or whose deck is gone ------------------------------------------------------
for why in ("RWKV still sorts for it", "it has no card yet"):
    left_open(3)
    review(True)
    rev = mw.reviewer
    card, rev._rwkv_queue_refresh_in_flight = rev.card, why.startswith("RWKV")
    if not rev._rwkv_queue_refresh_in_flight:
        rev.card = None
    wait(2.5)
    check(f"a review just opened, {why}: the sync waits", CHECKING not in told and autosync.coming(), told)
    rev.card, rev._rwkv_queue_refresh_in_flight = card, False
    wait(4, lambda: "refresh" in told)
    wait(1.2)
    check(
        "... and comes after that; the card that is left is up",
        told.count(CHECKING) == 1 and left_to_do() == 1 and shown(),
        (told, mw.state),
    )


def without_it(c):
    c.decks.remove([DECKS["Spanish"]])
    c.decks.select(DECKS["Rivers"])


ready(4)
opened()
other(without_it)
server.delay = 0.3
back()
wait(0.1)
review(True)
wait(0.1)
check("(a review of a deck that the other device has deleted)", shown() and left_to_do() == 4, mw.state)
wait(6, lambda: "refresh" in told)
wait(1.2)
check(
    "... the sync ends at the deck list, not with another deck's card",
    told.count(CHECKING) == 1 and mw.state == "deckBrowser" and not mw.col.decks.name_if_exists(DECKS["Spanish"]),
    (told, mw.state),
)
server.delay = 0
mw.reviewer.state = None  # (as after a start: between two cards the progress window is a stand-in, quickgrade.py)
close()

# --- a progress window under the opening screen -----------------------------------------------------------------------
mw.show()
wait(0.2)


def under(progress_start):
    """Anki's progress window begins while the opening screen is up, and goes on after it."""
    manager = ProgressManager(mw)
    manager._set_busy_cursor = manager._restore_cursor = lambda: None
    opening._meta = {}
    screen = opening.show()
    screen.activateWindow()
    wait(1, lambda: QApplication.activeWindow() is screen)
    opening._state("deckBrowser", "startup")
    progress_start(manager, label="Checking…", immediate=True)
    box, parent = manager._win, manager._win.parent()
    wait(4, lambda: opening._screen is None)
    wait(0.6)
    error = None
    try:
        manager.update(label="1 added", process=False)
        manager.set_title("Syncing…")
    except RuntimeError as e:
        error = str(e)
    out = types.SimpleNamespace(
        parent=parent, gone=sip.isdeleted(box), shown=not sip.isdeleted(box) and box.isVisible(), error=error
    )
    if not out.gone:
        manager.finish()
    wait(0.8)
    return out


def at_once():
    """Is a window that Anki wants to be there at once?"""
    manager = ProgressManager(mw)
    manager._set_busy_cursor = manager._restore_cursor = lambda: None
    ProgressManager.start(manager, label="Loading…", immediate=True)
    wait(0.2)
    first = manager._win.isVisible()
    wait(1)
    out = first, manager._win.isVisible()
    manager.finish()
    wait(0.8)
    return out


check("a window that Anki wants to be there at once is", at_once() == (True, True))
with opening.unhurried():
    check("... but for what follows the start's question: after a moment", at_once() == (False, True))
got = under(ProgressManager.start)
check("a sync's window that begins under the opening screen belongs to the main window", got.parent is mw, got)
check("... is there when that has gone, and goes on", got.shown and got.error is None, got)
plain = start_progress
while hasattr(plain, "__wrapped__"):
    plain = plain.__wrapped__
got = under(plain)
check(
    "(Anki's own way: deleted with it, and an error at the next look)", got.gone and "deleted" in (got.error or ""), got
)

# --- when it goes -----------------------------------------------------------------------------------------------------
state, mw.state = mw.state, "profileManager"  # (as Anki's showProfileManager sets it)
chooser = QMainWindow()
chooser.show()
opening._meta = {}
screen, t0 = opening.show(), time.monotonic()
wait(2, lambda: screen.closing)
check(
    "the profile chooser, which is a window like the main one: it goes at once",
    screen.reason == "window" and time.monotonic() - t0 < 0.5,
    (screen.reason, time.monotonic() - t0),
)
wait(1, lambda: opening._screen is None)
chooser.close()
mw.state = state
evals = []


class Page:
    """A page of the main window: done, and drawing when it says so."""

    def __init__(self, name):
        self.name, self._domDone, self.seen = name, True, True

    def isVisible(self):  # noqa: N802
        return self.seen

    def eval(self, js):
        evals.append((self, js))

    def says(self):
        for page, js in [e for e in evals if e[0] is self]:
            evals.remove((page, js))
            message = js.split("pycmd('")[1].split("'")[0]
            gui_hooks.webview_did_receive_js_message((False, None), message, None)


webs = mw.web, mw.toolbarWeb, mw.bottomWeb


def pages(min_ms=0):
    evals.clear()
    openingscreen.MIN_MS = min_ms
    mw.web, mw.toolbarWeb, mw.bottomWeb = Page("web"), Page("toolbarWeb"), Page("bottomWeb")
    mw.bottomWeb.seen = False
    screen = opening.show()
    wait(0.05)
    opening._state("deckBrowser", "startup")
    t0 = time.monotonic()
    wait(1, lambda: evals)
    return screen, t0


def over(t0, until):
    wait(3, until)
    return (time.monotonic() - t0) * 1000


screen, t0 = pages()
check(
    "the pages are done: each is asked for two frames",
    len(evals) == 2 and all(js.count("requestAnimationFrame") == 2 for _p, js in evals),
    evals,
)
mw.web.says()
wait(0.06)
check("... one has drawn: the other is waited for", not screen.closing)
mw.toolbarWeb.says()
t0 = time.monotonic()
check("... both have: it goes at once", screen.closing and screen.reason == "ready", screen.reason)
took = over(t0, lambda: opening._screen is None)
check("... in 150 ms", openingscreen.FADE_MS == 150 and took < 330, took)
screen, t0 = pages()
took = over(t0, lambda: screen.closing)
check("a page that never answers: 300 ms, as before", 250 < took < 480 and screen.reason == "ready", took)
wait(1, lambda: opening._screen is None)
screen, t0 = pages()
mw.web.says()
mw.web._domDone = False  # (the last deck's cards: another page loads)
wait(0.1)
mw.toolbarWeb.says()
wait(0.35)
check(
    "another page loads in the first one's place: it is waited for too",
    not screen.closing and not evals,
    (screen.reason, evals),
)
mw.web._domDone = True
wait(0.1)
check("... and asked", {p.name for p, _js in evals} == {"web", "toolbarWeb"}, evals)
mw.web.says()
mw.toolbarWeb.says()
check("... then it goes", screen.closing)
wait(1, lambda: opening._screen is None)
screen, t0 = pages(600)
mw.web.says()
mw.toolbarWeb.says()
took = over(t0, lambda: screen.closing)
check("a start as short as that: no flash of it", took > 450, took)
wait(1, lambda: opening._screen is None)
real_motion, openingscreen.reduce_motion = openingscreen.reduce_motion, lambda: True
screen, t0 = pages()
mw.web.says()
mw.toolbarWeb.says()
check(
    "Reduce Motion: no fade",
    screen.closing and screen.windowOpacity() == 1.0 and not screen.findChildren(openingscreen.QPropertyAnimation),
)
took = over(time.monotonic(), lambda: opening._screen is None)
check("... gone as soon as what was drawn is on the screen", 30 < took < 200, took)
openingscreen.reduce_motion = real_motion
evals.clear()
mw.web, mw.toolbarWeb = Page("web"), Page("toolbarWeb")
mw.toolbarWeb.seen = False
screen = opening.show()
opening._state("deckBrowser", "startup")
wait(1, lambda: evals)
check("a bar that isn't shown isn't waited for", [p.name for p, _js in evals] == ["web"], evals)
mw.web.says()
wait(1, lambda: opening._screen is None)
check("... it went", opening._screen is None)
state, mw.state = mw.state, "review"
screen, t0 = opening.show(), time.monotonic()
opening._state("review", "overview")
took = over(t0, lambda: screen.closing)
check("a card, which draws in steps: the longest wait, as before", not evals and took > 280, (took, evals))
wait(1, lambda: opening._screen is None)
mw.state = state
mw.web, mw.toolbarWeb, mw.bottomWeb = webs

log = ui39.LOG.getvalue()
bad = [
    line
    for line in log.splitlines()
    if line.startswith("ERROR") and any(name in line for name in ("sync", "opening", "lastdeck", "state"))
]
check("no errors of these in the log", not bad, bad[:5])
server.stop()
shutil.rmtree(os.path.dirname(elsewhere), ignore_errors=True)
print(
    f"{N[0] - len(FAILS)} of {N[0]} ok",
    *(["failed:", *FAILS] if FAILS else []),
    sep="\n  " if FAILS else "\n",
    flush=True,
)
os._exit(1 if FAILS else 0)
