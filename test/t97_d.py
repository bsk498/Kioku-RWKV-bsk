"""-97, an editor's page made ahead (editorahead.py) and a note nobody has touched not saved (quietsaves.py): Anki's own
AnkiWebPage, MediaServer, Editor and operations on Kioku's own web engine, over a view that writes down what it's told.
Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t97_d.py
"""
import json
import os
import sys
import tempfile
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402

VIEWS = []
DOCS = tempfile.mkdtemp(prefix="t97d-")  # (each run its own: the start guard keeps a file there)


class Config:
    """WebKit's WKWebViewConfiguration."""

    processPool, websiteDataStore, related = "pool", "store", None

    @classmethod
    def alloc(cls):
        return types.SimpleNamespace(init=cls)

    def respondsToSelector_(self, name):
        return True

    def setProcessPool_(self, pool):
        self.processPool = pool

    setWebsiteDataStore_ = setProcessPool_


class WKView:
    """WebKit's WKWebView: its process is that of the one it belongs with."""

    def __init__(self, config):
        self.configuration, self.told = config, []
        self.pid = config.related.pid if config.related is not None else id(self)

    def respondsToSelector_(self, name):
        return True


def send_message(obj, name, *args, **kwargs):
    if name == "_setRelatedWebView:":
        obj.related = args[0]
    elif name == "_webProcessIdentifier":
        return obj.pid
    else:
        obj.told.append(name)


WK = types.SimpleNamespace(WKWebViewConfiguration=Config, SEL=str, prop=getattr, objc_id=object, send_message=send_message)


class View:
    """kioku_platform.WebView as far as a page here asks."""

    def __init__(self):
        self.webview = WKView(WK.WKWebViewConfiguration.alloc().init())
        self._scripts, self.did, self.closed = [], [], 0
        VIEWS.append(self)

    BRIDGE = ""
    prepare_host = set_touchable = staticmethod(lambda *a: None)

    def set_user_scripts(self, scripts):
        self._scripts = list(scripts)

    def load_url(self, url, headers=None):
        self.did.append(("load", url))

    def evaluate(self, js, callback):
        self.did.append(("js", js))
        if callback is not None:
            QTimer.singleShot(0, lambda: callback(None))

    def attach(self, widget):
        self.did.append(("attach", ""))

    def close(self):
        self.closed += 1

    def __getattr__(self, name):
        if name.startswith("_") or name.startswith("on_"):
            raise AttributeError(name)
        return lambda *a, **k: None

    def said(self, *cmds):
        for cmd in cmds:
            self.on_channel_call("py", "cmd", [cmd])

    def loads(self):
        return [x for kind, x in self.did if kind == "load"]

    def scripts(self):
        return [x for kind, x in self.did if kind == "js"]


class Platform(types.ModuleType):
    WebView = View

    def __getattr__(self, name):
        if name.startswith("__") or name.isupper():
            raise AttributeError(name)
        return (lambda *a, **k: DOCS) if name.endswith("_dir") else (lambda *a, **k: None)


sys.modules["kioku_platform"] = Platform("kioku_platform")
paths.fakes(real_aqt=True)
for name in ("kioku", "PyQt6"):
    __import__(name)
app_dir = os.path.join(paths.APP, "app")


def own(name, path):
    """One of Kioku's own modules in place of PyQt6's or of the stand-in."""
    module = sys.modules[name] = types.ModuleType(name)
    module.__file__, module.__package__ = path, name.rpartition(".")[0]
    setattr(sys.modules[module.__package__], name.rpartition(".")[2], module)
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), module.__dict__)
    return module


webengine = own("kioku.webengine", os.path.join(app_dir, "kioku", "webengine.py"))
for name in ("QtWebEngineCore", "QtWebEngineWidgets", "QtWebChannel"):
    own("PyQt6." + name, os.path.join(app_dir, "PyQt6", name + ".py"))

import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env()
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QWidget  # noqa: E402
from aqt import gui_hooks, mediasrv, webview  # noqa: E402
from aqt.editor import EditorMode  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.browse import editorahead as ea, editorpage as ep  # noqa: E402

