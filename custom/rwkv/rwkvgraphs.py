"""RWKV's two graphs, on its page and the first in its drop-down too.

Cards: a dot for each of the last reviews, as high as RWKV expected it to be remembered, and a red ring for one that was
forgotten. A red ring low down is a miss RWKV saw coming; one at the top is a surprise. Days: what it expected and what
was remembered, each of the last 30 days."""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QColor,
    QFont,
    QFontMetrics,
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

from ..core import guard
from ..core.state import is_night
from ..ui import graph, textsize
from ..usage import usagepop
from . import rwkvlog

# light, dark: what RWKV expected, what was remembered, a card forgotten (checked for colour blindness)
PREDICTED = ("#0088ff", "#3b9dff")
REMEMBERED = ("#e07a00", "#d98200")
FORGOTTEN = ("#d1201f", "#ff6961")
LAST = 30  # reviews in the graph

_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
_ROUND = Qt.PenCapStyle.RoundCap


def _ink(pair: tuple[str, str]) -> QColor:
    return QColor(pair[1 if is_night() else 0])


def _line(color: QColor, width: float) -> QPen:
    return QPen(color, width, Qt.PenStyle.SolidLine, _ROUND, Qt.PenJoinStyle.RoundJoin)


class Graph(QWidget):
    """A title and a key over a scale of percent, as Live Usage's graphs. What each draws is in rows(), key(),
    draw()."""

    foot = 0  # room for a line under the graph

    def __init__(self, title: str, name: str, compact: int = 0) -> None:
        """compact: this high, for the drop-down."""
        super().__init__()
        self.title = title
        self.inset = 16
        self.panel = False  # on a menu panel (the drop-down)
        self.low = 0.0  # the scale's bottom
        self.chart_h = compact or graph.CHART_H
        self.head = graph.SMALL_HEAD if compact else graph.HEAD
        self.wide = usagepop.WIDTH if compact else 320
        self.setObjectName("kcRow")
        self.setAccessibleName(name)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.sizeHint().height())

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.wide, self.chart_h + self.head + self.foot)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        return self.sizeHint()

    def small(self, size: int) -> QFont:
        font = QFont(self.font())
        font.setPixelSize(textsize.px(size))
        return font

    def y(self, v: float, area: QRectF) -> float:
        return area.bottom() - area.height() * (max(self.low, min(1.0, v)) - self.low) / max(0.01, 1 - self.low)

    # what a graph says

    def look(self) -> None:
        """Take what is to be drawn now."""

    def values(self) -> list[float]:
        """Everything drawn, for the scale; nothing: the graph is empty."""
        return []

    def empty(self) -> str:
        """Why it is."""
        return ""

    def key(self, p: QPainter, r: QRectF, font: QFont, fg: str, surface: str) -> float:
        """At the right of the title. The width it takes."""
        return 0

    def draw(self, p: QPainter, area: QRectF, surface: str) -> None:
        """The values."""

    # its frame

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        self.look()
        values = self.values()
        # (from a round figure under the lowest to 100%)
        self.low = max(0, min(80, int((min(values) * 100 - 4) // 20 * 20))) / 100 if values else 0.0
        pal, surface, grid = graph.surface(self.panel)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self._heading(p, pal, surface)
        area = QRectF(self.inset, self.head - 2, self.width() - 2 * self.inset, self.chart_h - 6)
        p.setPen(QPen(QColor(grid), 1, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        for i in (0, 1, 2) if values else (0, 2):
            y = int(area.top() + area.height() * i / 2) + 0.5
            p.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        if values:
            self.draw(p, area, surface)
        else:
            p.setFont(self.small(13))
            p.setPen(QColor(pal["sub"]))
            p.drawText(area, int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), self.empty())
        self.under(p, area, pal["sub"])
        p.end()

    def _heading(self, p: QPainter, pal: dict[str, str], surface: str) -> None:
        up = 0 if self.head == graph.HEAD else (graph.HEAD - self.head) // 2 + 1
        w, font = self.width() - 2 * self.inset, self.small(13)
        p.setFont(font)
        room = w - self.key(p, QRectF(self.inset, 7 - up, w, 20), font, pal["fg"], surface) - 8
        p.setPen(QColor(pal["sub"]))
        title = QFontMetrics(font).elidedText(self.title, Qt.TextElideMode.ElideRight, int(room))
        p.drawText(QRectF(self.inset, 8 - up, room, 18), _LEFT, title)

    def ends(self, p: QPainter, area: QRectF, surface: str) -> None:
        """What the scale's top and bottom are, at the left, over whatever is drawn there."""
        font = self.small(10)
        m = QFontMetrics(font)
        for text, base in (("100%", area.top() + m.ascent() + 1), (f"{self.low * 100:.0f}%", area.bottom() - 3)):
            path = QPainterPath()
            path.addText(QPointF(area.left(), base), font, text)
            p.strokePath(path, _line(QColor(surface), 3))
            p.fillPath(path, QColor(graph.surface(self.panel)[0]["sub"]))

    def under(self, p: QPainter, area: QRectF, color: str) -> None:
        """The line under the graph, in the room of foot."""


class Cards(Graph):
    """The last reviews: a dot each."""

    def __init__(self, compact: int = 0) -> None:
        super().__init__("Last Reviews", "What RWKV expected for each of the last reviews", compact)
        self.rows: list[tuple[bool, float]] = []

    def look(self) -> None:
        self.rows = rwkvlog.cards()[-LAST:]
        self.title = f"Last {len(self.rows)} Reviews" if len(self.rows) > 1 else "Last Reviews"

    def values(self) -> list[float]:
        return [v for _ok, v in self.rows]

    def empty(self) -> str:
        if not rwkvlog.known():
            return ""
        reviews = any(review for _at, _card, review, _ok, _p in rwkvlog.today())
        return "No predictions for today's reviews" if reviews else "Starts with today's first review"

    def key(self, p: QPainter, r: QRectF, font: QFont, fg: str, surface: str) -> float:
        """How many were forgotten, with the ring that marks them."""
        if not self.rows:
            return 0
        lost = sum(not ok for ok, _p in self.rows)
        text = f"{lost} forgotten" if lost else "None forgotten"
        p.setPen(QColor(fg))
        p.drawText(r, _RIGHT, text)
        used = QFontMetrics(font).horizontalAdvance(text)
        if not lost:
            return used
        self.ring(p, QPointF(r.right() - used - 9, r.center().y() + 0.5), surface)
        return used + 15

    def draw(self, p: QPainter, area: QRectF, surface: str) -> None:
        self.ends(p, area, surface)
        n = len(self.rows)
        step = min(14.0, (area.width() - 36) / n)  # (room at the left for the scale's two figures)
        dot = min(2.6, step * 0.42)  # (thirty in the drop-down don't touch)
        first = area.right() - 4 - step * (n - 1)
        spots = [(QPointF(first + step * i, self.y(v, area)), ok) for i, (ok, v) in enumerate(self.rows)]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_ink(PREDICTED))
        for spot, ok in spots:
            if ok:
                p.drawEllipse(spot, dot, dot)
        for spot, ok in spots:  # (over the dots)
            if not ok:
                self.ring(p, spot, surface)

    @staticmethod
    def ring(p: QPainter, at: QPointF, surface: str) -> None:
        p.setBrush(QColor(surface))
        p.setPen(QPen(_ink(FORGOTTEN), 2))
        p.drawEllipse(at, 3.4, 3.4)


class Days(Graph):
    """The last 30 days: what RWKV expected and what was remembered."""

    foot = 14

    def __init__(self) -> None:
        super().__init__("Each Day's Reviews", "What RWKV expected and what was remembered, each of the last 30 days")
        self.rows: list[rwkvlog.Day] = []

    def look(self) -> None:
        self.rows = rwkvlog.days()

    def lines(self) -> list[tuple[tuple[str, str], str, list[tuple[int, float]]]]:
        """Each line's ink, its name, and (days ago, its height)."""
        return [
            (REMEMBERED, "Remembered", [(ago, ok / n) for ago, n, ok, _p in self.rows]),
            (PREDICTED, "Predicted", [(ago, p / n) for ago, n, _ok, p in self.rows]),
        ]

    def values(self) -> list[float]:
        return [v for _ink_, _name, points in self.lines() for _ago, v in points] if len(self.rows) > 1 else []

    def empty(self) -> str:
        return "Shown after two days of reviews"

    def key(self, p: QPainter, r: QRectF, font: QFont, fg: str, surface: str) -> float:
        """Each line's name, beside a bit of it."""
        x, y = r.right(), r.center().y() + 0.5
        for ink, name, _points in self.lines():
            w = QFontMetrics(font).horizontalAdvance(name)
            p.setPen(QColor(fg))
            p.drawText(QRectF(x - w, r.top(), w + 1, r.height()), _LEFT, name)
            p.setPen(_line(_ink(ink), 2.5))
            p.drawLine(QPointF(x - w - 16, y), QPointF(x - w - 6, y))
            x -= w + 28
        return r.right() - x - 10

    def draw(self, p: QPainter, area: QRectF, surface: str) -> None:
        day = (area.width() - 6) / (rwkvlog.DAYS - 1)
        for ink, _name, points in self.lines():
            spots = [QPointF(area.right() - 3 - day * ago, self.y(v, area)) for ago, v in points]
            path = QPainterPath(spots[0])
            for spot in spots[1:]:
                path.lineTo(spot)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(_line(_ink(ink), 2))
            p.drawPath(path)
            p.setPen(QPen(QColor(surface), 2))
            p.setBrush(_ink(ink))
            p.drawEllipse(spots[-1], 4, 4)
        self.ends(p, area, surface)

    def under(self, p: QPainter, area: QRectF, color: str) -> None:
        p.setFont(self.small(10))
        p.setPen(QColor(color))
        line = QRectF(area.left(), area.bottom() + 3, area.width(), 14)
        p.drawText(line, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, f"{rwkvlog.DAYS} days ago")
        p.drawText(line, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop, "Today")
