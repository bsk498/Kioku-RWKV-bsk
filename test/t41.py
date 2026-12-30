"""-41: the review limit count read in the background (the fork's real Reviewer and
rwkv_review_potential_label), and the bars' own height. Needs KIOKU_APP and
KIOKU_REAL."""
import os
import sys
import types
from concurrent.futures import Future

import paths

paths.fakes(real_aqt=True)
import anki.lang

anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication

app = QApplication.instance() or QApplication(["t41"])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
custom.config.DEFAULTS["ios_pages"] = False  # (the redesigned pages keep that bar closed)
from kioku.custom.review import limitlabel

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


class Db:
    def execute(self, *a):
        pass

    def commit(self):
        pass


pm = types.SimpleNamespace(meta={custom.config.KEY: {}}, db=Db(), _pickle=lambda m: b"")


class Progress:  # -123: a read begins a moment after the label asked for it
    def __init__(self):
        self.timers = []

    def single_shot(self, ms, func, requires_collection=True):
        self.timers.append((ms, func))

    def pass_time(self):
        timers, self.timers = self.timers, []
        for _ms, func in timers:
            func()
        return len(timers)


class TaskMan:
    def __init__(self):
        self.pending = []

    def run_in_background(self, task, on_done=None, uses_collection=True, **kw):
        self.pending.append((task, on_done))

    def run(self):
        mw.progress.pass_time()
        while self.pending:
            task, done = self.pending.pop(0)
            f = Future()
            f.set_result(task())
            done(f)


tree = {"total": 40, "calls": 0}


class Sched:
    day_cutoff = 10**10

    def deck_due_tree(self, did):
        tree["calls"] += 1
        return types.SimpleNamespace(review_uncapped_including_children=tree["total"])


col = types.SimpleNamespace(conf={"dueCounts": True}, sched=Sched(),
                            decks=types.SimpleNamespace(get_current_id=lambda: 1))
evals = []
mw = types.SimpleNamespace(pm=pm, app=app, state="review", col=col, taskman=TaskMan(), progress=Progress())
aqt.mw = mw
custom.core.start._backend_ready = True
custom.config._cache = None

from aqt.reviewer import Reviewer
from aqt import gui_hooks

fork = Reviewer._review_limit_label
limitlabel._patch()
check("patched", Reviewer._review_limit_label is not fork)
reviewer = types.SimpleNamespace(mw=mw, state="question", _review_card_generation=1,
                                 bottom=types.SimpleNamespace(web=types.SimpleNamespace(eval=evals.append)))
mw.reviewer = reviewer
queued = types.SimpleNamespace(rwkv_review_headroom=None, rwkv_waiting_review_count=0)


def label(count):
    return Reviewer._review_limit_label(reviewer, count, queued)


def original(count):
    return fork(reviewer, count, queued)


gui_hooks.state_did_change(  "review", "overview")
tree["calls"] = 0
first = label(12)
check("first count: nothing yet, and no read while others still need the collection (-123)", first == ("", "")
      and tree["calls"] == 0 and not mw.taskman.pending)
label(12)
check("…one read in the background, a moment later", mw.progress.timers[0][0] >= 200 and mw.progress.pass_time() == 1
      and len(mw.taskman.pending) == 1)
mw.taskman.run()
check("…then the page is given the label", evals and "(/40)" in evals[-1], evals[-1:])
check("same label as the fork's own", label(12) == original(12))
tree["calls"] = 0
# four more cards, each a review answered: the total follows without reading the tree
for gen, count in ((2, 11), (3, 10), (4, 9), (5, 8)):
    card = types.SimpleNamespace(queue=2)
    gui_hooks.reviewer_will_answer_card((True, 3), reviewer, card)
    tree["total"] -= 1
    reviewer._review_card_generation = gen
    got = label(count)
    want = fork(reviewer, count, queued)
    check(f"card {gen}: same as the fork", got == want, (got, want))
