"""-127: the pieces everything in the kit stands on: patch (around one of Anki's functions), pages (what goes into Anki's
web pages and what they say back), assets (web/'s files), start's list, api (what an add-on may ask)."""
import ast
import glob
import os
import re
import subprocess
import sys
import tempfile
import types

import paths

paths.fakes(real_aqt=True)
from aqt import gui_hooks  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom import api  # noqa: E402
from kioku.custom.core import assets, guard, pages, patch, start  # noqa: E402

KIT = os.path.dirname(os.path.abspath(custom.__file__))
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


# --- patch --------------------------------------------------------------------------------------------------------
class Anki:
    def grade(self, ease, *, quick=False):
        """Anki's."""
        return ["anki", ease, quick]

    @staticmethod
    def loose(x):
        return x * 2

    def ends(self):
        raise ValueError("no")


class Bar(Anki):
    pass


def feature():
    @patch.around(Anki, "grade")
    def grade(plain, self, ease, **more):
        return plain(self, ease + 1, **more) + ["kit"]


feature()
check("around: the plain one is called, and what is put there stands", Anki().grade(1, quick=True) == ["anki", 2, True, "kit"])
feature()
check("around: installed twice is once", Anki().grade(1) == ["anki", 2, False, "kit"])
check("around: its name and text stay Anki's", (Anki.grade.__name__, Anki.grade.__doc__) == ("grade", "Anki's."))


@patch.around(Anki, "grade")
def outer(plain, self, ease, **more):
    return plain(self, ease, **more) + ["outer"]


feature()
check("around: once also under what another feature put around it", Anki().grade(1) == ["anki", 2, False, "kit", "outer"])
patch.around(Anki, "loose")(lambda plain, x: plain(x) + 1)
check("around: a static function stays one", Anki.loose(2) == 5 and Anki().loose(2) == 5)
patch.around(Bar, "grade")(lambda plain, self, ease: ["bar", *plain(self, ease)])
check("around: one it inherits, for this class alone", Bar().grade(1)[0] == "bar" and Anki().grade(1)[0] == "anki")
try:
    patch.around(Anki, "moved")(lambda plain: None)
    check("around: a name that an update moved says so", False)
except AttributeError as e:
    check("around: a name that an update moved says so", "Anki.moved" in str(e), e)
ran = []
patch.after(Anki, "ends", lambda: ran.append(1))
try:
    Anki().ends()
except ValueError:
    ran.append("raised")
check("after: also when Anki's raised, which goes on", ran == [1, "raised"], ran)
check("points: each once, in order", [p[0] for p in patch.points()] == ["Anki.grade", "Anki.grade", "Anki.loose", "Bar.grade", "Anki.ends"],
      patch.points())

# --- pages --------------------------------------------------------------------------------------------------------
Reviewer, Overview = type("Reviewer", (), {}), type("Overview", (), {})


def draw(context):
    content = types.SimpleNamespace(body="", head="", css=[], js=[])
    gui_hooks.webview_will_set_content(content, context)
    return content.body


def one(content, _context):
    content.body += "1"


def broken(content, _context):
    raise RuntimeError("made up")


def every(content, _context):
    content.body += "e"


before = len(gui_hooks.webview_will_set_content._hooks)
pages.dress(one, "Reviewer")
pages.dress(broken, "Reviewer")
pages.dress(every)
pages.dress(one, "Reviewer")
check("dress: by screen, in order, each once; one that fails leaves the rest", (draw(Reviewer()), draw(Overview())) == ("1e", "e"))
check("dress: one callback in Anki's hook", len(gui_hooks.webview_will_set_content._hooks) == before + 1)
check("dress: the failure is in Diagnostics", "broken" in guard.status(), guard.status())


def say(message, context=None):
    return gui_hooks.webview_did_receive_js_message((False, None), message, context)


got = []
pages.listen("kc-t", lambda rest, _c: got.append(rest) or "yes")
pages.listen("kc-t-line", lambda rest, _c: got.append("line " + rest))
pages.listen("kc-r", lambda rest, _c: 1 / 0, "Reviewer")
check("listen: with and without a colon, its answer to the page", say("kc-t") == (True, "yes") and say("kc-t:a:b") == (True, "yes") and got == ["", "a:b"], got)
check("listen: the whole name, not its beginning", say("kc-t-line:5") == (True, None) and got[-1] == "line 5")
check("listen: not the kit's: passed on", say("ans") == (False, None) and say("kc-nobody:1") == (False, None))
check("listen: another screen's: passed on", say("kc-r", Overview()) == (False, None))
check("listen: an error is counted, the message taken", say("kc-r", Reviewer()) == (True, None) and "kept" not in guard.status())
check("listen: what another took stays taken", gui_hooks.webview_did_receive_js_message((True, 5), "ans", None) == (True, 5))
for name in ("t", "kc-t:"):
    try:
        pages.listen(name, print)
        check(f"listen: {name!r} is no name", False)
    except ValueError:
        check(f"listen: {name!r} is no name", True)
