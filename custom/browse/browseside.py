"""Anki's own list in Browse's sidebar scrolls both ways, without drawing all its rows for each step (`scrolling`).

Anki makes the list's one column as wide as the sidebar and ends a long deck or tag with "…". Here the column is as
wide as the widest open row (never narrower than the sidebar), and a finger moves the list both ways (scrolling.py).
Measured again when the rows change or one opens, once for all that happen together. A tap on a row, and the rows drawn
anew, leave the list where it was scrolled to sideways: Qt puts the row's start at the edge, or its middle.

Qt can't know that a style sheet's background is solid, so each step of a scroll drew every row in sight again. Marked
so (scrollpaint.solid does the same for pages), what is drawn already is moved, and only the rows that come into sight
are drawn.

(On a phone the rows are a page instead: sidepage.py. This list is what an iPad has, and the sidebar's Select tool.)
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QEvent, QObject, QPainter, Qt, QTimer

from ..config import on
from ..core import guard, later, patch
from ..input import scrollpaint
from .browsetree import by_page

END = 16  # px after the longest name


def _on() -> bool:
    return on("scrolling")


# --- sideways -------------------------------------------------------------------------------------------------------


@guard.safe(None)
def _fit(view: Any) -> None:
    """The column as wide as its widest row, by what was last measured."""
    head = view.header()
    wide = _on()
    if head.stretchLastSection() == wide:
        if not wide and head.count():
            head.resizeSection(0, view.viewport().width())
        head.setStretchLastSection(not wide)
    if not wide or not head.count():
        return
    want = max(view.viewport().width(), getattr(view, "_kc_widest", 0))
    if head.sectionSize(0) != want:
        head.resizeSection(0, want)


def measure(view: Any) -> None:
    timer = getattr(view, "_kc_measure", None)
    if timer is None:
        timer = view._kc_measure = QTimer(view)  # (the sidebar's own: gone with it)
        timer.setSingleShot(True)
        timer.setInterval(0)
        timer.timeout.connect(lambda: _measure(view))
    if not timer.isActive():
        timer.start()


@guard.safe(None)
def _measure(view: Any) -> None:
    if by_page(view):  # (nobody sees these rows: measured as they are to be seen)
        return
    view._kc_widest = view.sizeHintForColumn(0) + END if _on() and view.model() is not None else 0
    _fit(view)


def _sideways() -> None:
    from aqt.browser.sidebar.tree import SidebarTreeView

    def after(name: str, then: Callable[[Any], None]) -> None:
        @patch.around(SidebarTreeView, name)
        def method(plain: Any, view: Any, *args: Any, **kwargs: Any) -> Any:
            got = plain(view, *args, **kwargs)
            then(view)
            return got

    after("resizeEvent", _fit)
    for name in ("setModel", "_on_expansion", "_on_collapse", "search_for"):
        after(name, measure)

    @patch.around(SidebarTreeView, "scrollTo")
    def scroll_to(plain: Any, view: Any, *args: Any) -> None:
        bar = view.horizontalScrollBar()
        at = bar.value()
        plain(view, *args)
        if _on():
            bar.setValue(at)


# --- its rows are moved, not drawn again ----------------------------------------------------------------------------


class _Solid(QObject):
    """Fills the rows' background, and keeps it marked as filling itself (a style sheet takes the mark away)."""

    KINDS = frozenset((QEvent.Type.StyleChange, QEvent.Type.Polish, QEvent.Type.Show))

    def __init__(self, view: Any) -> None:
        super().__init__(view)
        view.viewport().installEventFilter(self)
        self.mark(view.viewport())

    def mark(self, rows: Any) -> None:
        rows.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, _on() and not scrollpaint.fractional())

    @guard.safe(False)
    def eventFilter(self, rows: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.Paint:
            if rows.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent):
                p = QPainter(rows)
                p.fillRect(evt.rect(), rows.palette().color(rows.backgroundRole()))
                p.end()
        elif kind in self.KINDS:
            self.mark(rows)
        return False


def _solid() -> None:
    from aqt.browser.sidebar.tree import SidebarTreeView

    @patch.around(SidebarTreeView, "__init__")
    def begin(plain: Any, view: Any, *args: Any, **kwargs: Any) -> None:
        plain(view, *args, **kwargs)
        view._kc_solid = _Solid(view)


def install() -> None:
    later.when_imported("aqt.browser.sidebar.tree", "Browse's sidebar scrolls sideways", _sideways)
    later.when_imported("aqt.browser.sidebar.tree", "Browse's sidebar draws only new rows", _solid)
