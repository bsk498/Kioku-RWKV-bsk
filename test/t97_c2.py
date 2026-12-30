"""-97: an open editor (Add, Edit, the lower half of Browse) whose page's process iOS ended (recover.py): Anki's own
Editor, note and collection on Kioku's own web engine, over a view that writes down what it is told. The page comes back
with Anki's first scripts, once, and then the note as it was typed; nothing is saved, no key is there twice. That the
page then shows it was seen on the rig. Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t97_c2.py
"""
import itertools
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
from PyQt6.QtCore import QTimer  # noqa: E402

IDS = itertools.count(100)


class View:
    """kioku_platform.WebView as far as a page here asks."""

    BRIDGE = ""
    prepare_host = set_touchable = staticmethod(lambda *a: None)

    def __init__(self):
        self.did, self._scripts = [], []
        self.webview = types.SimpleNamespace(ptr=types.SimpleNamespace(value=next(IDS)),
                                             reload=lambda: self.did.append(("reload", "")))

    def set_user_scripts(self, scripts):
        self._scripts = list(scripts)

    def load_url(self, url, headers=None):
        self.did.append(("load", url))

    def evaluate(self, js, callback):
        self.did.append(("js", js))
        if callback is not None:
            QTimer.singleShot(0, lambda: callback(None))

    def __getattr__(self, name):
        if name.startswith("_") or name.startswith("on_"):
            raise AttributeError(name)
        return lambda *a, **k: None

    def said(self, *cmds):
        for cmd in cmds:
            self.on_channel_call("py", "cmd", [cmd])

    def loaded(self):
        """WebKit's part: the page is there."""
        self.on_load_started()
        self.said("domDone")
        self.on_load_finished(True)
        QTest.qWait(5)


class Platform(types.ModuleType):
    WebView = View

    def __getattr__(self, name):
        if name.startswith("__") or name.isupper():
            raise AttributeError(name)
        return (lambda *a, **k: ui39._DOCS) if name.endswith("_dir") else (lambda *a, **k: None)


sys.modules["kioku_platform"] = Platform("kioku_platform")
paths.fakes(real_aqt=True)
for name in ("kioku", "PyQt6"):
    __import__(name)
APP = os.path.join(paths.APP, "app")


def own(name, path):
    """One of Kioku's own modules in place of PyQt6's or of the stand-in."""
    module = sys.modules[name] = types.ModuleType(name)
    module.__file__, module.__package__ = path, name.rpartition(".")[0]
    setattr(sys.modules[module.__package__], name.rpartition(".")[2], module)
    exec(compile(open(path, encoding="utf-8").read(), path, "exec"), module.__dict__)
    return module


own("kioku.webengine", os.path.join(APP, "kioku", "webengine.py"))
for name in ("QtWebEngineCore", "QtWebEngineWidgets", "QtWebChannel"):
    own("PyQt6." + name, os.path.join(APP, "PyQt6", name + ".py"))

import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env()
from PyQt6.QtTest import QTest  # noqa: E402
from aqt import editor_legacy, gui_hooks, mediasrv  # noqa: E402
from aqt.editor import Editor, EditorMode  # noqa: E402
from aqt.qt import QGuiApplication, QKeySequence, QShortcut, Qt, QWidget  # noqa: E402

import kioku  # noqa: E402
from kioku.custom.system import recover  # noqa: E402

mw = env.mw
server = mediasrv.MediaServer.__new__(mediasrv.MediaServer)
server._legacy_pages, server.getPort = {}, lambda: 9
mw.mediaServer, mw.serverURL, mw.baseHTML = server, lambda: "http://127.0.0.1:9/", lambda: ""
mw.taskman.run_in_background = lambda *a, **k: None
now = {"app": Qt.ApplicationState.ApplicationActive}
QGuiApplication.applicationState = staticmethod(lambda: now["app"])
kioku.mediaserver = sys.modules["kioku.mediaserver"] = types.SimpleNamespace(ensure_running=lambda: None)
SAVED = []
KIT = ("kcCursor", "kcReveal", "kc-fixed")  # (cursorkeys.py, browseeditor.py, editorfixed.py)
save = editor_legacy.update_note
editor_legacy.update_note = lambda **k: (SAVED.append(k["note"].fields[0]), save(**k))[1]
recover.COALESCE_MS = 5
HOOKS = []


