"""Show Answer without asking the page (speed 9), against the fork's own
_getTypedAnswer / _onTypedAnswer."""
import sys, types

import paths

paths.fakes()
import aqt
import aqt.reviewer as rv
from kioku import custom
from kioku.custom.system import pagescripts

meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta), state="review")


class Web:
    def __init__(self):
        self.asked = []
        self.reply = "typed text"

    def evalWithCallback(self, js, cb):
        self.asked.append(js)
        self.pending = cb  # the page answers later, as on the phone


def make(type_correct=None):
    r = rv.Reviewer(aqt.mw)
    r.web = Web()
    r.card = types.SimpleNamespace(id=42)
    r.state = "question"
    r.typeCorrect = type_correct
    return r


stock = rv.Reviewer._getTypedAnswer
pagescripts._patch_typed_answer()
assert rv.Reviewer._getTypedAnswer is not stock
pagescripts._patch_typed_answer()  # twice: no double wrap
assert not hasattr(rv.Reviewer._getTypedAnswer.__wrapped__, "_kc_by")

# 1. no type-in field: answered at once, the page isn't asked
r = make()
r._getTypedAnswer()
assert r.web.asked == [], r.web.asked
assert r.calls == [("_showAnswer", "")], r.calls
assert "evalWithCallback" not in r.web.__dict__
print("no field: shown at once, 0 scripts sent, typedAnswer == ''")

# the same result as Anki's own path gives when the page answers null
r0 = make()
stock(r0)
assert r0.web.asked == ["getTypedAnswer();"] and r0.calls == []
r0.web.pending(None)
assert r0.calls == r.calls and r0.typedAnswer == r.typedAnswer
print("same state as stock after the page's null:", r0.calls)

# 2. a type-in field: the page is asked as before
r = make("expected")
r._getTypedAnswer()
assert r.web.asked == ["getTypedAnswer();"] and r.calls == []
r.web.pending("typed text")
assert r.calls == [("_showAnswer", "typed text")]
print("type-in field: page asked, typed text kept")

# 3. Anki's guards still decide
r = make()
r._review_actions_blocked = True
r._getTypedAnswer()
assert r.calls == [] and r.web.asked == []
r = make()
r._question_rendered = False
r._getTypedAnswer()
assert r.calls == [] and r.web.asked == []
r = make()
r._qa_transition_active = True
r._getTypedAnswer()
assert r.calls == []
print("blocked / not yet drawn / in transition: nothing happens, as stock")

# 4. switched off: stock path
meta[custom.config.KEY] = {"speed": False}
r = make()
r._getTypedAnswer()
assert r.web.asked == ["getTypedAnswer();"] and r.calls == []
meta[custom.config.KEY] = {"enabled": False}
r = make()
r._getTypedAnswer()
assert r.web.asked == ["getTypedAnswer();"]
meta[custom.config.KEY] = {}
print("Responsive UI or all changes off: stock path")

# 5. the stand-in never stays on the web view, even if Anki's method raises
r = make()
boom = rv.Reviewer._showAnswer
rv.Reviewer._showAnswer = lambda self: (_ for _ in ()).throw(RuntimeError("x"))
try:
    r._getTypedAnswer()
    raise SystemExit("expected the error to pass through")
except RuntimeError:
    pass
finally:
    rv.Reviewer._showAnswer = boom
assert "evalWithCallback" not in r.web.__dict__
# other scripts with a callback still go to the page while it's in place
r = make()
seen = []
orig = r.web.evalWithCallback
def other(self_):
    self_.web.evalWithCallback("somethingElse();", seen.append)
rv.Reviewer._showAnswer = other
try:
    r._getTypedAnswer()
finally:
    rv.Reviewer._showAnswer = boom
assert r.web.asked == ["somethingElse();"]
print("clean-up after an error; other scripts still reach the page")
print("OK")
