"""-43: Anki's own windows at phone size with the kit on (ankiwindows.py),
in the ui39 stand-in, with a few decks and notes. Saves an image of each.

    python3 ui43.py OUT [light|dark] [names...]     (names: see NAMES at the end)

Also imported by t43.py for its window makers (run with sys.argv = ["x", OUT,
theme, "none"] to make nothing). Needs KIOKU_APP and KIOKU_REAL;
UI39_SCREEN/UI39_SAFE for other screen sizes."""
import os, sys, traceback, types
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39
from aqt.qt import QApplication, QDialog, QWidget, QTimer

out = sys.argv[1]
night = len(sys.argv) > 2 and sys.argv[2] == "dark"
only = set(sys.argv[3:])
tag = "dark" if night else "light"
env = ui39.Env(night=night)
mw = env.mw
col = mw.col
import aqt
from anki.collection import Collection

# some content: a few decks and notes
if not col.decks.by_name("Animal Biology Lectures::Cardiology"):
    for name in ["Animal Biology Lectures::Cardiology", "Animal Biology Lectures::Pulmonology", "Ancient Greek Verbs", "Skills::Foundations", "Archive"]:
        col.decks.id(name)
    nt = col.models.by_name("Basic")
    did = col.decks.id("Animal Biology Lectures::Cardiology")
    for i in range(30):
        n = col.new_note(nt)
        n["Front"] = f"Most common cause of {['AF', 'HF', 'MI', 'AS', 'HCM'][i % 5]} case {i}?"
        n["Back"] = f"Answer {i}"
        col.add_note(n, did)
mw.col = col
mw.reset = mw.requireReset = lambda *a, **k: None
mw.onRefreshTimer = lambda *a, **k: None
mw.moveToState = lambda *a, **k: None
mw.deckBrowser = types.SimpleNamespace(refresh=lambda: None, show=lambda: None)
mw.reviewer = types.SimpleNamespace(card=None, cleanup=lambda: None)
mw.update_undo_actions = lambda *a, **k: None
mw.undo_actions_info = lambda: types.SimpleNamespace(undo=None, redo=None, show_redo=False, undo_text="Undo", redo_text="Redo", can_undo=False, can_redo=False)
mw.web = types.SimpleNamespace(setFocus=lambda: None)
mw.app = QApplication.instance()
for _n in ("on_toggle_full_screen", "onDeckConf", "onStudyDeck", "onCram", "onOpenBackup", "onEmptyCards",
           "on_focus_did_change", "toggle_bars", "onEditCurrent", "onAddCard", "onBrowse"):
    setattr(mw, _n, lambda *a, **k: None)
from aqt.qt import QAction, QMenu
mw.form.actionFullScreen = QAction(mw)
mw.form.actionUndo = QAction(mw); mw.form.actionRedo = QAction(mw)
mw.form.menuEdit = QMenu(mw)
mw.toolbar = types.SimpleNamespace(update_sync_status=lambda: None, draw=lambda: None)
mw.addonManager = types.SimpleNamespace(getConfig=lambda *a: None, writeConfig=lambda *a: None)
mw.pm.profile.setdefault("browserState", None)
_orig_exec = QDialog.exec
def _missing(self, name):
    if name.startswith(("on", "toggle", "handle", "maybe", "update", "garbage")):
        return lambda *a, **k: None
    if name == "baseHTML":
        return lambda *a, **k: ""
    from unittest.mock import MagicMock
    print("mw stand-in for", name)
    m = MagicMock(); setattr(self, name, m); return m
type(mw).__getattr__ = _missing
import aqt.flags, aqt.editor
mw.flags = aqt.flags.FlagManager(mw)
from unittest.mock import MagicMock as _MM
mw.mediaServer = _MM()
class _EditorWeb(ui39.WebStub):
    def __init__(self, parent=None, editor=None, *a, **k):
        super().__init__(parent)
        self.editor = editor
aqt.editor.EditorWebView = _EditorWeb
QDialog.exec = lambda self: (self.show(), 0)[1]
os.makedirs(out, exist_ok=True)


def shot(w, name):
    if only and name not in only:
        return
    try:
        w.show()
        env.settle(10)
        top = w.window()
        env.shot(top, f"{tag}-{name}", out)
        print("ok", name, top.geometry().getRect())
    except Exception:
        print("FAIL", name); traceback.print_exc()
    finally:
        try:
            w.window().close() if hasattr(w, "window") else w.close()
        except Exception:
            pass
        env.settle()


