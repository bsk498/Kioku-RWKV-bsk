"""-138: what a start imports, in one file (tools/ipa/bytecode.py writes it, custom/core/onefile.py reads it).

A small app is made as Kioku's is laid out (python/lib, app, app_packages) with the real kit in it, and started in
processes of their own: with the file, without it, and with broken, foreign and older ones. Then the real IPA is patched
and every module in the file is compared with its own file in the new IPA.

    python3 t138_onefile.py          needs KIOKU_IPA for the last part
"""

from __future__ import annotations

import importlib.util
import json
import marshal
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from tools.ipa import bytecode  # noqa: E402

FAILS, N = [], [0]
V = f"{sys.version_info[0]}.{sys.version_info[1]}"


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


# --- the small app ----------------------------------------------------------------------------------------------------
FILES = {
    f"python/lib/python{V}/libmod.py": "HERE = 'the standard library'\n",
    f"python/lib/python{V}/stat.py": "HERE = 'Python has it in itself'\n",
    f"python/lib/python{V}/lib-dynload/fast.so": "",
    f"python/lib/python{V}/fast.py": "HERE = 'the slow one'\n",
    "app/kioku/__main__.py": "from kioku import own\ndef main():\n    from kioku import inner\n",
    "app/kioku/own.py": "HERE = 'kioku'\n",
    "app/kioku/inner.py": "HERE = 'inside a function of kioku'\n",
    "app/twice.py": "HERE = 'app'\n",
    "app_packages/twice.py": "HERE = 'app_packages'\n",
    "app_packages/aqt/__init__.py": "import plain, pk, twice, fast, libmod, stat\ntry:\n    import missing.altogether\n"
    "except ModuleNotFoundError:\n    pass\n",
    "app_packages/aqt/gui_hooks.py": "main_window_did_init = []\n",
    "app_packages/aqt/main.py": """from __future__ import annotations
import typing
from pk import sub, deep
from spread.inner import HERE
from pk.withnative import x
from . import helper, gui_hooks
try:
    import better
except ImportError:
    import worse
if typing.TYPE_CHECKING:
    import typed
if __name__ == "__main__":
    import tried
def setup():
    from aqt import screen
class Window:
    import inclass
""",
    "app_packages/aqt/helper.py": "def used_later():\n    import seldom\nclass Helper:\n    def later(self):\n"
    "        import inmethod\n",
    "app_packages/aqt/screen.py": "HERE = 'inside a function of the main window'\n",
    "app_packages/plain.py": "HERE = 'the app'\n\n\ndef fails():\n    raise ValueError('here')  # the line itself\n",
    "app_packages/pk/__init__.py": "HERE = 'the app'\n",
    "app_packages/pk/sub.py": "HERE = 'the app'\nfrom . import sibling\n",
    "app_packages/pk/sibling.py": "HERE = 'the app'\n",
    "app_packages/pk/data.txt": "data of the package",
    "app_packages/pk/deep/__init__.py": "HERE = 'the app'\n",
    "app_packages/pk/withnative.py": "x = 'the source'\n",
    f"app_packages/pk/withnative.cpython-{V.replace('.', '')}-iphoneos.fwork": "",
    "app_packages/spread/inner.py": "HERE = 'a package without __init__'\n",
    **{f"app_packages/{n}.py": "" for n in ("better", "worse", "typed", "tried", "inclass", "inmethod", "seldom")},
    "app_packages/bs4/__init__.py": "",  # (one of core/later.py's: loaded when it is used)
}
TMP = tempfile.mkdtemp(prefix="kc-onefile-")
APP = os.path.join(TMP, "Kioku.app")
KIT = os.path.join(APP, "app", "kioku", "custom")
PACK = os.path.join(KIT, bytecode.ONE_FILE)
BUILD = os.path.join(KIT, "BUILD.json")


