"""One thing done once, a little later."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def later(ms: int, what: Callable[[], Any]) -> None:
    """(In a function of its own: Qt doesn't keep the object of a method it is given alive, and the timer would then do
    nothing.)"""
    from aqt.qt import QTimer

    QTimer.singleShot(ms, lambda: what())
