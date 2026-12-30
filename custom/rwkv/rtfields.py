"""The fields of Remaining Time's box: what each is called, a picture of the box with the chosen ones, and the list that
puts them in order. (rtpages.py's pages are made of these.)"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QColor,
    QEvent,
    QFont,
    QFontMetricsF,
    QPainter,
    QPainterPath,
    QPen,
    QPointF,
    QRectF,
    QSizePolicy,
    Qt,
    QWidget,
)

from ..config import settings
from ..core import guard
from ..core.state import is_night
from ..settings import painting
from ..ui import look as look_mod
from . import rtbox

# key: (name in the list, its label in the box, an example)
FIELDS = {
    "remaining": ("Time Left", "LEFT", "42m"),
    "eta": ("Finish Time", "ETA", "5:12 PM"),
    "elapsed": ("Time So Far", "ELAPSED", "18m"),
    "total": ("Total Time", "TOTAL", "1h 00m"),
    "card": ("Time on This Card", "THIS CARD", "6s / 9s"),
    "done": ("Cards Done", "DONE", "96"),
    "left": ("Cards Left", "CARDS LEFT", "163"),
    "pace": ("Time per Card", "PACE", "9.4s/card"),
    "cpm": ("Cards per Minute", "CARDS/MIN", "5.8"),
    "retention": ("Retention, This Session", "RETENTION", "91%"),
    "retention_today": ("Retention, Today", "RETENTION TODAY", "90%"),
    "today": ("Time Today", "TODAY", "1h 04m"),
    "today_cards": ("Answers Today", "ANSWERS TODAY", "312"),
    "goal": ("Daily Goal", "GOAL", "64 / 90m"),
    "streak": ("Day Streak", "STREAK", "12"),
    "pred": ("Chance You Pass", "PREDICTED", "88%"),
    "rwkvp": ("Recall, This Card", "R", "87%"),
    "avgp": ("Recall, Cards Left", "AVG R", "85%"),
    "pagain": ("Chance of Again", "P(AGAIN)", "12%"),
    "load": ("Card Load Time", "LOAD", "80 ms"),
    "refresh": ("Queue Refresh Time", "QUEUE", "1.2 s"),
}
GROUPS = (
    ("Time", ("remaining", "eta", "elapsed", "total", "card")),
    ("Cards", ("done", "left", "pace", "cpm", "retention")),
    ("Today", ("today", "today_cards", "retention_today", "goal", "streak")),
    ("RWKV", ("pred", "rwkvp", "avgp", "pagain")),
    ("Performance", ("load", "refresh")),
)

NONE = "No fields chosen"
_CENTRE = Qt.AlignmentFlag.AlignCenter
_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
_SMOOTH = QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing


class BoxPreview(QWidget):
    """The box as it is on a card, its fields with example values."""

    GAP, SIDE, EDGE = 22, 14, 8  # between two columns; the box's edge to its text, across and down
    STRIP = 12  # the progress line's room

    def __init__(self, conf: Callable[[], dict[str, Any]]) -> None:
        super().__init__()
        self.conf = conf
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(120)
        self.setAccessibleName("Preview of the box")

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHints(_SMOOTH)
        colours, conf = painting.colours(), self.conf()
        all_of_it = QPainterPath()
        all_of_it.addRoundedRect(QRectF(self.rect()), 14, 14)
        p.setClipPath(all_of_it)
        painting.box(p, QRectF(self.rect()), colours["card"], 0)
        size = min(15.0, float(conf["bar_font_size"]))
        value, label = QFont(self.font()), QFont(self.font())
        value.setPixelSize(round(size))
        value.setWeight(QFont.Weight.DemiBold)
        label.setPixelSize(max(8, round(size * 0.82)))
        rows = [FIELDS[f][1:] for f in conf["bar_fields"] if f in FIELDS]
        if rows:
            self._box(p, rows, value, label, size * 1.55, self.STRIP if conf["bar_progress"] else 0)
        else:
            p.setPen(QColor(colours["sub"]))
            p.setFont(value)
            p.drawText(QRectF(self.rect()), int(_CENTRE), NONE)

    def _box(self, p: QPainter, rows: list[Any], value: QFont, label: QFont, line: float, strip: int) -> None:
        """One column, or as many as it takes for them to fit under each other; smaller if it is too wide even so."""
        values, labels = QFontMetricsF(value), QFontMetricsF(label)
        per = max(1, int((self.height() - 4 * self.EDGE - strip) // line))
        columns = [rows[i : i + per] for i in range(0, len(rows), per)]
        widths = [
            max(labels.horizontalAdvance(a) + 14 + values.horizontalAdvance(b) for a, b in column) for column in columns
        ]
        w = sum(widths) + self.GAP * (len(columns) - 1) + 2 * self.SIDE
        h = len(columns[0]) * line + 2 * self.EDGE + strip
        fits = min(1.0, (self.width() - 16) / w)
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(fits, fits)
        box = QRectF(-w / 2, -h / 2, w, h)
        fg, sub = self._ground(p, box)
        x = box.left() + self.SIDE
        for column, width in zip(columns, widths, strict=True):
            for i, (a, b) in enumerate(column):
                r = QRectF(x, box.top() + self.EDGE + i * line, width, line)
                p.setFont(label)
                p.setPen(QColor(sub))
                p.drawText(r, int(_LEFT), a)
                p.setFont(value)
                p.setPen(QColor(fg))
                p.drawText(r, int(_RIGHT), b)
            x += width + self.GAP
        if strip:
            r = QRectF(box.left() + self.SIDE, box.bottom() - 15, box.width() - 2 * self.SIDE, 4)
            painting.box(p, r, QColor(127, 127, 127, 70), 2)
            painting.box(p, QRectF(r.left(), r.top(), r.width() * 0.3, 4), QColor("#22a55b"), 2)

    @staticmethod
    def _ground(p: QPainter, box: QRectF) -> tuple[str, str]:
        """The box itself, in the Background chosen. The values' colour on it, and the labels'."""
        look, night = str(settings().get("rt_look")), painting.night()
        own = look == "bars"
        dark = rtbox.dark(night) if own or rtbox.tone() != "auto" else night
        if look != "none":
            fill = rtbox.fill(night) if own else "#48484d" if dark else "#ffffff"
            painting.box(p, box, painting.toned(fill, night), 16)
        return ("#f2f2f5", "#c4c4cb") if dark else ("#101010", "#6d6d72")


class Order(QWidget):
    """The chosen fields, one under the other; the lines at the right drag one to its place. One widget draws them
    all, so a drag only redraws."""

    ROW, SIDE, GRIP = 48, 16, 56

    def __init__(self, keys: list[str], changed: Callable[[list[str]], None]) -> None:
        super().__init__()
        self.keys, self.changed = list(keys), changed
        self._drag: int | None = None  # the row under the finger,
        self._from = self._y = 0.0  # where in it the finger is, and where in the list
        self.setObjectName("kcSwatches")  # (a row's text size)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)
        self.setAccessibleName("Order of the fields")
        self.set_keys(keys)

    def set_keys(self, keys: list[str]) -> None:
        self.keys = list(keys)
        self._drag = None
        self.setFixedHeight(max(1, len(self.keys)) * self.ROW)
        self.update()

    def kc_order(self, keys: list[str] | None = None) -> list[tuple[str, str]]:
        """(webprefs: the fields as rows of its page, or the order they were dragged to there)"""
        if keys is not None and keys != self.keys and sorted(keys) == sorted(self.keys):
            self.set_keys(keys)
            self.changed(list(keys))
        return [(k, FIELDS[k][0]) for k in self.keys]

    # dragging

    def _begin(self, x: float, y: float) -> bool:
        i = int(y // self.ROW)
        if x < self.width() - self.GRIP or not 0 <= i < len(self.keys):
            return False
        self._drag, self._from, self._y = i, y - i * self.ROW, y
        self.update()
        return True

    def _move(self, y: float) -> None:
        if self._drag is None:
            return
        self._y = y
        to = max(0, min(len(self.keys) - 1, int((y - self._from + self.ROW / 2) // self.ROW)))
        if to != self._drag:
            self.keys.insert(to, self.keys.pop(self._drag))
            self._drag = to
        self.update()

    def _end(self) -> None:
        if self._drag is not None:
            self._drag = None
            self.update()
            self.changed(list(self.keys))

    def event(self, e: Any) -> bool:
        """A finger on the lines drags the field; anywhere else the page scrolls (a touch taken here makes no mouse
        events, which the page's scroller follows)."""
        kind = e.type()
        if kind not in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            return super().event(e)
        points = e.points()
        if kind == QEvent.Type.TouchBegin:
            at = points[0].position() if points else QPointF(-1, -1)
            took = self._begin(at.x(), at.y())
            e.setAccepted(took)
            return took
        if self._drag is None:
            return False
        if kind == QEvent.Type.TouchUpdate and points:
            self._move(points[0].position().y())
        elif kind != QEvent.Type.TouchUpdate:
            self._end()
        e.accept()
        return True

    def mousePressEvent(self, e: Any) -> None:  # noqa: N802
        e.setAccepted(self._begin(e.position().x(), e.position().y()))

    def mouseMoveEvent(self, e: Any) -> None:  # noqa: N802
        self._move(e.position().y())

    def mouseReleaseEvent(self, _e: Any) -> None:  # noqa: N802
        self._end()

    # drawing

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        c, right = look_mod.palette(is_night()), self.width() - self.SIDE
        p = QPainter(self)
        p.setRenderHints(_SMOOTH)
        p.setFont(self.font())
        if not self.keys:
            p.setPen(QColor(c["sub"]))
            p.drawText(QRectF(self.rect()).adjusted(self.SIDE, 0, 0, 0), int(Qt.AlignmentFlag.AlignVCenter), NONE)
            return
        for i, key in enumerate(self.keys):
            if i != self._drag:
                self._row(p, c, key, i * self.ROW)
            if i and self._drag not in (i, i - 1):
                p.setPen(QPen(QColor(c["sep"]), 1))
                p.drawLine(QPointF(self.SIDE, i * self.ROW), QPointF(right, i * self.ROW))
        if self._drag is not None:  # (over the others, where the finger has it)
            y = max(0.0, min((len(self.keys) - 1) * self.ROW, self._y - self._from))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["pressed"]))
            p.drawRoundedRect(QRectF(6, y + 2, self.width() - 12, self.ROW - 4), 12, 12)
            self._row(p, c, self.keys[self._drag], y)

    def _row(self, p: QPainter, c: dict[str, str], key: str, y: float) -> None:
        r, right = QRectF(0, y, self.width(), self.ROW), self.width() - self.SIDE
        p.setPen(QColor(c["fg"]))
        p.drawText(r.adjusted(self.SIDE, 0, -self.GRIP, 0), int(_LEFT), FIELDS[key][0])
        p.setPen(QPen(QColor(c["faint"]), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for dy in (-5, 0, 5):
            p.drawLine(QPointF(right - 18, r.center().y() + dy), QPointF(right, r.center().y() + dy))
