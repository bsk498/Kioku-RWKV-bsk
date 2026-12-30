"""List or table: Browse's view by its width (browselist.py).

Nothing of Anki's is replaced: the same table, model and selection. To Qt the list has one column, wide enough for all
of them, and a painter of its own; Anki's widths are put away meanwhile (`sizes`) and come back with the table.
Whatever Anki saves or restores of the table's layout goes by those, never by the list's one wide column.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QEvent,
    QGuiApplication,
    QObject,
    QSignalBlocker,
    QStandardItemModel,
    Qt,
    QTimer,
)

from ..config import on
from ..core import guard
from ..input import scrollpaint
from ..ui import textsize
from .listplaces import Places
from .listrows import ROW, Rows
from .listslide import Slide

NARROW = 700
TABLE_ROW = 40
# the window's own page colour behind the rows, as Mail's list; no row panel under them
SHEET = (
    "QTableView { background: transparent; selection-background-color: transparent; }"
    " QTableView::item, QTableView::item:selected { background: transparent; }"
    " QScrollBar:vertical { width: 7px; margin: 0; }"
)


def _phone() -> bool:
    """A phone has the list on its side too, where it gets all the width while the card part is away (several cards
    chosen, or none found): as a table then, its rows would have another height, and so another place."""
    screen = QGuiApplication.primaryScreen()
    return screen is not None and min(screen.size().width(), screen.size().height()) < NARROW


class Fit(QObject):
    """List or table, by the view's width; the first column as wide as the view."""

    def __init__(self, browser: Any, line: Any) -> None:
        view = browser.form.tableView
        super().__init__(view)
        self.browser, self.view, self.line, self.head = browser, view, line, view.horizontalHeader()
        self.listed: bool | None = None
        self.sizes: Any = None  # the table's own widths, while this is the list
        self.waiting = False
        self.top = ""  # another order was asked for ("asked"), and is there ("there")
        self.places = Places(browser, view)
        self.table_rows, self.list_rows = view.itemDelegate(), Rows(self)
        self.slide = Slide(self)
        view.installEventFilter(self)
        # (methods, not lambdas, which would hold the window for good)
        view.model().modelReset.connect(self.anew)
        self.head.sectionCountChanged.connect(self.later)
        self.head.sectionMoved.connect(self.later)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() == QEvent.Type.Resize:
            self.later()
        return False

    def later(self, *_a: Any) -> None:
        if not self.waiting:
            self.waiting = True
            QTimer.singleShot(0, self.apply)

    @guard.safe(None)
    def anew(self, *_a: Any) -> None:
        """Other cards, or the same in another order. (No row is asked for yet: Anki may be between Cards and Notes.)"""
        self.places.anew()
        if self.top:
            self.top = "there"
        self.later()

    def from_top(self) -> None:
        """The next order begins with its first card in sight."""
        self.top = "asked"

    @guard.safe(None)
    def count(self, *_a: Any) -> None:
        if self.listed:
            self.line.show_state(self.places.first)

    @guard.safe(None)
    def apply(self) -> None:
        self.waiting = False
        try:
            listed = on("browse_list") and (self.view.width() < NARROW or _phone())
        except RuntimeError:  # closed
            return
        other = listed != self.listed
        if other:
            self.switch(listed)
        to_top = self.top == "there"
        if listed and self.head.count():
            self.lay(self.view.viewport().width())
            if to_top:
                self.view.scrollToTop()
        if other and not to_top:
            self.chosen()
        if to_top:
            self.top = ""
        self.count()

    def chosen(self) -> None:
        """The rows have another height, and so has the list: the chosen one in sight again. (Anki went to the card
        Browse is opened for before there was a list: about 15 rows further down in it.)"""
        at, across = self.view.currentIndex(), self.view.horizontalScrollBar()
        if at.isValid():
            x = across.value()
            # (by the first column in sight: Qt goes to none that is hidden)
            self.view.scrollTo(at.siblingAtColumn(self.head.logicalIndex(0)), self.view.ScrollHint.PositionAtCenter)
            across.setValue(x)

    # --- the list ---------------------------------------------------------------------------------------------------

    def lay(self, width: int) -> None:
        """The columns in their places. To Qt there is one, as wide as all of them (the bar across has what is over)."""
        head, places, slide = self.head, self.places, self.slide
        if whole(head):
            head.resizeSection(head.logicalIndex(0), width - 1)  # (the view hears of it below)
        was = places.sorted_by()
        seen = was is not None and slide.sees(was)
        new = places.make(width)
        first = head.logicalIndex(0)
        for i in range(head.count()):
            if head.isSectionHidden(i) != (i != first):
                head.setSectionHidden(i, i != first)
        if head.sectionSize(first) != width + places.over:
            head.setSectionResizeMode(first, head.ResizeMode.Interactive)
            head.resizeSection(first, width + places.over)
        if not new:
            return
        slide.go(slide.x)
        now = places.sorted_by()
        if now is not None and (seen or was is None or was.key != now.key):  # (in sight, it stays there as others grow)
            slide.show(now)
        slide.shown()

    def switch(self, listed: bool) -> None:
        view, head = self.view, self.head
        if listed:
            whole(head)
            self.sizes = head.saveState()
        view.setItemDelegate(self.list_rows if listed else self.table_rows)
        head.setVisible(not listed)
        view.setProperty("kcList", listed)
        view.setAlternatingRowColors(not listed)
        view.setStyleSheet(SHEET if listed else "")
        view.style().unpolish(view)
        view.style().polish(view)
        (scrollpaint.solid if listed else scrollpaint.not_solid)(view.viewport())  # (a scroll draws only new rows)
        view.verticalHeader().setDefaultSectionSize(textsize.px(ROW) if listed else TABLE_ROW)
        bar = Qt.ScrollBarPolicy.ScrollBarAlwaysOff if listed else Qt.ScrollBarPolicy.ScrollBarAsNeeded
        view.setHorizontalScrollBarPolicy(bar)
        self.line.setVisible(listed)
        cards_or_notes = getattr(self.browser, "_switch", None)
        if cards_or_notes is not None:
            cards_or_notes.setVisible(not listed)
        table = self.browser.table
        if not listed and self.listed and self.sizes is not None:
            own(head, self.sizes)
            table._set_column_sizes()
            table._set_sort_indicator()
        self.listed = listed
        table._model.mark_cache_stale()  # (a row has the column it is sorted by only here)

    # --- what Anki does with the table -----------------------------------------------------------------------------

    def around_table(self) -> None:
        """Anki's own functions of this window's table, as they are to be while it is the list."""
        table = self.browser.table
        save, restore, go = table._save_header, table._restore_header, table._move_current_to_row

        def save_header() -> None:
            if not self.listed or self.sizes is None:
                save()
                return
            with QSignalBlocker(self.head):
                now = self.head.saveState()
                own(self.head, self.sizes)
                save()
                self.head.restoreState(now)

        def restore_header() -> None:
            # Cards and Notes keep a layout each: the one just put back is the one to keep. (With none saved yet, Anki
            # goes on with the table's, so not with the list's one wide column.)
            if self.listed and self.sizes is not None:
                own(self.head, self.sizes)
            restore()
            if self.listed:
                own(self.head, None)
                self.sizes = self.head.saveState()

        def move_current_to_row(row: int) -> None:
            go(row)
            if self.listed:  # (Qt goes to Anki's first column, hidden in the list when another was put before it)
                self.view.scrollTo(table._model.index(row, self.head.logicalIndex(0)))

        table._save_header, table._restore_header = save_header, restore_header
        table._move_current_to_row = move_current_to_row


