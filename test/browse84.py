"""Anki's real Browser on ui39's window (its engine, table and sidebar; a stand-in for the editor's web
page), for t84_more.py and for pictures:

    python3 browse84.py OUT [light|dark] [setting=value ...]
"""
import os
import sys
import types
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def opened(env):  # noqa: ANN001
    from aqt.browser.browser import Browser
    from aqt.qt import QLabel, Qt, QVBoxLayout

    mw = env.mw

    class Editor:
        note = card = None
        web = tags = mock.MagicMock()

        def call_after_note_saved(self, callback, keepFocus=False):  # noqa: ANN001, N803
            callback()

        def __getattr__(self, _name):  # noqa: ANN001
            return mock.MagicMock()

    def editor(b):  # noqa: ANN001
        b.editor = Editor()
        label = QLabel("(editor)")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        box = QVBoxLayout(b.form.fieldsArea)  # (as Anki's Editor has its page there)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(label)

    def missing(_self, name):  # noqa: ANN001
        if name[0] != "_" and name not in ("taskman", "requireReset", "app"):
            return mock.MagicMock()
        raise AttributeError(name)

    Browser.setupEditor = editor
    type(mw).__getattr__ = missing
    mw.fullscreen = False
    mw.progress.start = mw.progress.finish = lambda *a, **k: None
    mw.undo = mw.redo = mw.reset = mw.on_toggle_full_screen = lambda *a, **k: None
    mw.undo_actions_info = lambda: types.SimpleNamespace(undo_text="Undo", redo_text="Redo", can_undo=False,
                                                         can_redo=False, show_redo=False)
    b = Browser(mw)
    env.settle()
    b.search_for("")
    env.settle()
    env.settle()
    return b


def _fill(col):  # noqa: ANN001
    asked = ["What is the first-line drug for stable angina?", "Mechanism of action of digoxin",
             "Which murmur is heard best at the apex?", "Enzyme deficient in phenylketonuria", "Beck's triad",
             "Antidote for heparin", "What does Kussmaul's sign mean, and in which conditions is it seen most often?"]
    decks = [col.decks.id(n) for n in ("Medicine::Cardiology", "Medicine::Pharmacology", "Biochemistry")]
    kind = col.models.by_name("Basic") or col.models.all()[0]
    for i in range(60):
        n = col.new_note(kind)
        n.fields[0], n.fields[1] = asked[i % 7], f"Answer {i}"
        if i % 9 == 0:
            n.tags = ["marked"]
        col.add_note(n, decks[i % 3])
    cards = col.find_cards("")
    col.set_user_flag_for_cards(1, cards[2:4])
    for c in cards[5:7]:
        col.db.execute("update cards set queue=-1 where id=?", c)


if __name__ == "__main__":
    out, night = sys.argv[1], sys.argv[2:3] == ["dark"]
    extra = dict(a.split("=") for a in sys.argv[2:] if "=" in a)
    sys.argv = [sys.argv[0]]
    import ui39

    env_ = ui39.Env(night=night)
    from kioku.custom.config import save

    save({k: {"True": True, "False": False}.get(v, v) for k, v in extra.items()})
    _fill(env_.mw.col)
    b_ = opened(env_)
    env_.shot(b_, ("dark" if night else "light") + "".join(extra.values()) + "-browse", out)