mw = env.mw
print("AnkiWebPage is", webview.AnkiWebPage.__mro__[1].__module__)

# --- what an editor asks of the main window ------------------------------------------------------------------
from aqt.editor import Editor  # noqa: E402
from aqt.qt import Qt, QGuiApplication  # noqa: E402

server = mediasrv.MediaServer.__new__(mediasrv.MediaServer)
server._legacy_pages, server.getPort = {}, lambda: 9
mw.mediaServer, mw.serverURL, mw.baseHTML = server, lambda: "http://127.0.0.1:9/", lambda: ""
mw.taskman.run_in_background = lambda *a, **k: None
state = {"app": Qt.ApplicationState.ApplicationActive}
QGuiApplication.applicationState = staticmethod(lambda: state["app"])
basic = mw.col.models.by_name("Basic")
many = mw.col.models.copy(basic, add=False)
many["name"] = "Many"
for i in range(3, 13):
    mw.col.models.add_field(many, mw.col.models.new_field(f"F{i}"))
many["flds"][1]["plainText"] = True
mw.col.models.add_dict(many)
many = mw.col.models.by_name("Many")


def note(nt, text):
    n = mw.col.new_note(nt)
    n.fields = [f"{text} {i}" for i in range(len(n.fields))]
    mw.col.add_note(n, 1)
    return n


class Window:
    """Add, Edit or Browse, as far as its editor goes."""

    def __init__(self, mode, a_note, between=lambda: None):
        self.w = QWidget()
        holder = QWidget(self.w)
        self.before = len(VIEWS)
        self.e = Editor(mw, holder, self.w, editor_mode=mode)
        self.e.set_note(a_note)
        between()  # (the page is its editor's, and not yet in the window)
        self.w.resize(393, 700)
        self.w.show()
        QTest.qWait(30)
        self.view = self.e.web.page()._web

    def load(self):
        """WebKit's part of a page that has to be loaded."""
        self.view.on_load_started()
        self.view.said("domDone")
        self.view.on_load_finished(True)
        self.view.said("editorState:0:-1")
        QTest.qWait(1)

    def close(self):
        self.e.cleanup()
        self.w.close()
        self.w.deleteLater()
        QTest.qWait(20)


def ready():
    """The page that is made ahead has gone through all it does."""
    v = ea._plan.ahead.native
    v.on_load_started()
    v.said("domDone")
    v.on_load_finished(True)
    v.said("editorState:0:-1", "key:0:null:", "key:1:null:", "kcEditorReady")
    return v


ea.PAUSE_MS, ep.SHOWN_MS = 500, 200


def wait_ahead():
    for _ in range(200):
        if ea._plan.ahead is not None:
            break
        QTest.qWait(10)
    return ea._plan.ahead


def again():
    """As if an editor had just closed."""
    ea._plan.closed = ea.time.monotonic()
    ea._wait(1)
    QTest.qWait(30)


ADD, EDIT, BROWSE = EditorMode.ADD_CARDS, EditorMode.EDIT_CURRENT, EditorMode.BROWSER

# --- nothing before an editor has been opened, then one page ---------------------------------------------------
gui_hooks.state_did_change("deckBrowser", "startup")
gui_hooks.reviewer_did_show_question(None)
ea._app_state(Qt.ApplicationState.ApplicationActive)
check("nothing is made, and nothing is planned, before an editor was opened in this run",
      ea._plan.ahead is None and ea._plan.timer is None and not VIEWS)
a = Window(ADD, note(basic, "first"))
check("the first editor loads its page as ever", len(a.view.loads()) == 1 and ep.luck.given == 0, a.view.did)
a.load()
order = [x[:22] for x in a.view.scripts()]
check("... and Anki's first script for it is the one relied on", order and a.view.scripts()[0] == ep.SETUP % "add", order)
again()
check("none is made while an editor is open", ea._plan.ahead is None)
a.close()
check("... nor in the moment it closes", ea._plan.ahead is None and ea._plan.timer.isActive())
one = wait_ahead()
check("a page is made a moment after it has closed", one is not None and one.mode == "add" and a.view.closed)
check("... another page than the closed one's, for the same text", one.native is not a.view and
      server.get_page(id(one)) == one.want and "editor.js" in one.want.html)
