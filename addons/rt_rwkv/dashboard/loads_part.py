"""How long the cards took to load: over everything logged, and this session step by step (loadtimes.py measures it)."""

from __future__ import annotations

import bisect

from ..formats import many, milliseconds
from ..session import Session
from . import charts
from .parts import NOT_SAVING, beside, card, empty, figures, median, percentile, table

EDGES = [0, 100, 200, 300, 500, 700, 1000, 1500, 2000, 3000]  # ms, where each bar begins
SHOWN = 120  # cards of the session
TITLE = "Time to the Next Card"


def cards(loads: list[float], s: Session, saving: bool) -> str:
    """loads: of the logged answers, ms."""
    steps = [x for x in s.stages if "save" in x and "show" in x][-min(SHOWN, charts.page_width() // 4) :]
    logged = _logged(loads, s, saving)
    return beside(logged, _by_step(steps)) if steps else logged


def _logged(loads: list[float], s: Session, saving: bool) -> str:
    if not loads:
        return card(TITLE, empty("Measured as you answer." if saving else NOT_SAVING))
    counts = [0] * len(EDGES)
    for ms in loads:
        counts[bisect.bisect_right(EDGES, max(ms, 0)) - 1] += 1
    labels = [f"{edge / 1000:g}s" if edge else "0" for edge in EDGES]
    labels[-1] += "+"
    of = figures(
        ("Usual", milliseconds(median(loads)), ""),
        ("Slowest Tenth", milliseconds(percentile(loads, 0.9)), ""),
        ("Queue Refresh", milliseconds(median(s.refreshes)), ""),
    )
    return card(
        TITLE,
        of + charts.stacked_bars(labels, [("Cards", "accent", counts)], wide=False),
        note=f"From the button to the next card, {many(len(loads), 'card')}: the answer saved, RWKV updated, the "
        "next one picked and drawn. The refresh of RWKV's queue is this session's.",
    )


def _by_step(steps: list[dict]) -> str:
    """Each is {save, show, addon, paint}, ms since the answer was pressed (addon: this add-on's own)."""
    own = [x.get("addon", 0.0) for x in steps]
    series = [
        ("Answer saved, RWKV updated", "rev", [x["save"] for x in steps]),
        ("Next card picked", "new", [max(0.0, x["show"] - x["save"]) for x in steps]),
        (
            "Card drawn",
            "lrn",
            [max(0.0, x["paint"] - x["show"] - o) if "paint" in x else 0.0 for x, o in zip(steps, own)],
        ),
        ("This add-on", "muted", own),
    ]
    chart = charts.stacked_bars([str(i + 1) for i in range(len(steps))], series, charts.MS, wide=False, from_last=True)
    usual = [(f'<i class="key {color}"></i>{name}', milliseconds(median(times))) for name, color, times in series]
    last = f"Last {len(steps)} Cards" if len(steps) > 1 else "Last Card"
    return card(f"{last}, Step by Step", chart + table(("Step", "Usual"), usual))
