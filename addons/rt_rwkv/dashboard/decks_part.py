"""The time by deck, in the Speed tab: a row for each top deck, its subdecks added up. A tap opens it to them, and they
open to theirs.

All rows are on the page. web/dashboard.js shows those whose decks are open, in the order chosen, so that a tap waits
for nothing. Of a long list the first rows show, and under them how many more there are.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass

from ..formats import duration, esc, percent, seconds
from . import charts
from .parts import card, empty, grouped, segments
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
    return card(TITLE, _table(decks, by), note=note, tools=tools)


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


def _table(decks: list[DeckTime], by: str) -> str:
    walked = {order: list(_walk(decks, key)) for order, (_, key) in ORDERS.items()}
    places = {order: {row.key: i for i, row in enumerate(rows)} for order, rows in walked.items()}
    return grouped(
        ("Deck", "Answers", "Time", "Per Answer", "Retention"),
        [(_attributes(row, places), _cells(row)) for row in walked[by]],
        charts.page_width(),
        f'id="speed-decks" data-by="{by}"',
        "tree" if any(d.inside for d in decks) else "",
    )


def _attributes(row: _Row, places: dict[str, dict[tuple, int]]) -> str:
    """What the page's script asks: which deck it is, the one it is in, and its place in each order."""
    of = f'data-in="{esc(row.above)}" ' + " ".join(f'data-{by}="{at[row.key]}"' for by, at in places.items())
    if row.deck is None:
        return f'data-first="{FIRST}" {of}'
    # (a deck that is alone where it is begins open: a list of one says nothing)
    opens = f' class="tap" data-open="{int(row.beside == 1)}"' if row.deck.inside else ""
    return f'data-id="{esc(row.deck.path)}" {of}{opens}'


def _cells(row: _Row) -> tuple[str, ...]:
    d = row.deck
    if d is None:
        return (f'<div class="more"><button class="btn">Show {row.beside - FIRST} More</button></div>',)
    name = f'<span dir="auto" title="{esc(d.path.rstrip(":"))}">{esc(d.name)}</span>'
    if d.inside:
        name = f'<button class="fold" aria-expanded="false">{name}</button>'
    return (
        f'<div class="deep" style="--deep:{row.depth}">{name}</div>',
        f"{d.answers:,}",
        duration(d.seconds),
        seconds(d.seconds / d.answers),
        percent(d.retention),
    )
