"""-97: windows' pages in the top bar's process (webshare.py), with Kioku's own web view code (its webview.py and
webengine.py, as in the app) and Anki's own page class on stand-ins for rubicon and WebKit: which pages, the order of
the calls, each call WebKit may lack, the file that says a try is under way, the end of a closed window's page; and a
page's texts sent once. A call that would end the app on a phone ends this test. What it does to the times, WebKit's
side of it and a page's own checks were measured on the rig; iOS can only be seen on a phone (what becomes of an open
editor when iOS ends its page's process: t97_c2.py). Needs KIOKU_APP and KIOKU_REAL.

    python3 t97_c.py
"""
import importlib.util
import inspect
import itertools
import json
import logging
import os
import shutil
import sys
import tempfile
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402

paths.fakes(real_aqt=True)
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


# --- rubicon and WebKit, as far as Kioku's webview.py asks -----------------------------------------------------------
LOG, LACKS, IDS = [], set(), itertools.count(100)
DOCS = tempfile.mkdtemp(prefix="t97c-")
MARKER = os.path.join(DOCS, ".kc-webshare-trying")


class Ended(BaseException):
    """What WebKit, or a message nobody answers, ends the app with."""


def said():
    try:
        return open(MARKER, encoding="utf-8").read().rsplit(" ", 1)[-1]
    except OSError:
        return ""


class Obj:
    """An Objective-C object: what it is told goes to LOG."""

    def __init__(self, kind, **has):
        self.__dict__.update(kind=kind, ptr=types.SimpleNamespace(value=next(IDS)), **has)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)

        def told(*args):
            LOG.append((self.kind, name, args))
            return Obj(f"{self.kind}.{name}")
        return told

    def respondsToSelector_(self, sel):
        return sel not in LACKS


class Config(Obj):
    def __init__(self, pool=None, store=None):
        super().__init__("config", processPool=pool or Obj("pool"), websiteDataStore=store or DEFAULT_STORE,
                         preferences=Obj("preferences"), userContentController=Obj("controller"), related=None)

    def setProcessPool_(self, pool):
        if "setProcessPool:" in LACKS:
            raise Ended("setProcessPool:")
        LOG.append(("config", "setProcessPool:", (pool,)))
        self.processPool = pool

    def setWebsiteDataStore_(self, store):
        if "setWebsiteDataStore:" in LACKS:
            raise Ended("setWebsiteDataStore:")
        LOG.append(("config", "setWebsiteDataStore:", (store,)))
        self.websiteDataStore = store


class View(Obj):
    def __init__(self, config):
        other = config.related
        LOG.append(("view", "init", (config, said())))
        if FAIL[0]:
            raise RuntimeError("no web view")
        if other is not None and (other.pool is not config.processPool or other.store is not config.websiteDataStore):
            raise Ended("Related web view has process pool ... but configuration specifies a different process pool")
        super().__init__("view", made_with=config, pool=config.processPool, store=config.websiteDataStore,
                         scrollView=Obj("scroll"), pid=other.pid if other is not None else next(IDS), closed=0)

    @property
    def configuration(self):
        if "configuration" in LACKS:
            raise Ended("configuration")
        return Config(self.pool, self.store)  # (WebKit gives a copy)


def send_message(obj, name, *args, restype=None, argtypes=None):
    if name in LACKS:
        raise Ended(name)
    LOG.append((obj.kind, name, args))
    if name == "_setRelatedWebView:":
        obj.related = args[0]
    elif name == "_webProcessIdentifier":
        return obj.pid
    elif name == "_close":
        obj.closed += 1


class Class(Obj):
    """A class; the two that matter make the objects above."""

    def alloc(self):
        if self.kind == "WKWebViewConfiguration":
            return types.SimpleNamespace(init=Config)
        if self.kind == "WKWebView":
            return types.SimpleNamespace(initWithFrame_configuration_=lambda rect, config: View(config))
        return Obj(self.kind)


class NSObject:
    @classmethod
    def alloc(cls):
        return types.SimpleNamespace(init=cls)


