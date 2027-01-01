"""-84, the second half: bars that step aside (roomy.py), grading by swipe (swipegrade.py), holding a
card (cardhold.py), opening on the last deck (lastdeck.py), files from the share sheet (openin.py,
infoplist.add_file_types), the next card's pictures
(ahead.py), iPad (sidebar.py, carddrag.py), Browse as a list (browselist.py, on Anki's real Browser and
engine), Anki's settings pages (tidyprefs.py), Review Settings in ☰ (reviewmenu.py), the CPU pill
(monitor.py), and the Phone pages' joined rows and View Older.
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the pages.

    python3 t84_more.py
"""
import asyncio
import logging
import os
import plistlib
import sys
import tempfile
import types
import unittest.mock as mock

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import paths  # noqa: E402
import screens84  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


scr = screens84.Screens(night=False, settings={"bar_tint": "theme"})
env = scr.env
mw = env.mw
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.flags import FlagManager  # noqa: E402
from aqt.qt import QLabel, QMenu, QPoint, QUrl  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.browse import browselist, carddrag, listfit, listsort
from kioku.custom.decks import sidebar, sidelist
from kioku.custom.review import ahead, reviewmenu, roomy
from kioku.custom.settings import migrate, whatsnew
from kioku.custom.settings.phone import GROUP_STARTS, SECTIONS, SUBPAGES
from kioku.custom.system import lastdeck, openin
from kioku.custom.usage import choices

errors = []


