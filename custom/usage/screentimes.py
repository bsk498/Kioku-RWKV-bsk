"""How long a change of screen takes while Profiling is on: from the tap that asked for it to the first frame of the
deck list, a deck's page or the first card."""

from __future__ import annotations

import time
from typing import Any

from ..config import on
from ..core import pages
from . import profilelog

SCREENS = {"deckBrowser": "deck list on screen", "overview": "deck's page on screen", "review": "first card on screen"}
DRAWN = "kcshown"  # what a page says once it is drawn (a card says qaPresented by itself)
DRAWN_JS = f"requestAnimationFrame(function(){{requestAnimationFrame(function(){{pycmd('{DRAWN}');}});}});"
TAP_S = 1.5  # a message from a page this long before a screen changes was the tap

taken: dict[str, list[float]] = {}  # ms, since Kioku started
_tap = 0.0
_awaited: tuple[str, float] | None = None  # (the screen asked for, since when)


def _asked(new: str, old: str) -> None:
    global _awaited
    now = time.monotonic()
    wanted = new in SCREENS and new != old and on("profiling")
    _awaited = (new, _tap if now - _tap < TAP_S else now) if wanted else None


def _dress(web_content: Any, _context: Any) -> None:
    if on("profiling"):
        web_content.body += f"<script>{DRAWN_JS}</script>"


def _message(handled: tuple[bool, Any], message: str, _context: Any) -> tuple[bool, Any]:
    """On Anki's own hook, not pages.listen: any message can be the tap."""
    global _tap, _awaited
    now, drawn = time.monotonic(), message == DRAWN
    if _awaited is not None and (message.startswith("qaPresented:") if _awaited[0] == "review" else drawn):
        name, ms = SCREENS[_awaited[0]], (now - _awaited[1]) * 1000
        _awaited = None
        taken.setdefault(name, []).append(ms)
        profilelog.write(f"{name} after {ms:.0f} ms")
    elif not drawn and not message.startswith(("qa", "kc")):
        _tap = now
    return (True, None) if drawn else handled


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.state_will_change.append(_asked)
    gui_hooks.webview_did_receive_js_message.append(_message)
    pages.dress(_dress, "DeckBrowser", "Overview")
