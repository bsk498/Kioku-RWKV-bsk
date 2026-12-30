"""Anki's text prompt (Add Deck, Rename Deck, Set Due Date…) as iOS lays one out: title, question, field, two equal
buttons. In an alert's panel (PromptAlert); with iOS 26 Alerts off, on Kioku's card (card)."""

from __future__ import annotations

from typing import Any

from aqt.qt import QDialogButtonBox, QLabel, QSizePolicy, Qt

from .alertpanel import BESIDE, PAD, SHADOW, SHORT, TITLED, TOP, Alert, even_buttons, lay_buttons, panel_width
from .parts import repolish

CARD_SIDE = 18


class PromptAlert(Alert):
    def shown(self) -> None:
        import kioku.windows as windows

        w = self.w
        if getattr(w, "qlabel", None) is None or getattr(w, "l", None) is None:
            return
        w.setContentsMargins(SHADOW, SHADOW, SHADOW, SHADOW)
        box = _lay_out(w, (PAD, TOP, PAD, PAD))
        if box is not None:
            lay_buttons(box, panel_width(windows._available().width()) - 2 * PAD)
        question = w.qlabel.text().strip()
        if w.findChild(QLabel, TITLED) is None and len(question) <= SHORT and "\n" not in question:
            # (no title of its own, New Name or Add Profile: the question is the title, as a message box's text is)
            w.qlabel.setProperty(TITLED, True)
            repolish(w.qlabel)


def card(dlg: Any) -> None:
    box = _lay_out(dlg, (CARD_SIDE, 18, CARD_SIDE, 16))
    if box is not None:
        box.setProperty(BESIDE, 2 * CARD_SIDE)
        even_buttons(dlg)


def _lay_out(dlg: Any, margins: tuple[int, int, int, int]) -> Any:
    """The prompt's button box, once everything is in its place."""
    layout, question, edit = dlg.layout(), dlg.qlabel, dlg.l
    box = dlg.findChild(QDialogButtonBox)
    if layout is None or box is None:
        return None
    title, asked = (dlg.windowTitle() or "").strip(), question.text().strip()
    if title not in ("", "Anki") and title.rstrip(":") != asked.rstrip(":") and not dlg.findChild(QLabel, TITLED):
        head = QLabel(title)
        head.setObjectName(TITLED)
        head.setProperty(TITLED, True)
        head.setAlignment(Qt.AlignmentFlag.AlignCenter)
        head.setWordWrap(True)
        layout.insertWidget(0, head)
    if asked.endswith(":") and question.textFormat() != Qt.TextFormat.RichText and "<" not in asked:
        question.setText(asked[:-1])  # (the desktop's colon: no title or row of iOS's has one)
    question.setProperty("kcAlertText", True)
    question.setAlignment(Qt.AlignmentFlag.AlignCenter)
    question.setWordWrap(True)
    edit.setProperty("kcAlertField", True)
    repolish(question, edit)  # (the window has its style sheet by now)
    box.setProperty("kcAlertButtons", True)
    box.setCenterButtons(True)
    role = QDialogButtonBox.ButtonRole
    for button in box.buttons():
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # (a tap leaves the focus in the field: the keyboard doesn't go down under the finger, and Cancel isn't blue
        # while held, as Qt makes a focused button the default)
        button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if box.buttonRole(button) == role.AcceptRole:
            button.setDefault(True)
            button.setProperty("kcProminent", True)
            repolish(button)
        elif box.buttonRole(button) == role.HelpRole:
            button.setVisible(False)
    layout.setContentsMargins(*margins)
    layout.setSpacing(12)
    return box
