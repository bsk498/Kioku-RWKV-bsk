"""The rows of Browse's sidebar, each made when something first asks for it (browsetree.py).

Anki makes a row for every tag and deck there is, each with its search and its own function for opening it: 25,000 tags
took 150 to 290 ms, in which nothing else in Kioku runs. Here a tag's or deck's own rows are made when they are asked
for (`Row`): the ones in open rows, and what a search, a menu or a tap needs. What the engine told of the others is
kept as it came.

Loaded with Anki's own sidebar, not before.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from anki.collection import SearchNode
from anki.decks import DeckCollapseScope, DeckId
from aqt.browser.sidebar.item import SidebarItem, SidebarItemType
from aqt.browser.sidebar.model import SidebarModel
from aqt.operations.deck import set_deck_collapsed
from aqt.operations.tag import set_tag_collapsed
from aqt.qt import QModelIndex

from ..core import patch

NO_ROW = QModelIndex()  # (Qt's own answer to whose rows: the model's)


class Kind:
    """How Anki makes a row out of what the engine tells of a tag or a deck (SidebarTreeView._tag_tree, _deck_tree)."""

    type: SidebarItemType

    def __init__(self, view: Any, saving: Callable[[Any], None]) -> None:
        self.view, self.saving = view, saving  # saving: runs the operation that keeps a row open or closed

    def icon(self, node: Any) -> str:
        raise NotImplementedError

    def id(self, node: Any) -> int:
        raise NotImplementedError

    def search(self, name: str) -> SearchNode:
        raise NotImplementedError

    def save(self, node: Any, name: str, opened: bool) -> None:
        raise NotImplementedError

    def holds(self, node: Any, name: str, item: Any) -> bool:
        """Whether this is the item's row, or the item's is somewhere in it."""
        raise NotImplementedError


class Tags(Kind):
    type = SidebarItemType.TAG

    def icon(self, node: Any) -> str:
        return "icons:tag-outline.svg"

    def id(self, node: Any) -> int:
        return 0

    def search(self, name: str) -> SearchNode:
        return SearchNode(tag=name)

    def save(self, node: Any, name: str, opened: bool) -> None:
        self.saving(set_tag_collapsed(parent=self.view, tag=name, collapsed=not opened))

    def holds(self, node: Any, name: str, item: Any) -> bool:
        return item.full_name == name or item.full_name.startswith(name + "::")


class Decks(Kind):
    type = SidebarItemType.DECK

    def icon(self, node: Any) -> str:
        return "icons:book-cog-outline.svg" if node.filtered else "icons:book-outline.svg"

    def id(self, node: Any) -> int:
        return node.deck_id

    def search(self, name: str) -> SearchNode:
        return SearchNode(deck=name)

    def save(self, node: Any, name: str, opened: bool) -> None:
        did, scope = DeckId(node.deck_id), DeckCollapseScope.BROWSER
        self.saving(set_deck_collapsed(parent=self.view, deck_id=did, collapsed=not opened, scope=scope))

    def holds(self, node: Any, name: str, item: Any) -> bool:
        return node.deck_id == item.id or any(self.holds(n, "", item) for n in node.children)


class Row(SidebarItem):
    """Anki's row, with what costs most left until it is asked for."""

    def __init__(self, kind: Kind, node: Any, head: str) -> None:
        super().__init__(
            name=node.name,
            icon=kind.icon(node),
            expanded=not node.collapsed,
            item_type=kind.type,
            id=kind.id(node),
            name_prefix=head,
        )
        self.kc_kind, self.kc_node = kind, node
        self.kc_name = self.full_name  # (a rename changes full_name at once)
        self.kc_waiting = bool(node.children)

    @property  # type: ignore[override]
    def children(self) -> list:
        if self.__dict__.get("kc_waiting"):
            self.kc_waiting = False
            hang(self, self.kc_node.children, self.kc_name + "::", self.kc_kind)
        return self.kc_children

    @children.setter
    def children(self, value: list) -> None:
        self.kc_children = value

    @property  # type: ignore[override]
    def search_node(self) -> Any:
        if self.kc_search is None:
            self.kc_search = self.kc_kind.search(self.kc_name)
        return self.kc_search

    @search_node.setter
    def search_node(self, value: Any) -> None:
        self.kc_search = value

    @property  # type: ignore[override]
    def on_expanded(self) -> Callable[[bool], None]:
        return lambda opened: self.kc_kind.save(self.kc_node, self.kc_name, opened)

    @on_expanded.setter
    def on_expanded(self, _value: Any) -> None:
        pass


def hang(parent: Any, nodes: Iterable[Any], head: str, kind: Kind) -> None:
    rows = parent.children
    for node in nodes:
        row = Row(kind, node, head)
        row._parent_item, row._row_in_parent = parent, len(rows)
        rows.append(row)


def waiting(item: Any) -> bool:
    """It has rows that nobody has asked for yet."""
    return bool(getattr(item, "kc_waiting", False))


def has_rows(item: Any) -> bool:
    return waiting(item) or bool(item.children)


def locate(parent: Any, wanted: Any) -> Any:
    """The row of a new tree that stands for the same thing. Only what leads to it is made."""
    for item in parent.children:
        if waiting(item) and not (
            item.item_type == wanted.item_type and item.kc_kind.holds(item.kc_node, item.kc_name, wanted)
        ):
            continue
        if wanted.has_same_id(item):
            return item
        found = locate(item, wanted)
        if found is not None:
            return found
    return None


def patch_model() -> None:
    """Anki's model asks a row that waits for nothing but whether it has rows."""

    @patch.around(SidebarModel, "_cache_rows")
    def cache_rows(_plain: Any, model: Any, node: Any) -> None:
        for n, item in enumerate(node.children):
            item._row_in_parent = n
            if not waiting(item):
                model._cache_rows(item)

    @patch.around(SidebarModel, "hasChildren")
    def has_children(_plain: Any, model: Any, parent: Any = NO_ROW) -> bool:
        """(Qt asks this for each row it lays out. Its own way counts the row's rows, which made them)"""
        return has_rows(parent.internalPointer() if parent.isValid() else model.root)
