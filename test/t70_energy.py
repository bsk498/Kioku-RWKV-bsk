"""-70, CPU and battery across the app: start-up, idle wake-ups, the one
app-wide event filter, the kit's cost per answer, and the leftovers of its
infrastructure. Kioku's real window manager and page watchers (build 19),
the fork's real aqt (ui39). Needs KIOKU_APP and KIOKU_REAL.

    python3 t70_energy.py              the checks, with the numbers they measure
    python3 t70_energy.py --measure    and the numbers at more length: start-up,
                                       Python calls a card, a tap in Preferences,
                                       timers and threads woken while idle. On a
                                       checkout of kit-70 the first two print
                                       before its checks fail: the "before"; the
                                       others carry -69's beside them.

Checks:
- Profiling costs nothing while off: no step, RWKV or backend-call timers and
  no answer or screen hooks until it is first switched on (-69: about 80
  extra Python calls a card); switched on (or on at start, before the first
  deck list) they go in; off again, its threads stop.
- Profiling's watchdog looks when the last heartbeat would be late (about 2
  times a second in front; -69: 10) and sleeps while Kioku is away (-69: once
  a second); a stall is still logged.
- The one event filter: events of other classes leave before their type is
  read; Show, Hide, Resize and property changes reach the filters that act
  only on windows only for windows (read from their code, conservatively:
  checked on Kioku's real filters and on made-up ones); Kioku's filters do
  exactly what they did (the same windows adopted, ordered, popups seen) with
  fewer calls into Python; an error in one is logged once, not raised.
- Kioku 0.2.14's redraw watcher is looked for only when Kioku has it.
- Anki's 1 s wake-up: Kioku stops it (build 19); the kit's copy is gone and
  compat says so if a later Kioku drops its own.
- One gc.freeze at start, not two; nothing of the kit wakes Python more than once in 3 s
  while idle.
- Leftovers: compat no longer imports kioku.advanced; plistlib and statistics
  imported only where used; unused functions gone; patch_ipa's checks
  match.
"""
from __future__ import annotations

import ast
import collections
import functools
import gc
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types

MEASURE = "--measure" in sys.argv
BENCH = "--bench-answer" in sys.argv
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..", "custom")
sys.path.insert(0, HERE)

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if ok:
        print(f"ok {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name} {detail}")


