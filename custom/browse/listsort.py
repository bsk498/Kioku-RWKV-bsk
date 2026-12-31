"""What Browse's list is sorted by, and which columns it shows (browselist.py): Anki's own settings.

A tap on a column's name sorts by it, another one turns it round. The list then starts at its top: Anki keeps the chosen
card in sight, in the middle of the list as often as not, where a new order can't be told from the old one.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.browser.table import Columns
from aqt.utils import showInfo, tr

from .browseopen import notes_wanted

MenuRow = tuple[str, Callable[[], Any], bool]  # its text, what it does, whether it is ticked


def sort_key(table: Any) -> str:
    """(Notes that were never sorted have none, and come by the day they were made: DataModel._search_inner.)"""
    key = table._state.sort_column
    return key if key in table._model.columns else "noteCrt"


def added(table: Any) -> str | None:
    """The column it is sorted by, if Anki doesn't show it."""
    key = sort_key(table)
    return None if key in table._state.active_columns or key not in table._model.columns else key


def _sorting(table: Any, column: Any) -> Any:
    return column.sorting_notes if table.is_notes_mode() else column.sorting_cards


def sort_by(browser: Any, key: str) -> None:
    """The same again turns it round."""
    table, fit = browser.table, getattr(browser, "_kc_list", None)
    state, column = table._state, table._model.columns.get(key)
    if column is None or _sorting(table, column) == Columns.SORTING_NONE:
        showInfo(tr.browsing_sorting_on_this_column_is_not(), parent=browser)
        return
    if fit is not None:
        fit.from_top()
    # (a search that waits, or fails: the rows still have the value of the column before)
    table._model.mark_cache_stale()
    if state.sort_column == key:
        state.sort_backwards = not state.sort_backwards
        table._reverse()
    else:
        state.sort_column = key
        state.sort_backwards = _sorting(table, column) == Columns.SORTING_DESCENDING
        browser.search()
    table._set_sort_indicator()
    if fit is not None:
        fit.later()


def label(table: Any, key: str) -> str:
    """A column's name, with an arrow for the one the list is sorted by."""
    column = table._model.columns.get(key)
    name = table._state.column_label(column) if column is not None else key
    return f"{name} {'↓' if table._state.sort_backwards else '↑'}" if key == sort_key(table) else name


# --- as menu rows ---------------------------------------------------------------------------------------------------


def _by_name(rows: list[MenuRow]) -> list[MenuRow]:
    return sorted(rows, key=lambda row: row[0].lower())


def sorts(browser: Any) -> list[MenuRow]:
    """The columns that can be sorted by; the ticked one again turns it round."""
    table = browser.table
    by = sort_key(table)
    return _by_name(
        [
            (table._state.column_label(column), lambda k=key: sort_by(browser, k), key == by)
            for key, column in table._model.columns.items()
            if _sorting(table, column) != Columns.SORTING_NONE
        ]
    )


def modes(browser: Any) -> list[MenuRow]:
    notes = notes_wanted(browser)

    def to(want: bool) -> None:
        if notes_wanted(browser) != want:
            browser._switch.click()

    return [("Show Cards", lambda: to(False), not notes), ("Show Notes", lambda: to(True), notes)]


def choices(browser: Any) -> list[MenuRow]:
    """Anki's columns, the shown ones ticked."""
    table = browser.table
    model, state = table._model, table._state

    def turn(key: str) -> None:
        bar = browser.form.tableView.verticalScrollBar()
        at = bar.value()
        table._save_selection()
        table._on_column_toggled(model.active_column_index(key) is None, key)
        table._restore_selection(table._intersected_selection)
        bar.setValue(at)

    return _by_name(
        [
            (state.column_label(column), lambda k=key: turn(k), model.active_column_index(key) is not None)
            for key, column in model.columns.items()
        ]
    )


# --- the value it is sorted by --------------------------------------------------------------------------------------


def fetch_sorted(browser: Any) -> None:
    """Each row comes with the value of the column it is sorted by, as row.kc_more (which column, its value), when that
    isn't one of Anki's. Only the engine is told of the column: Anki's list of columns is synced, and stays."""
    table = browser.table
    model = table._model
    plain = model._fetch_row_from_backend  # (this window's own, not the class's: nothing for patch.around)

    def fetch(item: Any) -> Any:
        fit = getattr(browser, "_kc_list", None)
        more = added(table) if fit is not None and fit.listed else None
        if more is None:
            return plain(item)
        state, engine = model._state, model.col._backend
        shown = state._active_columns
        # (in the state too, while the row is made: an add-on that fills in its own column looks for its place there)
        state._active_columns = [*shown, more]
        try:
            engine.set_active_browser_columns(state._active_columns)
            row = plain(item)
        finally:
            state._active_columns = shown
            engine.set_active_browser_columns(shown)
        if len(row.cells) > len(shown):
            row.kc_more = more, row.cells[len(shown)].text
            row.cells = row.cells[: len(shown)]
        return row

    model._fetch_row_from_backend = fetch
