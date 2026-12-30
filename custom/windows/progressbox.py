"""Anki's progress window as an alert, the sync box above all: the stage ("Checking…", "Uploading") as its title, iOS's
spinner over it while there is no amount to show and a thin bar once there is, Anki's counts under them, and one Cancel
across the panel, which says "Cancelling…" once tapped (Anki stops at its next step).

Spinner and title are painted in room made over Anki's label, so its layout keeps its order: Anki puts its log and
further bars in by position."""

from __future__ import annotations

import logging
import math
from typing import Any, NamedTuple

from aqt.qt import (
    QColor,
    QDialogButtonBox,
    QEvent,
    QFont,
    QPainter,
    QPen,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QWidget,
)
from PyQt6 import sip

from ..core import guard
from ..core.state import in_front
from ..ui import textsize
from .alertpanel import PAD, SHADOW, TITLED, TOP, Alert, colours, is_card, lay_buttons, panel_width
from .parts import repolish

logger = logging.getLogger(__name__)

SPIN = 30  # the spinner's box
SPOKES = 8
SPIN_GAP = 12  # spinner to title
TITLE_H = 24
HEAD_Y = SHADOW + TOP - 1  # the spinner, or the title (its line centred in TITLE_H)
TICK_MS = 83  # 12 steps a second: the spinner, and what the window says now
AWAY_TICK_MS = 1000  # while Kioku is in the background: nothing shows the spinner
OWN_MARGIN = 6  # what Anki's layout keeps free on each side
LOG_GAP = 10  # over Cancel


class Head(NamedTuple):
    """What is painted over Anki's label."""

    spinning: bool = False
    title: str = ""

    @property
    def title_at(self) -> int:
        return (SPIN + (SPIN_GAP if self.title else 4)) if self.spinning else 0

    @property
    def height(self) -> int:
        return self.title_at + (TITLE_H + 4 if self.title else 0)


