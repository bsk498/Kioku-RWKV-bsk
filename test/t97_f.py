"""-97: less between Kioku and iOS for every call, page and script (core/lookups.py, core/loads.py, system/pagescripts.py). Kioku's own webview.py and webengine.py,
rubicon's own code, the fork's page class and web server, over a small Objective-C runtime (fakeobjc.c, built here with
gcc, x86-64): the look-ups give what rubicon's own give, no class is read whole, nothing is kept per message; a page's
scripts go in once and before the page; of two pages asked for soon after each other in a view the last one gets what is
meant for it, and is loaded once, whatever WebKit says of the first. What WebKit really says, and in which order, can only
be seen on a phone. Needs KIOKU_APP and KIOKU_REAL.

    python3 t97_f.py
    python3 t97_f.py --measure      also messages, runtime calls, Python calls and time per step, without lookups.py and loads.py and with
"""
import atexit
import ctypes
import ctypes.util
import gc
import importlib
import io
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.error
import urllib.request
import weakref

MEASURE = [a for a in sys.argv[1:] if a.startswith("--")]
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


# --- the runtime, rubicon on it, Kioku's layer on that ----------------------------------------------------------------
APP = paths.need_app()
WORK = tempfile.mkdtemp(prefix="t97f-")
atexit.register(shutil.rmtree, WORK, True)
LIB, SITE = os.path.join(WORK, "libobjc.so"), os.path.join(WORK, "site")
subprocess.run(["gcc", "-O1", "-w", "-shared", "-fPIC", "-o", LIB, os.path.join(HERE, "fakeobjc.c"), "-lpthread"], check=True)
os.makedirs(SITE)
shutil.copytree(os.path.join(APP, "app", "kioku"), SITE + "/kioku", ignore=shutil.ignore_patterns("custom", "__pycache__"))
os.symlink(os.path.join(os.path.dirname(HERE), "custom"), SITE + "/kioku/custom")
for name in os.listdir(os.path.join(APP, "app_packages")):
    if name.startswith("rubicon"):
        os.symlink(os.path.join(APP, "app_packages", name), f"{SITE}/{name}")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ.setdefault("XDG_DATA_HOME", os.path.join(paths.REAL, "data"))
sys.dont_write_bytecode = True
sys.path[:0] = [SITE, os.path.join(paths.REAL, "site")]
APPLE = ("c", "objc", "Foundation", "WebKit", "UIKit", "CoreFoundation", "QuartzCore", "CoreGraphics", "AVFoundation")
_find = ctypes.util.find_library
ctypes.util.find_library = lambda name: LIB if name in APPLE else _find(name)


class CDLL(ctypes.CDLL):
    def __init__(self, name, *args, **kwargs):
        super().__init__(LIB if "libobjc" in str(name) else name, *args, **kwargs)


ctypes.CDLL = CDLL
P = ctypes.CDLL(LIB)
ptr, text, num = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long
for name, gives, takes in (
        ("fo_view", ptr, []), ("fo_number", ptr, [ctypes.c_double]), ("fo_answer", ctypes.c_int, [ptr, ptr]),
        ("fo_forget", ctypes.c_int, []), ("fo_post", ctypes.c_int, [ptr, text, text, ctypes.c_int]), ("fo_log", None, [ctypes.c_int]),
        ("fo_navigate", num, [ptr, ptr, ctypes.c_int, text, num, ctypes.c_int]), ("fo_drain", None, []),
        ("fo_script_count", num, [ptr]), ("fo_script_source", text, [ptr, num]), ("fo_log_text", text, []),
        ("fo_last_load", text, []), ("fo_last_headers", text, []), ("fo_last_reply", text, []), ("fo_last_eval", text, []), ("fo_lacks", None, [text, text, ctypes.c_int]),
        ("fo_string", ptr, [text])):
    getattr(P, name).restype, getattr(P, name).argtypes = gives, takes


def module(name, **has):
    m = types.ModuleType(name)
    m.__dict__.update(has)
    sys.modules[name] = m
    parent, _, last = name.rpartition(".")
    if parent:
        setattr(sys.modules[parent], last, m)
    return m


platform = module("kioku_platform", __path__=[os.path.join(APP, "app", "kioku_platform")], dark_mode=lambda: False,
                  documents_dir=lambda: WORK, config_dir=lambda: WORK, cache_dir=lambda: WORK)
module("kioku_platform.keys", install=lambda: None, page_has_keys=lambda *a: False)
module("kioku", __path__=[SITE + "/kioku"])
LOG = io.StringIO()
logging.basicConfig(level=logging.INFO, stream=LOG, format="%(name)s %(message)s")
from PyQt6.QtCore import QEvent, QUrl  # noqa: E402
from PyQt6.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication([])
wk = importlib.import_module("kioku_platform.webview")
for name in ("WebView", "set_cookie", "delete_cookies", "prop"):
    setattr(platform, name, getattr(wk, name))
import kioku.webengine as webengine  # noqa: E402

for name in ("QtWebEngineCore", "QtWebEngineWidgets", "QtWebChannel"):
    sys.modules.pop(f"PyQt6.{name}", None)
    with open(os.path.join(APP, "app", "PyQt6", f"{name}.py")) as fh:
        exec(compile(fh.read(), name, "exec"), module(f"PyQt6.{name}").__dict__)
import aqt  # noqa: E402
import aqt.webview  # noqa: E402
from aqt import mediasrv  # noqa: E402
from rubicon.objc import ObjCBlock, api, objc_method  # noqa: E402,F401
from rubicon.objc.runtime import SEL, libobjc  # noqa: E402
from waitress import create_server  # noqa: E402

from kioku.custom.core import compat, loads, lookups, start  # noqa: E402
from kioku.custom.system import pagescripts, speed  # noqa: E402


def switch(to):
    """Speed's switch."""
    for module in (loads, lookups, pagescripts):
        module.on = lambda _name: to
    lookups.apply()


switch(True)

PageContext, Page = mediasrv.PageContext, mediasrv.LegacyPage
HOSTS = {}
attach = wk.WebView.attach
wk.WebView.attach = lambda self, widget: attach(
    self, types.SimpleNamespace(winId=lambda: HOSTS.setdefault(id(widget), P.fo_view())))


class Server:
    """aqt.mediasrv.MediaServer, as far as a page needs it: the fork's own app on a real socket."""

    def __init__(self):
        self.pages, self._ready, self.asked = {}, threading.Event(), []
        self.server = create_server(mediasrv.app, host="127.0.0.1", port=0)
        threading.Thread(target=self.server.run, daemon=True).start()
        self._ready.set()

    def getPort(self):  # noqa: N802
        return int(self.server.effective_port)

    def get_page(self, n):
        self.asked.append(n)
        return self.pages.get(n)


server = Server()
HOME = f"http://127.0.0.1:{server.getPort()}/"
URL = HOME + "_anki/legacyPageData?id=%d"
aqt.mw = types.SimpleNamespace(mediaServer=server, serverURL=lambda: HOME, app=app)


