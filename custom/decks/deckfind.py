"""Search Decks and Due Only, two buttons beside the deck list's title (`deck_search`; Phone › Decks).

- Search Decks (the magnifying glass) puts a field in the title's place until the search is over. It finds a deck by
  words of its name or its parents', in any order, also in folded ones, as they are typed. What is found stands in the
  list's place, each deck with its parents and its counts, and a tap opens it as its row would.
  web/decks/deckfind.js does all of it with the names and counts that Python hands over when the search begins
  (`_decks`): those of the tree the list was drawn from. Nothing is counted for it, and RWKV isn't asked.
- Due Only (`due_only`, kept between starts) hides the decks with nothing to do today; parents of one that has stay,
  and "…" counts as due. The rows are hidden in the page (dueonly.js), so the fold of a deck, a sync and RWKV's counts
  are put in as ever (inplace.py), and Today adds up all of them. What a row can't tell the page is told it (`_stay`):
  a deck of zeros with something due in a folded one, and one that was just created, which would seem not to have been.
  An iPad's list beside the cards keeps to it too (sidebar.py).

RWKV counts the decks at each visit, and their last numbers stand meanwhile. Where those are all zeros and may well be
wrong, the next morning or after a sync, the list says that it is counting, here and in Today (today.js).

With no search and Due Only off a load costs the buttons' markup and no more.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any

from ..bars import accent, tabbar
from ..config import on, save
from ..core import assets, pages, patch
from . import tablename

HOLD_S = 3600  # RWKV's counts say something for this long, if only studied since
_open = [False]  # a deck is searched for: the page asks again when the counts have changed


@dataclass
class _Rows:
    """The rows that Due Only leaves although they show three zeros."""

    now: list[str] = field(default_factory=list)  # the decks, by the counts last looked at
    counting: bool = False  # RWKV is counting, and the last counts say little
    told: Any = None  # both and whether Due Only is on, as the page on the screen has them
    inside: dict[int, bool] = field(default_factory=dict)  # deck with decks in it -> one of those has something due
    made: set[int] = field(default_factory=set)  # decks created since the list was opened


_rows = _Rows()

_GLASS = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.1"'
    ' stroke-linecap="round"><circle cx="10.6" cy="10.6" r="6.6"/><path d="M15.6 15.6L20.4 20.4"/></svg>'
)
_SIFT = (  # (fewer and fewer lines; a check mark, as wide, while it is on)
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.8"'
    ' stroke-linecap="round" stroke-linejoin="round"><path class="kc-off" d="M3.5 7H20.5M7 12.5H17M10.3 18H13.7"/>'
    '<path class="kc-on" d="M5 12.6L10 17.4L19 7"/></svg>'
)
_CROSS = (
    '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4"'
    ' stroke-linecap="round"><path d="M7 7L17 17M17 7L7 17"/></svg>'
)


def _button(which: str, label: str, more: str = "") -> str:
    """(no <button>: on a phone Anki's shadow round those shows whatever a page's own style says)"""
    return f'<a href="#" role="button" draggable="false" id="{which}"{more}>{label}</a>'


# The title's line (the title comes into it, put), and what takes its place while a deck is searched for
HEAD = (
    '<div id="kc-head">TITLE<div class="kc-beside">'
    + _button("kc-due-only", f"{_SIFT}Due Only", ' aria-pressed="false"')
    + _button("kc-seek", _GLASS, ' aria-label="Search Decks"')
    + "</div></div>"
    f'<div id="kc-find"><label class="kc-field">{_GLASS}'
    '<input type="text" placeholder="Search Decks" aria-label="Search Decks" enterkeyhint="search" autocomplete="off"'
    ' autocorrect="off" autocapitalize="off" spellcheck="false">'
    + _button("kc-clear", _CROSS, ' aria-label="Clear"')
    + "</label>"
    + _button("kc-cancel", "Cancel")
    + "</div>"
)
FOUND = '<div id="kc-found"></div><div id="kc-said" role="status"></div>'
NONE_DUE = '<div id="kc-none"><span>Nothing due</span>' + _button("kc-show-all", "Show All") + "</div>"
_TITLE = re.compile(r'<h1 id="kc-large">.*?</h1>', re.S)  # (tabbar.py's, in the page by now if there is one)


def wanted() -> bool:
    return on("deck_search") and on("ios_pages")


def due_only() -> bool:
    """(without its button there would be no way to have the other decks back)"""
    return on("due_only") and wanted()


def searching() -> bool:
    return _open[0]


# --- the page -----------------------------------------------------------------------------------------------


def put(content: Any, browser: Any, css: list[str], js: list[str]) -> None:
    """Both into the page that is being made: beside its title, or in a line of their own over the Today card."""
    before = '<div id="kc-today">' if '<div id="kc-today">' in content.body else tablename.NAMED
    title = _TITLE.search(content.body)
    head = HEAD.replace("TITLE", title.group() if title else "", 1)
    content.body = content.body.replace(before, FOUND + before if title else head + FOUND + before, 1)
    if title:
        content.body = content.body.replace(title.group(), head, 1)
    content.body = content.body.replace(tablename.NAMED, NONE_DUE + tablename.NAMED, 1)
    css.append(assets.load("decks/deckfind.css", FILL=accent.fill(False), NFILL=accent.fill(True)))
    js += [assets.load("decks/dueonly.js"), assets.load("decks/deckfind.js")]
    _look(browser)
    shown = 'document.documentElement.classList.add("kc-due-only");' if due_only() else ""
    if shown or _rows.counting:  # (values of the moment, pageparts.py: a tap on Due Only doesn't load the page again)
        content.head += (
            f'<script id="kc-now-due">{shown}'
            f"kcStay={assets.as_js(_rows.now)};kcCounting={assets.as_js(_rows.counting)};</script>"
        )


def _look(browser: Any) -> None:
    from .deckfacts import facts

    waits = bool(getattr(browser, "_rwkv_pending_deck_ids", ()))
    _rows.now, _rows.counting = _stay(browser), waits and time.time() - facts.settled > HOLD_S


def _stay(browser: Any) -> list[str]:
    """The decks whose rows stay with three zeros: something in them is due (their own limit is used up, perhaps; the
    rows of a folded one's decks aren't there to say so), or they were just created. While RWKV counts the decks in one,
    what was known of it holds, as the last number does in its row; with nothing known they count as due, as "…" does.
    So does a deck that RWKV can't count, whose row says "?".

    Beside the rows and not in them: a row that differs is put in anew, and its last number would be gone."""
    data = getattr(browser, "_render_data", None)
    if data is None or not due_only():
        _rows.inside = {}  # (by the time it is on again that is long ago)
        return []
    waits, unknown = browser._rwkv_pending_deck_ids, browser._rwkv_unavailable_deck_ids
    was, now, out, made = _rows.inside, {}, [], set(_rows.made)

    def look(node: Any) -> bool | None:
        """Whether something is due here; None: RWKV will say."""
        did, below = int(node.deck_id), [look(child) for child in node.children]
        some, counts = bool(node.new_count or node.learn_count) or did in unknown, did in waits
        if below:
            now[did] = True in below or None in below and was.get(did, True)
            if now[did] and not some and (counts or not node.review_count):
                out.append(str(did))
            if any(int(child.deck_id) in made for child in node.children):
                made.add(did)  # (a new deck in a folded one has no row: that one's says that it is there)
        if some or True in below:
            return True
        return None if counts or None in below else bool(node.review_count)

    for child in data.tree.children:
        look(child)
    _rows.inside = now
    return out + [str(did) for did in sorted(made)]


def _tell(browser: Any) -> None:
    """The page on the screen has them as they are now."""
    if (now := _have()) != _rows.told:
        _rows.told = now
        browser.web.eval(f"window.kcStays && kcStays({', '.join(assets.as_js(v) for v in now)});")


def _have() -> tuple[list[str], bool, bool]:
    return _rows.now, _rows.counting, due_only()


def kept(browser: Any, tree: Any, current: int) -> set[int] | None:
    """The decks to show with Due Only in a list that has `tree`'s counts: those with something due by these or by the
    deck list's, their parents, and the current one with its parents. None: all of them."""
    if not due_only():
        return None
    from .deckfacts import look_at_counts

    known, out = look_at_counts(browser), set()
    waits = {*browser._rwkv_pending_deck_ids, *browser._rwkv_unavailable_deck_ids}
    waits |= {did for did, n in (known[1] if known else {}).items() if any(n)}

    def look(node: Any) -> bool:
        below = [look(child) for child in node.children]  # (all of them are asked)
        due = bool(node.new_count or node.learn_count or node.review_count or node.deck_id in waits)
        if keep := due or any(below) or node.deck_id == current:
            out.add(int(node.deck_id))
        return keep

    for child in tree.children:
        look(child)
    return out


