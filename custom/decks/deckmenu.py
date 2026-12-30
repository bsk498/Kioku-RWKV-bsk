"""A deck's actions as iOS offers them (Phone › Decks).

- `deck_swipe`: a row swiped left has Options, Rename and Delete under it, swiped right Study. It stays open until one
  is tapped or anything else is touched.
- `deck_hold`: a held row lifts out as a small card with its counts over the blurred page, its menu under it.
- `deck_drag`: held and moved, the deck is carried, and becomes a subdeck of the one it is dropped on. A subdeck carried
  to the top of the list, or anywhere above it, goes to the main list, out of its parent. Anki's own move
  (reparent_decks), so Undo takes it back. The list stays in Anki's order, by name.
- `deck_sheet`: the ⋯ at a row's end opens a sheet from the bottom, dragged down to close.

In the menu and the sheet is what Anki's own menu for the deck holds, add-ons' and RWKV's actions included: Anki builds
its menu, the page draws it, and a tap runs Anki's own action. Delete asks first, since a swipe is easier to do by
accident than a menu.

The deck list's page draws all of it (web/decks/deckmenu.js). That script, 20 KB with its style, is sent only when it is
first needed: rowswipe.js asks for it as a row starts to move, `_eval` before a sheet or a menu. Most visits to the deck
list open a deck and nothing else, and load none of it.
"""

from __future__ import annotations

import contextlib
import logging
import re
from typing import Any

from ..config import on
from ..core import assets, guard, pages, patch
from ..core.state import anki_text, is_night, unmarked
from . import covers

logger = logging.getLogger(__name__)

_s: dict[str, Any] = {
    "menu": None,  # Anki's menu whose rows the page shows, kept until the next one
    "actions": [],  # its actions, as those rows are ordered
    "did": 0,  # whose it is
    "dim": 0,  # what is over the page: 1 a sheet or a question, 2 a held deck's menu (edgeback.py asks)
    "loaded": False,  # the page has the script
}
SHADE = (0, 0.26, 0.14)  # over the bars, by that


def _active(key: str) -> bool:
    return on(key) and on("ios_pages")


# --- Anki's own menu, read --------------------------------------------------------------------------

_anki_options: list[Any] = [None]  # DeckBrowser._showOptions without the sheet


def _anki_menu(did: int) -> Any:
    """The menu Anki makes for a deck (add-ons' and the RWKV actions with it), not shown."""
    import aqt
    import aqt.deckbrowser as module

    made: list[Any] = []
    real = module.QMenu

    class Kept(real):  # type: ignore[misc,valid-type]
        def __init__(self, *args: Any) -> None:
            super().__init__(*args)
            made.append(self)

        def popup(self, *_args: Any) -> None:
            pass

        def exec(self, *_args: Any) -> None:
            pass

    module.QMenu = Kept
    try:
        _anki_options[0](aqt.mw.deckBrowser, str(did))
    finally:
        module.QMenu = real
    return made[0] if made else None


def _text(action: Any) -> str:
    """An action's words, without its shortcut."""
    return unmarked(action.text()).split("\t")[0]


def _rows(menu: Any) -> tuple[list[dict[str, Any]], list[Any]]:
    """The menu's actions for the page, and the actions themselves in the same order: Anki's and add-ons' own, a
    submenu's under its name, Delete last."""
    icons = {
        anki_text("actions_rename", "Rename"): "rename",
        anki_text("actions_options", "Options"): "options",
        anki_text("actions_export", "Export"): "export",
        anki_text("actions_delete", "Delete"): "delete",
        "Cover Color": "colour",
    }
    plain: list[tuple[dict[str, Any], Any]] = []
    grouped: list[tuple[dict[str, Any], Any]] = []
    danger: list[tuple[dict[str, Any], Any]] = []
    for action in menu.actions():
        if action.isSeparator() or not action.isVisible():
            continue
        text = _text(action)
        if (sub := action.menu()) is not None:
            icon = "rwkv" if "rwkv" in text.lower() else "more"
            grouped += [
                ({"text": _text(a), "group": text, "icon": icon}, a)
                for a in sub.actions()
                if not a.isSeparator() and a.isVisible() and a.isEnabled()
            ]
        elif action.isEnabled():
            icon = icons.get(re.sub(r"[.…]+$", "", text), "more")
            row = {"text": text, "group": "", "icon": icon, "danger": icon == "delete"}
            (danger if row["danger"] else plain).append((row, action))
    ordered = plain + grouped + danger
    return [row for row, _a in ordered], [a for _row, a in ordered]


