"""The readings in words: "38%", "412 MB", "6.4%/h", "about 7 h". Live Usage, the readout and its drop-down say the same
figure for the same thing, so each is worked out here once."""

from __future__ import annotations

from . import choices
from .drain import Rate
from .monitor import Monitor
from .readings import HEAT, Sample

BUSY, FULL = 60, 120  # % of one core: amber, red

Row = tuple[str, str, int]  # (name, value, 0 calm / 1 busy / 2 high)


def pct(v: float | None) -> str:
    return "–" if v is None else f"{v:.0f}%"


def rate(v: float | None) -> str:
    """Battery use: whole numbers as the readout, a tenth below 10 %/h."""
    return "–" if v is None else (f"{v:.1f}%/h" if v < 9.95 else f"{v:.0f}%/h")


def mb(v: float | None) -> str:
    return "–" if v is None else f"{v:.0f} MB"


def heat(v: float | None) -> str:
    return "–" if v is None else HEAT.get(int(round(v)), str(v))


# --- the processor ------------------------------------------------------------------------------


def cpu_now(m: Monitor) -> float | None:
    """The CPU to show: a short average, longer where it is read less often."""
    every = choices.every_ms() / 1000
    got = m.cpu_average(max(3.0, min(30.0, every * 2)) if choices.pill() else 10)
    return m.cpu_average(every * 1.2) if got is None else got  # (read less often than that: the last reading)


def load(cpu: float | None) -> int:
    """0 calm, 1 busy (amber), 2 more than a core flat out (red)."""
    return 0 if cpu is None or cpu < BUSY else 1 if cpu < FULL else 2


# --- the battery --------------------------------------------------------------------------------


def level(s: Sample | None) -> float | None:
    return None if s is None or s.level is None else s.level * 100


def charging(m: Monitor) -> bool:
    return m.latest is not None and m.latest.charging


def time_left(m: Monitor, use: Rate | None = None) -> str | None:
    """The battery's level over its use an hour (worked out already: `use`), as "about 7 h". None: charging, or not
    measured yet."""
    last = m.latest
    if last is None or last.charging or last.level is None:
        return None
    drain = (use or m.drain_estimate())[0]
    if not drain or drain <= 0.1:
        return None
    hours = last.level * 100 / drain
    return f"about {hours:.0f} h" if hours >= 2 else f"about {hours * 60:.0f} min"


def drain_figure(m: Monitor, values: list[float]) -> str:
    """Battery use above its graph: the readout's own figure (since unplugged), else the graph's latest."""
    if charging(m):
        return "Charging"
    drain = m.drain_estimate()[0]
    return rate(values[-1] if drain is None and values else drain)


# --- the drop-down's ----------------------------------------------------------------------------


def summary(m: Monitor) -> str:
    """Two short lines: the battery, its use and the time it has left; the heat and Kioku's memory."""
    last = m.latest
    one = [f"Battery {pct(level(last))}"]
    if charging(m):
        one.append("charging")
    else:
        use = m.drain_estimate()
        if use[0] is not None:
            one.append(rate(use[0]))
        if left := time_left(m, use):
            one.append(left + " left")
    two = [f"Heat {heat(None if last is None else last.thermal)}", f"Memory {mb(m.newest('mem'))}"]
    if last is not None and last.low:
        two.append("Low Power")
    return " · ".join(one) + "\n" + " · ".join(two)


def figures(m: Monitor) -> list[Row]:
    """Each on its own. (Low Power stands with the battery's name: after the level it would run off the panel.)"""
    last, cpu = m.latest, cpu_now(m)
    hot = None if last is None else last.thermal
    out = [
        ("CPU", pct(cpu), load(cpu)),
        ("Memory", mb(m.newest("mem")), 0),
        ("Battery · Low Power" if last is not None and last.low else "Battery", pct(level(last)), 0),
        ("Heat", heat(hot), max(0, (hot or 0) - 1)),
    ]
    if charging(m):
        return [*out, ("Battery Use", "Charging", 0)]
    use = m.drain_estimate()
    return [*out, ("Battery Use", rate(use[0]), 0), ("Time Left", time_left(m, use) or "–", 0)]
