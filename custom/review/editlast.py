"""Edit Previous Card: the note of the card that was just answered, from the capsule after its answer (undotoast.py) or
from the review's ⋯ menu, beside Previous Card Info (moremenu.py). The grade stays, and Back returns to the card on the
screen.

It opens Anki's own Edit window, and where that takes the card on the screen it is given this one. The reviewer isn't
told of another card and keeps its own, its side and its queue. Browse with a search for the card would do too, but that
is a list to get out of as well, and it keeps the search for the next time. The window's `editor.card` has to be the
edited card: as a save ends, RWKV asks it whose note has changed.

The note on the screen never reaches the window's page. The page asks for an image occlusion note's picture and masks
without waiting, and shows those that come last: with two notes in a row, the first one's could show in the second, and
one mask moved there saved them all in it.

Anki takes any edit made behind another window for one of the card on the screen, and draws that again as the window
closes: its sound plays once more and an answer half typed is gone. With another card's note in the window there is
nothing to draw again. RWKV hears of the change as ever, before this, and an edit that makes or removes cards (a new
cloze) still has the queue made again.

The time of the card on the screen runs on meanwhile, up to its deck's limit for an answer, as it does behind Anki's
other windows. It is left so on purpose: when its card was shown (`timer_started`) is a part of what RWKV is asked, and
the time goes to it with the grade.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.start import after_backend
from .askonce import instead

NAME = "Edit Previous Card"
WINDOWS = ("EditCurrent", "NewEditCurrent")  # Anki's names for its Edit window: with the usual editor, and the new one


@guard.safe(None)
def last(reviewer: Any) -> int | None:
    """The card answered last, if it isn't the one on the screen (undone, or due again at once) and is still there."""
    from anki.errors import NotFoundError

    try:
        card = reviewer.lastCard()
    except NotFoundError:
        return None
    return None if card is None else int(card.id)


def _given(kind: Any, card: Any, note: Any) -> instead:
    """While the Edit window opens, or is asked again: an editor of this kind takes this card's note for the one it is
    told."""
    plain = kind.set_note

    def set_note(editor: Any, *_shown: Any, **_how: Any) -> None:
        editor.card = card
        plain(editor, note, focusTo=0)

    return instead(kind, "set_note", set_note)


@guard.safe(None)
def show(card_id: int) -> None:
    import aqt
    from anki.cards import CardId
    from anki.errors import NotFoundError
    from aqt.editor import Editor, NewEditor
    from aqt.utils import tooltip

    mw = aqt.mw
    if mw.state != "review" or mw.reviewer.card is None:  # (the Edit window begins with the card on the screen)
        return
    try:
        card = mw.col.get_card(CardId(card_id))
        note = card.note()
    except NotFoundError:
        tooltip("This card was deleted")
        return
    with _given(Editor, card, note), _given(NewEditor, card, note):
        mw.onEditCurrent()
    window = next(w for w in map(aqt.dialogs.getInstance, WINDOWS) if w is not None)
    window.setWindowTitle(NAME)


def _of_another(handler: Any, reviewer: Any) -> bool:
    """The change comes from the Edit window, and that has another note than the card on the screen."""
    from aqt.editor import EditorMode

    editor = getattr(handler, "editor", handler)  # (Anki's new editor saves in its window's name)
    if getattr(editor, "editorMode", None) is not EditorMode.EDIT_CURRENT:
        return False
    # (its card, not its note: that is gone once the window has closed, and the last save ends after that)
    edited, shown = getattr(editor, "card", None), reviewer.card
    return edited is not None and shown is not None and edited.nid != shown.nid


def _patch() -> None:
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "op_executed")
    def op_executed(plain: Any, self: Any, changes: Any, handler: Any, focused: bool) -> Any:
        if on("enabled") and not changes.study_queues and _of_another(handler, self):
            handler = self  # as after a change of the reviewer's own: nothing to draw again
        return plain(self, changes, handler, focused)


def install() -> None:
    after_backend("the card on the screen stays as another's note is edited", _patch)