def attempt(name, make):
    if only and name not in only:
        return
    try:
        w = make()
    except Exception:
        print("FAIL make", name); traceback.print_exc(limit=4); return
    if w is not None:
        shot(w, name)

did = col.decks.id("Animal Biology Lectures::Cardiology")
col.decks.select(did)

def custom_study():
    from aqt.customstudy import CustomStudy
    import aqt.customstudy as cs
    orig = QDialog.exec
    w = CustomStudy.__new__(CustomStudy)
    QDialog.__init__(w, mw)
    w.mw = mw; w.deck_id = did; w.card_count = 50
    from aqt.forms import customstudy as form
    w.form = form.Ui_Dialog(); w.form.setupUi(w)
    from anki.scheduler_pb2 import CustomStudyDefaultsResponse as R
    w.defaults = R(extend_new=10, extend_review=50, available_new=120, available_review=430,
                   available_new_in_children=0, available_review_in_children=0,
                   tags=[R.Tag(name="cardiology"), R.Tag(name="high-yield"), R.Tag(name="qbank")])
    w.setupSignals(); w.form.radioNew.click()
    return w

def study_deck():
    from aqt.studydeck import StudyDeck
    return StudyDeck(mw, names=lambda: sorted(d.name for d in col.decks.all_names_and_ids()), accept="Choose", title="Choose Deck", parent=mw, dyn=True)

def get_text():
    from aqt.utils import GetTextDialog
    d = GetTextDialog(mw, "New deck name:", default="", title="Add Deck")
    return d

def export():
    from aqt.import_export.exporting import ExportDialog
    return ExportDialog(mw)

def models():
    from aqt.models import Models
    from anki.models import NotetypeNameIdUseCount as U
    m = Models(mw, mw, fromMain=True)
    m.updateModelsList([U(id=1, name="Basic", use_count=30), U(id=2, name="Basic (and reversed card)", use_count=0),
                        U(id=3, name="Cloze", use_count=1204), U(id=4, name="AnKing Overhaul", use_count=12045)])
    return m

def fields():
    from aqt.fields import FieldDialog
    return FieldDialog(mw, col.models.by_name("Basic"), parent=mw)

def filtered():
    from aqt.filtered_deck import FilteredDeckConfigDialog
    from anki.decks import DeckId
    return FilteredDeckConfigDialog(mw, deck_id=DeckId(0))

def browser():
    from aqt.browser import Browser
    return Browser(mw)

def addcards():
    from aqt.addcards import AddCards
    return AddCards(mw)

def profiles():
    from aqt.forms import profiles as pf
    d = QDialog(mw); f = pf.Ui_MainWindow(); f.setupUi(d)
    f.profiles.addItems(["User 1", "Alexandra"])
    return d

def deckdesc():
    from aqt.deckdescription import DeckDescriptionDialog
    return DeckDescriptionDialog(mw)

def find_replace():
    from aqt.browser.find_and_replace import FindAndReplaceDialog
    return FindAndReplaceDialog(mw, mw=mw, note_ids=[])

def taglimit():
    from aqt.taglimit import TagLimit
    from anki.scheduler_pb2 import CustomStudyDefaultsResponse as R
    tags = [R.Tag(name=n, include=(i % 3 == 0), exclude=(i == 4)) for i, n in enumerate(
        ["#AK_Step1_v12::Cardio", "#AK_Step2_v12::Pulm", "Latin::HighYield", "cardiology", "leech", "marked", "qbank::q1234"])]
    return TagLimit(mw, tags, lambda a, b: None)

def reposition():
    import aqt.forms
    d = QDialog(mw); f = aqt.forms.reposition.Ui_Dialog(); f.setupUi(d); d._form = f
    f.label.setText("Queue top: 1\nQueue bottom: 120")
    return d

NAMES = names = {"taglimit": taglimit, "reposition": reposition, "custom-study": custom_study, "study-deck": study_deck, "get-text": get_text, "export": export,
         "models": models, "fields": fields, "filtered": filtered, "browser": browser, "addcards": addcards,
         "profiles": profiles, "deckdesc": deckdesc, "find-replace": find_replace}
for n, f in names.items():
    attempt(n, f)
