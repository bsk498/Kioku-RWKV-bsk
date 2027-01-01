"""Starting the kit: what runs before Anki is imported, the features in their order, and what waits for Anki's backend.

Kioku calls the kit twice (custom/__init__.py). `before_anki` is its very first step: what must be settled before
anything of Anki or protobuf is imported. `apply` comes right after Kioku's own patches, before Anki's main window
exists: every feature is a module with an `install()` that adds hooks or patches one place. Whether it does anything is
asked when it runs (`config.on`), so a switch in Settings needs no restart. A feature that can't find what it patches
(an update moved it) is left out and named in Diagnostics (compat.py); the others install all the same.
"""

from __future__ import annotations

import importlib
import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

PACKAGE = __package__.rpartition(".")[0]  # kioku.custom

# In the order they install: later ones wrap what earlier ones have put there. A comment says where the place matters.
FEATURES = (
    "core.guard",
    "core.lookups",  # (these two before anything of the kit's or Kioku's makes a web view)
    "core.loads",
    "core.onefile",
    "core.madeonce",
    "ui.textsize",  # (first: its AnkiApp and setupMeta wrappers the innermost of the kit's)
    "system.opening",
    "core.pagescale",
    "usage.profiling",
    "system.speed",
    "system.eventfilter",
    "system.pagescripts",
    "system.barmeasure",
    "system.builtin",
    "review.onescript",
    "core.fastpb",
    "input.touch",
    "input.statustap",
    "input.padzoom",  # (before padturn: its directions are as the controller is held)
    "input.padturn",  # (before padinput, which is told the controller's own names)
    "input.padinput",
    "input.padstick",  # (after all three: what it makes of the right stick goes past them)
    "input.padbindings",
    "settings.undo",
    "input.padundo",
    "windows.gamepadlook",
    "system.battery",
    "system.backups",
    "system.nofullscreen",
    "system.logfile",
    "system.webserver",
    "system.recover",
    "system.webshare",
    "system.pagetexts",
    "usage.pace",
    "review.quickgrade",
    "review.quickflip",
    "review.between",
    "system.dbreads",
    "rwkv.rwkvcores",
    "rwkv.rwkvstate",
    "review.limitlabel",
    "bars.barpages",
    "bars.strip",
    "system.quietaudio",
    "review.ahead",
    "review.bottombar",
    "review.firstcard",
    "review.cardscript",
    "review.cardpage",
    "review.roomy",
    "review.topcounts",
    "bars.deckbar",
    "bars.topbar",
    "bars.tabbar",
    "bars.padsign",  # (before batteryicon: it stands between RWKV and the time)
    "bars.batteryicon",
    "bars.onebar",
    "bars.quicktheme",
    "ui.toast",
    "windows.alerts",
    "ui.nativeprompt",
    "system.gcquiet",
    "decks.deckcounts",
    "system.soundend",
    "review.cardedge",
    "decks.deckfacts",
    "decks.heataddon",
    "decks.inplace",  # (first of these: it is told what a page holds before the others add to it)
    "decks.listscreen",  # (after inplace)
    "decks.deckscreen",  # (after inplace)
    "decks.heatmap",  # (after inplace: it adds to what that has taken note of)
    "decks.covers",
    "decks.deckskin",
    "decks.tablename",
    "decks.keepplace",
    "decks.deckfind",
    "decks.pagelook",
    "decks.nextdeck",
    "decks.congrats",
    "decks.deckmenu",
    "bars.pagecolour",
    "bars.motion",
    "bars.pagemoves",
    "bars.covers",
    "bars.floating",
    "bars.bartap",
    "review.cardspace",
    "review.hintbuttons",
    "review.cardstyle",
    "ui.a11y",
    "bars.tone",
    "review.undotoast",
    "review.editlast",
    "review.together",  # (after all that wrap the bar's two drawing functions)
    "system.autosync",
    "system.startsync",
    "input.gestures",
    "input.haptics",
    "review.swipegrade",
    "review.cardhold",
    "review.cardzoom",
    "system.lastdeck",
    "system.openin",
    "decks.sidebar",
    "input.edgeback",
    "input.nopad",
    "usage.monitor",
    "usage.readout",
    "core.uikit",
    "core.tooltip",
    "bars.turning",
    "input.landscape",
    "input.scrolling",
    "settings.settings_ui",
    "settings.webprefs",
    "decks.pagetext",
    "rwkv.rwkvlog",
    "rwkv.rwkvnow",
    "rwkv.rwkvprefs",
    "rwkv.rwkvpop",
    "rwkv.rtbox",
    "ui.menus",
    "ui.navbar",
    "windows.addonsui",
    "windows.ankiwindows",
    "windows.ownnames",  # (after both that go around Kioku's fitting of a window)
    "windows.keyboardroom",
    "browse.browseside",
    "browse.nokeyboard",
    "browse.browsetree",  # (after browseside)
    "browse.browseopen",  # (after nokeyboard: both go around setupSearch)
    "browse.choosing",  # (after browseopen: it is there before the first search)
    "browse.donemessage",
    "browse.sidewidth",  # (after browsetree)
    "browse.cardontop",
    "browse.editorahead",
    "browse.quietsaves",
    "browse.saveowner",
    "browse.cursorkeys",
    "browse.editorfixed",
    "bars.todaypill",
    "browse.browseeditor",
    "browse.browsetyping",
    "system.appicon",
    "review.cardtext",
    "review.moremenu",
    "review.awake",
)