def turn(seconds=0.0):
    end = time.monotonic() + seconds
    while True:
        app.processEvents()
        P.fo_drain()
        if time.monotonic() >= end:
            return
        time.sleep(0.005)


def told(fn):
    """The messages and runtime calls of fn(), in their order."""
    P.fo_log(1)
    try:
        fn()
    finally:
        out = P.fo_log_text().decode().splitlines()
        P.fo_log(0)
    return out


WINDOW = QWidget()
WINDOW.show()


class Tab:
    """A page of Anki's in Kioku's view, and what WebKit tells about it."""

    def __init__(self, kind="MAIN", heard=None):
        self.page = aqt.webview.AnkiWebPage(heard or (lambda cmd: None), aqt.webview.AnkiWebViewKind[kind], None)
        self.view = webengine.QWebEngineView(WINDOW)
        self.view.setPage(self.page)
        self.view._domDone = True
        self.view.resize(393, 600)
        self.view.show()
        turn()
        self.web, self.ended = self.page._web, []
        self.ptr = self.web.webview.ptr.value
        self.page.loadFinished.connect(self.ended.append)

    def load(self, n):
        return told(lambda: self.page.load(QUrl(URL % n if isinstance(n, int) else n)))

    def tell(self, step, url="", kind=-1):
        return P.fo_navigate(self.ptr, wk._navigation_delegate.ptr.value, step, url.encode(), kind, 1)

    def comes(self):
        """0 the decision, 1 started, 2 finished."""
        allowed = self.tell(0, URL % 1)
        self.tell(1)
        self.tell(2)
        return allowed

    def scripts(self):
        c = self.web.controller.ptr.value
        return [P.fo_script_source(c, i).decode() for i in range(P.fo_script_count(c))]

    def ask(self, method="cmd", arg="ease3"):
        P.fo_post(self.ptr, b"kiokuChannel", b'{"obj":"py","method":"%s","args":["%s"]}' % (method.encode(), arg.encode()), 1)
        return P.fo_last_reply().decode()


def shown():
    return P.fo_last_load().decode()


def says(x=None):
    """The page answers the script that waits longest (None: with an error)."""
    P.fo_answer(None if x is None else P.fo_string(x.encode()) if isinstance(x, str) else P.fo_number(float(x)), None)


def silent():
    """No script waits for its answer any more."""
    while P.fo_forget():
        pass


def title():
    """The name of the last load, as WebKit is given it."""
    return dict(x.split(": ", 1) for x in P.fo_last_headers().decode().splitlines()).get(loads.NAME)


def asked_for(lines):
    """How often a page was asked for."""
    return sum(x.startswith("-WKWebView load") for x in lines)


READ = "rt class_copyMethodList"


def steps():
    """What a review asks of the bridge, each by itself."""
    tab, js = Tab(), "setReviewerTransitionActive(false);"
    [Tab(k) for k in ("TOP_TOOLBAR", "BOTTOM_TOOLBAR")]
    server.pages[1] = Page("<html>" + "x" * 45000 + "</html>", PageContext.REVIEWER)

    def answered():
        tab.page.runJavaScript(js, lambda x: None)
        P.fo_answer(P.fo_number(3.0), None)

    def load():
        tab.page.load(QUrl(URL % 1))

    def whole():
        load()
        tab.comes()
    return {
        "a script": lambda: tab.page.runJavaScript(js), "a script and its answer": answered,
        "a message and its reply": tab.ask, "a tap": lambda: P.fo_post(tab.ptr, b"kiokuTap", b'{"x":0.5,"y":0.2}', 1),
        "a page's scripts": tab.page._install_scripts, "a page load, the call": load, "a page load, all of it": whole,
        "a page's background": lambda: tab.page.setBackgroundColor(aqt.qt.QColor("#fff")),
        "a menu opens (three pages)": lambda: wk.WebView.set_touchable(True),
        "a new web view": lambda: wk.WebView().close()}


def measure():
    print("%-28s %8s %8s %8s %8s" % ("", "messages", "runtime", "Python", "us"))
    counts = [ctypes.c_long.in_dll(P, x) for x in ("fo_msgs", "fo_runtime")]
    for name, fn in steps().items():
        for _ in range(20):
            fn()
            P.fo_drain()
        a = [c.value for c in counts]
        fn()
        used, calls, took = [c.value - x for c, x in zip(counts, a)], [0], []
        sys.setprofile(lambda f, e, arg: calls.__setitem__(0, calls[0] + (e == "call")))
        fn()
        sys.setprofile(None)
        for _ in range(300):
            t = time.perf_counter()
            fn()
            took.append(time.perf_counter() - t)
            P.fo_drain()
        print("%-28s %8d %8d %8d %8.0f" % (name, *used, calls[0], sorted(took)[150] * 1e6), flush=True)


if "--without" in MEASURE or "--with" in MEASURE:
    if "--with" in MEASURE:
        lookups.install()
        loads.install()
    pagescripts.install()
    measure()
    os._exit(0)

# --- 1. rubicon's look-ups ---------------------------------------------------------------------------------------------
at = api.at


class Drawer(api.NSObject):
    @objc_method
    def draw(self) -> int:
        return 1

    @objc_method
    def draw_(self, x: int) -> int:
        return 10 + x

    @objc_method
    def draw_size_(self, x: int, y: int) -> int:
        return x * y

    @objc_method
    def plain(self) -> int:
        return 5

    @objc_method
    def level(self) -> int:
        return 7

    @objc_method
    def setLevel_(self, n: int) -> None:  # noqa: N802
        pass


class Better(Drawer):
    @objc_method
    def draw(self) -> int:
        return 2


def found():
    """What each way to name a method gives."""
    out, d, b = {}, Drawer.alloc().init(), Better.alloc().init()
    url = wk.NSURL.fileURLWithPath(at("/x"), isDirectory=True)
    for name, fn in {
        "by its whole name": lambda: str(api.NSString.stringWithString_(at("né"))),
        "in parts": lambda: str(url.absoluteString), "without arguments": lambda: d.draw(),
        "the same name with one": lambda: d.draw(5), "... with one, by its whole name": lambda: d.draw_(5),
        "... with two": lambda: (d.draw(3, size=4), d.draw_size_(3, 4)), "a name that is only one method": lambda: d.plain(),
        "... given too much": lambda: d.plain(1), "a property": lambda: at("abc").length,
        "a property by its two methods": lambda: d.level, "a class's own, before what it's made from": lambda: (b.draw(), d.draw()),
        "... and what it doesn't have": lambda: (b.draw_(1), b.draw(3, size=4), b.plain(), b.level),
        "a name nobody has": lambda: d.nothing, "... with an argument": lambda: d.nothing_, "... in the middle": lambda: d.not_there,
        "asked first": lambda: (hasattr(d, "draw_"), hasattr(d, "nothing_"), hasattr(d, "nothing")),
        "above": lambda: (Better.superclass.name, api.NSObject.superclass), "no underscore first": lambda: d._draw_,
        "Kioku's prop": lambda: (wk.prop(d, "draw"), wk.prop(d, "level")),
        "bound": lambda: (isinstance(d.draw, api.ObjCBoundMethod), isinstance(d.draw_, api.ObjCBoundMethod)),
        "an attribute of its own": lambda: (setattr(d, "note", 4), d.note),
    }.items():
        try:
            out[name] = fn()
        except Exception as e:
            out[name] = (type(e).__name__, re.sub(r"0x\w+", "", str(e)))
    return out