FAIL = [False]
DEFAULT_STORE = Obj("store")
objc = types.ModuleType("rubicon.objc")
vars(objc).update(
    Block=lambda fn, *a: fn, ObjCBlock=lambda *a: None, ObjCInstance=type("ObjCInstance", (), {}), NSObject=NSObject,
    CGPoint=lambda *a: a, CGSize=lambda *a: a, CGRect=lambda *a: a, ObjCClass=Class, SEL=lambda name: name,
    at=lambda text: text, objc_method=lambda fn: fn, py_from_ns=lambda value: value)
api, runtime = types.ModuleType("rubicon.objc.api"), types.ModuleType("rubicon.objc.runtime")
api.ObjCBoundMethod = type("ObjCBoundMethod", (), {})
vars(runtime).update(load_library=lambda name: None, objc_id=object, send_message=send_message)
sys.modules.update({"rubicon": types.ModuleType("rubicon"), "rubicon.objc": objc, "rubicon.objc.api": api,
                    "rubicon.objc.runtime": runtime})


# --- Kioku's own files and Anki's ------------------------------------------------------------------------------------
def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(paths.APP, "app", *path))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


platform = types.ModuleType("kioku_platform")
platform.__path__ = []
platform.documents_dir = lambda: DOCS
sys.modules["kioku_platform"] = platform
sys.modules["kioku_platform.keys"] = platform.keys = types.SimpleNamespace(install=lambda: None)
wk = platform.webview = load("kioku_platform.webview", "kioku_platform", "webview.py")
wk._input = Obj("input delegate")
platform.WebView = wk.WebView

import PyQt6  # noqa: E402

import kioku  # noqa: E402

kioku.webengine = load("kioku.webengine", "kioku", "webengine.py")
for shim in ("QtWebChannel", "QtWebEngineCore", "QtWebEngineWidgets"):
    setattr(PyQt6, shim, load(f"PyQt6.{shim}", "PyQt6", f"{shim}.py"))

import anki.lang  # noqa: E402

anki.lang.set_lang("en_US")
import aqt  # noqa: E402
from aqt.qt import QApplication, QEvent, sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

app = QApplication(["t97_c"])
from anki.generic_pb2 import Json  # noqa: E402
from aqt import mediasrv  # noqa: E402
from aqt.webview import AnkiWebPage, AnkiWebViewKind as Kind  # noqa: E402

from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import safestart  # noqa: E402
from kioku.custom.settings import migrate, webprefs  # noqa: E402
from kioku.custom.core.risky import Risky  # noqa: E402
from kioku.custom.system import pagetexts, recover, webshare  # noqa: E402


class Lines(logging.Handler):
    got: list = []

    def emit(self, record):
        self.got.append(record.getMessage())


logging.getLogger("kioku.custom.system.webshare").addHandler(Lines())
logging.getLogger("kioku.custom.system.webshare").setLevel(logging.INFO)
logging.getLogger("kioku.custom.core.risky").addHandler(Lines())


def settle():
    for _ in range(4):
        app.sendPostedEvents(None, 0)
        app.processEvents()


def setting(**values):
    aqt.mw.pm.meta[custom.config.KEY] = {"enabled": True, **values}


def page(kind=None, **more):
    """A window's page as Anki's AnkiWebView makes it."""
    LOG.clear()
    return AnkiWebPage(lambda cmd: None, *([kind] if kind is not None else []), **more)


def related(p):
    return p._web.webview.made_with.related


def start(found=None):
    """The app starts; `found`: what the last run left in the file (None: no file)."""
    webshare.SHARING, webshare.CLOSING = (Risky(r.file, r.without) for r in (webshare.SHARING, webshare.CLOSING))
    webshare._first = True
    Lines.got.clear()
    if os.path.exists(MARKER):
        os.remove(MARKER)
    if found is not None:
        with open(MARKER, "w", encoding="utf-8") as fh:
            fh.write(f"{safestart.key()} {found}" if " " not in found else found)


