"""Anki's two windows with a note's editor in them, in the iOS look.

Add: Type and Deck as one card of rows, each opening its chooser, and Add one wide button beside History. Edit: no
Close at the bottom, as Back closes it. The editor itself is left alone here."""

from __future__ import annotations

from typing import Any

from aqt.qt import QFrame, QVBoxLayout

from ..ui import look
from . import choosers, parts


def add_cards(dlg: Any) -> None:
    f = dlg.form
    outer, choices = f.verticalLayout_3, f.horizontalLayout
    index = next((i for i in range(outer.count()) if outer.itemAt(i).layout() is choices), -1)
    if index < 0:
        return
    line = QFrame()
    line.setObjectName("kcSep")
    card = QFrame()
    card.setObjectName("kcCard")
    rows = QVBoxLayout(card)
    rows.setContentsMargins(0, 0, 0, 0)
    rows.setSpacing(0)
    for area in (f.modelArea, f.deckArea):
        choices.removeWidget(area)
    for w in (f.modelArea, line, f.deckArea):
        rows.addWidget(w)
    choosers.row(f.modelArea)
    choosers.row(f.deckArea)
    side = max(0, look.INSET - outer.contentsMargins().left())  # (16 from the screen's edge, with Anki's own margin)
    outer.insertWidget(index, parts.column(card, margins=(side, 6, side, 8)))
    parts.bottom_buttons(f.buttonBox)
    add = getattr(dlg, "addButton", None)
    if add is not None:  # (not one of the roles that say it is the main one)
        parts.wide(f.buttonBox, add)
        add.setProperty("kcPlain", False)
        parts.repolish(add)
    f.buttonBox.setContentsMargins(side, 6, side, 4)
    parts.in_column(f.buttonBox)


def edit_current(dlg: Any) -> None:
    form = getattr(dlg, "form", None)
    for name in ("buttonbox", "buttonBox"):
        box = getattr(dlg, name, None) or getattr(form, name, None)
        if box is not None:
            parts.bottom_buttons(box)
