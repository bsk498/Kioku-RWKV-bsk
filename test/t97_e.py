"""-97, the start: what the first screen doesn't need waits (later.py), Python's clean-up of memory stays off while the
app loads and never walks what was loaded (gcquiet.py), compat looks at windows without loading them, and the start
guard counts from the kit's first hook. Needs KIOKU_APP and KIOKU_REAL.

    python3 t97_e.py
"""
import builtins
import gc
import importlib.util
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

LIBRARIES = ("bs4", "soupsieve", "asyncio", "markdown")


def start(docs: str) -> None:
    """A start up to Anki being imported, in the app's order, in a process of its own; prints what it found."""
    paths.fakes(real_aqt=True)
    logging.disable(logging.CRITICAL)
    from kioku.custom.core import later
    from kioku.custom.core import start as kit

    off = ""
    if docs != "-":
        off = kit._why_off(docs)
        if not off:
            later.begin()
    out = {"off": off, "gc": gc.isenabled()}
    plain, threads = builtins.__import__, set()
    load = later._with_stand_ins

    def stand_ins(libraries):
        around = load(libraries)
        return lambda module, run: (threads.update(t.name for t in threading.enumerate()), around(module, run))

    if docs != "-" and not off:
        for name, libraries in later.WAITING.items():
            later._watch(name, stand_ins(libraries))
    import aqt
    import aqt.addons
    import aqt.editor_legacy
    import aqt.errors
    import aqt.mediasrv

    out["import"] = builtins.__import__ is plain
    out["threads"] = sorted(threads)
    out["not loaded by Anki's start"] = [n for n in later.WAITING if n not in sys.modules]

    windows = lambda: sorted(m[10:] for m in sys.modules if m.startswith("aqt.forms."))
    out["loaded"] = [m for m in LIBRARIES if m in sys.modules]
    out["windows"] = windows()
    if docs == "-" or off:
        print(json.dumps(out))
        return

    from kioku import custom
    from kioku.custom.core import compat
    from kioku.custom.settings import prefswindow
    from kioku.custom.system import gcquiet

    # the kit's own patch of a form nobody has asked for
    later.when_imported("aqt.forms.preferences", "sheet", prefswindow._patch_form)
    out["compat"] = compat._anki_windows()
    out["for compat"] = [m for m in ("aqt.customstudy", "aqt.studydeck") if m in sys.modules]
    out["still"] = "aqt.forms.preferences" in sys.modules, windows() == out["windows"]

    # Anki's first clean-up: nothing that was loaded is walked, and it leaves the automatic one off
    aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={custom.config.KEY: {}}))
    custom.core.start._backend_ready = True
    from aqt.main import AnkiQt

    collect, seen = gc.collect, []
    gc.collect = lambda *a: seen.append((len(gc.get_objects()), gc.get_freeze_count()))
    gcquiet._patch_first_collection()
    everything = len(gc.get_objects())
    AnkiQt.disable_automatic_garbage_collection(None)
    out["first"] = everything, seen, gc.isenabled()
    gcquiet._settled()
    out["later"] = len(seen)
    keep = [[] for _ in range(gcquiet.MANY + 5000)]
    gcquiet._settled()
    out["many"] = len(seen), len(keep), len(gc.get_objects())
    gc.unfreeze()
    aqt.mw.pm.meta[custom.config.KEY] = {"enabled": False}
    AnkiQt.disable_automatic_garbage_collection(None)
    out["switched off"] = seen[-1]
    gc.collect = collect

    # an add-on's folder comes first on the path (aqt.addons does that), with copies of its own in it
    theirs = tempfile.mkdtemp()
    for n in ("bs4", "asyncio", "markdown", "jinja2"):
        with open(os.path.join(theirs, n + ".py"), "w") as f:
            f.write("raise RuntimeError('theirs')\n")
    sys.path.insert(0, theirs)

    # used, each is the real one
    import aqt.forms

    BeautifulSoup, Tag = aqt.editor_legacy.BeautifulSoup, aqt.editor_legacy.bs4.Tag
    soup = BeautifulSoup("<b>a</b>", "html.parser")

    async def answer() -> int:
        return 7

    import flask  # (as an add-on with a page of its own would)

    app = flask.Flask("theirs", root_path=theirs)

    @app.template_filter("loud")
    def loud(text):
        return text.upper()

    with app.test_request_context("/?a=1"):
        page = flask.render_template_string("{{ 'a' | loud }}{% if request.args.a %}{{ '<b>' }}{% endif %}")
    out["used"] = [isinstance(soup, BeautifulSoup), isinstance(soup.b, Tag), aqt.mediasrv.asyncio.run(answer()),
                   aqt.errors.markdown("*a*"), aqt.addons.markdown.markdown(
                       "<div markdown='1'>*a*</div>", extensions=[aqt.addons.md_in_html.makeExtension()]), page]
    out["names"] = len([n for n in dir(aqt.forms) if not n.startswith("_")])
    out["form"] = aqt.forms.addcards.Ui_Dialog.__name__, "addcards" in windows()
    from aqt.forms import browserdisp

    out["from"] = browserdisp.__name__
    try:
        aqt.forms.nothing
    except AttributeError as e:
        out["no such window"] = str(e)
    out["sheet"] = hasattr(aqt.forms.preferences.Ui_Preferences.setupUi, "_kc_by")
    out["waiting"] = sorted(later._places), sorted(n for n in later._around if not n.startswith("aqt.forms"))
    every: dict = {}
    exec("from aqt.forms import *", every)
    out["star"] = len([n for n in every if not n.startswith("_")]), len(windows())
    out["problems"] = compat.problems
    print(json.dumps(out))


