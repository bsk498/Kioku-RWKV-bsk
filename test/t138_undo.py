"""-138: in a review, "Card suspended.", "1 card buried." and "2 cards deleted." come as the capsule with Undo (review/undotoast.py,
ui/toast.py), in Anki's words, whether or not the capsule after answers is on; Undo takes back that very step while it is the newest;
the last card of a deck: the message goes on over the next screen, with Undo in it.

Anki's real main window and engine (main135); the capsule itself in the browser. Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import asyncio
import json
import os
import re
import sys
import time
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main135  # noqa: E402
import paths  # noqa: E402

import aqt.utils  # noqa: E402

# Kioku has Anki's tooltip() call one of its own, before the kit goes in (kioku/patches.py)
aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip", aqt.utils.tooltip.__defaults__)
aqt.utils._kioku_fit_tooltip = lambda _label: None


def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
    _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821


aqt.utils.tooltip.__code__ = _tooltip.__code__
aqt.utils.current_window.__code__ = (lambda: aqt.mw).__code__  # (as Kioku has it: the review goes on after an operation)
mw = main135.start({"undo_toast": True})
col, reviewer = mw.col, mw.reviewer

from anki.consts import QUEUE_TYPE_SUSPENDED  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.operations import CollectionOp  # noqa: E402
from aqt.qt import QApplication, QEvent, QMouseEvent, QPointF, Qt  # noqa: E402
from aqt.utils import tooltip, tr  # noqa: E402

from kioku import gamepad  # noqa: E402
from kioku.custom import config  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.input import gestures  # noqa: E402
from kioku.custom.review import undotoast  # noqa: E402
from kioku.custom.ui import toast  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


def plain(text):
    return re.sub("[\u2068\u2069]", "", text)


def settle(until=lambda: False, seconds=6):
    main135.wait(.05)
    return main135.wait(seconds, lambda: main135.idle(mw) and until())


kind = col.models.by_name("Basic (and reversed card)")


def deck(name, notes):
    did = col.decks.id(name)
    for n in range(notes):
        note = col.new_note(kind)
        note["Front"], note["Back"] = f"{name} {n}", f"back {n}"
        col.add_note(note, did)
    return did


def study(did):
    if mw.state == "review":
        mw.moveToState("deckBrowser")
        settle(lambda: mw.state == "deckBrowser")
    col.decks.select(did)
    mw.moveToState("review")
    if not settle(lambda: mw.state == "review" and reviewer.card is not None):
        raise RuntimeError("no card")


def capsules():
    """What the card's page was told to show since this was last asked."""
    js, mw.web.evals[:] = "\n".join(mw.web.evals), []
    return [json.loads(m) for m in re.findall(r"kcUndoToast\((\{.*?\})\);", js)]


def message():
    label = aqt.utils._tooltipLabel
    return plain(label.text()) if isinstance(label, toast.Toast) and label.isVisible() else ""


def tap():
    from pageparts import say

    say("kc-undo", reviewer)


# --- each of them, wherever it comes from ----------------------------------------------------------------------------------
study(deck("Rivers", 12))
ALL = {
    "Suspend Card": (lambda: reviewer.suspend_current_card(), "Card suspended."),
    "Suspend Note": (lambda: reviewer.suspend_current_note(), "Note suspended."),
    "Bury Card": (lambda: reviewer.bury_current_card(), "1 card buried."),
    "Bury Note": (lambda: reviewer.bury_current_note(), "2 cards buried."),
    "Delete Note": (lambda: reviewer.delete_current_note(), "2 cards deleted."),
    "a swipe": (lambda: gestures._do(reviewer, "bury"), "1 card buried."),
    "the controller": (lambda: gamepad.Actions().run("suspend-card"), "Card suspended."),
}
for switch in (True, False):
    config.save({"undo_toast": switch})
    for name, (act, words) in ALL.items():
        capsules()
        card, queues = reviewer.card.id, col.db.list("select queue from cards order by id")
        act()
        settle(lambda: reviewer.card is not None and reviewer.card.id != card)
        got = capsules()
        where = f"{name}, the capsule after answers {'on' if switch else 'off'}"
        check(f"{where}: the capsule, in Anki's words, with Undo and no Edit", len(got) == 1 and plain(got[0]["name"]) == words
              and got[0]["undo"] == "Undo" and got[0]["plain"] is True and "edit" not in got[0] and message() == "", got, message())
        changed = col.db.list("select queue from cards order by id") != queues
        tap()
        settle(lambda: col.db.list("select queue from cards order by id") == queues)
        check("... Undo takes back that", changed and col.db.list("select queue from cards order by id") == queues, changed)
        check("... and Anki says so", message().endswith("undone"), message())
config.save({"undo_toast": True})

# --- only while it is the newest ---------------------------------------------------------------------------------------------------
def suspended():
    return col.db.list("select id from cards where queue = ?", QUEUE_TYPE_SUSPENDED)