def top_imports(path):
    """Modules a file imports at its top level (not inside functions)."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            out.add(node.module)
    return out


def startup(test_dir):
    """A fresh Python: Kioku's imports first (as patches.apply() leaves them), then the
    kit's import, apply() and its step once Anki's backend is up. ms each, and the
    other modules the kit imported. The kit is read through a folder of links with a
    BUILD.json beside it, as patch_ipa.py leaves it on the phone."""
    phone = tempfile.mkdtemp(prefix="t70-kit-")
    os.mkdir(os.path.join(phone, "custom"))
    for name in os.listdir(KIT):
        if name not in ("__pycache__", "BUILD.json"):
            os.symlink(os.path.abspath(os.path.join(KIT, name)), os.path.join(phone, "custom", name))
    with open(os.path.join(phone, "custom", "BUILD.json"), "w", encoding="utf-8") as f:
        f.write('{"bundle_version": "19", "anki_hash": "t70"}')
    code = textwrap.dedent(f"""
        import os, sys, time
        sys.path.insert(0, {test_dir!r}); os.chdir({test_dir!r})
        import paths
        paths.fakes(real_aqt=True)
        import kioku
        kioku.__path__.insert(0, {phone!r})
        import logging
        logging.basicConfig(level=logging.WARNING)
        import anki.lang
        anki.lang.set_lang("en_US")
        import aqt, aqt.main, aqt.reviewer, aqt.webview, aqt.toolbar, aqt.theme, aqt.utils, aqt.profiles
        import aqt.preferences, aqt.sound, aqt.mediasrv, aqt.editor_legacy, aqt.update, anki.collection
        from aqt.qt import QApplication
        app = QApplication.instance() or QApplication(["t70"])
        before = set(sys.modules)
        t0 = time.perf_counter()
        from kioku import custom
        t1 = time.perf_counter()
        custom.apply()
        t2 = time.perf_counter()
        custom.core.start._backend_up()
        t3 = time.perf_counter()
        other = sorted(m for m in set(sys.modules) - before if not m.startswith("kioku.custom"))
        print("RESULT", round(1000 * (t1 - t0), 2), round(1000 * (t2 - t1), 2), round(1000 * (t3 - t2), 2),
              " ".join(other))
    """)
    best = None
    try:
        for _ in range(3):
            out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120).stdout
            line = [ln for ln in out.splitlines() if ln.startswith("RESULT")]
            if not line:
                return None
            parts = line[0].split(" ", 4)
            value = (float(parts[1]), float(parts[2]), float(parts[3]), parts[4] if len(parts) > 4 else "")
            if best is None or sum(value[:3]) < sum(best[:3]):
                best = value
    finally:
        shutil.rmtree(phone, ignore_errors=True)
    return best


# --- the per-answer bench (its own process: it changes Anki's backend calls) -------------------

def bench_answer() -> None:
    """Python calls per card (show the answer, answer Good, the next question) with
    the fork's real Reviewer on a real collection: all of them and the kit's."""
    import re

    import pages45
    import ui39
    from aqt.qt import QApplication, QWidget

    app = QApplication.instance()
    import anki._backend as backend

    def table(path):
        out = {}
        for chunk in open(path, encoding="utf-8").read().split("    def ")[1:]:
            name = re.match(r"(\w+)_raw\(", chunk)
            call = re.search(r"_run_command\((\d+), (\d+)", chunk)
            if name and call:
                out[name.group(1)] = (int(call.group(1)), int(call.group(2)))
        return out

    # the test engine is stock Anki, which numbers its methods differently from the fork
    # (it adds RWKV's): calls are translated by name; the fork's own answer with nothing
    real = os.environ["KIOKU_REAL"]
    fork = table(os.path.join(real, "site", "anki", "_backend_generated.py"))
    stock = table(os.path.join(real, "wheel", "anki", "_backend_generated.py"))
    to = {idx: stock.get(name) for name, idx in fork.items()}
    run = backend.RustBackend._run_command

    def run_command(self, service, method, data):
        target = to.get((service, method), (service, method))
        return b"" if target is None else run(self, target[0], target[1], data)

    backend.RustBackend._run_command = run_command
    env = ui39.Env(night=False, settings={"profiling": False})
    mw = env.mw
    from aqt import gui_hooks
    from aqt.webview import AnkiWebView

    class Web(QWidget):
        title = "web"

        def __init__(self, parent=None):
            super().__init__(parent)
            self.evals = 0

        def eval(self, js):
            self.evals += 1

        def evalWithCallback(self, js, cb):  # noqa: N802
            self.evals += 1
            if cb:
                cb(None)

        def stdHtml(self, *a, **k):  # noqa: N802
            AnkiWebView.stdHtml(self, *a, **k)

        def setHtml(self, *a, **k):  # noqa: N802
            pass

        bundledCSS = pages45.Capture.bundledCSS
        bundledScript = pages45.Capture.bundledScript
        standard_css = pages45.Capture.standard_css

        def __getattr__(self, name):
            if name.startswith("__"):
                raise AttributeError(name)
            return lambda *a, **k: None

    from concurrent.futures import Future

    def now(task, on_done=None, args=None, **_k):
        fut = Future()
        try:
            fut.set_result(task(**(args or {})))
        except Exception as e:  # noqa: BLE001
            fut.set_exception(e)
        if on_done:
            on_done(fut)
        return fut

    mw.web, mw.bottomWeb, mw.toolbarWeb = Web(mw), Web(mw), Web(mw)
    mw.baseHTML = lambda: ""
    mw.moveToState = lambda state, *a: setattr(mw, "state", state)
    mw.state = "review"
    mw.toolbar = types.SimpleNamespace(draw=lambda *a: None, redraw=lambda *a: None, update_sync_status=lambda *a: None)
    mw.taskman = types.SimpleNamespace(run_in_background=now, run_on_main=lambda fn: fn(),
                                       with_progress=lambda task, on_done=None, *a, **k: now(task, on_done),
                                       with_backend_progress=lambda task, upd, on_done=None, **k: now(task, on_done))
    mw.prepare_card_text_for_display = lambda text: mw.col.media.escape_media_filenames(text)
    mw.media_syncer = types.SimpleNamespace(is_syncing=lambda: False)
    for name in ("onEditCurrent", "onDelete", "onOptions", "onStudyDeck", "onDeckConf", "onUndo", "onRedo",
                 "onEmptyCards", "onCheckDB", "onBrowse", "onAddCard", "onStats", "requireReset", "reset",
                 "checkpoint", "perform_op", "onEditFields", "undo_actions_info", "update_undo_actions",
                 "autosave", "maybeEnableUndo", "setStateShortcuts"):
        if not hasattr(mw, name):
            setattr(mw, name, lambda *a, **k: None)
    from aqt.flags import FlagManager

    mw.flags = FlagManager(mw)
    col = mw.col
    model = col.models.by_name("Basic")
    did = col.decks.id("Bench")
    for i in range(300):
        note = col.new_note(model)
        note["Front"], note["Back"] = f"question {i} <b>bold</b>", f"answer {i}"
        col.add_note(note, did)
    col.decks.select(did)
    conf = col.decks.config_dict_for_deck_id(did)
    conf["new"]["perDay"] = 1000
    col.decks.save(conf)
    gui_hooks.main_window_did_init()
    gui_hooks.profile_did_open()
    from aqt.reviewer import Reviewer

    r = Reviewer(mw)
    mw.reviewer = r
    for _ in range(60):
        try:
            r.show()
            break
        except AttributeError as e:  # what else the stand-in main window is asked for
            name = re.search(r"object has no attribute '(\w+)'", str(e))
            if not name:
                raise
            setattr(mw, name.group(1), lambda *a, **k: None)
    r._on_question_rendered(r._question_update_id, r.card.id)

    def one():
        r._linkHandler("ans")
        r._on_answer_rendered(r._answer_update_id, r.card.id)
        r._linkHandler("ease3")
        r._on_question_rendered(r._question_update_id, r.card.id)

    for _ in range(20):
        one()
        app.processEvents()
    calls = collections.Counter()

    def count(frame, event, _arg):
        if event == "call":
            calls["all"] += 1
            name = frame.f_code.co_filename
            if os.sep + "custom" + os.sep in name:
                calls["kit"] += 1
                calls[f"{os.path.basename(name)[:-3]}.{frame.f_code.co_name}"] += 1

    n, times = 100, []
    for _ in range(n):
        t = time.perf_counter()
        one()
        times.append((time.perf_counter() - t) * 1000)
        app.processEvents()
    for _ in range(n):
        sys.setprofile(count)
        one()
        sys.setprofile(None)
        app.processEvents()
    times.sort()
    evals = (mw.web.evals + mw.bottomWeb.evals) / (2 * n + 20)
    print(f"BENCH {calls['all'] / n:.0f} {calls['kit'] / n:.1f} {times[n // 2]:.3f} {evals:.1f}")
    kit = [(k, v) for k, v in calls.most_common() if k not in ("all", "kit")][:8]
    print("BENCHTOP " + "; ".join(f"{k} {v / n:.1f}" for k, v in kit))


if BENCH:
    bench_answer()
    sys.exit(0)

if MEASURE:
    # first, in their own processes: these two print on the kit before -70 too (whose
    # checks below fail), for the report's "before"
    result = startup(HERE)
    if result:
        print(f"start-up: import {result[0]} ms, apply() {result[1]} ms, after the backend {result[2]} ms; "
              f"other modules: {result[3]}")
    out = subprocess.run([sys.executable, os.path.abspath(__file__), "--bench-answer"], capture_output=True,
                         text=True, timeout=600).stdout
    for line in out.splitlines():
        if line.startswith("BENCH "):
            calls_all, calls_kit, median, evals = line.split()[1:]
            print(f"per card (answer shown, Good, next question): {calls_all} Python calls, {calls_kit} in the "
                  f"kit; median {median} ms; {evals} scripts")
        elif line.startswith("BENCHTOP "):
            print("   the kit's, per card: " + line[9:])

# --- the environment ------------------------------------------------------------------------------

import ui39  # noqa: E402
from aqt.qt import (  # noqa: E402
    QApplication, QChildEvent, QCoreApplication, QDialog, QDynamicPropertyChangeEvent, QEvent, QEventLoop,
    QGuiApplication, QHideEvent, QLineEdit, QMenu, QMoveEvent, QObject, QPaintEvent, QPoint, QRect, QResizeEvent,
    QShowEvent, QSize, Qt, QTimer, QWidget,
)

app = QApplication.instance()
env = ui39.Env(night=False, settings={"profiling": False, "usage_bar": ""})
mw = env.mw
from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import compat, fastpb, guard, safestart  # noqa: E402
from kioku.custom.system import eventfilter, gcquiet, speed  # noqa: E402
from kioku.custom.usage import profilelog, profiling, stalls, steps as profile_steps  # noqa: E402

windows = ui39.windows
webengine = ui39._load_kioku("webengine")
platform = sys.modules["kioku_platform"]
touchable = []
platform.WebView = types.SimpleNamespace(set_touchable=touchable.append)  # what the popup watcher tells the pages
from aqt import gui_hooks  # noqa: E402


def spin(seconds):
    loop = QEventLoop()
    QTimer.singleShot(int(seconds * 1000), loop.quit)
    loop.exec()


def settle():
    for _ in range(4):
        app.processEvents()
        QTimer.singleShot(0, lambda: None)
        app.processEvents()


# Kioku's filters, each call into Python counted (functools.wraps: the dispatcher still
# reads their own code)
filter_calls = collections.Counter()


def counted(cls):
    original = cls.eventFilter

    @functools.wraps(original)
    def eventFilter(self, obj, evt):  # noqa: N802
        filter_calls[cls.__name__] += 1
        return original(self, obj, evt)

    cls.eventFilter = eventFilter


for cls in (windows.WindowManager, webengine._PopupWatcher, webengine._WindowOrder):
    counted(cls)
# what each does: windows adopted, laid out, title bars; windows put in front; popups seen
effects = []


def recorded(owner, name, label):
    static = isinstance(owner.__dict__.get(name), staticmethod)
    original = owner.__dict__[name].__func__ if static else getattr(owner, name)

    @functools.wraps(original)
    def run(*args, **kwargs):
        target = next((a for a in args[0 if static else 1:] if isinstance(a, QObject)), args[0] if args else None)
        try:
            who = target.objectName() or type(target).__name__
        except RuntimeError:
            who = "deleted"
        effects.append(f"{label} {who}")
        return original(*args, **kwargs)

    setattr(owner, name, staticmethod(run) if static else run)


recorded(windows.WindowManager, "_adopt", "adopt")
recorded(windows.WindowManager, "_layout", "layout")
recorded(windows.WindowManager, "_bar", "title bar")
recorded(webengine._WindowOrder, "_put_in_front", "front")
recorded(webengine._PopupWatcher, "_update", "popups")
# Kioku makes these with its first web view
webengine._popup_watcher = webengine._PopupWatcher(app)
webengine._window_order = webengine._WindowOrder(app)
mw.toolbarWeb, mw.web, mw.bottomWeb = (ui39.WebStub(parent=mw) for _ in range(3))
card = types.SimpleNamespace(id=1, ord=0, nid=1, did=1, odid=0, time_taken=lambda: 0, should_show_timer=lambda: True,
                             time_limit=lambda: 60000, autoplay=lambda: False, question_av_tags=lambda: [],
                             answer_av_tags=lambda: [], note=lambda: None)
mw.reviewer = types.SimpleNamespace(state="question", card=card, web=mw.web, mw=mw, typeCorrect=None,
                                    bottom=types.SimpleNamespace(web=mw.bottomWeb))

# --- 1. Profiling costs nothing while off ----------------------------------------------------------

import aqt.rwkv_scheduler as rwkv  # noqa: E402
from anki._backend import RustBackend  # noqa: E402
from anki.decks import DeckManager  # noqa: E402
from aqt.deckbrowser import DeckBrowser  # noqa: E402
from aqt.overview import Overview  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402



def timed_by(fn, module="steps"):
    while fn is not None:
        if getattr(fn, "_kc_by", "").startswith(f"kioku.custom.usage.{module}."):
            return True
        fn = getattr(fn, "__wrapped__", None)
    return False


def profiling_parts():
    steps = [getattr(Reviewer, n) for n in ("_answerCard", "nextCard", "_showQuestion", "_showAnswer")
             ] + [DeckBrowser.refresh, Overview.refresh]
    return {
        "steps": sum(timed_by(f) for f in steps),
        "rwkv": sum(timed_by(getattr(rwkv, n, None)) for n in profile_steps.RWKV_STEPS)
        + timed_by(DeckManager.config_dict_for_deck_id),
        "backend": timed_by(RustBackend._run_command, "stalls"),
        "hooks": (profile_steps._on_state in gui_hooks.state_did_change._hooks)
        + (profile_steps._answered in gui_hooks.reviewer_did_answer_card._hooks),
    }


gui_hooks.main_window_did_init()  # as on the phone: profiling.apply(), speed's one filter
gui_hooks.state_will_change("deckBrowser", "startup")
parts = profiling_parts()
check("Profiling off: no review-step timers, no RWKV timers, no backend-call check, no hooks",
      parts == {"steps": 0, "rwkv": 0, "backend": False, "hooks": 0}, parts)
check("... and no threads", stalls._watchdog is None and profile_steps._sampler is None)
check("... only its two light hooks (the first screen change, the main window's init)",
      profiling._state_will_change in gui_hooks.state_will_change._hooks
      and profiling.apply in gui_hooks.main_window_did_init._hooks)

# on from the last time: the timers go in at the first screen change, before the first deck list
mw.pm.meta[custom.config.KEY] = {**mw.pm.meta[custom.config.KEY], "profiling": True}
custom.config._cache = None
gui_hooks.state_will_change("deckBrowser", "startup")
parts = profiling_parts()
check("Profiling on at start: everything in before the first deck list is drawn",
      parts["steps"] == 6 and parts["backend"] and parts["hooks"] == 2, parts)
from kioku.custom.review import together  # noqa: E402

check("... the answer buttons are still drawn by together.py alone (-123: a timer around them made them twice for each card)",
      Reviewer._showEaseButtons is together._mine["answer"])
check("... the RWKV steps the fork has are timed", parts["rwkv"] >= 2, parts)
check("... its hooks guarded (an error logged, not raised)",
      any(isinstance(h, guard._Guarded) and h == profile_steps._on_state for h in gui_hooks.state_did_change._hooks))
profiling.apply()  # the main window's init
check("... and its threads run", stalls._watchdog is not None and profile_steps._sampler is not None)


def profiling_switch(want):
    mw.pm.meta[custom.config.KEY] = {**mw.pm.meta[custom.config.KEY], "profiling": want}
    custom.config._cache = None
    profiling.apply()


profiling_switch(False)
check("switched off: its threads stop", stalls._watchdog is None and profile_steps._sampler is None)
before_wrap = Reviewer._answerCard
profiling_switch(True)
check("on again: nothing wrapped twice", Reviewer._answerCard is before_wrap and stalls._watchdog is not None)
profiling_switch(False)

# --- 2. the watchdog: looks when a beat would be late; asleep while away ------------------------------


class Counting(threading.Event):
    def __init__(self):
        super().__init__()
        self.waits = 0

    def wait(self, timeout=None):
        self.waits += 1
        return super().wait(timeout)


lines = []
real_write = profilelog.write
profilelog.write = lines.append
dog = stalls.Watchdog()
dog.stop, dog.back = Counting(), Counting()
heart = QTimer()
heart.setInterval(stalls.HEART_MS)
heart.timeout.connect(stalls._beat)
stalls._heart, stalls._watchdog = heart, dog
dog.beat = time.monotonic()
heart.start()
dog.start()


def looks():
    return dog.stop.waits + dog.back.waits


spin(0.6)
n0, t0 = looks(), time.monotonic()
spin(3.0)
front = (looks() - n0) / (time.monotonic() - t0)
print(f"   watchdog in front: {front:.1f} looks a second (-69: 10)")
check("watchdog in front: at most 4.5 looks a second (-69: 10)", front <= 4.5, f"{front:.1f}")
check("... no stall while the heart beats", not lines, lines)
stalls._front_changed(Qt.ApplicationState.ApplicationSuspended)
spin(0.7)  # its last look in front (at most 0.5 s after the last beat)
n0, t0 = looks(), time.monotonic()
spin(2.0)
away = (looks() - n0) / (time.monotonic() - t0)
print(f"   watchdog while Kioku is away: {away:.1f} looks a second (-69: 1)")
check("watchdog while away: asleep (-69: once a second)", away == 0 and not heart.isActive(), f"{away:.1f}")
stalls._front_changed(Qt.ApplicationState.ApplicationActive)
n0 = looks()
spin(0.4)
check("... and awake again when back", looks() > n0 and heart.isActive())
time.sleep(0.9)  # the main thread held up: no beat
spin(0.4)
held = [ln for ln in lines if ln.startswith("stall")]
check("a stall is still logged, with its length", len(held) == 1 and 500 <= int(held[0].split()[1]) <= 1200,
      lines)
lines.clear()
stalls._front_changed(Qt.ApplicationState.ApplicationInactive)
time.sleep(0.7)  # held up while leaving the front: the app away, not a stall
stalls._front_changed(Qt.ApplicationState.ApplicationActive)
spin(0.3)
check("time away is not a stall", not lines, lines)
dog.stop.set()
dog.back.set()
heart.stop()
stalls._heart = stalls._watchdog = None
profilelog.write = real_write

# --- 3. the one event filter ------------------------------------------------------------------------

d = eventfilter._one
taken = [type(o).__name__ for o in d.taken]
check("Kioku's three filters in one", sorted(taken) == ["WindowManager", "_PopupWatcher", "_WindowOrder"], taken)
only = sorted(f"{type(f.__self__).__name__} {k.name}" for k, f in d.windows)
check("read from their code: what they do only for windows",
      only == ["WindowManager DynamicPropertyChange", "WindowManager Resize", "_PopupWatcher Hide",
               "_PopupWatcher Show", "_WindowOrder Show"], only)
check("... not the window manager's Show (web views), title changes or keys",
      not {"WindowManager Show", "WindowManager WindowTitleChange", "WindowManager KeyPress"} & set(only))

# made-up filters: anything that may act on an inner widget, or does something first, counts
src = textwrap.dedent('''
    from PyQt6.QtCore import QEvent, QObject, Qt
    from PyQt6.QtWidgets import QWidget

    class LikeKioku(QObject):
        def eventFilter(self, obj, event):
            if (
                event is not None
                and event.type() in (QEvent.Type.Show, QEvent.Type.Hide)
                and isinstance(obj, QWidget)
                and obj.windowType() == Qt.WindowType.Popup
            ):
                self.seen = True
            return False

    class WindowFirst(QObject):
        def eventFilter(self, obj, evt):
            """A docstring."""
            if isinstance(obj, QWidget) and obj.isWindow() and evt.type() == QEvent.Type.Hide:
                self.seen = True
            return False

    class CountsFirst(QObject):
        def eventFilter(self, obj, evt):
            self.n = getattr(self, "n", 0) + 1
            if evt.type() == QEvent.Type.Hide and obj.isWindow():
                self.seen = True
            return False

    class CallsFirst(QObject):
        def eventFilter(self, obj, evt):
            if evt.type() == QEvent.Type.Show and self.note(obj) and obj.isWindow():
                self.seen = True
            return False

    class Unguarded(QObject):
        def eventFilter(self, obj, evt):
            kind = evt.type()
            if kind == QEvent.Type.Resize and obj.isWindow():
                self.seen = True
            elif kind == QEvent.Type.Resize:
                self.inner = True
            return False

    class WithElse(QObject):
        def eventFilter(self, obj, evt):
            if evt.type() == QEvent.Type.Show and obj.isWindow():
                self.seen = True
            else:
                self.other = True
            return False

    class OrTest(QObject):
        def eventFilter(self, obj, evt):
            if evt.type() == QEvent.Type.Show and obj.isWindow() or obj.isVisible():
                self.seen = True
            return False

    class NotWindow(QObject):
        def eventFilter(self, obj, evt):
            if evt.type() == QEvent.Type.Show and not obj.isWindow():
                self.seen = True
            return False

    class Consumes(QObject):
        def eventFilter(self, obj, evt):
            if evt is None or not isinstance(obj, QWidget):
                return True
            if evt.type() == QEvent.Type.Show and obj.isWindow():
                self.seen = True
            return False
''')
tmp = tempfile.mkdtemp(prefix="t70_")
with open(os.path.join(tmp, "kc_t70_filters.py"), "w") as f:
    f.write(src)
sys.path.insert(0, tmp)
import kc_t70_filters as made  # noqa: E402

got = {name: eventfilter._window_types(getattr(made, name), {"Show", "Hide", "Resize"})
       for name in ("LikeKioku", "WindowFirst", "CountsFirst", "CallsFirst", "Unguarded", "WithElse", "OrTest",
                    "NotWindow", "Consumes")}
# (a type a filter never acts on counts too: LikeKioku's Resize)
want = {"LikeKioku": {"Show", "Hide", "Resize"}, "WindowFirst": {"Show", "Hide", "Resize"}, "CountsFirst": set(),
        "CallsFirst": {"Hide", "Resize"}, "Unguarded": {"Show", "Hide"}, "WithElse": set(),
        "OrTest": set(), "NotWindow": {"Hide", "Resize"}, "Consumes": set()}
check("made-up filters: only what can't act on an inner widget counts", got == want,
      {k: (sorted(v), sorted(want[k])) for k, v in got.items() if v != want[k]})
check("a filter whose code can't be read: nothing counts", eventfilter._window_types(type(app), {"Show"}) == set())

# PyQt hands each routed type in the class the dispatcher expects (a real window, real events)
seen = collections.defaultdict(set)


class Classes(QObject):
    def eventFilter(self, obj, evt):  # noqa: N802
        seen[evt.type().name].add(type(evt))
        return False


rec = Classes()
app.installEventFilter(rec)
w = QWidget()
w.setObjectName("classes")
edit = QLineEdit(w)
w.show()
settle()
w.resize(300, 220)
w.setProperty("kcT70", 1)
w.setWindowTitle("t70")
edit.setFocus()
settle()
from PyQt6.QtTest import QTest  # noqa: E402

QTest.keyClick(edit, Qt.Key.Key_A)
QGuiApplication.inputMethod().update(Qt.InputMethodQuery.ImQueryAll)
w.hide()
settle()
app.removeEventFilter(rec)
w.deleteLater()
import aqt.qt  # noqa: E402

wrong = {name: sorted(c.__name__ for c in classes) for name, classes in seen.items()
         if name in eventfilter.EVENT_CLASSES and classes != {getattr(aqt.qt, eventfilter.EVENT_CLASSES[name])}}
routed = {k.name for k in d.routes}
check("each type the filters handle comes in the class the one filter expects", not wrong
      and set(eventfilter.EVENT_CLASSES) <= set(seen), (wrong, sorted(set(eventfilter.EVENT_CLASSES) - set(seen))))
check("... and those classes are the ones it looks at",
      all(getattr(aqt.qt, eventfilter.EVENT_CLASSES[n]) in d.classes for n in routed), routed)
check("paints, moves, children and timers are not among them",
      not {QPaintEvent, QMoveEvent, QChildEvent} & set(d.classes) and QEvent in d.classes)


# the same scene three ways: Kioku's filters on their own, -69's one filter, -70's
def scene():
    effects.clear()
    filter_calls.clear()
    win = QWidget()
    win.setObjectName("window")
    inner = QWidget(win)
    inner.setObjectName("inner")
    QLineEdit(win).setObjectName("edit")
    win.show()
    settle()
    inner.resize(40, 40)
    inner.hide()
    inner.show()
    win.resize(260, 330)
    settle()
    win.setProperty(windows.EDGE_TO_EDGE, True)
    inner.setProperty("kcT70", 1)
    win.setWindowTitle("Scene")
    settle()
    menu = QMenu(win)
    menu.setObjectName("menu")
    menu.addAction("One")
    menu.popup(QPoint(20, 20))
    settle()
    menu.hide()
    settle()
    dialog = QDialog()
    dialog.setObjectName("dialog")
    dialog.show()
    settle()
    dialog.hide()
    win.hide()
    settle()
    for x in (menu, dialog, win):
        x.deleteLater()
    settle()
    return list(effects), sum(filter_calls.values())


windows_only, classes = set(d.windows), d.classes


def as_69():
    d.windows, d.classes = set(), eventfilter._AnyClass()
    d.replan()


def as_70():
    d.windows, d.classes = set(windows_only), classes
    d.replan()


eventfilter._give_back(app)
alone, calls_alone = scene()
eventfilter.apply()
d = eventfilter._one
as_69()
one_69, calls_69 = scene()
as_70()
one_70, calls_70 = scene()
print(f"   Kioku's filters called in Python, one scene: {calls_alone} on their own, {calls_69} through -69's "
      f"one filter, {calls_70} now")
check("Kioku's filters do the same through the one filter (windows adopted, put in front, popups)",
      alone == one_69 == one_70 and any(e.startswith("adopt window") for e in alone)
      and any(e.startswith("front dialog") for e in alone) and any(e.startswith("popups") for e in alone),
      (alone, one_69, one_70))
check("... with fewer calls into Python than -69's", calls_70 < calls_69 <= calls_alone,
      (calls_alone, calls_69, calls_70))

# the cost per event: a tap's events in Preferences (measured: 2,520), sent to an inner widget
holder = QWidget()
holder.setObjectName("holder")
target = QWidget(holder)
mix = []
for count, make in (
    (377, lambda: QResizeEvent(QSize(10, 10), QSize(9, 9))), (375, lambda: QMoveEvent(QPoint(1, 1), QPoint(0, 0))),
    (262, lambda: QPaintEvent(QRect(0, 0, 1, 1))), (213, lambda: QEvent(QEvent.Type.PaletteChange)),
    (181, lambda: QDynamicPropertyChangeEvent(b"kcT70")), (174, lambda: QEvent(QEvent.Type.StyleChange)),
    (114, lambda: QHideEvent()), (175, lambda: QChildEvent(QEvent.Type.ChildPolished, holder)),
    (68, lambda: QEvent(QEvent.Type.ParentChange)), (60, lambda: QShowEvent()),
):
    mix += [make() for _ in range(count)]
mix = mix[::7] + mix[1::7] + mix[2::7] + mix[3::7] + mix[4::7] + mix[5::7] + mix[6::7]  # mixed up


class Dispatcher69(QObject):
    """-69's one filter, as it was (guard.safe, every event's type read)."""

    def __init__(self, routes):
        super().__init__()
        self.routes = routes

    @guard.safe(False)
    def eventFilter(self, obj, evt):  # noqa: N802
        if evt is None:
            return False
        handlers = self.routes.get(evt.type())
        if handlers is None:
            return False
        for handler in handlers:
            if handler(obj, evt):
                return True
        return False


def per_event(flt, rounds=7):
    if flt is not None:
        app.installEventFilter(flt)
    best = 1e9
    try:
        for _ in range(rounds):
            t = time.perf_counter()
            for _ in range(4):
                for ev in mix:
                    QCoreApplication.sendEvent(target, ev)
            best = min(best, time.perf_counter() - t)
    finally:
        if flt is not None:
            app.removeEventFilter(flt)
    return best / (4 * len(mix)) * 1e6


app.removeEventFilter(d)
old = Dispatcher69(dict(d.routes))
bare = per_event(None)
filter_calls.clear()
cost_69 = per_event(old) - bare
calls_mix_69 = sum(filter_calls.values()) // 28
filter_calls.clear()
cost_70 = per_event(d) - bare
calls_mix_70 = sum(filter_calls.values()) // 28
app.installEventFilter(d)
kinds = collections.Counter(type(ev).__name__ for ev in mix)
# -69: every Show to all three, every Hide to the popup watcher, every Resize and property change to
# the window manager; now only the window manager's Show (it also looks for web views)
want_69 = 3 * kinds["QShowEvent"] + kinds["QHideEvent"] + kinds["QResizeEvent"] + kinds["QDynamicPropertyChangeEvent"]
print(f"   a tap's {len(mix):,} events to an inner widget: the one filter adds {cost_70:.2f} µs an event "
      f"(-69: {cost_69:.2f}); Kioku's filters called {calls_mix_70} times (-69: {calls_mix_69})")
check("a tap's events to an inner widget: Kioku's filters called only for Show (web views)",
      calls_mix_70 == kinds["QShowEvent"] and calls_mix_69 == want_69, (calls_mix_69, calls_mix_70))
check("... and the one filter costs less per event than -69's", cost_70 < cost_69, (cost_69, cost_70))


# an error in one of them: logged once, the event goes on, not raised into Qt
class Broken(QObject):
    def eventFilter(self, obj, evt):  # noqa: N802
        raise ValueError("t70")


broken = Broken()
d.add(broken, {"Show"})
caught = dict(guard._caught)
probe = QWidget()
probe.show()
probe.hide()
settle()
d.routes[QEvent.Type.Show].remove(broken.eventFilter)
d.replan()
new_errors = {k: v - caught.get(k, 0) for k, v in guard._caught.items() if v != caught.get(k, 0)}
check("an error in a routed filter: caught and counted (guard), not raised",
      list(new_errors) == ["system.eventfilter.Dispatcher.eventFilter"], new_errors)

# Kioku 0.2.14's redraw watcher: the main window's children listed only when Kioku has it
listed = []
real_children = mw.children
mw.children = lambda: listed.append(1) or real_children()
eventfilter._known()
check("no kioku.reviewredraw (build 19): the main window's children not listed at each screen change",
      not listed and "kioku.reviewredraw" not in sys.modules)
sys.modules["kioku.reviewredraw"] = types.ModuleType("kioku.reviewredraw")
eventfilter._known()
check("... listed when Kioku has it (0.2.14)", len(listed) == 1)
del sys.modules["kioku.reviewredraw"]
mw.children = real_children

# --- 4. redundancy -----------------------------------------------------------------------------------

from aqt.main import AnkiQt  # noqa: E402

patches_py = open(os.path.join(ui39.APP_DIR, "kioku", "patches.py"), encoding="utf-8").read()
check("Anki's 1 s wake-up: Kioku's build 19 stops it itself", "def _patch_timers(" in patches_py
      and "timer.interval() == 1000" in patches_py and "    _patch_timers()" in patches_py)
check("... the kit's copy is gone", not hasattr(speed, "_patch_wakeup") and not hasattr(speed, "_is_noop")
      and not getattr(AnkiQt.setup_timers, "_kc_skip", False))
import kioku  # noqa: E402

fake = types.ModuleType("kioku.patches")
fake.HIDE_MENU_ROW = "x"
real_patches = sys.modules.get("kioku.patches")
sys.modules["kioku.patches"], kioku.patches = fake, fake
problems_before = list(compat.problems)
found = [p for p in compat.check() if p not in problems_before]
compat.problems[:] = problems_before
if real_patches is not None:
    sys.modules["kioku.patches"] = kioku.patches = real_patches
else:
    del sys.modules["kioku.patches"], kioku.patches
check("... compat says so if a later Kioku drops its own",
      any("_patch_timers missing" in p for p in found), found)

asked = []
real_progress = mw.progress
mw.progress = types.SimpleNamespace(single_shot=lambda ms, fn, *a: asked.append((ms, fn)))
gcquiet._freeze_due = False
gcquiet.freeze_soon()  # profile_did_open
gcquiet._started()  # main_window_did_init, just after
freezes = [fn for ms, fn in asked if fn is gcquiet._settled]
check("one gc.freeze at start, not two (the profile opens, then the main window's init ends)",
      len(freezes) == 1, len(freezes))
freezes[0]()
asked.clear()
gcquiet.freeze_soon()
check("... and again after the next profile is opened", [fn for ms, fn in asked] == [gcquiet._settled])
gcquiet._freeze_due = False
mw.progress = real_progress
gc.unfreeze()

# the local web server: webserver.py closes a dead listener, and leaves the pipe that wakes the loop open: Kioku ends the
# old loop through it (build 128 on), and would else write to a closed file's number, by then maybe another file's
import socket  # noqa: E402

from waitress import create_server, wasyncore  # noqa: E402

from kioku.custom.system import webserver  # noqa: E402


def hello(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"hello"]


import kioku.mediaserver  # noqa: E402  (a stand-in, which has no _stop)

for stops in (False, True):  # (Kioku ends the old loop itself from build 128 on, by mediaserver._stop)
    if stops:
        kioku.mediaserver._stop = lambda: None
    server = create_server(hello, host="127.0.0.1", port=0, threads=1)
    check("the local web server idles 30 s at a time (Less Work on)", server.adj.asyncore_loop_timeout == 30,
          server.adj.asyncore_loop_timeout)
    serving = threading.Thread(target=server.run, daemon=True)
    serving.start()
    with socket.create_connection(("127.0.0.1", server.effective_port), timeout=5) as conn:
        conn.sendall(b"GET / HTTP/1.0\r\nHost: x\r\n\r\n")
        reply = b""
        while chunk := conn.recv(4096):
            reply += chunk
    time.sleep(0.2)  # the connection's channel leaves the loop
    closed = threading.Event()
    server.trigger.pull_trigger(lambda s=server, c=closed: (webserver._listener_died(s, "t70"), c.set()))  # on the loop's own thread
    closed.wait(3)
    check("a dead listener is closed, and no longer looked at", reply.endswith(b"hello") and server not in server._map.values(),
          list(server._map.values()))
    if stops:
        check("... Kioku stops it: the pipe that wakes the loop is not", server.trigger in server._map.values(), list(server._map.values()))
        server.trigger.pull_trigger(lambda s=server: wasyncore.close_all(s._map, ignore_all=True))
    serving.join(3)
    check("... its old loop ends, nothing left waking every 30 s", not serving.is_alive(), stops)
    server.task_dispatcher.shutdown()
del kioku.mediaserver._stop


# idle: nothing of the kit wakes Python more than once in 3 s (review screen, defaults)
mw.state = "review"
gui_hooks.state_did_change("review", "overview")
spin(2.5)
woke = collections.Counter()
loop = QEventLoop()


def idle_spin():
    loop.exec()


def profile(frame, event, _arg):
    if event == "call" and frame.f_back is not None and frame.f_back.f_code is idle_spin.__code__:
        woke[f"{os.path.basename(frame.f_code.co_filename)}:{frame.f_code.co_name}"] += 1


QTimer.singleShot(3000, loop.quit)
sys.setprofile(profile)
try:
    idle_spin()
finally:
    sys.setprofile(None)
# (the one filter sees every event, the test's own timer included: not a timer of the kit's)
kit_woke = {k: v for k, v in woke.items() if not k.startswith(("t70_energy", "eventfilter.py:eventFilter"))}
print(f"   Python woken from the event loop in 3 s idle on the review screen: {dict(woke) or 'never'}")
check("idle: no kit timer wakes Python more than once in 3 s", all(v <= 1 for v in kit_woke.values()), kit_woke)

# --- 5. leftovers ---------------------------------------------------------------------------------

check("profiling imports statistics only for a report", not any("statistics" in top_imports(os.path.join(KIT, "usage", f"{name}.py"))
                                                                    for name in ("profiling", "steps", "sampler", "pace")))
check("safestart imports plistlib only for a pre--42 IPA", "plistlib" not in top_imports(os.path.join(KIT, "core", "safestart.py")))
check("compat no longer imports Kioku's Advanced tab", "kioku.advanced" not in open(os.path.join(KIT, "core", "compat.py")).read())
check("unused functions gone (safestart.off_reason, fastpb.enabled_next_start)",
      not hasattr(safestart, "off_reason") and not hasattr(fastpb, "enabled_next_start"))
points = open(os.path.join(HERE, "..", "tools", "ipa", "points.py"), encoding="utf-8").read()
check("the build checks Kioku's own 1 s wake-up patch, not Anki's setup_timers",
      '"def _patch_timers("' in points and '"def setup_timers("' not in points)
check("... and the hook Profiling now waits on", '"state_will_change = "' in points)
mine = ["system/speed", "system/eventfilter", "system/pagescripts", "system/barmeasure", "system/battery", "system/logfile", "system/webserver", "system/gcquiet", "usage/profiling", "core/pagescale", "rwkv/rwkvcores", "rwkv/rwkvstate",
        "core/fastpb", "system/recover", "core/safestart", "core/compat", "core/guard", "input/touch"]
flakes = subprocess.run([sys.executable, "-m", "pyflakes"] + [os.path.join(KIT, f"{m}.py") for m in mine],
                        capture_output=True, text=True).stdout.splitlines()
flakes = [f for f in flakes if "'aqt.rwkv_scheduler' imported but unused" not in f]
check("pyflakes: the energy and infrastructure files are clean", not flakes, flakes)
check("no errors caught in the kit's code here", not {k: v for k, v in guard._caught.items()
                                                       if "Dispatcher.eventFilter" not in k}, guard._caught)

# --- the longer numbers (--measure) -------------------------------------------------------------------

if MEASURE:
    # a tap in Preferences: events, and calls into Kioku's filters
    from aqt.qt import QAbstractScrollArea

    class Count(QObject):
        def __init__(self):
            super().__init__()
            self.n = 0

        def eventFilter(self, obj, evt):  # noqa: N802
            self.n += 1
            return False

    for label, setup in (("-69", as_69), ("-70", as_70)):
        setup()
        prefs = env.preferences()
        area = max((a for a in prefs.findChildren(QAbstractScrollArea) if a.isVisible()), key=lambda a: a.height())
        counter = Count()
        app.installEventFilter(counter)
        filter_calls.clear()
        QTest.mouseClick(area.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                         QPoint(150, 300))
        env.settle()
        app.removeEventFilter(counter)
        print(f"a tap in Preferences ({label}): {counter.n} events, Kioku's filters called "
              f"{sum(filter_calls.values())} times")
        prefs.close()
        prefs.deleteLater()
        env.settle()
    as_70()

    def wakeups():
        out = {}
        for tid in os.listdir("/proc/self/task"):
            try:
                with open(f"/proc/self/task/{tid}/status") as f:
                    out[int(tid)] = int(f.read().split("voluntary_ctxt_switches:")[1].split()[0])
            except (OSError, IndexError, ValueError):
                pass
        return out

    def census(label, seconds=6.0):
        names = {t.native_id: t.name for t in threading.enumerate()}
        timers = collections.Counter()

        class Timers(QObject):
            def eventFilter(self, obj, evt):  # noqa: N802
                if evt.type() == QEvent.Type.Timer:
                    name = type(obj).__name__
                    if isinstance(obj, QTimer):
                        name += f" {obj.interval()} ms"
                    timers[name] += 1
                return False

        counter = Timers()
        app.installEventFilter(counter)
        before = wakeups() if os.path.isdir("/proc/self/task") else {}
        t = time.monotonic()
        spin(seconds)
        wall = time.monotonic() - t
        after = wakeups() if before else {}
        app.removeEventFilter(counter)
        threads = {names.get(tid, str(tid)): round((v - before.get(tid, v)) / wall, 1) for tid, v in after.items()
                   if v - before.get(tid, v)}
        print(f"idle, {label}: timer events a second {({k: round(v / wall, 1) for k, v in timers.items()})}; "
              f"threads woken a second {threads}")

    mw.state = "review"
    gui_hooks.state_did_change("review", "overview")
    spin(2.5)
    census("review, Profiling off")
    profiling_switch(True)
    spin(1.0)
    census("review, Profiling on")
    QGuiApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationSuspended)
    app.applicationStateChanged.emit(Qt.ApplicationState.ApplicationSuspended)
    spin(1.0)
    census("Kioku away, Profiling on")
    profiling_switch(False)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
