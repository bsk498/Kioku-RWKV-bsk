"""Anki's links in its toolbar (Decks, Add, Browse, Stats, Sync, and any an add-on adds), and what Sync's shows.

The tab bar (tabbar.py) has the same links: they are read from the toolbar's HTML as Anki makes it (`read_links`), and
Sync's state, its colour (something waits to be synced) and its spinner, from what Anki tells the toolbar's page.

Anki tells that page the colour and the spinner every time it looks, changed or not: twice at the end of each sync, at
every return to the deck list, after every answer. Here the page is told only what it doesn't have, and looks asked
for together (the reset after a sync, then the bar's own drawing) are one, made after the last of them.
"""

from __future__ import annotations

import html
import json
import logging
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.state import anki_text
from .timers import later

logger = logging.getLogger(__name__)

_LINK = re.compile(r"<a\b([^>]*)>(.*?)</a>", re.S | re.I)
_CMD = re.compile(r"pycmd\(\s*(?:&#39;|&quot;|['\"])(.+?)(?:&#39;|&quot;|['\"])")
_LABEL = re.compile(r"aria-label\s*=\s*(\"[^\"]*\"|'[^']*')")
_NOT_LINKS = {"rwkv", "kcmenu"}  # (RWKV stays in the top bar, ☰ is the kit's own)


@dataclass
class _Links:
    found: list[tuple[str, str]] = field(default_factory=list)
    waits: int = 0  # to sync: 0 nothing, 1 changes, 2 everything (Anki's numbers)
    spins: bool = False
    # what the top bar's page was last told; None: it is a new one, or not known
    page_waits: Any = None
    page_spins: bool | None = None
    watched: bool = False  # a new page is heard of
    looking: bool = False


_s = _Links()
when_changed: list[Callable[[], None]] = []  # Sync's colour or its spinner


def read_links(markup: str) -> list[tuple[str, str]]:
    """(command, name) of each link in the toolbar's HTML."""
    out = []
    for attrs, inner in _LINK.findall(markup or ""):
        cmd = _CMD.search(attrs)
        if cmd is None or cmd.group(1) in _NOT_LINKS:
            continue
        label = _LABEL.search(attrs)
        text = html.unescape(label.group(1)[1:-1]) if label else ""
        text = text.strip() or html.unescape(re.sub(r"<[^>]+>", "", inner)).strip() or cmd.group(1)
        out.append((html.unescape(cmd.group(1)), text))
    return out


def links() -> list[tuple[str, str]]:
    return _s.found or [
        ("decks", anki_text("actions_decks", "Decks")),
        ("add", anki_text("actions_add", "Add")),
        ("browse", anki_text("qt_misc_browse", "Browse")),
        ("stats", anki_text("qt_misc_stats", "Stats")),
        ("sync", anki_text("qt_misc_sync", "Sync")),
    ]


def _changed() -> None:
    for tell in when_changed:
        tell()


def _once() -> bool:
    """The page is told only what it doesn't have."""
    return _s.watched and on("enabled")


@guard.safe(None)
def _page_loaded(*_args: Any) -> None:
    """The top bar's page is a new one (drawn again, or loaded again by Kioku): Anki's knows neither Sync's colour nor
    its spinner until something changes them, so it is told both."""
    import aqt

    _s.page_waits = _s.page_spins = None
    if not on("enabled"):
        return
    toolbar = aqt.mw.toolbar
    if _s.waits:
        toolbar.set_sync_status(SimpleNamespace(required=_s.waits))
    if _s.spins:
        toolbar.set_sync_active(True)


@guard.safe(None)
def _watch_page() -> None:
    import aqt

    loaded = getattr(getattr(aqt.mw, "toolbarWeb", None), "loadFinished", None)
    if hasattr(loaded, "connect"):  # (without it: told each time, as Anki does)
        loaded.connect(_page_loaded)
        _s.watched = True


def _wrap_toolbar() -> None:
    from aqt.toolbar import Toolbar

    @patch.around(Toolbar, "_centerLinks")
    def centre(plain: Any, self: Any) -> str:
        markup = plain(self)
        try:
            _s.found = read_links(markup)
        except Exception:
            logger.exception("the top bar's links")
        return markup

    @patch.around(Toolbar, "set_sync_status")
    def set_sync_status(plain: Any, self: Any, status: Any) -> None:
        required = getattr(status, "required", None)
        if required is None or required != _s.page_waits or not _once():
            plain(self, status)
            _s.page_waits = required
        if required is not None and int(required) != _s.waits:
            _s.waits = int(required)
            _changed()

    @patch.around(Toolbar, "set_sync_active")
    def set_sync_active(plain: Any, self: Any, active: bool) -> None:
        active = bool(active)
        if active != _s.page_spins or not _once():
            if on("enabled"):
                self.web.eval(
                    f"window.kcSyncTurns && kcSyncTurns({json.dumps(active)});"
                )  # (synclink.js: before it turns)
            plain(self, active)
            _s.page_spins = active
        if active != _s.spins:
            _s.spins = active
            _changed()

    @patch.around(Toolbar, "update_sync_status")
    def update_sync_status(plain: Any, self: Any) -> None:
        if not on("enabled"):
            plain(self)
            return
        if _s.looking:
            return
        _s.looking = True

        @guard.safe(None)
        def look() -> None:
            _s.looking = False
            if getattr(self.mw, "col", None) is not None:
                plain(self)

        later(0, look)


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    gui_hooks.main_window_did_init.append(_watch_page)
    after_backend("the top bar's links", _wrap_toolbar)
