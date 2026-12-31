"""The opening screen (`opening`, on; no row).

It is dark, or light and dark as the app is (`opening_dark`; Appearance › Light and Dark). iOS's own launch screen
before it is black in this app's builds: nothing the app does can change that one (tools/ipa/launchscreen.py).

Between that and the first deck list, Anki builds its windows one by one: the main window empty, the bars, the pages
loading. A window over the whole screen (openingscreen.py) covers that from the moment Qt is there, and fades out when
the first screen (deck list, a deck's page or a review) has drawn: its page and the top bar's each say so two frames
after they are done.

Anki's box for the sync at the start waits until it has gone: that asks nothing, and would stand over windows that
aren't drawn yet. The box belongs to the main window. Anki would give it to the active one, which is this, and it would
be deleted along with it while the sync goes on.
"""

from __future__ import annotations

import contextlib
import logging
import os
import sys
import time
from collections.abc import Iterator
from typing import Any

from ..config import DEFAULTS, KEY
from ..core import assets, guard, pages, patch, uikit
from ..core.start import after_backend
from . import appicon

logger = logging.getLogger(__name__)

FIRST = ("deckBrowser", "overview", "review")
WEBS = ("web", "toolbarWeb")  # the first screen's pages: built when these have said so
BARS = ("bottomWeb",)  # ... and what else is on the screen (the tab bar): drawn too before the screen goes
DRAWN = "requestAnimationFrame(() => requestAnimationFrame(() => pycmd('kc-drawn:%s')))"
LIGHT, DARK = 1, 2  # Anki's theme setting; 0: as iOS

_screen: Any = None  # while it is up
_waiting: Any = None  # Anki's ProgressManager, while its box waits
_unhurried = False  # a progress window that begins now comes after Anki's usual 0.6 s, also if it is asked for at once
_meta: dict[str, Any] = {}  # the profiles' settings; config.py reads them from the main window, which isn't there yet


def _kept(name: str) -> Any:
    """One of the kit's settings, as this start finds it."""
    own = _meta.get(KEY)
    return {**DEFAULTS, **(own if isinstance(own, dict) else {})}[name]


def _dark() -> bool:
    from aqt.qt import QGuiApplication, Qt

    if _kept("opening_dark"):
        return True
    theme = _meta.get("theme", 0)
    if theme in (LIGHT, DARK):
        return bool(theme == DARK)
    hints = QGuiApplication.styleHints()
    return hints is not None and hints.colorScheme() == Qt.ColorScheme.Dark


def _bundle_file(name: str) -> str:
    """A file at the top of the app's bundle (Payload/Kioku.app)."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(assets.KIT))), name)


def _picture() -> str:
    """The file of the icon that is on the Home Screen; "" for Kioku's own, which is drawn."""
    choice = appicon.current() if sys.platform == "ios" else str(_kept("app_icon"))
    name = appicon.picture(choice)
    return _bundle_file(name) if name else ""


def show() -> Any:
    """The window, made if it isn't there."""
    global _screen
    from .openingscreen import Screen

    if _screen is None:
        _screen = Screen(_dark(), _picture(), _pages_done, _gone, _ask_drawn)
        _screen.start()
        uikit.set_opening(_screen.dark)
    return _screen


def _pages_done() -> bool:
    """The main page and the top bar's have told Anki so (its domDone message)."""
    import aqt

    webs = [getattr(aqt.mw, name, None) for name in WEBS]
    return all(web is not None and getattr(web, "_domDone", True) for web in webs)


def _ask_drawn(turn: int) -> set[str]:
    """Those of them that will say when they have drawn. A page nobody sees doesn't draw: it isn't asked. A card isn't
    either: it comes in steps after its page (its text, formulas, the answer bar), so it has the longest wait."""
    import aqt

    if aqt.mw.state == "review":
        return {"card"}
    asked = set()
    for name in WEBS + BARS:
        try:
            web = getattr(aqt.mw, name)
            if web.isVisible():
                asked.add(f"{name}-{turn}")
                web.eval(DRAWN % f"{name}-{turn}")
        except Exception:
            logger.info("opening screen: %s can't be asked", name, exc_info=True)
            asked.add(f"{name}-{turn}")  # (so the longest wait is waited)
    return asked


def _drawn(name: str, _context: Any) -> None:
    if _screen is not None:
        _screen.drawn(name)


def _state(new: str, _old: str) -> None:
    if _screen is not None and new in FIRST and not _screen.state_at:
        _screen.state_at = time.monotonic()


@guard.safe(None)
def _gone() -> None:
    global _screen, _waiting
    _screen, manager, _waiting = None, _waiting, None
    uikit.set_opening(None)
    if manager is not None and manager._levels and manager._win is not None and not manager._shown:
        manager._showWin()


def _patch_progress() -> None:
    from aqt.progress import ProgressManager

    @patch.around(ProgressManager, "start")
    def start(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        if _screen is not None and len(args) < 4 and kwargs.get("parent") in (None, _screen):
            kwargs["parent"] = self.mw
        if _unhurried and len(args) < 5:
            kwargs["immediate"] = False
        return plain(self, *args, **kwargs)

    @patch.around(ProgressManager, "_showWin")
    def show_window(plain: Any, self: Any) -> None:
        global _waiting
        if _screen is None:
            plain(self)
        else:
            _waiting = self


@contextlib.contextmanager
def unhurried() -> Iterator[None]:
    """A progress window that begins in here isn't worth showing for less than 0.6 s: once shown, Anki keeps it up for
    half a second. (RWKV's state, loaded after the start's sync: the opening screen no longer covers all of it.)"""
    global _unhurried
    _unhurried = True
    try:
        yield
    finally:
        _unhurried = False


def install() -> None:
    import aqt
    from aqt import gui_hooks
    from aqt.profiles import ProfileManager

    @patch.around(ProfileManager, "setupMeta")
    def setup_meta(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        global _meta
        found = plain(self, *args, **kwargs)
        _meta = getattr(self, "meta", None) or {}
        return found

    @patch.around(aqt.AnkiApp, "__init__")
    def app_made(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        plain(self, *args, **kwargs)
        try:
            if (
                _kept("enabled")
                and _kept("opening")
                and (sys.platform == "ios" or os.environ.get("KIOKU_OPENING_TEST"))
            ):
                show()
        except Exception:
            logger.exception("opening screen")

    gui_hooks.state_did_change.append(_state)
    pages.listen("kc-drawn", _drawn)
    after_backend("the sync's box after the opening screen", _patch_progress)
