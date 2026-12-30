"""Anki's own pages as grouped lists, the way the Phone pages are built: each group a card of rows, the label at the
left, the field, button or switch at the right, hairlines between rows.

Only the layouts change. Every widget Anki's code refers to stays the same object, so Preferences reads and saves them
as ever, and a row shows and hides with the widgets Anki shows and hides.
"""

from __future__ import annotations

import re
from typing import Any

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QEvent,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QObject,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    Qt,
    QTimer,
    QVBoxLayout,
    QWidget,
)

from ..core import guard
from ..core.state import unmarked
from .adoptplan import KEEP_HIDDEN, Row, explanation, plain_label, plan_page, split_row
from .cards import scrolls
from .controls import TapRow, menu_combo, stepper_for
from .fit import FIT_WIDTH, elide, follow_choice, hug, keep_short, readable, row_width, spin_width, stacks
from .look import INSET, NO_LIMIT, ROW_H, STEP_W
from .sheets import polish

_SHOWS = (QEvent.Type.ShowToParent, QEvent.Type.HideToParent)
_MIDDLE, _LEFT, _RIGHT = Qt.AlignmentFlag.AlignVCenter, Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignRight


def adopt_page(page: Any) -> bool:
    """Make a page of Anki's (or an add-on's settings page) a grouped list. False, and the page untouched, when it holds
    something a row can't."""
    outer = page if isinstance(page, QScrollArea) else None
    if outer is not None and outer.widget() is not None:
        # Kioku wraps each tab's page in a scroll area when the window shows, before this runs
        page = outer.widget()
    if page.property("kcAdopted"):
        return True
    holders: list[tuple[QWidget, Row]] = []
    plan = plan_page(page, holders)
    if plan is None:
        return False
    page.kc_plan = plan  # (rows.Form reads the page by it afterwards)
    if outer is None:
        viewport = page.parentWidget()
        holder = viewport.parentWidget() if viewport is not None else None
        outer = holder if isinstance(holder, QScrollArea) else None
    if outer is not None:
        readable(outer, page)
        scrolls(outer, page)
    _Cards(page).fill(plan)
    _keep(page, holders)
    page.setProperty("kcAdopted", True)
    return True


class _Cards:
    """A page's new layout, filled from its plan."""

    def __init__(self, page: QWidget) -> None:
        _take_layout(page)
        self.body = QVBoxLayout(page)
        # 5 at the top: a Phone page's 4, and 1 more as its header centres the text in a line 1 taller
        self.body.setContentsMargins(INSET, 5, INSET, 28)
        self.body.setSpacing(0)

    def fill(self, plan: list[tuple[str, Any]]) -> None:
        loose: list[Row] = []
        for kind, data in plan:
            if kind == "loose":
                loose.append(data)
                continue
            self.loose(loose)
            loose = []
            self.group(*data)
        self.loose(loose)
        self.body.addStretch(1)

    def loose(self, rows: list[Row]) -> None:
        """The rows between two groups: a card of their own, or the page's own notes."""
        if not rows:
            return
        if all(len(row) == 1 and isinstance(row[0], QLabel) for row in rows):
            for row in rows:
                row[0].setWordWrap(True)  # type: ignore[attr-defined]
                row[0].setProperty("kcPageNote", True)
                self.body.addWidget(row[0])
            return
        spacer = QWidget()
        spacer.setFixedHeight(20)
        card = QFrame()
        card.setObjectName("kcCard")
        self.body.addWidget(spacer)
        self.body.addWidget(card)  # (before its rows)
        _fill_card(card, [row for row in rows if not explanation(row)])
        for row in rows:
            if explanation(row):
                self.body.addWidget(_footer(row[0]))
        widgets = {id(w): w for row in rows for w in row}.values()
        if all(w.isHidden() for w in widgets):
            # rows Anki keeps hidden (Syncing's campaign switches): no empty 20 px gap above the next group. Shown with
            # any of them
            spacer.hide()
            card.hide()
            for w in widgets:
                _Follow(w, [spacer, card])

    def group(self, box: QGroupBox, rows: list[Row]) -> None:
        _take_layout(box)
        box.setTitle(unmarked(box.title()))
        controls = [row for row in rows if not explanation(row)]
        notes = [row[0] for row in rows if explanation(row)]
        if controls:
            _fill_card(box, controls)
        else:
            # only notes (Backups' "Note"): iOS has no header over a footer, so they follow the card above
            box.setProperty("kcEmpty", True)
            box.setTitle("")
            empty = QVBoxLayout(box)
            empty.setContentsMargins(0, 0, 0, 0)
            box.setFixedHeight(6)
        self.body.addWidget(box)
        shown = [note for note in notes if not note.isHidden()]  # (one hidden on purpose stays hidden: tidyprefs)
        for note in notes:
            self.body.addWidget(_footer(note))
            note.setVisible(note in shown and not box.isHidden())
        if shown:
            _Follow(box, shown)


