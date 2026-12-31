"""The cards that took the most time, in the Speed tab. A tap on one opens it in Browse (window.py).

A few to begin with. The rest of the list has its figures from the same read, and its questions are read once it is
asked for."""

from __future__ import annotations

from ..formats import duration, esc, percent, seconds
from ..tasks import in_background, log
from . import questions
from .parts import button, card, empty, item
from .revstats import FEWEST_OF_CARD, CardTime, Spent

PART = "speed-cards"  # the element they are in
TITLE = "Cards That Take the Most Time"
FIRST, MOST = 10, 50  # rows


def html(col, spent: Spent, days: int, shown: int) -> str:
    """shown: how many rows."""
    if not spent.cards:
        few = f"No card had {FEWEST_OF_CARD} answers or more" if spent.seconds else "No reviews"
        return card(TITLE, empty(f"{few} in this range."))
    note = f"Only cards with at least {FEWEST_OF_CARD} answers. Each opens in Browse."
    return card(TITLE, f'<p class="said short">{_said(spent, days)}</p>{_list(col, spent.cards, shown)}', note=note)


def _said(spent: Spent, days: int) -> str:
    n, share = len(spent.cards), sum(c.seconds for c in spent.cards) / spent.seconds
    these = f"The top {n}" if n == MOST else f"These {n}" if n > 1 else "This one"
    part = "less than 1%" if share < 0.01 else percent(share)
    return f"{these} took {part} of your study time in the last {days} days."


def _list(col, cards: list[CardTime], shown: int) -> str:
    """The question, its other figures under it, and beside them the time, which the list goes by."""
    asks = questions.starts(col, [c.id for c in cards[:shown]])
    rows = "".join(
        item(
            f'<span dir="auto">{esc(asks[c.id])}</span>',
            duration(c.seconds, exact=True),
            [
                (f"{c.answers:,} answers", ""),
                (f"{seconds(c.seconds / c.answers)} each", ""),
                (f"{c.again:,} Again", ""),
            ],
            f'class="leads" role="button" tabindex="0" data-card="{c.id}"',
        )
        for c in cards[:shown]
        if c.id in asks  # (deleted between the two reads)
    )
    more = min(len(cards), MOST) - shown
    below = f'<div class="more">{button(f"Show {more} More", "rt:morecards")}</div>' if more > 0 else ""
    return f'<div class="items">{rows}</div>{below}'


def show_all(dash) -> None:
    """The rest of the list, without another read of the review log."""
    view, col, days, web = dash.speed, dash.mw.col, dash.ranges["speed"], dash.web
    view.cards, spent = MOST, view.spent
    if spent is None or col is None:
        return

    def done(future) -> None:
        if dash.web is not web or view.spent is not spent:
            return  # (closed, or read anew meanwhile, with all of them)
        if future.exception() is None:
            dash.replace(PART, future.result())
        else:
            log("the costliest cards:", future.exception())

    in_background(dash.mw, lambda: html(col, spent, days, MOST), done)
