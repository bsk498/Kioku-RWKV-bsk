"""The opening screen's window: what it looks like, and how long it stays (opening.py shows it).

iOS's plain background as on Kioku's launch screen, so nothing jumps; the Home Screen icon's picture (Kioku's own is
drawn: its PNG is Apple's CgBI, which Qt can't read), the name, and three dots that pulse while it shows.

It goes once the first screen's pages have said they are done and have drawn, and it never keeps the app from being
used: any window that asks something (the profile chooser, a sync's question, an error) ends it at once, and LIMIT_MS
does whatever happens.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QApplication,
    QColor,
    QEasingCurve,
    QFont,
    QGuiApplication,
    QPainter,
    QPainterPath,
    QPixmap,
    QPointF,
    QPropertyAnimation,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    QWidget,
)

from ..core import guard
from ..core.state import reduce_motion

logger = logging.getLogger(__name__)

LIMIT_MS = 8000
MIN_MS = 700  # so that it isn't a flash
SETTLE_MS = 300  # after the first screen's pages say they are done, at most, for them and the bars to draw
PAGES_MS = 2500  # after the first screen's state, whether or not the pages said so
CHECK_MS = 120  # looks for other windows, and keeps itself in front, this often
PAGES_CHECK_MS = 25  # ... and from the first screen's state on, whether its pages are done
FADE_MS = 150  # into the deck list
FADE_FAST_MS = 120  # ... and for a window that asks something
STILL_MS = 60  # Reduce Motion: gone without a fade, once what the pages have drawn is on the screen
FADE_LATE_MS = 200  # after the fade should have ended: gone even if it never said so
DOT_MS = 1100  # one pulse of the dots

ASKS = (Qt.WindowType.Dialog, Qt.WindowType.Sheet)


class Drawing(QWidget):
    """The picture. A SplashScreen window: Kioku's window manager sees to Window, Dialog and Sheet, and leaves it be."""

    def __init__(self, dark: bool, picture: str) -> None:
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setObjectName("kcOpening")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.dark = dark
        self.bg = QColor("#000000" if dark else "#ffffff")  # iOS's systemBackground
        self.fg = QColor("#ffffff" if dark else "#000000")
        self.sub = QColor(235, 235, 245, 153) if dark else QColor(60, 60, 67, 153)  # its secondaryLabel
        star = QPixmap(picture) if picture else QPixmap()
        self.star = None if star.isNull() else star
        self.big = False  # an iPad: a larger mark
        self.phase = 0.0
        self.dots = QVariantAnimation(self)
        self.dots.setStartValue(0.0)
        self.dots.setEndValue(1.0)
        self.dots.setDuration(DOT_MS)
        self.dots.setLoopCount(-1)
        self.dots.valueChanged.connect(self._dots_moved)

    def _mark_rect(self) -> QRectF:
        size = 132.0 if self.big else 88.0
        return QRectF((self.width() - size) / 2, (self.height() - size) / 2 - 40, size, size)

    def _dots_rect(self) -> QRectF:
        mark = self._mark_rect()
        return QRectF(mark.center().x() - 30, mark.bottom() + 86, 60, 14)

    def _dots_moved(self, value: Any) -> None:
        self.phase = float(value)
        self.update(self._dots_rect().toAlignedRect().adjusted(-2, -2, 2, 2))

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802 (Qt's)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), self.bg)
        mark = self._mark_rect()
        if self.star is None:
            self._draw_cards(p, mark)
        else:
            self._draw_icon(p, mark, self.star)
        below = mark.bottom()
        self._draw_text(p, "Kioku", below + 18, 44 if self.big else 36, self.fg, 36 if self.big else 28, -0.3, "Bold")
        self._draw_text(p, "RWKV", below + (66 if self.big else 56), 20, self.sub, 13, 1.6, "Medium")
        self._draw_dots(p)
        p.end()

    def _draw_icon(self, p: QPainter, r: QRectF, icon: QPixmap) -> None:
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        path = QPainterPath()
        path.addRoundedRect(r, r.width() * 0.2237, r.width() * 0.2237)
        p.setClipPath(path)
        p.drawPixmap(r.toAlignedRect(), icon)
        p.setClipping(False)

    def _draw_cards(self, p: QPainter, r: QRectF) -> None:
        """Kioku's icon: a pale card tilted behind, a blue card in front with a white star."""
        w, h = r.width() * 0.5, r.height() * 0.66
        card = QPainterPath()
        card.addRoundedRect(QRectF(-w / 2, -h / 2, w, h), w * 0.14, w * 0.14)
        star = QPainterPath()
        for i in range(10):
            angle, reach = (i / 5 - 0.5) * math.pi, w * (0.11 if i % 2 else 0.26)
            point = QPointF(math.cos(angle) * reach, math.sin(angle) * reach)
            star.lineTo(point) if i else star.moveTo(point)
        star.closeSubpath()
        p.save()
        p.translate(r.center().x() + r.width() * 0.1, r.center().y() - r.height() * 0.03)
        p.rotate(9)
        p.fillPath(card, QColor("#5b7fd6" if self.dark else "#b9cdf8"))
        p.restore()
        p.save()
        p.translate(r.center().x() - r.width() * 0.06, r.center().y() + r.height() * 0.03)
        p.rotate(-4)
        p.fillPath(card, QColor("#2f5be8"))
        p.fillPath(star, QColor("#ffffff"))
        p.restore()

    def _draw_text(
        self, p: QPainter, text: str, y: float, height: int, color: QColor, size: int, spacing: float, weight: str
    ) -> None:
        font = QFont(self.font())
        font.setPixelSize(size)
        font.setWeight(QFont.Weight[weight])
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
        p.setFont(font)
        p.setPen(color)
        p.drawText(QRectF(0, y, self.width(), height), Qt.AlignmentFlag.AlignHCenter, text)

    def _draw_dots(self, p: QPainter) -> None:
        r = self._dots_rect()
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(3):
            phase = (self.phase - i * 0.18) % 1.0  # each brightens in turn
            color = QColor(self.sub)
            color.setAlphaF(0.25 + 0.6 * max(0.0, 1.0 - abs(phase - 0.3) / 0.3))
            p.setBrush(color)
            p.drawEllipse(QPointF(r.left() + 12 + i * 18, r.center().y()), 3.5, 3.5)


class Screen(Drawing):
    """pages_done() says whether the first screen's pages are built. ask_drawn(turn) then asks them to say when they
    have drawn: it returns the names that will come to `drawn`. gone() is called when this has left."""

    def __init__(
        self,
        dark: bool,
        picture: str,
        pages_done: Callable[[], bool],
        gone: Callable[[], None],
        ask_drawn: Callable[[int], set[str]] = lambda _turn: set(),
    ) -> None:
        super().__init__(dark, picture)
        self._pages_done, self._ask_drawn = pages_done, ask_drawn
        self._then: Callable[[], None] | None = gone
        self.born = time.monotonic()
        self.reason = ""  # why it goes
        self.state_at = 0.0  # when the first screen's state came
        self.done_at = 0.0  # when its pages had all said they are done
        self.asked = 0  # how many times they were asked to say when they have drawn
        self.waits: set[str] = set()  # those that haven't said so
        self.check = QTimer(self)
        self.check.setInterval(CHECK_MS)
        self.check.timeout.connect(self._check)
        self.limit = QTimer(self)
        self.limit.setSingleShot(True)
        self.limit.timeout.connect(self._too_long)

    @property
    def closing(self) -> bool:
        return bool(self.reason)

    def start(self) -> None:
        self._cover()
        self.show()
        self._cover()
        self.raise_()
        self.dots.start()
        self.check.start()
        self.limit.start(LIMIT_MS)

    @guard.safe(None)
    def _cover(self) -> None:
        """Over the whole screen. iOS reports an iPad's screen upright until the app's scene is up, which in landscape
        is the wrong shape: measured again until it goes."""
        import aqt

        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.geometry()
        if aqt.mw is not None and aqt.mw.isVisible():
            area = area.united(aqt.mw.geometry())
        if area != self.geometry():
            self.setGeometry(area)
            self.big = min(area.width(), area.height()) >= 700
            self.update()

    @guard.safe(None)
    def _check(self) -> None:
        import aqt

        others = (w for w in QApplication.topLevelWidgets() if w is not self and w.isVisible())
        if (
            any(w.windowType() in ASKS or w.isModal() for w in others)
            or QApplication.activeModalWidget() is not None
            or getattr(aqt.mw, "state", "") == "profileManager"  # (its window is one like the main one)
        ):
            self.finish("window")
            return
        self._cover()
        self.raise_()  # over the main window and its bars, which show after it
        if not self.state_at:
            return
        if self.check.interval() != PAGES_CHECK_MS:
            self.check.setInterval(PAGES_CHECK_MS)
        if not self._built():
            self.done_at = 0.0  # (also when another page has begun to load in its place)
        elif not self.done_at:
            self.done_at = time.monotonic()
            self.asked += 1
            self.waits = {"asking"}  # (if that fails: the longest wait)
            self.waits = self._ask_drawn(self.asked)
        elif time.monotonic() - self.done_at >= SETTLE_MS / 1000:
            self.waits = set()  # (a page that doesn't answer keeps nothing up)
        self._if_ready()

    def _built(self) -> bool:
        return self._pages_done() or time.monotonic() - self.state_at >= PAGES_MS / 1000

    def drawn(self, name: str) -> None:
        self.waits.discard(name)
        self._if_ready()

    def _if_ready(self) -> None:
        if self.done_at and not self.waits and self._built() and time.monotonic() - self.born >= MIN_MS / 1000:
            self.finish("ready")

    def _too_long(self) -> None:
        self.finish("limit")

    def finish(self, reason: str) -> None:
        if self.reason:
            return
        self.reason = reason
        self.check.stop()
        self.limit.stop()
        now = time.monotonic()
        drew = f", {(now - self.done_at) * 1000:.0f} ms from its pages" if self.done_at else ""
        logger.info("opening screen: %s after %.0f ms%s", reason, (now - self.born) * 1000, drew)
        if reduce_motion():
            QTimer.singleShot(STILL_MS, self._gone)
            return
        duration = FADE_MS if reason == "ready" else FADE_FAST_MS
        QTimer.singleShot(
            duration + FADE_LATE_MS, self._gone
        )  # (whatever the fade does: nothing may stay over the app)
        fade = QPropertyAnimation(self, b"windowOpacity", self)
        fade.setDuration(duration)
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.InOutCubic)
        fade.finished.connect(self._gone)
        fade.start()

    def _gone(self) -> None:
        then, self._then = self._then, None
        if then is None:  # (the fade's end and the timer both come)
            return
        self.dots.stop()
        self.hide()
        self.deleteLater()
        then()