class Grab(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.ERROR:
            errors.append(f"{record.name}: {record.getMessage()} {record.exc_info and record.exc_info[1]!r}")


logging.getLogger("kioku.custom").addHandler(Grab())


def quiet(name, but=()):
    real = [e for e in errors if not any(b in e for b in but)]
    check(name + ": nothing in the log", not real, real[:4])
    errors.clear()


def message(text, context=None):
    return gui_hooks.webview_did_receive_js_message((False, None), text, context)


# --- the main window's bars ---------------------------------------------------------------------
class Page:
    def __init__(self):
        self.sent = []

    def eval(self, js):
        self.sent.append(js)

    def evalWithCallback(self, js, cb):  # noqa: N802
        self.sent.append(js)

    def page(self):
        return mock.MagicMock()


class Bar:
    hidden = False

    def __init__(self, name, h):
        self.name, self.h, self.sent, self.fits = name, h, [], 0

    def height(self):
        return self.h

    def setFixedHeight(self, h):  # noqa: N802
        self.h = h

    def adjustHeightToFit(self):  # noqa: N802
        self.fits += 1

    def eval(self, js):
        self.sent.append(js)

    def parentWidget(self):  # noqa: N802
        return None


mw.web, top, bottom = Page(), Bar("top", 36), Bar("bottom", 90)
mw.reviewer = types.SimpleNamespace(state="question", web=mw.web, mw=mw, card=types.SimpleNamespace(id=1))
with mock.patch.object(roomy, "_views", lambda: {"top": top, "bottom": bottom}), \
        mock.patch("kioku.custom.bars.strip.refresh_window", lambda *a: None):
    mw.state = "review"
    kit.config.save({"bars_away": "top", "swipe_grade": True})
    roomy._question()
    check("bars: the top bar folds away with the first card, the answer bar stays", (top.h, bottom.h) == (1, 90))
    check("bars: the card's page knows", any('"top": true' in s or "top: true" in s for s in mw.web.sent), mw.web.sent)
    message("kc-bars:peek")
    check("bars: a tap at the top edge brings it back at its height", top.h == 36 and top.fits == 1)
    roomy._question()
    check("bars: away again with the next card", top.h == 1)
    kit.config.save({"bars_away": "both"})
    roomy.update()
    check("bars: both away", (top.h, bottom.h, bottom.hidden) == (1, 1, True))
    mw.reviewer.state = "answer"
    kit.config.save({"swipe_grade": False})
    roomy.update()
    check("bars: with no grading by swipe the answer brings its bar", bottom.h == 90 and bottom.hidden is False)
    mw.state = "overview"
    roomy._state("overview", "review")
    check("bars: both back outside a review", (top.h, bottom.h) == (36, 90))
    mw.state = "review"
    kit.config.save({"bars_away": "off"})
    roomy._question()
    check("bars: Nothing hides nothing", (top.h, bottom.h) == (36, 90))
    # -97: "Hide in Reviews" did nothing up to -96, whatever was chosen, and "Top Bar" was the default
    from kioku.custom.settings import styles

    own = mw.pm.meta[kit.config.KEY]
    mw.pm.meta[kit.config.KEY] = {**{k: v for k, v in own.items() if k != "bars_away"}, "bars_hide": "top", "bar_style": "classic",
                           "looks": {"capsule": {"bars_hide": "both", "bar_tint": "tint"}}}
    roomy._question()
    check("bars: what was stored then hides nothing", roomy.mode() == "off" and (top.h, bottom.h) == (36, 90))
    back = styles.switch("capsule")
    check("bars: ... nor does a style's look that was kept then", back["bar_style"] == "capsule" and "bars_away" not in back and "bars_hide" not in back, back)
    mw.pm.meta[kit.config.KEY] = own
kit.config.save({"bars_away": "top", "swipe_grade": True})
quiet("bars")

# --- grading by swipe -----------------------------------------------------------------------------
done = []
mw.reviewer.state = "answer"
mw.reviewer._answerButtonList = lambda: ((1, ""), (2, ""), (3, ""), (4, ""))
mw.reviewer._defaultEase = lambda: 3
mw.reviewer._linkHandler = done.append
asked = []
with mock.patch("aqt.utils.ask_user_dialog", lambda text, callback, **k: asked.append((text, callback, k["buttons"]))):
    message("kc-grade:good")
    check("swipe: the first one asks and grades nothing", len(asked) == 1 and not done, (asked, done))
    asked[0][1](1)
    check("swipe: Not Now turns it off", not kit.config.on("swipe_grade") and kit.config.on("swipe_grade_asked"))
    kit.config.save({"swipe_grade": True, "swipe_grade_asked": False})
    message("kc-grade:good")
    asked[1][1](0)
    check("swipe: Turn On keeps it", kit.config.on("swipe_grade") and not done)
from aqt.qt import QApplication  # noqa: E402

with mock.patch.object(QApplication, "activePopupWidget", staticmethod(lambda: object())):
    message("kc-grade:good")
check("swipe: nothing while a menu is open", not done and len(asked) == 2, done)
for name in ("again", "hard", "good", "easy"):
    message("kc-grade:" + name)
check("swipe: each grade goes through the button's own command", done == ["ease1", "ease2", "ease3", "ease4"], done)
kit.config.save({"swipe_grade": False})
message("kc-grade:good")
mw.reviewer.state = "question"
kit.config.save({"swipe_grade": True})
message("kc-grade:good")
check("swipe: nothing when off, or before the answer", len(done) == 4, done)
quiet("swipe")

# --- hold a card -------------------------------------------------------------------------------------
shown = []
mw.onEditCurrent = lambda: None
for n in ("bury_current_card", "suspend_current_card", "on_card_info", "set_flag_on_current_card", "toggle_mark_on_current_note"):
    setattr(mw.reviewer, n, lambda *_a: None)
mw.flags = FlagManager(mw)
mw.reviewer.card = types.SimpleNamespace(id=1, user_flag=lambda: 0, note=lambda: types.SimpleNamespace(has_tag=lambda _t: False))
with mock.patch("kioku.custom.ui.menus.show", lambda parent, rows, pos, **k: shown.append([r[0] for r in rows if isinstance(r, tuple)])):
    message("kc-hold:menu")
    kit.config.save({"card_hold": False})
    message("kc-hold:menu")
kit.config.save({"card_hold": True})
# (-135: Mark, under a row of flags that isn't one of these: t135_review.py)
check("hold: Mark, Edit, Bury, Suspend, info and Select Text", len(shown) == 1 and len(shown[0]) == 6 and shown[0][-1] == "Select Text", shown)
acts, buried = [], []
mw.reviewer.bury_current_card = lambda: buried.append(mw.reviewer.card.id)
was_card = mw.reviewer.card
with mock.patch("kioku.custom.ui.menus.show", lambda parent, rows, pos, **k: acts.extend(rows)):
    message("kc-hold:menu")
bury = next(r[1] for r in acts if isinstance(r, tuple) and r[0] == "Bury Card")
bury()
check("hold: Bury buries the held card", buried == [was_card.id], buried)
mw.reviewer.card = types.SimpleNamespace(id=was_card.id + 1)
bury()
check("hold: nothing once another card is up", len(buried) == 1, buried)
mw.reviewer.card = was_card
quiet("hold")

# --- open on the last deck -----------------------------------------------------------------------------
moves = []
col = mw.col
did = col.decks.id("Medicine::Cardiology")
nt = col.models.by_name("Basic") or col.models.all()[0]
for i in range(30):
    note = col.new_note(nt)
    note.fields[0] = f"Question {i:02d}" + (f'<img src="heart {i}.png">' if i % 2 else "")
    col.add_note(note, did if i % 3 else col.decks.id("Biochemistry"))
from aqt.main import AnkiQt  # noqa: E402

plain = {c.cell_contents for c in AnkiQt.moveToState.__closure__ or () if callable(c.cell_contents)}
check("last deck: Anki's move is wrapped", AnkiQt.moveToState.__name__ == "moveToState" and bool(plain))


def first_move(choice):
    lastdeck._first, lastdeck._study = True, False
    kit.config.save({"resume_deck": choice})
    moves.clear()
    with mock.patch.object(lastdeck, "choice", lambda: choice):
        original = lastdeck.__dict__["_patch"]
        seen = []

        class Win:
            def moveToState(self, state, *a):  # noqa: N802
                seen.append(state)

        with mock.patch("aqt.main.AnkiQt", Win):
            original()
            w = Win()
            w.col = col
            w.moveToState("deckBrowser")
            w.moveToState("deckBrowser")
    return seen


col.decks.select(did)
check("last deck: its page first, then the deck list as asked", first_move("page") == ["overview", "deckBrowser"], first_move("page"))
check("last deck: the deck list when it's off", first_move("off") == ["deckBrowser", "deckBrowser"])
first_move("cards")
check("last deck: its cards are next", lastdeck._study is True)
lastdeck._first, lastdeck._study = False, False
quiet("last deck")

# --- files from other apps ---------------------------------------------------------------------------------
got = []
mw.onAppMsg = got.append
mw.progress.busy = lambda: False
mw.state = "deckBrowser"
with tempfile.TemporaryDirectory() as d:
    for name in ("My Deck.apkg", "tool.ankiaddon", "photo.png"):
        with open(os.path.join(d, name), "wb") as f:
            f.write(name.encode())
    answers = [openin.take(QUrl.fromLocalFile(os.path.join(d, n))) for n in ("My Deck.apkg", "tool.ankiaddon", "photo.png")]
    again = openin.take(QUrl.fromLocalFile(os.path.join(d, "tool.ankiaddon")))
check("open in: decks and add-ons are taken, a picture isn't", answers == [True, True, False], answers)
check("open in: each once, as a copy of its own", [os.path.basename(g) for g in got] == ["My Deck.apkg", "tool.ankiaddon"]
      and all(open(g, "rb").read() == os.path.basename(g).encode() for g in got) and again, got)
kit.config.save({"open_in": False})
check("open in: nothing when off", openin.take(QUrl.fromLocalFile("/x/other.apkg")) is False)
kit.config.save({"open_in": True})
held = mw.col
mw.col = None
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "early.apkg")
    open(p, "wb").write(b"x")
    openin.take(QUrl.fromLocalFile(p))
check("open in: a file that starts Kioku waits for the collection", len(got) == 2 and len(openin._waiting) == 1)
mw.col = held
openin._deliver()
check("open in: and is opened then", len(got) == 3 and not openin._waiting)
from tools.ipa import infoplist  # noqa: E402

