"""Anki's own pages read as rows.

Anki lays its pages out for a desktop: group boxes holding grids of labels and fields, check boxes with their text
beside the box. Here such a page becomes a plan: its groups and loose rows in their order, each row the widgets of one
line. A page holding anything but SIMPLE widgets (the Experimental tab's web page, an add-on's list or table) has no
plan and is left as it is.

Nothing is moved here. adopt.py makes cards of the plan, settings/rows.py reads its web page's rows from it.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QBoxLayout,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QSpinBox,
    Qt,
    QTextDocumentFragment,
    QWidget,
)

from ..core.state import unmarked
from .fit import row_width, text_width

SIMPLE = (QLabel, QCheckBox, QPushButton, QSpinBox, QComboBox, QLineEdit)
FIELDS = (QSpinBox, QComboBox, QLineEdit)
KEEP_HIDDEN = "kcKeepHidden"  # a widget whose text went elsewhere: not shown when its row is
Row = list[QWidget]


def plan_page(page: QWidget, holders: list[tuple[QWidget, Row]] | None = None) -> list[tuple[str, Any]] | None:
    """What is on the page, in its order: ("group", (the box, its rows)) or ("loose", a row); None for a page this can't
    read. holders gets the plain widgets that only held rows, each with what was in it: Anki may show or hide one."""
    layout = page.layout()
    if layout is None or not _vertical(layout):
        return None
    reader = _Reader([] if holders is None else holders)
    plan: list[tuple[str, Any]] = []
    for i in range(layout.count()):
        parts = reader.parts(layout.itemAt(i))
        if parts is None:
            return None
        plan += parts
    return plan


class _Reader:
    def __init__(self, holders: list[tuple[QWidget, Row]]) -> None:
        self.holders = holders

    def parts(self, item: Any) -> list[tuple[str, Any]] | None:
        """The groups and loose rows of one item of a page's layout; None when there is something else in it."""
        inner = item.layout()
        if inner is not None and _of_rows(inner):
            # a grid of labels and fields at the top of a dialog (Export, Find and Replace): a row each
            before = len(self.holders)
            rows = self.rows(inner)
            if all(_simple(row) for row in rows):
                return [("loose", row) for row in rows]
            del self.holders[before:]
        widgets = _flat(item)  # (nothing: a spacer)
        if widgets and all(isinstance(w, QGroupBox) for w in widgets):  # one, or some side by side
            groups = [(box, self.rows(box.layout()) if box.layout() is not None else []) for box in widgets]
            if not all(rows and all(_simple(row) for row in rows) for _box, rows in groups):
                return None
            return [("group", group) for group in groups]
        if not _simple(widgets):
            return None
        return [("loose", widgets)] if widgets else []

    def rows(self, layout: QLayout) -> list[Row]:
        """The layout's widgets, one list per line, in reading order."""
        if isinstance(layout, QGridLayout):
            rows = self._grid(layout)
        elif isinstance(layout, QFormLayout):
            # (a widget across the whole row is given as the field too, so SpanningRole would find it twice)
            roles = (QFormLayout.ItemRole.LabelRole, QFormLayout.ItemRole.FieldRole)
            cells = [[layout.itemAt(r, role) for role in roles] for r in range(layout.rowCount())]
            rows = [[w for item in line if item is not None for w in _flat(item)] for line in cells]
        else:
            items = [layout.itemAt(i) for i in range(layout.count())]
            if not _vertical(layout):
                rows = [[w for item in items for w in _flat(item)]]
            else:
                rows = [row for item in items for row in self._stacked(item)]
        return [row for row in rows if row]

    def _stacked(self, item: Any) -> list[Row]:
        """The rows of one item of a column."""
        if item.layout() is not None and _of_rows(item.layout()):
            return self.rows(item.layout())
        if _holds_rows(item.widget()):
            return self._held(item.widget())
        return [_flat(item)]

    def _grid(self, layout: QGridLayout) -> list[Row]:
        cells: dict[int, list[tuple[int, QWidget]]] = {}
        nested: dict[int, list[Row]] = {}
        # where each cell was before Kioku stacked the grid for a narrow screen (ankiwindows notes it)
        before = getattr(layout, "_kc_pos", None) or {}
        for i in range(layout.count()):
            item = layout.itemAt(i)
            row, col, _rows, _cols = layout.getItemPosition(i)
            widget = item.widget()
            row, col = before.get(id(item.layout() if widget is None else widget), (row, col))
            if _holds_rows(widget):
                nested.setdefault(row, []).extend(self._held(widget))
            else:
                cells.setdefault(row, []).extend((col, w) for w in _flat(item))
        out: list[Row] = []
        for row in sorted({*cells, *nested}):
            out.append([w for _col, w in sorted(cells.get(row, []), key=lambda cell: cell[0])])
            out += nested.get(row, [])
        return out

    def _held(self, holder: QWidget) -> list[Row]:
        """The rows of a widget that only holds some (Filtered Deck's preview delays)."""
        rows = self.rows(holder.layout())
        self.holders.append((holder, [w for row in rows for w in row]))
        return rows


