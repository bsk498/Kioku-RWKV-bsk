"""The review's ⋯ menu on a phone (the ⋯ on the answer bar and the round one on the card).

- Under the text size rows (cardtext.py): Keep Screen On (awake.py), Dark Mode (darkmode.set_dark, which remembers what
was showing for the way back) and Remaining Time's dashboard.
- Card ›, Note › and Audio › (`more_condense`, on; Phone › Cards): Anki's sections about the card and the note, and its
  audio rows, each as one row that opens its own list in place of the menu, with Back to return (menus.show), instead of
  a side menu. The lists are made of the reviewer's own `_contextMenu()`, so they run Anki's functions and show its
  ticks. Auto Advance and anything add-ons add stay on the first list. If Anki's list no longer has those rows, nothing
  is folded. Card › also has Edit Previous Card, under Previous Card Info, once a card was answered (editlast.py).
- A tap on a switch flips it and leaves the menu open, as an iOS menu's toggles do (`keep_toggles`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import guard
from ..core.state import is_night
from . import awake, editlast

logger = logging.getLogger(__name__)


# --- Card ›, Note ›, Audio › ----------------------------------------------------------------------------------------


def _groups(reviewer: Any) -> list[tuple[str, list[Any]]]:
    """Anki's rows that go under one row each, by its title."""
    from aqt.utils import tr

    sections: list[list[Any]] = [[]]
    for row in reviewer._contextMenu():
        if row:
            sections[-1].append(row)
        else:
            sections.append([])
    audio = {
        tr.actions_replay_audio(),
        tr.studying_pause_audio(),
        tr.studying_audio_5s(),
        tr.studying_audio_and5s(),
        tr.studying_record_own_voice(),
        tr.studying_replay_own_voice(),
    }

    def section_with(label: str) -> list[Any]:
        return next((s for s in sections if any(row[0] == label for row in s)), [])

    return [
        ("Card", section_with(tr.studying_bury_card())),
        ("Note", section_with(tr.studying_mark_note())),
        ("Audio", [row for s in sections for row in s if row[0] in audio]),
    ]


def _rows(rows: Any) -> list[Any]:
    """Anki's menu rows as menus.show takes them."""
    out: list[Any] = []
    for row in rows:
        if not row:
            out.append(None)
        elif len(row) == 2:
            out.append((row[0], _rows(row[1])))
        else:
            options = row[3] if len(row) == 4 else {}
            out.append((row[0], row[2], True if options.get("checked") else None))
    return out


def _for_card(reviewer: Any, rows: list[Any]) -> list[Any]:
    """The rows act on the card they were opened over: with another one on screen since (Auto Advance) a tap does
    nothing, rather than bury or delete the new one."""

    def card_id() -> Any:
        return getattr(getattr(reviewer, "card", None), "id", None)

    held = card_id()

    def same(action: Any) -> Any:
        return lambda *args: action(*args) if card_id() == held else None

    def bound(row: Any) -> Any:
        if not row:
            return row
        if isinstance(row[1], list):
            return row[0], _for_card(reviewer, row[1])
        return row[0], same(row[1]), *row[2:]

    return [bound(row) for row in rows]


def _with_last(reviewer: Any, items: list[Any]) -> list[Any]:
    """Card ›'s rows with Edit Previous Card. It has its own card: which one is on the screen by then doesn't matter."""
    from aqt.utils import tr

    card_id = editlast.last(reviewer)
    if card_id is None:
        return items
    labels = [item and item[0] for item in items]
    info = tr.actions_previous_card_info()
    at = labels.index(info) + 1 if info in labels else len(items)
    return [*items[:at], (editlast.NAME, lambda: editlast.show(card_id)), *items[at:]]


def _open_list(reviewer: Any, menu: Any, title: str, items: list[Any]) -> None:
    from ..ui import menus

    menus.in_place(reviewer.mw, menu, title, items, gone=reviewer.showContextMenu)


@guard.safe(None)
def _fold(reviewer: Any, menu: Any) -> None:
    from aqt.qt import QAction

    from ..system import quietaudio

    in_menu = {a.text(): a for a in menu.actions() if not a.isSeparator()}
    for title, rows in _groups(reviewer):
        actions = [in_menu.get(row[0]) for row in rows]
        if title == "Audio" and quietaudio.off():  # Card Audio off: no audio rows
            for action in filter(None, actions):
                menu.removeAction(action)
            continue
        if len(rows) < 2 or any(a is None for a in actions):
            continue
        row = QAction(title + "\t›", menu)
        row.setProperty("kcFolded", True)
        items = _rows(rows) if title == "Audio" else _for_card(reviewer, _rows(rows))
        if title == "Card":
            items = _with_last(reviewer, items)
        row.triggered.connect(lambda _checked=False, t=title, items=items: _open_list(reviewer, menu, t, items))
        menu.insertAction(actions[0], row)
        for action in actions:
            menu.removeAction(action)
    # the folded rows as one group: no line between two of them
    shown = menu.actions()
    for before, action, following in zip(shown, shown[1:], shown[2:]):
        if action.isSeparator() and before.property("kcFolded") and following.property("kcFolded"):
            menu.removeAction(action)


