"""iOS's push between two pages of one window (`slide_pages`): the new page slides in from the right over the old one,
which drifts a third of the way left and dims; going back is the same in reverse.

What moves is two pictures of the pages laid over the real ones, which are switched underneath at once; a tap goes
through to them while the pictures still move. On the phone iOS moves the pictures itself (settings.nativeslide.Cover);
`Slide` draws them where it can't.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QColor,
    QEasingCurve,
    QLinearGradient,
    QPainter,
    QPixmap,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    QWidget,
    qconnect,
    sip,
)

from ..config import on
from ..core import guard
from ..core.state import is_night
from .look import palette

DRIFT = 0.3  # how far the page underneath moves, of the width


class Slide(QWidget):
    DURATION = 240  # ms
    _running: Any = None  # the slide on the screen: one of these, or a nativeslide.Cover

    def __init__(self, host: QWidget, old: QPixmap, forward: bool) -> None:
        super().__init__(host)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setGeometry(host.rect())
        self.old, self.new = old, None  # type: tuple[QPixmap, QPixmap | None]
        self.forward = forward
        self.t = 0.0  # how far on it is, 0 to 1
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(self.DURATION)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        qconnect(self.anim.valueChanged, self._step)
        qconnect(self.anim.finished, self.finish)
        self.show()
        self.raise_()

    def start(self, new: QPixmap) -> None:
        self.new = new
        self.anim.start()

    def _step(self, value: Any) -> None:
        self.t = float(value)
        self.update()

    def finish(self) -> None:
        _over(self)
        self.anim.stop()
        self.hide()
        self.deleteLater()

    @guard.safe()
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(palette(is_night())["bg"]))
        if self.new is None:
            p.drawPixmap(QPointF(0, 0), self.old)
            return
        upper, lower = (self.new, self.old) if self.forward else (self.old, self.new)
        covers = self.t if self.forward else 1 - self.t  # how much of the page underneath the upper one covers
        edge = w * (1 - covers)
        p.drawPixmap(QPointF(round(-DRIFT * w * covers), 0), lower)
        if covers > 0.01:
            p.fillRect(QRectF(0, 0, edge, h), QColor(0, 0, 0, int(26 * covers)))
            shadow = QLinearGradient(edge - 12, 0, edge, 0)
            shadow.setColorAt(0, QColor(0, 0, 0, 0))
            shadow.setColorAt(1, QColor(0, 0, 0, int(30 * covers)))
            p.fillRect(QRectF(edge - 12, 0, 12, h), shadow)
        p.drawPixmap(QPointF(round(edge), 0), upper)


def _over(slide: Any) -> None:
    if Slide._running is slide:
        Slide._running = None


def _closed(_slide: Any = None) -> None:
    """A window closed in the middle of it takes the slide along, and Settings waits for none to be running (prefsnav).
    A function of the module: `destroyed` never gets one made on the spot (docs/ARCHITECTURE.md)."""
    if isinstance(Slide._running, Slide) and sip.isdeleted(Slide._running):
        Slide._running = None


def _stop() -> None:
    """The slide on the screen, if there is one, ends now."""
    running, Slide._running = Slide._running, None
    if running is not None:
        try:
            running.finish()
        except RuntimeError:  # its window closed under it
            pass


def slide_between(host: QWidget, switch: Callable[[], Any], forward: bool) -> None:
    """Run switch, which changes the page shown in host, behind the push. With the setting off, switch alone."""
    _stop()
    old = _picture(host) if on("slide_pages") else None
    if old is None:
        switch()
        return
    from ..settings import nativeslide

    cover: Any = nativeslide.cover(host, old, forward, QColor(palette(is_night())["bg"]), Slide.DURATION, _over)
    drawn = cover is None
    if drawn:
        cover = Slide(host, old, forward)
        qconnect(cover.destroyed, _closed)
    Slide._running = cover
    switch()

    def go() -> None:
        try:
            if not cover.isVisible():
                return
            if drawn:  # (a widget of host's: not in its own picture)
                cover.hide()
            nativeslide.settle(host)
            new = host.grab()
            if drawn:
                cover.show()
                cover.raise_()
            cover.start(new)
        except Exception:  # (host closed meanwhile, or something in Qt: the page is there without the slide)
            if Slide._running is cover:
                _stop()

    # the new page's layout settles in the next turn of the event loop
    QTimer.singleShot(0, go)


def _picture(host: QWidget) -> QPixmap | None:
    try:
        return host.grab() if host.isVisible() and host.width() > 0 else None
    except Exception:
        return None
