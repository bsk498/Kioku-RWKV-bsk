"""Cards are dragged onto a deck in Browse, on an iPad (`card_drag`; Phone › Decks).

With the sidebar beside the table: hold a row until it is picked, then move without letting go. A tag with the number of
cards follows the finger, the deck under it lights up, and letting go moves the cards there (Anki's own Change Deck, so
Undo takes it back). Let go anywhere else and nothing changes. All the picked rows go together.

It is the hold that already picks rows in lists carried on: listtaps.ListTaps calls this. iOS's own drag
sessions don't reach Qt's lists.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import guard
from ..core.state import is_night

ABOVE = 18  # points between the finger and the tag


@dataclass
class _Drag:
    browser: Any
    tag: Any
    deck: int | None = None  # under the finger


_drag: _Drag | None = None


def active() -> bool:
    return _drag is not None


def _browser(view: Any) -> Any:
    """The Browse window whose table this is."""
    w = view.window()
    return w if type(w).__name__ == "Browser" and getattr(getattr(w, "form", None), "tableView", None) is view else None


def _deck_at(browser: Any, pos: Any) -> tuple[int | None, Any]:
    """(deck id, its row) in the sidebar under a point of the screen."""
    from aqt.browser.sidebar.item import SidebarItemType

    side = browser.sidebar
    rows = side.viewport()
    local = rows.mapFromGlobal(pos)
    index = side.indexAt(local) if side.isVisible() and rows.rect().contains(local) else None
    if index is None or not index.isValid():
        return None, None
    item = side.model().item_for_index(index)
    if item.item_type not in (SidebarItemType.DECK, SidebarItemType.DECK_CURRENT) or not item.id:
        return None, None
    return int(item.id), index


def _tag(browser: Any, many: int) -> Any:
    from aqt.qt import QLabel, Qt

    from ..bars import accent

    kind = "note" if browser.table.is_notes_mode() else "card"
    tag = QLabel(f"{many} {kind}{'s' if many != 1 else ''}", browser)
    tag.setObjectName("kcDragTag")
    tag.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    tag.setStyleSheet(
        f"#kcDragTag {{ background: {accent.colour(is_night())}; color: #fff; border-radius: 17px;"
        " padding: 0 15px; font-size: 15px; font-weight: 600; min-height: 34px; max-height: 34px; }"
    )
    tag.adjustSize()
    tag.show()
    tag.raise_()
    return tag


@guard.safe(False)
def begin(view: Any, index: Any) -> bool:
    global _drag
    browser = _browser(view)
    side = getattr(browser, "sidebar", None)
    if browser is None or not on("card_drag") or side is None or not side.isVisible():
        return False
    from aqt.qt import QItemSelectionModel

    model = view.selectionModel()
    if not model.isSelected(index):  # (the hold took it out of the rows picked before: it goes with them)
        model.select(index, QItemSelectionModel.SelectionFlag.Select | QItemSelectionModel.SelectionFlag.Rows)
    _drag = _Drag(browser, _tag(browser, len(model.selectedRows())))
    return True


@guard.safe(None)
def move(pos: Any) -> None:
    from aqt.qt import QPoint

    if _drag is None:
        return
    browser, tag = _drag.browser, _drag.tag
    tag.move(browser.mapFromGlobal(pos) + QPoint(-tag.width() // 2, -tag.height() - ABOVE))
    did, index = _deck_at(browser, pos)
    if did != _drag.deck:
        _drag.deck = did
        side = browser.sidebar
        side.setCurrentIndex(index) if index is not None else side.clearSelection()


@guard.safe(None)
def drop() -> None:
    global _drag
    over, _drag = _drag, None
    if over is None:
        return
    over.tag.hide()
    over.tag.deleteLater()
    if over.deck is None:
        return
    from aqt.operations.card import set_card_deck

    browser = over.browser
    ids = browser.table.get_selected_card_ids()
    if ids:
        set_card_deck(parent=browser, card_ids=ids, deck_id=over.deck).run_in_background(initiator=browser)
