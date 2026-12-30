"""Browse opens at once, and its cards come in when they are found (`browse_behind`).

Anki searches on the main thread before the window is there: 0.8 to 1.5 s on the phone, in which nothing answers a tap.
The same search runs in the background here, and Anki's own way goes on from there with what it found: its hooks for
add-ons, the card Browse is opened for, "no cards". The cards come no sooner, the window about six times (40,000 notes
on a computer: 55 ms instead of 390).

- Only the search of an opening. Later ones are Anki's, and so is an opening with a search given by whoever opened it.
- It starts one turn of the event loop later: Anki's Statistics opens Browse and searches for something else right away,
  and the first search is never run then.
- Another search, Cards or Notes, or a closed window: what is found late is dropped.
- Something here fails: Anki's own search, at once.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on
from ..core import later, patch

logger = logging.getLogger(__name__)


class _First:
    """The first search of a Browse window."""

    def __init__(self, browser: Any) -> None:
        self.browser = browser
        self.preparing = True  # Anki sets its search up, and is about to run it
        self.running = False
        self.text = ""
        self.chosen: list[tuple[Any, Any]] = []  # the card Browse is opened for, chosen once it is in the list

    def choose_later(self, *args: Any, **kwargs: Any) -> None:
        self.chosen.append((args, kwargs))

    def choose(self) -> None:
        chosen, self.chosen = self.chosen, []
        for args, kwargs in chosen[-1:]:
            self.browser.table.select_single_card(*args, **kwargs)

    def wanted(self) -> bool:
        # (by Anki's own note of the search asked for last, not by the RWKV fork's count of them)
        b = self.browser
        return not b._closeEventHasCleanedUp and self.running and b._lastSearchTxt == self.text

    def begin(self, text: str) -> bool:
        """In the background; False: Anki has to search itself."""
        from aqt.operations import QueryOp
        from aqt.qt import QTimer

        b = self.browser
        model = b.table._model
        state = model._state
        order = model.columns.get(state.sort_column) or model.columns.get("noteCrt")  # (as DataModel._search_inner)
        back = state.sort_backwards
        # (a name that is gone is said here, while Anki can still search itself)
        if order is None or b._closeEventHasCleanedUp or b._lastSearchTxt != text:
            return False
        self.running, self.text = True, text
        b.editor.set_note(None)  # (no empty fields to tap in; the first card brings it back)
        if not b.windowTitle():
            b.setWindowTitle("Browse")

        def start() -> None:
            # (not before the window is made: whoever opened it may search for something else at once)
            if self.wanted():
                op = QueryOp(parent=b, op=lambda _col: state.find_items(text, order, back), success=done)
                op.failure(failed).run_in_background()

        def done(ids: Any) -> None:
            if not self.wanted():
                return
            self.running = False
            if model._state is not state:  # (Cards or Notes was chosen meanwhile, which searched)
                self.choose()
                return
            find = state.find_items
            # Anki's own way from here, add-ons' hooks and all: what it asks the engine for is there already
            state.find_items = lambda s, o, r: ids if (s, r) == (text, back) and o is order else find(s, o, r)
            try:
                b.search()
            finally:
                del state.find_items
            self.choose()

        def failed(_error: Exception) -> None:
            if self.wanted():
                self.running = False
                b.search()  # (which says what is wrong)
                self.choose()

        QTimer.singleShot(0, start)
        return True


def waits(browser: Any) -> bool:
    """Its first search is still running."""
    first = getattr(browser, "_kc_first", None)
    return first is not None and first.running


def _in_browser() -> None:
    from aqt.browser.browser import Browser
    from aqt.browser.table import Table

    @patch.around(Browser, "setupSearch")
    def setup(plain: Any, browser: Any, *args: Any, **kwargs: Any) -> None:
        if not on("browse_behind"):
            plain(browser, *args, **kwargs)
            return
        first = browser._kc_first = _First(browser)
        table = browser.table
        table.select_single_card = first.choose_later
        try:
            plain(browser, *args, **kwargs)
        finally:
            first.preparing = False
            del table.select_single_card
            if not first.running:
                first.choose()

    @patch.around(Table, "search")
    def search(plain: Any, table: Any, text: str) -> None:
        first = getattr(table.browser, "_kc_first", None)
        if first is None:
            plain(table, text)
            return
        if first.preparing:
            try:
                if first.begin(text):
                    return
            except Exception:
                logger.exception("Browse's first search in the background")
        same = first.running and text == first.text
        first.running = False  # (another search: the first one's cards aren't wanted any more)
        plain(table, text)
        if same:  # (the same one in another order: the card is in it)
            first.choose()


def install() -> None:
    later.when_imported("aqt.browser.browser", "Browse opens before its cards are found", _in_browser)