class Bar:
    """The top bar, as far as it is asked."""

    def __init__(self, p):
        self.p = p

    def page(self):
        return self.p


aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={}), toolbarWeb=None, web=None)
setting()
OWN_INIT, OWN_CLOSE, OWN_PAGE = wk.WebView.__init__, wk.WebView.close, AnkiWebPage.__init__
ANSWER = [b""]
mediasrv.post_handlers["i18nResources"] = lambda: ANSWER[0]
custom.core.start._backend_ready = True
webshare.install()
pagetexts.install()
start()

# --- the switch ------------------------------------------------------------------------------------------------------
check("on for everyone, no row", custom.config.DEFAULTS["window_process"] is True and "window_process" in migrate.NO_ROW)

# --- the calls, in their order ------------------------------------------------------------------------------------
early = page(Kind.DECK_STATS)
check("no top bar yet: a process of its own", related(early) is None and said() == "")
top = page(Kind.TOP_TOOLBAR)
top._web.webview.store = Obj("another store")  # (whatever the top bar has is what a window gets)
bar = top._web.webview
aqt.mw.toolbarWeb = Bar(top)
first = page(Kind.DECK_STATS)
names = [f"{who} {what}" for who, what, _a in LOG]
order = ["view _webProcessIdentifier", "config setProcessPool:", "config setWebsiteDataStore:",
         "config _setRelatedWebView:", "config setAllowsInlineMediaPlayback_", "view init"]
at = [names.index(x) if x in names else -1 for x in order]
check("asked for its process, then pool, store and the related view, then what Kioku sets, then the web view",
      -1 not in at and at == sorted(at), names)
args = {what: a for _w, what, a in LOG}
check("pool and store are the top bar's own, and so is the view", args["setProcessPool:"][0] is bar.pool
      and args["setWebsiteDataStore:"][0] is bar.store and args["_setRelatedWebView:"][0] is bar)
check("it runs in the top bar's process", first._web.webview.pid == bar.pid)
check("Kioku's class is back in its place", isinstance(wk.WKWebViewConfiguration, Class))
check("each page has its own scripts and messages",
      first._web.controller is not top._web.controller and first._web.controller is first._web.webview.made_with.userContentController)
check("the profile (and with it Anki's key) is the kind's, as before", first.profile() is early.profile()
      and first.profile() is not top.profile())
bad = Config()
bad.related = bar
try:
    View(bad)
    check("(the stand-in ends the app when the pools differ)", False)
except Ended:
    check("(the stand-in ends the app when the pools differ)", True)

# --- the file that says a try is under way ---------------------------------------------------------------------------
check("a try is counted before the web view is made", args["init"][1] == "1", args["init"])
check("... until the page has loaded", said() == "1")
first._web.on_load_finished(False)
check("... a load that failed is no crash, and no proof", said() == "0" and not webshare.SHARING.works)
first._web.on_load_finished(True)
check("... then it is good", said() == "good")
check("the log says whose process it is", any("in the top bar's, was loaded" in x for x in Lines.got), Lines.got)
os.remove(MARKER)
second = page(Kind.DECK_OPTIONS)
check("... and the next ones need no file", related(second) is bar and said() == "")
start("1")
check("a start that finds a try that never ended: one more", related(page(Kind.DECK_STATS)) is bar and said() == "2")
start("2")
off = page(Kind.DECK_STATS)
check("... after two: off, and says so", related(off) is None and any("Kioku ended" in x for x in Lines.got))
check("... and stays off", related(page(Kind.EDITOR)) is None and said() == "2")
start("19.0|abc|2026.12.24-96||25.1.0 2")
check("another build's or another iOS's tries don't count", related(page(Kind.DECK_STATS)) is bar and said() == "1")
start("nonsense")
check("nor does what can't be read", related(page(Kind.DECK_STATS)) is bar and said() == "1")
start("good")
known = page(Kind.DECK_STATS)
made = next(a for _w, what, a in LOG if what == "init")
check("a build that has done it: no more tries to note", related(known) is bar and made[1] == said() == "good")
start()
short = page(Kind.DECK_STATS)
check("closed before it had loaded ...", said() == "1")
sip.delete(short)
settle()
check("... is no crash", said() == "0" and short._web.webview.closed == 1)
start()
real = safestart.documents_dir
safestart.documents_dir = safestart.documents_dir = lambda: "/nowhere/at/all"
check("a try that can't be noted isn't made", related(page(Kind.DECK_STATS)) is None)
safestart.documents_dir = safestart.documents_dir = real

