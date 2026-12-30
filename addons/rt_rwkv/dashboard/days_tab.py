"""The Days tab: how long was studied each day, the seconds per answer and the retention."""

from __future__ import annotations

from ..formats import NONE, duration, many, percent, seconds
from . import charts, revstats
from .parts import KINDS, beside, card, range_picker, tile, tiles


def html(col, days: int, goal: int) -> str:
    """goal: minutes a day, or 0."""
    d = revstats.daily(col, days)
    return tiles(*_tiles(d, days, goal)) + _minutes_card(d, days, goal) + _rates(d)


def _tiles(d: revstats.Daily, days: int, goal: int) -> list[str]:
    studied = 60 * sum(d.total_minutes)
    answers = sum(d.total_cards)
    out = [
        tile("Study Time", duration(studied), f"last {days} days"),
        tile(
            "Per Study Day",
            duration(studied / d.study_days) if d.study_days else NONE,
            f"{many(d.study_days, 'day')} studied",
        ),
        tile("Answers", f"{answers:,}", f"{answers / d.study_days:.0f} per study day" if d.study_days else ""),
        tile("Per Answer", seconds(studied / answers if answers else None), "on average"),
        tile("Retention", percent(d.review_retention), "of the reviews"),
    ]
    if goal:
        met = sum(1 for m in d.total_minutes if m >= goal)
        out.append(tile("Goal Met", f"{met} of {days} days", f"{goal} min per day"))
    return out


def _minutes_card(d: revstats.Daily, days: int, goal: int) -> str:
    bars = charts.stacked_bars(
        d.labels,
        [(name, kind, d.minutes[kind]) for name, kind in KINDS],
        charts.MINUTES,
        from_last=True,
        ref=goal or None,
        ref_label=f"Goal {goal}m" if goal else "",
    )
    return card("Minutes per Day", charts.legend(KINDS) + bars, tools=range_picker("days", days))


def _rates(d: revstats.Daily) -> str:
    size = {"wide": False, "from_last": True}
    per_answer = charts.line_chart(
        d.labels,
        [("Seconds per answer", "accent", d.sec_per_card)],
        charts.SECONDS,
        seconds,
        shaded=True,
        **size,
    )
    retention = charts.line_chart(d.labels, [("Retention", "rev", d.retention)], charts.PERCENT, **size)
    return beside(card("Seconds per Answer", per_answer), card("Review Retention", retention))
