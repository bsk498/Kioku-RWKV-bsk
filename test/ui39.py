"""A phone-sized stand-in for the app's windows, to look at the settings
screens as the phone draws them: the fork's real aqt (Preferences, the
Add-ons dialog, the add-on config editor) on a real profile and collection,
Kioku's real window manager (title bars, cards, its gamepad dialogs) and the
kit installed as on the phone. Offscreen; the screen is an iPhone 15 at
Kioku's interface size (85 %: 462 x 1002 Qt pixels, safe area 69 at the top
and 40 at the bottom).

    import ui39
    env = ui39.Env(night=False, settings={...})
    prefs = env.preferences()
    env.shot(prefs, "prefs-root")

Also `lines(image, rect)`: thin lines that stand out from both neighbours.
"""
from __future__ import annotations

import importlib.util
import io
import logging
import os
import sys
import tempfile
import types

import json as _json

# UI39_SCREEN=965x1388 UI39_SAFE=28,24: an iPad Air 11" at 85 % (default: the iPhone 15)
_W, _H = (int(v) for v in os.environ.get("UI39_SCREEN", "462x1002").split("x"))
_TOP, _BOTTOM = (int(v) for v in os.environ.get("UI39_SAFE", "69,40").split(","))
# UI39_DPR=3: drawn with as many pixels as the phone's (slower; for pictures, corners and paint times)
_DPR = int(os.environ.get("UI39_DPR", "1"))
if _DPR > 1:
    os.environ["QT_SCALE_FACTOR"] = str(_DPR)
_SCREEN = os.path.join(tempfile.gettempdir(), f"ui39-screen-{_W}x{_H}@{_DPR}.json")
with open(_SCREEN, "w") as _f:  # the offscreen screen as large as the phone's (Qt pixels)
    _json.dump({"screens": [{"name": "iPhone", "x": 0, "y": 0, "width": _W * _DPR, "height": _H * _DPR,
                             "logicalDpi": 96, "logicalBaseDpi": 96, "dpr": 1}]}, _f)
os.environ["QT_QPA_PLATFORM"] = f"offscreen:configfile={_SCREEN}"

import paths

paths.fakes(real_aqt=True)
LOG = io.StringIO()
logging.basicConfig(level=logging.INFO, stream=LOG, format="%(levelname)s %(name)s: %(message)s")

import anki._fluent
import anki.lang


def _stock_strings() -> None:
    """The test engine is stock Anki 26.11 (make_real.sh); the fork's
    generated string methods number some messages differently (it adds its
    own), so labels came out wrong ("Third-party services" read "Timebox
    time limit"). Use the stock wheel's methods wherever it has the name."""
    path = os.path.join(paths.REAL, "wheel", "anki", "_fluent.py")
    if not os.path.exists(path):
        return
    spec = importlib.util.spec_from_file_location("_stock_fluent", path)
    stock = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stock)
    for name, fn in vars(stock.GeneratedTranslations).items():
        if callable(fn) and not name.startswith("_"):
            setattr(anki._fluent.GeneratedTranslations, name, fn)


_stock_strings()
anki.lang.set_lang("en_US")
import aqt
from aqt.qt import (
    QApplication, QColor, QImage, QMainWindow, QMargins, QRect, Qt, QTimer, QWidget,
)

APP_DIR = os.path.join(paths.APP, "app")
W, H = _W, _H
SAFE = QMargins(0, _TOP, 0, _BOTTOM)
app = QApplication.instance() or QApplication(["ui39"])


