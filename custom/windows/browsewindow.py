"""Browse: its menu bar folded into a round ⋯ in the title bar, the Sidebar button as its symbol beside Back, the search
box as a search field, and the table in tall rows of 15 px type with its columns within the screen's width."""

from __future__ import annotations

import logging
from typing import Any

from aqt.qt import QApplication, QEvent, QObject, QPoint, QPushButton, QTimer

from ..core import guard, patch
from ..core.start import run
from ..core.state import anki_text, is_night, unmarked
from ..ui import look, menus, navbar
from . import parts, sheet

logger = logging.getLogger(__name__)

TABLE_PX = 15  # the rows' type (sheet.extra's kcTable rule)
MIN_COLUMN = 64


def window(b: Any) -> None:
    from ..browse import browselist

    _fold_menu(b)
    b.form.searchEdit.setProperty("kcSearch", True)
    parts.search_field(b.form.searchEdit.lineEdit())
    b.form.searchEdit.lineEdit().setFrame(False)
    _search_box(b)
    page = b.centralWidget().layout() if b.centralWidget() is not None else None
    if page is not None:
        m = page.contentsMargins()
        page.setContentsMargins(look.INSET, m.top(), look.INSET, m.bottom())
    table = b.form.tableView
    table.setProperty("kcTable", True)
    parts.repolish(table)  # (the window has its style sheet by now)
    table.setShowGrid(False)
    table.verticalHeader().setDefaultSectionSize(40)
    table.verticalHeader().setMinimumSectionSize(32)
    if getattr(table, "_kc_columns", None) is None:
        table._kc_columns = _Columns(table)
    browselist.quick_selection(b.table)
    browselist.attach(b)


def restyle(b: Any) -> None:
    """The theme changed."""
    _search_box(b)
    line = getattr(b, "_kc_line", None)  # (browselist's)
    if line is not None:
        line.restyle()
        b.form.tableView.viewport().update()


def _search_box(b: Any) -> None:
    b.form.searchEdit.setStyleSheet(sheet.search_box(is_night()))
    parts.placeholder(b.form.searchEdit.lineEdit())


def _fold_menu(b: Any) -> None:
    bar, title = b.menuBar(), parts.title_bar(b)
    if bar is None or not bar.actions() or title is None:
        return
    tops = [a for a in bar.actions() if a.menu() is not None and a.isVisible()]
    for a in tops:
        b.addActions(a.menu().actions())  # (their shortcuts work with the bar hidden)
    bar.setVisible(False)

    def more() -> None:
        from ..browse import browselist

        button = b._kc_more
        at = button.mapToGlobal(QPoint(button.width(), button.height()))
        menus.show(button, browselist.menu_rows(b) + [a for a in tops if a.isVisible()], at, align_right=True)

    right = getattr(title, "_right", None)
    for button in right.findChildren(QPushButton) if right is not None else ():
        if unmarked(button.text()) == anki_text("browsing_sidebar", "Sidebar"):
            parts.glass(button, "sidebar", button.text())
            if not b.isRightToLeft():  # (on the side the sidebar comes from)
                navbar.to_left(title, button)
    b._kc_more = parts.title_action(b, "More", more, symbol="more")


# --- the table --------------------------------------------------------------------------------------


class _Columns(QObject):
    """Browse's columns within the table's width, when they are a little wider: Anki's 100 px each and the last at its
    50 least are 2 px over on a 393-point phone, and a sideways scroll bar takes a row's room. Seen to after Qt's
    layout, when the table's width changes, and when a column is shown or hidden, which makes Anki restore its
    widths."""

    def __init__(self, table: Any) -> None:
        super().__init__(table)
        self.table = table
        table.installEventFilter(self)
        table.horizontalHeader().sectionCountChanged.connect(self.later)  # (a method: Qt doesn't keep a lambda)
        self.later()

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() == QEvent.Type.Resize:
            self.later()
        return False

    def later(self, *_counts: Any) -> None:
        QTimer.singleShot(0, self.fit)

    def fit(self) -> None:
        """The columns before the last, which takes what is left, shrink alike, to MIN_COLUMN at the least; with more
        than fit so, the table scrolls sideways."""
        table = self.table
        if table.property("kcList"):  # (browselist's one column, as wide as the view)
            return
        header = table.horizontalHeader()
        columns = [header.logicalIndex(i) for i in range(header.count())]
        others = [i for i in columns if not header.isSectionHidden(i)][:-1]
        total = sum(header.sectionSize(i) for i in others)
        over = total + header.minimumSectionSize() - table.viewport().width()
        if over <= 0 or total <= 0:
            return
        sizes = [int(header.sectionSize(i) * (total - over) / total) for i in others]
        if min(sizes) >= MIN_COLUMN:
            for i, size in zip(others, sizes, strict=True):
                header.resizeSection(i, size)


def _type_of_cells() -> None:
    """Sort Field, Question and Answer in the table's type when the note type names no browser font (Cards › Options ›
    Browser Appearance): Anki's own default, 12 px Arial, makes a row's main text its smallest."""
    from aqt.browser import table

    family = ""

    @patch.around(table.CellRow, "__init__")
    def init(plain: Any, self: Any, cells: Any, color: Any, font: Any, size: Any, *more: Any, **named: Any) -> None:
        nonlocal family
        plain(self, cells, color, font, size, *more, **named)
        if not parts.active():
            return
        if not font:
            family = family or QApplication.font().family()
            self.font_name = family
        if not size or size <= 0:
            self.font_size = TABLE_PX


def _one_sheet() -> None:
    """Kioku puts a rule of its own on Browse as the window shows, and the kit's sheet comes just after: both in one go,
    as Qt styles each widget of the window again for every sheet set on it."""
    import kioku.windows as windows

    adapt = windows.ADAPTERS["Browser"]  # (a table's entry, not a name: nothing for patch.around)

    def adapted(b: Any, bar: Any) -> None:
        if not parts.active():
            return adapt(b, bar)
        put = b.setStyleSheet
        b.setStyleSheet = lambda rules: put(rules + sheet.extra(is_night()))
        try:
            adapt(b, bar)
        finally:
            del b.setStyleSheet

    windows.ADAPTERS["Browser"] = adapted


def style(b: Any) -> None:
    """The kit's rules after Anki's and Kioku's own (the sidebar's edge), which stay."""
    night = is_night()
    own = b.property("kcOwnStyle")
    if own is None:
        own = b.styleSheet().replace(sheet.extra(night), "")  # (_one_sheet's; an add-on's may follow it)
        b.setProperty("kcOwnStyle", own)
    if b.styleSheet() != own + sheet.extra(night):
        b.setStyleSheet(own + sheet.extra(night))


def install() -> None:
    run("Browse (the rows' type)", _type_of_cells)
    run("Browse (its style sheets in one go)", _one_sheet)