OWN = (api.ObjCInstance.__getattr__, api.ObjCClass._cache_method, api.ObjCClass.superclass, api.create_block_descriptor_struct)


def now():
    return (api.ObjCInstance.__getattr__, api.ObjCClass._cache_method, api.ObjCClass.superclass, api.create_block_descriptor_struct)


before = found()
check("rubicon's own look-ups work here at all", before["... with two"] == (12, 12) and before["a property"] == 3
      and before["a name nobody has"][0] == "AttributeError", before)
P.fo_lacks(b"+NSString", b"stringWithString:", 0)
api.NSString.objc_class.instance_methods.clear()
try:
    lookups._patch_rubicon()
    said = ""
except Exception as e:
    said = type(e).__name__
P.fo_lacks(b"+NSString", b"stringWithString:", 1)
check("a look-up that fails at start: rubicon's own are back, all four", said and now() == OWN, (said, now()))

own_load, own_scripts = wk.WebView.load_url, wk.WebView.set_user_scripts
early = Tab()  # (its class is read already)
for module in (lookups, loads, pagescripts):
    module.install()
check("installed: nothing to report", not [p for p in compat.problems if "pages" in p or "looked up" in p or "scripts" in p], compat.problems)
check("... all of it", all(a is not b for a, b in zip(now(), OWN)) and wk.WebView.load_url is not own_load
      and wk.WebView.set_user_scripts is not own_scripts)
after = found()
for name, was in before.items():
    check(f"a method {name}: as before", after[name] == was, (was, after[name]))



def lend(cls, sel, like, replace=False):
    """A class's method made (or changed) while Kioku runs, as Apple's own code can."""
    m = libobjc.class_getInstanceMethod(cls, SEL(like))
    put = libobjc.class_replaceMethod if replace else libobjc.class_addMethod
    return put(cls, SEL(sel), libobjc.method_getImplementation(m), libobjc.method_getTypeEncoding(m))


def tries(fn):
    try:
        return fn()
    except AttributeError:
        return "not there"


d = Drawer.alloc().init()
was = tries(lambda: d.later()), tries(lambda: d.later_(1)), tries(lambda: d.later_size_(2, 3))
lend(Drawer, "later", "draw"), lend(Drawer, "later:", "draw:"), lend(Drawer, "later:size:", "draw:size:")
is_ = tries(lambda: d.later()), tries(lambda: d.later_(1)), tries(lambda: d.later_size_(2, 3))
check("a method a class gets later: there from then on", (was, is_) == (("not there",) * 3, (1, 11, 6)), (was, is_))
switch(False)
off = tries(lambda: Drawer.alloc().init().later_(1))
lend(Drawer, "latest:", "draw:")
off = off, tries(lambda: Drawer.alloc().init().latest_(1))
switch(True)
check("... which rubicon's own look-up wouldn't see", off == ("not there",) * 2 or off[1] == "not there", off)
d.plain()
own = lend(Drawer, "plain", "draw", True)
check("one that is put in another's place later: the new one runs", d.plain() == 1, d.plain())
libobjc.class_replaceMethod(Drawer, SEL("plain"), own, b"i@:")
check("... and the old one again", d.plain() == 5, d.plain())

lines = told(Tab)
work = steps()
for fn in work.values():
    fn()
turn()
lines += [x for fn in work.values() for x in told(fn)]
check("no class is read whole: a new web view, scripts, messages, page loads", READ not in lines, sum(x == READ for x in lines))
turn()
above = wk.NSMutableURLRequest.superclass
gc.collect()
check("... nor after Python's collection (every closed window has one)",
      READ not in [x for fn in work.values() for x in told(fn)] and wk.NSMutableURLRequest.superclass is above)

try:
    from _ctypes import _pointer_type_cache as KEPT
except ImportError:
    KEPT = ctypes._pointer_type_cache
for name, fn in (("message", work["a message and its reply"]), ("page load", work["a page load, all of it"])):
    fn()
    size = len(KEPT)
    for _ in range(40):
        fn()
        turn()
    check(f"nothing is kept per {name}", len(KEPT) == size, len(KEPT) - size)

# --- a message, a script: as before ------------------------------------------------------------------------------------
heard = []


def hear(cmd):
    heard.append(cmd)
    if cmd == "bad":
        raise ValueError("broken")
    return {"n": len(heard)}


tab = Tab(heard=hear)
check("a message: heard once, answered once", (tab.ask(arg="one"), heard) == ('"{\\"n\\": 1}"', ["one"]), (P.fo_last_reply(), heard))
replies = ctypes.c_long.in_dll(P, "fo_replies")
was = replies.value
answer = tab.ask(arg="bad")
check("... one that fails too, with its error", (replies.value - was, answer) == (1, "error broken"), (answer, heard))
was = replies.value
P.fo_post(tab.ptr, b"kiokuChannel", b'{"obj":"py","method":"cmd","args":["frame"]}', 0)
check("... and one from a frame in the page: refused, nothing heard",
      replies.value - was == 1 and "main frame" in P.fo_last_reply().decode() and heard[-1] == "bad", (P.fo_last_reply(), heard))
got = []
while P.fo_forget():  # (those the steps above left)
    pass
tab.page.runJavaScript("1", got.append)
tab.page.runJavaScript("2", got.append)
P.fo_answer(P.fo_number(1.5), None)
P.fo_answer(None, None)
check("scripts' answers, in their order", got == [1.5, None], got)

# --- 2. a page's scripts -----------------------------------------------------------------------------------------------
server.pages[1] = Page("<html>né 1</html>", PageContext.REVIEWER)
tab = Tab()
first = tab.load(1)
scripts = tab.scripts()
order = [x for x in first if "UserScript" in x and "Controller" in x or x.startswith("-WKWebView load")]
check("the first load: the scripts, then the page", len(scripts) >= 5 and order[0] == "-WKUserContentController removeAllUserScripts"
      and order[-1].startswith("-WKWebView load") and len(order) == len(scripts) + 2, order)
second = tab.load(1)
check("the next: no script put in again, all still there", not any("UserScript" in x for x in second)
      and asked_for(second) == 1 and tab.scripts() == scripts, second)
from PyQt6.QtWebEngineCore import QWebEngineScript  # noqa: E402