if sys.argv[1:2] == ["--start"]:
    start(sys.argv[2])
    sys.exit()

paths.fakes()
from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import compat, fastpb, later, safestart  # noqa: E402

logging.disable(logging.CRITICAL)
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


# --- the helper, on files of its own --------------------------------------------------------------------
folder = tempfile.mkdtemp()
sys.path.insert(0, folder)
FILES = {
    "kclib": "class Thing:\n    def __init__(self, x=0): self.x = x\ndef make(x): return ('made', x)\n",
    "kcuser": "import kclib\nfrom kclib import Thing\ndef use(): return Thing(3)\ndef mine(t): return isinstance(t, Thing)\n",
    "kcsub": "from kclib import Thing\nclass Sub(Thing): pass\n",
    "kcnow": "import kclib\nVALUE = kclib.make(2)\n",
    "kcodd": "import kclib\nfrom kclib import Thing\nassert type(Thing) is type\n",
    "kcouter": "import kclib\nimport sys\nHELD = 'kclib' in sys.modules\nimport kcinner\n",
    "kcinner": "import kclib\nfrom kclib import Thing\nKIND = type(kclib).__name__, type(Thing).__name__\n",
    "kcslow": "import time\ntime.sleep(.3)\nimport kcruns\nkcruns.RUNS.append(1)\nclass Thing: pass\n",
    "kcruns": "RUNS = []\n",
    "kcslowuser": "import kcslow\nfrom kcslow import Thing\n",
    "kcbroken": "import kclib\nraise ValueError('its own')\n",
    "kcplain": "def text(): return 'plain'\n",
    "kccopy": "from kcplain import text\n",
    "kcbad": "x = 1\n",
}
for name, text in FILES.items():
    with open(os.path.join(folder, name + ".py"), "w") as f:
        f.write(text)
plain_import = builtins.__import__


def fresh(user, library="kclib"):
    """user imported with the library stood in for, as Anki's files are."""
    for name in (user, library):
        sys.modules.pop(name, None)
    later._watch(user, later._with_stand_ins((library,)))
    return __import__(user)


m = fresh("kcuser")
check("a library waits when the file that imports it loads", "kclib" not in sys.modules, m.Thing)
thing = m.use()
check("... used, it is the real one", (thing.x, type(thing).__module__, m.mine(thing), m.mine(1), m.kclib.make(1))
      == (3, "kclib", True, False, ("made", 1)) and sys.modules["kclib"].__spec__ is not None)
check("... also for a file that builds on a class of it", fresh("kcsub").Sub.__mro__[1] is sys.modules["kclib"].Thing)
check("... and for one that calls it as it loads", fresh("kcnow").VALUE == ("made", 2))
check("a file that can't load with a stand-in is loaded once more with the library",
      isinstance(fresh("kcodd").Thing, type) and "kcodd" in sys.modules)
try:
    fresh("kcbroken")
    said = ""
except ValueError as e:
    said = str(e)
check("a file with an error of its own says so as before", said == "its own" and "kcbroken" not in sys.modules, said)
m = fresh("kcouter")
check("only that file has stand-ins: a file it imports on the way has the library itself, and sys.modules never holds one",
      m.HELD is False and m.kcinner.KIND == ("module", "type") and isinstance(m.kclib, later.Later), (m.HELD, m.kcinner.KIND))
check("Python's own import is back after each", builtins.__import__ is plain_import)

