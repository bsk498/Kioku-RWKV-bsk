"""-70 audit, battery and speed: what the review of speed.py, pagescale.py,
profiling.py, touch.py and the other speed modules found, and
checks of -70's new code it asked for. The fork's real aqt (ui39), Anki's
real start (aqt._run). Needs KIOKU_APP and KIOKU_REAL.

    python3 t70_audit_speed.py

Fixed (each check here failed before):
- Sharp windows never took effect on the phone: Anki's own start sets
  QT_SCALE_FACTOR from the interface size again after setupMeta, just before
  it makes the QApplication, so Qt is made at 85% like the pages whatever
  the kit asked, and RATIO 0.85 made the answer bar's preview 15% smaller
  than the bar (and a bar measured before its page had its width 15% short).
  RATIO now follows the scale Qt is made with: 1.0 there; still the
  interface size if Qt is ever really made at 100%. The new patch point
  (AnkiApp) is in tools/ipa/points.py; the unused status() went.
- Docstrings named settings rows that are gone (Faster Touch, Status Bar Tap
  Scrolls to Top, Whole-Window Redraws, Quiet Memory Clean-up, Keep Saved
  State Across Installs, Test Models).
- Profiling's sampler walked up to 60 frames of every thread at every 2 s
  sample and never used the count.

Checked, nothing to fix (-70's new code):
- Profiling switched on, off and on again: one set of hooks, wrappers, one
  heartbeat, one watchdog, one sampler, the app's state connected once.
- The one event filter: a widget that becomes a window, a filter Kioku makes
  later (native until taken, then once), a filter whose code can't be read
  (left as Kioku installed it; none of its types only for windows).
"""
from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import textwrap
import threading

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KIT = os.path.join(ROOT, "custom")
sys.path.insert(0, HERE)

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if ok:
        print(f"ok {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name} {detail}")


import paths  # noqa: E402


def docstring(module):
    return ast.get_docstring(ast.parse(paths.kit_source(module))) or ""


# --- 1. sharp windows with Anki's real start ---------------------------------------------------

# Kioku's start as on the phone: its patches (the interface size into QT_SCALE_FACTOR after
# setupMeta), then the kit's apply() (pagescale), then aqt.run(). Stopped in the QApplication's
# constructor, where Qt reads QT_SCALE_FACTOR: the scale Qt is made with, and RATIO then.
PROBE = textwrap.dedent("""
    import json, os, sys, tempfile
    here = sys.argv[3]
    sys.path.insert(0, here); os.chdir(here)
    import paths
    paths.fakes(real_aqt=True)
    import aqt
    from aqt.profiles import ProfileManager
    from kioku import custom
    from kioku.custom.core import pagescale; from kioku.custom.ui import textsize

    ui, text = float(sys.argv[1]), sys.argv[2]
    ProfileManager.uiScale = lambda self: ui  # Kioku's: the stored interface size
    setup_meta = ProfileManager.setupMeta

    def setup_meta_and_scale(self):  # Kioku's _patch_ui_scale (patches.apply(), before the kit)
        result = setup_meta(self)
        self.meta[custom.config.KEY] = {"text_size": text}
        os.environ["QT_SCALE_FACTOR"] = str(self.uiScale())
        return result

    ProfileManager.setupMeta = setup_meta_and_scale

    class Made(BaseException):
        pass

    def made(self, *args, **kwargs):
        raise Made(os.environ.get("QT_SCALE_FACTOR"))

    aqt.AnkiApp.__init__ = made
    import types, kioku
    kioku.webengine = types.SimpleNamespace(UI_SCALE=ui)  # (Kioku's: the pages' zoom)
    textsize.install()  # the kit's apply()
    pagescale.install()
    try:
        aqt._run(argv=["anki", "-b", tempfile.mkdtemp()], exec=False)
    except Made as e:
        print("RESULT", json.dumps({"qt": e.args[0], "ratio": pagescale.RATIO[0]}))
""")


def started(ui, text):
    env = {k: v for k, v in os.environ.items() if k != "QT_SCALE_FACTOR"}
    out = subprocess.run([sys.executable, "-c", PROBE, str(ui), text, HERE],
                         capture_output=True, text=True, timeout=300, env=env)
    lines = [ln for ln in out.stdout.splitlines() if ln.startswith("RESULT ")]
    return json.loads(lines[0][7:]) if lines else {"error": (out.stderr or out.stdout)[-600:]}


got = started(0.85, "100")
check("Anki's start makes Qt at the interface size", got.get("qt") == "0.85", got)
check("... so the pages' px are Qt's px: RATIO 1.0", got.get("ratio") == 1.0, got)
got = started(1.2, "100")
check("... at 120% too", got.get("qt") == "1.2" and got.get("ratio") == 1.0, got)
got = started(1.0, "85")
check("Text Size 85%: RATIO 0.85", got.get("qt") == "1.0" and abs(got.get("ratio", 0) - 0.85) < 1e-6, got)

# --- 2. docstrings ------------------------------------------------------------------------------------

