"""Kioku's gamepad windows (Preferences › Advanced › Gamepad › Controls…, one action's buttons, the button picker) in
the iOS look of the rest of Settings.

Only how they look changes, each once as it is made (gamepadwindows.py); kioku.gamepad does all the work. Scroll up
and Scroll down, and the kit's own Zoom in and Zoom out (input/padzoom.py), come right after the answers under
Studying, not among the last."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from aqt.qt import QApplication

from ..config import on
from ..core import patch
from ..core.start import after_backend, run

logger = logging.getLogger(__name__)

STYLED = "kcGamepadLook"  # on a window that fills the screen


def _styled(cls: Any, look: str) -> None:
    """cls's windows get the look of this name in gamepadwindows.py, loaded as the first one opens."""

    @patch.around(cls, "__init__")
    def init(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        plain(self, *args, **kwargs)
        if on("ankimobile"):
            try:
                getattr(importlib.import_module(f"{__package__}.gamepadwindows"), look)(self)
            except Exception:
                logger.exception("the look of %s", cls.__name__)


def _scroll_first(gamepad: Any) -> None:
    from ..input import padzoom

    @patch.around(gamepad.ControlsDialog, "actions_in")
    def actions_in(plain: Any, self: Any, context: str) -> list[str]:
        ids = plain(self, context)
        if not on("enabled"):  # (switched off since the start: they do nothing)
            return [i for i in ids if i not in padzoom.LABELS]
        if context != gamepad.REVIEW or "easy" not in ids:
            return ids
        scroll = [i for i in (*padzoom.SCROLLING, *padzoom.LABELS) if i in ids]
        ids = [i for i in ids if i not in scroll]
        at = ids.index("easy") + 1
        return ids[:at] + scroll + ids[at:]


def _restyle() -> None:
    """The theme changed. (The picker, an alert, follows it as every alert does.)"""
    for w in QApplication.topLevelWidgets():
        if w.property(STYLED) and w.isVisible():
            from . import gamepadwindows

            gamepadwindows.restyle(w)


def _install() -> None:
    from aqt import gui_hooks

    try:
        from kioku import gamepad
    except ImportError:
        return  # (not in this Kioku)
    for name, look in (("ControlsDialog", "controls"), ("BindingsDialog", "bindings"), ("ButtonPicker", "picker")):
        run(f"gamepad windows ({look})", lambda name=name, look=look: _styled(getattr(gamepad, name), look))
    run("gamepad windows (Scroll up and down)", lambda: _scroll_first(gamepad))
    gui_hooks.theme_did_change.append(_restyle)


def install() -> None:
    after_backend("gamepad windows", _install)
