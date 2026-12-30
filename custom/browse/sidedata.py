"""The sidebar's rows as its page gets them (sidepage.py): each a number, flags, an icon and a name."""

from __future__ import annotations

import json
import logging
from typing import Any

from aqt.browser.sidebar.item import SidebarItemType

from ..core.state import is_night
from ..ui import look
from .sidelook import HAS, OPEN, SEARCHES, TOP, drawing
from .siderows import has_rows

logger = logging.getLogger(__name__)


def as_json(value: Any) -> str:
    return json.dumps(value, separators=(",", ":"))


def _outermost(item: Any) -> bool:
    above = item._parent_item
    return above is None or above._parent_item is None


class Rows:
    def __init__(self) -> None:
        self.items: dict[int, Any] = {}  # a number: its row in the tree there is now
        self._numbers: dict[Any, int] = {}  # a row keeps its number as long as the window is open
        self._icons: dict[Any, int] = {}
        self._styles: list[str] = []  # an icon's drawing, by its number
        self._known = 0  # so many of them the page has

    def another_tree(self) -> None:
        self.items.clear()

    def number(self, item: Any) -> int:
        kind = item.item_type
        if kind == SidebarItemType.DECK:
            key: Any = (kind, item.id)
        elif kind == SidebarItemType.TAG:
            key = (kind, item.full_name)
        else:
            key = (kind, item.id, item.full_name, 0 if _outermost(item) else self.number(item._parent_item))
        while True:
            n = self._numbers.setdefault(key, len(self._numbers) + 1)
            if self.items.setdefault(n, item) is item:
                return n
            key = (key, "again")  # (an add-on's rows can be the same twice)

    def one(self, item: Any, opened: bool) -> list:
        flags = (
            (HAS if has_rows(item) else 0)
            | (OPEN if opened else 0)
            | (TOP if _outermost(item) else 0)
            | (SEARCHES if item.search_node is not None else 0)
        )
        return [self.number(item), flags, self._icon(item), item.name]

    def within(self, item: Any) -> list:
        """The rows in one, with those in the open ones."""
        out = []
        for child in item.children:
            opened = child.expanded and has_rows(child)
            row = self.one(child, opened)
            if opened:
                row.append(self.within(child))
            out.append(row)
        return out

    # their icons: each once, in a style of the page's

    def _icon(self, item: Any) -> int:
        icon = item.icon
        if not icon:
            return -1
        top = _outermost(item)
        key = (icon, top) if isinstance(icon, str) else (icon.path, as_json(icon.color))
        n = self._icons.get(key)
        if n is None:
            n, night = len(self._icons), is_night()
            self._icons[key] = n
            style = ""
            try:
                colour = look.palette(night)["accent" if top else "sub"]
                style = f".i{n}{{background-image:{drawing(icon, night, colour)}}}"
            except Exception:
                logger.exception("an icon of the sidebar")
            self._styles.append(style)
        return n

    def drawn_anew(self) -> None:
        """Another theme: none of the drawings is right any more."""
        self._icons.clear()
        self._styles.clear()
        self._known = 0

    def styles(self, new_only: bool = True) -> str | None:
        """All the drawings, for the page to have; None: it has them (`new_only`)."""
        if new_only and self._known == len(self._styles):
            return None
        self._known = len(self._styles)
        return "".join(self._styles)
