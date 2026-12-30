"""Browse's sidebar without the wait (`web_sidebar`; General › Redesigned Parts › Fast Sidebar in Browse).

Loading. Anki builds all rows at every opening of the sidebar, also when nothing has changed. Here a row's own rows are
made when something asks for them (siderows.py), and the tree is made once, a moment after Browse has opened, and anew
when Anki asks for that or the collection has changed since. The rows it had stay on the screen meanwhile (sidetree.py).
On a phone held upright the cards and the editor keep their size beside the open sidebar (beside.py).

Scrolling. The rows are a web page that iOS scrolls (sidepage.py). Anki's own list stays behind it, unseen, with the
same rows open and the same one chosen: its menu and all that the menu does work on that, as they always did. It is
what is seen with the sidebar's Select tool (several rows at once, dragging), on an iPad, where cards are dragged onto
its decks (carddrag.py), and when the page fails.

This module is loaded with the kit; the others, which name Anki's classes as they load, with Anki's own sidebar.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import later


def wanted() -> bool:
    return on("web_sidebar")


def side_of(view: Any) -> Any:
    """The sidetree.Side of one of Anki's sidebar lists; None: it is as Anki made it."""
    return getattr(view, "_kc_sidebar", None)


def by_page(view: Any) -> bool:
    """The page is what is seen of this list."""
    side = side_of(view)
    return side is not None and side.page is not None and side.page.on()


def _rows() -> None:
    from . import siderows

    siderows.patch_model()


def _tree() -> None:
    from . import sidetree

    sidetree.patch_tree()


def _window() -> None:
    from . import beside

    beside.patch_browser()


def install() -> None:
    later.when_imported("aqt.browser.sidebar.model", "Browse's sidebar without the wait (its rows)", _rows)
    later.when_imported("aqt.browser.sidebar.tree", "Browse's sidebar without the wait", _tree)
    later.when_imported("aqt.browser.browser", "Browse's sidebar without the wait (its window)", _window)