def _take_layout(w: QWidget) -> None:
    """Free w of its layout. The widgets in it go along until they are put in a row, and what isn't by the next turn of
    the event loop (spacers, plain holders) is gone."""
    old = w.layout()
    if old is not None:
        holder = QWidget()
        holder.setLayout(old)
        holder.deleteLater()


def _footer(label: Any) -> QLabel:
    label.setWordWrap(True)
    label.setProperty("kcFooter", True)
    label.setProperty("kcExplain", False)
    return label


# --- rows that show and hide with Anki's widgets ------------------------------------------------


class _Follow(QObject):
    """Widgets that show and hide with another."""

    def __init__(self, leader: QWidget, followers: list[QWidget]) -> None:
        super().__init__(leader)
        self.followers = followers
        leader.installEventFilter(self)

    @guard.safe(False)
    def eventFilter(self, _obj: QObject | None, evt: QEvent | None) -> bool:
        if evt is not None and evt.type() in _SHOWS:
            shown = evt.type() == QEvent.Type.ShowToParent
            for w in self.followers:
                if not w.property(KEEP_HIDDEN):
                    w.setVisible(shown)
        return False


def _keep(page: QWidget, holders: list[tuple[QWidget, Row]]) -> None:
    """The holders whose widgets are rows now stay alive, off the layout and with no size: Anki's code may show or hide
    one (Filtered Deck's previewDelayWidget), and its rows follow."""
    for holder, members in holders:
        hidden = holder.isHidden()
        holder.setParent(page)
        holder.setFixedSize(0, 0)
        holder.setVisible(not hidden)
        if hidden:
            for w in members:
                w.setVisible(False)
        _Follow(holder, members)