extra = QWebEngineScript()
extra.setName("extra")
extra.setSourceCode("window.extra = 1;")
tab.page.scripts().insert(extra)
tab.load(1)
check("a script more: all put in, in their order", len(tab.scripts()) == len(scripts) + 1 and "window.extra" in tab.scripts()[-1]
      and tab.scripts()[:-1] == scripts)
tab.page.setZoomFactor(1.25)
zoomed = tab.scripts()
check("another zoom: its script is in", len(zoomed) == len(scripts) + 2 and "1.25" in zoomed[-1], zoomed[-1:])
check("... and stays with the next page", not any("UserScript" in x for x in tab.load(1)) and tab.scripts() == zoomed)
add = tab.web.controller
tab.page.scripts().remove(extra)
tab.web.controller = types.SimpleNamespace(removeAllUserScripts=add.removeAllUserScripts, addUserScript_=lambda s: 1 / 0)
try:
    tab.page.load(QUrl(URL % 1))
    said = False
except ZeroDivisionError:
    said = True
tab.web.controller = add
tab.load(1)
check("an error on the way: said, and the next load puts them in", said and len(tab.scripts()) == len(scripts) + 1, len(tab.scripts()))

# --- 3. two pages soon after each other --------------------------------------------------------------------------------
ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
code, evals = ctypes.c_long.in_dll(P, "fo_code"), ctypes.c_long.in_dll(P, "fo_evals")
READY, REAL, CANCELLED, INTERRUPTED = "domDone", -1004, -999, 102
loads.TURN_MS = 60


def served(n, name=None):
    """What Anki's server answers WebKit, which asks with the load's name."""
    with ask(urllib.request.Request(URL % n, headers={loads.NAME: name} if name else {})) as r:
        return r.read().decode()


def ready(t, which=None):
    """A page of this view says it's ready, as Anki's script in it does; if asked, the one there is this one."""
    asked = evals.value
    answer = t.ask(arg=READY)
    if which is not None and evals.value > asked:
        says(which)
    return answer


def fails(t, how=REAL, there=False):
    """WebKit says that a page didn't load (there: it was there, but not all of it)."""
    code.value = how
    t.tell(3 if there else 5)
    code.value = REAL


def after(fn, seconds=0.3):
    """What fn() led to: pages asked for and scripts sent, also a little later (Kioku asks again after 200 ms)."""
    asked = evals.value
    lines = told(lambda: (fn(), turn(seconds)))
    return asked_for(lines), evals.value - asked


def alone(t):
    """The page asked for last comes up as if by itself: heard once as ready, told once as loaded, and nothing else is done."""
    heard.clear(), t.ended.clear()
    done = after(lambda: (t.tell(1), ready(t, title()), t.tell(2)))
    return heard == [READY] and t.ended == [True] and done[0] == 0 and done[1] <= 1 and t.web._kc_load.over


heard, changed = [], []
tab = Tab(heard=hear)
tab.page.urlChanged.connect(lambda url: changed.append(url.toString()))
html = "<html>né <b>\u65e5\u672c</b>" + "x" * 50000 + "</html>"
server.pages[5] = Page(html, PageContext.REVIEWER)
own = mediasrv.legacy_page_data
loads._patch_server()
tab.load(5)
check("a page of Anki's: its load's name before it, else word for word", served(5, title()) == f"<!--{title()}-->{html}", served(5, title())[:80])
check("... without a name, or with something else for one: as Anki has it", [served(5, n) for n in (None, "kc", "kc1-->x", "x")] == [html] * 4)
check("... and the server's own is left as it was", server.pages[5].html == html)
check("... asked for at its address, on its way until WebKit says so", (shown(), tab.page.url().toString(), tab.page._loading is None)
      == (URL % 5, "", False), (shown(), tab.page.url()))
asked = evals.value
check("... allowed, started, ready, finished: told once, nobody asks", tab.tell(0, URL % 5) == 1 and alone(tab) and changed == [URL % 5]
      and tab.page.url().toString() == URL % 5 and evals.value == asked, (tab.ended, changed, heard))
tab.load(5)
check("... and the next", alone(tab) and evals.value == asked, (heard, tab.ended))
try:
    said = served(99, "kc1")
except urllib.error.HTTPError as e:
    said = e.code, e.read().decode()
check("... a page the server doesn't have: its answer as it was", said == (404, "page not found"), said)
for name, url in (("another page of Anki's", HOME + "graphs"),
                  ("a file of Anki's", HOME + "_anki/css/webview.css"), ("another site", "https://example.com/_anki/legacyPageData?id=5")):
    check(f"{name}: no name", asked_for(tab.load(url)) == 1 and shown() == url and tab.web._kc_load.name == "" and title() is None, shown()[:80])

for on in (False, True):  # (without it: what the user saw)
    switch(on)
    tab = Tab(heard=hear)
    heard.clear(), silent()
    tab.load(5)
    tab.load(5)
    first = after(lambda: ready(tab))
    was = (list(heard), after(lambda: (tab.tell(1), fails(tab, CANCELLED)))[0])
    silent()
    if on:
        check("another asked for before the first was ready: its word isn't taken for the new one's, and nothing is loaded again",
              was == ([], 0) and first == (0, 1), (was, first))
    else:
        check("without it the first's word is taken for the second's, which is loaded once more", was == ([READY], 1), was)

heard.clear()
server.pages[5] = Page("<html>first</html>", PageContext.UNKNOWN)
tab.load(5)
first = title()
server.pages[5] = Page("<html>second</html>", PageContext.REVIEWER)
tab.load(5)
second = title()
check("each load has a name of its own", first != second and first and second, (first, second))
check("... also when the server has the second's page for the first by then", served(5, first) == f"<!--{first}--><html>second</html>", served(5, first))
reply = ready(tab)
check("the page there is asked which it is; the message has its answer at once", (reply, heard, P.fo_last_eval().decode()) == ("null", [], loads.WHICH),
      (reply, heard))
says(first)
check("... it's the first: not ready", heard == [])
ready(tab, second + "?")
check("... the new one is there but not all of it: not ready", heard == [])
ready(tab, second)
check("... it's the new one: ready", heard == [READY], heard)
ready(tab)
check("... settled: nobody asks any more", heard == [READY] * 2 and not P.fo_forget(), heard)
for name, answer in (("a page that can't say", None), ("one that never answers", 0)):
    heard.clear()
    tab.load(5)
    tab.load(5)
    ready(tab)
    if answer is None:
        says(None)
    check(f"{name}: " + ("as Kioku has it" if answer is None else "nothing for now, and the next has its own"),
          heard == ([READY] if answer is None else []) and (answer is None or (silent(), tab.load(5), alone(tab))[2]), heard)
heard.clear()
tab.load(5)
tab.load(5)
ready(tab)
last = title()
tab.load(5)
says(last)
check("a third page meanwhile: the answer isn't for that", heard == [], heard)
ready(tab, title())
check("... which has its own", heard == [READY], heard)
tab.load(5)
tab.load(5)
ready(tab), ready(tab)
heard.clear()
says(title()), says(title())
check("both words before the answer: heard once", heard == [READY], heard)

