"""iOS's push between the list of pages and a page, on a phone: the page slides in from the right over the list, which
drifts a third of the way left and dims; back is the same in reverse.

Two pictures move over the panel, whose pages are already switched underneath. In Kioku its kit moves them: the
iPhone itself does it there, more evenly than Qt can draw. Kioku's setting for sliding pages counts here too.
"""

from __future__ import annotations

from collections.abc import Callable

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
)

from ..device import TOUCH
from ..kit import kit

KIT_MS = 240
OWN_MS = 320


class Slide(QWidget):
    """The add-on's own movement."""

    def __init__(self, host: QWidget, old: QPixmap, forward: bool):
        super().__init__(host)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setGeometry(host.rect())
        self.old, self.new, self.forward = old, None, forward
        self.t = 0.0  # how much of the way is done
        self.bg = host.palette().window().color()
        self.anim: QVariantAnimation | None = None
        self.show()
        self.raise_()

    def start(self, new: QPixmap) -> None:
        self.new = new
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(OWN_MS)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.finish)
        self.anim.start()

    def _step(self, value) -> None:
        self.t = float(value)
        self.update()

    def finish(self) -> None:
        if self.anim is not None:
            self.anim.stop()
        self.hide()
        self.deleteLater()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), self.bg)
        if self.new is None:
            p.drawPixmap(QPointF(0, 0), self.old)
            return
        # back is forward run the other way: the list always lies under the page
        page_in = self.t if self.forward else 1 - self.t
        under, over = (self.old, self.new) if self.forward else (self.new, self.old)
        edge = w * (1 - page_in)
        p.drawPixmap(QPointF(round(-0.3 * w * page_in), 0), under)
        if page_in > 0.01:
            p.fillRect(QRectF(0, 0, edge, h), QColor(0, 0, 0, int(26 * page_in)))
            shadow = QLinearGradient(edge - 12, 0, edge, 0)
            shadow.setColorAt(0, QColor(0, 0, 0, 0))
            shadow.setColorAt(1, QColor(0, 0, 0, int(30 * page_in)))
            p.fillRect(QRectF(edge - 12, 0, 12, h), shadow)
        p.drawPixmap(QPointF(round(edge), 0), over)


class Slider:
    """The movements of one panel, one at a time."""

    def __init__(self, host: QWidget):
        self.host = host
        self.cover = None

    def moving(self) -> bool:
        try:
            return self.cover is not None and self.cover.isVisible()
        except RuntimeError:  # finished and deleted
            return False

    def switch(self, change: Callable[[], None], forward: bool) -> None:
        """change() behind the movement, or alone where nothing slides or can be seen to."""
        self._stop()
        host = self.host
        slides = TOUCH and host.isVisible() and host.width() > 0 and kit("slides") is not False
        if not slides:
            change()
            return
        old = host.grab()
        cover = kit("slide_cover", host, old, forward, host.palette().window().color(), KIT_MS)
        own = cover is None
        if own:
            cover = Slide(host, old, forward)
        self.cover = cover
        change()
        QTimer.singleShot(0, lambda: self._go(cover, own))

    def _stop(self) -> None:
        cover, self.cover = self.cover, None
        if cover is not None:
            try:
                cover.finish()
            except RuntimeError:  # deleted
                pass

    def _go(self, cover, own: bool) -> None:
        try:
            if not cover.isVisible():
                return
            if own:  # it would be on the picture
                cover.hide()
            new = self.host.grab()
            if own:
                cover.show()
                cover.raise_()
            cover.start(new)
        except RuntimeError:  # finished meanwhile
            pass