def _load_kioku(name: str):
    """One of Kioku's real modules (plain PyQt) in place of the stand-in."""
    full = f"kioku.{name}"
    if full in sys.modules and getattr(sys.modules[full], "_ui39", False):
        return sys.modules[full]
    spec = importlib.util.spec_from_file_location(full, os.path.join(APP_DIR, "kioku", f"{name}.py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[full] = module
    spec.loader.exec_module(module)
    module._ui39 = True
    import kioku

    setattr(kioku, name, module)
    return module


windows = _load_kioku("windows")
windows._screen_available = lambda: QRect(0, 0, W, H)
windows._safe_area = lambda w: QMargins(SAFE)
gamepad = _load_kioku("gamepad")


_DOCS = tempfile.mkdtemp(prefix="ui39-docs-")  # each run its own Documents (the start guard keeps a file there)


class _Platform(types.ModuleType):
    """kioku_platform (iOS code) as far as the Advanced tab asks."""

    def __getattr__(self, name):
        if name.startswith("__") or name.isupper():
            raise AttributeError(name)
        if name.endswith("_dir"):
            return lambda *a, **k: _DOCS
        return lambda *a, **k: None


sys.modules.setdefault("kioku_platform", _Platform("kioku_platform"))
advanced = None
try:  # Kioku's Advanced tab in Preferences (installed before the kit, as on the phone)
    _load_kioku("ankidroid")
    _load_kioku("syncserver")
    advanced = _load_kioku("advanced")
    advanced.install()
except Exception as e:  # noqa: BLE001
    print("Kioku's Advanced tab not loaded here:", e)

from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402

USUAL = {  # settings a phone had (2026-12-09 to -11), the kit's defaults otherwise
    "slate": True, "top_height": 36, "battery_size": 125, "pos_timer": "right",
    "show_labels": False, "strip_height": 30, "bottom_padding": 4, "bottom_padding_portrait": 24,
    "tap_left": "none", "swipe_left": "overview", "tools_overlay": "left", "feedback_ticks": False,
    "backup_hours": 4, "app_icon": "anki", "profiling": True, "card_zoom": 90, "keep_awake": True,
    "one_list": False,  # (the tests up to -93 know Anki's pages and Phone apart; t94 has the one list)
    "browse_behind": False,  # (this stand-in's taskman runs nothing in the background, so Browse stayed empty; t123_browse has it on)
}


class WebStub(QWidget):
    """Anki's web view, not drawn here (no Chromium in the test)."""

    def __init__(self, *args, **kwargs) -> None:
        parent = kwargs.get("parent")
        super().__init__(parent if isinstance(parent, QWidget) else None)

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: None


def stub_web_views() -> None:
    import aqt.webview

    aqt.webview.AnkiWebView = WebStub
    for mod in list(sys.modules.values()):
        if getattr(mod, "AnkiWebView", None) is not None and getattr(mod, "__name__", "").startswith(("_aqt.forms", "aqt.forms")):
            mod.AnkiWebView = WebStub


class FakeMW(QMainWindow):
    """What Preferences and the kit ask of Anki's main window."""

    def __init__(self, pm, col) -> None:
        super().__init__()
        self.pm, self.col = pm, col
        self.app = app
        self.safeMode = False
        self.state = "deckBrowser"
        self.addonManager = None
        self.progress = types.SimpleNamespace(
            single_shot=lambda ms, fn, *a: QTimer.singleShot(ms, fn),
            timer=lambda ms, fn, repeat, *a, **k: QTimer.singleShot(ms, fn))
        from aqt.qt import QAction

        self.form = types.SimpleNamespace(actionAdd_ons=QAction(self))
        self._increase_background_ops = self._decrease_background_ops = lambda *a, **k: None
        self.taskman = types.SimpleNamespace(run_in_background=lambda *a, **k: None,
                                             run_on_main=lambda fn: fn(), with_progress=lambda *a, **k: None)
        for name in ("apply_collection_options", "onCheckDB", "on_check_media_db", "onEmptyCards", "onAddons", "onPrefs"):
            setattr(self, name, lambda *a, **k: None)

    def set_theme(self, theme) -> None:
        pass

    def garbage_collect_on_dialog_finish(self, dialog) -> None:
        pass

    def garbage_collect_now(self) -> None:
        pass


def native(widget):
    """As Kioku makes a web view: with a native window of its own (iOS's view)."""
    widget.setAttribute(Qt.WidgetAttribute.WA_NativeWindow, True)
    widget.setAttribute(Qt.WidgetAttribute.WA_DontCreateNativeAncestors, True)


def native_frame(widget):
    """Where iOS has this widget's view. That of one closed to no height is hidden, and as large as it last was (-110)."""
    window = widget.windowHandle()
    return tuple(map(float, (widget if window is None else window).geometry().getRect()))


class Env:
    def __init__(self, night: bool = False, settings: dict | None = None, kit: bool = True) -> None:
        from aqt.profiles import ProfileManager
        from anki.collection import Collection

        self.tmp = tempfile.mkdtemp()
        base = ProfileManager.get_created_base_folder(self.tmp)
        pm = ProfileManager(base)
        pm.setupMeta()
        pm.create("User 1")
        pm.load("User 1")
        col = Collection(os.path.join(self.tmp, "collection.anki2"))
        self.mw = FakeMW(pm, col)
        aqt.mw = self.mw
        values = {"enabled": kit, "ankimobile": kit, **USUAL, **(settings or {})}
        pm.meta[custom.config.KEY] = values
        self.night = night
        if not getattr(windows, "_ui39_installed", False):
            windows.install(app)
            windows._ui39_installed = True
        if kit and not getattr(custom, "_ui39_applied", False):
            custom.apply()
            custom.core.start._backend_up()
            custom._ui39_applied = True
        self.theme(night)
        if kit:
            from kioku.custom.input import scrolling

            try:
                scrolling.set_defaults()
            except Exception:
                pass
        app.processEvents()

    def theme(self, night: bool) -> None:
        from aqt.theme import Theme, WidgetStyle, theme_manager

        pm = self.mw.pm
        pm.set_theme(Theme.DARK if night else Theme.LIGHT)
        pm.set_widget_style(WidgetStyle.ANKI)
        theme_manager.night_mode = night
        theme_manager._apply_palette(app)
        theme_manager._apply_style(app)
        self.night = night

    def preferences(self):
        from aqt.preferences import Preferences

        def no_web(prefs) -> None:  # the Labs tab's Svelte page: not drawn here
            from aqt.qt import QLabel

            holder = QLabel("(web page)")
            prefs.form.labsTab.layout().addWidget(holder)
            prefs.web = types.SimpleNamespace(cleanup=lambda: None, eval=lambda *a: None)

        Preferences._setup_webview = no_web

        prefs = Preferences(self.mw)
        self.settle()
        return prefs

    def settle(self, rounds: int = 6) -> None:
        for _ in range(rounds):
            app.processEvents()
            QTimer.singleShot(0, lambda: None)
            app.processEvents()
        # a page sliding in (-47's iOS push) takes taps until it's done: let it finish
        try:
            from kioku.custom.ui import slides

            running = slides.Slide._running
            if running is not None:
                running.finish()
                app.processEvents()
        except Exception:
            pass

    def shot(self, window: QWidget, name: str, out: str | None) -> QImage:
        """The window as the phone shows it: its own rectangle, with the
        status bar band and home indicator area above and below."""
        self.settle()
        screen = QImage(W, H, QImage.Format.Format_ARGB32)
        from aqt.qt import QPainter

        bg = QColor("#000000" if self.night else "#f2f2f7")
        screen.fill(bg)
        p = QPainter(screen)
        p.drawImage(window.geometry().topLeft(), window.grab().toImage())
        p.end()
        if out:
            os.makedirs(out, exist_ok=True)
            screen.save(os.path.join(out, f"{name}.png"))
        return screen


def lines(image: QImage, rect: QRect | None = None, min_len: int = 24, contrast: int = 18) -> list[tuple]:
    """Horizontal and vertical runs of 1-2 px that differ from the pixels on
    both sides by more than `contrast` (sum of channel differences): hairlines,
    borders, frames. Returns (kind, x, y, length)."""
    r = rect or image.rect()
    found = []

    def px(x, y):
        c = image.pixel(x, y)
        return (c >> 16) & 255, (c >> 8) & 255, c & 255

    def diff(a, b):
        return sum(abs(i - j) for i, j in zip(a, b))

    for y in range(r.top() + 2, r.bottom() - 2):
        run = 0
        for x in range(r.left(), r.right() + 1):
            c = px(x, y)
            above, below = px(x, y - 2), px(x, y + 2)
            if diff(c, above) > contrast and diff(c, below) > contrast and diff(above, below) <= contrast:
                run += 1
            else:
                if run >= min_len:
                    found.append(("h", x - run, y, run))
                run = 0
        if run >= min_len:
            found.append(("h", r.right() + 1 - run, y, run))
    for x in range(r.left() + 2, r.right() - 2):
        run = 0
        for y in range(r.top(), r.bottom() + 1):
            c = px(x, y)
            left, right = px(x - 2, y), px(x + 2, y)
            if diff(c, left) > contrast and diff(c, right) > contrast and diff(left, right) <= contrast:
                run += 1
            else:
                if run >= min_len:
                    found.append(("v", x, y - run, run))
                run = 0
        if run >= min_len:
            found.append(("v", x, r.bottom() + 1 - run, run))
    return found