reviewer.suspend_current_card()
settle(lambda: len(suspended()) == 1)
gone = suspended()
check("the capsule is up", undotoast._up and capsules())
reviewer.set_flag_on_current_card(2)
settle(lambda: col.get_card(reviewer.card.id).user_flag() == 2)
hidden = any("kcUndoHide" in js for js in mw.web.evals)
tap()
settle(seconds=.5)
check("the next card flagged: the capsule goes, and a tap that was on its way does nothing", hidden and suspended() == gone
      and col.get_card(reviewer.card.id).user_flag() == 2, hidden, suspended())
reviewer.suspend_current_card()
settle(lambda: len(suspended()) == 2)
reviewer.suspend_current_card()
settle(lambda: len(suspended()) == 3)
old = undotoast._done._replace(number=undotoast._done.number - 1)
undotoast._take_back(old)
settle(seconds=.4)
check("two in a row: the first one's Undo is not the second's", len(suspended()) == 3)
undotoast._take_back(undotoast._done)
settle(lambda: len(suspended()) == 2)
check("... which has its own", len(suspended()) == 2)

reviewer.suspend_current_card()
settle(lambda: len(suspended()) == 3)
col.set_config("an add-on's", 1)
tap()
settle(lambda: len(suspended()) == 2, 2)
check("a setting was written meanwhile, which Anki doesn't undo: Undo still takes back the card", len(suspended()) == 2, suspended())
reviewer.suspend_current_card()
settle(lambda: len(suspended()) == 3)
col.set_config("an add-on's", 2)
more = [c for c in col.find_cards("deck:Rivers -is:suspended") if c != reviewer.card.id][:1]
CollectionOp(mw, lambda c: (c.sched.suspend_cards(more), time.sleep(.3))[0]).run_in_background()
time.sleep(.15)
tap()
settle(seconds=.6)
check("... but not what is newer and has the same name, though Anki hasn't told of it yet", len(suspended()) == 4, suspended())
tap()
settle(seconds=.4)
check("... nor once it has", len(suspended()) == 4, suspended())
col.sched.unsuspend_cards([c for c in suspended() if c not in gone])

capsules()
gui_hooks.reviewer_did_answer_card(reviewer, reviewer.card, 3)  # (the bench's page doesn't draw, so no button answers)
got = capsules()
check("an answer's capsule is as it was", len(got) == 1 and got[0]["name"] == "Good" and got[0]["edit"] == "Edit" and "plain" not in got[0], got)
check("... and is an answer's again", undotoast._done is None and undotoast._up)

for text, there in ((plain(tr.studying_card_suspended()) + " Not", False), ("Marked", False)):
    aqt.utils.closeTooltip()
    capsules()
    tooltip(text)
    check(f"any other message ({text}) is one as before", message() == text and not capsules(), message())
aqt.utils.closeTooltip()
capsules()
col.set_config("x", 1, undoable=True)
tooltip(tr.studying_card_suspended())
check("Anki's words when something else is newer: a message without Undo", message() == "Card suspended." and not capsules(), message())

# --- the settings -----------------------------------------------------------------------------------------------------------------------
said = []
for key in ("ios_toasts", "enabled"):
    config.save({key: False})
    aqt.utils.closeTooltip()
    capsules()
    reviewer.bury_current_card()
    settle(seconds=1)
    label = aqt.utils._tooltipLabel
    check(f"{key} off: Anki's own message, no capsule", label is not None and not isinstance(label, toast.Toast) and not capsules(), label)
    config.save({key: True})
aqt.utils.closeTooltip()

# --- the last card of a deck ------------------------------------------------------------------------------------------------------------


def click(label, x):
    at = QPointF(x, label.height() / 2)
    for what in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        QApplication.sendEvent(label, QMouseEvent(what, at, label.mapToGlobal(at), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                                                  Qt.KeyboardModifier.NoModifier))


one = deck("Lakes", 1)
cards = col.find_cards("deck:Lakes")
for night in (False, True):
    study(one)
    aqt.utils.closeTooltip()
    reviewer.suspend_current_note()
    settle(lambda: mw.state == "overview")
    label = aqt.utils._tooltipLabel
    check("the last cards of a deck suspended: the review ends, and the message stays, with Undo", mw.state == "overview"
          and "Note suspended." in message() and ">Undo<" in message(), mw.state, message())
    if night:
        click(label, 40)
        settle(seconds=.4)
        check("... a tap beside Undo closes it", message() == "" and all(col.get_card(c).queue == QUEUE_TYPE_SUSPENDED for c in cards), message())
        col.sched.unsuspend_cards(cards)
        continue
    click(label, label.width() - toast.SHADOW - toast.PAD_X - 8)
    settle(lambda: col.get_card(cards[0]).queue != QUEUE_TYPE_SUSPENDED)
    check("... a tap on it brings them back", all(col.get_card(c).queue != QUEUE_TYPE_SUSPENDED for c in cards), message())
