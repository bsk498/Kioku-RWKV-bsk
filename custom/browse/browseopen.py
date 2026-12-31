"""Browse opens at once, and goes on answering while it looks for cards (`browse_behind`).

Anki searches on the main thread: 0.8 to 1.5 s on the phone for all cards, in which nothing answers a tap. Its first
search ran before the window was there. Every search runs in the background here, an opening's and each later one, typed
or tapped in the sidebar, another order, Cards and Notes. Anki's own functions go on from there with what was found
(`finish`): its hooks for add-ons, the card Browse is opened for, the rows that were chosen, "no cards". The cards come
no sooner, the window about six times (40,000 notes on a computer: 55 ms instead of 390), and the longest standstill of
a later search is about 10 ms instead of 160.

- Until then the list is the old one, and rows can be chosen in it: Anki keeps those that are found again. The card of
  a row that is tapped comes with the search's end (`held`): the engine does one thing at a time, and waiting for it
  was the standstill. After SOON a thin line over the list says that it is still looking (looking.py).
- Another search, or a closed window: what is found late is dropped. Another order meanwhile: searched again.
- What Anki or an add-on asks of the list right after a search is about the new cards. A card to be chosen, or all of
  them, waits for the search (MEANWHILE); a question that needs its answer at once (READS), asked before Browse had
  time for anything else, ends the search there and then, on the main thread as before.
- A first search starts one turn of the event loop later, add-ons' hooks included: Anki's Statistics opens Browse and
  searches for something else right away, and the first search is never run then.
- What is done with chosen cards goes by those of the list as it is then: the buttons for it wait for the search as well
  (`searching`, choosebar.py), also while RWKV's values are worked out for one that looks for them.
- Something here fails: Anki's own search, at once.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import guard, later, patch

logger = logging.getLogger(__name__)

# Table's functions that wait for the search that runs
MEANWHILE = ("select_single_card", "select_all", "invert_selection", "clear_selection")
# ...and those that say something about the list, or move in it
READS = (
    "len",
    "len_selection",
    "is_notes_mode",
    "has_current",
    "has_previous",
    "has_next",
    "get_current_card",
    "get_current_note",
    "get_single_selected_card",
    "get_selected_card_ids",
    "get_selected_note_ids",
    "get_card_ids_from_selected_note_ids",
    "to_previous_row",
    "to_next_row",
    "to_first_row",
    "to_last_row",
    "to_row_of_unselected_note",
)


class _Asked:
    """A search, from when it is asked for until its cards are in the list."""

    def __init__(self, browser: Any, text: str, toggles: bool) -> None:
        from aqt.browser.table import SearchContext

        model = browser.table._model
        self.text, self.toggles = text, toggles  # toggles: Cards to Notes, or back
        self.last = browser._lastSearchTxt
        self.state = _other(model) if toggles else model._state
        self.context = SearchContext(search=text, browser=browser)
        # (as DataModel._search_inner, which finds these filled in)
        self.context.order = model.columns.get(self.state.sort_column) or model.columns["noteCrt"]
        self.context.reverse = self.state.sort_backwards
        self.context.addon_metadata = {}
        self.sort = self.sorted_by()
        self.told = False  # add-ons have had their say

    def sorted_by(self) -> tuple[Any, Any]:
        return self.state.sort_column, self.state.sort_backwards

    def find(self) -> Any:
        context = self.context
        return self.state.find_items(context.search, context.order, context.reverse)


def _other(model: Any) -> Any:
    """Anki's state for Notes while Cards are shown, or the other way round."""
    other = model._state.toggle_state()
    # (making it told the engine which columns a row has: the old rows are still the ones shown)
    model.col._backend.set_active_browser_columns(model._state._active_columns)
    return other