# --- calls WebKit may lack, a top bar without a process, errors ----------------------------------------------------------
start()
for name in ("_webProcessIdentifier", "_close", "configuration", "setProcessPool:", "setWebsiteDataStore:",
             "_setRelatedWebView:", "processPool", "websiteDataStore"):
    LACKS.add(name)
    lone = page(Kind.DECK_STATS)
    config = lone._web.webview.made_with
    check(f"without {name}: a process of its own, nothing of the top bar's",
          related(lone) is None and config.processPool is not bar.pool and config.websiteDataStore is DEFAULT_STORE)
    LACKS.clear()
check("... and no try counted against it", said() == "0")
bar.pid, pid = 0, bar.pid
gone = page(Kind.DECK_STATS)
check("the top bar's process ended: not asked to start one", related(gone) is None
      and "_setRelatedWebView:" not in [x[1] for x in LOG] and gone._web.webview.pid)
bar.pid = pid + 1
check("... once it is drawn again, windows are with it again", related(page(Kind.DECK_STATS)) is bar)
bar.pid = pid
for what, value in (("no top bar", None), ("a top bar without a page", Bar(None))):
    aqt.mw.toolbarWeb = value
    check(f"{what}: a process of its own", related(page(Kind.DECK_STATS)) is None)
aqt.mw.toolbarWeb = Bar(top)
FAIL[0] = True
try:
    page(Kind.DECK_STATS)
    check("Kioku's own error comes through", False)
except RuntimeError:
    check("Kioku's own error comes through", True)
FAIL[0] = False
check("... and nothing is left behind", isinstance(wk.WKWebViewConfiguration, Class) and not webshare._asked and said() == "0")
own_send = wk.send_message


def broken(obj, name, *a, **k):
    if name == "_setRelatedWebView:":
        raise TypeError("rubicon")
    return own_send(obj, name, *a, **k)


wk.send_message = broken
lone = page(Kind.DECK_STATS)
wk.send_message = own_send
config = lone._web.webview.made_with
check("an error in between: a fresh configuration", config.related is None and config.processPool is not bar.pool
      and config.websiteDataStore is DEFAULT_STORE)

# --- which pages ---------------------------------------------------------------------------------------------------------
check("the card preview without a main page: on its own", related(page(Kind.PREVIEWER)) is None)
main = page(Kind.MAIN)
aqt.mw.web = Bar(main)
cards = main._web.webview
with_bar = {k.name for k in Kind if related(page(k)) is bar}
with_main = {k.name for k in Kind if related(page(k)) is cards}
check("Anki's own windows, by kind", with_bar | with_main == set(webshare.KINDS), with_bar ^ set(webshare.KINDS))
check("... not the main window's three, Card Templates, the old Statistics or add-ons'", not (with_bar | with_main) & {
    "DEFAULT", "MAIN", "TOP_TOOLBAR", "BOTTOM_TOOLBAR", "CARD_LAYOUT", "LEGACY_DECK_STATS"})
key = page(Kind.DECK_OPTIONS).profile()
check("the card preview goes with the main page, and no page there holds Anki's key", with_main == {"PREVIEWER"}
      and key not in (main.profile(), page(Kind.PREVIEWER).profile()) and page(Kind.EDITOR).profile() is key)
start()
preview = page(Kind.PREVIEWER)
preview._web.on_load_finished(True)
check("... which the log says too", any("in the main page's, was loaded" in x for x in Lines.got), Lines.got)
from PyQt6.QtWebEngineCore import QWebEnginePage  # noqa: E402

