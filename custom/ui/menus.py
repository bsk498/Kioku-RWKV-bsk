"""Popup menus at a touch size: ☰, ⋯, a deck's gear, Add and Export, the browser's menus and the choices in Settings.

Qt's own menus have rows 3 px apart in small text and a blue hover highlight. Here rows are 44 tall in 17 px text, a
press is grey and the chosen row of a choice has a tick (sheets.menus, added through Anki's style_did_init), with the
round panel over them (menupanel) and a finger's ways of using them (menutouch).

`show` opens the kit's own lists, one at a time: a row with a submenu (File, Tools, an add-on's own) replaces the list
with that submenu's rows, under a row that names it and goes back. Qt opens a submenu beside its parent, which on a
phone covers the parent or runs off the screen. The rows are Anki's own actions, with their ticks, greyed states and
effects, without keyboard hints and the desktop's underlined shortcut letters. Menus that Anki and add-ons open from
Python (`QMenu.popup`, `QMenu.exec`) are dressed the same way as they open, and with a parent their submenus open in
place too.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any

from aqt.qt import QAction, QMenu, QPoint, Qt, QTimer

from ..config import on
from ..core import patch
from ..core.state import is_night, unmarked
from . import menupalette, menupanel, menuplace, menutouch, sheets
from .look import NO_LIMIT, ROUND
from .menupalette import Palette
from .sheets import polish

logger = logging.getLogger(__name__)

BACK = "‹  Back"
CLOSE_MS = 40  # long enough for iOS to take the menu off the screen first
_open: list[Any] = []  # the menu on screen, kept alive


def _literal(text: str) -> str:
    """A text of the kit's as Qt shows it: it reads a lone & as a shortcut's mark ("Pharm & Micro" in a choice)."""
    return text.replace("&", "&&")


def _no_mnemonic(text: str) -> str:
    """An action's text without the desktop's shortcut letter; a real & ("&&") stays one."""
    return _literal(unmarked(text))


# --- a list of the kit's ------------------------------------------------------------------------


def show(
    parent: Any,
    items: list[Any],
    pos: QPoint,
    back: Callable[[], Any] | None = None,
    align_right: bool = False,
    title: str | None = None,
    corner: Any = None,
) -> None:
    """A menu of items at pos. An item is one of

    - a QAction, shown as it is; one with a submenu opens it as the next list;
    - (text, function), then as far as needed: ticked (True, False or None), now, (from, to). now runs as the row is
      tapped, function once the menu is off the screen; the two colours make a square at the row's end;
    - (text, [items]): a list that opens in place of this one;
    - a Palette (menupalette.py): choices side by side in one row;
    - None: a separator.

    back is what the Back row at the top runs, title names the list there. align_right: the menu's right edge at pos (a
    choice's menu under its value). corner, (right, bottom): that corner of the menu at pos, for a list in place of a
    menu that opened there (menuplace.corner)."""
    _List(parent, items, pos, back, align_right, title, corner).open(in_place=back is not None)


@dataclass
class _List:
    """One list and where it is: what Back to it opens again."""

    parent: Any
    items: list[Any]
    pos: QPoint
    back: Callable[[], Any] | None = None
    align_right: bool = False
    title: str | None = None
    corner: Any = None

    def then(self, items: list[Any], title: str) -> None:
        """The list of one of this one's rows, once this menu has closed. It keeps this one's place and alignment."""
        next_ = replace(self, items=items, title=title, back=lambda: self.open(in_place=True))
        QTimer.singleShot(0, lambda: next_.open(in_place=True))

    def open(self, in_place: bool) -> None:
        """in_place: where another list was, at once (iOS swaps them, no fade)."""
        menu, kept = _menu_for(self.parent)
        items = _tidy(self.items)
        self._fill(menu, items)
        if any(isinstance(item, Palette) for item in items) and not menupalette.fits(menu):
            menu.clear()
            self._fill(menu, [item.as_list() if isinstance(item, Palette) else item for item in items])
        if any(a.isCheckable() for a in menu.actions()):
            menu.setProperty("kcChecks", True)  # room for the tick at the leading side
        menutouch.back(menu, self.back)
        _open[:] = [menu]
        if not kept:
            menu.aboutToHide.connect(menu.deleteLater)
        menupanel.dress(menu)
        if in_place:
            menu.setProperty("kcNoFadeOnce", True)
        menupanel.mark_rows(menu)
        if kept:
            _polish_kept(menu)
        if self.corner is not None:
            at = menuplace.at_corner(menu, self.pos, *self.corner)
        else:
            at = menuplace.place(menu, self.pos, self.align_right)
        menutouch.attach(menu)  # (here too: _opening leaves menus alone while every change of the kit's is off)
        menu.popup(at)

    def _fill(self, menu: QMenu, items: list[Any]) -> None:
        self._head(menu)
        for item in items:
            self._add(menu, item)

    def _head(self, menu: QMenu) -> None:
        back = self.back
        if back is None:
            return
        if menupanel.active() and self.title:
            # the list's name where the rows' text starts, the chevron in the leading column (where ticks go)
            head = menu.addAction(_no_mnemonic(self.title), lambda: QTimer.singleShot(0, back))
            head.setProperty("kcBack", True)
            font = head.font()
            font.setBold(True)
            head.setFont(font)
            menu.setProperty("kcChecks", True)
        else:
            menu.addAction(BACK, lambda: QTimer.singleShot(0, back))
        menu.addSeparator()

    def _add(self, menu: QMenu, item: Any) -> None:
        if item is None:
            menu.addSeparator()
        elif isinstance(item, tuple):
            text, act, ticked, now, colours = (*item, None, None, None)[:5]
            if isinstance(act, list):
                row = menu.addAction(_literal(text) + "\t›")
                row.triggered.connect(lambda _checked=False: self.then(act, _literal(text)))
                return
            row = menu.addAction(_literal(text))
            if ticked is not None:
                row.setCheckable(True)
                row.setChecked(bool(ticked))
            row.triggered.connect(lambda _checked=False: _run(now, act))
            if colours:
                menupanel.swatch(menu, row, colours)
        elif isinstance(item, Palette):
            item.put(menu, lambda run: _run(None, run))
        elif item.menu() is not None:
            row = menu.addAction(_no_mnemonic(item.text()) + "\t›")
            row.setEnabled(item.isEnabled())
            row.triggered.connect(lambda _checked=False: self.then(_filled(item), _title(item)))
        else:
            menu.addAction(_stand_in(menu, item))


def _tidy(items: list[Any]) -> list[Any]:
    """The rows to show, None for a separator: hidden ones out, and no separator first, last or twice in a row."""
    out: list[Any] = []
    for item in items:
        if item is None or isinstance(item, QAction) and item.isSeparator():
            if out and out[-1] is not None:
                out.append(None)
        elif isinstance(item, (tuple, Palette)) or item.isVisible():
            out.append(item)
    while out and out[-1] is None:
        out.pop()
    return out


def _filled(action: QAction) -> list[Any]:
    """The rows of an action's submenu. Some fill themselves as they open."""
    sub = action.menu()
    if sub is None:  # (taken away while the list was open)
        return []
    try:
        sub.aboutToShow.emit()
    except Exception:
        logger.exception("filling %s", action.text())
    return list(sub.actions())