with tempfile.TemporaryDirectory() as app:
    with open(os.path.join(app, "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleName": "Kioku", "CFBundleDocumentTypes": [{"CFBundleTypeName": "Other"}]}, f)
    infoplist.add_file_types(app)
    infoplist.all_frames(app)
    once = open(os.path.join(app, "Info.plist"), "rb").read()
    infoplist.add_file_types(app)
    infoplist.all_frames(app)
    info = plistlib.loads(once)
    check("open in: iOS is told of the three kinds, once, beside what was there",
          once == open(os.path.join(app, "Info.plist"), "rb").read() and len(info["CFBundleDocumentTypes"]) == 4
          and {e for t in info["UTImportedTypeDeclarations"] for e in t["UTTypeTagSpecification"]["public.filename-extension"]}
          == {"apkg", "colpkg", "ankiaddon"}, info)
    check("every frame of a 120 Hz screen", info["CADisableMinimumFrameDurationOnPhone"] is True)
quiet("open in")

# --- the next card's pictures ---------------------------------------------------------------------------------
check("ahead: pictures in the media folder only", ahead.pictures(
    '<img src="a b.png"><IMG class=x src=c.jpg><img src="https://x/y.png"><img src=\'data:image/png;base64,\'>') == ["a b.png", "c.jpg"])
first = col.find_cards("")[0]


class Engine:
    """What Kioku's engine does about its queue: a grade needs the card first in it, or no queue. Whoever asks when
    there is none has one made, which knows nothing of the card on the screen."""

    def __init__(self):
        self.order, self.queue, self.did, self.while_asked = list(col.find_cards("")), None, [], None

    def get_queued_cards_without_states(self, fetch_limit):
        self.did.append("ask")
        if self.queue is None:
            self.queue = list(self.order)
        if self.while_asked:
            self.while_asked()
        return types.SimpleNamespace(cards=[types.SimpleNamespace(card=col.get_card(c)._to_backend_card())
                                            for c in self.queue[:fetch_limit]])

    def rebuild_queued_cards_preserving_current_card(self, cid):
        self.did.append("rebuild")
        self.queue = [cid, *(c for c in self.order if c != cid)]

    def takes(self, cid):
        return self.queue is None or self.queue[0] == cid


sched = Engine()
current = [col.get_card(first).did]
decks = types.SimpleNamespace(get_current_id=lambda: current[0], deck_and_child_ids=lambda did: [did])
look = types.SimpleNamespace(sched=sched, get_note=col.get_note, decks=decks, db=col.db)
mw.state, mw.reviewer.state, mw.reviewer.mw, mw.reviewer.card = "review", "answer", mw, col.get_card(first)
pics = ahead._look(look, first)
check("ahead: the next cards' pictures, not the one on screen's", pics == ["heart 1.png", "heart 3.png"], pics)
check("ahead: the queue asked once, and left as it is", sched.did == ["ask"] and sched.takes(first), sched.did)
other = sched.order[1]
sched.order[:2], sched.queue, sched.did = [other, first], None, []
pics = ahead._look(look, first)
check("ahead: a queue made afresh with another card first is made again behind the card on the screen, whose grade "
      "the engine then takes", sched.did == ["ask", "rebuild", "ask"] and sched.takes(first), (sched.did, sched.queue[:2]))
check("... and the pictures are those of the cards after it", pics == ["heart 1.png", "heart 3.png"], pics)
sched.queue, sched.did, sched.order = None, [], [c for c in sched.order if c != first]
ahead._look(look, first)
check("... also when the new queue is without it", sched.did == ["ask", "rebuild", "ask"] and sched.takes(first), sched.did)
sched.order, sched.queue, sched.did = [], None, []
ahead._look(look, first)
check("... or is empty", sched.did == ["ask", "rebuild", "ask"] and sched.queue == [first], sched.did)
sched.order, sched.queue, sched.did = [other, first], None, []
sched.while_asked = lambda: setattr(mw.reviewer, "state", "transition")
ahead._look(look, first)
check("... or is graded just then", sched.did == ["ask", "rebuild", "ask"] and sched.takes(first), sched.did)
sched.queue, sched.did, sched.while_asked = None, [], None
check("ahead: nothing asked once the card is graded", ahead._look(look, first) == [] and sched.did == [], sched.did)
mw.reviewer.state, mw.reviewer.card = "answer", col.get_card(other)
check("ahead: nor when another card is on the screen", ahead._look(look, first) == [] and sched.did == [], sched.did)
mw.reviewer.card = col.get_card(first)
current[0] += 1
check("ahead: nor when another deck has been chosen (in Statistics): the engine keeps the current deck's cards only",
      ahead._look(look, first) == [] and sched.did == [], sched.did)
current[0] -= 1
sched.while_asked = lambda: setattr(mw.reviewer, "card", None)
ahead._look(look, first)
check("ahead: the queue isn't made for a card that has just gone", sched.did == ["ask"], sched.did)
sched, mw.reviewer.card = Engine(), col.get_card(first)
look.sched = sched
threads = []


def background(task, done=None, **k):
    import concurrent.futures

    threads.append(k.get("uses_collection", True))
    f = concurrent.futures.Future()
    f.set_result(task())
    if done:
        done(f)


mw.taskman.run_in_background = background
rwkv = types.SimpleNamespace(required=False, on=True)
fork = types.SimpleNamespace(reviewer_queue_order_refresh_required=lambda _r: rwkv.required,
                             reviewer_queue_order_enabled=lambda _r: rwkv.on)
