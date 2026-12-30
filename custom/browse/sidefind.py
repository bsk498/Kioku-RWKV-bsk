"""What is typed over Browse's sidebar: which rows have it in their names (sidepage.py)."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .siderows import waiting

MOST = 300  # rows shown with what was typed


def plain(text: str) -> str:
    return text.lower().replace("_", " ")


class Found:
    """The names as the engine told of them: a row is made only for those that are shown."""

    def __init__(self, root: Any) -> None:
        self.root = root
        self.names: list[str] = []
        self.up: list[int] = []  # the entry it is in (-1: none)
        self.at: list[int] = []  # which of that one's rows it is
        for n, item in enumerate(root.children):
            self._item(item, -1, n)

    def _add(self, name: str, up: int, at: int) -> int:
        self.names.append(plain(name))
        self.up.append(up)
        self.at.append(at)
        return len(self.names) - 1

    def _item(self, item: Any, up: int, at: int) -> None:
        me = self._add(item.name, up, at)
        if waiting(item):
            self._nodes(item.kc_node.children, me)
        else:
            for n, child in enumerate(item.children):
                self._item(child, me, n)

    def _nodes(self, nodes: Iterable[Any], up: int) -> None:
        for n, node in enumerate(nodes):
            me = self._add(node.name, up, n)
            if node.children:
                self._nodes(node.children, me)

    def item(self, entry: int) -> Any:
        way = []
        while entry >= 0:
            way.append(self.at[entry])
            entry = self.up[entry]
        item = self.root
        for n in reversed(way):
            item = item.children[n]
        return item

    def search(self, words: str) -> tuple[dict[int, list[int]], int]:
        """{an entry: those of its rows to show}, and how many more there are. A row that is shown has the words, or
        something in it does."""
        hits = [n for n, name in enumerate(self.names) if words in name]
        inside: dict[int, list[int]] = {}
        for n in hits[:MOST]:
            while n >= 0 and n not in inside:
                inside[n] = []
                n = self.up[n]
        for n in sorted(inside):
            inside.setdefault(self.up[n], []).append(n)
        return inside, max(0, len(hits) - MOST)
