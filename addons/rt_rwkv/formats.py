"""How the add-on writes things out: durations, times of day, percentages."""

from __future__ import annotations

import html
import time

NONE = "–"


def esc(text) -> str:
    """For HTML, attributes too."""
    return html.escape(str(text), quote=True)


def duration(seconds: float | None, exact: bool = False) -> str:
    """ "45s", "12m", "1h 05m". exact: "12m 08s", where a few minutes are much."""
    if seconds is None:
        return NONE
    seconds = max(0.0, float(seconds))
    if seconds < 60:
        return f"{round(seconds)}s"
    if exact and round(seconds) < 3600:
        return "{}m {:02d}s".format(*divmod(round(seconds), 60))
    if seconds < 3600:
        return f"{round(seconds / 60)}m"
    h, m = divmod(round(seconds / 60), 60)
    return f"{h}h {m:02d}m"


def clock(at: float, h24: bool) -> str:
    t = time.localtime(at)
    if h24:
        return f"{t.tm_hour:02d}:{t.tm_min:02d}"
    return f"{(t.tm_hour + 11) % 12 + 1}:{t.tm_min:02d} {'PM' if t.tm_hour >= 12 else 'AM'}"


def when(at: float, h24: bool) -> str:
    """ "Mar 3, 4:05 PM" """
    t = time.localtime(at)
    return f"{time.strftime('%b', t)} {t.tm_mday}, {clock(at, h24)}"


def milliseconds(ms: float | None) -> str:
    if ms is None:
        return NONE
    return f"{ms:.0f} ms" if ms < 1000 else f"{ms / 1000:.1f} s"


def seconds(s: float | None) -> str:
    return NONE if s is None else f"{s:.1f}s"


def percent(share: float | None, digits: int = 0) -> str:
    return NONE if share is None else f"{100 * share:.{digits}f}%"


def signed(value: float, digits: int = 0) -> str:
    """ "+3", "−1.2", and "0" without a sign where nothing is left of it once rounded"""
    out = f"{value:+.{digits}f}"
    return out.replace("-", "−") if float(out) else out[1:]


def many(n: int, of: str) -> str:
    """ "1 card", "2,000 cards" """
    return f"{n:,} {of}{'' if n == 1 else 's'}"