try:
    pages.listen("kc-t", print)
    check("listen: one listener to a name", False)
except ValueError:
    check("listen: one listener to a name", True)

# --- assets -------------------------------------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    kept, assets.WEB = assets.WEB, tmp
    with open(os.path.join(tmp, "a.css"), "w") as f:
        f.write("/* why */\n.a {\n  top: __TOP__px; /* 2 */\n}\n")
    with open(os.path.join(tmp, "a.js"), "w") as f:
        f.write("// why\nvar u = 'http://x';\n  f(__A__); // stays\n")
    got = assets.load("a.css", TOP=4)
    check("assets: a value put in, comments and indentation out", re.sub(r"\s+", " ", got) == ".a { top: 4px; }" and "\n " not in got, repr(got))
    check("assets: a script keeps what is on a line with code", assets.load("a.js", A=1) == "var u = 'http://x';\nf(1); // stays", assets.load("a.js", A=1))
    for more in ({}, {"TOP": 1, "LEFT": 2}):
        try:
            assets.load("a.css", **more)
            check(f"assets: {sorted(more)} given: an error", False)
        except ValueError:
            check(f"assets: {sorted(more)} given: an error", True)
    assets.WEB = kept
    assets._text.cache_clear()

# every file of web/ is a page's, every page's is there, and JavaScript is JavaScript
sources = {p: open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(KIT, "**", "*.py"), recursive=True)}
trees = {p: ast.parse(text) for p, text in sources.items()}
used = {x.args[0].value for t in trees.values() for x in ast.walk(t)
        if isinstance(x, ast.Call) and ast.unparse(x.func) in ("assets.load", "assets.style", "assets.script") and x.args and isinstance(x.args[0], ast.Constant)}
there = {os.path.relpath(p, assets.WEB).replace(os.sep, "/") for p in glob.glob(os.path.join(assets.WEB, "*", "*.*"))}
check("web/: every file is used, and every one used is there", used == there, sorted(used ^ there))
scripts = [os.path.join(assets.WEB, n) for n in sorted(there) if n.endswith(".js")]
runs = [(p, subprocess.Popen(["node", "--check", p], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)) for p in scripts]
bad = [(os.path.basename(p), run.communicate()[1][:300]) for p, run in runs if run.wait()]
check(f"web/: node reads all {len(scripts)} scripts", not bad, bad)

# --- the layout ---------------------------------------------------------------------------------------------------
check("start: each feature once", len(set(start.FEATURES)) == len(start.FEATURES))
modules = {os.path.relpath(p, KIT)[:-3].replace(os.sep, "."): t for p, t in trees.items() if not p.endswith("__init__.py")}
check("start: every feature has a module with install()", all(any(isinstance(x, ast.FunctionDef) and x.name == "install" for x in modules[n].body) if n in modules
                                                               else False for n in start.FEATURES))
check("every module says what it is for", not [n for n, t in modules.items() if not ast.get_docstring(t)], [n for n, t in modules.items() if not ast.get_docstring(t)])
named = {k for s in sources.values() for k in re.findall(r"""\bon\(["'](\w+)["']\)""", s)}
check("every switch that is asked has its default", named <= set(custom.config.DEFAULTS), sorted(named - set(custom.config.DEFAULTS)))

# --- api ----------------------------------------------------------------------------------------------------------
asked = set()
for p in glob.glob(os.path.join(os.path.dirname(paths.HERE), "addons", "rt_rwkv", "**", "*.py"), recursive=True):
    text = open(p, encoding="utf-8").read()
    asked |= set(re.findall(r"\bapi\.(?!py\b)(\w+)", text)) | set(re.findall(r'\bkit\("(\w+)"', text))
    check(f"{os.path.basename(p)} asks the kit by its api only", not re.search(r"kioku\.custom(?! import api\b)[. ]+(?!import api)\w", re.sub(r'"[^"]*"|#.*', "", text)))
check("api: has all that Remaining Time asks for", asked and asked <= {n for n in dir(api) if not n.startswith("_")}, sorted(asked))

print("FAILED: " + ", ".join(failed) if failed else "all passed")
sys.exit(bool(failed))
