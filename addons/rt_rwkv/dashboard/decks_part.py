"""The time by deck, in the Speed tab: a row for each top deck, its subdecks added up. A tap opens it to them, and they
open to theirs. Beside a deck's name is what the list goes by, its time or (Weakest) its retention.

All rows are on the page. web/dashboard.js shows those whose decks are open, in the order chosen, so that a tap waits
for nothing. Of a long list the first rows show, and under them how many more there are.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass

from ..formats import duration, esc, percent, seconds
from .parts import card, empty, item, segments
from .revstats import ENOUGH_REVIEWS, DeckTime

TITLE = "By Deck"
FIRST = 20  # rows of what is in one deck
FEW_MORE = 5  # ... and all of them, where so few are left


def _by_time(d: DeckTime) -> tuple:
    return -d.seconds, d.name


def _by_weakness(d: DeckTime) -> tuple:
    """Those without a retention last, by their time."""
    return d.retention is None, d.retention or 0, -d.seconds, d.name


ORDERS = {"time": ("Time", _by_time), "weak": ("Weakest", _by_weakness)}


def html(decks: list[DeckTime], by: str) -> str:
    """by: a key of ORDERS."""
    if not decks:
        return card(TITLE, empty("No reviews in this range."))
    tools = segments([(name, f"rtDecksBy('{key}')", key == by) for key, (name, _) in ORDERS.items()])
    note = f"Each deck includes its subdecks. Retention needs at least {ENOUGH_REVIEWS} reviews."
    return card(TITLE, _list(decks, by), note=note, tools=tools)


@dataclass
class _Row:
    deck: DeckTime | None  # None: the line that says how many more there are
    above: str  # the path of the deck it is in
    depth: int
    beside: int  # how many are in that deck, this one too

    @property
    def key(self) -> tuple[str, bool]:
        return (self.deck.path, True) if self.deck else (self.above, False)


def _walk(decks: list[DeckTime], key: Callable, above: str = "", depth: int = 0) -> Iterator[_Row]:
    """As they stand one under the other with every deck open."""
    for d in sorted(decks, key=key):
        yield _Row(d, above, depth, len(decks))
        yield from _walk(d.inside, key, d.path, depth + 1)
    if len(decks) > FIRST + FEW_MORE:
        yield _Row(None, above, depth, len(decks))


def _list(decks: list[DeckTime], by: str) -> str:
    walked = {order: list(_walk(decks, key)) for order, (_, key) in ORDERS.items()}
    places = {order: {row.key: i for i, row in enumerate(rows)} for order, rows in walked.items()}
    rows = "".join(_item(row, _places(row, places)) for row in walked[by])
    tree = " tree" if any(d.inside for d in decks) else ""
    return f'<div class="items{tree}" id="speed-decks" data-by="{by}">{rows}</div>'


def _places(row: _Row, places: dict[str, dict[tuple, int]]) -> str:
    """For the page's script: the deck it is in, and its place in each order."""
    return f'data-in="{esc(row.above)}" ' + " ".join(f'data-{by}="{at[row.key]}"' for by, at in places.items())


def _item(row: _Row, places: str) -> str:
    d = row.deck
    if d is None:
        more = f'<div class="more"><button class="btn">Show {row.beside - FIRST} More</button></div>'
        return f'<div data-first="{FIRST}" {places}>{more}</div>'
    attributes = f'style="--deep:{row.depth}" data-id="{esc(d.path)}" {places}'
    if d.inside:  # (a deck that is alone where it is begins open: a list of one says nothing)
        attributes += (
            f' class="folds" role="button" tabindex="0" aria-expanded="false" data-open="{int(row.beside == 1)}"'
        )
    took, kept = duration(d.seconds), percent(d.retention)
    also = [
        (f"{d.answers:,} answer{'s' if d.answers != 1 else ''}", ""),
        (f"{seconds(d.seconds / d.answers)} each", ""),
    ]
    if d.retention is not None:
        also.append((f"{kept} retention", "by-time"))
    also.append((f"{took} in total", "by-weak"))
    return item(
        f'<span class="name" dir="auto" title="{esc(d.path.rstrip(":"))}">{esc(d.name)}</span>',
        f'<span class="by-time">{took}</span><span class="by-weak">{kept}</span>',
        also,
        attributes,
    )
