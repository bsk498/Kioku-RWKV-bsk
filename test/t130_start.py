"""-130: a start does less anew (core/madeonce.py: the code of data classes and patterns, kept from the last start) and
leaves jinja2 out (core/later.py); the opening screen ends as its pages are done (system/openingscreen.py).

Each start is a Python of its own. Needs KIOKU_APP and KIOKU_REAL for flask.
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


BEFORE = f"""
import sys, types, json, os, re, dataclasses, logging, threading
from dataclasses import dataclass, field
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
kioku = types.ModuleType("kioku"); kioku.__path__ = []; sys.modules["kioku"] = kioku
import importlib.util
def package(name, path):
    spec = importlib.util.spec_from_file_location(name, path + "/__init__.py", submodule_search_locations=[path])
    m = types.ModuleType(name); m.__path__ = [path]; m.__spec__ = spec; sys.modules[name] = m; return m
package("kioku.custom", {os.path.join(KIT, 'custom')!r}).VERSION = os.environ.get("KC_VERSION", "1")
package("kioku.custom.core", {os.path.join(KIT, 'custom', 'core')!r})
from kioku.custom.core import madeonce
folder = sys.argv[1]
"""
WORK = r"""
def ended():
    done = madeonce._s
    madeonce.end()
    for t in threading.enumerate():
        if t.name == "made once": t.join()
    return done

def make():
    '''What a start makes: classes of every kind, patterns of every kind; what they do.'''
    out = []
    for i in range(12):
        @dataclass(order=True, frozen=bool(i % 2))
        class A:
            a: int
            b: list = field(default_factory=list, compare=False)
            c: str = "x" * i
        one, two = A(1), A(2, [3], "y")
        out += [repr(one), repr(two), one < two, one == A(1), A.__init__.__code__.co_code.hex(), str(A.__init__.__annotations__)]
        try: one.a = 5; out.append(one.a)
        except dataclasses.FrozenInstanceError: out.append("frozen")
    for p, f in ((r"(?P<w>\w+)-(\d+)?", 0), (r"a.c", re.S), (r"(?i)stra\u00dfe", 0), (rb"\x00[a-f]+", 0), (r"(?:x|y)*?(?=z)", re.I | re.M),
                 (r"[\u4e00-\u9fff]{2,}", 0), (r"(a)(?P<b>b)(?(1)c|d)", re.X), (r"^$", re.M)) + tuple((r"n%d(\s+)" % i, 0) for i in range(12)):
        c = re._compiler.compile(p, int(f))
        text = "Ab-12 abc a\nc STRASSE stra\u00dfe xyz \u4e2d\u6587 n3  "
        text = text if isinstance(p, str) else b"\x00abc"
        out += [c.pattern if isinstance(p, str) else c.pattern.hex(), c.flags, c.groups, dict(c.groupindex), [m.span() for m in c.finditer(text)],
                [m.lastgroup for m in c.finditer(text)]]
    return out
"""
START = BEFORE + WORK + """
if folder: madeonce.begin(folder)
made = make()
if os.environ.get("KC_CRASH"): os._exit(3)
if folder:
    s = ended()
    again = (dataclasses.__dict__.get("exec"), re._compiler.compile.__name__)
    print(json.dumps([made, s.new, len(s.used) - s.new, repr(again), make() == made]))
else:
    print(json.dumps([made]))
"""


def start(folder, script=START, **env):
    out = subprocess.run([sys.executable, "-c", script, folder], capture_output=True, text=True, env={**os.environ, **env}, timeout=60)
    return (json.loads(out.stdout) if out.stdout.strip() else None), out.stderr


folder = os.path.join(tempfile.mkdtemp(), "Caches")
FILE = os.path.join(folder, "kioku-custom-made-once")
plain = start("")[0][0]
first, err = start(folder)
check("the first start: made as ever, and written", first and first[0] == plain and first[1] >= 20 and first[2] == 0 and os.path.exists(FILE), err[-800:])
second, err = start(folder)
check("the next: all of it from the file, and the same", second[0] == plain and second[1] == 0 and second[2] == first[1], second[1:], err[-500:])
check("... the file is back in its place", os.listdir(folder) == ["kioku-custom-made-once"], os.listdir(folder))
check("... Python has its own way again", second[3] == "(None, 'compile')" and second[4], second[3])
whole = open(FILE, "rb").read()
start(folder, KC_CRASH="1")
check("a start that doesn't finish leaves no file behind", not os.path.exists(FILE))
after, _ = start(folder)
check("... the next makes it anew", after[0] == plain and after[1] == first[1] and open(FILE, "rb").read()[:20] == whole[:20])
for name, data in (("cut off", whole[:-50]), ("one byte changed", whole[:300] + bytes([whole[300] ^ 1]) + whole[301:]), ("empty", b""),
                   ("something else", b"hello")):
    open(FILE, "wb").write(data)
    got, err = start(folder)
    check(f"a file that is {name}: not used, written anew", got and got[0] == plain and got[2] == 0 and open(FILE, "rb").read()[:30] == whole[:30], err[-500:])
got, _ = start(folder, KC_VERSION="2")
check("another version of the kit: not used", got[0] == plain and got[2] == 0)
got, _ = start("/proc/none")
check("nowhere to write: as ever", got and got[0] == plain)

# a few new ones aren't worth a write; more are, and what the file had stays in it
start(folder)
had = os.stat(FILE).st_mtime_ns, os.path.getsize(FILE)
MORE = START.replace("made = make()", "made = make()\nfor i in range(int(os.environ['KC_MORE'])): re._compiler.compile('more%d' % i, 0)")
got, _ = start(folder, MORE, KC_MORE="3")
check("three new patterns: the file stays as it is", got[1] == 3 and (os.stat(FILE).st_mtime_ns, os.path.getsize(FILE)) == had, got[1:3])
start(folder, START.replace("made = make()", "made = []\nfor i in range(20): re._compiler.compile('more%d' % i, 0)"))
got, _ = start(folder, MORE, KC_MORE="20")
check("twenty: written, with what the starts before had", got[1] == 0 and got[0] == plain, got[1:3])
LOCALE = START.replace("made = make()", "made = [re._compiler.compile(rb'(?L)a', 0).flags, re.compile('q').pattern]")
got, _ = start(folder, LOCALE)
check("a pattern that goes by the phone's language isn't kept", got[1] == 1, got[1:3])

# Anki's web server and its workers compile patterns while the main thread does: none gets another's program
THREADS = BEFORE + r"""
sys.setswitchinterval(1e-6)
plain = re._compiler._code
def fresh(p, f):
    return list(plain(re._parser.parse(p, f), f))