m, got = fresh("kcslowuser", "kcslow"), []
both = [threading.Thread(target=lambda: got.append(type(m.Thing())), name=str(i)) for i in range(4)]
for t in both:
    t.start()
import kcslow  # noqa: E402  (a fifth, by itself)

for t in both:
    t.join()
check("asked for by several threads at once, and by an import: loaded once, one class for all",
      sys.modules["kcruns"].RUNS == [1] and set(got) == {kcslow.Thing} and len(got) == 4, (sys.modules["kcruns"].RUNS, got))

addon = tempfile.mkdtemp()
with open(os.path.join(addon, "kclib.py"), "w") as f:
    f.write("class Thing: pass\ndef make(x): return 'theirs'\n")
m = fresh("kcuser")
later._own_copy("kclib")
sys.path.insert(0, addon)
found = importlib.util.find_spec("kclib").origin  # (looked for, not loaded)
import kclib  # noqa: E402

check("an add-on with a copy of its own, first on the path, gets the app's, as when that was loaded already",
      kclib.make(1) == ("made", 1) and found == os.path.join(folder, "kclib.py") and m.kclib.make(1) == ("made", 1), (found, kclib))
del sys.modules["kclib"]
import kclib  # noqa: E402

check("... and its own when it takes the app's out first", kclib.make(1) == "theirs", kclib)
sys.path.remove(addon)

ran = []
later.when_imported("kcuser", "there already", lambda: ran.append("now"))
check("when_imported: at once for a module that is loaded", ran == ["now"])


def patch():
    sys.modules["kcplain"].text = lambda: "patched"


later.when_imported("kcplain", "a late patch", patch)
check("... not loaded for the patch", "kcplain" not in sys.modules)
import kccopy  # noqa: E402

check("... patched before another file copies the name out of it", kccopy.text() == "patched")
problems = list(compat.problems)
later.when_imported("kcbad", "a late feature", lambda: {}["moved"])
import kcbad  # noqa: E402

check("... one that fails is told to compat like the others, and Anki's file loads",
      compat.problems[len(problems):] == ["a late feature: KeyError: 'moved'"] and kcbad.x == 1, compat.problems)
compat.problems[:] = problems
order = []
sys.modules.pop("kclib", None)
for name in ("kcuser", "kclib"):
    sys.modules.pop(name, None)
later._watch("kcuser", later._with_stand_ins(("kclib",)))
later.when_imported("kcuser", "first", lambda: order.append(("first", "kclib" in sys.modules)))
later.when_imported("kcuser", "second", lambda: order.append(("second", "kclib" in sys.modules)))
import kcuser  # noqa: E402,F401

check("... together with a stand-in, and in the order asked", order == [("first", False), ("second", False)], order)
check("nothing is left waiting", not any(n.startswith("kc") for n in later._around), later._around)

with open(os.path.join(paths.APP, "app_packages", "aqt", "forms", "__init__.py"), encoding="utf-8") as f:
    forms = f.read()
check("Anki's list of windows is one import, and is taken for one", later._ONLY_IMPORTS.fullmatch(forms) is not None)
check("... with anything else in it, it runs as it is", later._ONLY_IMPORTS.fullmatch(forms + "\nsetup()\n") is None)

# --- the start guard ------------------------------------------------------------------------------------
real_begin, calls = safestart.begin, []
installs = {n: getattr(__import__(f"kioku.custom.core.{n}", fromlist=[n]), "install") for n in ("safestart", "fastpb")}
try:
    safestart.begin = lambda *a, **k: calls.append(a) or "off for a reason"
    custom.before_anki(tempfile.mkdtemp())
    check("the guard is asked by the first hook, before anything of Anki loads", len(calls) == 1 and gc.isenabled(), calls)
    safestart.install = lambda off: calls.append(("install", off))
    fastpb.install = lambda: calls.append("fastpb")
    custom.apply()
    check("... once a start: the kit then stays off by its answer", calls[1:] == [("install", True), "fastpb"], calls)
finally:
    safestart.begin, safestart.install, fastpb.install = real_begin, installs["safestart"], installs["fastpb"]
    custom.core.start._off = None
    gc.enable()


# --- real starts ----------------------------------------------------------------------------------------
def run(docs):
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--start", docs], capture_output=True, text=True)
    try:
        return json.loads(p.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"error": p.stdout[-400:] + p.stderr[-1500:]}


plain = run("-")
check("(without it: every library and all of Anki's windows load)",
      plain.get("loaded") == list(LIBRARIES) and len(plain["windows"]) > 35 and plain["gc"], plain)