check("an add-on's page of its own", related(QWebEnginePage()) is None and related(page()) is None)
check("a kind given by name", related(page(kind=Kind.EDITOR)) is bar and related(page(kind=Kind.CARD_LAYOUT)) is None)
with webshare.together():
    ours, other = page(), page()
check("the kit's own page: the one made in there, only that", related(ours) is bar and related(other) is None)
try:
    with webshare.together():
        raise RuntimeError
except RuntimeError:
    pass
check("... and not one made after an error", related(page()) is None)
check("Settings' page is made that way", "with webshare.together():\n        web = AnkiWebView(" in inspect.getsource(webprefs.make))

# --- closing ------------------------------------------------------------------------------------------------------------
for name, p in (("a window's page", page(Kind.DECK_STATS)), ("a page of its own", page(Kind.CARD_LAYOUT))):
    view = p._web.webview
    LOG.clear()
    p.deleteLater()  # (what Anki's AnkiWebView.cleanup asks for)
    app.sendPostedEvents(p, QEvent.Type.DeferredDelete.value)
    told = [what for who, what, _a in LOG if what in ("removeFromSuperview", "removeAllScriptMessageHandlers", "_close")]
    settle()
    after = [what for who, what, _a in LOG if what in ("removeFromSuperview", "removeAllScriptMessageHandlers", "_close")]
    check(f"{name}: off the screen as before, and then it ends, once", view.closed == 1 and after[-1] == "_close"
          and after[:2] == ["removeFromSuperview", "removeAllScriptMessageHandlers"] and len(after) == 3, after)
    check("... after what else closing does", "_close" not in told, told)
last = page(Kind.CARD_LAYOUT)
LACKS.add("_close")
sip.delete(last)
settle()
LACKS.clear()
check("without _close: as before", last._web.webview.closed == 0)


def close_one():
    """A window's page is closed; how often it was ended, and what the file said when it was."""
    p = page(Kind.DECK_STATS)
    LOG.clear()
    sip.delete(p)
    settle()
    return p._web.webview.closed, ending()


def ending(state=None):
    """The file for the call that ends a page: what it says of this build, or (`state`) what the last run left in it."""
    if state is None:
        return open(ENDING, encoding="utf-8").read().rpartition(" ")[2] if os.path.exists(ENDING) else ""
    start("good")
    with open(ENDING, "w", encoding="utf-8") as fh:
        fh.write(f"{safestart.key()} {state}" if " " not in state else state)


ENDING = os.path.join(DOCS, webshare.CLOSING.file)
if os.path.exists(ENDING):
    os.remove(ENDING)
start("good")
check("a build's first call is counted before it is made", close_one() == (1, "1"))
check("... the next page's needs no count", close_one() == (1, "1"))
QTest.qWait(1100)
check("... and a second later it is good", ending() == "good")
ending("good")
check("a build that has done it: nothing more to note", close_one() == (1, "good") and (QTest.qWait(1100), ending())[1] == "good")
ending("1")
check("a run that finds one that didn't get through: one more try", close_one() == (1, "2"))
ending("2")
check("... after two: left out, as up to -96, and the log says so", close_one() == (0, "2")
      and any("when Python lets go" in x for x in Lines.got), Lines.got)
check("... for the whole run", close_one() == (0, "2"))
ending("19.0|abc|2026.12.24-96||25.1.0 2")
check("... another build's don't count", close_one() == (1, "1"))
QTest.qWait(1100)
start()

# --- the process ends while a window's page is on its way ---------------------------------------------------------------
from aqt.qt import QUrl  # noqa: E402

ASKED = []
aqt.mw.serverURL = lambda: "http://127.0.0.1:9/"


def coming(p, url="http://127.0.0.1:9/graphs"):
    """p has asked for its page."""
    p._web.load_url, p._web.url = lambda url, headers=None: ASKED.append(url), lambda: ""
    p.load(QUrl(url))
    ASKED.clear()
    return p, p._web.webview.ptr.value


