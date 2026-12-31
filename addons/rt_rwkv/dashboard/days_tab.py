"""The Days tab: how long was studied each day, the seconds per answer and the retention.

Over a month and it is drawn in weeks: hundreds of days are a block and two scribbles, of which nothing can be read or
tapped. The tiles count days in every range.
"""

from __future__ import annotations

from ..formats import NONE, duration, many, percent, seconds
from . import charts, revstats
from .parts import KINDS, beside, card, range_picker, tile, tiles

DAYS_UP_TO = 31  # days: a longer range is drawn in weeks


def html(col, days: int, goal: int) -> str:
    """goal: minutes a day, or 0."""
    if days <= DAYS_UP_TO:
        d = drawn = revstats.daily(col, days)
    else:
        d, drawn = revstats.weekly(col, days)
    weeks = drawn is not d
    return tiles(*_tiles(d, days, goal)) + _minutes_card(drawn, days, goal, weeks) + _rates(drawn, weeks)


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


def _names(d: revstats.Daily, weeks: bool) -> list[str]:
    return [f"Week of {label}" for label in d.labels] if weeks else d.labels


def _title(name: str, weeks: bool) -> str:
    return f"{name}, by\u00a0Week" if weeks else name


def _minutes(minutes: float) -> str:
    return "under 1m" if minutes < 0.5 else charts.MINUTES(minutes)


def _minutes_card(d: revstats.Daily, days: int, goal: int, weeks: bool) -> str:
    bars = charts.stacked_bars(
        d.labels,
        [(name, kind, d.minutes[kind]) for name, kind in KINDS],
        charts.MINUTES,
        _minutes,
        from_last=True,
        ref=goal or None,
        names=_names(d, weeks),
        total=(lambda minutes: f"{_minutes(minutes)} per day") if weeks else None,
        none="No study",
        airy=weeks,
    )
    note = ""
    if weeks:
        note = f"Each bar is a week's average per day.{' Goal Met counts days.' if goal else ''}"
    keys = charts.legend([*KINDS, (f"Goal {goal}m", "exact")] if goal else KINDS)
    return card(_title("Minutes per Day", weeks), keys + bars, note=note, tools=range_picker("days", days))


def _rates(d: revstats.Daily, weeks: bool) -> str:
    size = {"wide": False, "from_last": True, "names": _names(d, weeks)}
    per_answer = charts.line_chart(
        d.labels,
        [("Seconds per answer", "accent", d.sec_per_card)],
        charts.SECONDS,
        seconds,
        shaded=True,
        **size,
    )
    retention = charts.line_chart(d.labels, [("Retention", "rev", d.retention)], charts.PERCENT, **size)
    return beside(
        card(_title("Seconds per Answer", weeks), per_answer), card(_title("Review Retention", weeks), retention)
    )