class Behind:
    """The searches of a Browse window."""

    def __init__(self, browser: Any, search: Callable[..., None], toggle: Callable[..., None]) -> None:
        self.browser = browser
        self.search, self.toggle = search, toggle  # Anki's own functions of the table
        self.opening = True  # Anki sets its first search up
        self.first = True  # no cards were there yet
        self.asked: _Asked | None = None  # the search that runs
        self.coming: object | None = None  # one for which RWKV's values are worked out first
        self.later: list[Callable[[], Any]] = []  # what was asked of the list meanwhile
        self.held = False  # other rows were chosen meanwhile
        self.sign: Any = None

    # --- asked ------------------------------------------------------------------------------------------------------

    def ask(self, text: str, toggles: bool = False) -> _Asked:
        """The search that is wanted from now on."""
        asked, before = _Asked(self.browser, text, toggles), self.asked
        if before is not None and before.text != text:
            self.later.clear()  # (the same in another order has the card in it)
        self.asked, self.coming = asked, None
        return asked

    def toggling(self) -> bool:
        return self.asked is not None and self.asked.toggles

    def begin(self, asked: _Asked) -> None:
        """In the background. (What an add-on raises goes on to Anki, as ever.)"""
        from aqt.qt import QTimer

        b = self.browser
        if self.first:
            b.editor.set_note(None)  # (no empty fields to tap in; the first card brings it back)
            if not b.windowTitle():
                b.setWindowTitle("Browse")
        if not self.opening:
            try:
                self.tell(asked)
            except Exception:
                self.stop()
                raise
            if asked.context.ids is not None:
                self.finish(asked)
                return
            self.answer_now()
        self.look()
        QTimer.singleShot(0, functools.partial(self.run, asked))

    def tell(self, asked: _Asked) -> None:
        """Add-ons may change the search, or bring the cards themselves."""
        from aqt import gui_hooks

        model = self.browser.table._model
        state = model._state
        asked.told, model._state = True, asked.state
        try:
            gui_hooks.browser_will_search(asked.context)
        finally:
            model._state = state

    def run(self, asked: _Asked) -> None:
        from aqt.operations import QueryOp

        self.answer_later()
        if not self.wanted(asked):
            return
        try:
            if not asked.told:
                self.tell(asked)
            if asked.context.ids is not None:
                self.done(asked, asked.context.ids)
                return
        except Exception as error:
            self.failed(asked, error)
            return
        op = QueryOp(
            parent=self.browser,
            op=lambda _col: asked.find() if self.asked is asked else None,  # (another one came before its turn)
            success=lambda ids: self.done(asked, ids),
        )
        op.failure(lambda error: self.failed(asked, error)).run_in_background()

    def wanted(self, asked: _Asked) -> bool:
        """(By Anki's own note of the search asked for last: RWKV's values may be on their way for another one.)"""
        if self.asked is not asked:
            return False
        b = self.browser
        if b._closeEventHasCleanedUp or not (asked.toggles or b._lastSearchTxt == asked.last):
            self.stop()
            return False
        return True

    # --- found ------------------------------------------------------------------------------------------------------

    def done(self, asked: _Asked, ids: Any) -> None:
        if not self.wanted(asked):
            return
        try:
            if asked.sort != asked.sorted_by():  # turned round meanwhile
                self.begin(self.ask(asked.text, asked.toggles))
                return
            asked.context.ids = ids
            self.finish(asked)
        except Exception as error:
            self.failed(asked, error)

    def finish(self, asked: _Asked) -> None:
        """Anki's own way from here: it saves which rows are chosen, takes the cards, tells add-ons and chooses again.
        It asks neither the engine nor browser_will_search: both have answered."""
        from aqt import gui_hooks

        table = self.browser.table
        model, context, hook = table._model, asked.context, gui_hooks.browser_will_search
        metadata = context.addon_metadata
        self.stop()

        def told(_context: Any) -> None:
            gui_hooks.browser_will_search = hook
            context.addon_metadata = metadata  # (Anki has just emptied it)

        name = "toggle_state" if asked.toggles else "search"
        own = model.__dict__.get(name)
        plain = getattr(model, name)
        setattr(model, name, lambda _context: plain(context))
        gui_hooks.browser_will_search = told
        try:
            self.anki(asked.text, asked.toggles)
        finally:
            gui_hooks.browser_will_search = hook
            model.__dict__.pop(name, None)
            if own is not None:
                setattr(model, name, own)
        self.first = self.held = False
        self.after()

    def anki(self, text: str, toggles: bool) -> None:
        table = self.browser.table
        if toggles:
            self.toggle(table, not table.is_notes_mode(), text)
        else:
            self.search(table, text)

    def failed(self, asked: _Asked, error: Exception) -> None:
        """Said as Anki says it (Browser._search_table, on_table_state_changed); the list stays as it is."""
        from aqt.browser import browser as anki

        b = self.browser
        if b._closeEventHasCleanedUp or self.asked not in (asked, None):
            return
        self.stop()
        if asked.toggles:
            self.switch_back()
            anki.show_exception(parent=b, exception=error)
        else:
            anki.showWarning(str(error))
        self.after()

    def switch_back(self) -> None:
        b = self.browser
        if b._switch.isChecked() != b.table.is_notes_mode():
            b._switch.blockSignals(True)
            b._switch.toggle()
            b._switch.blockSignals(False)

    def stop(self) -> None:
        """No search is wanted any more."""
        self.asked = None
        self.answer_later()
        if self.sign is not None:
            self.sign.gone()
        self.buttons()

    def after(self) -> None:
        """What had to wait for it."""
        if self.held:
            self.held = False
            self.browser.on_all_or_selected_rows_changed()
            self.browser.on_current_row_changed()
        calls, self.later = self.later, []
        for call in calls:
            call()

    # --- meanwhile --------------------------------------------------------------------------------------------------

    def look(self) -> None:
        from .looking import Sign

        if self.sign is None:
            self.sign = Sign(self.browser.form.tableView)
        self.sign.soon()
        self.buttons()

    @guard.safe(None)
    def buttons(self) -> None:
        """Those for chosen cards can be tapped, or can't."""
        from .choosing import of

        choosing = of(self.browser)
        if choosing is not None and choosing.bar is not None:
            choosing.bar.pale()

    def prepares(self, plain: Any, *args: Any, **kwargs: Any) -> Any:
        """Browser's QueryOp before a search by RWKV's values. (If it fails, Anki says so and doesn't search.)"""
        from aqt.browser import browser as anki

        mine = self.coming = object()
        self.buttons()

        def failed(error: Exception) -> None:
            if self.coming is mine:
                self.coming = None
                self.buttons()
            anki.show_exception(parent=self.browser, exception=error)

        return plain(*args, **kwargs).failure(failed)

    def answer_now(self) -> None:
        """For this turn of the event loop."""
        table = self.browser.table
        for name in READS:
            setattr(table, name, functools.partial(self.read, name))

    def answer_later(self) -> None:
        for name in READS:
            self.browser.table.__dict__.pop(name, None)

    def read(self, name: str, *args: Any, **kwargs: Any) -> Any:
        self.answer_later()
        asked = self.asked
        if asked is not None:
            logger.info("searched at once: Table.%s right after a search", name)
            try:
                asked.context.ids = asked.find()
                self.finish(asked)
            except Exception as error:
                self.failed(asked, error)
        return getattr(self.browser.table, name)(*args, **kwargs)