def write(path, text):
    path = os.path.join(APP, path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def build():
    """As patch_ipa.py does it: the bytecode, the one file, BUILD.json with its mark."""
    # (in a process of its own: compileall's helpers would run this file again)
    code = "import sys; from tools.ipa import bytecode; print(bytecode.precompile(sys.argv[1]))"
    said = subprocess.run([sys.executable, "-c", code, APP], cwd=ROOT, capture_output=True, text=True).stdout
    made = bytecode.one_file(APP, KIT)
    write(BUILD, json.dumps({"kit": "x", bytecode.MARK: made[bytecode.MARK]}, indent=1))
    return said, made


def table():
    with open(PACK, "rb") as f:
        whole = f.read()
    at = len(bytecode.FORMAT) + 4 + 64
    room = int.from_bytes(whole[at + 8 : at + 12], "big")
    folders, modules = marshal.loads(whole[at + 12 : at + 12 + room])
    return whole, folders, modules


FIRST = """
import json, os, sys
app = os.environ["APP"]
opened = []
sys.addaudithook(lambda what, args: what == "open" and isinstance(args[0], str) and opened.append(args[0]))
sys.path[:] = [f"{app}/python/lib/python{V}", *[p for p in sys.path if p.endswith(("/lib-dynload", f"/python{V}"))],
               f"{app}/app", f"{app}/app_packages"]
import logging
logged = []
logging.basicConfig(level=logging.INFO, handlers=[type("H", (logging.Handler,), {
    "emit": lambda self, r: logged.append((r.levelname, r.getMessage()))})()])
from kioku.custom.core import onefile
out = {}
""".replace("{V}", V)


def run(code, begin=True, **env):
    """A process with the small app on its path; `out` comes back, with what was logged and opened."""
    code = f"{FIRST}{'onefile.begin()' if begin else ''}\n{code}\nprint('OUT' + json.dumps([out, logged, opened]))\n"
    env = {**os.environ, "APP": APP, **env}
    r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    lines = [line for line in r.stdout.splitlines() if line.startswith("OUT")]
    if not lines:
        return {"error": r.stderr[-1500:]}, [], []
    return json.loads(lines[0][3:])


for name, text in FILES.items():
    write(name, text)
shutil.copytree(os.path.join(ROOT, "custom"), KIT, ignore=shutil.ignore_patterns("__pycache__", "user_files"))
said, made = build()
whole, folders, modules = table()

# --- what is in it ----------------------------------------------------------------------------------------------------
check("the build says so", said.startswith("bytecode for") and "also in one file" in made["text"], (said, made))
check(
    "what Kioku, the kit's features and Anki's main window import",
    {
        "kioku.own",
        "kioku.inner",
        "kioku.custom.core.start",
        "kioku.custom.system.opening",
        "aqt",
        "aqt.main",
        "aqt.helper",
        "aqt.screen",
        "plain",
        "pk",
        "pk.sub",
        "pk.sibling",
        "pk.deep",
        "spread.inner",
        "libmod",
        "better",
        "inclass",
    }
    <= set(modules),
    sorted(n for n in modules if not n.startswith("kioku.custom")),
)
check(
    "not what is imported later, for typing, for lack of a better one, or by nobody",
    not {"seldom", "typed", "tried", "worse", "inmethod", "bs4", "kioku.__main__", "kioku.custom.settings.whatsnew"}
    & set(modules),
    sorted(modules),
)
check(
    "nor a module that is native here or there, or that two of the app's folders have",
    not {"pk.withnative", "fast", "twice"} & set(modules),
)
check("nor one that Python has in itself", not {"stat", "os"} & set(modules))
order = list(modules)
check(
    "in the order a start asks for them",
    order.index("aqt")
    < order.index("pk")
    < order.index("aqt.main")
    < order.index("pk.sub")
    < order.index("pk.sibling"),
    order,
)
wrong = []
for name, (folder, package, at, size) in modules.items():
    source = os.path.join(APP, folders[folder], *name.split(".")) + ("/__init__.py" if package else ".py")
    with open(importlib.util.cache_from_source(source), "rb") as f, open(source, "rb") as s:
        own, text = f.read(), s.read()
    if whole[at : at + size] != own or own[8:16] != importlib.util.source_hash(text):
        wrong.append(name)
check(f"each of the {len(modules)} is its own .pyc, made of its source", not wrong and len(modules) > 100, wrong)

# --- a module looks the same ------------------------------------------------------------------------------------------
LOOK = """
import importlib, importlib.resources, inspect, pkgutil, re, traceback
NAMES = ("plain", "pk", "pk.sub", "pk.deep", "spread.inner", "libmod", "kioku.own", "kioku.custom.core.compat",
         "aqt.main")
for name in NAMES:
    importlib.import_module(name)
out["used"], out["opened"] = onefile._s.used, list(opened)
def look(name):
    m = sys.modules[name]; s = m.__spec__; l = m.__loader__
    return [m.__file__, m.__cached__, m.__package__, list(getattr(m, "__path__", [])), type(l).__qualname__, l.path,
            sorted(vars(l)), s.name, s.origin, s.cached, s.has_location, s.parent, s.submodule_search_locations,
            re.sub(" at 0x[0-9a-f]+", "", repr(s)), repr(m), sorted(n for n in vars(m) if n.startswith("__")),
            l.get_code(name).co_filename]
out["looks"] = {n: look(n) for n in NAMES}
import pk, plain
out["resource"] = importlib.resources.files("pk").joinpath("data.txt").read_text()
out["get_data"] = pkgutil.get_data("pk", "data.txt").decode()
out["iter"] = [m.name for m in pkgutil.iter_modules(pk.__path__)]
out["walk"] = importlib.util.find_spec("pk.sibling").origin
out["source"] = inspect.getsource(plain.fails)
try:
    plain.fails()
except ValueError:
    out["traceback"] = traceback.format_exc()
first = pk.sub
del sys.modules["pk.sub"], sys.modules["plain"]
import pk.sub, plain as again
out["twice"] = [pk.sub is not first, again is not plain, again.HERE]
out["reload"] = importlib.reload(again).HERE
"""
(with_it, logged, _), (without, _, _) = run(LOOK), run(LOOK, begin=False)
used, _, opened, opened_own = (d.pop(k, None) for k in ("used", "opened") for d in (with_it, without))
check(
    "the same with it as without: __file__, __spec__, __path__, the loader, the code's file",
    with_it.get("looks") and with_it["looks"] == without["looks"],
    (with_it, without),
)
check(
    "... a package's data, its list of modules, a function's source, a traceback's line, imported twice, reloaded",
    with_it == without and "# the line itself" in with_it["traceback"] and with_it["twice"] == [True, True, "the app"],
    [(k, with_it.get(k), without.get(k)) for k in without if k != "looks"],
)
ours = [
    p
    for p in opened or ()
    if p.startswith(APP)
    and p.endswith(".pyc")
    and "/custom/" not in p
    and "/" + os.path.basename(p).split(".")[0] not in ("/twice", "/fast", "/withnative")
]
check(
    "they did come out of the one file: none of their own was opened",
    ours == [] and used >= 9 and any(os.path.basename(p).startswith("plain.") for p in opened_own),
    (used, ours),
)

# --- add-ons, and other copies ----------------------------------------------------------------------------------------
os.makedirs(os.path.join(TMP, "addons21", "theirs", "vendor", "pk"))
for path, text in {
    "plain.py": "HERE = 'the add-on'\n",
    "libmod.py": "HERE = 'the add-on'\n",
    "theirs/__init__.py": "import plain, pk.sibling, aqt.helper\nfrom .vendor.pk import sub\nHERE = [plain.HERE, "
    "pk.sibling.HERE, aqt.helper.__name__, sub.HERE]\n",
    "theirs/vendor/__init__.py": "",
    "theirs/vendor/pk/__init__.py": "",
    "theirs/vendor/pk/sub.py": "HERE = 'the add-on'\n",
}.items():
    with open(os.path.join(TMP, "addons21", path), "w") as f:
        f.write(text)
got, logged, opened = run(
    """
import pk, importlib
file = onefile._s.file
table = dict(onefile._s.table)
sys.path.insert(0, os.environ["ADDONS"])   # aqt/addons.py: AddonManager.__init__
import theirs
out["theirs"] = theirs.HERE
out["ended"] = [onefile._s.table == {}, onefile._s.file is None]
import libmod; out["libmod"] = libmod.HERE
import better; out["better"] = better.__file__
import sys as _s
del _s
import gc
out["refs"] = len(gc.get_referrers(file))
""",
    ADDONS=os.path.join(TMP, "addons21"),
)
check(
    "an add-on's own copies are its own, the app's modules it asks for the app's",
    got.get("theirs") == ["the add-on", "the app", "aqt.helper", "the add-on"],
    got,
)
check(
    "... and from its first import on the one file is let go",
    got.get("ended") == [True, True] and any("modules used" in m for _, m in logged),
    (got, logged),
)
check("... a module the app has too, the add-on's folder first", got.get("libmod") == "the add-on", got)
check(
    "... and one of the app's that wasn't loaded before", got.get("better", "").endswith("app_packages/better.py"), got
)
got, _, _ = run(
    """
import types
copy = types.ModuleType("pk"); copy.__path__ = [os.environ["COPY"]]; sys.modules["pk"] = copy
import pk.sub; out["sub"] = pk.sub.HERE
import plain; out["on"] = [plain.HERE, bool(onefile._s.table)]
""",
    COPY=os.path.join(TMP, "addons21", "theirs", "vendor", "pk"),
)
check(
    "another copy of a package: its modules are its own",
    got.get("sub") == "the add-on" and got["on"] == ["the app", True],
    got,
)
got, _, _ = run("""
import importlib.util
from importlib.machinery import PathFinder, ModuleSpec
out["place"] = sys.meta_path.index(onefile._Finder) + 1 == sys.meta_path.index(PathFinder)
class First:
    @staticmethod
    def find_spec(name, path=None, target=None):
        return ModuleSpec("plain", First) if name == "plain" else None
    create_module = staticmethod(lambda spec: None)
    exec_module = staticmethod(lambda module: setattr(module, "HERE", "another finder"))
sys.meta_path.insert(0, First)
import plain; out["plain"] = plain.HERE
from kioku.custom.core import later
later.begin()
import aqt.main, bs4; out["later"] = bs4.__file__
onefile.install()
from aqt import gui_hooks
found = importlib.util.find_spec("kioku.own")  # (and not loaded)
for hook in gui_hooks.main_window_did_init: hook()
out["ended"] = onefile._s.file is None and not onefile._s.table
folder = "/proc/self/fd"  # (Linux's)
out["open"] = [f for f in os.listdir(folder) if os.path.realpath(f"{folder}/{f}").endswith("code.pack")] \\
    if os.path.isdir(folder) else []
out["late"] = found.loader.get_code("kioku.own").co_filename == found.origin
import pk.deep, worse; out["after"] = pk.deep.HERE
""")
check(
    "other finders go first (Kioku's own); Python's own comes right after",
    got.get("place") is True and got["plain"] == "another finder",
    got,
)
check("core/later.py and it get along", got.get("later", "").endswith("bs4/__init__.py"), got)
check(
    "the main window is there: it ends, and the rest loads as always",
    got.get("ended") is True and got["after"] == "the app",
    got,
)
check(
    "... the file is closed, also with a module found and not loaded, which then loads as always",
    got.get("open") == [] and got["late"] is True,
    got,
)

# --- missing, broken, foreign, old ------------------------------------------------------------------------------------
SEE = "import plain, pk.sub, aqt.main; out['here'] = [plain.HERE, pk.sub.HERE]; out['used'] = onefile._s.used\n"


def ignored(name, word):
    got, logged, _ = run(SEE)
    lines = [m for level, m in logged if level in ("WARNING", "ERROR")]
    check(
        name,
        got.get("here") == ["the app", "the app"] and got["used"] == 0 and len(lines) == 1 and word in lines[0],
        (got, logged),
    )


good = whole
os.remove(PACK)
ignored("missing: a line in the log, and each module from its own file", "isn't there")
for name, data, word in (
    ("empty", b"", "isn't one"),
    ("something else", b"\0" * 5000, "isn't one"),
    ("cut short", good[: len(good) // 2], "isn't whole"),
    ("for another Python", good.replace(importlib.util.MAGIC_NUMBER, b"\x01\x02\r\n", 1), "another Python"),
):
    with open(PACK, "wb") as f:
        f.write(data)
    ignored(f"{name}: the same", word)
head = len(bytecode.FORMAT) + 4 + 64 + 8 + 4
with open(PACK, "wb") as f:
    f.write(good[:head] + b"\xff" * 400 + good[head + 400 :])
ignored("a broken table: the same", "isn't used")
at, size = modules["pk"][2:]
with open(PACK, "wb") as f:
    f.write(good[: at + 16] + b"\xff" * (size - 16) + good[at + size :])
got, logged, _ = run(
    "import plain, pk.sub, aqt.main; out['here'] = [plain.HERE, pk.HERE, pk.sub.HERE]; out['on'] = "
    "bool(onefile._s.table)\n"
)
lines = [m for level, m in logged if level == "WARNING"]
check(
    "one broken piece: that module and all after it from their own files, one line",
    got.get("here") == ["the app"] * 3 and got["on"] is False and len(lines) == 1 and "pk is broken" in lines[0],
    (got, logged),
)

write("app_packages/plain.py", "HERE = 'the app'\nNEW = True\n")
build()
new = table()[0]
with open(PACK, "wb") as f:
    f.write(good)  # (the last build's, beside this one's BUILD.json)
got, logged, _ = run("import plain; out['new'] = getattr(plain, 'NEW', False)\n")
check(
    "the file of an earlier build: not used, no old code",
    got.get("new") is True and any("another build" in m for _, m in logged),
    (got, logged),
)
with open(PACK, "wb") as f:
    f.write(new)
got, logged, _ = run("import plain; out['new'] = getattr(plain, 'NEW', False); out['used'] = onefile._s.used\n")
check(
    "... this build's: used",
    got == {"new": True, "used": 1} or (got.get("new") is True and got["used"] >= 1),
    (got, logged),
)

# --- written with the code, or not at all -----------------------------------------------------------------------------
with open(os.path.join(APP, "app_packages/plain.py"), "a") as f:
    f.write("LATER = True\n")  # (something changes a source after its bytecode was made)
bytecode.one_file(APP, KIT)
check("a .pyc that isn't of its source as it stands doesn't get in", "plain" not in table()[2] and "pk" in table()[2])
r = subprocess.run(
    [sys.executable, os.path.join(ROOT, "tools", "ipa", "bytecode.py"), APP, KIT], capture_output=True, text=True
)
check(
    "made by another Python than the build script's: the same",
    r.returncode == 0 and json.loads(r.stdout)["modules"] == len(table()[2]),
    r.stderr[-500:],
)
real, bytecode._write_one_file = bytecode._write_one_file, lambda app, kit: 1 / 0
none = bytecode.one_file(APP, KIT)
bytecode._write_one_file = real
check(
    "it can't be made: none, not the last one, and the build goes on",
    none[bytecode.MARK] == "" and not os.path.exists(PACK) and "not in one file" in none["text"],
    none,
)

# --- the kit off ------------------------------------------------------------------------------------------------------
build()
DOCS = os.path.join(TMP, "docs")
os.makedirs(DOCS)
START = """
import kioku_platform
from kioku.custom.core import start
start.before_anki(os.environ["DOCS"])
out["on"] = bool(onefile._s.table)
import plain; out["plain"] = plain.HERE
"""
write("app/kioku_platform/__init__.py", "import os\ncache_dir = documents_dir = lambda: os.environ['DOCS']\n")
got, logged, _ = run(START, begin=False, DOCS=DOCS)
check("a start with the kit: used, from before the rest", got.get("on") is True, (got, logged))
got, logged, _ = run(START, begin=False, DOCS=DOCS, KIOKU_SAFE_MODE="1")
check(
    "Kioku's safe mode: not used, Python loads each module by itself",
    got == {"on": False, "plain": "the app"},
    (got, logged),
)
from custom.core import start  # noqa: E402

check("in the features (it ends when the main window is there)", "core.onefile" in start.FEATURES)

# --- the real app -----------------------------------------------------------------------------------------------------
if os.environ.get("KIOKU_IPA"):
    out, report = os.path.join(TMP, "out.ipa"), os.path.join(TMP, "report.json")
    patch = [sys.executable, os.path.join(ROOT, "patch_ipa.py"), os.environ["KIOKU_IPA"]]
    subprocess.run([*patch, "-o", out, "--report", report], check=True, capture_output=True)
    with open(report, encoding="utf-8") as f:
        report = json.load(f)
    kit = "app/kioku/custom/"
    with zipfile.ZipFile(out) as z:
        top = re.match(
            r"Payload/[^/]+\.app/", z.namelist()[-1] if z.namelist()[-1].count("/") > 1 else z.namelist()[2]
        ).group()
        PACK = os.path.join(TMP, "real.pack")
        with open(PACK, "wb") as f:
            f.write(z.read(top + kit + bytecode.ONE_FILE))
        whole, folders, modules = table()
        built = json.loads(z.read(top + kit + "BUILD.json"))
        names, wrong = set(z.namelist()), []
        for name, (folder, package, at, size) in modules.items():
            path = f"{top}{folders[folder]}/{name.replace('.', '/')}" + ("/__init__" if package else "")
            up, _, last = path.rpartition("/")
            own = z.read(f"{up}/__pycache__/{last}.cpython-{V.replace('.', '')}.pyc")
            if whole[at : at + size] != own or own[8:16] != importlib.util.source_hash(z.read(path + ".py")):
                wrong.append(name)
        native = [
            n
            for n in modules
            if any(
                p.startswith(f"{top}{folders[modules[n][0]]}/{n.replace('.', '/')}.") and p.endswith(bytecode.NATIVE)
                for p in names
            )
        ]
    check(
        f"the real app: each of the {len(modules)} modules in it ({len(whole) / 1e6:.1f} MB) is the one in the IPA",
        not wrong and 700 < len(modules) < 1300,
        (wrong[:5], len(modules)),
    )
    check(
        "... Anki's, Kioku's, the fork's and the kit's, none of the native ones",
        {
            "aqt.main",
            "aqt.rwkv_scheduler",
            "kioku.patches",
            "kioku.custom.system.opening",
            "anki.collection",
            "logging",
            "flask.app",
        }
        <= set(modules)
        and not native,
        (native, [n for n in ("aqt.main", "kioku.patches") if n not in modules]),
    )
    check(
        "... with its mark in BUILD.json",
        built[bytecode.MARK].encode() in whole[:200] and built[bytecode.MARK] == report[bytecode.MARK],
        built,
    )
    again = os.path.join(TMP, "again.ipa")
    subprocess.run([*patch, "-o", again, "--from", out], check=True, capture_output=True)
    with zipfile.ZipFile(again) as z:
        PACK = os.path.join(TMP, "again.pack")
        with open(PACK, "wb") as f:
            f.write(z.read(top + kit + bytecode.ONE_FILE))
        check(
            "the kit out of a patched IPA (--from): made anew, not taken along",
            z.namelist().count(top + kit + bytecode.ONE_FILE) == 1
            and json.loads(z.read(top + kit + "BUILD.json"))[bytecode.MARK].encode() in table()[0][:200],
        )
else:
    print("(no KIOKU_IPA: the real app not looked at)")

shutil.rmtree(TMP, ignore_errors=True)
print(f"{N[0] - len(FAILS)} of {N[0]} ok")
sys.exit(1 if FAILS else 0)