gone = ("Phone ›", "Battery and Speed ›", "Gestures and Touch ›", "Faster Touch", "Status Bar Tap Scrolls",
        "Whole-Window Redraws", "Quiet Memory Clean-up", "Keep Saved State Across Installs", "› Test Models")
named = {m: [g for g in gone if g in docstring(m)] for m in ("touch", "statustap", "gcquiet", "rwkvstate")}
check("docstrings name no settings row that's gone", not any(named.values()), named)
keys = {"touch": ("fast_touch",), "statustap": ("scroll_to_top",), "gcquiet": ("quiet_gc",),
        "rwkvstate": ("rwkv_keep_state",)}
migrate_src = paths.kit_source("migrate")
no_row = ast.literal_eval(migrate_src.split("\nNO_ROW = ", 1)[1].split("\n)\n", 1)[0] + ")")
check("... they name their switch, which has no row (migrate.NO_ROW)",
      all(f"`{k}`" in docstring(m) and k in no_row for m, ks in keys.items() for k in ks),
      {m: [k for k in ks if f"`{k}`" not in docstring(m) or k not in no_row] for m, ks in keys.items()})

# --- 3. the phone-sized app (ui39): sharp windows' pieces --------------------------------------------

import ui39  # noqa: E402


env = ui39.Env(night=False)
app = ui39.app
mw = env.mw
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.profiles import ProfileManager  # noqa: E402
from aqt.qt import QEvent, QObject, QWidget  # noqa: E402
from aqt.webview import AnkiWebView  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.core import pagescale  # noqa: E402
from kioku.custom.system import eventfilter  # noqa: E402

init = aqt.AnkiApp.__init__
around, fn = [], init
while fn is not None:  # (the text size's own and the opening screen's are around it too)
    around.append(getattr(fn, "_kc_by", ""))
    fn = getattr(fn, "__wrapped__", None)
check("sharp windows: RATIO checked as the QApplication is made (AnkiApp's constructor)",
      sum(".pagescale." in by for by in around) == 1, around)
saved = ProfileManager.setupMeta, AnkiWebView.evalWithCallback
pagescale.install()  # a second install wraps AnkiApp once only
ProfileManager.setupMeta, AnkiWebView.evalWithCallback = saved
check("... once, however often it's installed", aqt.AnkiApp.__init__ is init)


asked = []


class Web:
    def width(self):
        return 393


real_eval = saved[1]
try:
    AnkiWebView.evalWithCallback = lambda self, js, cb: asked.append(js)
    pagescale.install()
    pagescale.RATIO[0] = 1.0
    AnkiWebView.evalWithCallback(Web(), "document.documentElement.offsetHeight", None)
    bar = pagescale.page_to_qt(100, 393, Web()), pagescale.page_to_qt(100, 0, Web())
finally:
    ProfileManager.setupMeta, AnkiWebView.evalWithCallback = saved
check("... at 1.0 a bar's height is the page's own (as with Sharp off)",
      asked == ["document.documentElement.offsetHeight"] and bar == (100, 100),
      (asked, bar))
check("pagescale's unused status() gone (it said Qt was at 100%)", not hasattr(pagescale, "status"))

sys.path.insert(0, ROOT)
from tools.ipa import points  # noqa: E402

check("the build checks the new patch point (aqt.AnkiApp)",
      ("app_packages/aqt/__init__.py", "class AnkiApp(", "page sizes in Qt's") in points.listed())
source = open(os.path.join(paths.APP, "app_packages", "aqt", "__init__.py"), encoding="utf-8").read()
run = source.split("\ndef _run(", 1)[1].split("\ndef ", 1)[0]
check("... found once in the app's Anki; its _run sets the scale after setupMeta, before the QApplication",
      source.count("class AnkiApp(") == 1
      and run.index("pm.setupMeta()") < run.index('os.environ["QT_SCALE_FACTOR"] = str(pm.uiScale())')
      < run.index("app = AnkiApp("))

# --- 4. profiling's sampler -------------------------------------------------------------------------

from kioku.custom.usage import profiling, sampler as profile_sampler, stalls, steps  # noqa: E402


class Code:
    def __init__(self, filename, name):
        self.co_filename, self.co_name = filename, name


class Frame:
    reads = 0

    def __init__(self, filename, name, back=None):
        self.f_code, self._back = Code(filename, name), back

    @property
    def f_back(self):
        Frame.reads += 1
        return self._back


def stack(*calls):
    """Innermost last, as sys._current_frames() gives the innermost frame."""
    frame = None
    for filename, name in calls:
        frame = Frame(filename, name, frame)
    return frame


outer = [(f"/app/aqt/x{i}.py", f"f{i}") for i in range(80)]
waiting = stack(*outer, ("/lib/python3.13/threading.py", "wait"))
Frame.reads = 0
where = profile_sampler.where(waiting)
check("profiling's sampler: a waiting thread is \"idle\" without walking its stack",
      where == "idle" and Frame.reads == 0, (where, Frame.reads))