def _counts(did: int) -> str:
    """ "12 new · 3 learning · 148 due" from the list's own tree (nothing counted again)."""
    import aqt

    data = getattr(aqt.mw.deckBrowser, "_render_data", None)
    node = aqt.mw.col.decks.find_deck_in_tree(data.tree, did) if data is not None else None
    if node is None:
        return ""
    parts = [
        f"<b class=kd-{cls}>{int(n)}</b> {word}"
        for n, cls, word in (
            (node.new_count, "n", "new"),
            (node.learn_count, "l", "learning"),
            (node.review_count, "r", "due"),
        )
        if n
    ]
    return " · ".join(parts) or "Nothing due"


def _read(did: int) -> dict[str, Any] | None:
    """What the page shows for a deck; its menu is kept, and the one before it goes."""
    import aqt

    menu = _anki_menu(did)
    if menu is None:
        return None
    rows, actions = _rows(menu)
    old, _s["menu"], _s["actions"], _s["did"] = _s["menu"], menu, actions, did
    if old is not None:
        with contextlib.suppress(RuntimeError):  # (gone with its window)
            old.deleteLater()
    decks = aqt.mw.col.decks
    # what deleting it does, where that isn't the usual: a filtered deck only lends its cards
    why = "Its cards go back to their own decks." if decks.is_filtered(did) else ""
    return {"did": str(did), "name": str(decks.name(did)), "rows": rows, "why": why}


def _open(did: int, how: str) -> bool:
    """The deck's menu read from Anki and handed to the page ("sheet" or "menu")."""
    data = _read(did)
    if data is None:
        return False
    data |= {"how": how, "counts": _counts(did), "cover": covers.cover_html(data["name"])}
    data["name"] = data["name"].split("::")[-1]
    _eval(f"kcDeck({assets.as_js(data)});")
    return True


def _confirmed_delete(did: int) -> None:
    """Swiped to Delete: the page asks, as it does for the menu's Delete."""
    data = _read(did)
    at = next((k for k, row in enumerate(data["rows"]) if row.get("danger")), None) if data else None
    if data is not None and at is not None:
        data["name"] = data["name"].split("::")[-1]
        _eval(f"kcDeckAsk({assets.as_js(data)}, {at});")


def _patch() -> None:
    from aqt.deckbrowser import DeckBrowser

    _anki_options[0] = DeckBrowser._showOptions

    @patch.around(DeckBrowser, "_showOptions")
    def show_options(plain: Any, self: Any, did: str) -> None:
        """The ⋯ (or the row held, with only the sheet on)."""
        try:
            if _active("deck_sheet") and _open(int(did), "sheet"):
                return
        except Exception:
            logger.exception("a deck's sheet: Anki's menu instead")
        plain(self, did)


# --- what the page asks ---------------------------------------------------------------------------------


def _said(message: str, _context: Any) -> None:
    import aqt
    from aqt.qt import QTimer

    what, _, rest = message.partition(":")
    first, _, second = rest.partition(":")
    browser = aqt.mw.deckBrowser
    if what == "load":
        _eval("")
    elif what == "lift":
        from ..input import haptics

        _eval("")
        haptics.impact(1, "deck_drag")
    elif what == "move":
        _move(int(first), int(second))
    elif what == "dim":
        _dim(max(0, min(2, int(first or 0))))
    elif what == "hold":
        if not _open(int(first), "menu"):
            _anki_options[0](browser, first)
    elif what == "run":
        if int(first) == _s["did"] and 0 <= int(second) < len(_s["actions"]):
            QTimer.singleShot(0, _s["actions"][int(second)].trigger)
    elif what == "do":  # (a button under a row slid aside)
        if first == "delete":
            _confirmed_delete(int(second))
        elif first == "rename":
            QTimer.singleShot(0, lambda: browser._rename(int(second)))
        elif first == "options":
            QTimer.singleShot(0, lambda: browser._options(int(second)))