def many(tag):
    for i in range(400): re._compiler.compile("<%s%d-([^>]+)>(?P<n%d>x)" % (tag, i, i), 0)
from array import array
if folder: madeonce.begin(folder)
threads = [threading.Thread(target=many, args=(t,)) for t in ("a", "b", "c")]
for t in threads: t.start()
for t in threads: t.join()
s = madeonce._s
wrong = [k for k, v in s.used.items() if isinstance(k, tuple) and array("I", v[1]).tolist() != fresh(*k)]
same = re._compiler._code is plain
kind = type("Kind", (str,), {})
word = re._compiler.compile(kind("k(i)nd"), 0).match("kind").groups()
bad = []
for p in ("(", "a{2,1}", "[z-a]"):
    try: re._compiler.compile(p, 0)
    except re.error as e: bad.append(str(e))
late = threading.Thread(target=many, args=("d",)); late.start()
madeonce.end(); late.join()
for t in threading.enumerate():
    if t.name == "made once": t.join()
print(json.dumps([len(s.used), wrong, same, word, bad, os.path.exists(os.path.join(folder, madeonce.FILE)), re._compiler.compile.__name__]))
"""
os.unlink(FILE)
got, err = start(folder, THREADS)
check("three threads at once: each pattern has its own program", got and got[0] >= 1200 and got[1] == [] and got[2], got, err[-800:])
check("... a str of another class is a pattern as ever, and the file is written", got and got[3] == ["i"] and got[5], got, err[-800:])
check("... what is no pattern is said as Python says it", got and len(got[4]) == 3 and "unterminated subpattern" in got[4][0], got)
check("... one that is still at it as the start ends", got and got[6] == "compile" and "Recursion" not in err and "Traceback" not in err, err[-800:])
got, err = start(folder, THREADS)
check("... and from the file", got and got[1] == [] and "Traceback" not in err, got, err[-800:])

# --- flask without jinja2 ------------------------------------------------------------------------------------------------------------
real = os.path.join(os.environ.get("KIOKU_REAL", ""), "site")
FLASK = BEFORE + f"""
sys.path.insert(0, {real!r})
from kioku.custom.core import later
later.begin()
import flask, flask_cors
before = [m for m in ("jinja2", "flask.templating") if m in sys.modules]
app = flask.Flask("x", root_path="/")
flask_cors.CORS(app)
@app.route("/<path:p>", methods=["GET", "POST"])
def serve(p): return flask.Response(p + str(len(flask.request.data)), mimetype="text/plain")
@app.route("/t")
def template(): return flask.render_template_string("<b>{{{{ x }}}}</b> {{{{ request.path }}}}", x="1<2")
c = app.test_client()
got = [c.get("/a/b").text, c.post("/n", data=b"123").text]
between = [m for m in ("jinja2", "flask.templating") if m in sys.modules]
with app.test_request_context("/"): first = flask.templating.render_template_string("{{{{ 1 + 1 }}}}")
got += [c.get("/t").text, isinstance(app.jinja_env, sys.modules["jinja2"].Environment)]
print(json.dumps([before, got, between, first]))
"""
got, err = start("", FLASK)
check("flask serves without jinja2", got and got[0] == [] and got[1][:2] == ["a/b0", "n3"] and got[2] == [], got, err[-1500:])
check("... an add-on that draws a template has it", got and got[1][2:] == ["<b>1&lt;2</b> /t", True], got)
check("... flask.templating is there without an import of its own", got and got[3] == "2", got)
check("... no module had to be loaded a second time", "loaded once more" not in err, err[-800:])

print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.exit(1 if failed else 0)
