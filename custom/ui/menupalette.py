"""Choices side by side in one row of a menu, a symbol each, as the palette of an iOS menu: a card's flags where it is
held down (review/cardhold.py). The one in use stands on a grey field, as a held row does; a tap closes the menu and
runs the choice, as on any row.

It is a widget in the menu, and that has two limits. VoiceOver goes through a menu by its rows and never reaches what
stands inside one, and a menu with a widget in it can't be drawn whole and moved under the finger
(menupanel.whole_list). So a Palette is also a list: with VoiceOver on, and on a screen too low for the whole menu, it
is one row that opens it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aqt.qt import (
    QAbstractButton,
    QColor,
    QHBoxLayout,
    QPainter,
    QRectF,
    QSize,
    QSizePolicy,
    Qt,
    QWidgetAction,
    qconnect,
)

from ..core.state import is_night
from . import a11y, menuplace, symbols
from .dropdown import Holder
from .look import SHADOW, menu_palette
from .menupanel import MARGIN

CELL = 44  # a choice's width where there is room, and its height


@dataclass
class Choice:
    name: str
    symbol: str  # symbols.py
    colour: str
    chosen: bool
    run: Callable[[], Any]


@dataclass
class Palette:
    title: str  # as a list
    choices: list[Choice]

    def as_list(self) -> tuple[str, list[Any]]:
        """The same as a row of menus.show."""
        return self.title, [(c.name, c.run, c.chosen, None, (c.colour, c.colour)) for c in self.choices]

    def put(self, menu: Any, picked: Callable[[Callable[[], Any]], None]) -> None:
        """At the end of the menu. picked(run): one was tapped, and the menu is closed."""
        row = Holder()
        box = QHBoxLayout(row)
        box.setContentsMargins(MARGIN, 0, MARGIN, 0)
        box.setSpacing(0)
        width = min(CELL, (menuplace.safe_rect().width() - 2 * SHADOW - 2 * MARGIN) // len(self.choices))
        for choice in self.choices:
            cell = _Cell(choice, width)
            qconnect(cell.clicked, lambda _checked=False, run=choice.run: (menu.close(), picked(run)))
            box.addWidget(cell)
        action = QWidgetAction(menu)
        action.setDefaultWidget(row)
        menu.addAction(action)


def fits(menu: Any) -> bool:
    """A filled menu with a palette in it can be used as it is."""
    if a11y.reading():
        return False
    menu.ensurePolished()
    return bool(menu.sizeHint().height() - 2 * SHADOW <= menuplace.safe_rect().height())


class _Cell(QAbstractButton):
    def __init__(self, choice: Choice, width: int) -> None:
        super().__init__()
        self.choice, self.wide = choice, width
        self.setAccessibleName(choice.name + (", selected" if choice.chosen else ""))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.wide, CELL)

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        middle = QRectF(self.rect()).center()
        if self.choice.chosen or self.isDown():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(menu_palette(is_night())["pressed"]))
            side = min(self.width(), CELL) - 4
            p.drawRoundedRect(QRectF(middle.x() - side / 2, middle.y() - side / 2, side, side), 12, 12)
        half = symbols.SIZE / 2
        symbols.draw(p, self.choice.symbol, middle.x() - half, middle.y() - half, QColor(self.choice.colour))
        p.end()