def button(buttons, editor):
    """An add-on's button with a key of its own."""
    HOOKS.append("buttons")
    buttons.append(editor.addButton(None, "mine", lambda e: None, keys="Ctrl+J", toggleable=True))


gui_hooks.editor_did_init_buttons.append(button)
gui_hooks.editor_did_init.append(lambda editor: isinstance(editor, Editor) and editor.web.eval("anAddOn()"))
check("nothing is kept before the main window is up", recover._editor_made not in gui_hooks.editor_did_init._hooks)
recover._start()
basic = mw.col.models.by_name("Basic")


def note(text, add=True):
    n = mw.col.new_note(basic)
    n.fields = [f"{text} {i}" for i in range(len(n.fields))]
    if add:
        mw.col.add_note(n, 1)
    return n


class Window:
    """Add, Edit or Browse, as far as its editor goes."""

    def __init__(self, mode, a_note, load=True):
        self.w = QWidget()
        holder = QWidget(self.w)
        self.e = Editor(mw, holder, self.w, editor_mode=mode)
        self.e.set_note(a_note)
        self.w.resize(393, 700)
        self.w.show()
        QTest.qWait(10)
        self.view = self.e.web.page()._web
        if load:
            self.view.loaded()

    def ends(self, wait=30):
        """iOS ends the page's process; True: Kioku isn't to reload it."""
        self.at = len(self.view.did)
        ours = recover.ended(self.view.webview.ptr.value)
        QTest.qWait(wait)
        return ours

    def since(self, kind="js"):
        return [x for k, x in self.view.did[self.at:] if k == kind]

    def again(self):
        """How often its page was loaded since, from its own address (and never "reloaded")."""
        urls = self.since("load")
        return len(urls) if all(url.endswith(f"legacyPageData?id={id(self.e.web)}") for url in urls) and not self.since("reload") else urls

    def keys(self):
        return sorted(k.key().toString() for k in self.w.findChildren(QShortcut) if k.key() == QKeySequence("Ctrl+J"))

    def close(self):
        self.e.cleanup()
        self.w.close()
        self.w.deleteLater()
        QTest.qWait(10)
        recover._recent.clear()


ADD, EDIT, BROWSE = EditorMode.ADD_CARDS, EditorMode.EDIT_CURRENT, EditorMode.BROWSER

# --- each kind, with a field being written in and what was typed not saved yet -----------------------------------------
for mode, kind, a_note in ((ADD, "add", note("new", add=False)), (EDIT, "current", note("edit")),
                           (BROWSE, "browser", note("browse"))):
    win = Window(mode, a_note)
    first = win.view.did[[k for k, _x in win.view.did].index("js"):]
    win.view.said("focus:1", f"key:1:{a_note.id}:typed <b>on</b>")
    saved, kept, mod = list(SAVED), list(a_note.fields), mw.col.mod
    check(f"{kind}: its page is looked after", win.ends() is True)
    check("... loaded again, once, with nothing said to it before it is there", win.again() == 1
          and not win.since(), win.view.did[win.at:])
    win.view.loaded()
    got = win.since()
    ours = [x for _k, x in first if any(mark in x for mark in KIT)]
    check("... the kit's own too, once: ‹ and › (-118), its width (-122), in Browse typing (-120)", len(ours) == 2 + (kind == "browser")
          and [x for x in got if any(mark in x for mark in KIT)] == ours)
    got, first = [x for x in got if x not in ours], [f for f in first if f[1] not in ours]
    check("... the first scripts again, word for word: the kind of editor, the add-on's button, the add-on's own",
          got[0] == f"setupEditor('{kind}', true)" and got[:3] == [x for _k, x in first[:3]] and "mine" in got[1]
          and got[2] == "anAddOn()", got[:3])
    notes = [x for x in got if "setFields(" in x]
    check("... then the note, once, as it was typed, with the same field to write in", len(notes) == 1
          and "typed <b>on</b>" in notes[0] and "focusField(1)" in notes[0] and got.index(notes[0]) == 3, got)
    check("... nothing saved, nothing changed", SAVED == saved and a_note.fields == kept and mw.col.mod == mod)
    check("... the add-on isn't asked again, and its key is there once", HOOKS == ["buttons"] and win.keys() == ["Ctrl+J"],
          (HOOKS, win.keys()))
    win.view.said(f"key:0:{a_note.id}:and more")
    check("... and what is typed next goes to the same note", a_note.fields[:2] == ["and more", "typed <b>on</b>"])
    win.close()
    HOOKS.clear()

