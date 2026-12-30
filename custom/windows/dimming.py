"""How an alert comes and goes: the screen dims behind it, and it fades in.

The dimming is one see-through tool window over the whole screen, up while a window that blocks the app is open. Kioku
leaves tool windows alone; iOS keeps it over Kioku's windows and under the alert, as a blocking window is above tool
windows. It never takes a tap."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QColor,
    QEasingCurve,
    QGuiApplication,
    QPainter,
    QRect,
    Qt,
    QTimer,
    QVariantAnimation,
    QWidget,
)
from PyQt6 import sip

from ..core import guard
from ..core.state import is_night, watch_screen
from ..ui import menupanel

logger = logging.getLogger(__name__)

FADE_MS = 180
LEAVE_MS = 160
WATCH_MS = 1500

_alerts: dict[int, Any] = {}  # the windows on the screen that block the app, by id()
_scrim: Scrim | None = None


class Scrim(QWidget):
    def __init__(self) -> None:
        kind = Qt.WindowType
        super().__init__(
            None,
            kind.Tool
            | kind.FramelessWindowHint
            | kind.NoDropShadowWindowHint
            | kind.WindowTransparentForInput
            | kind.WindowDoesNotAcceptFocus,
        )
        for attribute in ("WA_TranslucentBackground", "WA_TransparentForMouseEvents", "WA_ShowWithoutActivating"):
            self.setAttribute(getattr(Qt.WidgetAttribute, attribute), True)
        self.setObjectName("kcAlertScrim")
        self.level = 0.0
        self.anim = QVariantAnimation(self)
        self.anim.valueChanged.connect(self._to)
        self.anim.finished.connect(self._faded)
        # an alert that went without a Hide (deleted with its parent): the dimming never stays on its own
        self.watch = QTimer(self)
        self.watch.setInterval(WATCH_MS)
        self.watch.timeout.connect(_prune)
        menupanel.clear_layer(self)  # (makes the native window: before it shows)

    @guard.safe()
    def paintEvent(self, _evt: Any) -> None:  # noqa: N802
        strength = 0.48 if is_night() else 0.20
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), QColor(0, 0, 0, round(255 * strength * self.level)))
        p.end()

    def cover(self) -> None:
        """Over the screen as it is now (also when it turns while an alert is up)."""
        screen = QGuiApplication.primaryScreen()
        self.setGeometry(screen.geometry() if screen is not None else QRect(0, 0, 400, 800))

    def come(self) -> None:
        self.cover()
        if not self.isVisible():
            self.level = 0.0
            self.show()
        self._fade(1.0, FADE_MS + 40)
        self.watch.start()

    def go(self) -> None:
        if self.isVisible():
            self.watch.stop()
            self._fade(0.0, LEAVE_MS)

    def _fade(self, to: float, ms: int) -> None:
        self.anim.stop()  # (finished isn't told of a fade cut short)
        self.anim.setDuration(ms)
        self.anim.setStartValue(self.level)
        self.anim.setEndValue(to)
        self.anim.start()

    def _to(self, level: Any) -> None:
        self.level = float(level)
        self.update()

    def _faded(self) -> None:
        if not _alerts and self.level == 0.0:
            self.hide()


def _dim(on: bool) -> None:
    global _scrim
    try:
        if on and _scrim is None:
            _scrim = Scrim()
            watch_screen(_screen_changed)
        if _scrim is not None:
            _scrim.come() if on else _scrim.go()
    except Exception:
        logger.exception("the dimming behind an alert")


def _screen_changed(*_args: Any) -> None:
    if _scrim is not None and _scrim.isVisible():
        _scrim.cover()


def _prune() -> None:
    for key, w in list(_alerts.items()):
        if sip.isdeleted(w) or not w.isVisible():
            del _alerts[key]
    if not _alerts:
        _dim(False)


def come(w: Any) -> None:
    """w is showing: the screen dims behind it if it blocks the app, and it fades in."""
    if w.isModal() or w.windowModality() != Qt.WindowModality.NonModal:
        _alerts[id(w)] = w
        _dim(True)
    _fade_in(w)


def go(w: Any) -> None:
    if _alerts.pop(id(w), None) is not None and not _alerts:
        _dim(False)


def repaint() -> None:
    if _scrim is not None and _scrim.isVisible():
        _scrim.update()


def _fade_in(w: Any) -> None:
    """The window's own opacity, from the moment Kioku has placed it (its pass after the Show)."""
    fade: QVariantAnimation | None = getattr(w, "_kc_fade", None)
    if fade is None:  # (a window shown again has its own)
        fade = w._kc_fade = QVariantAnimation(w)
        fade.setDuration(FADE_MS)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        fade.valueChanged.connect(_opacity(w))
    fade.stop()
    w.setWindowOpacity(0.0)
    QTimer.singleShot(0, fade.start)
    QTimer.singleShot(FADE_MS + 300, lambda: _opacity(w)(1.0))  # (never left see-through)


def _opacity(w: Any) -> Callable[[Any], None]:
    def put(value: Any) -> None:
        if not sip.isdeleted(w):
            w.setWindowOpacity(float(value))

    return put