with (mock.patch.object(type(col.decks), "get_current_id", lambda _self: current[0]),
      mock.patch.object(type(col.sched), "get_queued_cards_without_states",
                        lambda self, fetch_limit: sched.get_queued_cards_without_states(fetch_limit), create=True),
      mock.patch.object(type(col.sched), "rebuild_queued_cards_preserving_current_card",
                        lambda self, cid: sched.rebuild_queued_cards_preserving_current_card(cid), create=True),
      mock.patch.object(aqt, "rwkv_scheduler", fork, create=True)):
    ahead._now = ahead._Ahead(shown=first)
    mw.web.sent.clear()
    ahead._start(first)
    check("ahead: loaded into the page while the answer is read", any("heart%201.png" in s for s in mw.web.sent), mw.web.sent)
    mw.web.sent.clear()
    ahead._start(first)
    check("ahead: once for the same cards", not mw.web.sent)
    ahead._now.shown = first + 1
    ahead._now.sent = []
    ahead._start(first)
    check("ahead: not for a card already answered", not mw.web.sent)
    check("ahead: on the collection's thread, where grades are saved", threads and all(threads), threads)

    def asked(**now):
        """Does the queue get asked?"""
        ahead._now = ahead._Ahead(shown=first)
        sched.did.clear()
        for name, value in now.items():
            setattr(rwkv if hasattr(rwkv, name) else mw.reviewer, name, value)
        ahead._start(first)
        return bool(sched.did)

    check("ahead: not after a flag, a mark or an edit, when RWKV makes the order again after the grade", not asked(required=True))
    check("... but if RWKV doesn't order this deck, as ever", asked(on=False))
    check("ahead: not while a change from another window waits for the review to come back",
          not asked(required=False, on=True, _refresh_needed="queues"))
    check("ahead: and again after that", asked(_refresh_needed=None))
    # the deck option "Precompute next card before this card answer": off, RWKV sorts between every grade and the next card
    fork.reviewer_queue_order_refresh_before_next_card = lambda _r: not rwkv.precompute
    rwkv.precompute = True
    check("ahead: with RWKV-Instant and the next card worked out before the grade", asked())
    check("ahead: not with RWKV-Instant when the next card is picked after the grade", not asked(precompute=False))
    check("... but if RWKV doesn't order this deck, as ever", asked(on=False))
quiet("ahead")

# --- iPad: decks beside the card -----------------------------------------------------------------------------------
mw.resize(1100, 800)
tablet, sidebar.tablet = sidebar.tablet, lambda: True
nodes = lambda name, i, level, kids=(), new=3, due=5: types.SimpleNamespace(  # noqa: E731
    name=name, deck_id=i, level=level, children=list(kids), new_count=new, review_count=due, learn_count=1, collapsed=False)
sidebar._Side.tree = types.SimpleNamespace(children=[
    nodes("Medicine", col.decks.id("Medicine"), 1, [nodes("Cardiology", did, 2)]), nodes("Biochemistry", col.decks.id("Biochemistry"), 1, new=0)])
mw.show()
mw.state = "overview"
sidebar.update()
env.settle()
dock = sidebar._Side.dock
check("side by side: the decks at the left of a deck's page", dock is not None and dock.isVisible() and dock.decks.count() == 3
      and dock.x() == 0 and dock.width() == sidelist.WIDTH, dock and (dock.geometry(), dock.decks.count()))
picture = dock.grab().toImage()
check("side by side: drawn", len({picture.pixelColor(x, y).name() for x in range(0, picture.width(), 7) for y in range(0, 140, 7)}) > 4)
mw.state = "deckBrowser"
sidebar.update()
check("side by side: not beside the deck list itself", not dock.isVisible())
mw.state = "review"
kit.config.save({"side_by_side": False})
sidebar.update()
check("side by side: off is off", not dock.isVisible())
kit.config.save({"side_by_side": True})
mw.resize(800, 900)
env.settle()
sidebar.update()
check("side by side: not on a narrow window", not dock.isVisible())
sidebar.tablet = tablet
mw.hide()
quiet("side by side")

# --- Anki's own settings pages ----------------------------------------------------------------------------------------
prefs = env.preferences()
env.settle()
form = prefs.form
check("settings: what does nothing here is out of the way", all(
    getattr(form, n).isHidden() for n in ("video_driver", "check_for_updates", "resetWindowSizes", "render_latex")))
check("settings: Hide Top Bar is only in Phone", form.hide_top_bar.isHidden())
prefs.close()
mw.pm.set_hide_top_bar(True) if hasattr(mw.pm, "set_hide_top_bar") else mw.pm.profile.__setitem__("hideTopBar", True)

kit.config.save({"tidy_prefs": True})
prefs = env.preferences()
check("settings: unless it is on, when it has to be seen", prefs.form.hide_top_bar.isChecked() is False or not prefs.form.hide_top_bar.isHidden())
prefs.close()
server = prefs.kioku_advanced.server
server.enabled.blockSignals(False)
check("settings: the sync server's rows wait for its switch", server.port.isHidden() and server.copy.isHidden())
kit.config.save({"tidy_prefs": False})
prefs = env.preferences()
check("settings: Short Anki Settings off shows them all", not prefs.form.video_driver.isHidden())
prefs.close()
kit.config.save({"tidy_prefs": True})
quiet("settings", ("web_page",))

# --- the Phone pages -------------------------------------------------------------------------------------------------------
prefs = env.preferences()
env.settle()
tab = prefs.kioku_phone
check("phone: nine pages in three groups", len(SECTIONS) == 9 and set(GROUP_STARTS) <= set(SECTIONS))
built = {t: tab.page_for(t) for t in (*SECTIONS, *SUBPAGES)}
# (Size, bar_preset, is a shortcut: it sets several of the sizes that have rows of their own under it, -87)
rows = [k for name in tab.widgets if name != "bar_preset" for k in (tab.joined[name][1] - ({"bar_style"} if name.startswith("size_") else set()) if name in tab.joined else {name})]
check("phone: no setting has two rows", len(rows) == len(set(rows)), sorted(k for k in set(rows) if rows.count(k) > 1))
lost = [k for k in kit.config.DEFAULTS if k not in rows and k not in migrate.NO_ROW and k not in (
    "covers", "light_before")]
print("     no row, not in NO_ROW:", lost)
long = [(t, w.text()) for t, page in built.items() for w in page.scroll.widget().findChildren(QLabel)
        if w.objectName() == "kcNote" and len(w.text()) > 175]
