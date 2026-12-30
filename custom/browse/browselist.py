"""Browse as an iOS list on a narrow screen (`browse_list`; Phone › Cards).

Anki's table is four desktop columns in 15 px text, headers a finger can hardly hit, and a switch beside the search
field that takes a sixth of its width. Under 700 points wide, and on a phone either way round:

- a card is one row: its first column in full, the others under it in grey, each in its own place; a flag, a mark or a
  suspended card is a coloured bar at the row's edge (listrows.py, listplaces.py);
- the head over the list has the same two lines (listhead.py, listnames.py): the first column's name, how many cards
  there are and Sort; under them the other columns' names. A tap on a name sorts by it, a second one turns it round;
- columns that need more than the screen's width move sideways under their names (listslide.py);
- Cards or Notes is in Sort's menu and in ⋯, beside Anki's own menus.

The columns shown, their order and the sort stay Anki's settings, so a wide screen, or the switch turned off, shows the
table as it was (listfit.py). ankiwindows.py calls `attach` as it dresses Browse.
"""

from __future__ import annotations

import sys
from typing import Any

from ..core import guard, patch


@guard.safe(None)
def attach(browser: Any) -> None:
    """After ankiwindows has dressed Browse."""
    if getattr(browser, "_kc_list", None) is not None:
        return
    # (these are made of aqt.browser's classes, which are there only once Browse is)
    from .listfit import Fit
    from .listhead import Line
    from .listnames import Names
    from .listsort import fetch_sorted

    view, table = browser.form.tableView, browser.table
    at = _place(view)
    if at is None or not hasattr(table, "_model") or not hasattr(table._model, "get_row"):
        return
    box, n = at
    browser._kc_line = line = Line(browser)
    box.insertWidget(n, line)
    browser._kc_list = fit = Fit(browser, line)
    line.head(Names(fit))
    fetch_sorted(browser)
    view.selectionModel().selectionChanged.connect(fit.count)
    title = getattr(browser, "updateTitle", None)
    if title is not None:

        def update_title() -> None:
            title()
            fit.count()  # (rows that are gone lower Anki's count without a word from Qt)

        browser.updateTitle = update_title
    fit.around_table()
    fit.apply()


def _place(view: Any) -> tuple[Any, int] | None:
    """The box layout that holds the table, and the table's place in it."""
    from aqt.qt import QBoxLayout

    central = view.parentWidget()
    todo = [central.layout() if central is not None else None]
    while todo:
        lay = todo.pop()
        for i in range(lay.count() if lay is not None else 0):
            item = lay.itemAt(i)
            if item.widget() is view:
                return (lay, i) if isinstance(lay, QBoxLayout) else None
            if item.layout() is not None:
                todo.append(item.layout())
    return None


def menu_rows(browser: Any) -> list[Any]:
    """What ⋯ gets above Anki's menus. (Select All is Anki's own, in Edit as well.)"""
    everything = getattr(browser.form, "actionSelectAll", None)
    rows = [everything, None] if everything is not None else []
    fit = getattr(browser, "_kc_list", None)
    if fit is not None and fit.listed:
        from .listsort import choices, modes, sorts

        rows += [("Sort By", sorts(browser)), ("Columns", choices(browser)), *modes(browser), None]
    return rows


def quick_selection(table: Any) -> None:
    """The chosen rows, read off the stretches they were chosen in. Qt's selectedRows asks the model about every cell of
    them, in Python: Select All and then a search stood still for half a second with 40,000 cards."""
    flags = getattr(sys.modules[type(table._model).__module__], "_DEFAULT_FLAGS", None)

    @patch.around(type(table), "_selected")
    def selected(plain: Any, self: Any) -> Any:
        if self._selected_rows is None:
            model = self._model
            last = model.len_columns() - 1
            stretches = list(self._selection_model().selection())
            # (an add-on's own flags, or part of a row chosen: Qt's answer)
            if (
                flags is not None
                and getattr(model.flags, "__func__", None) is flags
                and all(r.left() == 0 and r.right() == last for r in stretches)
            ):
                gone = {item for item, row in model._rows.items() if row.is_disabled}
                rows = dict.fromkeys(n for r in stretches for n in range(r.top(), r.bottom() + 1))
                self._selected_rows = [model.index(n, 0) for n in rows if not gone or model._items[n] not in gone]
        return plain(self)