# what WebKit says of the first one, which the second broke off
for moment, step in (("just asked for", 0), ("on its way", 1), ("ready, but for a picture (or kept waiting by a script)", 2), ("loaded", 3)):
    for how in (CANCELLED, INTERRUPTED, REAL, None) if step < 3 else (None,):  # (None: nothing at all)
        tab, good = Tab(heard=hear), []
        for _ in range(2):
            tab.load(5)
            step > 0 and tab.tell(1)
            step > 1 and ready(tab, title())
            step > 2 and tab.tell(2)
            tab.load(5)
            step == 0 and tab.tell(1)
            good.append(after(lambda: how and fails(tab, how, step > 1), 0) == (0, 0) and alone(tab))
        check(f"a second page, the first one {moment}{'' if step > 2 else ', broken off: ' + str(how)}: as if by itself, twice in a row",
              good == [True] * 2, (good, heard, tab.ended))
tab = Tab(heard=hear)
tab.load(5)
tab.tell(1)
ready(tab, title())
tab.load(5)
tab.tell(1)
ready(tab, title())
heard.clear()
done = after(lambda: (fails(tab, CANCELLED), tab.tell(2)))
check("the first's end told only after the second is ready: nothing is loaded again", done == (0, 0) and tab.ended[-1:] == [True], (done, tab.ended))
for _ in range(3):
    tab.load(5)
done = after(lambda: (tab.tell(1), fails(tab, CANCELLED), tab.tell(1), fails(tab, CANCELLED)), 0)
check("three at once, two broken off: the third as if by itself", done == (0, 0) and alone(tab), (done, heard, tab.ended))
heard.clear()
tab.load(5)
tab.tell(1)
tab.load(5)
fails(tab, CANCELLED), tab.tell(2)  # (GTK's WebKit says both of a page that was broken off)
second = title()
tab.load(5)
ready(tab, second)
check("two ends told for the first, and a third page: the second's word still isn't taken for the third's", heard == [] and alone(tab),
      (heard, tab.ended))

# a slow server (its threads wait for the collection while RWKV works)
tab.load(5)
check("(a page is there)", alone(tab))
old = title()
tab.load(5)
tab.tell(1)
tab.load(5)
done = after(lambda: fails(tab, CANCELLED))
check("the first broken off, and the second is slow: nobody asks, nothing is loaded again, and it comes as if by itself",
      done == (0, 0) and alone(tab), (done, heard, tab.ended))
old = title()
tab.load(5)
tab.tell(1)
tab.load(5)
fails(tab), turn(0.1)
done = after(lambda: says(old))
fails(tab), turn(0.1)
again = after(lambda: says(old))
check("... with failures that can be its own: once more, and slow again it still gets what is meant for it",
      (done, again) == ((1, 0), (0, 0)) and alone(tab), (done, again, heard, tab.ended))
old = title()
tab.load(5)
tab.tell(1)
tab.load(5)
fails(tab), turn(0.1)
heard.clear()
done = after(lambda: (says(old), ready(tab, title())))
check("... there just before it's asked for again: that one's word isn't taken, its second try's is", done[0] == 1 and heard == []
      and alone(tab), (done, heard, tab.ended))

# a failure that is its own
tab.load(5)
done = after(lambda: (tab.tell(1), fails(tab)))
check("a page that fails: asked for once more, as before", done == (1, 0) and tab.ended == [True] and shown() == URL % 5, (done, tab.ended))
check("... and is there", alone(tab), (heard, tab.ended))
tab.load(5)
fails(tab), turn(0.3)
tab.ended.clear()
done = after(lambda: fails(tab))
check("... twice: told", done == (0, 0) and tab.ended == [False], (done, tab.ended))
tab.load(5)
tab.tell(1)
tab.load(5)
done = after(lambda: (fails(tab, CANCELLED), tab.tell(1), fails(tab)))
check("the first broken off, and the second fails: that is asked for once more at once", done == (1, 0) and alone(tab), (done, heard, tab.ended))
tab.load(5)
first = title()
tab.tell(1)
tab.load(5)
fails(tab)
done = after(lambda: None, 0.1)
check("another failure, the first's or the second's: the page there is asked a little later", done == (0, 1) and P.fo_last_eval().decode() == loads.WHICH, done)
done = after(lambda: says(first))
check("... still the first: the second is asked for once more", done == (1, 0) and alone(tab), (done, heard, tab.ended))
for name, answer in (("the second", ""), ("not all of it yet", "?")):
    tab.load(5)
    tab.tell(1)
    tab.load(5)
    fails(tab)
    turn(0.1)
    done = after(lambda: says(title() + answer))
    check(f"... {name}: nothing more", done == (0, 0) and alone(tab), (done, heard, tab.ended))
tab.load(5)
tab.tell(1)
tab.load(5)
fails(tab)
tab.load(5)
check("... a third page meanwhile: nobody asks for the one before", after(lambda: None, 0.1) == (0, 0) and alone(tab), (heard, tab.ended))
tab.load(5)
tab.tell(1)
done = after(lambda: fails(tab, CANCELLED), 0.1)
check("one that is broken off by itself, before it was there: asked a little later", done == (0, 1), done)
done = after(lambda: says(""))
check("... it isn't there: once more", done == (1, 0) and alone(tab), (done, heard, tab.ended))
for how in (CANCELLED, REAL):
    tab.load(5)
    tab.tell(1)
    ready(tab)
    tab.ended.clear()
    done = after(lambda: fails(tab, how, True))
    check(f"... after it was ({how}): told that it's over, and it stays", done == (0, 0) and tab.ended == [False]
          and tab.page.url().toString() == URL % 5, (done, tab.ended))
tab.load(5)
check("... and the next as if by itself", alone(tab), (heard, tab.ended))
get, wk.prop = wk.prop, lambda obj, name, *more: 1 / 0 if name == "code" else get(obj, name, *more)
tab.load(5)
done = after(lambda: (tab.tell(1), fails(tab, CANCELLED)))
wk.prop = get
check("an error that can't be read: as Kioku has it", done == (1, 0) and alone(tab), (done, heard, tab.ended))
broken = types.SimpleNamespace(status_code=200, set_data=None, get_data=lambda: 1 / 0)
mediasrv.legacy_page_data = lambda: broken
loads._patch_server()
with mediasrv.app.test_request_context(headers={loads.NAME: "kc1"}):
    check("a name that can't be put in: noted, the page comes as ever", mediasrv.legacy_page_data() is broken
          and "kept running after an error in core.loads._patch_server" in LOG.getvalue(), LOG.getvalue()[-300:])
mediasrv.legacy_page_data = own
loads._patch_server()

