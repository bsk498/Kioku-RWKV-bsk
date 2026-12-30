"""The new patches against the RWKV fork's real classes (its own aqt and anki
Python from the app, imported here with PyQt6 and a stock Linux engine)."""
import os, sys, types, logging

import paths

paths.fakes(real_aqt=True)

import anki.lang
anki.lang.set_lang("en_US")           # what aqt.setupLangAndBackend does first
import aqt
assert aqt.__file__.startswith(paths.REAL), aqt.__file__
import aqt.addons, aqt.deckbrowser, aqt.overview, aqt.reviewer, aqt.toolbar, aqt.sound, aqt.theme
from aqt import gui_hooks
from aqt.reviewer import Reviewer

from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import compat
from kioku.custom.system import pagescripts, recover, speed
from kioku.custom.usage import pace

meta = {custom.config.KEY: {}}
aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta=meta), state="review")
custom.core.start._backend_ready = True

# 1. every Anki patch point the kit names exists in the fork
logging.disable(logging.CRITICAL)
problems = compat.check()
logging.disable(logging.NOTSET)
anki_side = [p for p in problems if not p.startswith(("kioku", "prelude", "aqt.utils._kioku", "waitress"))]
assert anki_side == [], anki_side
print("compat, Anki side: all found (Kioku side not checked here:", len(problems) - len(anki_side), "stand-in gaps)")

# 2. the wrappers go onto the real classes, once
stock_typed, stock_answer, stock_load = Reviewer._getTypedAnswer, Reviewer._answerCard, aqt.addons.AddonManager.loadAddons
pagescripts._patch_typed_answer(); speed._patch_addons(); pace._patch()
pagescripts._patch_typed_answer(); speed._patch_addons(); pace._patch()
f = Reviewer._getTypedAnswer
assert f is not stock_typed and ".pace." in f._kc_by and ".pagescripts." in f.__wrapped__._kc_by and f.__wrapped__.__wrapped__ is stock_typed
assert Reviewer._answerCard.__wrapped__ is stock_answer
assert ".speed." in aqt.addons.AddonManager.loadAddons._kc_by
print("wrapped once each: _getTypedAnswer (pace over speed), _answerCard, AddonManager.loadAddons")

# 3. the real _getTypedAnswer through the wrappers, on a stand-in reviewer
class Web:
    def __init__(self): self.asked = []
    def evalWithCallback(self, js, cb): self.asked.append(js); self.cb = cb
def reviewer(type_correct=None):
    shown = []
    r = types.SimpleNamespace(web=Web(), card=types.SimpleNamespace(id=5), state="question", typeCorrect=type_correct,
                              typedAnswer=None, _question_rendered=True, _question_update_id=3, shown=shown, mw=aqt.mw)
    for name in ("_review_actions_are_blocked", "_current_question_is_rendered", "_onTypedAnswer"):
        setattr(r, name, types.MethodType(getattr(Reviewer, name), r))
    r._showAnswer = lambda: shown.append(r.typedAnswer)
    return r
r = reviewer()
Reviewer._getTypedAnswer(r)
assert r.shown == [""] and r.web.asked == []
r = reviewer("expected")
Reviewer._getTypedAnswer(r)
assert r.shown == [] and r.web.asked == ["getTypedAnswer();"]
r.web.cb("abc"); assert r.shown == ["abc"]
print("real fork code: no field -> shown at once; field -> page asked")

# 4. what recover.py calls exists with the shapes it expects
import inspect
assert list(inspect.signature(aqt.deckbrowser.DeckBrowser._DeckBrowser__renderPage).parameters) == ["self", "offset"]
assert list(inspect.signature(Reviewer._render_answer).parameters) == ["self"]
assert list(inspect.signature(Reviewer._showQuestion).parameters) == ["self"]
assert list(inspect.signature(aqt.overview.Overview._renderPage).parameters) == ["self"]
assert list(inspect.signature(aqt.overview.Overview._renderBottom).parameters) == ["self"]
assert "buf" in inspect.signature(aqt.toolbar.Toolbar.draw).parameters
assert callable(aqt.theme.theme_manager.body_classes_for_card_ord)
assert "play_tags" not in vars(aqt.sound.av_player) and callable(aqt.sound.av_player.play_tags)
with recover._muted():
    assert aqt.sound.av_player.play_tags(["x"]) is None and "play_tags" in vars(aqt.sound.av_player)
assert "play_tags" not in vars(aqt.sound.av_player)
src = inspect.getsource(Reviewer._redraw_current_card)
assert "_render_answer" in src and "_showQuestion" in src   # Anki's own redraw uses the same two
print("recover's calls: present, right arguments; sound muted and restored on the real player")

# 5. the hooks used exist and take our functions
for name in ("reviewer_did_show_answer", "reviewer_did_show_question", "reviewer_did_answer_card",
             "state_did_change", "webview_will_set_content", "main_window_did_init", "profile_did_open"):
    assert hasattr(gui_hooks, name), name
recover.install(); pace.install()
assert recover._start in gui_hooks.main_window_did_init._hooks
assert pace._on_state in gui_hooks.state_did_change._hooks
print("hooks registered")
print("OK")
