"""Settings' search where widgets draw Settings: the field over the list, the results in its place, and the names read
off the pages' widgets (settingsearch.py has the rest)."""

from __future__ import annotations

import logging
from typing import Any

from aqt.qt import (
    QAbstractScrollArea,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTimer,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..core.state import is_night
from ..ui import cards
from .settingsearch import Entry, Go, Search, clean, matches, scan

logger = logging.getLogger(__name__)

WAIT_MS = 120  # a pause in typing, before the list is made again


class WidgetSearch(Search):
    def __init__(self, nav: Any, root: Any) -> None:
        from ..windows.glyphs import icon as _icon

        super().__init__(nav)
        self.root = root
        self.field = QLineEdit()
        self.field.setObjectName("kcSearch")
        self.field.setPlaceholderText("Search")
        self.field.setClearButtonEnabled(True)
        self.field.setAccessibleName("Search settings")
        self.field.addAction(_icon("search", is_night()), QLineEdit.ActionPosition.LeadingPosition)
        self.results = QWidget()
        self.results.setObjectName("kcPageBody")
        self.box = QVBoxLayout(self.results)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.results.setVisible(False)
        holder = QWidget()
        holder.setObjectName("kcPageBody")
        h = QVBoxLayout(holder)
        h.setContentsMargins(0, 6, 0, 4)
        h.addWidget(self.field)
        at = 1 if root.large is not None else 0
        root.layout.insertWidget(at, holder)
        root.layout.insertWidget(at + 1, self.results)
        self.first_other = at + 2
        self.timer = QTimer(self.field)
        self.timer.setSingleShot(True)
        self.timer.setInterval(WAIT_MS)
        qconnect(self.timer.timeout, self.show)
        qconnect(self.field.textChanged, lambda _t: self.timer.start())
        self.card: Any = None
        self.shown: list[Entry] = []

    # --- the results ---------------------------------------------------------------------------------------

    def _others(self) -> list[Any]:
        """The list itself, which the results take the place of."""
        layout = self.root.layout
        found = (layout.itemAt(i).widget() for i in range(self.first_other, layout.count()))
        return [w for w in found if w is not None]

    def show(self) -> None:
        query = self.field.text().strip()
        for w in self._others():
            w.setVisible(not query)
        self.results.setVisible(bool(query))
        while self.box.count():
            item = self.box.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        self.shown = matches(self.index(), query) if query else []
        if self.shown:
            space = QLabel("")
            space.setFixedHeight(10)
            self.box.addWidget(space)
            self.card = cards.Card()
            for e in self.shown:
                self.card.nav(e.title, (lambda e=e: self._go(e)), subtitle=" › ".join(e.path))
            self.box.addWidget(self.card.frame)
        elif query:
            none = QLabel("No Results")
            none.setObjectName("kcNote")
            none.setProperty("kcNoResults", True)
            self.box.addWidget(none)

    def _go(self, entry: Entry) -> None:
        self.field.clearFocus()  # (the keyboard goes down)
        try:
            entry.go()
        except Exception:
            logger.exception("open a search result")

    # --- the names -----------------------------------------------------------------------------------------

    def _own_page(self, page: Any, title: str, go: Go) -> list[Entry]:
        return scan(page, title, go)

    def _kit_page(self, page: Any, path: list[str], go: Go) -> list[Entry]:
        out: list[Entry] = []
        group = ""
        layout = page.layout
        for w in (layout.itemAt(i).widget() for i in range(layout.count())):
            if isinstance(w, QLabel) and w.objectName() == "kcSection":
                group = clean(w.text())
            elif w is not None and w.property("kcAdopted"):  # (Anki's page on the kit's)
                out += scan(w, path[0], go)
            elif isinstance(w, QFrame) and w.objectName() == "kcCard":
                named = [(_row_name(row), row) for row in w.findChildren(QWidget) if not row.isHidden()]
                out += [Entry(name, [*path, group], go(row)) for name, row in named if name]
        return out


def _row_name(row: Any) -> str:
    """What a row of cards.Card says it is. "": it isn't one."""
    kind = row.objectName()
    if kind == "kcRow":
        labels = [lb for lb in row.findChildren(QLabel) if lb.text() and lb.objectName() != "kcValue"]
        return clean(labels[0].text()) if labels else ""
    if not isinstance(row, QPushButton):
        return ""
    if kind == "kcAction":
        return clean(row.text())
    if kind != "kcNav":
        return ""
    title = getattr(row, "title", "")
    if isinstance(title, str) and title:
        return clean(title)
    for lb in row.findChildren(QLabel):
        if lb.text() and lb.objectName() != "kcValue" and not lb.property("kcSubtitle"):
            return clean(lb.property("kcFull") or lb.text())  # (controls.ElidedLabel keeps all of it)
    return ""


# --- a result shown -----------------------------------------------------------------------------------------------


def reveal(widget: Any) -> None:
    """Scroll widget's row into view in its page and light it up briefly."""

    def run() -> None:
        try:
            row = _row_of(widget)
            area = row.parentWidget()
            while area is not None and not isinstance(area, QScrollArea):
                area = area.parentWidget()
            if area is not None:
                area.ensureWidgetVisible(row, 0, 96)
            _flash(row, True)
            QTimer.singleShot(1400, lambda: _flash(row, None))
        except RuntimeError:  # the widget went away (a page made again)
            pass
        except Exception:
            logger.exception("show a search result")

    # after the page is shown and Anki's page made a list (tabpages.adopt)
    QTimer.singleShot(160, run)


def _row_of(w: Any) -> Any:
    node = w
    while node is not None and not isinstance(node, QAbstractScrollArea):
        if node.objectName() in ("kcRow", "kcNav", "kcAction") or node.property("kcRow"):
            return node
        node = node.parentWidget()
    return w


def _flash(row: Any, on: bool | None) -> None:
    try:
        row.setProperty("kcFlash", on)
        row.style().unpolish(row)
        row.style().polish(row)
        row.update()
    except RuntimeError:
        pass