def _move(did: int, target: int) -> None:
    """The deck into another, or (0) to the top level: Anki's own move, which Undo takes back."""
    import aqt
    from aqt.operations.deck import reparent_decks
    from aqt.utils import tooltip

    decks = aqt.mw.col.decks
    name = str(decks.name(did))
    into = str(decks.name(target)) if target else ""
    if (
        did == target
        or (into + "::").startswith(name + "::")
        or (target and decks.is_filtered(target))
        or name.rpartition("::")[0] == into
    ):
        return

    def moved(_out: Any) -> None:
        # (Anki adds a + to a name that the list has already)
        said = f"Moved into {into.split('::')[-1]}" if target else f"{decks.name(did)} is now in the main list"
        tooltip(said, parent=aqt.mw)

    logger.info("a deck dragged %s", "into another" if target else "to the top level")
    reparent_decks(parent=aqt.mw, deck_ids=[did], new_parent=target).success(moved).run_in_background()


# --- the bars, under what is open -------------------------------------------------------------------------


def _dim(level: int) -> None:
    """The top bar and the strip behind the status bar go with the page."""
    import aqt

    from ..bars import strip

    _s["dim"] = level
    web = getattr(aqt.mw, "toolbarWeb", None)
    if web is not None:
        web.eval(assets.load("decks/bardim.js", SHADE=SHADE[level]))
    strip.dim(SHADE[level])


@guard.safe(None)
def _undim(*_args: Any) -> None:
    """Another screen, or another page of this one: what was open went with it."""
    if _s["dim"]:
        _dim(0)


# --- the script -----------------------------------------------------------------------------------------------


def _config() -> dict[str, Any]:
    from ..bars import accent

    night = is_night()
    grey = "#636366" if night else "#8e8e93"
    return {
        "swipe": _active("deck_swipe"),
        "left": [
            {"key": "options", "text": anki_text("actions_options", "Options"), "icon": "options", "colour": grey},
            {"key": "rename", "text": anki_text("actions_rename", "Rename"), "icon": "rename", "colour": "#ff9500"},
            {"key": "delete", "text": anki_text("actions_delete", "Delete"), "icon": "delete", "colour": "#ff383c"},
        ],
        "right": [{"key": "study", "text": "Study", "icon": "study", "colour": accent.colour(night)}],
        "words": {
            "ask": "Delete “%s”?",
            "why": "Its cards and any decks inside it are deleted too. You can undo this.",
            "cancel": anki_text("actions_cancel", "Cancel"),
            "drag": "Drop it on a deck",
            "into": "Into %s",
            "top": "Move to the Main List",
            "out": "To the main list",
        },
    }


def load_js() -> str:
    """The script with its style, for a page that hasn't them."""
    from ..bars import accent

    # (the covers' own, where the list has none of it: with them on it would undo the size `density` gives them)
    css = "" if on("deck_covers") else assets.load("decks/covers.css") + "\n"
    style = accent.paint(css + assets.load("decks/deckmenu.css"))
    return assets.load("decks/deckmenu.js", STYLE=style, CONFIG=_config()) + "\n"


def _eval(js: str) -> None:
    import aqt

    if not _s["loaded"]:
        _s["loaded"] = True
        js = load_js() + js
    if js:
        aqt.mw.web.eval(js)


def _new_page() -> None:
    _s["loaded"] = False
    _undim()


def _page_content(content: Any, _browser: Any) -> None:
    from . import inplace

    if not inplace.may_stay(inplace.LIST):  # (when_loaded says so too, unless an update moved what that hangs on)
        _new_page()
    if _active("deck_swipe"):
        content.body += assets.script("decks/rowswipe.js")


def hold_command() -> str:
    """What the page sends, before the deck's id, when a row is held (hold.js)."""
    return "kcdk:hold:" if _active("deck_hold") else "opts:"


def drag_wanted() -> bool:
    return _active("deck_drag")


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend
    from . import inplace

    inplace.when_loaded.append(_new_page)
    pages.dress(_page_content, "DeckBrowser")
    pages.listen("kcdk", _said)
    gui_hooks.state_did_change.append(_undim)
    after_backend("a deck's menu", _patch)
