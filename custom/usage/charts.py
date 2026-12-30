"""The graphs of Live Usage and of the readout's drop-down: a reading over time as an iOS-style area chart."""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Iterable
from typing import Any

from aqt.qt import QColor, QPainter, QPainterPath, QPen, QPointF, QRectF, Qt

from ..core import guard
from ..core.state import is_night
from ..ui.graph import Graph, surface
from . import choices, figures
from .monitor import FAST_KEEP, FAST_MS, Monitor
from .readings import Sample

Points = list[tuple[float, float | None]]  # (when, the reading or None)

NOW_S = FAST_KEEP * FAST_MS / 1000  # 3 minutes
HOURS_S = 2 * 60 * 60

# Where the scale follows the readings, the highest is drawn at most this high: the line passes under the scale's own
# value
HEADROOM = 0.83
# iOS's system colours, light and dark; "accent" is the kit's
SERIES = {
    "green": ("#34c759", "#30d158"),
    "purple": ("#af52de", "#bf5af2"),
    "orange": ("#ff9500", "#ff9f0a"),
}


class Chart(Graph):
    """One reading: its title and its latest value above, the line and a soft fill below, the scale's top."""

    def __init__(
        self,
        title: str,
        colour: str,
        read: Callable[[], Points],
        fmt: Callable[[float | None], str],
        floor_top: float,
        span_s: float,
        now: Callable[[list[float]], str] | None = None,
        empty: Callable[[], str] | None = None,
        fixed: bool = False,
        version: Callable[[], Any] | None = None,
    ) -> None:
        """floor_top: the scale's top, which grows with the readings unless it is fixed. now: the figure above, of the
        values shown (else the latest of them). empty: said until there are two readings to draw. version: what the
        readings depend on, cheap to ask; None: they change with every one."""
        super().__init__(title)
        self.colour, self.read, self.fmt = colour, read, fmt
        self.floor_top, self.span_s, self.fixed = floor_top, span_s, fixed
        self.now = now or (lambda values: fmt(values[-1] if values else None))
        self.empty = empty or (lambda: "Collecting…")
        self.version = version
        self._drawn: Any = None

    def refresh(self) -> None:
        """After a reading: drawn again if what it shows can have changed. A graph with a version (two hours of them) is
        when that changes, or when the time has moved its line by a pixel, every 20 s or so."""
        if self.version is not None:
            pixels = max(1, self.width() - 2 * self.inset)
            key = (self.version(), is_night(), int(time.time() * pixels / self.span_s))
            if key == self._drawn:
                return
            self._drawn = key
        self.update()

    def segments(self, points: Points, area: QRectF, top: float, end: float) -> list[list[QPointF]]:
        """The line's runs, in the widget's px: the span up to `end`. The reading just before the span leads the line in
        from the edge (the painter clips it); older ones are left out, as they would all stand on the edge. A pause in
        the readings (Kioku in the background, the page shut) or a missing one breaks the line."""
        start = end - self.span_s
        gap = max(self.span_s / 12, choices.every_ms() / 1000 * 1.5)  # 15 s of 3 minutes, 10 minutes of 2 hours
        runs: list[list[QPointF]] = [[]]
        before = None
        for i, (t, v) in enumerate(points):
            after = points[i + 1][0] if i + 1 < len(points) else None
            if v is None or (before is not None and t - before > gap):
                runs.append([])
                before = None
            if v is None or (t < start and (after is None or after <= start or after - t > gap)):
                continue
            x = area.left() + area.width() * (1 - (end - t) / self.span_s)
            y = area.bottom() - area.height() * min(1.0, max(0.0, v / top))
            runs[-1].append(QPointF(x, y))
            before = t
        return [run for run in runs if run]

    @guard.safe()  # (an exception in a paint would reach Anki's error window at every frame)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        pal, under, grid = surface(self.panel)
        points, end = self.read(), time.time()
        # (the figure and the scale are the span's too: one from before Kioku was put away is not the latest)
        values = [v for t, v in points if v is not None and t >= end - self.span_s]
        top = self.floor_top if self.fixed else scale_top(self.floor_top, values)
        runs = self.segments(points, self.area(), top, end) if len(values) >= 2 else []
        drawn = any(len(run) > 1 for run in runs)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.draw_head(p, pal, self.now(values))
        self.draw_grid(p, grid, middle=drawn)
        if drawn:
            self._draw_line(p, runs, self._line_colour(pal))
            self.draw_top(p, pal, under, self.fmt(top))
        else:
            self.draw_words(p, pal, self.empty())
        p.end()

    def _line_colour(self, pal: dict[str, str]) -> QColor:
        return QColor(pal["accent"] if self.colour == "accent" else SERIES[self.colour][is_night()])

    def _draw_line(self, p: QPainter, runs: list[list[QPointF]], colour: QColor) -> None:
        area = self.area()
        soft = QColor(colour)
        soft.setAlpha(48)
        p.setPen(QPen(colour, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setClipRect(area.adjusted(0, -2, 0, 2))  # (the line's round ends stay whole)
        for run in runs:
            line = QPainterPath(run[0])
            for point in run[1:]:
                line.lineTo(point)
            fill = QPainterPath(line)
            fill.lineTo(run[-1].x(), area.bottom())
            fill.lineTo(run[0].x(), area.bottom())
            fill.closeSubpath()
            p.fillPath(fill, soft)
            p.drawPath(line)
        p.setClipping(False)


def scale_top(floor_top: float, values: list[float]) -> float:
    """The scale's top: its usual one, or a round number (1, 1.5, 2, 2.5, 3, 4, 5, 6 or 8 times a power of ten) with
    room over the highest reading."""
    high = max(values, default=0.0)
    if high <= floor_top * HEADROOM:
        return floor_top
    want = high / HEADROOM
    step = 10 ** math.floor(math.log10(want))
    return next(m * step for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10) if m * step >= want - 1e-9)


# --- each reading's -----------------------------------------------------------------------------


def series(samples: Iterable[Sample], field: str, scale: float = 1.0) -> Points:
    """One field of these readings, in order."""
    out = [(s.t, None if (v := getattr(s, field)) is None else float(v) * scale) for s in samples]
    out.sort(key=lambda point: point[0])
    return out


def _minutes(m: Monitor) -> Any:
    """What the two-hour graphs' readings depend on: the minutes' readings kept."""
    return len(m.minutes), (m.minutes[-1].t if m.minutes else 0.0)


def _battery(m: Monitor) -> Any:
    """... and for the battery's graphs, the latest level and charging, and the figure."""
    last = m.fast[-1] if m.fast else None
    return _minutes(m), last and (last.level, last.charging), figures.drain_figure(m, [])


def cpu(m: Monitor, title: str, now: Callable[[list[float]], str] | None = None) -> Chart:
    return Chart(title, "accent", lambda: series(m.fast, "cpu"), figures.pct, 50, NOW_S, now=now)


def memory(m: Monitor, title: str) -> Chart:
    return Chart(title, "purple", lambda: series(m.fast, "mem"), figures.mb, 200, NOW_S)


def cpu_hours(m: Monitor, title: str) -> Chart:
    read = lambda: series(m.minutes, "cpu")  # noqa: E731
    return Chart(title, "accent", read, figures.pct, 20, HOURS_S, version=lambda: _minutes(m))


def memory_hours(m: Monitor, title: str) -> Chart:
    read = lambda: series(m.minutes, "mem")  # noqa: E731
    return Chart(title, "purple", read, figures.mb, 200, HOURS_S, version=lambda: _minutes(m))


def heat(m: Monitor, title: str) -> Chart:
    read = lambda: series(m.minutes, "thermal")  # noqa: E731
    return Chart(title, "orange", read, figures.heat, 3, HOURS_S, fixed=True, version=lambda: _minutes(m))


def level(m: Monitor, title: str) -> Chart:
    read = lambda: series([*m.minutes, *list(m.fast)[-1:]], "level", 100)  # noqa: E731
    return Chart(title, "green", read, figures.pct, 100, HOURS_S, fixed=True, version=lambda: _battery(m))


def drain(m: Monitor, title: str) -> Chart:
    def empty() -> str:
        return "Not measured while charging" if figures.charging(m) else "After 15 min on battery"

    def now(values: list[float]) -> str:
        return figures.drain_figure(m, values)

    return Chart(
        title,
        "green",
        m.drain_series,
        figures.rate,
        10,
        HOURS_S,
        now=now,
        empty=empty,
        version=lambda: _battery(m),
    )


# The graphs the drop-down can show (a setting each), in its order
POP_CHARTS = (
    ("pop_cpu", "CPU"),
    ("pop_drain", "Battery Use"),
    ("pop_mem", "Memory"),
    ("pop_heat", "Heat"),
    ("pop_level", "Battery Level"),
)


def pop_chart(key: str, m: Monitor) -> Chart:
    if key == "pop_cpu":

        def now(values: list[float]) -> str:
            shown = figures.cpu_now(m)  # (the readout's own figure)
            return figures.pct(shown if shown is not None else values[-1] if values else None)

        return cpu(m, "CPU, 3 min", now)
    if key == "pop_mem":
        return memory(m, "Memory, 3 min")
    make, title = {
        "pop_drain": (drain, "Battery Use, 2 h"),
        "pop_heat": (heat, "Heat, 2 h"),
        "pop_level": (level, "Battery Level, 2 h"),
    }[key]
    return make(m, title)
