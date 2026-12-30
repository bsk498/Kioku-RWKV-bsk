"""Anki's and Kioku's lists drawn as iOS's: tall rows in 17 px type, hairlines between them, a tick or a chevron at the
right, no frame, no scroll bar (a drag scrolls), and the card no taller than its rows."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NamedTuple

from aqt.qt import (
    QAbstractItemView,
    QColor,
    QFont,
    QFontMetrics,
    QFrame,
    QObject,
    QPoint,
    QPointF,
    QRect,
    QScroller,
    QSize,
    QStyledItemDelegate,
    Qt,
    QTimer,
    qconnect,
)

from ..core.state import is_night
from ..input import flicks
from ..ui import look as ui_look  # (look, here, is what puts it on a list)
from ..ui import menus, pictures, textsize
from . import parts

ROW = ui_look.ROW_H
ROW_TWO = 60  # with a second line
_MIDDLE = Qt.AlignmentFlag.AlignVCenter
_LEFT = _MIDDLE | Qt.AlignmentFlag.AlignLeft
_RIGHT = _MIDDLE | Qt.AlignmentFlag.AlignRight


class Row(NamedTuple):
    """What one row says."""

    name: str
    detail: str = ""  # at the right, in grey
    above: str = ""  # in small grey type under the name
    mark: str = ""  # at the far right: the picture of this name (ui/pictures.py)
    danger: bool = False  # the detail in red


class RowPainter(QStyledItemDelegate):
    """Draws a list's rows; a subclass says what is in each (row)."""

    mark_gap = 12
    line_end = 0  # how far from the card's right edge the hairline stops

    def row(self, index: Any) -> Row:
        raise NotImplementedError

    def sizeHint(self, option: Any, _index: Any) -> QSize:  # noqa: N802
        return QSize(max(0, option.rect.width()), ROW)

    def paint(self, p: Any, option: Any, index: Any) -> None:
        night = is_night()
        c, r, row = ui_look.palette(night), option.rect, self.row(index)
        p.save()
        left, right = r.left() + ui_look.INSET, r.right() - ui_look.INSET
        if row.mark:
            mark = pictures.pixmap(row.mark, night)
            size = mark.deviceIndependentSize()
            p.drawPixmap(QPointF(right - size.width(), r.top() + (r.height() - size.height()) // 2), mark)
            right -= int(size.width()) + self.mark_gap
        font = QFont(option.font)
        font.setPixelSize(textsize.px(17))
        metrics = QFontMetrics(font)
        p.setFont(font)
        if row.detail:
            # (4 more than its width: elided at just its width it can still lose a letter, to rounding)
            width = min(metrics.horizontalAdvance(row.detail) + 4, r.width() // 2 - ui_look.INSET)
            p.setPen(QColor(c["danger"] if row.danger else c["sub"]))
            shown = metrics.elidedText(row.detail, Qt.TextElideMode.ElideRight, width)
            p.drawText(QRect(right - width, r.top(), width, r.height()), _RIGHT, shown)
            right -= width + 12
        width = max(0, right - left)
        name = QRect(left, r.top() + 8, width, 24) if row.above else QRect(left, r.top(), width, r.height())
        p.setPen(QColor(c["fg"]))
        p.drawText(name, _LEFT, metrics.elidedText(row.name, Qt.TextElideMode.ElideRight, width))
        if row.above:
            font.setPixelSize(textsize.px(13))
            p.setFont(font)
            p.setPen(QColor(c["sub"]))
            shown = QFontMetrics(font).elidedText(row.above, Qt.TextElideMode.ElideMiddle, width)
            p.drawText(QRect(left, r.top() + 32, width, 18), _LEFT, shown)
        if index.row() < index.model().rowCount() - 1:
            p.setPen(QColor(c["sep"]))
            p.drawLine(r.left() + ui_look.INSET, r.bottom(), r.right() - self.line_end, r.bottom())
        p.restore()


class _Names(RowPainter):
    """Rows of names. opens: a chevron on each (a tap opens something), and Note Types' "Name [1204 notes]" with the
    count at the right. Otherwise a tick on the rows that ticked(index) says. split: "A::B::C" is C under A › B."""

    def __init__(self, view: Any, opens: bool, split: bool, ticked: Callable[[Any], bool]) -> None:
        super().__init__(view)
        self.opens, self.split, self.ticked = opens, split, ticked

    def sizeHint(self, option: Any, index: Any) -> QSize:  # noqa: N802
        tall = self.split and "::" in str(index.data() or "")
        return QSize(max(0, option.rect.width()), ROW_TWO if tall else ROW)

    def row(self, index: Any) -> Row:
        name, detail, above = str(index.data() or ""), "", ""
        if self.opens and name.endswith("]") and " [" in name:
            name, detail = name[:-1].rsplit(" [", 1)
        if self.split and "::" in name:
            above, name = name.rsplit("::", 1)
        mark = "chevron" if self.opens else "check" if self.ticked(index) else ""
        return Row(name, detail, above.replace("::", " › "), mark)


def look(
    view: Any, *, opens: bool = False, split: bool = False, current: Callable[[], str | None] | None = None
) -> None:
    """view's rows in this look. Ticked is the row named current(), without it the chosen ones."""

    def ticked(index: Any) -> bool:
        if current is not None:
            return current() == index.data()
        chosen = view.selectionModel()
        return chosen is not None and chosen.isSelected(index)

    bare(view)  # (first: it has Qt lay out every row anew, which asks Python about each once the rows are the kit's)
    view.setItemDelegate(_Names(view, opens, split, ticked))
    view.setProperty("kcList", True)
    view.setUniformItemSizes(not split)
    view.setSpacing(0)
    QScroller.grabGesture(view.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    flicks.coast(view)
    view._kc_height = _Height(view)


def bare(view: Any) -> None:
    """No frame and no scroll bars; a drag moves it by pixels, not rows."""
    view.setFrameShape(QFrame.Shape.NoFrame)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)


class _Height(QObject):
    """A short list as tall as its rows, as iOS's cards end with their last one; a long one scrolls in the space it
    has."""

    def __init__(self, view: Any) -> None:
        super().__init__(view)
        self.view, self.pending = view, False
        model = view.model()
        for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset, model.layoutChanged):
            qconnect(signal, self.later)
        self.fit()

    def later(self, *_more: Any) -> None:
        """(Several of these signals come at once; and one as the view is deleted, which this timer then isn't told
        of.)"""
        if not self.pending:
            self.pending = True
            QTimer.singleShot(0, self.fit)

    def fit(self) -> None:
        self.pending = False
        view, tall = self.view, 0
        for i in range(view.model().rowCount()):
            tall += max(0, view.sizeHintForRow(i))
            if tall > 3000:  # (more than any screen)
                break
        want = max(ROW, tall + 2 * view.frameWidth())
        if view.maximumHeight() != want:
            view.setMaximumHeight(want)


Action = tuple[str, Callable[[], None], bool]  # its name, what it does, whether it deletes


def with_actions(dlg: Any, view: Any, actions: list[Action], add: tuple[str, Callable[[], None]] | None) -> None:
    """A list whose rows open their actions in a menu, what deletes last and in red; Add in the title bar."""
    look(view, opens=True)

    def tapped(item: Any) -> None:
        view.setCurrentItem(item)
        rect = view.visualItemRect(item)
        at = view.viewport().mapToGlobal(QPoint(rect.right() - 16, rect.center().y()))
        rows: list[Any] = [(name, run) for name, run, danger in actions if not danger]
        dangers: list[Any] = [(name, run) for name, run, danger in actions if danger]
        menus.show(view, rows + ([None] + dangers if dangers else []), at, align_right=True)

    qconnect(view.itemClicked, tapped)
    if add is not None:
        parts.title_action(dlg, *add)
