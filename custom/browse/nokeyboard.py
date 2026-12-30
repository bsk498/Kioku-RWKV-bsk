"""Browse opens without the keyboard (`no_auto_pad`).

Anki puts the cursor in the search field when Browse opens, or is opened again for another card. The list of cards has
it now, and the field takes it with a tap. A deck or tag in the sidebar can be renamed, so Qt takes the whole sidebar
for something to type in, and a tap on one could bring the keyboard up as well: only the field that a rename puts in
the row does.

With the cursor in no field, or still in the search field after a search, Anki's Delete Notes did nothing and said
nothing: it asks for the focus to be in the list, for a keyboard's Delete pressed while typing. On a phone it is picked
in a menu, so the list has it then.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QEvent, QObject, Qt

from ..config import on
from ..core import guard, later, patch


class _NoTyping(QObject):
    """The sidebar itself is nothing to type in."""

    @guard.safe(False)
    def eventFilter(self, _view: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() != QEvent.Type.InputMethodQuery or not on("enabled"):
            return False
        evt.setValue(Qt.InputMethodQuery.ImEnabled, False)
        evt.accept()
        return True


def _sidebar() -> None:
    from aqt.browser.sidebar.tree import SidebarTreeView

    @patch.around(SidebarTreeView, "__init__")
    def begin(plain: Any, view: Any, *args: Any, **kwargs: Any) -> None:
        plain(view, *args, **kwargs)
        view.installEventFilter(_NoTyping(view))


def _window() -> None:
    from aqt.browser.browser import Browser

    def quiet(name: str) -> None:
        @patch.around(Browser, name)
        def method(plain: Any, browser: Any, *args: Any, **kwargs: Any) -> Any:
            if not on("no_auto_pad"):
                return plain(browser, *args, **kwargs)
            search, asked = browser.form.searchEdit, []
            search.setFocus = lambda *_a: asked.append(True)  # (while Anki sets the search up)
            try:
                return plain(browser, *args, **kwargs)
            finally:
                del search.setFocus
                if asked:  # (opened again for no card in particular, the focus stays: a note may be being edited)
                    browser.form.tableView.setFocus()

    quiet("setupSearch")
    quiet("reopen")

    @patch.around(Browser, "delete_selected_notes")
    def delete_selected_notes(plain: Any, browser: Any, *_checked: Any) -> None:
        from ..decks import sidebar

        if on("enabled") and not sidebar.tablet():
            browser.form.tableView.setFocus()
        plain(browser)


def install() -> None:
    later.when_imported("aqt.browser.sidebar.tree", "Browse opens without the keyboard", _sidebar)
    later.when_imported("aqt.browser.browser", "Browse opens without the keyboard", _window)