start()
p, pointer = coming(page(Kind.DECK_STATS))
check("it is loaded again, from its address (WebKit has nothing to reload)", recover.ended(pointer) is True
      and (settle(), ASKED)[1] == ["http://127.0.0.1:9/graphs"], ASKED)
check("... which is no crash of the app", said() == "0" and not webshare.SHARING.works)
p._web.on_load_finished(True)
check("... and no proof that pages can share a process", said() == "0" and webshare._first)
p, pointer = coming(p)
check("... once: if that process ends too, Kioku's reload", recover.ended(pointer) is False and (settle(), ASKED)[1] == [])
p, pointer = coming(page(Kind.DECK_OPTIONS))
p._web.on_load_finished(True)
check("a page that is there is Kioku's to reload", recover.ended(pointer) is False)
p, pointer = coming(page(Kind.CARD_LAYOUT))
check("... and so is any page in a process of its own", recover.ended(pointer) is False)
p, pointer = coming(page(Kind.DECK_STATS))
setting(recover_pages=False)
check("... and every page with the switch for it off", recover.ended(pointer) is False)
setting()
check("a web view nobody knows", recover.ended(7) is False and (settle(), ASKED)[1] == [])

# --- a page's texts --------------------------------------------------------------------------------------------------------


def answer(langs, texts):
    return Json(json=json.dumps({"langs": langs, "resources": texts}).encode()).SerializeToString()


def told(raw):
    return json.loads(Json.FromString(raw).json)


ask = mediasrv.post_handlers["i18nResources"]
ANSWER[0] = anki.lang.current_i18n.i18n_resources_raw(b"")
own = told(ANSWER[0])
check("in English the engine sends the same texts twice", len(own["resources"]) == 2 and len(set(own["resources"])) == 1
      and len(own["resources"][0]) > 50_000, [len(x) for x in own["resources"]])
got = told(ask())
check("a page gets them once, under the same languages", got == {**own, "resources": [own["resources"][0], ""]}
      and len(ask()) < 0.55 * len(ANSWER[0]))
check("... made once", ask() is ask())
anki.lang.set_lang("de_DE")
ANSWER[0] = anki.lang.current_i18n.i18n_resources_raw(b"")
check("another language's are left as they are", len(set(told(ANSWER[0])["resources"])) == 2 and ask() is ANSWER[0])
anki.lang.set_lang("en_US")
ANSWER[0] = answer(["xx", "en-US"], ["a = ä “b”\n", "a = c\n"])
check("... letters and all", ask() is ANSWER[0])
for odd in (b"", b"no such thing", answer(["en"], None)):
    ANSWER[0] = odd
    check(f"an answer of another form ({odd[:12]!r}) goes on as it is", ask() is odd)
ANSWER[0] = None
check("... and none at all", ask() is None)

# --- off ----------------------------------------------------------------------------------------------------------------
ANSWER[0] = answer(["en", "en-US"], ["a = b\n"] * 2)
for name, values in (("the switch", {"window_process": False}), ("All Phone Changes", {"enabled": False})):
    setting(**values)
    p = page(Kind.DECK_STATS)
    sip.delete(p)
    settle()
    check(f"{name} off: as Kioku does it", related(p) is None and p._web.webview.closed == 0 and ask() is ANSWER[0])
setting()

# --- not iOS ------------------------------------------------------------------------------------------------------------
wk.WebView.__init__, wk.WebView.close, AnkiWebPage.__init__ = OWN_INIT, OWN_CLOSE, OWN_PAGE
gone, wk.WKWebViewConfiguration = wk.WKWebViewConfiguration, None
webshare.install()
check("without WebKit's classes nothing is wrapped", wk.WebView.__init__ is OWN_INIT and AnkiWebPage.__init__ is OWN_PAGE)
wk.WKWebViewConfiguration = gone

shutil.rmtree(DOCS, ignore_errors=True)
print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
