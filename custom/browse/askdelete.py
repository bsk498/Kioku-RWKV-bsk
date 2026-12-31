"""Delete Notes, for the cards that are chosen in Browse (choosebar.py), asks first when it takes more than was chosen.

A note goes with all of its cards, and the others may be out of sight, or not in the list at all. It also asks for more
than MANY notes, as two taps, Select All and Delete, would take a whole deck. Anything else is deleted at once: the
message after it has Undo (donemessage.py), which brings everything back until a sync or the end of Kioku empties Anki's
list of steps. Delete in Browse's menu and on a keyboard stays Anki's own and asks nothing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QMessageBox, Qt, QTimer

from .donemessage import many

MANY = 20


def asks(goes: Any) -> bool:
    return goes.others > 0 or goes.notes > MANY


def texts(goes: Any) -> tuple[str, str, str]:
    """The question, what goes, and the name of the button that does it."""
    whose = "Its" if goes.notes == 1 else "Their"
    more = f", including {goes.others:,} you didn't select" if goes.others else ""
    why = f"{whose} {many(goes.cards, 'card')} are deleted too{more}. You can undo this until Kioku syncs or closes."
    return f"Delete {many(goes.notes, 'Note')}?", why, "Delete Note" if goes.notes == 1 else "Delete Notes"


def show(browser: Any, goes: Any, then: Callable[[], Any]) -> None:
    """then() at a tap on the red button."""
    from ..windows import alertpanel
    from ..windows.messagebox import Box

    title, why, name = texts(goes)
    box = Box(browser)
    box.setWindowModality(Qt.WindowModality.WindowModal)
    box.setWindowTitle("Browse")
    box.setText(title)
    box.setInformativeText(why)
    # (as "Yes" stands in the other alerts, beside Cancel or above it: DestructiveRole would be on Cancel's other side)
    delete = box.addButton(name, QMessageBox.ButtonRole.YesRole)
    delete.setProperty(alertpanel.DANGER, True)
    cancel = box.addButton(QMessageBox.StandardButton.Cancel)
    cancel.setProperty(alertpanel.QUIET, True)
    box.setDefaultButton(cancel)
    delete.clicked.connect(lambda: QTimer.singleShot(0, then))  # (once the alert has gone)
    box.open()
