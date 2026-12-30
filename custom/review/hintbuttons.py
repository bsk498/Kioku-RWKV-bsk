"""The hint buttons on AnKing's cards as capsules (First Aid, Sketchy, Lecture Notes …).

The note types make them (`button.button-general`) with corners of a fixed 15 px. On a computer a button is 24 px high,
so that is half of it: a capsule. The phone's larger text makes it higher, and 15 px only rounds its corners. The label
can sit low in it too, since the room above and below it is the note type's. So the room is set here, the same above and
below, over whatever a note type says, and the icon is centered on the capitals. It is a style in the review page: the
note types stay as they are (AnkiHub puts its templates back anyway).
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import assets, pages


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.head += f'<style id="kc-hint-buttons">{assets.load("review/hintbuttons.css")}</style>'


def install() -> None:
    pages.dress(_page_content, "Reviewer")
