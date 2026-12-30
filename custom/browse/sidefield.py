"""The search field over the sidebar's rows, when they are a page (sidepage.py): it looks as iOS's search fields do, and
the page hears whether the keyboard is up for it."""

from __future__ import annotations

from typing import Any

from aqt.qt import QEvent, QGuiApplication, QHBoxLayout, QLineEdit, QObject, QSize

from ..core import guard
from ..core.state import is_night
from ..ui import look
from ..windows import glyphs, parts

KEYBOARD = 336  # points, until iOS has said how high it is


def _keyboard() -> int:
    keys = QGuiApplication.inputMethod()
    height = int(keys.keyboardRectangle().height()) if keys is not None else 0
    return height or KEYBOARD


class Field(QObject):
    def __init__(self, page: Any) -> None:
        super().__init__(page.web)
        self.page, self.edit, self.tools = page, page.view.searchBar, page.view.toolbar
        self.edit.installEventFilter(self)
        self._whole_width(page.view.parentWidget().layout())
        self.glass = self.edit.addAction(glyphs.icon("search", is_night()), QLineEdit.ActionPosition.LeadingPosition)
        self.edit.setClearButtonEnabled(True)
        self.edit.setPlaceholderText("Search")
        self.tools.setIconSize(QSize(22, 22))
        self.dress()

    @guard.safe(False)
    def eventFilter(self, _field: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self.page.js("field", evt.type() == QEvent.Type.FocusIn, _keyboard())
        return False

    def dress(self) -> None:
        """(as the field over the cards: ankiwindows._search_box)"""
        night = is_night()
        c = look.palette(night)
        self.edit.setStyleSheet(
            f"QLineEdit, QLineEdit:focus {{ background: {'#1c1c1e' if night else '#e3e3e8'}; color: {c['fg']};"
            " border: none; border-radius: 18px; min-height: 36px; max-height: 36px; padding: 0 6px 0 4px;"
            f" font-size: 17px; selection-background-color: {c['accent']}; }}"
        )
        parts.placeholder(self.edit)
        self.glass.setIcon(glyphs.icon("search", night))

    def _whole_width(self, grid: Any) -> None:
        """The page goes to the sidebar's edges; the field above it keeps clear of them."""
        row = QHBoxLayout()
        row.setContentsMargins(12, 6, 6, 6)
        row.setSpacing(6)
        for part in (self.edit, self.tools):
            grid.removeWidget(part)
            row.addWidget(part)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addLayout(row, 0, 0, 1, 2)