def _title(action: QAction) -> str:
    return action.text().split("\t")[0]


def _stand_in(menu: QMenu, action: QAction) -> QAction:
    """A row for one of Anki's actions that runs it once the menu is gone: triggered in the menu, its work (opening
    Browse, Preferences) would run with the menu still on the screen."""
    row = QAction(action.icon(), _no_mnemonic(action.text()), menu)
    row.setEnabled(action.isEnabled())
    if action.isCheckable():
        row.setCheckable(True)
        row.setChecked(action.isChecked())
    row.setToolTip(action.toolTip())
    row.setShortcutVisibleInContextMenu(False)
    row.triggered.connect(lambda _checked=False: QTimer.singleShot(CLOSE_MS, lambda: _trigger(action)))
    return row


def _trigger(action: QAction) -> None:
    try:
        if action.isEnabled():
            action.trigger()
    except RuntimeError:  # deleted meanwhile
        pass


def _run(now: Callable[[], Any] | None, func: Callable[[], Any]) -> None:
    """A row's quick part (its new value shown) at once, its work once the menu is off the screen: a theme change or
    Preferences opening would keep the menu up until it was done."""
    if now is not None:
        try:
            now()
        except Exception:
            logger.exception("menu row")
    QTimer.singleShot(CLOSE_MS, func)