_waiting: list[tuple[str, Callable[[], Any]]] = []  # what runs once Anki's backend is up
_backend_ready = False
_off: str | None = None  # why the kit stays off this start ("": it doesn't); None: not asked yet


def _module(name: str) -> Any:
    return importlib.import_module(f"{PACKAGE}.{name}")


def _why_off(documents: str | None = None) -> str:
    """Why the kit stays off this start, or "". The start guard (safestart.py) is asked once: it counts the start."""
    global _off
    if _off is None:
        from . import safestart

        try:
            _off = safestart.begin(documents)
        except Exception:
            logger.exception("start guard")
            _off = ""
    return _off


def _caches() -> str:
    import kioku_platform

    return kioku_platform.cache_dir()


def before_anki(documents: str) -> None:
    """Before anything of Anki is imported: is the kit on, and how are Anki, RWKV's engine and protobuf loaded? One that
    fails doesn't keep the others from running."""
    for name, step in (
        ("core.onefile", lambda onefile: _why_off(documents) or onefile.begin()),  # (first: the others come out of it)
        ("core.madeonce", lambda madeonce: _why_off(documents) or madeonce.begin(_caches())),
        ("core.later", lambda later: _why_off(documents) or later.begin()),
        ("rwkv.rwkvcores", lambda rwkvcores: rwkvcores.choose(documents)),
        ("core.fastpb", lambda fastpb: fastpb.choose(documents)),
    ):
        try:
            step(_module(name))
        except Exception:
            logger.exception("%s, before Anki", name)


def run(feature: str, step: Callable[[], Any]) -> None:
    from . import compat

    try:
        step()
    except Exception as e:
        compat.failed(feature, e)
        logger.exception("%s not installed", feature)


def after_backend(feature: str, step: Callable[[], Any]) -> None:
    """Run step once Anki's backend is up; at once if it is.

    Anki's screen modules (aqt.deckbrowser, aqt.overview) ask for its translations as they are imported, and those don't
    exist yet when the kit installs. Runs right after aqt.setupLangAndBackend, before the main window and the first deck
    list."""
    if _backend_ready:
        run(feature, step)
    else:
        _waiting.append((feature, step))


def _backend_up() -> None:
    global _backend_ready
    if _backend_ready:
        return
    _backend_ready = True
    for feature, step in _waiting:
        run(feature, step)
    _waiting.clear()
    _guard_hooks()


def _guard_hooks() -> None:
    """An error in one of the kit's callbacks is logged, not raised (guard.py, which does it again once the main
    window's and a profile's own registrations are in)."""
    from . import guard

    try:
        guard.wrap_hooks()
    except Exception:
        logger.exception("guarding hooks")


def _hook_backend() -> None:
    import aqt

    from .patch import around

    if getattr(aqt, "mw", None) is not None:  # already running
        _backend_up()
        return
    try:

        @around(aqt, "setupLangAndBackend")
        def with_the_kit(plain: Any, *args: Any, **kwargs: Any) -> Any:
            backend = plain(*args, **kwargs)
            _backend_up()
            return backend

    except AttributeError:  # moved: late, but still before the first screen
        from aqt import gui_hooks

        gui_hooks.main_window_did_init.append(_backend_up)


def _stay_off() -> None:
    """Kioku as it is, for this start: only the question whether to turn the kit on again, and compiled protobuf's own
    count of starts (it was chosen before Kioku's patches)."""
    for name, options in (("core.safestart", {"off": True}), ("core.fastpb", {})):
        try:
            _module(name).install(**options)
        except Exception:
            logger.exception("%s", name)


def apply() -> None:
    from . import compat, safestart

    if _why_off():
        _stay_off()
        return
    _hook_backend()
    for name in FEATURES:
        run(name.rpartition(".")[2], lambda name=name: _module(name).install())
    run("start guard", lambda: safestart.install(off=False))
    after_backend("compatibility check", compat.check)
    _guard_hooks()