docs = tempfile.mkdtemp()
s = run(docs)
with open(os.path.join(docs, safestart.STATE)) as f:
    counted = json.load(f)["unfinished"]
check("a start: bs4, asyncio and markdown aren't loaded", s.get("loaded") == [], s)
check("... nor the windows' layouts, but the few it draws", len(s.get("windows", "x" * 99)) < 6, s.get("windows"))
check("... Python's clean-up is off while it loads", s.get("gc") is False)
check("... and it is counted before Anki loads", counted == 1, counted)
check("all nine files that wait for a library load with Anki, before add-ons, while no other thread runs",
      s.get("not loaded by Anki's start") == [] and s.get("threads") == ["MainThread"] and s.get("import"), s)
check("compat finds all of Anki's windows without loading one",
      (s.get("compat"), s.get("for compat"), s.get("still")) == ([], [], [False, True]), s)
everything, seen, on = s.get("first", (0, [(9e9, 0)], True))
check("Anki's first clean-up walks nothing that was loaded, and leaves the automatic one off",
      everything > 50000 and seen[0][0] < 2000 and seen[0][1] > 50000 and not on, s.get("first"))
check("4 s later: what came since is cleaned up, then set aside", s.get("later") == 2)
many = s.get("many", (9, 1, 9e9))
check("... only set aside when it is very much (RWKV's tables)", many[0] == 2 and many[2] < many[1], many)
check("Responsive UI off: Anki's own clean-up", s.get("switched off", (0, 1))[1] == 0, s.get("switched off"))
check("used, each library is the app's own, though an add-on's folder with others is first by then", s.get("used") == [True, True, 7, "<p><em>a</em></p>", "<div>\n<p><em>a</em></p>\n</div>", "A&lt;b&gt;"],
      s.get("used"))
check("a window's layout comes when it is asked for", s.get("form") == ["Ui_Dialog", True] and s.get("from") == "aqt.forms.browserdisp"
      and s.get("names", 0) >= len(plain["windows"]) and "nothing" in s.get("no such window", ""), s)
check("... all of them when all are asked for at once", s.get("star", (0, 1))[0] == s.get("star", (0, 1))[1] >= len(plain["windows"]),
      (s.get("star"), len(plain["windows"])))
check("the kit's patch of Preferences' form is on it as it comes", s.get("sheet") is True)
check("nothing waits any longer, and nothing went wrong", (s.get("waiting"), s.get("problems")) == ([[], []], []), s)


# --- starts after another, by the start guard's file ----------------------------------------------------
def state(**new):
    path = os.path.join(docs, safestart.STATE)
    if new:
        new = {**state(), **new}
        with open(path, "w") as f:
            json.dump(new, f)
    with open(path) as f:
        return json.load(f)


def light(s):
    return s.get("off") == "" and s.get("loaded") == [] and len(s.get("windows", "x" * 99)) < 6 and not s.get("gc", True)


def own(s):
    return s.get("loaded") == plain["loaded"] and s.get("windows") == plain["windows"] and s.get("gc") is True


s = run(docs)
check("the start after one that didn't finish is as the first, and is counted", light(s) and state()["unfinished"] == 2, s)
s = run(docs)
check("the third in a row is Kioku's own: everything loads as Anki has it", "2 times in a row" in s.get("off", "") and own(s), s)
s = run(docs)
check("... and so is each one after it, until the kit is turned on again", s.get("off") == state()["off"] != "" and own(s), s)
state(off="", unfinished=0, proven=False)  # (safestart.turn_on_next_start)
check("... then it is light again", light(run(docs)) and state()["unfinished"] == 1, state())
state(proven=True, unfinished=0)
check("a build that has started fine: light, and no longer counted", light(run(docs)) and state()["unfinished"] == 0, state())
state(key="another build", off="Kioku didn't finish starting")
check("another build's file: a first start", light(run(docs)) and (state()["unfinished"], state()["off"]) == (1, ""), state())
with open(os.path.join(docs, safestart.STATE), "w") as f:
    f.write("{")
check("a file cut short: a first start", light(run(docs)) and state()["unfinished"] == 1, state())
with open(os.path.join(docs, safestart.KIOKU_REQUEST), "w"):
    pass
s = run(docs)
check("Kioku's safe mode asked for: its own start, and the request is left for it", "safe mode" in s.get("off", "") and own(s)
      and os.path.exists(os.path.join(docs, safestart.KIOKU_REQUEST)) and state()["unfinished"] == 1, s)

print(f"{N[0] - len(FAILS)} of {N[0]} passed" if FAILS else f"all {N[0]} passed")
sys.exit(1 if FAILS else 0)