class ProgressAlert(Alert):
    def __init__(self, w: Any) -> None:
        super().__init__(w)
        self.step = 0
        self.head: Head | None = None  # as last laid out
        self.fitted: Any = None  # the screen and the width it was last measured for; None: something in it changed
        self.timer = QTimer(self)
        self.timer.setInterval(TICK_MS)
        self.timer.timeout.connect(self.tick)
        self.buttons = QDialogButtonBox(Qt.Orientation.Horizontal, w)
        self.buttons.setObjectName("kcAlertButtons")
        self.buttons.setCenterButtons(True)
        self.cancel = self.buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.cancel.setAutoDefault(False)
        self.cancel.setDefault(False)
        self.buttons.rejected.connect(self.cancelled)
        try:
            form = w.form
            form.verticalLayout.addSpacing(LOG_GAP)
            form.verticalLayout.addWidget(self.buttons)
            form.label.setWordWrap(True)
            form.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            form.progressBar.setTextVisible(False)
            self.sync()
        except Exception:
            self.buttons.setParent(None)  # (left in the window, hidden, it keeps Kioku from adding its own Cancel)
            raise

    def cancelled(self) -> None:
        self.w.close()  # (Anki doesn't close it: it takes this as the wish to stop)
        if not sip.isdeleted(self.cancel) and getattr(self.w, "wantCancel", False):
            self.cancel.setText("Cancelling…")
            self.cancel.setEnabled(False)

    def shown(self) -> None:
        self.fitted = None
        self.sync()
        self.timer.start()

    def gone(self) -> None:
        self.timer.stop()

    def relayout(self) -> bool:
        self.fitted = None
        self.refit()
        return False

    @guard.safe(False)
    def eventFilter(self, obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() == QEvent.Type.WindowTitleChange:
            self.sync()
        return super().eventFilter(obj, evt)

    def tick(self) -> None:
        try:
            if not self.w.isVisible():
                self.timer.stop()
                return
            away = not in_front()
            every = AWAY_TICK_MS if away else TICK_MS
            if self.timer.interval() != every:
                self.timer.setInterval(every)
            if away:
                return
            self.sync()
            if self.head is not None and self.head.spinning:
                self.step = (self.step + 1) % SPOKES
                self.w.update(self.w.width() // 2 - SPIN // 2 - 2, HEAD_Y - 2, SPIN + 4, SPIN + 4)
        except Exception:
            self.timer.stop()  # (told once, not twelve times a second)
            logger.exception("progress window")

    def sync(self) -> None:
        """The window as Anki's last update leaves it: bar or spinner, the label under a title or as the title."""
        w = self.w
        bar, label = w.form.progressBar, w.form.label
        title = (w.windowTitle() or "").strip()
        if title in ("Anki", "Dialog"):  # (no title of its own)
            title = ""
        head = Head(bar.maximum() == 0 and bar.minimum() == 0, title)
        if bar.isVisibleTo(w) == head.spinning:
            bar.setVisible(not head.spinning)
        text = (label.text() or "").strip()
        says_more = bool(text) and text != title
        if label.isVisibleTo(w) != says_more:
            label.setVisible(says_more)
        if bool(label.property(TITLED)) == bool(title):
            label.setProperty(TITLED, not title)
            repolish(label)
        if head != self.head:
            import kioku.windows as windows

            self.head = head
            side = SHADOW + PAD - OWN_MARGIN  # (so that it comes to the insets of every alert)
            w.setContentsMargins(side, HEAD_Y + head.height - OWN_MARGIN, side, side)
            lay_buttons(self.buttons, panel_width(windows._available().width()) - 2 * PAD)
            w.update()
        self.refit()

    def refit(self) -> None:
        """Kioku's place for the window at the height it needs now, when that changed: a label that took two more lines
        would push Cancel out of the panel. Anki's log box asks for 80 columns, past the screen: it scrolls in the
        panel. Measured only after a change: Qt lays the window out again after one inside it (relayout), and the
        spinner asks here twelve times a second."""
        import kioku.windows as windows

        w = self.w
        if not w.isVisible() or not is_card(w):
            return
        avail = windows._available()
        now = (avail.getRect(), w.minimumWidth(), w.size())
        if now == self.fitted:
            return
        width = panel_width(avail.width()) + 2 * SHADOW
        if w.minimumWidth() > width:
            for child in w.findChildren(QWidget):
                if child.minimumWidth() > width:
                    child.setMinimumWidth(0)
            w.setMinimumWidth(0)
        size = windows._card_size(w, avail)
        if size != w.size():
            windows._center(w, size, avail)
        self.fitted = (avail.getRect(), w.minimumWidth(), w.size())

    def paint_more(self, p: Any, night: bool, dirty: Any) -> None:
        w, head = self.w, self.head
        if head is None:
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if head.spinning:
            grey = "#c7c7cc" if night else "#8e8e93"
            _spinner(p, w.width() / 2, HEAD_Y + SPIN / 2, self.step, QColor(grey))
        top = HEAD_Y + head.title_at
        if head.title and dirty.bottom() >= top:  # (not for the spinner's own step)
            font = QFont(w.font())
            font.setPixelSize(textsize.px(17))
            font.setWeight(QFont.Weight.DemiBold)
            p.setFont(font)
            p.setPen(QColor(colours(night)["fg"]))
            line = QRectF(SHADOW + PAD, top, w.width() - 2 * (SHADOW + PAD), TITLE_H)
            text = p.fontMetrics().elidedText(head.title, Qt.TextElideMode.ElideRight, int(line.width()))
            p.drawText(line, int(Qt.AlignmentFlag.AlignCenter), text)


def _spinner(p: Any, x: float, y: float, step: int, color: QColor) -> None:
    """iOS's activity indicator: spokes, the leading one darkest."""
    for i in range(SPOKES):
        color.setAlphaF(max(0.18, 1.0 - (step - i) % SPOKES / SPOKES))
        pen = QPen(color)
        pen.setWidthF(3.0)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        angle = i / SPOKES * 2 * math.pi - math.pi / 2
        dx, dy = math.cos(angle), math.sin(angle)
        p.drawLine(QPointF(x + 7 * dx, y + 7 * dy), QPointF(x + 13 * dx, y + 13 * dy))