check("phone: every explanation is short", not long, long)
tab.changed_all({"keep_awake": False, "awake_review": True})
tab.refresh({"awake_review"})
check("phone: a joined choice shows what its settings say", tab.widgets["awake"].value() == "review", tab.widgets["awake"].value())
tab.widgets["awake"].set_value("review")
name = next(n for n in tab.widgets if "press_shrink" in n)
kit.config.save(dict.fromkeys(name.split("+"), False))
tab.refresh({"press_shrink"})
check("phone: a joined switch is off once all of its settings are", not tab.widgets[name].isChecked())
tab.widgets[name].click()
check("phone: and turns them all on", all(kit.config.settings()[k] for k in name.split("+")))
notes = tab.page_for("Change Notes")
heads = [w.text() for w in notes.scroll.widget().findChildren(QLabel) if w.objectName() == "kcSection" and w.text()]
check("change notes: the newest five", len(heads) == 5 and heads[0].startswith("-141"), heads)
older = tab.page_for("Older Changes")
heads = [w.text() for w in older.scroll.widget().findChildren(QLabel) if w.objectName() == "kcSection" and w.text()]
check("change notes: every older build behind View Older", len(heads) == len(whatsnew.WHATS_NEW) - 5, len(heads))
prefs.close()
quiet("phone", ("FakeMW", "redraw", "adjustHeightToFit", "Page", "MagicMock"))

# --- Review Settings in ☰ -----------------------------------------------------------------------------------------------------
mw.state = "deckBrowser"
menu = reviewmenu.build(mw)
texts = [a.text() for a in menu.actions() if not a.isSeparator()]
check("review settings: text size, the switches, the pages", texts[:2] == ["Larger Text", "Smaller Text"] and "Dark Mode" in texts
      and "Swipe to Grade" in texts and texts[-2:] == ["Gestures…", "Remaining Time…"], texts)
row = next(a for a in menu.actions() if a.text() == "Swipe to Grade")
was = kit.config.on("swipe_grade")
row.trigger()
check("review settings: a switch flips its setting", kit.config.on("swipe_grade") is not was)
row.trigger()
menu.deleteLater()
quiet("review settings", ("FakeMW", "MagicMock"))

# --- the CPU pill ------------------------------------------------------------------------------------------------------------------
kit.config.save({"usage_bar": "cpu", "usage_every": "10", "usage_pill": True})
check("pill: read as often as chosen", choices.every_ms() == 10_000, choices.every_ms())
kit.config.save({"usage_every": "nonsense"})
check("pill: a choice that isn't one falls back", choices.every_ms() == 5_000, choices.every_ms())
kit.config.save({"usage_every": "5"})

# --- Browse on Anki's own Browser ---------------------------------------------------------------------------------------------------------
import browse84  # noqa: E402

b = browse84.opened(env)
table, view = b.table, b.form.tableView
head = view.horizontalHeader()
fit = b._kc_list
check("browse: a list on a phone", fit.listed and head.isHidden() and view.itemDelegate() is fit.list_rows)
check("browse: one column as wide as the view", head.sectionSize(head.logicalIndex(0)) == view.viewport().width())
check("browse: how many, and the sort", b._kc_line.text.text() == "30 cards" and b._kc_line.first.text().endswith("↑"),
      (b._kc_line.text.text(), b._kc_line.first.text()))
order = [table._model.get_card_ids([table._model.index(i, 0)])[0] for i in range(3)]
now = next(r for r in listsort.sorts(b) if r[2])
now[1]()
env.settle()
check("browse: the same sort again turns it round", [table._model.get_card_ids([table._model.index(29 - i, 0)])[0] for i in range(3)] == order)
check("browse: and says so", b._kc_line.first.text().endswith("↓"), b._kc_line.first.text())
due = next(r for r in listsort.sorts(b) if r[0] == "Due")
due[1]()
env.settle()
check("browse: another sort", table._state.sort_column == "cardDue" and [c.name for c in fit.places.columns if c.sorted][0].startswith("Due"))
view.selectRow(4)
env.settle()
check("browse: a tap picks the whole row", table.len_selection() == 1 and len(table.get_selected_card_ids()) == 1)
view.selectAll()
env.settle()
picked = b.form.tableView._kc_choosing.bar.count.text()
check("browse: the count of the picked, over what can be done with them (-138)", b._kc_line.text.text() == "30 cards" and picked == "30 Selected", (b._kc_line.text.text(), picked))
from aqt.browser.table import table as anki_table  # noqa: E402

layouts, keep = {}, anki_table.saveHeader
with mock.patch.object(anki_table, "saveHeader", lambda h, key: (layouts.__setitem__(
        key, [h.sectionSize(h.logicalIndex(i)) for i in range(h.count())]), keep(h, key))):
    table._save_header()
    dict((r[0], r[1]) for r in listsort.modes(b))["Show Notes"]()
    env.settle()
    table._save_header()
check("browse: Cards and Notes each keep their own columns", len(layouts) == 2 and all(
    max(v) < view.viewport().width() - 60 for v in layouts.values()), (layouts, view.viewport().width()))
check("browse: notes from the menu", table.is_notes_mode() and "note" in b._kc_line.text.text(), b._kc_line.text.text())
check("browse: still a list", fit.listed and head.sectionSize(head.logicalIndex(0)) == view.viewport().width())
dict((r[0], r[1]) for r in listsort.modes(b))["Show Cards"]()
env.settle()
table._on_column_toggled(True, "noteTags") if table._model.active_column_index("noteTags") is None else None
env.settle()
check("browse: a column more, still a list", fit.listed and head.sectionSize(head.logicalIndex(0)) == view.viewport().width())
saved = []
with mock.patch("aqt.browser.table.table.saveHeader", lambda h, key: saved.append(max(h.sectionSize(h.logicalIndex(i)) for i in range(h.count())))):
    table._save_header()
check("browse: the table's own widths are what is saved", saved and saved[0] < view.viewport().width() - 60, (saved, view.viewport().width()))
check("browse: and the list is as it was", head.sectionSize(head.logicalIndex(0)) == view.viewport().width())
listfit.NARROW = 300  # (the window here stays as wide as the phone's screen: the limit moves instead)
fit.apply()
check("browse: columns on a wide screen", not fit.listed and not head.isHidden() and b._kc_line.isHidden() and not b._switch.isHidden())
listfit.NARROW = 700
fit.apply()
check("browse: the list again when narrow", fit.listed)
rows = browselist.menu_rows(b)
check("browse: Select All, Sort By, Columns and Cards or Notes in ⋯", rows[0] is b.form.actionSelectAll and rows[1] is None
      and [r[0] for r in rows[2:6]] == ["Sort By", "Columns", "Show Cards", "Show Notes"], rows[:6])