# --- for the rest of the kit ----------------------------------------------------------------------------------------


def _of(browser: Any) -> Behind | None:
    return getattr(browser, "_kc_behind", None)


def waits(browser: Any) -> bool:
    """A search is still running."""
    behind = _of(browser)
    return behind is not None and behind.asked is not None


def searching(browser: Any) -> bool:
    """...or is about to."""
    behind = _of(browser)
    return behind is not None and (behind.asked is not None or behind.coming is not None)


def counts(browser: Any) -> tuple[int, int, bool]:
    """How many rows there are, how many of them are chosen, and whether they are notes, of the list as it is. (The
    table's own functions, asked right after a search, end it on the main thread: `read`.)"""
    table = browser.table
    plain = type(table)
    # (Anki's own number is below nothing after its clear_selection)
    return plain.len(table), max(0, plain.len_selection(table)), plain.is_notes_mode(table)


def notes_wanted(browser: Any) -> bool:
    """Notes are shown, or will be once they are found."""
    behind = _of(browser)
    return bool(browser.table._state.is_notes_mode()) != (behind is not None and behind.toggling())


# --- around Anki's functions ----------------------------------------------------------------------------------------


def _in_browser() -> None:
    from aqt.browser import browser as anki
    from aqt.browser.browser import Browser
    from aqt.browser.table import Table

    from ..review.askonce import instead

    plain_search, plain_toggle = Table.search, Table.toggle_state

    @patch.around(Browser, "setupSearch")
    def setup(plain: Any, browser: Any, *args: Any, **kwargs: Any) -> None:
        if not on("browse_behind"):
            plain(browser, *args, **kwargs)
            return
        behind = browser._kc_behind = Behind(browser, plain_search, plain_toggle)
        try:
            plain(browser, *args, **kwargs)
        finally:
            behind.opening = False

    @patch.around(Browser, "search")
    def browser_search(plain: Any, browser: Any) -> None:
        behind = _of(browser)
        if behind is None:
            plain(browser)
            return
        with instead(anki, "QueryOp", functools.partial(behind.prepares, getattr(anki, "QueryOp", None))):
            plain(browser)

    def ask(behind: Behind, text: str, toggles: bool) -> None:
        try:
            asked = behind.ask(text, toggles)
        except Exception:
            logger.exception("a search of Browse in the background")
            behind.stop()
            behind.anki(text, toggles)
            behind.after()
            return
        behind.begin(asked)

    @patch.around(Table, "search")
    def search(plain: Any, table: Any, text: str) -> None:
        behind = _of(table.browser)
        if behind is None:
            plain(table, text)
            return
        try:
            ask(behind, text, behind.toggling())
        except Exception:
            behind.switch_back()
            raise

    @patch.around(Table, "toggle_state")
    def toggle_state(plain: Any, table: Any, is_notes_mode: bool, last_search: str) -> None:
        behind = _of(table.browser)
        if behind is None:
            plain(table, is_notes_mode, last_search)
            return
        toggles = bool(is_notes_mode) != table._state.is_notes_mode()
        if toggles or behind.toggling():  # (not toggles: turned back before the others were found)
            ask(behind, last_search, toggles)

    def waiting(owner: Any, name: str) -> None:
        @patch.around(owner, name)
        def meanwhile(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
            behind = _of(getattr(self, "browser", self))
            if behind is None or behind.asked is None:
                plain(self, *args, **kwargs)
            else:
                behind.later.append(functools.partial(plain, self, *args, **kwargs))

    for name in MEANWHILE:
        waiting(Table, name)
    waiting(Browser, "onNote")  # (Find Duplicates: a search, and then into its note)

    def holding(name: str) -> None:
        @patch.around(Browser, name)
        def changed(plain: Any, browser: Any, *_more: Any) -> None:
            behind = _of(browser)
            if behind is None or behind.asked is None:
                plain(browser)
            else:
                behind.held = True

    holding("on_all_or_selected_rows_changed")
    holding("on_current_row_changed")


def install() -> None:
    later.when_imported("aqt.browser.browser", "Browse opens before its cards are found", _in_browser)
