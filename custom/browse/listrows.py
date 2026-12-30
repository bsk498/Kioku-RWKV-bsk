"""A row of Browse's list (browselist.py): the first column in full, the others under it in grey, and a coloured bar at
the row's edge for a flag, a mark or a suspended card."""

from __future__ import annotations

from typing import Any

from aqt.qt import QColor, QFont, QRect, QSize, QStyle, QStyledItemDelegate, Qt
from aqt.theme import theme_manager

from ..core.state import is_night
from ..ui import look, textsize
from .listplaces import AT_LEFT, AT_RIGHT, LEFT, RIGHT

ROW = 58
NO_PEN = Qt.PenStyle.NoPen
SELECTED = QStyle.StateFlag.State_Selected
FROM_LEFT = Qt.ClipOperation.IntersectClip
SHORTER = Qt.TextElideMode.ElideRight


class _Colours:
    """What the rows are painted with, asked for once a painting (`Rows.begin`) and not by each row."""

    def __init__(self) -> None:
        night = is_night()
        c = look.palette(night)
        self.text, self.grey, self.line = QColor(c["fg"]), QColor(c["sub"]), QColor(c["sep"])
        self.chosen = QColor(c["accent"])
        self.chosen.setAlpha(46 if night else 30)


class Rows(QStyledItemDelegate):
    """Painted from the row's first cell; those beyond the view's edge paint nothing."""

    def __init__(self, fit: Any) -> None:
        super().__init__(fit.view)
        self.fit = fit
        self.head, self.port = fit.view.horizontalHeader(), fit.view.viewport()
        self.font = QFont(fit.view.font())
        self.font.setPixelSize(textsize.px(16))
        self.font.setWeight(QFont.Weight(500))
        self.begin()

    def begin(self) -> None:
        """The list is about to be painted."""
        self.colours = _Colours()

    def sizeHint(self, _option: Any, _index: Any) -> Any:  # noqa: N802
        return QSize(60, ROW)

    def paint(self, p: Any, option: Any, index: Any) -> None:
        at = index.column()
        if self.head.visualIndex(at) != 0:
            return
        fit, c = self.fit, self.colours
        row = fit.browser.table._model.get_row(index)
        # (the cell is as wide as all its columns are, and moves with them: the row stays)
        r = QRect(0, option.rect.top(), self.port.width(), option.rect.height())
        p.save()
        p.setRenderHint(p.RenderHint.Antialiasing, True)
        if option.state & SELECTED:
            p.setPen(NO_PEN)
            p.setBrush(c.chosen)
            p.drawRoundedRect(r.adjusted(0, 1, 0, -1), 12, 12)
        elif index.row():
            p.fillRect(r.left() + 16, r.top(), r.width() - 30, 1, c.line)
        if row.color:
            p.setPen(NO_PEN)
            p.setBrush(theme_manager.qcolor(row.color))
            p.drawRoundedRect(r.left() + 5, r.top() + 12, 4, r.height() - 24, 2, 2)
        box = r.adjusted(LEFT, 9, -RIGHT, -8)
        line = box.height() // 2
        first = row.cells[at] if at < len(row.cells) else None
        if first is not None:
            p.setFont(self.font)
            p.setPen(c.grey if row.is_disabled else c.text)
            text = p.fontMetrics().elidedText(first.text.replace("\n", " "), SHORTER, box.width())
            side = AT_RIGHT if first.is_rtl else AT_LEFT
            p.drawText(QRect(box.left(), box.top(), box.width(), line), side, text)
        if fit.slide.x:  # (columns moved out to the left end where the text begins)
            p.setClipRect(r.adjusted(LEFT - 4, 0, 0, 0), FROM_LEFT)
        if not fit.places.draw(p, row, box.top() + line, box.height() - line, fit.slide.x, (c.grey, c.text)):
            fit.later()  # (more digits than any before)
        p.restore()