# another theme, and the window's way in
from kioku.custom.bars import covers  # noqa: E402
from kioku.custom.windows import ankiwindows  # noqa: E402

was = b._kc_line.sort.styleSheet()
b._kc_line.sort.setStyleSheet("")
ankiwindows.restyle_all()
check("browse: a theme change reaches the line", b._kc_line.sort.styleSheet() == was)
real_fades, covers._fades_windows = covers._fades_windows, lambda: kit.config.on("page_moves")  # (iOS only)
b.hide()
b._kc_faded = -9.0
b.show()
faded = b.windowOpacity() < .5 or b._kc_faded > 0
QTest.qWait(covers.OPEN_MS + 250)
check("windows: one that opens fades in, and ends opaque", faded and b.windowOpacity() == 1.0, (b._kc_faded, b.windowOpacity()))
kit.config.save({"page_moves": False})
b.hide()
b._kc_faded = -9.0
b.show()
check("windows: at once with Page Transitions off", b._kc_faded == -9.0)
kit.config.save({"page_moves": True})
covers._fades_windows = real_fades
env.settle()

# cards onto a deck
b.showSidebar(True)
env.settle()
target = col.decks.id("Pharmacology")
b.sidebar.refresh()
env.settle()
QTest.qWait(80)
view.clearSelection()
moved = []
with mock.patch("aqt.operations.card.set_card_deck", lambda parent, card_ids, deck_id: moved.append((list(card_ids), deck_id)) or mock.MagicMock()), \
        mock.patch.object(carddrag, "_deck_at", lambda br, pos: (target, None)):
    index = table._model.index(2, 0)
    check("drag: a picked row comes along", carddrag.begin(view, index) and carddrag.active())
    carddrag.move(b.mapToGlobal(QPoint(60, 400)))
    carddrag.drop()
check("drag: dropped on a deck, the card goes there", len(moved) == 1 and len(moved[0][0]) == 1 and moved[0][1] == target, moved)
check("drag: over", not carddrag.active())
b.showSidebar(False)
env.settle()
check("drag: no sidebar, no drag", carddrag.begin(view, table._model.index(1, 0)) is False)
quiet("browse")


