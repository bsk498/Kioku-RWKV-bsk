"""A window's fade in and out, as iOS has it for menus, alerts and messages: the window's own opacity."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QEasingCurve, QVariantAnimation, QWidget


class Fade(QVariantAnimation):
    """One a window, made at its first fade and run again at the next: a window that is kept would gather one at every
    opening."""

    def __init__(self, window: QWidget) -> None:
        super().__init__(window)
        self.window = window
        self.done: Callable[[], Any] | None = None
        self.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.valueChanged.connect(self._show)
        self.finished.connect(self._end)

    def run(self, start: float, end: float, ms: int, done: Callable[[], Any] | None = None) -> None:
        """From one opacity to another; done() if nothing stops it before the end."""
        self.stop()
        self.done = done
        self.window.setWindowOpacity(start)
        self.setDuration(ms)
        self.setStartValue(float(start))
        self.setEndValue(float(end))
        self.start()

    def _show(self, value: Any) -> None:
        self.window.setWindowOpacity(float(value))

    def _end(self) -> None:
        if self.done is not None:
            self.done()


def set_opacity(window: QWidget, value: float) -> None:
    """The window's opacity, if it is still there."""
    try:
        window.setWindowOpacity(value)
    except RuntimeError:  # closed and deleted
        pass
