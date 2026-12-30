"""The Speed tab: how long answers take, by kind and by deck."""

from __future__ import annotations

from ..formats import duration, esc, percent, seconds
from . import charts, revstats
from .parts import beside, card, empty, range_picker, table

GROUPS = {  # by revstats.SPEED_GROUPS: (its name in the chart, its colour, its name in the table)
    "rev_pass": ("Review", "rev", "Review, passed"),
    "new": ("New", "new", "New card"),
    "lrn": ("Learning", "lrn", "Learning step"),
    "rev_again": ("Review, Again", "again", "Review, Again"),
}


def html(col, days: int) -> str:
    labels, groups = revstats.distribution(col, days)
    bars = charts.stacked_bars(labels, [(name, color, groups[k].bins) for k, (name, color, _) in GROUPS.items()])
    return card(
        "How Long Answers Take",
        charts.legend([(name, color) for name, color, _ in GROUPS.values()]) + bars,
        tools=range_picker("speed", days, (7, 30, 90)),
        note="From the question to the button, as Anki records it, up to 60s.",
    ) + beside(card("By Kind", _kinds(groups)), card("Decks by Study Time", _decks(revstats.by_deck(col, days))))


def _kinds(groups: dict[str, revstats.Group]) -> str:
    return table(
        ("Kind", "Answers", "Median", "Mean"),
        [
            (name, f"{len(groups[k].seconds):,}", seconds(groups[k].median), seconds(groups[k].mean))
            for k, (_, _, name) in GROUPS.items()
        ],
    )


def _decks(decks: list[revstats.DeckTime]) -> str:
    if not decks:
        return empty("No reviews in this range.")
    return table(
        ("Deck", "Answers", "Time", "Per Answer", "Retention"),
        [
            (
                f'<span class="deck" title="{esc(d.name)}">{esc(" › ".join(d.name.split("::")[-2:]))}</span>',
                f"{d.answers:,}",
                duration(d.seconds),
                seconds(d.seconds / d.answers),
                percent(d.retention),
            )
            for d in decks
        ],
        over=True,
    )
