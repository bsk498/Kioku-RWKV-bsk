"""Choosing a deck or a note type: Anki's chooser window (Choose Deck, Choose Note Type, Study Deck), and the rows that
open it, in Add and Statistics."""

from __future__ import annotations

import importlib
from typing import Any

from aqt.qt import (
    QDialogButtonBox,
    QEvent,
    QLabel,
    QObject,
    QPushButton,
    QSizePolicy,
    Qt,
    QTimer,
    qconnect,
)
from PyQt6 import sip

from ..core import guard, patch
from ..core.start import run
from ..core.state import is_night
from ..ui import look, pictures
from . import parts

CHOOSER = "kcChooser"
LEAST = 48  # the least width of a row's name


def window(dlg: Any) -> None:
    """A search field that opens the keyboard only when tapped, over rows with a subdeck's parents in grey under its
    name and a tick on the current one; a tap chooses. Add (a new deck) moves to the title bar."""
    from . import rowlist

    f, layout = dlg.form, dlg.layout()
    f.label.hide()
    f.filter.setProperty("kcSearch", True)
    f.filter.setClearButtonEnabled(True)
    rowlist.look(f.list, split=True, current=lambda: getattr(dlg, "focus", None))  # (the name Anki asked to show)

    def chosen(item: Any) -> None:
        f.list.setCurrentItem(item)
        dlg.accept()

    qconnect(f.list.itemClicked, chosen)
    if layout is not None:
        for w in (f.label, f.filter, f.list):
            within = parts.find_layout(layout, w)
            if within is not None:
                within.removeWidget(w)
        f.label.setParent(dlg)
        f.label.hide()
        holder = parts.column(margins=(look.INSET, 6, look.INSET, 12))
        layout.insertWidget(0, holder, 1)
        holder.layout().addWidget(f.filter)
        holder.layout().addWidget(f.list, 10)  # (the list before the space under it)
        holder.layout().addStretch(1)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
    parts.search_field(f.filter)  # (in its place by now: a new parent takes the empty field's grey away)
    _buttons(dlg, f.buttonBox)
    f.list.setFocus()  # (Anki puts it in the search field: the keyboard would come up over the list)
    QTimer.singleShot(0, lambda: _to_current(f.list))  # (once the list has its height)


@guard.safe(None)
def _to_current(view: Any) -> None:
    """The deck in use in sight: Anki went to it while the rows had their former height."""
    if not sip.isdeleted(view) and view.currentItem() is not None:
        view.scrollToItem(view.currentItem(), view.ScrollHint.PositionAtCenter)


def _buttons(dlg: Any, box: Any) -> None:
    role = QDialogButtonBox.ButtonRole.ActionRole
    actions = [b for b in box.buttons() if box.buttonRole(b) == role and not b.isHidden()]
    if len(actions) <= 1:
        for button in actions:
            parts.title_action(dlg, parts.plain(button.text()), button.click)
        box.hide()
        return
    for button in box.buttons():  # (several of the caller's stay at the bottom; a tap on a row chooses, Back cancels)
        if button not in actions:
            button.setVisible(False)
    parts.in_column(box)


# --- a row that opens it ----------------------------------------------------------------------------


class _Row(QObject):
    """A label and Anki's button as a row: a tap anywhere on it is the button's, whose name is cut in the middle with …
    where the row is too narrow ("Internal… ::Cardiology")."""

    def __init__(self, area: Any, button: Any) -> None:
        super().__init__(area)
        self.area, self.button = area, button
        self.name = ""
        button.setMinimumWidth(LEAST)  # (not the whole name's: the row fits the phone)
        area.installEventFilter(self)
        button.installEventFilter(self)
        self.named()

    @guard.safe(False)
    def eventFilter(self, obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if obj is self.area:
            if kind == QEvent.Type.MouseButtonRelease and self.button.isEnabled():
                self.button.click()
                return True
        elif kind in (QEvent.Type.Resize, QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self.fit()
        return False

    def named(self) -> None:
        """Anki has put a name in the button."""
        self.name = self.button.text().replace("&&", "&")
        self.fit()

    def fit(self) -> None:
        room = self.button.width() - 10
        if room < 24:
            return
        shown = self.button.fontMetrics().elidedText(self.name, Qt.TextElideMode.ElideMiddle, room)
        text = shown.replace("&", "&&")
        if self.button.text() != text:
            self.button.setText(text)


def row(area: Any) -> None:
    """Add's Type or Deck, Statistics' deck: the label at the left, the choice in grey at the right, a chevron."""
    layout, buttons = area.layout(), area.findChildren(QPushButton)
    if layout is None or not buttons:
        return
    button = buttons[0]
    layout.setContentsMargins(look.INSET, 0, look.INSET, 0)
    layout.setSpacing(8)
    area.setMinimumHeight(look.ROW_H - 4)
    for label in area.findChildren(QLabel):
        label.setProperty("kcRowLabel", True)
        label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    button.setProperty(CHOOSER, True)
    button.setFlat(True)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    parts.repolish(button)
    chevron = QLabel()
    chevron.setObjectName("kcChevron")  # (cards.restyle draws it again with the theme)
    chevron.setPixmap(pictures.pixmap("chevron", is_night()))
    chevron.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    layout.addWidget(chevron, 0, Qt.AlignmentFlag.AlignVCenter)
    button._kc_row = _Row(area, button)


def install() -> None:
    """Anki sets a chooser's name when a deck or note type is picked: it is cut to the row again."""
    for module, chooser, name in (
        ("deckchooser", "DeckChooser", "deck"),
        ("notetypechooser", "NotetypeChooser", "button"),
    ):
        run(f"names cut to their row ({chooser})", lambda m=module, c=chooser, n=name: _follow(m, c, n))


def _follow(module: str, chooser: str, name: str) -> None:
    @patch.around(getattr(importlib.import_module(f"aqt.{module}"), chooser), "_update_button_label")
    def label(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        plain(self, *args, **kwargs)
        shown = getattr(getattr(self, name, None), "_kc_row", None)
        if shown is not None and not sip.isdeleted(shown):  # (also told once its window has closed)
            shown.named()
