"""Browse's editor on a phone: one page that scrolls, with a toolbar that stays (no setting).

The tags were at the page's lower edge, which WebKit draws a moment after iOS has moved it: they lagged behind when the
editor's height changed. On a phone they come after the last field and scroll with the fields: nothing hangs on that
edge, and the fields have the tags' room. There is room after the tags, so a short note scrolls as well and any line
can be brought to the middle of the editor.

Another note begins at its top. The line that is typed in stays in sight when the room above the keyboard changes
(browsetyping.py). The toolbar and its lists are above the fields' names, which showed through them.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import assets, guard


def _in_browse(editor: Any) -> bool:
    return on("enabled") and getattr(getattr(editor, "editorMode", None), "name", "") == "BROWSER"


def scroll_js() -> str:
    return assets.load("browse/browseeditor.js", CSS=assets.load("browse/browseeditor.css"))


@guard.safe(None)
def _page(_buttons: list[str], editor: Any) -> None:
    if _in_browse(editor):
        editor.web.eval(scroll_js())


def _asked(js: str, note: Any, editor: Any) -> str:
    """Next Card and Previous Card go on in the same field: the page goes to it, not to its top. (Unguarded: what it
    returns is the page's script.)"""
    if "focusField(" in js and "focusField(null)" not in js:
        editor._kc_at = getattr(note, "id", None)
    return js


@guard.safe(None)
def _loaded(editor: Any) -> None:
    """Another note: from its top, and a field that was swiped sideways (editorfixed.py) from its left. (The same one is
    loaded anew after a change elsewhere, and stays where it is.)"""
    if not _in_browse(editor):
        return
    nid = getattr(editor, "nid", None) or getattr(getattr(editor, "note", None), "id", None)
    if nid != getattr(editor, "_kc_at", None):
        editor._kc_at = nid
        editor.web.eval(assets.load("browse/editortop.js"))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.editor_did_init_buttons.append(_page)
    gui_hooks.editor_will_load_note.append(_asked)
    gui_hooks.editor_did_load_note.append(_loaded)
