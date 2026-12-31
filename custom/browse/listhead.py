"""The head over Browse's list (browselist.py), with the rows' two lines: the first column's name, "2,341 cards" and
Sort; under them the other columns' names (listnames.py)."""

from __future__ import annotations

from typing import Any

from aqt.qt import QHBoxLayout, QLabel, QPoint, QPushButton, QSizePolicy, Qt, QVBoxLayout, QWidget

from ..core.state import is_night
from ..ui import look, menus
from .browseopen import counts, waits
from .choosing import chooses
from .listplaces import LEFT
from .listsort import choices, label, modes, sort_by, sort_key, sorts

HIGH = 34
END = 6  # points, right of Sort
APART = 8


class Line(QWidget):
    def __init__(self, browser: Any) -> None:
        super().__init__()
        self.browser = browser
        self.names: Any = None
        self.box = QVBoxLayout(self)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        box = QHBoxLayout()
        box.setContentsMargins(LEFT, 0, END, 0)
        box.setSpacing(APART)
        self.first, self.text, self.sort = QPushButton(), QLabel(), QPushButton("Sort")
        for button in (self.first, self.sort):
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # (Anki's Delete only acts with the focus in the list)
            button.setFixedHeight(HIGH)
        self.text.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.text.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)  # (it makes way)
        box.addWidget(self.first)
        box.addWidget(self.text, 1)
        box.addWidget(self.sort)
        self.box.addLayout(box)
        self.first.clicked.connect(self.by_first)
        self.sort.clicked.connect(self.menu)
        self.restyle()

    def head(self, names: Any) -> None:
        self.names = names
        self.box.addWidget(names)
        self.setFixedHeight(HIGH + names.height())

    def restyle(self) -> None:
        c = look.palette(is_night())  # (sizes as they are: textsize.py scales a sheet's)
        self.text.setStyleSheet(f"color: {c['sub']}; font-size: 13px; background: transparent;")
        plain = f"background: transparent; border: none; min-height: {HIGH}px;"
        self.sort.setStyleSheet(
            f"QPushButton {{ color: {c['accent']}; font-size: 15px; padding: 0 10px; {plain} }}"
            f" QPushButton:pressed {{ color: {c['sub']}; }}"
        )
        self.first.setStyleSheet(
            f"QPushButton {{ color: {c['sub']}; font-size: 12px; font-weight: 500; padding: 0; text-align: left;"
            f' {plain} }} QPushButton[kcBy="true"] {{ color: {c["accent"]}; }}'
        )
        if self.names is not None:
            self.names.update()

    # --- tapped -----------------------------------------------------------------------------------------------------

    def _to_list(self) -> None:
        """The focus into the list: with it in the search field, the keyboard goes."""
        self.browser.form.tableView.setFocus()

    def menu(self) -> None:
        self._to_list()
        b = self.browser
        at = self.sort.mapToGlobal(QPoint(self.sort.width(), self.sort.height()))
        menus.show(self, [*modes(b), ("Columns", choices(b)), None, *sorts(b)], at, align_right=True)

    def by_first(self) -> None:
        self._to_list()
        sort_by(self.browser, self.browser._kc_list.places.first)

    # --- said -------------------------------------------------------------------------------------------------------

    def show_state(self, first: str) -> None:
        """How many cards, and what they are sorted by; `first` is the first column's key."""
        table = self.browser.table
        by = sort_key(table)
        name = label(table, first)
        if name != self.first.text():
            self.first.setText(name)
        if bool(self.first.property("kcBy")) != (by == first):
            self.first.setProperty("kcBy", by == first)
            self.first.style().unpolish(self.first)
            self.first.style().polish(self.first)
        text = self._count()
        if text != self.text.text():
            self.text.setText(text)
        self.sort.setAccessibleName(f"Sort, now by {label(table, by)[:-2]}")
        if self.names is not None:
            self.names.update()

    def _count(self) -> str:
        """In as many words as there is room for."""
        n, picked, notes = counts(self.browser)
        if not n and waits(self.browser):  # (not found yet: no "0 cards")
            return ""
        kind = "note" if notes else "card"
        says = [f"{n:,} {kind}{'' if n == 1 else 's'}", f"{n:,}"]
        if picked > 1 and not chooses(self.browser):  # (said over the buttons)
            says = [f"{says[0]}, {picked:,} selected", f"{picked:,} selected", f"{picked:,}"]
        beside = self.first.sizeHint().width() + self.sort.sizeHint().width() + LEFT + END + 2 * APART
        wide = self.text.fontMetrics().horizontalAdvance
        return next((s for s in says if wide(s) < self.width() - beside), says[-1])