class _Rows(QObject):
    """A card's rows: a row shows while any of its widgets is shown (Anki hides and shows some: Log in and Log out, the
    bar-hiding choices), and the hairline above the first shown row is hidden."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.rows: list[tuple[QWidget, Row, QFrame | None]] = []
        self._pending = False

    def add(self, row: QWidget, members: Row, line: QFrame | None) -> None:
        self.rows.append((row, members, line))
        for w in members:
            w.installEventFilter(self)

    @guard.safe(False)
    def eventFilter(self, _obj: QObject | None, evt: QEvent | None) -> bool:
        if evt is not None and evt.type() in _SHOWS and not self._pending:
            self._pending = True
            QTimer.singleShot(0, self.refresh)
        return False

    def refresh(self) -> None:
        self._pending = False
        shown = []
        for row, members, line in self.rows:
            show = any(not w.isHidden() for w in members)
            row.setVisible(show)
            if line is not None:
                line.setVisible(show and bool(shown))
            if show:
                shown.append(row)
        # the pressed highlight's corners follow the shown rows
        last = len(shown) - 1
        for i, row in enumerate(shown):
            pos = "only" if not last else "first" if i == 0 else "last" if i == last else "middle"
            if row.property("kcPos") != pos:
                row.setProperty("kcPos", pos)
                for w in row.findChildren(QPushButton):
                    if w.property("kcRowAction") or w.objectName() in ("kcNav", "kcAction"):  # (as in page.css)
                        w.setProperty("kcPos", pos)
                        polish(w)


def _fill_card(frame: QWidget, rows: list[Row]) -> None:
    box = QVBoxLayout(frame)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(0)
    tracker = _Rows(frame)
    for widgets in (part for row in rows for part in split_row(row)):
        line = None
        if tracker.rows:
            line = QFrame()
            line.setObjectName("kcSep")
            box.addWidget(line)
        row = TapRow()
        box.addWidget(row)  # (before what is in it: Qt styles a widget anew when it is moved, with all it holds)
        fill_row(row, widgets)
        tracker.add(row, widgets, line)
    tracker.refresh()


# --- one row ------------------------------------------------------------------------------------


def make_row(widgets: Row) -> TapRow:
    return fill_row(TapRow(), widgets)


def fill_row(row: TapRow, widgets: Row) -> TapRow:
    """One of Anki's lines as a row: a note, an action, or a name with its controls beside or under it."""
    row.setProperty("kcRow", True)
    row.setMinimumHeight(ROW_H)
    h = QHBoxLayout(row)
    h.setContentsMargins(INSET, 6, INSET, 6)
    h.setSpacing(10)
    if len(widgets) == 1 and isinstance(widgets[0], QLabel):
        _note(h, widgets[0])
        return row
    if len(widgets) == 1 and isinstance(widgets[0], QPushButton):
        _action(h, widgets[0])
        return row
    rest = list(widgets)
    check = next((w for w in rest if isinstance(w, QCheckBox)), None)
    if check is not None:
        rest.remove(check)
        title = _switch_name(row, check, rest)
    else:
        title = next((w for w in rest if isinstance(w, QLabel)), None)  # (wherever the desktop's layout put it)
        if title is not None:
            rest.remove(title)
    if title is None:
        _nameless(h, rest)
        return row
    _as_name(title)
    if check is not None and rest:
        # a switch with a choice of its own (Hide top bar: when): the choice on a line under the name
        v = QVBoxLayout()
        v.setSpacing(2)
        v.addWidget(title)
        for w in rest:
            v.addWidget(_place(w), 0, _LEFT)
        h.addLayout(v, 1)
        h.addWidget(check, 0, _MIDDLE)
        h.setContentsMargins(INSET, 8, INSET, 8)
        return row
    controls = rest if check is None else [check]
    if stacks(title, controls):
        h.addLayout(_stacked(title, controls), 1)
        h.setContentsMargins(INSET, 10, INSET, 8)
        return row
    h.addWidget(title, 1)
    for edit in _typed(controls):
        if not edit.placeholderText():  # an empty field still shows where to type
            edit.setPlaceholderText(plain_label(title.text()))
    _beside(h, controls)
    return row


def _note(h: QHBoxLayout, label: QLabel) -> None:
    """An explanation: grey text across the row."""
    label.setWordWrap(True)
    label.setProperty("kcExplain", True)
    h.setContentsMargins(INSET, 10, INSET, 10)
    h.addWidget(label, 1)


def _action(h: QHBoxLayout, button: QPushButton) -> None:
    """A button alone: text in the accent across the row."""
    button.setProperty("kcRowAction", True)
    button.setText(button.text().replace("\u2068", "").replace("\u2069", ""))
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    button.setMinimumWidth(0)
    button.setMaximumWidth(NO_LIMIT)
    button.setMinimumHeight(ROW_H)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(button, 1)


def _switch_name(row: TapRow, check: QCheckBox, rest: Row) -> QLabel:
    """A check box becomes a switch at the row's end: its text as the row's name."""
    check.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    title = next((w for w in rest if isinstance(w, QLabel) and getattr(w, "_button", None) is check), None)
    if title is not None:  # Kioku's word-wrapped text for it (a tap on it toggles the box)
        rest.remove(title)
    else:
        title = QLabel(unmarked(check.text()))
        title.setToolTip(check.toolTip())
        check.setProperty("kcText", check.text())  # (rows.Theirs)
        check.setText("")
        row.tap_switch(check)
    if not check.accessibleName():  # (VoiceOver: the name beside it is another widget)
        check.setAccessibleName(title.text())
    return title


def _as_name(title: QLabel) -> None:
    title.setWordWrap(True)
    title.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    title.setText(title.text().rstrip(":").rstrip())
    unbold(title)
    title.setProperty("kcRowLabel", True)
    keep_short(title)


def unbold(label: QLabel) -> None:
    """A row's name in the rows' own weight: Anki's "<b>Find</b>:" and the like (Find and Replace, Export) beside
    regular names everywhere else. Only a name that is bold text and nothing more."""
    bold = re.fullmatch(r"\s*<b>([^<>]*)</b>\s*:?\s*", label.text())
    if bold:
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setText(bold.group(1).strip().rstrip(":").strip())