# --- on the card's page, with fingers ----------------------------------------------------------------------------------------------------------
async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        mw.web = Page()
        ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("review"), scr.card()), 1)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.wait_for_timeout(500)
        f = screens84.frame_of(pg, "page")
        await f.evaluate("_showQuestion('<div class=card>Question</div>', '', 'card')")
        await pg.wait_for_timeout(350)

        async def sent(start):
            return [m for _w, m in await pg.evaluate("window.__sent") if str(m).startswith(start)]

        async def finger(points, wait=16, end="touchend"):
            await f.evaluate("""async ([points, wait, end]) => {
              const el = document.elementFromPoint(points[0][0], points[0][1]) || document.body;
              const t = (x, y) => new Touch({identifier: 1, target: el, clientX: x, clientY: y});
              const send = (k, x, y) => el.dispatchEvent(new TouchEvent(k, {bubbles: true, cancelable: true,
                touches: k === 'touchend' || k === 'touchcancel' ? [] : [t(x, y)], changedTouches: [t(x, y)]}));
              send('touchstart', ...points[0]);
              for (const q of points.slice(1)) { await new Promise(r => setTimeout(r, wait)); send('touchmove', ...q); }
              await new Promise(r => setTimeout(r, wait));
              send(end, ...points[points.length - 1]);
            }""", [points, wait, end])
            await pg.wait_for_timeout(60)

        line = lambda a, b, y=300: [[a + (b - a) * i / 8, y] for i in range(9)]  # noqa: E731
        await finger(line(100, 260))
        check("page: a swipe before the answer grades nothing", not [m for m in await sent("kc-grade:") if m != "kc-grade:tick"])
        await f.evaluate("_showAnswer('<div class=card>Question<hr id=answer>Answer</div>', 'card')")
        await pg.wait_for_timeout(350)
        for a, b_, want in ((100, 230, "good"), (60, 440, "easy"), (300, 170, "again"), (440, 60, "hard")):
            await finger(line(a, b_))
            got_ = [m for m in await sent("kc-grade:") if m != "kc-grade:tick"]
            check(f"page: a swipe for {want}", got_ and got_[-1] == "kc-grade:" + want, got_)
        n = len([m for m in await sent("kc-grade:") if m != "kc-grade:tick"])
        await finger(line(100, 230) + line(230, 104))
        await finger([[200, 200 + 30 * i] for i in range(9)])
        await finger(line(10, 200))
        await finger(line(100, 230), end="touchcancel")
        check("page: taken back, a scroll, from the edge, or cancelled: nothing", len(
            [m for m in await sent("kc-grade:") if m != "kc-grade:tick"]) == n)
        check("page: the card is back in its place", await f.evaluate("document.getElementById('qa').style.transform") == "")
        # -97: the next side comes while the finger is on the card (auto advance, or a second finger on the bar)
        half = """async side => {
          const el = document.elementFromPoint(100, 300) || document.body;
          const t = x => new Touch({identifier: 1, target: el, clientX: x, clientY: 300});
          const send = (k, x) => el.dispatchEvent(new TouchEvent(k, {bubbles: true, cancelable: true,
            touches: k === 'touchend' ? [] : [t(x)], changedTouches: [t(x)]}));
          send('touchstart', 100); for (let x = 120; x <= 220; x += 20) { send('touchmove', x); }
          (side === 'a' ? _showAnswer : _showQuestion)('<div class=card>Next<hr id=answer>one</div>', '', 'card');
          await new Promise(r => setTimeout(r, 60));
          const moved = document.getElementById('qa').style.transform;
          send('touchmove', 230); send('touchend', 230);
          return moved;
        }"""
        for side in ("a", "q", "a"):
            moved = await f.evaluate(half, side)
            check(f"page: a swipe begun before another side came grades nothing ({side})", moved == "" and len(
                [m for m in await sent("kc-grade:") if m != "kc-grade:tick"]) == n
                and await f.evaluate("document.getElementById('qa').style.transform") == "", moved)
        await pg.wait_for_timeout(350)
        # (the two before the answer and from the edge are the other swipe's, as before)
        check("page: grading isn't also the other swipe", len(await sent("kc-gesture:swipe")) == 2, await sent("kc-gesture:"))
        await finger([[200, 300], [201, 300]], wait=620)
        check("page: a hold asks for the menu", await sent("kc-hold:") == ["kc-hold:menu"], await sent("kc-hold:"))
        # the finger that opened the menu slides on: no grade, no other swipe
        grades = lambda ms: len([m for m in ms if m != "kc-grade:tick"])  # noqa: E731
        n, g = grades(await sent("kc-grade:")), len(await sent("kc-gesture:"))
        await f.evaluate("""async () => {
          const el = document.elementFromPoint(150, 300) || document.body;
          const t = x => new Touch({identifier: 1, target: el, clientX: x, clientY: 300});
          const send = (k, x) => el.dispatchEvent(new TouchEvent(k, {bubbles: true, cancelable: true,
            touches: k === 'touchend' ? [] : [t(x)], changedTouches: [t(x)]}));
          send('touchstart', 150); await new Promise(r => setTimeout(r, 540));
          for (let x = 160; x <= 320; x += 20) { send('touchmove', x); }
          send('touchend', 320);
        }""")
        await pg.wait_for_timeout(60)
        check("page: a hold that slides grades nothing", len(await sent("kc-hold:")) == 2 and
              grades(await sent("kc-grade:")) == n and len(await sent("kc-gesture:")) == g, await sent("kc-"))
        # zoomed in, wider than the screen, or on a panel over the card: the finger moves that instead
        await f.evaluate("Object.defineProperty(visualViewport, 'scale', {value: 2, configurable: true}); visualViewport.dispatchEvent(new Event('resize'))")
        await finger(line(100, 240))
        check("page: zoomed in, a swipe grades nothing and the page can move", grades(await sent("kc-grade:")) == n and
              not await f.evaluate("document.documentElement.classList.contains('kc-sg-a')"))
        await f.evaluate("delete visualViewport.scale; visualViewport.dispatchEvent(new Event('resize'))")
        check("page: zoomed back out, swipes are on again", await f.evaluate("document.documentElement.classList.contains('kc-sg-a')"))
        await f.evaluate("document.getElementById('qa').insertAdjacentHTML('beforeend', '<div id=wide style=\"width:900px;height:4px\"></div>')")
        await finger(line(100, 240))
        check("page: a card wider than the screen: nothing", grades(await sent("kc-grade:")) == n)
        # -130: the class goes with the side's own drawing, by the last answer's width; what this one's is comes a moment later
        sides = """async wide => {
          const has = () => document.documentElement.classList.contains('kc-sg-a'), seen = [], put = document.getElementById('wide');
          _showQuestion('<div class=card>Q</div>', '', 'card'); seen.push(has());
          _showAnswer('<div class=card>Q<hr id=answer>A</div>', '', 'card'); if (put) { put.remove(); }
          if (wide) { document.body.insertAdjacentHTML('beforeend', '<div id=wide style="width:900px;height:4px"></div>'); }
          seen.push(has()); await new Promise(r => setTimeout(r, 200)); seen.push(has());
          return seen;
        }"""
        got = [await f.evaluate(sides, wide) for wide in (False, False, True, True, False)]
        check("page: a finger sideways is the swipe's from the answer's first frame, but on a card wider than the screen",
              got == [[False, True, True], [False, True, True], [False, True, False], [False, False, False], [False, False, True]], got)
        await f.evaluate("document.body.insertAdjacentHTML('beforeend', '<div id=wide></div>')")
        await f.evaluate("document.getElementById('wide').remove(); document.body.insertAdjacentHTML('beforeend', '<div id=panel style=\"position:fixed;left:80px;top:280px;width:200px;height:60px;z-index:9\">panel</div>')")
        await finger(line(100, 240))
        check("page: an add-on's panel: nothing", grades(await sent("kc-grade:")) == n)
        await f.evaluate("document.getElementById('panel').remove()")
        await finger(line(100, 230))
        check("page: and a plain card is graded as before", grades(await sent("kc-grade:")) == n + 1)
        holds = len(await sent("kc-hold:"))
        await finger([[200, 300], [240, 300], [240, 300]], wait=300)
        check("page: a moving finger isn't a hold", len(await sent("kc-hold:")) == holds)
        await f.evaluate("kcBars({top: true, bottom: false, mode: 'top'})")
        await finger([[200, 20], [200, 20]])
        check("page: a tap at the top edge asks for the bar", await sent("kc-bars:") == ["kc-bars:peek"])
        await finger([[200, 300], [200, 300]])
        check("page: a tap on the card doesn't", len(await sent("kc-bars:")) == 1)
        check("page: the handle shows", await f.evaluate("!document.getElementById('kc-peek').hidden"))
        check("page: no script errors", not errs, errs)
        await ctx.close()
        await browser.close()


# --- found by the review of -84 ---------------------------------------------------------------------------------------------
from kioku.custom.bars import darkmode, strip, tone  # noqa: E402,F811
from kioku.custom.decks import deckmenu, pagelook  # noqa: E402,F811

mw.toolbarWeb = Page()
mw.toolbarWeb.parentWidget = lambda: None
strip_dim = mock.patch.object(strip, "dim", lambda *_a: None)
strip_dim.start()
deckmenu._dim(1)
mw.toolbarWeb.sent.clear()
deckmenu._undim("review", "deckBrowser")
check("sheet: the top bar is bright again on another screen", deckmenu._s["dim"] == 0 and "(0)" in mw.toolbarWeb.sent[-1])
deckmenu._undim("deckBrowser", "review")
check("sheet: asked on every change of screen", deckmenu._undim in gui_hooks.state_did_change._hooks)
check("sheet: nothing sent when it already is", len(mw.toolbarWeb.sent) == 1, len(mw.toolbarWeb.sent))
strip_dim.stop()