check("... not to be given yet", not one.usable)
v = ready()
check("... set up like an editor, then given the note type's fields, empty", one.usable and v.scripts()[0] == ep.SETUP % "add"
      and json.loads(v.scripts()[1].split("const a = ")[1].split(";\n")[0])["names"] == ["Front", "Back"], v.scripts())
check("... no note's text or id in what it was told", "first" not in "".join(v.scripts()) and "setNoteId" not in "".join(v.scripts()))

# --- given ------------------------------------------------------------------------------------------------------
n2 = note(many, "second")
b = Window(ADD, n2)
check("the next Add has it", b.view is v and ep.luck.given == 1 and len(VIEWS) == b.before, (ep.luck.given, len(VIEWS), b.before))
check("... loads nothing", len(v.loads()) == 1)
after = v.scripts()[2:]
check("... isn't set up twice, and gets its note", not any(x.startswith("setupEditor") for x in after)
      and sum("setFields(" in x and "second 0" in x for x in after) == 1, [x[:60] for x in after])
kinds = [k for k, _x in v.did]
first = next(i for i, (k, x) in enumerate(v.did) if k == "js" and "second 0" in x)
check("... once it is in its window (Anki's script may ask for the keyboard)", "attach" in kinds and kinds.index("attach") < first)
check("... with the page's own address", any("history.replaceState" in x and f"id={id(b.e.web)}" in x for x in after)
      and server.get_page(id(b.e.web)) is not None)
b.e.web.page()._web.said(f"key:0:{n2.id}:typed")
check("what is typed goes to its editor and note", n2.fields[0] == "typed" and b.e.note is n2)
b.e.web.page()._web.said("key:1:777:stray")
check("... and a message for another note doesn't", n2.fields[1] == "second 1")
b.close()
check("a page that held a note ends with its window, once", v.closed == 1 and ea._plan.ahead is None, v.closed)
check("... and with it the address it was loaded from", server.get_page(id(one)) is None)

# --- not given: another kind, another text, not ready -----------------------------------------------------------
two = wait_ahead()
check("the next one has the last note's type", len(two.fields["names"]) == 12 and two.fields["plain"][1])
v = ready()
c = Window(EDIT, n2)
check("another kind of editor: loaded as ever, in the same view", c.view is v and len(v.loads()) == 2 and ep.luck.missed == 1
      and f"id={id(c.e.web)}" in v.loads()[-1], v.loads())
check("... with its own first script, once the page is there", (ep.SETUP % "current") not in v.scripts())
c.load()
check("... and then its note", v.scripts()[-0:] and [x for x in v.scripts() if x.startswith("setupEditor")][-1] == ep.SETUP % "current"
      and "typed" in "".join(v.scripts()))
c.close()
check("one Edit among Adds: the page is still for Add", wait_ahead().mode == "add")
d = Window(ADD, note(basic, "third"))
check("a page that isn't ready is never given", d.view is VIEWS[-1] and len(d.view.loads()) == 1 and ep.luck.given == 1)
d.load()
d.close()
for i in range(3):
    ep.luck.off = False
    again()
    ea._plan.ahead.made -= ea.SLOW_S + 1
    d = Window(ADD, note(basic, "third"))
    d.load()
    d.close()
    check("... after a long while: counted" if i < 2 else "... three in a row: none any more", ep.luck.useless == i + 1
          and ep.luck.off == (i == 2))
ep.luck.useless, ep.luck.off = 0, False
wait_ahead()
v = ready()


def extra(content, context):
    content.head += "<!-- an add-on's -->"


gui_hooks.webview_will_set_content.append(extra)
e = Window(ADD, note(basic, "fourth"))
check("another text (an add-on's): loaded as ever", len(v.loads()) == 2 and ep.luck.useless == 1 and not ep.luck.off)
e.load()
e.close()
gui_hooks.webview_will_set_content.remove(extra)
three = wait_ahead()
check("... and the next page has that text", "an add-on's" in three.want.html)
ready()
e = Window(ADD, note(basic, "fifth"))
e.load()
e.close()
wait_ahead()
ready()
f = Window(ADD, note(basic, "sixth"))
check("the same text again: given again", ep.luck.given == 2 and ep.luck.useless == 0, ep.luck)
f.close()