deck("Rivers::Long", 1)
study(one)
QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # (the timers of Anki's own messages above: they would close this one)
reviewer.suspend_current_note()
settle(lambda: mw.state == "overview")
mw.moveToState("deckBrowser")
settle(lambda: mw.state == "deckBrowser")
mw.deckBrowser._collapse(col.decks.id("Rivers"))
settle(seconds=.3)
label, up = aqt.utils._tooltipLabel, message()
if up:
    click(label, label.width() - toast.SHADOW - toast.PAD_X - 8)
settle(lambda: col.get_card(cards[0]).queue != QUEUE_TYPE_SUSPENDED, 2)
check("... on the deck list, where a deck was folded meanwhile: Undo still brings them back", ">Undo<" in up
      and all(col.get_card(c).queue != QUEUE_TYPE_SUSPENDED for c in cards), up)
col.sched.unsuspend_cards(cards)
study(one)
reviewer.suspend_current_card()
settle(lambda: reviewer.card is not None and len(suspended()) == 3, 3)
undotoast._done = undotoast._done._replace(until=0)
aqt.utils.closeTooltip()
mw.moveToState("deckBrowser")
settle(lambda: mw.state == "deckBrowser")
check("left by hand once it has gone by itself: it doesn't come back", message() == "", message())
study(one)
gui_hooks.reviewer_did_answer_card(reviewer, reviewer.card, 4)
mw.moveToState("overview")
settle(lambda: mw.state == "overview")
check("the last card answered: no message, as before", message() == "" and not undotoast._up, message())

# --- in another language -------------------------------------------------------------------------------------------------------------------
for step, words in ((tr.studying_suspend, tr.studying_card_suspended), (tr.studying_suspend, tr.studying_note_suspended)):
    check(f"found by Anki's own words ({plain(words())})", undotoast._step_of(str(words())) == str(step()))
for n in (1, 2, 5):
    check(f"... with a number in them ({n})", undotoast._step_of(str(tr.studying_cards_buried(count=n))) == str(tr.studying_bury())
          and undotoast._step_of(str(tr.browsing_cards_deleted(count=n))) == str(tr.studying_delete_note()))

# --- the capsule in the page ---------------------------------------------------------------------------------------------------------------
PAGE = """<!doctype html><meta name=viewport content="width=device-width"><body class="card%s">%s<div id=qa>river</div>
<script>window.sent = []; window.pycmd = m => sent.push(m);</script>"""
SEEN = """() => { const t = document.getElementById("kc-undo"), show = e => { const r = e.getBoundingClientRect(); return r.width > 0; };
  const u = t.querySelector(".kc-undo"), b = getComputedStyle(u, "::before"), r = u.getBoundingClientRect(), box = t.getBoundingClientRect();
  return {on: t.classList.contains("kc-on"), text: t.innerText.trim().split(/\\s*\\n\\s*/), dot: show(t.querySelector(".kc-dot")), edit: show(t.querySelector(".kc-edit")),
    ivl: show(t.querySelector(".kc-ivl")), high: r.height - 2 * parseFloat(b.top), box: [box.left, box.right, box.height], gap: r.left - t.querySelector(".kc-name").getBoundingClientRect().right}; }"""


async def page():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        tab = await browser.new_page(viewport={"width": 462, "height": 700})
        for night in (False, True):
            head = assets.style("review/undotoast.css") + assets.script("review/undotoast.js")
            await tab.set_content(PAGE % (" night-mode" if night else "", head))
            plain_ = {"name": "2 cards deleted.", "plain": True, "undo": "Undo", "ms": 60000}
            graded = {"name": "Good", "ivl": "10m", "color": "#34c759", "edit": "Edit", "undo": "Undo", "ms": 60000}
            await tab.evaluate("i => kcUndoToast(i)", graded)
            before = await tab.evaluate(SEEN)
            await tab.evaluate("i => kcUndoToast(i)", plain_)
            await tab.wait_for_timeout(250)
            now = await tab.evaluate(SEEN)
            check(f"the page{', dark' if night else ''}: Anki's words and Undo alone", now["on"] and now["text"] == ["2 cards deleted.", "Undo"]
                  and not (now["dot"] or now["edit"] or now["ivl"]), now)
            check("... in the middle, as high as an answer's, Undo 44 points high for a finger", abs(now["box"][0] + now["box"][1] - 462) < 1
                  and now["box"][2] == before["box"][2] and now["high"] >= 44, now)
            await tab.click("#kc-undo .kc-undo")
            check("... a tap on Undo is told, and it goes", await tab.evaluate("sent.filter(m => m === 'kc-undo').length") == 1
                  and not (await tab.evaluate(SEEN))["on"])
            await tab.evaluate("i => kcUndoToast(i)", graded)
            now = await tab.evaluate(SEEN)
            check("... an answer's after it is whole again", now["text"] == ["Good", "10m", "Edit", "Undo"] and now["dot"], now)
        await browser.close()


asyncio.run(page())
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
