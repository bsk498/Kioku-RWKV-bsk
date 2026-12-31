"""The Speed tab: how long answers take, by kind, and where the time goes: the cards that take the most (cards_part.py)
and the decks (decks_part.py)."""

from __future__ import annotations

from dataclasses import dataclass

from ..formats import seconds
from . import cards_part, charts, decks_part, revstats
from .parts import card, range_picker, table

GROUPS = {  # by revstats.SPEED_GROUPS: (its name in the chart, its colour, its name in the table)
    "rev_pass": ("Review", "rev", "Review, passed"),
    "new": ("New", "new", "New card"),
    "lrn": ("Learning", "lrn", "Learning step"),
    "rev_again": ("Review, Again", "again", "Review, Again"),
}


@dataclass
class View:
    """What was chosen on the tab, besides its range."""

    by: str = "time"  # the decks' order (decks_part.ORDERS)
    cards: int = cards_part.FIRST  # rows of the costliest cards, until the window closes
    spent: revstats.Spent | None = None  # as last read: more rows need no other read of the log


def html(col, days: int, view: View) -> str:
    labels, groups = revstats.distribution(col, days)
    view.spent = spent = revstats.spent(col, days, cards_part.MOST)
    bars = charts.stacked_bars(labels, [(name, color, groups[k].bins) for k, (name, color, _) in GROUPS.items()])
    costliest = f'<div id="{cards_part.PART}">{cards_part.html(col, spent, days, view.cards)}</div>'
    return (
        card(
            "How Long Answers Take",
            charts.legend([(name, color) for name, color, _ in GROUPS.values()]) + bars,
            tools=range_picker("speed", days, (7, 30, 90)),
            note="From the question to the button, as Anki records it, up to 60s.",
        )
        + card("By Kind", _kinds(groups))
        + costliest
        + decks_part.html(spent.decks, view.by)
    )


def _kinds(groups: dict[str, revstats.Group]) -> str:
    return table(
        ("Kind", "Answers", "Median", "Mean"),
        [
            (name, f"{len(groups[k].seconds):,}", seconds(groups[k].median), seconds(groups[k].mean))
            for k, (_, _, name) in GROUPS.items()
        ],
    )