def _flat(item: Any) -> Row:
    """The widgets of one item, those of a plain holder in place of the holder: Kioku moves a check box's long text into
    one, the box and its text as a label that wraps."""
    widget = item.widget()
    if widget is None:  # (not "if widget": an empty QComboBox is falsy)
        layout = item.layout()
        return [] if layout is None else _all(layout)
    if type(widget) is QWidget and widget.layout() is not None:
        inner = _all(widget.layout())
        if inner and _simple(inner):
            return inner
    return [widget]


def _all(layout: QLayout) -> Row:
    return [w for i in range(layout.count()) for w in _flat(layout.itemAt(i))]


def _simple(widgets: Row) -> bool:
    return all(isinstance(w, SIMPLE) for w in widgets)


def _vertical(layout: QLayout) -> bool:
    return isinstance(layout, QBoxLayout) and layout.direction() in (
        QBoxLayout.Direction.TopToBottom,
        QBoxLayout.Direction.BottomToTop,
    )


def _of_rows(layout: QLayout) -> bool:
    return isinstance(layout, (QGridLayout, QFormLayout)) or _vertical(layout)


def _holds_rows(widget: QWidget | None) -> bool:
    return type(widget) is QWidget and widget.layout() is not None and _of_rows(widget.layout())


# --- what a row says ----------------------------------------------------------------------------


def explanation(row: Row) -> bool:
    """A row that is only text (Anki's notes inside its groups)."""
    return (
        len(row) == 1
        and isinstance(row[0], QLabel)
        and not hasattr(row[0], "_button")  # (Kioku's: the text of a check box)
        and len(row[0].text()) > 40
    )


def split_row(row: Row) -> list[Row]:
    """The rows one line of Anki's becomes: a row each for

    - buttons and nothing else: blue text at the inset, as every action row;
    - a text and a button with a long name, which would squeeze the text onto two lines;
    - [label, field, label, field] (Filtered Deck's "Limit to [1] cards selected by [Oldest seen first]"), the second
      label starting with a capital as a row's title does."""
    if len(row) >= 2 and all(isinstance(w, QPushButton) for w in row):
        return [[w] for w in row]
    text_and_button = len(row) == 2 and isinstance(row[0], QLabel) and isinstance(row[1], QPushButton)
    if text_and_button and text_width(row[1], unmarked(row[1].text())) > row_width() * 0.4:
        return [[row[0]], [row[1]]]
    labels, fields = row[::2], row[1::2]
    if (
        len(row) >= 4
        and len(labels) == len(fields)
        and all(isinstance(w, QLabel) for w in labels)
        and all(isinstance(w, FIELDS) for w in fields)
    ):
        for label in labels[1:]:
            text = label.text()  # type: ignore[attr-defined]
            if text[:1].islower():
                label.setText(text[:1].upper() + text[1:])  # type: ignore[attr-defined]
        return [[label, field] for label, field in zip(labels, fields)]
    return [_with_unit(row)]


def _with_unit(row: Row) -> Row:
    """[label, number, short label]: the last label is the number's unit (Filtered Deck's "Delay for Again [0]
    seconds"). It goes into the number, "0 seconds", as Anki's own suffixes read, and is hidden."""
    if len(row) == 3 and isinstance(row[0], QLabel) and isinstance(row[1], QSpinBox) and isinstance(row[2], QLabel):
        unit = row[2].text().strip()
        if not row[1].suffix() and 0 < len(unit) <= 20:
            row[1].setSuffix(" " + unit)
            row[2].setVisible(False)
            row[2].setProperty(KEEP_HIDDEN, True)
    return row


def plain_label(text: str) -> str:
    """A label's text as a field's placeholder: plain, without the colon (Find and Replace's labels are rich text,
    "<b>Find</b>:")."""
    rich = Qt.mightBeRichText(text)
    text = QTextDocumentFragment.fromHtml(text).toPlainText() if rich else unmarked(text)
    return text.strip().rstrip(":").strip()
