"""The list of decks beside the card, on an iPad (sidebar.py): one Qt list painted by hand, in a dock.

Qt's classes are made as this is imported, so sidebar.py imports it when the list is first wanted.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QColor,
    QCursor,
    QDockWidget,
    QFont,
    QLinearGradient,
    QListWidget,
    QListWidgetItem,
    QPainter,
    QPointF,
    QRectF,
    QSize,
    QStyle,
    QStyledItemDelegate,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..bars import accent
from ..config import on
from ..core import guard
from ..core.state import is_night
from ..input import scrolling
from ..ui import look
from . import covers

logger = logging.getLogger(__name__)

WIDTH, ROW = 300, 46
DATA = Qt.ItemDataRole.UserRole
MARGIN, STEP = 8, 18  # a row's shade from the list's edge; a subdeck's step to the right
LINE = 18.5  # each of a long name's two


def lines(name: str, room: float, metrics: Any) -> list[str]:
    """A deck's name in one line, or in two if that is too short for it, broken between words; "…" for what those don't
    hold, and for a word that is wider than the line (web/decks/longnames.js does the same in the deck list)."""

    def cut(text: str) -> str:
        return metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(room))

    if metrics.horizontalAdvance(name) <= room:
        return [name]
    words = re.findall(r"[^\s-]*(?:-+|\s+|$)", name)
    if any(metrics.horizontalAdvance(word.strip()) > room for word in words):
        return [cut(name)]
    first = 1
    while metrics.horizontalAdvance("".join(words[: first + 1]).rstrip()) <= room:
        first += 1
    return ["".join(words[:first]).rstrip(), cut("".join(words[first:]))]


class _Rows(QStyledItemDelegate):
    def __init__(self, decks: Decks) -> None:
        super().__init__(decks)
        self.decks = decks

    def sizeHint(self, _option: Any, _index: Any) -> QSize:  # noqa: N802
        return QSize(WIDTH, ROW)

    @guard.safe(None)
    def paint(self, p: Any, option: Any, index: Any) -> None:
        d, night = index.data(DATA), is_night()
        c = look.palette(night)
        r = QRectF(option.rect).adjusted(MARGIN, 1, -MARGIN, -1)
        here = d["id"] == self.decks.current
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if here or option.state & QStyle.StateFlag.State_Sunken:
            shade = QColor(accent.colour(night)) if here else QColor(127, 127, 127)
            shade.setAlphaF(0.2 if here else 0.15)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(shade)
            p.drawRoundedRect(r, 12, 12)
        x = r.left() + MARGIN + STEP * d["level"]
        if d["kids"]:
            self._chevron(p, x + 6, r.center().y(), QColor(c["sub"]), d["folded"])
        x += 20
        if d["level"] == 0 and on("deck_covers"):
            if d["root"]:
                self._cover(p, QRectF(x, r.center().y() - 13, 26, 26), option.font, d)
            x += 35
        right = self._counts(p, r, option.font, d, night)
        font = QFont(option.font)
        font.setPixelSize(16)
        font.setWeight(QFont.Weight.DemiBold if here else QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(QColor(c["fg"]))
        name = lines(d["name"], right - x, p.fontMetrics())
        for n, text in enumerate(name):
            line = r if len(name) == 1 else QRectF(x, r.center().y() + LINE * (n - 1), right - x, LINE)
            p.drawText(QRectF(x, line.top(), right - x, line.height()), Qt.AlignmentFlag.AlignVCenter, text)
        p.restore()

    def _chevron(self, p: Any, x: float, y: float, colour: Any, folded: bool) -> None:
        p.setPen(colour)
        pen = p.pen()
        pen.setWidthF(1.8)
        p.setPen(pen)
        shape = ((-2, -3.5), (2, 0), (-2, 3.5)) if folded else ((-3.5, -2), (0, 2), (3.5, -2))
        p.drawPolyline([QPointF(x + a, y + b) for a, b in shape])

    def _cover(self, p: Any, tile: Any, plain: Any, d: dict[str, Any]) -> None:
        gradient = QLinearGradient(tile.topLeft(), tile.bottomRight())
        for at, colour in enumerate(covers.cover_colours(*d["root"])):
            gradient.setColorAt(at, QColor(colour))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gradient)
        p.drawRoundedRect(tile, 7.5, 7.5)
        font = QFont(plain)
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.Bold)
        p.setFont(font)
        p.setPen(QColor("#fff"))
        p.drawText(tile, Qt.AlignmentFlag.AlignCenter, covers.initial(d["name"]))

    def _counts(self, p: Any, r: Any, plain: Any, d: dict[str, Any], night: bool) -> float:
        """What is due and what is new, at the right; where they begin."""
        font, right = QFont(plain), r.right() - 10
        font.setPixelSize(14)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        for n, colour in (
            (d["due"], "#3ddc6c" if night else "#12883c"),
            (d["new"], "#5aaeff" if night else "#0a6cff"),
        ):
            if n:
                wide = p.fontMetrics().horizontalAdvance(str(n))
                p.setPen(QColor(colour))
                p.drawText(QRectF(right - wide, r.top(), wide + 1, r.height()), Qt.AlignmentFlag.AlignVCenter, str(n))
                right -= wide + 9
        return right


class Decks(QListWidget):
    """tapped(row, on its arrow) when a deck is tapped."""

    def __init__(self, tapped: Callable[[dict[str, Any], bool], None]) -> None:
        super().__init__()
        self.current = 0  # the deck that is marked
        self.setItemDelegate(_Rows(self))
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAccessibleName("Decks")

        def clicked(item: Any) -> None:
            d, x = item.data(DATA), self.mapFromGlobal(QCursor.pos()).x()
            tapped(d, d["kids"] and 0 <= x < 2 * MARGIN + STEP * d["level"] + 22)

        qconnect(self.itemClicked, clicked)

    def fill(self, rows: list[dict[str, Any]], current: int) -> None:
        come = current != self.current
        self.current = current
        where, here = self.verticalScrollBar().value(), None
        self.clear()
        for d in rows:
            item = QListWidgetItem()
            item.setData(DATA, d)
            item.setData(Qt.ItemDataRole.AccessibleTextRole, f"{d['name']}, {d['due']} due, {d['new']} new")
            self.addItem(item)
            if d["id"] == current:
                here = item
        self.verticalScrollBar().setValue(where)
        if come and here is not None:  # another deck than before: in view, and else the list stays where it is
            self.scrollToItem(here)


class Dock(QDockWidget):
    def __init__(self, tapped: Callable[[dict[str, Any], bool], None]) -> None:
        super().__init__()
        self.setObjectName("kcDecks")
        self.setTitleBarWidget(QWidget())
        self.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        self.box = QWidget()
        self.box.setObjectName("kcSidebar")
        self.box.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.box.setFixedWidth(WIDTH)
        lay = QVBoxLayout(self.box)
        lay.setContentsMargins(0, 0, 1, 0)
        self.decks = Decks(tapped)
        lay.addWidget(self.decks)
        self.setWidget(self.box)
        self.restyle()
        try:
            scrolling.enable(self.decks)
        except Exception:
            logger.exception("the deck sidebar's scrolling")

    def restyle(self) -> None:
        c = look.palette(is_night())
        self.decks.setStyleSheet(
            f"QListWidget {{ background: {c['bg']}; border: none; outline: none; padding: 6px 0; }}"
            " QListWidget::item { border: none; }" + scrolling.THIN_BARS
        )
        self.box.setStyleSheet(f"#kcSidebar {{ background: {c['bg']}; border-right: 1px solid {c['sep']}; }}")
