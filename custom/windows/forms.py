"""Anki's simple windows, and plain dialogs of add-ons, as grouped lists like Preferences' pages: Export, Find and
Replace, Filtered Deck, Reposition, the sign-ins… A small one stays a card in the middle, of rows (card)."""

from __future__ import annotations

import logging
import re
from typing import Any

from aqt.qt import (
    QAbstractScrollArea,
    QBoxLayout,
    QComboBox,
    QDialogButtonBox,
    QFrame,
    QLabel,
    QLayout,
    QLineEdit,
    QScrollArea,
    QScroller,
    QSizePolicy,
    Qt,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.state import is_night
from ..input import flicks
from ..ui import adopt, look
from . import pagewindows, parts
from .alertpanel import BESIDE

logger = logging.getLogger(__name__)

CARD_BODY = "kcCardBody"


# --- a window that fills the screen -----------------------------------------------------------------


def page(w: Any) -> bool:
    """A dialog of labels, switches, numbers, choices and fields as a page of rows. False: something else, left
    alone."""
    scroll = _scrolling(w)
    if scroll is None or not adopt.adopt_page(scroll):
        return False
    for box in w.findChildren(QDialogButtonBox):
        parts.bottom_buttons(box)
        parts.in_column(box)
        parts.inset_column(box)
    return True


def _scrolling(w: Any) -> Any:
    """The scroll area Kioku put the dialog in, or the same made here for one it left alone. Kioku leaves a dialog
    with a list to lay itself out, and counts a combo box's own pop-up list as one. None: it has a real list, a text
    box, tabs or a web page."""
    import kioku.windows as windows

    name = getattr(windows, "SCROLL_BODY", "kiokuScrollBody")
    there, layout = w.findChild(QScrollArea, name), w.layout()
    if there is not None or layout is None:
        return there
    for child in w.findChildren(QWidget):
        if windows._is_web_view(child):
            return None
        if isinstance(child, (QAbstractScrollArea, QTabWidget)) and not _in_combo(child):
            return None
    buttons = parts.take_buttons(layout)
    margins = layout.contentsMargins()
    scroll, body = QScrollArea(w), QWidget()  # (in the window first, then filled: Qt styles what is moved again)
    scroll.setObjectName(name)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(body)
    body.setLayout(layout)
    QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    flicks.coast(scroll)
    outer = QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    outer.addWidget(scroll, 1)
    if buttons is not None:
        layout.setContentsMargins(margins.left(), margins.top(), margins.right(), 0)
        row = QVBoxLayout()
        row.setContentsMargins(margins.left(), max(margins.bottom(), 8), margins.right(), margins.bottom())
        row.addWidget(buttons)
        outer.addLayout(row)
    outer.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
    return scroll


def _in_combo(w: Any) -> bool:
    above = w.parent()
    while above is not None and not isinstance(above, QComboBox):
        above = above.parent()
    return above is not None


def under_page_window(w: Any) -> None:
    """A dialog of Card Types' (Add Field) left in Anki's look: Qt hands it that window's style sheet, so its buttons go
    along the bottom too."""
    parent = w.parentWidget()
    if parent is None or type(parent.window()).__name__ not in pagewindows.WINDOWS:
        return
    layout = w.layout()
    for box in w.findChildren(QDialogButtonBox):
        box.setOrientation(Qt.Orientation.Horizontal)
        box.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        parts.bottom_buttons(box)
        if isinstance(layout, QBoxLayout) and layout.indexOf(box) >= 0:  # (sideways Kioku leaves it beside the list)
            layout.setDirection(QBoxLayout.Direction.TopToBottom)


# --- a card in the middle ---------------------------------------------------------------------------


def card(w: Any) -> bool:
    """A small dialog's rows as a grouped list over its buttons. Nothing scrolls: a card is as tall as what it holds.
    False: not a simple form, left alone."""
    layout = w.layout()
    if not isinstance(layout, QBoxLayout) or w.findChild(QWidget, CARD_BODY) is not None:
        return False
    buttons = parts.take_buttons(layout)
    heading = _heading(layout)
    body = QWidget(w)
    body.setObjectName(CARD_BODY)
    body.setLayout(layout)
    outer = QVBoxLayout(w)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    if heading is not None:
        outer.addLayout(_header(*heading))
    outer.addWidget(body)
    if buttons is not None:
        row = QVBoxLayout()
        # (a rounded card's buttons are 4 taller, the alerts': the same height for the card, as in landscape Reposition
        # needs all but 14 of the screen's 393 and Kioku keeps 8 over a card)
        above = 0 if w.property(parts.ROUND_CARD) is True else 4
        row.setContentsMargins(look.INSET, above, look.INSET, 14)
        row.addWidget(buttons)
        outer.addLayout(row)
    if not adopt.adopt_page(body):
        if heading is not None:
            layout.insertWidget(0, heading[0])  # (as Anki had it)
        return False
    for edit in body.findChildren(QLineEdit):
        if edit.property("kcField") and not edit.property("kcStacked"):
            # (as wide as a field in a row gets: the row's gap would take the room, and an address its beginning)
            edit.setMinimumWidth(edit.maximumWidth())
    if buttons is not None:
        _halves(buttons)
    return True


def _halves(box: Any) -> None:
    """Cancel and OK as equal halves across the card (alertpanel.even_buttons, once its style sheet is set)."""
    box.setCenterButtons(True)
    box.setProperty("kcAlertButtons", True)
    box.setProperty(BESIDE, 2 * look.INSET)
    for button in box.buttons():
        if box.buttonRole(button) == QDialogButtonBox.ButtonRole.HelpRole:
            button.setVisible(False)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    parts.form_buttons(box)


def _heading(layout: Any) -> tuple[QLabel, str, str] | None:
    """A leading text with a heading in it (the AnkiWeb sign-in's "Account Required" and what it asks), out of the
    layout: its label, the heading, the rest. It heads the card, as an alert's title and message do; as the rows' note
    it would come after the fields."""
    label = layout.itemAt(0).widget() if layout.count() else None
    if not isinstance(label, QLabel):
        return None
    text = label.text() or ""
    found = re.search(r"<h([1-3])[^>]*>(.*?)</h\1>", text, re.S | re.I)
    title = re.sub(r"<[^>]+>", "", found[2]).strip() if found else ""
    if not found or not title:
        return None
    layout.takeAt(0)
    if layout.count() and layout.itemAt(0).spacerItem() is not None:
        layout.takeAt(0)  # (the gap Anki left under it)
    return label, title, (text[: found.start()] + text[found.end() :]).strip()


def _header(label: QLabel, title: str, rest: str) -> QVBoxLayout:
    """The message keeps its label, whose link opens as before, in the theme's blue."""
    head = QLabel(title)
    for w, kind in ((head, "kcAlertTitle"), (label, "kcAlertText")):
        w.setProperty(kind, True)
        w.setWordWrap(True)
        w.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
    accent = look.palette(is_night())["accent"]
    label.setText(re.sub(r"<a\b", f'<a style="color: {accent}; text-decoration: none;"', rest))
    box = QVBoxLayout()
    box.setContentsMargins(look.INSET + 4, 22, look.INSET + 4, 0)
    box.setSpacing(6)
    box.addWidget(head)
    box.addWidget(label)
    return box
