"""Keep Screen On: the phone doesn't dim or lock by itself (UIApplication.idleTimerDisabled).

- `keep_awake` (off to start; the review's ⋯ menu, Phone › Battery and Speed): all the time while Kioku is in front.
- `awake_review` (on; Phone › General, While Reviewing): only on the review screen, and only while cards keep coming.
  After 3 minutes without one shown or answered the phone locks as usual.

Set again when Kioku comes to the front and after a sync: Kioku holds the same switch during a sync and puts back what
it found.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from time import monotonic
from typing import Any

from ..config import on
from ..core.state import reviewing, watch_front

logger = logging.getLogger(__name__)

NAME = "Keep Screen On"  # what its switches are called
IDLE_MS = 3 * 60 * 1000


@dataclass
class _Awake:
    held: bool = False  # what iOS was told
    idle: bool = False  # no card for IDLE_MS
    card_at: float = 0.0  # monotonic(), when a card was last shown or answered
    timer: Any = None


_now = _Awake()


def wanted() -> bool:
    return on("keep_awake") or (on("awake_review") and reviewing() and not _now.idle)


def apply(force: bool = False) -> None:
    """Tell iOS what's wanted: only when that changes, or when forced (Kioku came back, or a sync put back what it
    found)."""
    from ..core import uikit

    want = wanted()
    if want == _now.held and not (force and want):
        return
    if uikit.keep_screen_on(want):
        if want != _now.held:
            why = "while Kioku is in front" if on("keep_awake") else "while reviewing"
            logger.info("screen: %s", f"stays on {why}" if want else "locks by itself again")
        _now.held = want


def _card(*_args: Any) -> None:
    """A card shown or answered: the 3 minutes start again. Only the time is noted: the timer isn't started afresh twice
    a card, it finds out when it ends (_time_up). It runs whatever the switches say, so one flipped during a review does
    what it says at once."""
    _now.card_at = monotonic()
    _now.idle = False
    if _now.timer is None:
        from aqt.qt import QTimer

        _now.timer = QTimer()
        _now.timer.setSingleShot(True)
        _now.timer.timeout.connect(_time_up)
    if not _now.timer.isActive():
        _now.timer.start(IDLE_MS)
    apply()


def _time_up() -> None:
    """The 3 minutes are up, unless a card came since the timer started: then it waits out the rest."""
    left = IDLE_MS - int((monotonic() - _now.card_at) * 1000)
    if left > 50:
        _now.timer.start(left + 1)
        return
    _now.idle = True
    apply()


def _state_changed(new: str, _old: str) -> None:
    if new == "review":
        _card()
        return
    if _now.timer is not None:
        _now.timer.stop()
    apply()


def toggle() -> None:
    """The ⋯ menu's switch, ticked while the screen is being kept on. Off: neither setting, so it locks as usual again;
    on: always."""
    from ..settings import undo

    undo.change({"keep_awake": False, "awake_review": False} if wanted() else {"keep_awake": True}, NAME)


def _again(*_args: Any) -> None:
    apply(force=True)


def _front_changed(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive:
        _again()


def _start() -> None:
    watch_front(_front_changed)
    apply()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
    gui_hooks.profile_did_open.append(_again)
    gui_hooks.sync_did_finish.append(_again)
    gui_hooks.state_did_change.append(_state_changed)
    gui_hooks.reviewer_did_show_question.append(_card)
    gui_hooks.reviewer_did_show_answer.append(_card)
