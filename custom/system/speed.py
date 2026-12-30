"""Less overhead per event, card and script, without changing what anything does.

There is no row for it: the switch (`speed`, on) goes with All Phone Changes, for comparing with Kioku's own ways.
Modules of their own that are switched with it: eventfilter.py (one filter for the app's events), pagescripts.py
(scripts, and nothing drawn under the pages), barmeasure.py (the review bar measured once a page), gcquiet.py (what
stays for good set aside), core/lookups.py and core/loads.py (what is between Kioku and iOS). And here:

- Python's switch interval is 1 ms, not 5. Every Qt event to a widget made in Python needs Python's lock. While another
  thread computes (RWKV preparing its re-scoring after an answer, an add-on) the main thread waits for it up to that
  long each time. It costs nothing when nothing else runs Python.
- Qt's effects (menus, lists and tooltips sliding or fading in, on by iOS's Qt theme) are off: drawn in software, each
  is several full repaints of the popup per opening.
- Add-ons keep their bytecode. If Kioku's launcher starts Python with writing it off, as the app's own folder can't be
  written, every add-on is compiled from its source at every start. They live in Documents, which can: it is switched on
  before they load.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import guard, lookups
from ..core.patch import around
from ..core.start import after_backend
from . import eventfilter, gcquiet

logger = logging.getLogger(__name__)

FAST_SWITCH = 0.001
DEFAULT_SWITCH = 0.005


def enabled() -> bool:
    return on("speed")  # the master switch included


def _switch_interval() -> None:
    sys.setswitchinterval(FAST_SWITCH if enabled() else DEFAULT_SWITCH)


# --- Qt's effects ---------------------------------------------------------------------------------------------------

_effects_before: bool | None = None  # Qt's own


def _ui_effects() -> None:
    global _effects_before
    from aqt.qt import QApplication, Qt

    if QApplication.instance() is None:
        return
    general = Qt.UIEffect.UI_General
    if _effects_before is None:
        _effects_before = QApplication.isEffectEnabled(general)
    QApplication.setEffectEnabled(general, _effects_before and not enabled())


# --- add-ons' bytecode ----------------------------------------------------------------------------------------------

_writing_was_off: bool | None = None  # as the launcher set it; None: no add-ons loaded yet


@guard.safe(None)
def _keep_bytecode() -> None:
    global _writing_was_off
    if _writing_was_off is None:
        _writing_was_off = bool(sys.dont_write_bytecode)
    if not _writing_was_off:
        logger.info("bytecode: add-ons already keep theirs")
    elif enabled():
        logger.info("bytecode: writing was off; add-ons keep theirs from this start on")
    _bytecode()


def _bytecode() -> None:
    """Only what the launcher had switched off is ever changed."""
    if _writing_was_off:
        sys.dont_write_bytecode = not enabled()


def _patch_addons() -> None:
    from aqt.addons import AddonManager

    @around(AddonManager, "loadAddons")
    def load(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        _keep_bytecode()  # (not sooner: the settings are there by now)
        return plain(self, *args, **kwargs)


# --- setup ----------------------------------------------------------------------------------------------------------


def apply() -> None:
    """At the start, for each profile, and after the switch changed."""
    for part in (lookups.apply, _switch_interval, _ui_effects, _bytecode, gcquiet.apply, eventfilter.apply):
        guard.safe(None)(part)()


def install() -> None:
    from aqt import gui_hooks

    _switch_interval()
    after_backend("add-ons' bytecode", _patch_addons)
    gui_hooks.main_window_did_init.append(apply)
    gui_hooks.profile_did_open.append(apply)
