"""Note Types, and a note type's Fields: lists whose rows open their actions in a menu (Rename, Delete, Cards, add-ons'
buttons…), Add in the title bar, a field's options as grouped rows under the list."""

from __future__ import annotations

from typing import Any

from aqt.qt import QDialogButtonBox, QLabel, Qt, QVBoxLayout, QWidget, qconnect

from ..core.state import anki_text
from ..ui import cards, controls, look
from . import parts, rowlist
from .parts import plain


def note_types(dlg: Any) -> None:
    f, layout = dlg.form, dlg.layout()
    add_name, delete_name = anki_text("actions_add", "Add"), anki_text("actions_delete", "Delete")
    add: tuple[str, Any] | None = None
    actions: list[rowlist.Action] = []
    for button in f.buttonBox.buttons():
        if f.buttonBox.buttonRole(button) != QDialogButtonBox.ButtonRole.ActionRole:
            continue
        name = plain(button.text())
        if name == add_name and add is None:
            add = name, button.click
        else:
            actions.append((name, button.click, name == delete_name))
    rowlist.with_actions(dlg, f.modelsList, actions, add)
    f.buttonBox.hide()
    parts.in_column(f.modelsList, 1)
    if layout is not None:
        layout.setContentsMargins(look.INSET, 12, look.INSET, 12)


def fields(dlg: Any) -> None:
    f, layout = dlg.form, dlg.layout()
    buttons = ((f.fieldRename, False), (f.fieldPosition, False), (f.fieldDelete, True))
    actions = [(plain(button.text()), button.click, danger) for button, danger in buttons]
    rowlist.with_actions(dlg, f.fieldList, actions, (plain(f.fieldAdd.text()), f.fieldAdd.click))
    for button in (f.fieldRename, f.fieldPosition, f.fieldDelete, f.fieldAdd):
        button.hide()
    _no_width(parts.find_layout(layout, f.fieldAdd))
    f.fieldList.setMinimumHeight(rowlist.ROW * 2)
    beside = parts.find_layout(layout, f.fieldList)
    if beside is not None:
        beside.setAlignment(f.fieldList, Qt.AlignmentFlag.AlignTop)
    if layout is not None:
        _options(f, layout, QWidget(dlg))
    for box in dlg.findChildren(QDialogButtonBox):
        parts.bottom_buttons(box)
        box.setContentsMargins(look.INSET, 4, look.INSET, 6)
        parts.in_column(box)
    if layout is not None:
        m = layout.contentsMargins()
        layout.setContentsMargins(0, m.top(), 0, m.bottom())
    if beside is not None:
        beside.setContentsMargins(look.INSET, 0, look.INSET, 0)


def _no_width(column: Any) -> None:
    """The spacer in a column of hidden buttons takes no room: the list ends where the cards under it do."""
    if column is None:
        return
    for i in range(column.count()):
        spacer = column.itemAt(i).spacerItem()
        if spacer is not None:
            spacer.changeSize(0, 0)
    column.invalidate()


# a field's options, as Anki's form names them; _2 is the grid they sit in
OPTIONS = (
    "label_description",
    "fieldDescription",
    "label_font",
    "fontFamily",
    "fontSize",
    "label_sort",
    "sortField",
    "rtl",
    "plainTextByDefault",
    "collapseByDefault",
    "excludeFromSearch",
)


def _options(f: Any, outer: Any, keep: QWidget) -> None:
    """The chosen field's options: Description, Font and Size in one card, the switches in another. keep holds what the
    page doesn't show: Anki's code still writes to it."""
    keep.hide()
    if not all(hasattr(f, name) for name in OPTIONS):
        return
    kept = QVBoxLayout(keep)
    for label in (f.label_description, f.label_font, f.label_sort):
        kept.addWidget(label)
    page = cards.Page()
    card = page.section("")
    card._add(_over(plain(f.label_description.text()).rstrip(":"), f.fieldDescription))
    f.fontFamily.setMaximumWidth(230)
    card.value(plain(f.label_font.text()).rstrip(":"), f.fontFamily)
    card.value("Size", controls.stepper_for(f.fontSize))
    options = page.section(plain(f.label_sort.text()).rstrip(":"))
    sort = options.check(plain(f.sortField.text()), f.sortField.isChecked(), f.sortField.click)
    qconnect(f.sortField.toggled, sort.kc_tick)
    f.sortField.setParent(keep)
    for check in (f.rtl, f.plainTextByDefault, f.collapseByDefault, f.excludeFromSearch):
        name = plain(check.text())
        check.setText("")
        options.value(name, check)
    page.finish()
    grid = getattr(f, "_2", None)
    for i in range(outer.count() if grid is not None else 0):
        if outer.itemAt(i).layout() is grid:
            outer.takeAt(i)
            break
    index = outer.indexOf(f.buttonBox)
    outer.insertWidget(index if index >= 0 else outer.count(), page.scroll, 1)


def _over(name: str, field: Any) -> QWidget:
    """A row with its name over the field."""
    row = QWidget()
    row.setObjectName("kcRow")
    inside = QVBoxLayout(row)
    inside.setContentsMargins(look.INSET, 10, look.INSET, 8)
    inside.setSpacing(4)
    title = QLabel(name)
    title.setProperty("kcRowLabel", True)
    inside.addWidget(title)
    field.setProperty("kcAlertField", True)
    inside.addWidget(field)
    return row
