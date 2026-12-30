"""pace.py: the review session line, and its wrappers working together with
speed.py's direct Show Answer in either order."""
import sys, types, logging, importlib

import paths

paths.fakes()
import aqt
import aqt.reviewer as rv
from aqt import gui_hooks
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.system import pagescripts
from kioku.custom.usage import pace

meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta), state="review")
custom.core.start._backend_ready = True  # after_backend runs at once

lines = []
class Catch(logging.Handler):
    def emit(self, record): lines.append(record.getMessage())
logging.getLogger("kioku.custom.usage.pace").addHandler(Catch())
logging.getLogger("kioku.custom.usage.pace").setLevel(logging.INFO)

clock = [1000.0]
pace.time = types.SimpleNamespace(monotonic=lambda: clock[0], process_time=lambda: clock[0] * 0.25)

class Web:
    def __init__(self): self.asked = []
    def evalWithCallback(self, js, cb): self.asked.append(js); cb(None)

def by(fn):
    """What the kit has put around it, the outermost first."""
    found = []
    while fn is not None:
        found.append(getattr(fn, "_kc_by", ""))
        fn = getattr(fn, "__wrapped__", None)
    return "\n".join(found)


def reviewer():
    r = rv.Reviewer(aqt.mw); r.web = Web(); r.card = types.SimpleNamespace(id=1); r.state = "question"
    return r

stock_typed = rv.Reviewer._getTypedAnswer
# speed first, then pace (the kit's order)
pagescripts._patch_typed_answer()
pace.install()
assert by(rv.Reviewer._getTypedAnswer).count(".pace.") == by(rv.Reviewer._getTypedAnswer).count(".pagescripts.") == 1
before = rv.Reviewer._getTypedAnswer
pagescripts._patch_typed_answer(); pace._patch()
assert rv.Reviewer._getTypedAnswer is before, "no second wrapping"

# a session of three cards
gui_hooks.state_did_change("review", "overview")
r = reviewer()
gui_hooks.reviewer_did_show_question(r.card)
for i, (show, nxt) in enumerate(((0.05, 0.20), (0.07, 0.30), (0.30, 1.90))):
    clock[0] += 5                      # reading the card
    r.state = "question"; r.calls.clear()
    r._getTypedAnswer()                # Show Answer
    assert r.calls == [("_showAnswer", "")] and r.web.asked == [], (r.calls, r.web.asked)
    r._getTypedAnswer()                # an impatient second tap doesn't restart the clock
    clock[0] += show
    r.state = "answer"; gui_hooks.reviewer_did_show_answer(r.card)
    clock[0] += 2
    r._answerCard(3)
    clock[0] += 0.01; r._answerCard(3)   # a double press
    gui_hooks.reviewer_did_answer_card(r, r.card, 3)
    clock[0] += nxt - 0.01
    r.state = "question"; gui_hooks.reviewer_did_show_question(r.card)
clock[0] += 3
gui_hooks.state_did_change("overview", "review")
assert len(lines) == 1, lines
print(lines[0])
assert lines[0].startswith("review: 3 cards in 0.4 min; next card 0.30 s after an answer (9 in 10 within 1.90 s, slowest 1.90 s); "
                           "answer shown after 0.07 s (slowest 0.30 s); Kioku used 25 % of one core"), lines[0]

# a pause (a dialog open for minutes) isn't counted as lag; no cards: no line
lines.clear()
gui_hooks.state_did_change("review", "deckBrowser")
r = reviewer(); r.state = "answer"
r._answerCard(2); clock[0] += 400; gui_hooks.reviewer_did_show_question(r.card)
gui_hooks.state_did_change("deckBrowser", "review")
assert lines == [], lines
# the kit switched off: nothing measured
meta[custom.config.KEY] = {"enabled": False}
gui_hooks.state_did_change("review", "deckBrowser")
assert pace._session is None
gui_hooks.state_did_change("deckBrowser", "review")
meta[custom.config.KEY] = {}
print("pause ignored, empty session silent, kit off: nothing measured")

# the other order: pace first, then speed
rv.Reviewer._getTypedAnswer = stock_typed
pace._patch()
pagescripts._patch_typed_answer()
f = rv.Reviewer._getTypedAnswer
assert by(f).count(".pace.") == by(f).count(".pagescripts.") == 1
pace._patch(); pagescripts._patch_typed_answer()
assert rv.Reviewer._getTypedAnswer is f
r = reviewer(); r._getTypedAnswer()
assert r.calls == [("_showAnswer", "")] and r.web.asked == []
print("either order: one wrapper each, direct answer still works")
print("OK")
