"""An editor's own save is known as its own (no setting).

Anki's new editor (Browse, Edit and Add with Settings' experimental editor on) saves 0.6 s after a letter, through
Anki's local server. The server tells every page that the note changed, and names the window it came from, so that this
window's own editor lets it be. It asks Qt for the active window, and on the phone there is none while a page has the
keyboard: the save counted as the main window's, the editor read its note again, and that puts the cursor at the end of
the field. Kioku keeps a list of its windows for this (webengine._window_order): the one in front is named here.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import later, patch


def _patch() -> None:
    from aqt import mediasrv

    from ..input import touch

    @patch.around(mediasrv, "active_window_or_main")
    def active_window_or_main(plain: Any) -> Any:
        return (touch._front_window() if on("enabled") else None) or plain()


def install() -> None:
    later.when_imported("aqt.mediasrv", "the cursor stays when an editor saves", _patch)
