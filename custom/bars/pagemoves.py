"""From one screen to the next without its parts coming one by one (Phone › Appearance › Animations, `page_moves`).

- The page that goes fades out from the tap (page_leave.js). Its fade is cut short by the next page, which never waits
  for it.
- A deck's page grows out of the row that was tapped, the deck list settles back (page_enter.css). Only a real change
  of screen plays it, not the deck list drawing itself again with new counts.
- A review's page comes in one piece with its first card, on the colour the last card had (review_enter.js); its
  answer bar fades in with it.
- What a window's page shows fades in as it is put there: the editor, and Anki's own pages (Statistics, Deck Options,
  the congratulations), which are made up to a second after their window.

inplace.py leaves out what is under the id "kc-move" when it compares two pages.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import assets, pages, patch

COME_MS, COME_FROM = 160, 0.3  # not from nothing: Deck Options, busy just then, would be seen 0.1 s later than without
DEPTH = {"deckBrowser": 0, "overview": 1, "review": 2}
ANKI_PAGES = "data/web/sveltekit/index.html"


@dataclass
class _Move:
    way: str = ""  # "in" or "back", for the next page
    coming: bool = False  # the next answer bar's page follows a review's that comes in


_s = _Move()


def active() -> bool:
    return on("page_moves")


def _state_will_change(new: str, old: str) -> None:
    a, b = DEPTH.get(old), DEPTH.get(new)
    _s.way = "" if a is None or b is None or a == b else ("in" if b > a else "back")


def _part_css(what: str) -> str:
    """What comes in by itself, by its selector."""
    return assets.load("bars/part_enter.css", WHAT=what, FROM=COME_FROM, MS=COME_MS)


def _page_content(content: Any, context: Any) -> None:
    name = type(context).__name__
    way, _s.way = _s.way, ""
    _s.coming = bool(way) and name == "Reviewer" and active()
    if not active():
        return
    content.body += assets.script("bars/page_leave.js")
    if way:
        context.web.eval("window.kcLeave&&kcLeave();")  # (the page that is on the screen)
        content.head += _review_enter() if name == "Reviewer" else _page_enter(way)
    if name == "DeckBrowser":
        content.body += assets.script("bars/page_tap.js")


def _page_enter(way: str) -> str:
    css = assets.load("bars/page_enter.css", WAY=way)
    return f'<style id="kc-move">{css}</style>{assets.script("bars/page_from.js")}'


def _review_enter() -> str:
    from ..review.cardedge import last_colour

    script = assets.script("bars/review_enter.js", FROM=COME_FROM, MS=COME_MS, WAS=last_colour())
    return f'<style id="kc-move">{assets.load("bars/review_enter.css")}</style>{script}'


def _answer_bar(content: Any, _context: Any) -> None:
    coming, _s.coming = _s.coming, False
    if coming and active():
        content.head += f'<style id="kc-move">{_part_css("body")}</style>'


def _editor(content: Any, _context: Any) -> None:
    if active():
        content.head += f"<style>{_part_css('.note-editor')}</style>"


def _dress_anki_pages() -> None:
    import aqt.mediasrv as server

    @patch.around(server, "_builtin_data")
    def builtin_data(plain: Any, path: str) -> bytes:
        data = plain(path)
        if path == ANKI_PAGES and active():
            parts = _part_css("body > div > *")  # (where SvelteKit puts them)
            data = data.replace(b"</head>", f"<style>{parts}</style></head>".encode(), 1)
        return data


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    pages.dress(_page_content, "DeckBrowser", "Overview", "Reviewer")
    pages.dress(_answer_bar, "ReviewerBottomBar")
    pages.dress(_editor, "Editor")
    gui_hooks.state_will_change.append(_state_will_change)
    after_backend("motion (Anki's pages)", _dress_anki_pages)