tab = Tab(heard=hear)
heard.clear()
tab.load(5)
tab.load(HOME + "graphs")
ready(tab, title())
check("a page of the other kind after it: the first one's word isn't its own", heard == [], heard)
ready(tab, "")
check("... which has no name", heard == [READY], heard)
tab.load(HOME + "graphs")
tab.load(5)
ready(tab, "")
check("... and the other way round", heard == [READY], heard)
ready(tab, title())
check("... this one's word is", heard == [READY] * 2, heard)
heard.clear()
tab.load(5)
tab.load(5)
tab.page.setHtml("<html>by hand</html>")
ready(tab)
check("a page that is set without a load: its word is its own", heard == [READY], heard)
heard.clear()
tab.load(5)
tab.load(5)
last = tab.page.__dict__.pop("_last_load")
ready(tab)
tab.page._last_load = last
check("a Kioku that remembers a page's address elsewhere: its own way", heard == [READY], heard)
site = Tab()
site.load("https://example.com/")
site.load("https://example.com/2")
check("a view that shows another site: told as it is", after(lambda: fails(site, CANCELLED)) == (0, 0) and site.ended == [False], site.ended)
silent()

# --- a finished deck's page that is left -------------------------------------------------------------------------------
tab, boxes = Tab(heard=hear), []
tab.page.javaScriptAlert = lambda url, text: boxes.append(text)


def alert(text):
    boxes.clear()
    tab.web.on_alert(text)
    turn(0.01)
    return list(boxes)


tab.load(5)
check("(a page is there)", alone(tab))
LOST = "TypeError: Load failed"
check("a page that is there says that a question to Anki failed: a box, as ever", alert(LOST) == [LOST], boxes)
tab.load(5)
check("... broken off, because another page is on its way: none", alert(LOST) == [])
check("... anything else it says then: a box", alert("Hello") == ["Hello"], boxes)
check("... and once the other one is there: a box again", alone(tab) and alert(LOST) == [LOST], boxes)

from aqt import mediasrv  # noqa: E402
import kioku.custom as kit  # noqa: E402

dict(kit.core.start._waiting)["a finished deck's page that is left"]()  # (as the kit does once Anki's backend is there)
moved, later, done = [], [], [False]
mw = aqt.mw
mw.state, mw.moveToState = "overview", moved.append
mw.col = types.SimpleNamespace(sched=types.SimpleNamespace(_is_finished=lambda: done[0]))
mw.taskman = types.SimpleNamespace(run_on_main=later.append)
backend, mediasrv.raw_backend_request = mediasrv.raw_backend_request, lambda name: lambda: name.encode()


def asked(state):
    """The finished deck's page asks how things stand; Anki's window is somewhere (`state`) by the time it can act on it."""
    moved.clear(), later.clear()
    out, mw.state = mediasrv.post_handlers["congratsInfo"](), state
    for fn in later:
        fn()
    return out, list(moved)


check("there are cards again: to the deck's page, from there", asked("overview") == (b"congrats_info", ["overview"]), moved)
check("... not out of a review opened since, nor from the deck list", [asked("review"), asked("deckBrowser")] == [(b"congrats_info", [])] * 2, moved)
switch(False)
check("... Speed off: as Anki does it", asked("review") == (b"congrats_info", ["overview"]), moved)
switch(True)
done[0] = True
check("still finished: it stays", asked("overview") == (b"congrats_info", []), moved)
mediasrv.raw_backend_request = backend

# --- closed ------------------------------------------------------------------------------------------------------------
tab = Tab(heard=hear)
tab.load(5)
tab.tell(1)
tab.load(5)
fails(tab)
tab.page.runJavaScript("never answered", got.append)
ready(tab)
address, gone = tab.ptr, [weakref.ref(x) for x in (tab.web, tab.page, tab.view)]
said, asked = len(heard), evals.value
tab.web.close()
check("a closed page: its messages reach nobody", P.fo_post(address, b"kiokuChannel", b'{"obj":"py","method":"cmd","args":["late"]}', 1) == 0
      and len(heard) == said)
tab.tell(2)
check("... nor what WebKit still says about it", tab.ended == [], tab.ended)
while P.fo_answer(None, None):  # (as WebKit does when a page goes: every script has its answer)
    pass
tab.page.deleteLater()  # (as AnkiWebView.cleanup does)
tab.view.deleteLater()
del tab
turn(0.1)
app.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
gc.collect()
check("... and nothing of it is kept", [r() for r in gone] == [None] * 3, [r() for r in gone])
check("... nor asked of it, nor heard, for what was still open", evals.value == asked and len(heard) == said, (evals.value - asked, heard[said:]))

# --- the switch, the kit's own lists -----------------------------------------------------------------------------------
tab = Tab(heard=hear)
tab.load(5)
switch(False)
lines = tab.load(5)
check("Speed off: Kioku's own way, scripts and page", asked_for(lines) == 1 and sum("addUserScript:" in x for x in lines) == len(tab.scripts())
      and title() is None and "_kc_load" not in tab.web.__dict__, lines)
heard.clear()
tab.load(5)
ready(tab)
done = after(lambda: (tab.tell(1), fails(tab, CANCELLED)))
check("... what a page says and what WebKit tells, too", heard == [READY] and done == (1, 0), (heard, done))
check("... and rubicon's own look-ups", READ in told(lambda: api.ObjCClass("UISwitch").alloc()) and found() == before)
switch(True)
check("on again", tab.load(5) and tab.web._kc_load.name == title() and not any("UserScript" in x for x in tab.load(5))
      and READ not in told(lambda: api.ObjCClass("UISlider").alloc()))
real_part, lookups._patch_rubicon = lookups._patch_rubicon, lambda: 1 / 0
compat.problems.clear()
start.run("core.lookups", lookups.install)
lookups._patch_rubicon = real_part
check("a part that can't be put in: reported", compat.problems == ["core.lookups: ZeroDivisionError: division by zero"], compat.problems)
compat.problems.clear()
without = {name: sys.modules[name] for name in ("kioku_platform.webview", "rubicon.objc")}
sys.modules.update(dict.fromkeys(without))  # (what an import of a module that isn't there comes to)
for module in (lookups, loads, pagescripts):
    start.run(module.__name__, module.install)
sys.modules.update(without)
check("without Kioku's iOS layer (a test's stand-in): nothing put in, nothing reported", compat.problems == []
      and sum("not here" in line for line in LOG.getvalue().splitlines()[-3:]) == 3, (compat.problems, LOG.getvalue()[-200:]))
names = start.FEATURES
check("first in the kit after the guard: before any web view is made", names[:3] == ("core.guard", "core.lookups", "core.loads"), names[:3])
called, lookups.apply = [], lambda: called.append(1)
speed.apply()
check("Speed's switch reaches it", called == [1])
compat.problems.clear()
missing = [p for p in compat.check() if "two pages" in p or "set_user_scripts" in p or "load_url" in p]
check("compat finds what it wraps in this Kioku", missing == [], missing)
sys.path.insert(0, os.path.dirname(HERE))
from tools.ipa import points  # noqa: E402
mine = [(rel, needle) for rel, needle, what in points.listed() if what.startswith(
    ("one method looked up", "no C type", "a page's scripts", "two pages soon", "a finished deck's page that is left"))]