# --- let go -------------------------------------------------------------------------------------------------------
wait_ahead()
v = ready()
ea._short()
QTest.qWait(20)
check("iOS short of memory: the page goes", ea._plan.ahead is None and v.closed)
again()
check("... and none is made for a while", ea._plan.ahead is None)
ea._plan.short = None
again()
v = ready()
ea._app_state(Qt.ApplicationState.ApplicationSuspended)
QTest.qWait(20)
check("Kioku in the background: the page goes", ea._plan.ahead is None and v.closed)
state["app"] = Qt.ApplicationState.ApplicationSuspended
again()
check("... none is made there", ea._plan.ahead is None)
ea._app_state(Qt.ApplicationState.ApplicationSuspended)
state["app"] = Qt.ApplicationState.ApplicationActive
ea._app_state(Qt.ApplicationState.ApplicationActive)
for screen in ("overview", "review", "deckBrowser"):
    mw.state = screen
    gui_hooks.state_did_change(screen, "deckBrowser")
QTest.qWait(ea.PAUSE_MS + 60)
check("... nor when it is back, nor on another screen", ea._plan.ahead is None and not ea._plan.timer.isActive())

# --- kept for a while after the last editor, then at rest nothing ---------------------------------------------------
again()
v = ready()
for screen in ("overview", "review", "deckBrowser"):
    mw.state = screen
    gui_hooks.state_did_change(screen, "deckBrowser")
QTest.qWait(ea.PAUSE_MS + 60)
check("other screens: the page stays the one it is", ea._plan.ahead is not None and ea._plan.ahead.native is v and not v.closed)
left = ea._plan.timer.remainingTime()
check("... until ten minutes after the last editor closed", ea._plan.timer.isActive() and 595_000 < left <= 600_001, left)
ea._plan.closed -= ea.KEEP_S
ea._wait(1)
QTest.qWait(30)
check("then it goes, and nothing is planned any more", ea._plan.ahead is None and v.closed and not ea._plan.timer.isActive())

