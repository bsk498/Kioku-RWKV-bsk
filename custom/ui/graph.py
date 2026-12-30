"""What the kit's graphs have in common: a title and a figure over a drawing between hairlines, on a page's card or on a
menu's panel. Each graph draws its own middle (usage/charts.py)."""

from __future__ import annotations

import math

from aqt.qt import (
    QColor,
    QFont,
    QFontMetrics,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QPointF,
    QRectF,
    QSize,
    QSizePolicy,
    Qt,
    QWidget,
)

from ..core.state import is_night
from . import look
from .textsize import px

CHART_H = 96
HEAD, SMALL_HEAD = 34, 28  # what a graph's title and the room around it take; a drop-down's (compact)


def surface(panel: bool) -> tuple[dict[str, str], str, str]:
    """The page's palette, what is under a graph and its hairlines' colour: the card's or the menu panel's own (a page's
    grey is all but lost on the dark panel)."""
    night = is_night()
    pal = look.palette(night)
    if panel:
        c = look.menu_palette(night)
        return pal, c["panel"], c["sep"]
    return pal, pal["card"], pal["sep"]


class Graph(QWidget):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.title = title
        self.inset = 16  # the card's (a menu's rows: 18)
        self.panel = False  # on a menu's panel
        self.chart_h, self.head = CHART_H, HEAD
        self.setObjectName("kcRow")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(CHART_H + HEAD)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(320, self.chart_h + self.head)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def compact(self, chart_h: int) -> Graph:
        """A shorter one, for a drop-down."""
        self.chart_h, self.head = chart_h, SMALL_HEAD
        self.setFixedHeight(chart_h + SMALL_HEAD)
        self.updateGeometry()
        return self

    @property
    def small(self) -> bool:
        return self.head != HEAD

    def area(self) -> QRectF:
        """Where the drawing is."""
        return QRectF(self.inset, self.head - 2, self.width() - 2 * self.inset, self.chart_h - 6)

    def text_font(self, size: int, bold: bool = False) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(px(size))
        if bold:
            font.setWeight(QFont.Weight.DemiBold)
        return font

    def draw_head(self, p: QPainter, pal: dict[str, str], figure: str) -> None:
        """The title at the left, short of the figure at the right. Without room for all of it a title drops what
        follows its comma, the graph's span, before it is cut."""
        font, bold = self.text_font(13), self.text_font(15, bold=True)
        up = (HEAD - self.head) // 2 + 1 if self.small else 0
        wide = self.width() - 2 * self.inset
        room = wide - QFontMetrics(bold).horizontalAdvance(figure) - 8
        measure = QFontMetrics(font)
        title = self.title if measure.horizontalAdvance(self.title) <= room else self.title.split(",")[0]
        middle = Qt.AlignmentFlag.AlignVCenter
        p.setFont(font)
        p.setPen(QColor(pal["sub"]))
        p.drawText(
            QRectF(self.inset, 8 - up, room, 18),
            Qt.AlignmentFlag.AlignLeft | middle,
            measure.elidedText(title, Qt.TextElideMode.ElideRight, int(room)),
        )
        p.setFont(bold)
        p.setPen(QColor(pal["fg"]))
        p.drawText(QRectF(self.inset, 7 - up, wide, 20), Qt.AlignmentFlag.AlignRight | middle, figure)

    def draw_grid(self, p: QPainter, colour: str, middle: bool = True) -> None:
        """Hairlines at the top, the middle and the bottom, each on one row of pixels: at a whole y an antialiased 1 px
        line falls between two rows, a pale band over both."""
        area = self.area()
        p.setPen(QPen(QColor(colour), 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for part in (0, 0.5, 1) if middle else (0, 1):
            y = math.floor(area.top() + area.height() * part) + 0.5
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))

    def draw_words(self, p: QPainter, pal: dict[str, str], words: str) -> None:
        """Said in the middle, instead of a drawing."""
        p.setFont(self.text_font(13))
        p.setPen(QColor(pal["sub"]))
        p.drawText(self.area(), Qt.AlignmentFlag.AlignCenter, words)

    def draw_top(self, p: QPainter, pal: dict[str, str], under: str, text: str) -> None:
        """What the top hairline stands for, over the drawing and with an edge of the surface's colour, so that a line
        which reaches it passes under the words. At the right; at the left in a small graph, off its latest readings."""
        font = self.text_font(10)
        metrics, area = QFontMetricsF(font), self.area()
        left = area.left() if self.small else area.right() - 2 - metrics.horizontalAdvance(text)
        at = QPointF(left, area.top() + 1 + metrics.ascent())
        edge = QPainterPath()
        edge.addText(at, font, text)
        join = Qt.PenJoinStyle.RoundJoin
        p.strokePath(edge, QPen(QColor(under), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, join))
        p.setFont(font)
        p.setPen(QColor(pal["sub"]))
        p.drawText(at, text)
