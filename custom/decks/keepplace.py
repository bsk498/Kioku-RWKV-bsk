"""Back on the deck list, it is where it was, with the deck just left in view (no setting).

Each time Kioku shows the deck list it is a new page, which would open at its top: with some hundred decks, every way
back from a deck ended in scrolling to where one had been. Now the page that goes notes how far down it was and which
rows were in view (web/decks/place.js, in the web view's own session storage: nothing is asked of Python for it), and
the next one is put there before it is first drawn:

- The row of the deck just left, Anki's `current`, is where it was on the screen, or else the first of the others that
  were in view. With nothing changed that is the same place to the pixel.
- If that row wasn't in view and isn't now, it comes to the middle; if only an edge of it was, it is moved clear of the
  bars. A deck in a folded one: its nearest parent that has a row (`_near`).
- Where the list was scrolled the row lights up for a moment, once.
- With Due Only on, rows also go and come later, as RWKV's counts arrive: the place is kept then too (kcHold).

It opens at its top after a start, for another profile, and when Decks is asked for on the list itself.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

from ..core import assets, guard

CURRENT = "<tr class='deck current'"


@dataclass
class _Visits:
    name: str | None = None  # the profile
    who: int = 0  # profiles so far: what another one's page noted says nothing here
    count: int = 0  # times the list was come to from another screen
    back: bool = False  # ...the last time from a deck
    top: bool = False  # asked for on the list itself: its next page, if there is one, opens at the top
    mark: bool = False  # a controller's mark is to go to the deck just left


_s = _Visits()


def returns() -> bool:
    """The list's next page opens where the last one was."""
    return _s.count > 1 and not _s.top


def _state(new: str, old: str) -> None:
    if new != "deckBrowser":
        return
    import aqt

    name = str(getattr(getattr(aqt.mw, "pm", None), "name", None) or "")
    if name != _s.name:
        _s.name, _s.who, _s.count = name, _s.who + 1, 0
    _s.top = new == old
    if new != old:
        _s.count += 1
        _s.back = _s.mark = old in ("overview", "review")


def _near(data: Any) -> int:
    """The row for a current deck that has none: the outermost folded deck it is in; 0: not in the list."""

    def look(node: Any, folded: int) -> int:
        if node.deck_id == data.current_deck_id:
            return folded
        folded = folded or (int(node.deck_id) if node.collapsed else 0)
        return next((got for child in node.children if (got := look(child, folded))), 0)

    return next((got for child in data.tree.children if (got := look(child, 0))), 0)


def _rows(node: Any) -> Iterator[int]:
    """The decks that have a row, from the top."""
    for child in node.children:
        yield int(child.deck_id)
        if not child.collapsed:
            yield from _rows(child)


@guard.safe(None)
def _mark(browser: Any, did: int) -> None:
    """The row a controller has marked: Kioku brings it into view each time the list is drawn, wherever that is. So it
    is the deck just left. If Due Only hides that one it is the next below it, or else above: from no row, or one that
    isn't in view, Kioku would go on from the list's first."""
    from kioku import gamepad

    from . import deckfind

    pads = gamepad.instance()
    if pads is None or pads.actions.deck_id is None:
        return
    tree = browser._render_data.tree
    keep = deckfind.kept(browser, tree, 0) if did else None
    if keep is not None and did not in keep:
        rows = list(_rows(tree))
        at = rows.index(did)
        did = next((d for d in rows[at:] + rows[:at][::-1] if d in keep), 0)
    pads.actions.deck_id = str(did) if did else None


def head(content: Any, browser: Any) -> str:
    """For the page's head: what is known here, and the script. A value of the moment (pageparts.py), so the page that
    stays on the screen isn't held against it."""
    from . import inplace

    data = getattr(browser, "_render_data", None)
    near = _near(data) if data is not None and CURRENT not in content.body else 0
    now = {"who": _s.who, "n": _s.count, "back": _s.back, "near": str(near or ""), "top": _s.top}
    now["late"] = inplace.bare()  # (something under the rows is still to come)
    _s.top = False
    if _s.mark and data is not None:
        _s.mark = False
        _mark(browser, near or (int(data.current_deck_id) if CURRENT in content.body else 0))
    return f'<script id="kc-now-place">kcPlace={assets.as_js(now)};</script>' + assets.script("decks/place.js")


def foot() -> str:
    """For the page's end, once all of it is there (Due Only first: it hides rows; longnames.js last: it begins with
    those in view, and no row gets higher or lower by it)."""
    return "<script>window.kcSift && kcSift(); window.kcPut && kcPut(); window.kcNames && kcNames();</script>"


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.state_will_change.append(_state)