# --- the window's menu, kept --------------------------------------------------------------------


def _menu_for(parent: Any) -> tuple[Any, bool]:
    """(the menu for a list, whether it is kept): one a window, its rows replaced at each opening. A new QMenu each time
    is a new native window on iOS (a view, a Metal layer, a backing store) for every ☰, ⋯ list and choice."""
    holder = parent.window() if parent is not None else None
    if holder is None or not on("keep_menus"):
        return QMenu(parent), False
    kept = getattr(holder, "_kc_menu", None)
    try:
        if kept is not None:
            if kept.isVisible():
                return QMenu(parent), False  # (still open: a one-off beside it)
            if kept.property(ROUND) in (None, menupanel.active()):
                kept.clear()
                for name in ("kcChecks", "kcIcons"):
                    kept.setProperty(name, False)
                kept.setMaximumHeight(NO_LIMIT)  # (menuplace.keep_safe caps a list to the screen as it was then)
                return kept, True
            kept.deleteLater()  # (the setting changed since: a shown menu can't change its look)
    except RuntimeError:  # deleted with its window
        pass
    holder._kc_menu = menu = QMenu(holder)
    return menu, True


def _polish_kept(menu: Any) -> None:
    """The kept menu in the style sheet's rules for rows with ticks or symbols, when that differs from last time."""
    looks = (bool(menu.property("kcChecks")), bool(menu.property("kcIcons")))
    if getattr(menu, "_kc_polished", None) != looks:
        menu._kc_polished = looks
        polish(menu)


# --- menus that Anki and add-ons open -----------------------------------------------------------


