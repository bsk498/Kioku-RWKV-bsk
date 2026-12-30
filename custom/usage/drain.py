"""How fast the battery goes, from the levels of the readings already kept: nothing more is read or timed for it.

Only the time Kioku was in front counts, and what the battery lost in it. With the hours away in it as well, whatever
the phone did then would count: 20 % an hour in front reads 2 % after an evening away.
"""

from __future__ import annotations

from .readings import Sample

AWAY_S = 150  # two readings further apart than this: Kioku was away in between

# Measured: at least 10 minutes on battery and 2 % (the level moves in 1 % steps)
LEAST_H, LEAST_USED = 10 / 60, 2
PRIOR_H = 0.25  # how much the last session's use weighs in this one's estimate, as hours

SPAN_S = 30 * 60  # the graph: the level's slope over the half hour before each reading
MIN_S = 15 * 60  # ... once a quarter of an hour on battery is behind it
MIN_READINGS = 5
_TINY = 1e-6

Rate = tuple[float | None, bool]  # (% an hour, whether it is measured)


def stretch(samples: list[Sample]) -> tuple[float, float] | None:
    """The latest stretch on battery: its hours in front and the % used in them. None while charging."""
    if not samples or samples[-1].charging:
        return None
    seconds = used = 0.0
    later = samples[-1]
    for s in reversed(samples[:-1]):
        if s.charging:
            break
        if later.t - s.t <= AWAY_S:
            seconds += later.t - s.t
            used += s.level - later.level
        later = s
    return seconds / 3600, used * 100


def per_hour(samples: list[Sample]) -> float | None:
    """The use over the latest stretch on battery, once it can be measured."""
    return _measured(stretch(samples))


def _measured(run: tuple[float, float] | None) -> float | None:
    if run is None or run[0] < LEAST_H or run[1] < LEAST_USED - _TINY:
        return None
    return run[1] / run[0]


def estimate(samples: list[Sample], last: float | None) -> Rate:
    """The use to show. Until it is measured, the last session's (`last`), which each 1 % the battery loses pulls
    towards this session's."""
    run = stretch(samples)
    exact = _measured(run)
    if exact is not None:
        return exact, True
    if run is None:  # charging, or nothing read yet
        return (None if samples else last), False
    hours, used = run
    if used < 1 - _TINY:
        return last, False
    if last is None:
        return used / max(hours, PRIOR_H), False
    return (last * PRIOR_H + used) / (PRIOR_H + hours), False


def series(samples: list[Sample]) -> list[tuple[float, float | None]]:
    """(when, % an hour) at each reading: the slope of the level over the half hour before it, by least squares (the
    difference of two readings would turn the level's 1 % steps into jumps). None while charging, or with under a
    quarter of an hour on battery behind it."""
    out: list[tuple[float, float | None]] = []
    front: list[tuple[float, float]] = []  # each reading's (time in front, level less what went meanwhile)
    first = 0  # the earliest reading in the half hour, on battery
    t = level = 0.0
    for i, s in enumerate(samples):
        if i and s.t - samples[i - 1].t <= AWAY_S:
            t, level = t + s.t - samples[i - 1].t, level + s.level - samples[i - 1].level
        front.append((t, level))
        if s.charging:
            first = i + 1
            out.append((s.t, None))
            continue
        while front[first][0] < t - SPAN_S:
            first += 1
        run = front[first:]
        enough = t - run[0][0] >= MIN_S and len(run) >= MIN_READINGS
        out.append((s.t, max(0.0, -_slope(run) * 3600 * 100) if enough else None))
    return out


def _slope(points: list[tuple[float, float]]) -> float:
    mid_x, mid_y = (sum(axis) / len(points) for axis in zip(*points))
    spread = sum((x - mid_x) ** 2 for x, _y in points)
    return sum((x - mid_x) * (y - mid_y) for x, y in points) / spread
