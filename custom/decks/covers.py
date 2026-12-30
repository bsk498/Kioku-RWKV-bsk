"""Each deck's cover (`deck_covers`; Phone › Decks): its top-level parent has a small tile in a gradient of its own
with the deck's initial, before its name in the list and beside the title on its page and its subdecks' pages, so that
a page says at a glance which course it belongs to.

The colour comes from the deck's place among the others, so it is there with nothing to set; a deck's options (⋯, or
hold its row) › Cover Color changes it, and `cover_style` "match" gives every deck without one the background's colour.
Written into the page as Kioku makes it: no script, no pictures.
"""

from __future__ import annotations

import html
import re
from typing import Any

from ..config import on, value
from ..core import assets, guard
from . import deckread

COVERS = {  # name, from, to (iOS's system colours in pairs; white reads on each)
    "blue": ("Blue", "#4aa8ff", "#0a6ae8"),
    "indigo": ("Indigo", "#8d83ff", "#5145d8"),
    "purple": ("Purple", "#dd6cf0", "#a321c4"),
    "pink": ("Pink", "#ff7a9c", "#e8245a"),
    "red": ("Red", "#ff7b70", "#dd2f35"),
    "orange": ("Orange", "#ffb054", "#ee6c11"),
    "green": ("Green", "#5fd47e", "#1c9a48"),
    "mint": ("Mint", "#4fd6c6", "#0a968c"),
    "teal": ("Teal", "#48c9e0", "#0b86a6"),
    "graphite": ("Graphite", "#9a9aa3", "#5f5f69"),
}
_AUTO = ["blue", "orange", "green", "purple", "teal", "pink", "indigo", "red", "mint"]


def _wanted() -> bool:
    return on("deck_covers") and on("ios_pages")


def _chosen() -> dict[str, str]:
    return value("covers") or {}


def cover(root_id: int, place: int | None = None) -> str:
    """A top-level deck's cover: the one chosen, else by its place among the top-level decks (neighbours differ), else
    by its id."""
    chosen = _chosen().get(str(root_id))
    if chosen in COVERS:
        return chosen
    return _AUTO[(root_id if place is None else place) % len(_AUTO)]


def cover_colours(root_id: int, place: int | None = None) -> tuple[str, str]:
    """A cover's gradient: the deck's own, or the background's colour for every deck."""
    if str(value("cover_style")) == "match" and str(root_id) not in _chosen():
        from .deckskin import tint_rgb

        rgb = tint_rgb() or (124, 124, 132)
        top = tuple(round(c + (255 - c) * 0.18) for c in rgb)
        low = tuple(round(c * 0.78) for c in rgb)
        return "#" + bytes(top).hex(), "#" + bytes(low).hex()
    _name, a, b = COVERS[cover(root_id, place)]
    return a, b


def roots() -> dict[str, tuple[int, int]]:
    """Top-level decks by name: (id, place by id: the order they were made, which stays)."""
    tops = deckread.outermost()
    order = {i: n for n, i in enumerate(sorted(i for i, _name in tops))}
    return {name: (i, order[i]) for i, name in tops}


def initial(name: str) -> str:
    return next((ch.upper() for ch in name if ch.isalnum()), "•")


def _tile(root: tuple[int, int], name: str) -> str:
    a, b = cover_colours(*root)
    return f'<i class=kc-cover aria-hidden=true style="--a:{a};--b:{b}">{html.escape(initial(name))}</i>'


# --- in the list --------------------------------------------------------------------------------------------

_ROW = re.compile(
    r"(<tr class='deck[^']*' id='(\d+)'.*?<td class=decktd colspan=\d+>)((?:&nbsp;)*)"
    r"(<(?:a|span) class=collapse.*?</(?:a|span)>)",
    re.S,
)


@guard.safe(None)
def put_covers(_browser: Any, content: Any) -> None:
    """The tiles into the deck list Anki is making."""
    if not _wanted():
        return
    tiles = {root[0]: _tile(root, name) for name, root in roots().items()}

    def row(m: re.Match) -> str:
        tile = None if m[3] else tiles.get(int(m[2]))  # (m[3]: the spaces before a subdeck's name)
        return m[0] if tile is None else m[1] + m[4] + tile

    content.tree = _ROW.sub(row, content.tree)


def cover_html(name: str) -> str:
    """A deck's cover (its top-level deck's) for the sheet and the held deck's card (deckmenu)."""
    root = roots().get(name.split("::")[0])
    return "" if root is None else _tile(root, name.split("::")[-1])


def _options_menu(menu: Any, did: int) -> None:
    """Cover Color in a deck's options: its top-level deck's."""
    if not _wanted():
        return
    import aqt
    from aqt.qt import QCursor, QTimer, qconnect

    root = roots().get(aqt.mw.col.decks.name(did).split("::")[0])
    if root is None:
        return
    pos = QCursor.pos()

    def pick(key: str) -> None:
        from ..settings import undo

        undo.change({"covers": {**_chosen(), str(root[0]): key}}, "Cover Color")

    def choose() -> None:
        from ..ui import menus

        now = cover(*root)
        rows = [(label, (lambda k=key: pick(k)), key == now, None, (a, b)) for key, (label, a, b) in COVERS.items()]
        menus.show(aqt.mw, rows, pos, title="Cover Color")

    action = menu.addAction("Cover Color")
    qconnect(action.triggered, lambda _=False: QTimer.singleShot(0, choose))


# --- in a page's style ------------------------------------------------------------------------------------------


def page_css(kind: str) -> str:
    """What the covers add to the deck list's or a deck's page's style."""
    if not on("deck_covers"):
        return ""
    return assets.load("decks/covers.css") if kind == "DeckBrowser" else _title_css()


def _title_css() -> str:
    import aqt

    deck = deckread.known("deck") or aqt.mw.col.decks.current()
    name = str(deck["name"]).split("::")[0]
    root = roots().get(name)
    if root is None:
        return ""
    a, b = cover_colours(*root)
    # (into a CSS string: a letter, a digit or the dot, nothing that could end it)
    return assets.load("decks/covertitle.css", INITIAL=initial(name), A=a, B=b)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.deck_browser_will_render_content.append(put_covers)
    gui_hooks.deck_browser_will_show_options_menu.append(_options_menu)
