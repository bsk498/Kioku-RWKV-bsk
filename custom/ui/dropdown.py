"""What the top bar's two drop-downs share (usage/usagepop.py, rwkv/rwkvpop.py): opened under their item of the bar, a
tap on their graphs leaves them open, and their figures stand as tiles, each name over its value."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import aqt
from aqt.qt import QGridLayout, QLabel, QPoint, QWidget

from ..core import guard, uikit
from ..core.state import is_night
from . import look, menuplace

Row = tuple[str, str, int]  # (name, value, 0 plain / 1 amber / 2 red)

TILE = (
    "<span style='font-size:11px;color:{sub}'>{name}</span><br>"
    "<span style='font-size:15px;font-weight:600;color:{colour}'>{text}</span>"
)
LONGEST = {"name": "Time Left", "text": "about 119 min"}  # it can come while the drop-down is open
WARM = {False: ("#a65f00", "#d1201f"), True: ("#ffb340", "#ff7a72")}  # amber and red, by night


class Holder(QWidget):
    """What stands above a drop-down's rows. A tap on it is taken here: the menu under it would treat it as a row's, and
    close. A tap outside the drop-down closes it, as any menu."""

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802
        event.accept()

    def mouseMoveEvent(self, event: Any) -> None:  # noqa: N802
        event.accept()


class Tiles(QWidget):
    """Figures side by side, `across` in a row."""

    def __init__(self, across: int) -> None:
        super().__init__()
        self.setObjectName("kcPopTiles")
        night = is_night()
        pal = look.palette(night)
        self.sub, self.colours = pal["sub"], (pal["fg"], *WARM[night])
        self.across = across
        self.cells: list[QLabel] = []
        self.grid = grid = QGridLayout(self)
        grid.setContentsMargins(18, 5, 10, 4)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        for i in range(across):
            grid.setColumnStretch(i, 1)
        longest = QLabel(TILE.format(sub=self.sub, colour=pal["fg"], **LONGEST))
        grid.setColumnMinimumWidth(across - 1, longest.sizeHint().width())

    def fill(self, rows: list[Row]) -> None:
        """Only a figure that changed is set again."""
        while len(self.cells) < len(rows):
            cell = QLabel()
            cell.setObjectName("kcPopTile")
            self.grid.addWidget(cell, *divmod(len(self.cells), self.across))
            self.cells.append(cell)
        for cell, (name, text, level) in zip(self.cells, rows):
            words = TILE.format(sub=self.sub, name=name, colour=self.colours[max(0, min(2, level))], text=text)
            if cell.text() != words:
                cell.setText(words)
        for i, cell in enumerate(self.cells):
            cell.setVisible(i < len(rows))

    def needed(self) -> int:
        """The width its words need."""
        self.grid.activate()
        return self.grid.sizeHint().width()


def tiles(box: Any, across: int = 2) -> Callable[[list[Row]], None]:
    """Tiles at the end of this layout; returns what fills them in."""
    made = Tiles(across)
    box.addWidget(made)
    return made.fill


def under(anchor: str, menu: Callable[[], Any], opened: Callable[[QPoint], None] | None = None) -> None:
    """A drop-down under an item of the top bar, its panel in line with the item's left edge. menu() gives it, and
    opened() is told where, once the page has said where the item is."""
    web = aqt.mw.toolbarWeb

    @guard.safe()
    def place(rect: Any) -> None:
        from ..core import pagescale

        left, inner = rect if isinstance(rect, list) and len(rect) == 2 else (0, 0)
        x = max(pagescale.page_to_qt(left, inner, web) - 8, int(uikit._safe_margins()[0]) + 8)
        at = web.mapToGlobal(QPoint(x, web.height() + 4))
        now = menu()
        if opened is not None:
            opened(at)
        now.popup(menuplace.place(now, at))

    web.evalWithCallback(
        f"(function () {{ var e = document.getElementById({anchor!r});"
        " return e && [e.getBoundingClientRect().left, window.innerWidth || 0]; })()",
        place,
    )


def drop(kept: list[Any]) -> None:
    """Forget the drop-down kept in this list of one. Closed first if it is open (the phone went dark under it), so that
    its aboutToHide stops what it started: a deleted menu never sends it."""
    menu, kept[0] = kept[0], None
    if menu is None:
        return
    try:
        if menu.isVisible():
            menu.hide()
        menu.deleteLater()
    except RuntimeError:  # (deleted with its window)
        pass
