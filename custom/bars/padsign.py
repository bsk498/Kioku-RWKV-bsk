"""A game controller's sign in the top bar, between RWKV and the time, while one is connected (`pad_sign`; Settings ›
Top Bar)."""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard, patch

# the two grips, with the D-pad and two buttons left out of it
SIGN = (
    '<svg viewBox="0 0 24 16" aria-hidden="true"><path fill="currentColor" fill-rule="evenodd" d="'
    "M7 .8h10c3 0 4.8 1.6 5.5 4.5l1.3 5.9c.5 2.4-.6 4-2.4 4-1.2 0-2.1-.6-3-1.6l-1.7-1.9H7.3l-1.7 1.9"
    "c-.9 1-1.8 1.6-3 1.6-1.8 0-2.9-1.6-2.4-4l1.3-5.9C2.2 2.4 4 .8 7 .8z"
    "M7.3 3.5v1.7H5.6v1.5h1.7v1.7h1.5V6.7h1.7V5.2H8.8V3.5z"
    "M17.7 3.5a1.15 1.15 0 1 0 0 2.3 1.15 1.15 0 0 0 0-2.3zM15.3 6.1a1.15 1.15 0 1 0 0 2.3 1.15 1.15 0 0 0 0-2.3z"
    '"/></svg>'
)


def _connected() -> bool:
    from kioku import gamepad

    pads = gamepad.instance()
    return pads is not None and bool(pads.settings.enabled and pads.controllers)


def html() -> str:
    hidden = "" if _connected() else " hidden"
    return f'<span id=kc-pad role=img aria-label="Controller connected"{hidden}>{SIGN}</span>'


def _right_tray(content: list[str], _toolbar: Any) -> None:
    if on("topbar") and on("pad_sign"):
        content.append(html())


@guard.safe(None)
def _update() -> None:
    import aqt

    if aqt.mw is not None:
        there = "true" if _connected() else "false"
        aqt.mw.toolbarWeb.eval(
            f"(function(){{var e=document.getElementById('kc-pad');if(e){{e.hidden=!{there};"
            "window.kcFitTop&&kcFitTop();}})();"
        )


def install() -> None:
    from aqt import gui_hooks

    from kioku import gamepad

    @patch.around(gamepad.Gamepads, "connected")
    def connected(plain: Any, self: Any, ident: str, name: str, is_on: bool) -> None:
        plain(self, ident, name, is_on)
        _update()

    @patch.around(gamepad, "settings_changed")
    def settings_changed(plain: Any) -> None:
        plain()
        pads = gamepad.instance()
        if pads is not None and not pads.settings.enabled:
            # (off, Kioku doesn't hear of one that goes; on again, it is told of each that is there)
            pads.controllers.clear()
        _update()

    gui_hooks.top_toolbar_will_set_right_tray_content.append(_right_tray)
