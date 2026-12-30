"""The controller's Undo takes back the newest change, on any screen.

As Kioku has it, it is Anki's Undo everywhere: on a settings page it would take back a card from the last review. Here,
in this order:

- While a text field with something typed has the focus: what was typed.
- The last setting that was changed, if nothing of Anki's came after it (settings/undo.py).
- Anki's own Undo: a card answered, a deck moved, a note deleted.

In a review a card answered is nearly always the newest. An open menu closes first. A question on the screen stays: it
wants its answer. Which button it is, on which screens, is in Controls… (padbindings.undo_everywhere).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import guard, patch

logger = logging.getLogger(__name__)

MENUS = 5  # at most so many are open in one another

# in a web page: "" when no field there has the focus, or it has nothing to take back
FIELD = """(function () {
  var a = document.activeElement;
  while (a && a.shadowRoot && a.shadowRoot.activeElement) { a = a.shadowRoot.activeElement; }
  if (!a || !(a.isContentEditable || /^(INPUT|TEXTAREA)$/.test(a.tagName))) { return ''; }
  if (!document.queryCommandEnabled('undo')) { return ''; }
  document.execCommand('undo');
  return 'typed';
})()"""


def press(anki: Callable[[], Any]) -> None:
    """Undo was pressed. anki: what Kioku would have done."""
    import aqt
    from aqt.qt import QApplication, QLineEdit, QMessageBox, QPlainTextEdit, QTextEdit

    from kioku import gamepad

    for _ in range(MENUS):  # (a menu's list, then the menu)
        menu = QApplication.activePopupWidget()
        if menu is None:
            break
        menu.close()
    window = gamepad._target_window()
    if window is None or isinstance(window, QMessageBox):
        return
    if window is aqt.mw and aqt.mw.state == "review":
        _newest(window, anki)
        return
    field = QApplication.focusWidget()
    typed = isinstance(field, QLineEdit) and field.isUndoAvailable()
    typed = typed or (isinstance(field, (QTextEdit, QPlainTextEdit)) and field.document().isUndoAvailable())
    if typed:
        field.undo()
    elif (web := _page(field)) is not None:
        web.evalWithCallback(FIELD, lambda said: None if said else _newest(window, anki))
    else:
        _newest(window, anki)


def _page(field: Any) -> Any:
    """The web page that has the focus: a note's fields."""
    while field is not None and not hasattr(field, "evalWithCallback"):
        field = field.parentWidget()
    return field


@guard.safe(None)
def _newest(window: Any, anki: Callable[[], Any]) -> None:
    import aqt
    from aqt.utils import tooltip

    from ..settings import undo

    undo.look_again()
    said = undo.take_back()
    review = window is aqt.mw and aqt.mw.state == "review"
    if said:
        tooltip(said, parent=window)
    elif not review and not undo.anki_can():
        tooltip("Nothing to undo", parent=window)
    elif not undo.anki_takes():
        return  # (it is still at the last press's)
    elif not review and window is not aqt.mw and callable(getattr(window, "undo", None)):
        window.undo()  # (Browse has its own, which says so there)
    else:
        anki()


def install() -> None:
    from kioku import gamepad

    from ..ui import nativeprompt

    @patch.around(gamepad.Actions, "run")
    def run(plain: Any, self: Any, action: str) -> None:
        if nativeprompt.up():
            return  # (the iPhone's own alert, answered by touch: Kioku would act on the card behind it)
        if action == "undo" and on("enabled"):
            press(lambda: plain(self, action))
        else:
            plain(self, action)
