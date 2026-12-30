"""Where the columns of Browse's list are (browselist.py): the first above, the others in a line under it.

Text comes first, dates and numbers at the right, each kind in Anki's order. The column the list is sorted by is always
there and stands out: one that isn't among Anki's is added at the end while the list is sorted by it. A column is as
wide as the widest value seen so far; text makes way for the others, and what doesn't fit then is reached sideways
(listslide.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from aqt.browser.table import Columns
from aqt.qt import QFont, QFontMetrics, QRect, Qt

from ..ui import textsize
from .listsort import added, label, sort_key

LEFT, RIGHT, GAP = 16, 14, 14  # points: beside a row's text, and between two columns
LEAST, MOST = 76, 190  # a text column's: no narrower while others move aside for it, no wider unless there is room
KEPT = 500  # values of a column as they are drawn
LOOK, FAR = 12, 16  # rows that are measured: those in sight, and some from all over the list
AT_LEFT = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
AT_RIGHT = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight


@dataclass(slots=True)
class Column:
    key: str
    at: int | None  # its place among a row's cells (None: not one of Anki's, see fetch_sorted)
    name: str
    words: bool  # text, and no date or number
    sorted: bool  # the list is sorted by it
    x: int = 0
    wide: int = 0
    side: Any = field(init=False)
    said: dict[str, str] = field(default_factory=dict)  # its values as they fit

    def __post_init__(self) -> None:
        self.side = AT_LEFT if self.words else AT_RIGHT

    def text(self, row: Any) -> str:
        if row.is_disabled:
            return ""
        if self.at is None:
            of, text = getattr(row, "kc_more", ("", ""))
            text = text if of == self.key else ""
        else:
            text = row.cells[self.at].text if self.at < len(row.cells) else ""
        return text.replace("::", " › ").replace("\n", " ")


def spread(needs: list[tuple[int, bool]], room: int) -> tuple[list[tuple[int, int]], int]:
    """(where each begins, how wide it is), and how much wider than the room they are together. `needs`: each one's
    width, and whether it is text, which makes way for the others down to LEAST and gets what they leave."""
    wide = [w for w, _ in needs]
    words = [i for i, (_, text) in enumerate(needs) if text]
    spare = room - sum(wide) - GAP * (len(wide) - 1)
    if spare > 0 and wide:
        wide[words[-1] if words else 0] += spare
    elif spare < 0:
        give = [max(0, wide[i] - LEAST) for i in words]
        take = min(-spare, sum(give))
        for i, most in zip(words, give):
            wide[i] -= round(take * most / sum(give)) if take else 0
        if take == -spare and words:  # (what rounding left)
            wide[words[0]] += room - sum(wide) - GAP * (len(wide) - 1)
    out, x = [], 0
    for w in wide:
        out.append((x, w))
        x += w + GAP
    return out, max(0, x - GAP - room)


class Places:
    """The columns under the first, for the width there is."""

    def __init__(self, browser: Any, view: Any) -> None:
        self.browser, self.view, self.head = browser, view, view.horizontalHeader()
        self.first = ""  # the first column's key
        self.columns: list[Column] = []
        self.over = 0  # how much wider they are than the list
        self.known: Any = None  # what the places were made for
        self.widest: dict[str, int] = {}  # each column's widest value so far
        self.tight = False  # the row drawn last has a wider one
        self.resets = 0
        self.fonts = [QFont(view.font()) for _ in range(3)]  # a value; the one it is sorted by; a name
        for font, px, weight in zip(self.fonts, (13, 13, 12), (400, 600, 500)):
            font.setPixelSize(textsize.px(px))
            font.setWeight(QFont.Weight(weight))
        self.sizes = [QFontMetrics(font) for font in self.fonts]

    def anew(self) -> None:
        """Other cards."""
        self.resets += 1
        self.widest.clear()

    def sorted_by(self) -> Column | None:
        return next((c for c in self.columns if c.sorted), None)

    def hit(self, x: int) -> Column | None:
        """The column at this place of the list's width."""
        return next((c for c in self.columns if c.x - GAP / 2 <= x < c.x + c.wide + GAP / 2), None)

    # --- made -------------------------------------------------------------------------------------------------------

    def _list(self) -> tuple[str, list[Column]]:
        table = self.browser.table
        model, head = table._model, self.head
        keys = list(table._state.active_columns)
        order = [i for i in (head.logicalIndex(v) for v in range(head.count())) if 0 <= i < len(keys)]
        order += [i for i in range(len(keys)) if i not in order]
        by, more = sort_key(table), added(table)

        def made(key: str, at: int | None) -> Column:
            column = model.columns.get(key)
            words = column is None or column.alignment != Columns.ALIGNMENT_CENTER
            return Column(key, at, label(table, key), words, key == by)

        rest = [made(keys[i], i) for i in order[1:]]
        if more is not None:
            rest.append(made(more, None))
        rest.sort(key=lambda c: not c.words)  # (text first; each kind stays in its order)
        return keys[order[0]] if order else "", rest

    def make(self, width: int) -> bool:
        """The places for a list this wide. True: they are others than before."""
        self.first, columns = self._list()
        whole = (width, self.first, tuple((c.key, c.at, c.name) for c in columns), self.resets)
        if (whole, self.widest) == self.known:
            return False
        rows, needs = self._some_rows(), []
        for c in columns:
            need = max((self._width(c, c.text(row)) for row in rows), default=0)
            need = self.widest[c.key] = max(min(need, MOST) if c.words else need, self.widest.get(c.key, 0))
            needs.append((max(need, self.sizes[2].horizontalAdvance(c.name) + 1), c.words))
        self.known = whole, dict(self.widest)
        places, self.over = spread(needs, width - LEFT - RIGHT)
        for c, (x, wide) in zip(columns, places):
            c.x, c.wide = LEFT + x, wide
        self.columns = columns
        return True

    def _some_rows(self) -> list[Any]:
        model = self.browser.table._model
        if model._block_updates:
            return []
        top, many = max(0, self.view.rowAt(0)), model.len_rows()
        look = [*range(top, min(top + LOOK, many)), *range(0, many, max(1, many // FAR))]
        return [model.get_row(model.index(n, 0)) for n in look]

    def _width(self, column: Column, text: str) -> int:
        return self.sizes[column.sorted].horizontalAdvance(text) + 1

    # --- drawn ------------------------------------------------------------------------------------------------------

    def draw(self, p: Any, row: Any, top: int, high: int, shift: int, colours: tuple[Any, Any]) -> bool:
        """A row's second line. False: a value is wider than any before, and there was no room for it."""
        self.tight = False
        for c in self.columns:
            text = c.text(row)
            if text:
                p.setFont(self.fonts[c.sorted])
                p.setPen(colours[c.sorted])
                p.drawText(QRect(c.x - shift, top, c.wide, high), c.side, c.said.get(text) or self._say(c, text))
        return not self.tight

    def _say(self, c: Column, text: str) -> str:
        """A value as it fits, kept: most are in many rows (decks, days, card types)."""
        said, wide = text, self._width(c, text)
        if wide > c.wide:
            said, need = self._short(c, text), min(wide, MOST) if c.words else wide
            if need > self.widest.get(c.key, 0):
                self.widest[c.key], self.tight = need, True
        if len(c.said) >= KEPT:
            c.said.clear()
        c.said[text] = said
        return said

    def _short(self, c: Column, text: str) -> str:
        """What there is room for: of a deck, its own name before those it is in."""
        if c.key == "deck":
            names = text.split(" › ")
            while len(names) > 1:
                del names[0]
                text = "… " + " › ".join(names)
                if self._width(c, text) <= c.wide:
                    return text
            text = names[0]
        return self.sizes[c.sorted].elidedText(text, Qt.TextElideMode.ElideRight, c.wide)