# --- in a review: at a pause -----------------------------------------------------------------------------------------
mw.state = "review"
r = Window(EDIT, note(basic, "reviewed"))
r.load()
r.close()
for _ in range(3):
    QTest.qWait(ea.PAUSE_MS // 2)
    gui_hooks.reviewer_did_show_question(None)
    QTest.qWait(ea.PAUSE_MS // 2)
    gui_hooks.reviewer_did_show_answer(None)
check("cards coming one after the other: not made", ea._plan.ahead is None and ea._plan.timer.isActive())
QTest.qWait(ea.PAUSE_MS + 60)
check("... but at the first pause, for Edit", ea._plan.ahead is not None and ea._plan.ahead.mode == "current")
before = ea._plan.timer.remainingTime()
gui_hooks.reviewer_did_show_question(None)
check("... and cards don't touch it from there on", abs(ea._plan.timer.remainingTime() - before) < 50 and before > 1000)
ea.drop()
mw.state = "deckBrowser"
ea._plan.closed = ea.time.monotonic()
ea._wait(30)
gui_hooks.state_will_change("review", "deckBrowser")
left = ea._plan.timer.remainingTime()
check("a deck tapped soon after Add closed: not while the review opens", left > ea.PAUSE_MS - 50, left)

# --- its process ends ------------------------------------------------------------------------------------------------
again()
v = ready()
v.on_load_started()
QTest.qWait(20)
check("its process ended and it loads again: it goes", ea._plan.ahead is None and v.closed)
again()
check("... and none is made for a while", ea._plan.ahead is None)
ea._plan.short = None
again()
v = ready()
process, ep._process = ep._process, lambda native: 77
check("... and before it does, it isn't given: its process is another", not ea._plan.ahead.usable)
ep._process = process
ahead, given = ea._plan.ahead, ep.luck.given


def ended():
    ep._process = lambda native: 77


b = Window(ADD, note(basic, "during"), between=ended)
check("it ends while the page is being given: nothing is said for it", b.view is v and ep.luck.given == given and ea._plan.short
      and not b.e.web._domDone and not any("during" in x for x in v.scripts()), v.scripts()[2:])
check("... and what Kioku loads again finds the editor's text", server.get_page(id(ahead)) == ahead.want
      and len(v.loads()) == 1 and ahead.want.html == server.get_page(id(b.e.web)).html)
b.load()
check("... then it is set up like any other, with its note", sum(x == ep.SETUP % "add" for x in v.scripts()) == 2
      and "during 0" in "".join(v.scripts()))
QTest.qWait(3 * ep.SHOWN_MS + 60)
check("... and left alone", len(v.loads()) == 1)
b.close()
ep._process, ea._plan.short = process, None
again()
v = ready()
b = Window(ADD, note(basic, "silent"), between=ended)
QTest.qWait(3 * ep.SHOWN_MS + 60)
check("... should nothing load it again: loaded as ever", len(v.loads()) == 2 and f"id={id(b.e.web)}" in v.loads()[-1], v.loads())
b.load()
check("... with its note", "silent 0" in "".join(v.scripts()))
b.close()
ep._process, ea._plan.short = process, None
again()
v = ready()
gui_hooks.theme_did_change()
QTest.qWait(20)
check("another theme: it goes, and its text with it", ea._plan.ahead is None and ea._plan.want is None and v.closed)
g = Window(ADD, note(basic, "seventh"))
g.load()
g.close()
wait_ahead()
v = ready()
gui_hooks.profile_will_close()
QTest.qWait(20)
check("the collection closes: it goes", ea._plan.ahead is None and v.closed)

# --- an add-on's script in it, the switch ------------------------------------------------------------------------
again()
v = ready()
v.said("myaddon:hello")
check("the waiting page says something of its own: not given, and none any more", not ea._plan.ahead.usable and ep.luck.off)
h = Window(ADD, note(basic, "eighth"))
check("... the editor loads its own", h.view is not v and len(h.view.loads()) == 1)
h.load()
h.close()
QTest.qWait(ea.PAUSE_MS + 60)
check("... and no page is made after it", ea._plan.ahead is None)
ep.luck.off = False
again()
v = ready()
custom.config.settings()["editor_ahead"] = False
i = Window(ADD, note(basic, "ninth"))
check("switched off: Anki's own way", i.view is not v and len(i.view.loads()) == 1)
i.load()
i.close()
QTest.qWait(ea.PAUSE_MS + 60)
check("... and no page is made", ea._plan.ahead is None)
custom.config.settings()["editor_ahead"] = True

# --- image occlusion and a note type that's gone -------------------------------------------------------------------
check("a note type that's gone: a page without fields", ea._fields(12345) is None)
mw.col.backend.add_image_occlusion_notetype()
io = next(m for m in mw.col.models.all() if m.get("originalStockKind") == 6)
check("image occlusion: a page without fields", ea._fields(io["id"]) is None, io["name"])

# --- quietsaves.py: a note nobody has touched isn't saved --------------------------------------------------------------
# Anki's own Editor, operations and task queue on a real collection. The worker's steps and the main thread's are made by
# hand, so that every order of events can be tried: typing, taking it back, the page's messages, leaving the field, a save
# that is still running, the note loaded again, another note and back, another operation on the same note, an undo. After each order the collection must have what was typed,
# and every message that changes the note must start its save there and then. DEPTH=6 (a quarter of an hour) for longer orders.
import concurrent.futures  # noqa: E402
import itertools  # noqa: E402

from anki import hooks  # noqa: E402
from anki.collection import OpChanges  # noqa: E402
from aqt import taskman  # noqa: E402
from aqt.operations import CollectionOp  # noqa: E402
from aqt.operations.note import update_note  # noqa: E402


class Worker:
    """The one thread that has the collection, a task at a time."""

    def __init__(self):
        self.tasks = []

    def submit(self, fn):
        future = concurrent.futures.Future()
        self.tasks.append((fn, future))
        return future

    def step(self):
        if self.tasks:
            fn, future = self.tasks.pop(0)
            try:
                future.set_result(fn())
            except Exception as e:  # noqa: BLE001
                future.set_exception(e)


class Tasks(taskman.TaskManager):
    def run_on_main(self, closure):
        self._closures.append(closure)


mw.weakref = lambda: mw
mw.progress.start = mw.progress.finish = mw.update_undo_actions = lambda *a, **k: None
old_tasks, mw.taskman = mw.taskman, Tasks(mw)
worker = mw.taskman._collection_executor = Worker()
main_step = mw.taskman._on_closures_pending
sent = []


class Page:
    """The editor's page: it has the note at once, and says every field once after that."""

    def __init__(self, editor):
        self.e = editor

    def evalWithCallback(self, js, callback):  # noqa: N802
        if "setFields(" in js:
            self.text, self.due = list(self.e.note.fields), [True] * len(self.e.note.fields)
        callback(None)

    def key(self, i, kind="key"):
        self.due[i] = False
        self.e.onBridgeCmd(f"{kind}:{i}:{self.e.note.id}:{self.text[i]}")

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None


ed = Editor.__new__(Editor)
ed.mw, ed.widget, ed.parentWindow, ed.note, ed.addMode, ed.editorMode = mw, QWidget(), QWidget(), None, False, BROWSE
ed.currentField = ed.last_field_index = ed.orig_note_id = ed.card = None
ed.web = page = Page(ed)
first = ["one", "two"]
the_note, neighbour = note(basic, "x"), note(basic, "y")
in_db = lambda: mw.col.db.scalar("select flds from notes where id=?", the_note.id).split("\x1f")  # noqa: E731


def reloads(changes, handler):
    """As Browse and Edit do."""
    if changes.note_text and handler is not ed and ed.note is not None:
        ed.note.load()
        ed.set_note(ed.note)


gui_hooks.operation_did_execute.append(reloads)
started = []
own_update = mw.col.update_note
saves = type(ed)._save_current_note


def settle():
    while worker.tasks or mw.taskman._closures:
        worker.step()
        main_step()


def other():
    """Somebody else's operation on the same note, its other field."""
    def op(col):
        n = col.get_note(the_note.id)
        n.fields[1] = "other"
        return col.update_note(n)
    CollectionOp(mw, op).run_in_background()


def there_and_back():
    """Another row of Browse and the first one again: the page says first what it has not said yet."""
    for i in range(2):
        if page.due[i]:
            page.key(i)
    ed.set_note(mw.col.get_note(neighbour.id))
    ed.set_note(mw.col.get_note(the_note.id))


def undo():
    CollectionOp(mw, lambda col: col.undo()).failure(lambda e: None).run_in_background()  # (nothing to undo: no matter)


def play(order, quiet):
    """One order of events; what is in the collection at its end, and how often a change waited for its save."""
    settle()
    ed.note = None
    custom.config.settings()["quiet_saves"] = quiet
    mw.col.db.execute("update notes set flds=?, tags='' where id=?", "\x1f".join(first), the_note.id)  # (no undo either)
    ed.set_note(mw.col.get_note(the_note.id))
    late = 0
    for event in order:
        if event == "T":  # typed; and once more: taken back
            page.text[0] = "typed" if page.text[0] != "typed" else first[0]
            page.due[0] = True
        elif event in "KkB":
            i = int(event == "k")
            if event == "B" or page.due[i]:
                before, queued = ed.note.fields[i], len(worker.tasks)
                page.key(i, "blur" if event == "B" else "key")
                late += ed.note.fields[i] != before and len(worker.tasks) == queued
        elif event == "W":
            worker.step()
        elif event == "M":
            main_step()
        elif event == "L":
            ed.loadNote()
        elif event == "N":
            there_and_back()
        elif event == "O":
            other()
        elif event == "U":
            undo()
    for i in range(2):  # the pause after the last key, or the window closing
        if page.due[i]:
            page.key(i)
    settle()
    return in_db(), list(page.text), late


depth = int(os.environ.get("DEPTH", "4"))
QTest.qWait(1)
wrong, waited, n = [], 0, 0
# (WM first: what the collection has is known when the typing begins)
for order in (begun + "".join(x) for begun in ("", "WM") for x in itertools.product("TKkBWML", repeat=depth)):
    there, typed, late = play(order, True)
    n += 1
    waited += late
    if there != typed:
        wrong.append((order, there, typed))
check(f"nobody else at the note, all {n} orders of {depth} events: the collection has what was typed", not wrong, wrong[:5])
check("... and every change is saved at the message that brings it", waited == 0, waited)

# With others at the note no single right result exists: what comes out depends on when the worker gets to it. So for the
# same events, all results there can be (nothing, one task, or all of them done between two events) are compared.
strange, n = [], 0
gaps = list(itertools.product(("", "W", "WMWMWMWMWM"), repeat=min(max(depth - 3, 2), 3)))
for events in itertools.product("TKkBOUN", repeat=min(max(depth - 2, 3), 4)):
    if not {"O", "U", "N"} & set(events):
        continue
    found = ({}, {})
    for steps in gaps:
        order = "".join(a + b for a, b in itertools.zip_longest(events, steps, fillvalue=""))
        for quiet in (False, True):
            there, _typed, late = play(order, quiet)
            found[quiet].setdefault(tuple(there), order)
            waited += quiet and late
            n += 1
    for there in set(found[True]) - set(found[False]):
        strange.append(("".join(events), found[True][there], there, sorted(found[False])))
check(f"with other operations on it, undo and other notes, {n} runs: no result that can't come without it", not strange, strange[:4])
check("... and there too each change is saved at its message", waited == 0, waited)

runs = []
own_run = type(update_note(parent=mw, note=the_note)).run_in_background


def counted(self, **kwargs):
    runs.append(1)
    return own_run(self, **kwargs)


type(update_note(parent=mw, note=the_note)).run_in_background = counted
big = note(many, "big")
for quiet in (False, True):
    custom.config.settings()["quiet_saves"] = quiet
    settle()
    ed.set_note(mw.col.get_note(big.id))
    settle()
    runs.clear()
    for i in range(len(big.fields)):
        page.key(i)
    looks = len(worker.tasks) - len(runs)
    settle()
    if not quiet:
        check("twelve fields untouched: Anki saves twelve times and looks for duplicates twelve times", (len(runs), looks) == (12, 12),
              (len(runs), looks))
    else:
        check("... now not once", (len(runs), looks) == (0, 0), (len(runs), looks))
ed.set_note(mw.col.get_note(big.id))
runs.clear()
page.key(0)
check("a message that comes before the collection has answered: saved as ever", len(runs) == 1)
settle()


def saved(what, change, want):
    ed.set_note(mw.col.get_note(big.id))
    settle()
    runs.clear()
    change()
    ok = len(runs) >= 1
    settle()
    n = mw.col.get_note(big.id)
    check(what, ok and want(n), (len(runs), n.fields[:3], n.tags))


def typed(i, text):
    def go():
        page.text[i] = text
        page.key(i)
    return go


saved("a field emptied: saved", typed(3, ""), lambda n: n.fields[3] == "")
saved("... and <br> alone, which Anki takes for empty, in a field with text", typed(2, "<br>"), lambda n: n.fields[2] == "")
saved("one letter in the last field: saved", typed(11, "big 11x"), lambda n: n.fields[11] == "big 11x")
saved("a space at the end: saved", typed(1, "big 1 "), lambda n: n.fields[1] == "big 1 ")
saved("tags: saved", lambda: ed.onBridgeCmd('saveTags:["a","b::c"]'), lambda n: n.tags == ["a", "b::c"])
saved("tags taken away: saved", lambda: ed.onBridgeCmd("saveTags:[]"), lambda n: n.tags == [])


def by_an_addon():
    ed.note.fields[4] = "set by an add-on"
    ed.loadNote()
    settle()
    runs.clear()
    page.key(0)


saved("a field an add-on set in the editor's note, saved by the page's next message as ever", by_an_addon,
      lambda n: n.fields[4] == "set by an add-on")
ed.set_note(mw.col.get_note(big.id))
settle()
mw.col.models.set_sort_index(many, 1)
gui_hooks.operation_did_execute(OpChanges(notetype=True), None)
runs.clear()
page.key(0)
check("after an operation that changed anything (here a note type): saved as ever until the note is loaded again", len(runs) == 1)
settle()
hooks.note_will_flush.append(stamp := lambda n: None)
ed.set_note(mw.col.get_note(big.id))
settle()
runs.clear()
page.key(0)
check("an add-on that is told of each note that is saved: saved as ever", len(runs) == 1)
settle()
hooks.note_will_flush.remove(stamp)
custom.config.settings()["quiet_saves"] = False
ed.set_note(mw.col.get_note(big.id))
settle()
runs.clear()
page.key(0)
check("switched off: Anki's own way", len(runs) == 1)
settle()
custom.config.settings()["quiet_saves"] = True

# Redo: Anki's needless saves threw it away
ed.set_note(mw.col.get_note(big.id))
settle()
typed(0, "again")()
settle()
undo()
settle()
for i in range(12):
    page.key(i)
settle()
check("after an undo the note's own messages leave Redo alone", mw.col.undo_status().redo != "", mw.col.undo_status())
type(update_note(parent=mw, note=the_note)).run_in_background = own_run
gui_hooks.operation_did_execute.remove(reloads)
ed.note, mw.taskman = None, old_tasks

# --- with the other parts of -97 that wrap the same classes: windows in the top bar's process, each load by its name ----------
try:
    from kioku.custom.core import loads
    from kioku.custom.system import pagescripts, webshare
except ImportError:
    print("webshare.py and loads.py aren't in this copy")
else:
    WK.WebView, WK._views = View, {}
    sys.modules["kioku_platform.webview"] = WK
    top = WKView(Config())
    mw.toolbarWeb = types.SimpleNamespace(page=lambda: types.SimpleNamespace(_web=types.SimpleNamespace(webview=top)))
    webshare._wk, webshare.SHARING.works = WK, True
    webshare._patch_view()
    webshare._patch_page()
    loads.install()
    pagescripts._patch_scripts(View, str)
    ep.luck.off = False
    j = Window(ADD, note(basic, "tenth"))
    check("together: the first editor's page is in the top bar's process", j.view.webview.pid == top.pid and len(j.view.loads()) == 1)
    j.load()
    j.close()
    QTest.qWait(20)
    check("... closed for good, once", j.view.webview.told == ["_close"], j.view.webview.told)
    page = wait_ahead()
    v = ready()
    check("... and so is the page made ahead", page.usable and v.webview.pid == top.pid
          and len(v.loads()) == 1 and not webshare._asked)
    before = len(VIEWS)
    k = Window(ADD, note(basic, "eleventh"))
    check("... the next editor has it, no other view is made and none is asked for", k.view is v and len(VIEWS) == before
          and not webshare._asked and len(v.loads()) == 1 and "eleventh 0" in "".join(v.scripts()))
    other = View()
    check("... a web view made after it has a process of its own", other.webview.pid != top.pid)
    k.close()
    QTest.qWait(20)
    check("... it is closed for good, once", v.closed == 1 and v.webview.told == ["_close"], (v.closed, v.webview.told))
    wait_ahead()
    v = ready()
    m = Window(EDIT, note(basic, "twelfth"))
    check("... another kind: loaded in it, from the server", m.view is v and len(v.loads()) == 2
          and f"id={id(m.e.web)}" in v.loads()[-1])
    m.load()
    check("... with its note", "twelfth 0" in "".join(v.scripts()))
    m.close()
    wait_ahead()
    v = ready()
    v.on_load_started()  # (Kioku's reload once iOS has ended the process)
    QTest.qWait(30)
    check("... its process ended while it waited: gone, closed for good", ea._plan.ahead is None and v.webview.told == ["_close"])
    ea._plan.short = None
    again()
    v = ready()
    o = Window(ADD, note(basic, "thirteenth"))
    v.on_load_started()
    v.said("domDone")
    v.on_load_finished(True)
    check("... ended while an editor has it: that editor's page loads again, nothing else is touched", o.e.web.page()._web is v
          and not v.closed and o.e.note is not None)
    o.close()

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
