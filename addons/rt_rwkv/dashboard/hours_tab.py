"""The Time of day tab: when cards are studied, and how fast and how well at each hour."""

from __future__ import annotations

from ..formats import esc, seconds
from . import charts, revstats
from .parts import beside, card, range_picker


def html(col, days: int, h24: bool) -> str:
    h = revstats.by_hour(col, days, h24)
    names = [f"{n}:00" if h24 else f"{(n + 11) % 12 + 1} {'AM' if n < 12 else 'PM'}" for n in range(24)]
    volume = charts.stacked_bars(h.labels, [("Answers", "accent", h.answers)], names=names, none="No answers")
    few = "Too few answers at any hour of this range."
    speed = charts.line_chart(
        h.labels,
        [("All answers", "accent", h.sec_per_card), ("Reviews", "rev", h.review_sec)],
        charts.SECONDS,
        seconds,
        wide=False,
        instead=few,
        names=names,
    )
    retention = charts.line_chart(
        h.labels, [("Retention", "rev", h.retention)], charts.PERCENT, wide=False, instead=few, names=names
    )
    return card("When You Study", volume, note=_fastest(h), tools=range_picker("hours", days)) + beside(
        card("Seconds per Answer", charts.legend([("All answers", "accent"), ("Reviews", "rev")]) + speed),
        card("Review Retention", retention, note="Hours with few answers are left out."),
    )


def _fastest(h: revstats.ByHour) -> str:
    timed = [(s, label) for s, label in zip(h.review_sec, h.labels) if s is not None]
    if len(timed) < 2:
        return ""
    return f"You review fastest around <b>{esc(min(timed, key=lambda t: t[0])[1])}</b>."