kit.config.save({"ios_pages": False})
check("deck list: Off is Kioku's own", not pagelook.active())
kit.config.save({"ios_pages": True})
check("deck list: On again is the new one", pagelook.active())

turns = []
mock.patch.object(strip, "refresh_window", lambda *_a: None).start()
with mock.patch.object(tone, "is_night", lambda: True), mock.patch.object(
        darkmode, "set_dark", lambda dark, **_k: turns.append(dark)):
    mw.state = "deckBrowser"
    for s in (False, True):
        kit.config.save({"bar_tint": "slate" if s else "theme", "light_before": None, "tone_on": True, "tone_sun": False, "tone_level": 10})
        tone.apply()
check("shade: a light shade turns Dark Mode off, whatever the bars' color", turns == [False, False], turns)
kit.config.save({"bar_tint": "theme", "tone_level": -1})

counted = []
with mock.patch.object(tone, "sun_level", lambda *a: counted.append(a) or 40):
    kit.config.save({"tone_sun": True})
    tone._s["sun"], tone._s["held"] = (None, -1), 0.0
    for _ in range(50):
        tone.tint({"a": "#ffffff", "b": "#000000"}, False)
check("shade: the sun is worked out once, not for every row", 1 <= len(counted) <= 2, len(counted))
kit.config.save({"tone_sun": False})
tone._s["sun"] = (None, -1)

kit.config.save({"feedback_ticks": False})
for k in ("grade_tick", "flip_tick"):
    kit.config.stored_settings().pop(k, None)
migrate.run()
check("haptics: off before the update, off after", not kit.config.on("grade_tick") and not kit.config.on("flip_tick"))
kit.config.save({"grade_tick": True})
migrate.run()
check("haptics: a later choice stays", kit.config.on("grade_tick"))
kit.config.save({"feedback_ticks": True, "flip_tick": True})
quiet("review of -84")

# --- the deck list: its actions, sent when first needed, and no jQuery UI on a phone ---------------------------------------
from kioku.custom.decks import deckmenu, pagelook  # noqa: E402


async def decks():
    from playwright.async_api import async_playwright

    pagelook._phone = lambda: True
    html = scr.decks()
    check("deck list: without jQuery UI on a phone", "jQuery UI" not in html and len(html) < 260_000, len(html))
    check("deck list: its actions not in the page", "kd-sheet" not in html and "kcDeckFrom" in html)
    pagelook._phone = lambda: False
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("deckBrowser", ""), html), 1)
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.wait_for_timeout(300)
        f = screens84.frame_of(pg, "page")

        async def relay():
            """What Python answers the page's messages with."""
            mw.web.sent.clear()
            for _w, m in await pg.evaluate("window.__sent.splice(0)"):
                if str(m).startswith("kcdk:") and not str(m).startswith("kcdk:dim"):
                    message(m)
                    seen.append(m)
            for js in mw.web.sent:
                await f.evaluate("js => { (0, eval)(js); }", js)

        seen = []
        mw.web = Page()
        deckmenu._s["loaded"] = False
        cdp = await ctx.new_cdp_session(pg)
        box = await (await f.query_selector_all("tr.deck"))[2].bounding_box()
        y = box["y"] + box["height"] / 2

        async def touch(kind, x=0.0):
            await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})

        await touch("touchStart", 330)
        for k in range(1, 12):
            await touch("touchMove", 330 - 18 * k)
            await pg.wait_for_timeout(12)
            await relay()
        await touch("touchEnd")
        await pg.wait_for_timeout(450)
        labels = await f.evaluate("[...document.querySelectorAll('#kd-swipe button')].map(b => b.textContent)")
        check("deck list: the first swipe already opens the row's actions", labels == ["Options", "Rename", "Delete"], labels)
        check("deck list: asked for once", seen == ["kcdk:load"], seen)
        did = await f.evaluate("document.querySelectorAll('tr.deck')[2].id")
        await f.evaluate("document.querySelectorAll('#kd-swipe button')[2].click()")
        with mock.patch.object(deckmenu, "_anki_menu", lambda d: fake_menu()):
            await relay()
            await pg.wait_for_timeout(350)
            check("deck list: Delete asks first", "Delete" in await f.evaluate("(document.getElementById('kd-ask') || {}).textContent || ''"))
            await f.evaluate("document.querySelectorAll('#kd-ask button')[1].click()")
            await pg.wait_for_timeout(300)
            await relay()
            env.settle()
            check("deck list: then it is Anki's own Delete", ran == ["Delete"], ran)
            mw.web.sent.clear()
            check("deck list: a sheet", deckmenu._open(int(did), "sheet") is True)
            check("deck list: the script isn't sent twice", len(mw.web.sent) == 1 and len(mw.web.sent[0]) < 2000, [len(j) for j in mw.web.sent])
            await f.evaluate("js => { (0, eval)(js); }", mw.web.sent[0])
            await pg.wait_for_timeout(450)
            rows_ = await f.evaluate("[...document.querySelectorAll('#kd-sheet button')].map(b => b.textContent)")
            check("deck list: with Anki's actions, Delete last", rows_ == ["Rename", "Options", "Export", "Delete"], rows_)
            await f.evaluate("document.querySelectorAll('#kd-sheet button')[1].click()")
            await pg.wait_for_timeout(300)
            await relay()
            env.settle()
            check("deck list: a tap runs Anki's action, the sheet goes", ran[-1] == "Options"
                  and await f.evaluate("!document.getElementById('kd-over')"), ran)
        check("deck list: no script errors", not errs, errs)
        await ctx.close()
        await browser.close()


ran = []


def fake_menu():
    menu_ = QMenu()
    for text in ("Rename", "Options", "Export", "Delete"):
        menu_.addAction(text).triggered.connect(lambda _c=False, t=text: ran.append(t))
    return menu_


asyncio.run(pages())
asyncio.run(decks())
quiet("pages", ("FakeMW", "MagicMock"))

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