busy = stack(*outer, ("/docs/addons21/rt_rwkv/__init__.py", "on_show"), ("/app/aqt/reviewer.py", "_showAnswer"))
Frame.reads = 0
where = profile_sampler.where(busy)
check("... a busy one: where, and the add-on that called it, reading only up to the add-on",
      where == "aqt/reviewer:_showAnswer ← addons21/rt_rwkv/__init__:on_show" and Frame.reads == 1,
      (where, Frame.reads))

# --- 5. Profiling on, off and on again: one set ---------------------------------------------------------

from anki._backend import RustBackend  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402


def layers(fn, module):
    """How many of this module's wrappers a function is in."""
    n = 0
    while fn is not None:
        n += getattr(fn, "_kc_by", "").startswith(f"kioku.custom.usage.{module}.")
        fn = getattr(fn, "__wrapped__", None)
    return n


def one_set():
    alive = [t.name for t in threading.enumerate() if t.is_alive()]
    return {
        "state hook": sum(1 for h in gui_hooks.state_did_change._hooks if h == steps._on_state),
        "answer hook": sum(1 for h in gui_hooks.reviewer_did_answer_card._hooks if h == steps._answered),
        "step timer": layers(Reviewer._answerCard, "steps"),
        "backend check": layers(RustBackend._run_command, "stalls"),
        "watchdog": alive.count("kc-watchdog"),
        "sampler": alive.count("kc-profiler"),
        "heartbeat": int(stalls._heart is not None and stalls._heart.isActive()),
        "app state": app.receivers(app.applicationStateChanged),
    }


def profiling_switch(want):
    mw.pm.meta[custom.config.KEY] = {**mw.pm.meta[custom.config.KEY], "profiling": want}
    custom.config._cache = None
    profiling.apply()


profiling_switch(True)
first = one_set()
dog, sampler, heart = stalls._watchdog, steps._sampler, stalls._heart
profiling_switch(False)
dog.join(3)
sampler.join(3)
check("Profiling off: its watchdog, sampler and heartbeat stop",
      not dog.is_alive() and not sampler.is_alive() and not heart.isActive() and one_set()["watchdog"] == 0)
profiling_switch(True)
again = one_set()
check("Profiling on, off and on again: one set of hooks, wrappers, threads and timers",
      again == first and all(v == 1 for k, v in again.items() if k != "app state"), (first, again))
profiling_switch(False)

# --- 6. the one event filter: windows, filters made later, code that can't be read -------------------


class WindowShows(QObject):
    """Like Kioku's window-order watcher: acts on Show only for a window."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def eventFilter(self, obj, evt):  # noqa: N802
        if evt.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
            self.seen.append(obj)
        return False


real_known, real_on = eventfilter._known, eventfilter.on
early, later = WindowShows(), WindowShows()
listing = [(early, {"Show"})]
try:
    eventfilter.on = lambda _name: True
    eventfilter._known = lambda: list(listing)
    app.installEventFilter(early)  # as Kioku installs its filters
    eventfilter.apply()
    dispatcher = eventfilter._one
    check("the one filter: a filter's Show only for windows (read from its code)",
          dispatcher is not None and (QEvent.Type.Show, early.eventFilter) in dispatcher.windows)
    top = QWidget()
    inner = QWidget(top)
    top.show()
    env.settle(2)
    check("... a window's Show reaches it, a widget's inside one doesn't need to", top in early.seen
          and inner not in early.seen, early.seen)
    inner.setParent(None)
    inner.show()
    env.settle(2)
    check("... a widget that becomes a window: its Show reaches it", inner in early.seen, early.seen)
    app.installEventFilter(later)  # a filter Kioku makes later
    shown = QWidget()
    shown.show()
    env.settle(2)
    check("... a filter Kioku makes later gets its events before it's taken", later.seen.count(shown) == 1,
          later.seen)
    listing.append((later, {"Show"}))
    eventfilter.apply()  # the next screen change
    last = QWidget()
    last.show()
    env.settle(2)
    check("... and once taken, each Show once (no longer also in the app's own list)",
          later.seen.count(last) == 1 and early.seen.count(last) == 1, (later.seen, early.seen))

    space = {}
    exec(compile("from aqt.qt import QObject\n"
                 "class Hidden(QObject):\n"
                 "    def eventFilter(self, obj, evt):\n"
                 "        return False\n", "<kioku module without its source>", "exec"), space)
    hidden_cls = space["Hidden"]
    check("a filter whose code can't be read: not taken (types unknown), none of its types only for windows",
          eventfilter._types_in(hidden_cls) is None and eventfilter._window_types(hidden_cls, {"Show", "Hide"}) == set())
    import kioku.webengine as webengine

    webengine._popup_watcher = hidden = hidden_cls()
    eventfilter._known = real_known
    check("... Kioku's popup watcher so: left as Kioku installed it", all(o is not hidden for o, _ in eventfilter._known()))
    del webengine._popup_watcher
finally:
    eventfilter._known, eventfilter.on = real_known, real_on

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
