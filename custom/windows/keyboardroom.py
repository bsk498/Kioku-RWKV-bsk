"""Windows that keep their height while the keyboard is up (no setting).

From build 128 on Kioku ends a window's contents above the iPhone's keyboard. That is right for an editor's page. It is
one too many where there is already another way, which the height of 126 goes with:

- Browse with the card on top: the card gets all the room above the keyboard (browsetyping.py). Made lower first, the
  window gave it half of that, and the list the rest.
- Settings: its page scrolls to the field by the part of it that is under the keyboard (web/settings/pages.js).
- A field in a scroll area (an add-on's Config, Filtered Deck): Qt moves the whole window until its text cursor is in
  sight. In an area made lower the field is cut off, and an area doesn't follow its field.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import patch


def _other_way(w: Any) -> bool:
    from ..browse import cardontop

    return on("enabled") and (cardontop.on_top(w) or getattr(w, "kioku_nav", None) is not None or _scrolled_field(w))


def _scrolled_field(w: Any) -> bool:
    from aqt.qt import QScrollArea, QWidget

    from kioku import windows

    at = w.focusWidget()
    if at is None or windows._is_web_view(at):
        return False  # (WebKit has the keyboard then, and Qt moves nothing. Kioku puts each tab's page in an area)
    while at is not None and at is not w and not isinstance(at, QScrollArea):
        at = QWidget.parentWidget(at)  # (an add-on's widget can have a parentWidget of its own)
    return isinstance(at, QScrollArea)


def install() -> None:
    import kioku.windows as windows

    @patch.around(windows, "keyboard_overlap")
    def overlap(plain: Any, w: Any) -> int:
        over = plain(w)
        return 0 if over and _other_way(w) else over