# --- its switches ---------------------------------------------------------------------------------------------------


def _toggle_dark() -> None:
    """Once the menu has gone from the screen: a theme change with it still there restyles the open menu with the whole
    app, several times slower on the phone, and it stayed drawn meanwhile."""
    from aqt.qt import QTimer

    from ..bars import darkmode
    from ..ui import menus

    QTimer.singleShot(menus.CLOSE_MS, lambda: darkmode.set_dark(not is_night()))


@guard.safe(None)
def keep_toggles_open(menu: Any, refresh: Callable[[], None]) -> None:
    """A tap on a switch row (any checkable one) flips it and leaves the menu open. Rows that open something (Card Info,
    Options, a list) still close it, and so do those with `_kc_closes`. The release never reaches QMenu, which would
    close the menu; the row's own action runs, so Anki's function does too. refresh() then reads every switch's tick
    from what is true now."""
    from ..ui import menutouch

    refresh = guard.safe(None)(refresh)

    def flip(action: Any) -> bool:
        if not action.isCheckable() or action.menu() is not None or getattr(action, "_kc_closes", False):
            return False
        if not on("keep_toggles"):
            return False
        action.trigger()  # flips the tick and runs the row
        refresh()
        return True

    menutouch.stay_open(menu, flip)


@guard.safe(None)
def _auto_advance(reviewer: Any, menu: Any) -> Any:
    """Anki's Auto Advance row as a switch whether on or off: Anki makes a row checkable only while it is ticked."""
    from aqt.utils import tr

    label = tr.actions_auto_advance()
    row = next((a for a in menu.actions() if a.text() == label and a.menu() is None), None)
    if row is not None and not row.isCheckable():
        row.setCheckable(True)
        row.setChecked(bool(getattr(reviewer, "auto_advance_enabled", False)))
    return row


def _keep_open(menu: Any, awake_row: Any, dark: Any, reviewer: Any = None, auto: Any = None) -> None:
    dark._kc_closes = True  # the theme changes once the menu has gone (_toggle_dark)

    def refresh() -> None:
        awake_row.setChecked(awake.wanted())
        dark.setChecked(is_night())
        if auto is not None and auto.isCheckable():
            auto.setChecked(bool(getattr(reviewer, "auto_advance_enabled", False)))

    keep_toggles_open(menu, refresh)


def switch(menu: Any, text: str, checked: bool, run: Callable[[], None]) -> Any:
    """A checkable row for this menu, not in it yet."""
    from aqt.qt import QAction

    row = QAction(text, menu)
    row.setCheckable(True)
    row.setChecked(checked)
    row.triggered.connect(lambda _checked=False: run())
    return row


# --- the menu -------------------------------------------------------------------------------------------------------

_last_menu: list[Any] = []


@guard.safe(None)
def _free_last(menu: Any) -> None:
    """Anki builds a new ⋯ menu (with its Flag Card submenu, about 25 rows) at each opening, as a child of the main
    window, and never frees it; each one that sat hidden there was restyled at every theme change. The previous one is
    freed when the next is built; the last one is kept, as Back from Card › or Audio › opens it again."""
    from aqt.qt import QMenu

    from ..ui import menus

    if not isinstance(menu.parent(), QMenu):  # (☰ › Edit › More is Kioku's own, one menu that lasts)
        menus.free_before(_last_menu, menu)


def _menu(reviewer: Any, menu: Any) -> None:
    if not on("enabled"):
        return
    from aqt.qt import QAction

    from ..rwkv import rwkvprefs

    _free_last(menu)
    if on("more_condense"):
        _fold(reviewer, menu)
    # No keyboard hints ("Shift+A" after Auto Advance), which make the menu wider than the screen: Anki shows them after
    # this hook (qtMenuShortcutWorkaround), so menus.popup_ takes them out as it opens
    menu.setProperty("kcNoKeys", True)
    auto = _auto_advance(reviewer, menu)
    # under the text size rows (cardtext.py's hook ran before this one), above their separator
    actions = menu.actions()
    anchor = next((a for a in actions if a.isSeparator()), None)
    if not on("zoom_menu") or anchor is None or actions.index(anchor) > 3:
        anchor = menu.insertSeparator(actions[0])
    awake_row = switch(menu, awake.NAME, awake.wanted(), awake.toggle)
    dark = switch(menu, "Dark Mode", is_night(), _toggle_dark)
    menu.insertAction(anchor, awake_row)
    menu.insertAction(anchor, dark)
    if rwkvprefs.remaining_time() is not None:
        times = QAction(f"{rwkvprefs.TITLE}…", menu)
        times.triggered.connect(lambda _checked=False: rwkvprefs.open_dashboard())
        menu.insertAction(anchor, times)
    _keep_open(menu, awake_row, dark, reviewer, auto)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.reviewer_will_show_context_menu.append(_menu)