lost = [n for rel, n in mine if not points.is_in(open(os.path.join(APP, rel), encoding="utf-8").read(), n)]
check("... and the build checks its text", len(mine) >= 10 and lost == [], lost)

# -103: the strip behind the clock (strip.Native), rubicon's calls and their types
from kioku.custom.bars import strip as strips  # noqa: E402


class Rect(ctypes.Structure):
    _fields_ = [(n, ctypes.c_double) for n in "xywh"]


P.fo_last_rect.restype, P.fo_last_color.restype, P.fo_last_color.argtypes = Rect, ctypes.c_double, [ctypes.c_int]
host = P.fo_view()
strip = strips.Native()
for _ in range(2):
    strip.show(types.SimpleNamespace(winId=lambda: host, width=lambda: 462), 69, (208, 207, 205))
at, shade = P.fo_last_rect(), [round(P.fo_last_color(i) * 255) for i in range(4)]
check("the strip behind the clock: a view under the pages, as wide as the window, in points and the card's colour",
      wk.same(wk.prop(strip.view, "superview"), api.ObjCInstance(ptr(host))) and (at.x, at.y, at.w) == (0, 0, 393)
      and abs(at.h - 69 * 393 / 462) < .01 and shade == [208, 207, 205, 255], (at.x, at.y, at.w, at.h, shade))

# -107: the fade behind the clock (clockfade.Native), and how far the page reaches up (floatviews.Native)
from kioku.custom.bars import clockfade, floating, floatviews  # noqa: E402

screen, bars_view = api.ObjCInstance(ptr(P.fo_view())), api.ObjCInstance(ptr(P.fo_view()))
inner = api.ObjCInstance(ptr(P.fo_view()))
screen.addSubview_(bars_view)
bars_view.addSubview_(inner)
bars_view.setClipsToBounds_(True)
screen.setClipsToBounds_(True)
reach = floatviews.Native()
check("how far down the bars' view starts is counted from iOS's window", (reach.rise(screen), reach.rise(bars_view), reach.rise(inner)) == (0, 59, 118))
opened = reach.open_up(inner)
check("a page may reach out of the views it is in, iOS's window left alone", len(opened) == 1 and wk.same(opened[0], bars_view)
      and not wk.prop(bars_view, "clipsToBounds") and wk.prop(screen, "clipsToBounds"), opened)
reach.clip(opened)
check("... and back", bool(wk.prop(bars_view, "clipsToBounds")))
fade = clockfade.Native()
for solid in (True, False):
    fade.show((bars_view, -59.0, 393.0, 59.0), (208, 207, 205), solid)
    alphas = [round(float(wk.prop(row, "alpha")), 2) for row in fade.rows]
    if solid:
        check("under a sheet: solid", set(alphas) == {1.0}, alphas)
at, shade = P.fo_last_rect(), [round(P.fo_last_color(i) * 255) for i in range(4)]
check("the clock's fade: in the page's view, rows that thin out down to the bar, in the card's colour",
      wk.same(wk.prop(fade.view, "superview"), bars_view) and alphas[0] == 1 and alphas == sorted(alphas, reverse=True) and alphas[-1] < .1
      and abs(at.y + at.h - 59) < .01 and shade == [208, 207, 205, 255], (alphas, at.y, at.h, shade))
fade.hide()
check("... and away", wk.prop(fade.view, "superview") is None)
# -130: a bar that opens or closes asks three or four times: only what differs goes to iOS
strip.show(types.SimpleNamespace(winId=lambda: host, width=lambda: 400), 40, (1, 2, 3))  # (what was sent last is another's now)
before = P.fo_last_rect()
fade.show((bars_view, -59.0, 393.0, 59.0), (208, 207, 205), False)
after = P.fo_last_rect()
check("... there again as it was: no frame and no colour sent anew", wk.same(wk.prop(fade.view, "superview"), bars_view)
      and (after.x, after.y, after.w, after.h) == (before.x, before.y, before.w, before.h)
      and [round(P.fo_last_color(i) * 255) for i in range(3)] == [1, 2, 3])
fade.show((bars_view, -59.0, 852.0, 59.0), (10, 20, 30), True)
at = P.fo_last_rect()
check("... the phone turned, another colour, a sheet over it: all of that is", at.w == 852 and [round(P.fo_last_color(i) * 255) for i in range(3)] == [10, 20, 30]
      and {round(float(wk.prop(row, "alpha")), 2) for row in fade.rows} == {1.0}, (at.w,))
fade.hide()

# -106: a file that starts Kioku comes with the scene (openin._first_files), through rubicon's calls
from ctypes import c_bool  # noqa: E402

from rubicon.objc import NSObject, ObjCClass  # noqa: E402

from kioku.custom.system import openin  # noqa: E402

given = os.path.join(WORK, "elsewhere")
os.makedirs(given)
for name in ("Kioku_Patch.ankiaddon", "photo.png"):
    with open(os.path.join(given, name), "w") as fh:
        fh.write(name)
calls = []


class KCURL(NSObject):
    @objc_method
    def path(self):
        return P_path[self.ptr.value]

    @objc_method
    def startAccessingSecurityScopedResource(self) -> c_bool:  # noqa: N802
        calls.append("start")
        return True

    @objc_method
    def stopAccessingSecurityScopedResource(self) -> None:  # noqa: N802
        calls.append("stop")


class KCContext(NSObject):
    @objc_method
    def URL(self):  # noqa: N802
        return P_url[self.ptr.value]


class KCSet(NSObject):
    @objc_method
    def allObjects(self):  # noqa: N802
        return everything


class KCOptions(NSObject):
    @objc_method
    def URLContexts(self):  # noqa: N802
        return contexts


class QIOSWindowSceneDelegate(NSObject):
    @objc_method
    def scene_willConnectToSession_options_(self, scene, session, options) -> None:  # noqa: N802
        calls.append("Qt")


P_path, P_url, everything = {}, {}, ObjCClass("NSMutableArray").arrayWithCapacity_(2)
for name in ("Kioku_Patch.ankiaddon", "photo.png"):
    url, context = KCURL.alloc().init(), KCContext.alloc().init()
    P_path[url.ptr.value], P_url[context.ptr.value] = api.ObjCInstance(ptr(P.fo_string(os.path.join(given, name).encode()))), url
    everything.addObject_(context)
contexts = KCSet.alloc().init()
was, sys.platform = sys.platform, "ios"
try:
    openin._first_files()
    openin._first_files()  # (a second time does nothing)
finally:
    sys.platform = was
delegate = QIOSWindowSceneDelegate.alloc().init()
delegate.scene_willConnectToSession_options_(None, None, KCOptions.alloc().init())
check("a file that starts Kioku: Qt connects the scene first, the add-on is copied in while iOS allows it, a picture isn't",
      calls == ["Qt", "start", "stop"] and [os.path.basename(p) for p in openin._waiting] == ["Kioku_Patch.ankiaddon"]
      and open(openin._waiting[0]).read() == "Kioku_Patch.ankiaddon", (calls, openin._waiting, LOG.getvalue()[-600:]))
