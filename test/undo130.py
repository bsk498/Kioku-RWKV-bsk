"""The bench of t130_undo.py and t130_undo_more.py: Settings as the web page with real taps, Anki's side its real collection,
Undo on the controller as `press()`. Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "addons")]
import web94  # noqa: E402

import aqt.preferences  # noqa: E402


class Saving:
    """aqt.operations.collection.set_preferences, at once; or by `waiting.pop()()`, as Anki's is on its own thread."""

    waiting = None

    def __init__(self, *, parent, preferences):
        self.preferences = preferences

    def success(self, then):
        self.then = then
        return self

    def run_in_background(self, **_k):
        def run():
            changes = col.set_preferences(self.preferences)
            self.then(changes)
            ended(changes)

        run() if Saving.waiting is None else Saving.waiting.append(run)


aqt.preferences.set_preferences = lambda **kwargs: Saving(**kwargs)  # (before the kit puts its own around it)
web94.FakeWeb.motion = "reduce"
b = web94.Bench(settings={"bar_style": "capsule", "app_icon": "kioku"})
import aqt  # noqa: E402
import aqt.utils  # noqa: E402
from anki.decks import DeckId  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication  # noqa: E402
from aqt.theme import Theme, theme_manager  # noqa: E402
from aqt.undo import UndoActionsInfo  # noqa: E402

_mw, aqt.mw = aqt.mw, None  # (imported without Anki, it doesn't start)
import rt_rwkv  # noqa: E402

aqt.mw = _mw
from kioku import gamepad  # noqa: E402

from kioku.custom.settings import undo  # noqa: E402

mw, col = aqt.mw, aqt.mw.col
app = QApplication.instance()
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- Anki's side: an operation ends as aqt.operations has it -----------------------------------------------------------
def update_undo_actions():
    gui_hooks.undo_state_did_change(UndoActionsInfo.from_undo_status(col.undo_status()))


mw.update_undo_actions, mw._background_op_count = update_undo_actions, 0


def ended(changes, handler=None):
    update_undo_actions()
    gui_hooks.operation_did_execute(getattr(changes, "changes", changes), handler)
    return changes


def ankis_undo():
    ankis.append(col.undo_status().undo)
    out = col.undo()
    gui_hooks.state_did_undo(out)
    ended(out)


said, ankis = [], []
aqt.utils.tooltip = lambda msg, *a, **k: said.append((msg.replace("\u2068", "").replace("\u2069", ""), k.get("parent")))
mw.undo = ankis_undo
mw.set_theme = lambda theme: (mw.pm.set_theme(theme), setattr(theme_manager, "night_mode", theme == Theme.DARK),
                              gui_hooks.theme_did_change())
actions = gamepad.Actions()
target, gamepad._target_window = gamepad._target_window, lambda: front[0]
front = [mw]
undo.forget()


def press():
    """Undo on the controller: what was said, and what Anki's Undo took back."""
    said.clear(), ankis.clear()
    actions.run("undo")
    b.pump()
    return [m for m, _p in said], list(ankis)


def later():
    """More than the two seconds in which the same row again is one change."""
    for one in undo._s.order:
        if isinstance(one, undo.Change):
            one.at -= 5


def deck(name):
    return DeckId(ended(col.decks.add_normal_deck_with_name(name)).id)


def done():
    print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
    sys.stdout.flush()
    os._exit(1 if failed else 0)