# --- what the page asks ---------------------------------------------------------------------------------


def _decks(browser: Any) -> list[list[Any]]:
    """Every deck in the list's order: id, name, its parents' names, new, learning, due."""
    data = getattr(browser, "_render_data", None)
    if data is None:
        return []
    waits, out = browser._rwkv_pending_deck_ids, []

    def add(node: Any, up: str) -> None:
        name = str(node.name)
        due = "…" if node.deck_id in waits else int(node.review_count)
        out.append([str(node.deck_id), name, up, int(node.new_count), int(node.learn_count), due])
        for child in node.children:
            add(child, f"{up} › {name}" if up else name)

    for child in data.tree.children:
        add(child, "")
    return out


def _said(message: str, browser: Any) -> Any:
    what, _, rest = message.partition(":")
    if what == "decks":
        _open[0] = True
        return _decks(browser)
    if what == "end":
        _open[0] = False
        tabbar.list_again()
    elif what == "due":
        save({"due_only": rest == "1"})
        _rows.told = None  # (told in any case: what was sent before the tap may arrive after it)
        _look(browser)
        _tell(browser)
    return None


def _drawn(browser: Any) -> None:
    """The list was drawn or counted again: the page has the rows that stay, and what is found shows those counts."""
    _tell(browser)
    if _open[0]:
        browser.web.eval("window.kcFound && kcFound();")


def counted(browser: Any) -> None:
    """RWKV's counts were written into the page."""
    from .deckfacts import facts

    if not browser._rwkv_pending_deck_ids:
        facts.settled = time.time()
    _look(browser)
    _drawn(browser)


def _new_page() -> None:
    _open[0], _rows.told = False, _have()


def _state(new: str, old: str) -> None:
    if new == "deckBrowser" != old:
        _rows.made.clear()


def _patch() -> None:
    import aqt.deckbrowser as module

    @patch.around(module, "add_deck_dialog")
    def add_deck_dialog(plain: Any, **more: Any) -> Any:
        """Create Deck under the list: Anki doesn't say that it has worked, the new row does."""
        op = plain(**more)
        return op and op.success(lambda out: _rows.made.add(int(out.id)))


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend
    from . import inplace

    pages.listen("kcfind", _said, "DeckBrowser")
    gui_hooks.deck_browser_did_render.append(_drawn)
    gui_hooks.state_will_change.append(_state)
    inplace.when_loaded.append(_new_page)
    after_backend("a new deck with Due Only on", _patch)