contexts = None
delegate.scene_willConnectToSession_options_(None, None, KCOptions.alloc().init())
delegate.scene_willConnectToSession_options_(None, None, None)
check("... and a start without one", calls == ["Qt", "start", "stop", "Qt", "Qt"] and len(openin._waiting) == 1
      and "Traceback" not in LOG.getvalue()[-600:], (calls, LOG.getvalue()[-600:]))

# -108: the watch on the top bar's taps (bartap.py) and the screen's frames (glide.py): rubicon's calls and their types
from kioku.custom.bars import bartap  # noqa: E402
from kioku.custom.input import glide  # noqa: E402
from rubicon.objc import CGPoint, objc_classmethod  # noqa: E402

told_ = {}


class KCTestTapGestureRecognizer(NSObject):
    @objc_method
    def initWithTarget_action_(self, target, action: api.SEL):  # noqa: N802
        told_.update(target=target, action=action.name)
        return self

    @objc_method
    def setDelegate_(self, delegate) -> None:  # noqa: N802
        told_["delegate"] = delegate

    @objc_method
    def setCancelsTouchesInView_(self, yes: bool) -> None:  # noqa: N802
        told_["cancels"] = yes

    @objc_method
    def setDelaysTouchesBegan_(self, yes: bool) -> None:  # noqa: N802
        told_["began"] = yes

    @objc_method
    def setDelaysTouchesEnded_(self, yes: bool) -> None:  # noqa: N802
        told_["ended"] = yes

    @objc_method
    def locationInView_(self, view) -> CGPoint:  # noqa: N802
        return CGPoint(20, 17)

    @objc_method
    def view(self):
        return the_window


class KCWindow(ObjCClass("UIView")):
    @objc_method
    def addGestureRecognizer_(self, recognizer) -> None:  # noqa: N802
        told_["on"] = recognizer

    @objc_method
    def hitTest_withEvent_(self, point: CGPoint, event):  # noqa: N802
        return bar_view


class KCTestDisplayLink(NSObject):
    @objc_classmethod
    def displayLinkWithTarget_selector_(cls, target, selector: api.SEL):  # noqa: N802
        told_.update(frames=target, selector=selector.name)
        return KCTestDisplayLink.alloc().init()

    @objc_method
    def setPaused_(self, yes: bool) -> None:  # noqa: N802
        told_["paused"] = yes

    @objc_method
    def setPreferredFramesPerSecond_(self, n: int) -> None:  # noqa: N802
        told_["fps"] = n

    @objc_method
    def addToRunLoop_forMode_(self, loop, mode) -> None:  # noqa: N802
        told_["mode"] = str(mode)

    @objc_method
    def targetTimestamp(self) -> ctypes.c_double:  # noqa: N802
        return 12.5


class KCTestRunLoop(NSObject):
    @objc_classmethod
    def mainRunLoop(cls):  # noqa: N802
        return KCTestRunLoop.alloc().init()


class KCTestEdgePan(NSObject):
    """A gesture of iOS's own on the bar's view (-109: the log names those that have begun with a tap)."""

    @objc_method
    def state(self) -> ctypes.c_long:
        return told_.get("state", 0)


bar_view = ObjCClass("UIView").alloc().initWithFrame_(((0, 0), (393, 35)))
the_window, gestures = KCWindow.alloc().init(), ObjCClass("NSMutableArray").arrayWithCapacity_(2)
gestures.addObject_(KCTestEdgePan.alloc().init())
native = types.SimpleNamespace(host=lambda w: w, size=lambda v: (393.0, 35.0),
                               prop=lambda o, n: {"window": the_window, "gestureRecognizers": gestures}[n] if n != "state" else o.state(),
                               frame=lambda v: (0.0, 0.0, 393.0, 35.0), parent=lambda v: None)
import rubicon.objc as rubicon  # noqa: E402

stands = {"UITapGestureRecognizer": KCTestTapGestureRecognizer, "CADisplayLink": KCTestDisplayLink, "NSRunLoop": KCTestRunLoop}
rubicon.ObjCClass = lambda name: stands.get(name) or ObjCClass(name)  # (the runtime here makes up an empty one for each of iOS's names)
kept = floating._s.native, aqt.mw, bartap.began, bartap.tapped
floating._s.native, aqt.mw = native, types.SimpleNamespace(toolbarWeb=bar_view)
seen_ = []
bartap.began = lambda *a: seen_.append(a) or len(seen_) == 1
bartap.tapped = lambda *a: seen_.append((*a[:4], a[4]()))
check("the top bar's watch: on iOS's window, and it takes no touch from anybody", bartap._attach() and told_["action"] == b"tapped:"
      and (told_["cancels"], told_["began"], told_["ended"]) == (False,) * 3 and told_["on"] is not None, told_)
watcher, recog = told_["delegate"], told_["on"]
first = watcher.gestureRecognizer_shouldReceiveTouch_(recog, recog)
second = watcher.gestureRecognizer_shouldReceiveTouch_(recog, recog)
check("... asked for each touch, its place in the bar", (bool(first), bool(second), seen_) == (True, False, [(20.0, 17.0, 393.0, 35.0)] * 2), (first, second, seen_))
check("... beside every other recognizer", bool(watcher.gestureRecognizer_shouldRecognizeSimultaneouslyWithGestureRecognizer_(recog, recog)))
seen_.clear()
watcher.tapped_(recog)
turn(.05)
check("... a tap: its place, and what iOS gives it to", seen_ == [(20.0, 17.0, 393.0, 35.0, "UIView 0,0 393x35")], (seen_, LOG.getvalue()[-400:]))
told_["state"] = 1
watcher.tapped_(recog)
turn(.05)
check("... and the gesture that has begun with it", seen_[-1][4] == "UIView 0,0 393x35; gestures: KCTestEdgePan", (seen_, LOG.getvalue()[-400:]))
floating._s.native, aqt.mw, bartap.began, bartap.tapped = kept
frames_ = []
link = glide.Link(frames_.append)
check("the screen's frames: waiting, whatever else is touched", (told_["paused"], told_["selector"], told_["mode"]) == (True, b"frame:", "kCFRunLoopCommonModes"), told_)
link.run(True)
told_["frames"].frame_(link.link)
check("... one call a frame, with the time it shows", frames_ == [12.5] and told_["paused"] is False and not glide._state.broken, (frames_, LOG.getvalue()[-400:]))

rubicon.ObjCClass = ObjCClass

if "--measure" in MEASURE:
    for way in ("--without", "--with"):
        print(f"\n{way[2:]} lookups.py and loads.py (pagescripts.py in both)")
        sys.stdout.flush()
        subprocess.run([sys.executable, os.path.abspath(__file__), way], stderr=subprocess.DEVNULL)

print(f"\n{N[0] - len(FAILS)}/{N[0]} passed" + (f", FAILED: {FAILS}" if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