# --- the table's header ---------------------------------------------------------------------------------------------


def own(head: Any, sizes: Any) -> None:
    """The table's own widths (None: as they are), all its columns in sight.

    Quietly: Qt puts back the sort arrow of that time as well, which Anki took for a tap on that column and sorted by
    it."""
    with QSignalBlocker(head):
        if sizes is not None and not head.restoreState(sizes):  # (no list's one wide column in the table)
            for i in range(head.count()):
                head.setSectionHidden(i, False)
                head.resizeSection(i, head.defaultSectionSize())
        for i in range(head.count()):
            if head.isSectionHidden(i):
                head.setSectionHidden(i, False)
        whole(head)


def whole(head: Any) -> bool:
    """Widths saved with fewer or more columns than there are now (one was turned on or off since, here or on another
    device): Qt then has a header shorter than its columns together, finds no card under a finger beyond that and moves
    nothing sideways, or one with columns that don't exist. It is built anew, with the widths and the order it has.
    True: it had to be."""
    model = head.model()
    n = min(head.count(), model.columnCount())
    sizes = [head.sectionSize(i) for i in range(head.count())]
    if head.count() == model.columnCount() and head.length() == sum(sizes):
        return False
    hidden = [head.isSectionHidden(i) for i in range(n)]
    order = [i for i in (head.logicalIndex(v) for v in range(head.count())) if 0 <= i < n]
    chosen = head.selectionModel()
    with QSignalBlocker(head):
        none = QStandardItemModel()
        head.setModel(none)
        head.setModel(model)
        head.setSelectionModel(chosen)
        for v, i in enumerate(order):
            head.moveSection(head.visualIndex(i), v)
        for i in range(n):
            if sizes[i]:
                head.resizeSection(i, sizes[i])
            if hidden[i]:
                head.setSectionHidden(i, True)
    return True