def _stacked(title: QLabel, controls: Row) -> QVBoxLayout:
    """Controls too wide to sit beside their name, each across the row under it."""
    v = QVBoxLayout()
    v.setSpacing(2)
    v.addWidget(title)
    for w in controls:
        if isinstance(w, QComboBox):
            w.setMaximumWidth(NO_LIMIT)
            follow_choice(w, row_width())
            menu_combo(w)
            w.setProperty("kcStacked", True)
            elide(w)
            v.addWidget(w, 0, _LEFT)
        elif isinstance(w, QPushButton):
            v.addWidget(w, 0, _RIGHT)
        elif isinstance(w, QSpinBox):
            holder = _place(w)
            width = min(spin_width(w), row_width() - STEP_W - 10)
            w.setMinimumWidth(width)
            w.setMaximumWidth(NO_LIMIT)
            w.setProperty(FIT_WIDTH, width)
            v.addWidget(holder, 0, _RIGHT)
        else:
            w.setMinimumWidth(0)
            v.addWidget(_place(w))
            if isinstance(w, QLineEdit):  # its text where the name's starts (Qt keeps 2 px inside a field's edge)
                w.setMaximumWidth(NO_LIMIT)
                w.setAlignment(_LEFT | _MIDDLE)
                w.setProperty("kcStacked", True)
                w.setTextMargins(-2, 0, 0, 0)
    return v


def _nameless(h: QHBoxLayout, controls: Row) -> None:
    """Controls without a name. A button that names its field (Filtered Deck's Search, which opens Browse with it): the
    button at the left, the field across the row. Others at the row's end."""
    button = next((w for w in controls if isinstance(w, QPushButton)), None)
    edit = next((w for w in controls if isinstance(w, QLineEdit)), None)
    if len(controls) == 2 and button is not None and edit is not None:
        fit_field(edit)
        edit.setMaximumWidth(NO_LIMIT)
        if not edit.placeholderText():
            edit.setPlaceholderText(unmarked(button.text()))
        h.addWidget(button, 0, _MIDDLE)
        h.addWidget(edit, 1, _MIDDLE)
        return
    h.addStretch(1)
    _beside(h, controls)


def _beside(h: QHBoxLayout, controls: Row) -> None:
    """Controls at the row's end."""
    for w in controls:
        if isinstance(w, QLabel):
            w.setWordWrap(True)
            w.setProperty("kcRowLabel", True)
        elif isinstance(w, QComboBox) and not w.isEditable():
            hug(w)
        h.addWidget(_place(w), 0, _MIDDLE)


def _typed(controls: Row) -> list[QLineEdit]:
    """The fields a finger types in."""
    lines = [w.lineEdit() if isinstance(w, QComboBox) else w for w in controls]
    return [w for w in lines if isinstance(w, QLineEdit)]


def _place(w: QWidget) -> QWidget:
    """What goes in a row for w: a number comes with its stepper."""
    fit_field(w)
    return stepper_for(w) if isinstance(w, QSpinBox) else w


def fit_field(w: QWidget) -> None:
    """One of Anki's fields at a row's end: as wide as what it shows, its text at the right."""
    end = _RIGHT | _MIDDLE
    if isinstance(w, QSpinBox):
        # the desktop's form pins some (Network timeout: 189 px)
        width = min(spin_width(w), 170)
        w.setMinimumWidth(width)
        w.setMaximumWidth(170)
        w.setProperty(FIT_WIDTH, width)
    elif isinstance(w, QComboBox) and w.isEditable():
        # a field with a history (Find and Replace): room to type in
        w.setMaximumWidth(row_width() - 60)
        w.setMinimumWidth(min(160, row_width() - 60))
        w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        w.setProperty("kcField", True)
        line = w.lineEdit()
        if line is not None:
            line.setAlignment(end)
            line.setProperty("kcField", True)
            line.setFrame(False)
        menu_combo(w)
    elif isinstance(w, QComboBox):
        w.setMaximumWidth(row_width() - 60)
        # (Kioku narrows every combo box to 8 characters when the window shows, unless it has a minimum width)
        follow_choice(w, row_width() - 60)
        menu_combo(w)
    elif isinstance(w, QLineEdit):
        w.setMaximumWidth(220)
        w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        w.setAlignment(end)
        w.setProperty("kcField", True)
        w.setFrame(False)