# --- when ---------------------------------------------------------------------------------------------------------------
win = Window(EDIT, note("a"), load=False)
asked = []
win.e.call_after_note_saved(lambda: asked.append(1))
queue = list(win.e.web._pendingActions)
check("ended while it was still loading: loaded again, what waits for it left alone", win.ends() and win.again() == 1
      and win.e.web._pendingActions == queue)
win.view.loaded()
check("... so the one who waits for its answer gets it", asked == [1] and [x[:11] for x in win.since()][0] == "setupEditor"
      and sum("setFields(" in x for x in win.since()) == 1)
win.ends()
win.ends()
win.view.loaded()
check("twice in a row: the note is there once", sum("setFields(" in x for x in win.since()) == 1)
recover._recent.clear()
now["app"] = Qt.ApplicationState.ApplicationSuspended
check("Kioku isn't in front: nothing yet", win.ends() is True and not win.view.did[win.at:])
recover.ended(win.view.webview.ptr.value)
now["app"] = Qt.ApplicationState.ApplicationActive
recover._app_state(now["app"])
QTest.qWait(30)
check("... once it is, one load", win.again() == 1)
win.view.loaded()
recover._recent.clear()
other = Window(ADD, note("b", add=False))
other.at = len(other.view.did)
win.ends()
check("another editor is left alone", not other.view.did[other.at:] and win.again() == 1)
win.view.loaded()
recover._recent.clear()
recover.ended(other.view.webview.ptr.value)
win.ends()
check("both, as they share a process: both", other.again() == 1 and win.again() == 1)
for w in (win, other):
    w.view.loaded()
win.at = len(win.view.did)
recover._recent.clear()
recover.ended(win.view.webview.ptr.value)
view = win.view
win.close()
QTest.qWait(30)
check("closed before its turn: nothing", not [x for x in view.did[win.at:] if x[0] in ("load", "reload", "js")], view.did[win.at:])
one = Window(BROWSE, None)
check("Browse with no note: the page alone", one.ends() and one.again() == 1)
one.view.loaded()
check("... ready for the next", one.since()[0] == "setupEditor('browser', true)" and any("mine" in x for x in one.since()[1:5])
      and not [x for x in one.since() if "setFields(" in x], one.since())
one.e.set_note(note("c"))
check("... which it gets", sum("setFields(" in x for x in one.since()) == 1)
one.close()

# --- and when not ------------------------------------------------------------------------------------------------------
check("a page that keeps ending is reloaded by Kioku after the third time", [other.ends() for _ in range(5)]
      == [True, True, True, False, False])
recover._recent.clear()
other.view.loaded()
own_load = other.e.loadNoteKeepingFocus
other.e.loadNoteKeepingFocus = lambda: 1 / 0
check("an error in between: its page is reloaded all the same", other.ends() and other.since("reload") == [""])
other.e.loadNoteKeepingFocus = own_load
other.view.loaded()
recover._recent.clear()
check("a web view that is no editor's is Kioku's", recover.ended(7) is False)


class Gone:
    web = types.SimpleNamespace(_pendingActions=[("eval", ("x", None))], page=lambda: 1 / 0)
    loadNoteKeepingFocus = None


broken = Gone()
gui_hooks.editor_did_init(broken)
check("a window that is gone hides no other", broken in recover._editors and other.ends() is True)
other.view.loaded()
new = Gone()
new.web = types.SimpleNamespace(_pendingActions=[])
gui_hooks.editor_did_init(new)
check("an editor of another make is left to Kioku", new not in recover._editors)
odd = types.SimpleNamespace(web=Gone.web, loadNoteKeepingFocus=None)  # (nothing can be kept about it)
gui_hooks.editor_did_init(odd)
check("... and one that can't be kept is no error to the user", recover._editor_made in gui_hooks.editor_did_init._hooks)
recover._recent.clear()
recover.on, own_on = lambda key: key != "recover_pages" and own_on(key), recover.on
check("the switch off: Kioku reloads it, as before", other.ends() is False and not other.view.did[other.at:])
recover.on = own_on
other.close()
check("closed editors aren't kept", not [e for e in recover._editors if getattr(e, "web", None) is not None and e is not broken])

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