def _wrap_menus() -> None:
    """Every menu opened from Python is dressed and answers a finger. (Qt opens some itself, a text field's own: those
    keep Qt's look.)"""

    @patch.around(QMenu, "popup")
    def popup(plain: Any, menu: Any, *args: Any, **kwargs: Any) -> Any:
        args = _opening(menu, args, popup=True)
        result = plain(menu, *args, **kwargs)
        if on("enabled") and args and isinstance(args[0], QPoint):
            menuplace.unclamp(menu, args[0])
        return result

    @patch.around(QMenu, "exec")
    def exec_(plain: Any, menu: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(menu, QMenu):  # (QMenu.exec(actions, pos) has a list here)
            args = _opening(menu, args, popup=False)
        return plain(menu, *args, **kwargs)


def _opening(menu: Any, args: tuple[Any, ...], popup: bool) -> tuple[Any, ...]:
    """menu is about to open; where, with its panel, not its shadow's margin, at the place asked for."""
    if not on("enabled"):
        return args
    try:
        _no_keys(menu)
        _ticks(menu)
        at = args[0] if args and isinstance(args[0], QPoint) else None
        back = menu.property("kcNoFadeOnce")  # (opened again by Back, where its window was)
        if menu.property(ROUND) is None:  # the first time, and not one of the kit's (they are dressed and placed)
            menupanel.dress(menu)
            menu._kc_theirs = True
        if at is not None and not back:
            menu._kc_from = at
            if getattr(menu, "_kc_theirs", False):
                args = (menuplace.place(menu, at), *args[1:])
        menutouch.attach(menu)
        if popup:  # (after exec the menu may be gone, and what its rows open with it)
            _lists_in_place(menu)
    except Exception:
        logger.exception("menu")
    return args


def _ticks(menu: Any) -> None:
    """A menu with rows that can be ticked (the browser's columns, a sort order) shows iOS's tick at the leading side of
    the ticked rows, instead of a desktop check box on every row."""
    if menu.property("kcChecks") is None and any(a.isCheckable() and a.isVisible() for a in menu.actions()):
        menu.setProperty("kcChecks", True)
        if menu.testAttribute(Qt.WidgetAttribute.WA_WState_Polished):
            polish(menu)


def _no_keys(menu: Any) -> None:
    """A menu marked kcNoKeys (the review ⋯ menu) shows no keyboard hints: Anki turns them on for every row after the
    hook that builds the menu has run, so they come off here, before it is sized."""
    if menu.property("kcNoKeys") is True:
        for action in menu.actions():
            if action.isShortcutVisibleInContextMenu():
                action.setShortcutVisibleInContextMenu(False)


def _lists_in_place(menu: Any) -> None:
    """A row of one of Anki's menus that opens a submenu (a deck's gear: RWKV ›) opens it as a list in place of the
    menu, as ☰'s rows do. Qt would open it beside the menu from its own code: a square desktop menu over the round
    panel. Only for a menu with a parent, as Back opens it again."""
    parent = menu.parentWidget()
    if parent is None:
        return
    for action in menu.actions():
        if action.menu() is None or not action.isVisible():
            continue
        row = QAction(_no_mnemonic(action.text()) + "\t›", menu)
        row.setEnabled(action.isEnabled())
        row.triggered.connect(lambda _checked=False, a=action: in_place(parent, menu, _title(a), _filled(a)))
        menu.insertAction(action, row)
        menu.removeAction(action)


def in_place(parent: Any, menu: Any, title: str, rows: Any, gone: Callable[[], None] | None = None) -> None:
    """A list in the corner of the menu's panel that it was opened from; Back opens the menu again where it was, or
    does `gone` if the menu went with its window."""
    where = menu.pos()
    at, *corner = menuplace.corner(menu)

    def back() -> None:
        try:
            menu.setProperty("kcNoFadeOnce", True)
            menu.popup(where)
        except RuntimeError:  # freed meanwhile
            if gone is not None:
                gone()

    QTimer.singleShot(0, lambda: show(parent, rows, at, back, title=title, corner=corner))


# --- menus Anki never frees ---------------------------------------------------------------------


def free_before(kept: list[Any], menu: Any) -> None:
    """Free the menu in kept, unless it is this one or open; this one is kept in its place."""
    while kept:
        old = kept.pop()
        try:
            if old is not menu and not old.isVisible():
                old.deleteLater()
        except RuntimeError:  # gone already
            pass
    kept.append(menu)


_gears: list[Any] = []


def _free_gear(menu: Any, _deck_id: Any = None) -> None:
    """Anki builds a deck's gear menu at each tap and never frees it: a hidden native window for each, for the rest of
    the session. The one before is freed when the next is built; the last stays, as Back from its list opens it
    again."""
    free_before(_gears, menu)


def _style(buf: str) -> str:
    """Anki's style sheet for the application, with the kit's after it."""
    try:
        return buf + "\n" + sheets.app(is_night()) if on("enabled") else buf
    except Exception:
        logger.exception("menu style")
        return buf


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.style_did_init.append(_style)
    gui_hooks.main_window_did_init.append(_wrap_menus)
    gear = getattr(gui_hooks, "deck_browser_will_show_options_menu", None)
    if gear is not None:  # (an update may take it away: the menus are then kept, as Anki has them)
        gear.append(_free_gear)
