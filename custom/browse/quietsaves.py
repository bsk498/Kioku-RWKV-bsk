"""A note nobody has touched isn't saved field by field (`quiet_saves`, no row).

0.6 s after Anki's editor was given a note, its page sends every field back, typed in or not. In Edit and Browse Anki
then saves the whole note, once for each field (an operation, whose end the undo menu, the screens, all open pages and
the add-ons are told of), and in every editor it looks for duplicates again: with the twenty fields of a big shared deck
twenty times each, after every row that is tapped, just when the typing begins. The collection stays as it is; only Redo
is lost.

Such a save is left out as long as the note is, letter for letter, what the collection had once the note was in the
editor. That is read in the background, after whatever was still to be saved (Anki has one queue for all that uses the
collection). It ends for good with the first save this editor makes and with any operation that changes something, until
a note is loaded again. While it isn't known, for whatever differs, and when an add-on changes notes as they are saved,
Anki saves as ever and at the same moment.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard, patch

_changes = 0  # goes up with every operation that changed something

# An editor keeps two of these, [_changes then, _whole(note) then]: `_kc_there`, what the collection has, and
# `_kc_looked`, what Anki last looked for duplicates of


def _whole(note: Any) -> tuple[Any, ...]:
    """All that Anki would write (Note._to_backend_note)."""
    return note.id, note.guid, note.mid, note.mod, note.usn, list(note.fields), list(note.tags)


def _now(editor: Any) -> list[Any] | None:
    """What the editor has."""
    return None if editor.note is None else [_changes, _whole(editor.note)]


@guard.safe(None)
def _loaded(editor: Any) -> None:
    """The page has the note: what does the collection have?"""
    note, mw = getattr(editor, "note", None), editor.mw  # (no note in Anki's new editor, which saves by itself)
    editor._kc_there = asked = [_changes]
    if note is None or getattr(editor, "addMode", True) or not on("quiet_saves"):
        return

    @guard.safe(None)
    def told(there: Any) -> None:
        if there.exception() is None:
            asked.append(there.result())  # (no one looks at it any more if this editor has saved since)

    mw.taskman.run_in_background(lambda: _whole(mw.col.get_note(note.id)), told, uses_collection=True)


@guard.safe(False)
def _still(editor: Any, kept: list[Any] | None) -> bool:
    return on("quiet_saves") and editor.note is not None and kept == _now(editor)


def _operation(changes: Any, _handler: Any) -> None:
    global _changes
    import aqt

    try:
        nothing = not aqt.mw.col.op_made_changes(changes)
    except Exception:
        nothing = False
    if not nothing:
        _changes += 1


def _patch() -> None:
    from anki.hooks import note_will_flush
    from aqt.editor_legacy import Editor

    @patch.around(Editor, "_save_current_note")
    def save(plain: Any, editor: Any, *args: Any, **kwargs: Any) -> None:
        if args or kwargs or note_will_flush.count() or not _still(editor, getattr(editor, "_kc_there", None)):
            editor._kc_there = None  # (what is in the collection is on its way from here on)
            plain(editor, *args, **kwargs)

    @patch.around(Editor, "_check_and_update_duplicate_display_async")
    def look(plain: Any, editor: Any, *args: Any, **kwargs: Any) -> None:
        if args or kwargs or not _still(editor, getattr(editor, "_kc_looked", None)):
            if editor.note is not None:
                editor._kc_looked = _now(editor)
            plain(editor, *args, **kwargs)

    @patch.around(Editor, "loadNote")
    def load(plain: Any, editor: Any, *args: Any, **kwargs: Any) -> None:
        editor._kc_there = None
        looked = _now(editor)
        plain(editor, *args, **kwargs)
        editor._kc_looked = looked  # (it has looked, and shows what it found)


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    after_backend("quiet saves", _patch)
    gui_hooks.editor_did_load_note.append(_loaded)
    gui_hooks.operation_did_execute.append(_operation)
