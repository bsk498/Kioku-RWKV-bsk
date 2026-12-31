"""☰ › Review Settings…: what the review's ⋯ menu sets, from any screen.

The same rows as ⋯ without those about the card on screen (text size, Keep Screen On, Dark Mode), a few switches people
change while reviewing, and the settings pages they belong to. As in ⋯, a switch leaves the menu open.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard
from ..core.state import is_night
from . import awake, cardtext, moremenu

LABEL = "Review Settings…"
SWITCHES = (("swipe_grade", "Swipe to Grade"), ("undo_toast", "Undo and Edit After Answering"))
PAGES = ("Cards", "Answer Bar", "Gestures")


def _flip(key: str) -> None:
    from ..settings import undo

    undo.change({key: not on(key)}, dict(SWITCHES)[key])


def _awake() -> bool:
    return on("keep_awake") or on("awake_review")


def _flip_awake() -> None:
    """Off: neither; on: while reviewing, which is all it can mean outside a review."""
    from ..settings import undo

    undo.change({"keep_awake": False, "awake_review": not _awake()}, awake.NAME)


def build(mw: Any) -> Any:
    from aqt.qt import QMenu

    from ..rwkv import rwkvprefs
    from ..settings import settings_ui

    menu = QMenu(mw)
    cardtext._menu(None, menu)
    if menu.actions():
        menu.addSeparator()
    awake_row = moremenu.switch(menu, awake.NAME, _awake(), _flip_awake)
    dark = moremenu.switch(menu, "Dark Mode", is_night(), moremenu._toggle_dark)
    dark._kc_closes = True
    rows = {key: moremenu.switch(menu, text, on(key), lambda k=key: _flip(k)) for key, text in SWITCHES}
    menu.addActions([awake_row, dark, *rows.values()])
    menu.addSeparator()
    for title in PAGES:
        menu.addAction(f"{title}…", lambda t=title: settings_ui.open_page(t))
    if rwkvprefs.remaining_time() is not None:
        menu.addAction(f"{rwkvprefs.TITLE}…", rwkvprefs.open_dashboard)

    def refresh() -> None:
        awake_row.setChecked(_awake())
        dark.setChecked(is_night())
        for key, row in rows.items():
            row.setChecked(on(key))

    moremenu.keep_toggles_open(menu, refresh)
    menu.aboutToHide.connect(menu.deleteLater)
    return menu


@guard.safe(None)
def show(pos: Any) -> None:
    import aqt

    build(aqt.mw).popup(pos)
