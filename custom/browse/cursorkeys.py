"""‹ and › in the editor's toolbar: the cursor one character to the left or right (no setting).

iOS puts a tap at the edge of a word, so the cursor can't be put beside a cloze's brackets. A tap on one of these moves
it one character (an emoji is one); held, it goes on. In every editor (Add, Edit, Browse), through Anki's own hook for
toolbar buttons.

The buttons never take the keyboard: what a touch would do by itself (another focus) is prevented, and the page's
selection moves where it is. The HTML view is CodeMirror, which draws its own cursor and has its own command for this.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import assets, guard

WAIT_MS, EVERY_MS = 380, 75  # held: from when on, and how often


def _button(by: int, name: str, path: str) -> str:
    return (
        f'<button type=button class=kc-cursor data-by={by} tabindex=-1 aria-label="{name}">'
        '<svg viewBox="0 0 9 14" fill=none stroke=currentColor stroke-width=2 stroke-linecap=round '
        f'stroke-linejoin=round aria-hidden=true><path d="{path}"/></svg></button>'
    )


BUTTONS = (
    "<span style='display:inline-flex'>"
    + _button(-1, "Cursor Left", "M7.5 1.5 2 7l5.5 5.5")
    + _button(1, "Cursor Right", "M1.5 1.5 7 7l-5.5 5.5")
    + "</span>"
)


@guard.safe(None)
def _buttons(buttons: list[str], editor: Any) -> None:
    if on("enabled"):
        buttons.append(BUTTONS)
        css = assets.load("browse/cursorkeys.css")
        editor.web.eval(assets.load("browse/cursorkeys.js", CSS=css, WAIT=WAIT_MS, EVERY=EVERY_MS))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.editor_did_init_buttons.append(_buttons)
