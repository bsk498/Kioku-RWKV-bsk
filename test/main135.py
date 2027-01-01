"""Anki's real main window (aqt.main.AnkiQt) with the kit in it, offscreen: its own start, profile, collection, background
work and backups, on the stock engine. For what goes through all of that, as a restored backup does (t135_backups.py).

    import main135
    mw = main135.start()          # at the deck list, profile "User 1", the kit's defaults
    main135.wait(3, lambda: ...)  # Anki's timers and its background work go on

The three pages are widgets that keep the HTML and the scripts they are given (`mw.web.html`, `mw.web.evals`). RWKV isn't
there: the fork's own calls to its engine are answered with nothing.
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
import time
import types
from argparse import Namespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages45  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

import anki._backend_generated  # noqa: E402
import aqt.donation_campaign  # noqa: E402
import aqt.main  # noqa: E402
import aqt.toolbar  # noqa: E402
import aqt.webview  # noqa: E402
from anki._backend import RustBackend  # noqa: E402
from aqt.profiles import ProfileManager  # noqa: E402
from aqt.qt import QWidget  # noqa: E402

from kioku import custom  # noqa: E402

sys.modules["kioku.background"] = types.ModuleType("kioku.background")
sys.modules["kioku"].background = sys.modules["kioku.background"]
sys.modules["kioku.background"].refresh = lambda _mw: None

app = ui39.app
app.safeMode = False
AnkiWebView = aqt.webview.AnkiWebView


# --- the engine: the fork numbers its calls in its own way, so the stock one is asked by their names -------------------
def _numbers(path: str) -> dict[str, tuple[int, int]]:
    out, name = {}, None
    for line in open(path, encoding="utf-8"):
        m = re.match(r"\s+def (\w+)_raw\(", line)
        name = m[1] if m else name
        m = re.search(r"_run_command\((\d+), (\d+)", line)
        if m and name:
            out[name] = (int(m[1]), int(m[2]))
    return out


_FORK = {numbers: name for name, numbers in _numbers(anki._backend_generated.__file__).items()}
_STOCK = _numbers(os.path.join(paths.REAL, "wheel", "anki", "_backend_generated.py"))
_run_command = RustBackend._run_command


def _by_name(self, service, method, data):
    to = _STOCK.get(_FORK.get((service, method)))
    return _run_command(self, *to, data) if to else b""


KNOWN = {n for c in (AnkiWebView, aqt.toolbar.TopWebView, aqt.toolbar.BottomWebView) for n in dir(c)} | {"setBackgroundColor"}


# --- the window ----------------------------------------------------------------------------------------------------------
class Web(QWidget):
    """One of the main window's three pages."""

    title = "main webview"
    _kc_drawn = _kc_closed_bar = True

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.html, self.evals = "", []

    bundledCSS, bundledScript = pages45.Capture.bundledCSS, pages45.Capture.bundledScript  # noqa: N815
    standard_css = pages45.Capture.standard_css

    def stdHtml(self, *args, **kwargs) -> None:  # noqa: N802
        AnkiWebView.stdHtml(self, *args, **kwargs)

    def setHtml(self, html, context=None) -> None:  # noqa: N802
        self.html = html

    def eval(self, js) -> None:
        self.evals.append(js)

    def evalWithCallback(self, js, cb) -> None:  # noqa: N802
        self.evals.append(js)

    def page(self):
        return self

    def __getattr__(self, name):
        if name.startswith("__") or name not in KNOWN:
            raise AttributeError(name)
        return lambda *a, **k: None


class Main(aqt.main.AnkiQt):
    """Anki's, without what a test hasn't: web views, a server, sound, add-ons, signals."""

    def setupMainWindow(self) -> None:  # noqa: N802
        from aqt.rwkv_status import RwkvStatusMonitor

        self.form = aqt.forms.main.Ui_MainWindow()
        self.form.setupUi(self)
        self.toolbarWeb, self.web, self.bottomWeb = Web(self), Web(self), Web(self)
        self.rwkv_status = RwkvStatusMonitor(self)
        self.rwkv_dashboard = types.SimpleNamespace(close=lambda: None, offer_setup=lambda: None)  # (offer_setup: build 128 on)
        self.toolbar = types.SimpleNamespace(
            **{k: lambda *_a, **_k: None for k in ("draw", "redraw", "set_sync_active", "set_sync_status", "update_sync_status")}
        )

    def setupMediaServer(self) -> None:  # noqa: N802
        self.mediaServer = types.SimpleNamespace(getPort=lambda: 1, shutdown=lambda: None)

    def setupErrorHandler(self) -> None:  # noqa: N802
        self.errorHandler = types.SimpleNamespace(unload=lambda: None)

    def setupAddons(self, _args) -> None:  # noqa: N802
        nothing = lambda *_a, **_k: None  # noqa: E731
        self.addonManager = types.SimpleNamespace(allAddons=lambda: [], getConfig=nothing, addonMeta=lambda _d: {}, addonFromModule=lambda n: n)

    def setup_crashlog(self) -> None:
        pass

    setupAppMsg = setupSignals = setupStyle = setup_sound = cleanup_sound = setup_crashlog  # noqa: N815


def wait(seconds: float, until=lambda: False) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if until():
            return True
        app.processEvents()
        time.sleep(0.002)
    return bool(until())


def idle(mw) -> bool:
    return mw.col is not None and mw.state != "startup" and not mw._background_op_count and not mw.progress.busy()


def stand_in(kind) -> None:
    """Web views made from now on are of this class."""
    import aqt.preferences  # noqa: F401

    for name, there in list(sys.modules.items()):
        if name.startswith(("aqt", "_aqt")) and getattr(there, "AnkiWebView", None) is not None:
            there.AnkiWebView = kind


def start(settings: dict | None = None) -> Main:
    RustBackend._run_command = _by_name
    folder = tempfile.mkdtemp(prefix="main135-")
    pm = ProfileManager(ProfileManager.get_created_base_folder(folder))
    pm.setupMeta()
    pm.create("User 1")
    pm.meta.update(firstRun=False, check_for_addon_updates=False, check_for_updates=False)
    pm.meta[custom.config.KEY] = {"bar_style": "capsule", "pad_turned": False, "resume_deck": "off", **(settings or {})}
    aqt.donation_campaign.check_campaign = lambda *_a, **_k: None  # (the fork's: it asks the internet)
    ui39.windows.install(app)
    custom.apply()
    custom.core.start._backend_up()
    stand_in(ui39.WebStub)  # (after the kit has put itself around Anki's: for the windows opened later)
    mw = Main(app, pm, RustBackend(), Namespace(profile=None), [])
    if not wait(20, lambda: idle(mw)):
        raise RuntimeError("Anki didn't start")
    return mw