check("no tree read on the main thread for those cards", tree["calls"] == 4, tree["calls"])  # the fork's own calls
check("no read yet after 4 cards", not mw.taskman.pending and not mw.progress.timers)
# a learning card answered: the total stays; the 5th card since the last read reads again
card = types.SimpleNamespace(queue=1)
gui_hooks.reviewer_will_answer_card((True, 3), reviewer, card)
reviewer._review_card_generation = 6
check("learning card: total kept", label(8) == fork(reviewer, 8, queued))
check("a background read every 5 cards", mw.progress.pass_time() == 1 and len(mw.taskman.pending) == 1)
evals.clear()
mw.taskman.run()
check("read agrees: nothing corrected", evals == [], evals)
# siblings buried elsewhere: the next read corrects the page
tree["total"] -= 2
limitlabel._due.cards = limitlabel.EVERY
reviewer._review_card_generation = 7
label(8)
evals.clear()
mw.taskman.run()
check("a read with another number corrects the label on the page", evals and "(/34)" in evals[-1], evals)
check("…once", len(evals) == 1, evals)
check("…and then shows it", label(8) == fork(reviewer, 8, queued))
# undo: read again
gui_hooks.state_did_undo(None)
reviewer._review_card_generation = 8
check("after an undo: read again", label(8) == ("", "") and mw.progress.pass_time() == 1 and len(mw.taskman.pending) == 1)
mw.taskman.run()
limitlabel.forget()
label(8)
mw.state = "overview"
check("the review left before the read began: none", mw.progress.pass_time() == 1 and not mw.taskman.pending)
mw.state = "review"
label(8)
reviewer.state = "answer"
check("the card turned before the read began: none, so that nothing waits for it", mw.progress.pass_time() == 1 and not mw.taskman.pending)
reviewer.state = "question"
label(8)
mw.taskman.run()
# two undos in a row: the second card's label asks while the first one's read is still about to begin
limitlabel.forget()
reviewer._review_card_generation += 1
label(8)
limitlabel.forget()
reviewer._review_card_generation += 1
empty = label(8)
mw.taskman.run()
check("two undos at once: the second card's count comes too", empty == ("", "") and label(8)[1] != "" and label(8) == original(8), (empty, label(8), original(8)))
# RWKV's own label is untouched
q2 = types.SimpleNamespace(rwkv_review_headroom=5, rwkv_waiting_review_count=0)
check("RWKV's (≤N) label as before", Reviewer._review_limit_label(reviewer, 8, q2) == fork(reviewer, 8, q2))
# no limit hiding reviews: no label
tree["total"] = 8
limitlabel.forget()
label(8)
mw.taskman.run()
check("no limit: no label", label(8) == ("", "") == original(8))
# off: the fork's method
pm.meta[custom.config.KEY] = {"quick_limit_label": False}
custom.config._cache = None
tree["calls"] = 0
label(8)
check("off: the fork reads the tree itself", tree["calls"] == 1)
pm.meta[custom.config.KEY] = {}
custom.config._cache = None

# ---- the bar page's own height --------------------------------------------------------------
from kioku.custom.bars import deckbar
from kioku.custom.core import assets, pages
from aqt.overview import OverviewBottomBar
from aqt.reviewer import ReviewerBottomBar


class BarWeb:
    def __init__(self, h):
        self.h = h

    def height(self):
        return self.h

    def setFixedHeight(self, h):
        self.h = h


mw.state = "overview"
mw.bottomWeb = BarWeb(89)
ctx = OverviewBottomBar.__new__(OverviewBottomBar)
pages.listen("kcbarh", deckbar._said, *deckbar.PAGES)
got = pages._hear((False, None), "kcbarh:73", ctx)
check("overview bar takes its page's height at once", mw.bottomWeb.h == 73 and got == (True, None))
check("other messages passed on", pages._hear((False, None), "opts", ctx) == (False, None))
check("review bar's messages untouched",
      pages._hear((False, None), "kcbarh:20", ReviewerBottomBar.__new__(ReviewerBottomBar)) == (False, None))
mw.state = "deckBrowser"
pages._hear((False, None), "kcbarh:40", ctx)
check("a late message from the overview's page doesn't size the deck list's bar", mw.bottomWeb.h == 73)
pm.meta[custom.config.KEY] = {"empty_bars": ["overview"]}
custom.config._cache = None
mw.state = "overview"
pages._hear((False, None), "kcbarh:40", ctx)
check("a bar kept closed stays closed", mw.bottomWeb.h == 73)
pm.meta[custom.config.KEY] = {}
custom.config._cache = None
check("the page script is in the overview's and deck list's bars only",
      "kcbarh:" in assets.script("bars/deckbar_size.js") and "OverviewBottomBar" in deckbar.PAGES)

print(f"{N[0] - len(FAILS)} of {N[0]} checks")
print("t41:", "ok" if not FAILS else "FAILED")
sys.exit(1 if FAILS else 0)
