"""Small SVG charts without a library. Their colours are the page's (web/dashboard.css), so they follow the theme.

A chart is drawn as wide as the page shows it (fit), so its lines, gaps and texts have the size they are given here on
a phone and in a wide window alike. Labels, values and tips are texts. What a column or a point says is its <title>,
which dashboard.js shows for a finger, a tap or a mouse.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ..device import TOUCH
from ..formats import esc, many

TEXT = 13 if TOUCH else 11  # px, as in web/dashboard-….css: 11 points on a phone, whose page has 0.85 to a px
TOP, RIGHT, BOTTOM = TEXT + 3, 10, 2 * TEXT + 2  # px round the plot; at the left there is room for the axis's figures
LINE = TEXT + 5  # from one line of text to the next
APART = 8  # px between two labels
THICKEST = 24  # a bar
AIRY, SLIM = 0.65, 10  # of its room, what a bar takes that leaves some free; px, one as thin as this needs none
GAP = 2  # between bars that touch, and the parts of one
ROUND = 4  # a bar's corners at its end
STEPS = (1, 2, 3, 4, 5, 6, 7, 10, 12, 14, 20, 30, 60, 90)  # from one label under a chart to the next
TENS = (1, 2, 5, 10, 20, 25, 50, 100)  # ... of a count
LEAST_SPAN = 0.15  # of the highest value: what a line's axis spans at least, so that a small change doesn't look large
FEW = 14  # points: a line of so many shows each
DOT = 11  # px, across: points closer than this don't get one
SPLIT_FROM = 5  # px: the parts of a thinner bar have no gap

COLORS = {
    "new": "var(--c-new)",
    "lrn": "var(--c-lrn)",
    "rev": "var(--c-rev)",
    "again": "var(--c-again)",
    "accent": "var(--c-accent)",
    "muted": "var(--c-muted)",
    "real": "var(--c-real)",  # what happened, against what was predicted
}

Values = Sequence["float | None"]  # (in quotes: it is worked out as this is imported, and Anki's Python can be 3.9)
Series = Sequence[tuple[str, str, Values]]  # (name, a colour of COLORS, a value per label)
Format = Callable[[float], str]

# how wide a character is, against the text's size: a system font's, roundly
_WIDE = {**dict.fromkeys("mwMW%", 0.88), **dict.fromkeys(" .,:1fijlrtI", 0.36)}


def width_of(text: str) -> float:
    """px, on an axis"""
    return TEXT * sum(_WIDE.get(c, 0.63) for c in text)


_width = {"page": 398, "half": 398}  # px, until the page has said how wide it is


def fit(content: float, beside: bool) -> bool:
    """content: how wide a card is on the page inside, two of them if beside (they stand in a row). True: the charts
    drawn so far have another width."""
    page = int(max(260, min(1100, content)))
    now = {"page": page, "half": (page - 46) // 2 if beside else page}
    if abs(now["page"] - _width["page"]) < 12 and abs(now["half"] - _width["half"]) < 12:
        return False
    _width.update(now)
    return True


def page_width() -> int:
    return _width["page"]


def half_width() -> int:
    """Of a card that stands beside another; the page's where none does."""
    return _width["half"]


@dataclass(frozen=True)
class Unit:
    """Figures with their unit. On an axis they get the decimals its steps need."""

    name: str = ""
    times: float = 1
    decimals: int = 0
    short: bool = False  # "12K"

    def __call__(self, v: float) -> str:
        v *= self.times
        if self.short and not self.name and abs(v) >= 10000:
            return f"{v / 1000:g}K"
        return f"{v:,.{self.decimals}f}{self.name}"

    def at(self, step: float) -> Unit:
        step *= self.times
        needed = next((d for d in range(4) if abs(round(step, d) - step) < 1e-9), 3)
        return Unit(self.name, self.times, needed, short=True)


COUNT, PERCENT, SECONDS, MINUTES, MS = Unit(), Unit("%", 100), Unit("s"), Unit("m"), Unit(" ms")


def nice_ticks(lo: float, hi: float, n: int = 4, whole: bool = False) -> list[float]:
    """About n round steps that span lo to hi. whole: of things that are counted, of which there is no half."""
    if hi <= lo:
        hi = lo + 1
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    steps = [m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw]
    if whole:
        steps = [step for step in steps if step >= 1 and step == int(step)] or [1.0]
    step = min(steps, default=raw)
    start = math.floor(lo / step + 1e-9) * step
    ticks = [round(start, 10)]
    while ticks[-1] < hi - step * 1e-6:
        ticks.append(round(ticks[-1] + step, 10))
    if len(ticks) == 1:
        ticks.append(round(start + step, 10))
    return ticks


class Plot:
    """A chart being drawn: where its values go, and the SVG so far."""

    def __init__(self, ticks: Sequence[float], unit: Format, wide: bool, height: int = 0, below: int = BOTTOM):
        """ticks: of the axis at the left. height: 0 for what suits the width. below: px under the plot."""
        if isinstance(unit, Unit) and len(ticks) > 1:
            unit = unit.at(ticks[1] - ticks[0])
        names = [unit(t) for t in ticks]
        self.w = _width["page" if wide else "half"]
        self.h = height or round(min(240, max(176, self.w * 0.46)))
        self.left = 8 + max(map(width_of, names))
        self.width = self.w - self.left - RIGHT
        self.height = self.h - TOP - below
        self.base = TOP + self.height
        self.parts: list[str] = []
        self._low, self._span = ticks[0], (ticks[-1] - ticks[0]) or 1
        for t, name in zip(ticks, names):
            self.line(self.y(t), "grid")
            self.text(self.left - 7, self.y(t) + 0.36 * TEXT, "ylab", name)

    def y(self, value: float) -> float:
        return TOP + self.height * (1 - (value - self._low) / self._span)

    def line(self, y: float, cls: str) -> None:
        self.parts.append(f'<line x1="{self.left:.1f}" x2="{self.w - RIGHT}" y1="{y:.1f}" y2="{y:.1f}" class="{cls}"/>')

    def text(self, x: float, y: float, cls: str, text: str) -> None:
        self.parts.append(f'<text x="{x:.1f}" y="{y:.1f}" class="{cls}">{esc(text)}</text>')

    def x_label(self, x: float, text: str) -> None:
        """Under the plot, and never over the chart's edge (label_places leaves room for that)."""
        half = width_of(text) / 2
        self.text(min(max(x, half), self.w - half), self.base + TEXT + 6, "xlab", text)

    def x_labels(self, labels: Sequence[str], from_last: bool) -> None:
        slot = self.width / max(1, len(labels))
        for i in label_places(labels, slot, from_last):
            self.x_label(self.left + slot * (i + 0.5), labels[i])

    def bar(self, x: float, y: float, width: float, height: float, color: str, end: bool = True) -> None:
        """end: its top is the bar's, which is rounded."""
        r = min(ROUND, width / 2, height) if end else 0
        top = f"V{y + r:.1f}q0,{-r:.1f} {r:.1f},{-r:.1f}h{width - 2 * r:.1f}q{r:.1f},0 {r:.1f},{r:.1f}"
        self.parts.append(f'<path d="M{x:.1f},{y + height:.1f}{top}V{y + height:.1f}z" style="fill:{COLORS[color]}"/>')

    def dot(self, x: float, y: float, color: str, tip: str = "", seen: bool = True) -> None:
        """Not seen, it is there for a tap, which finds the nearest (dashboard.js)."""
        title = f"<title>{esc(tip)}</title>" if tip else ""
        style = f' style="fill:{COLORS[color]}"' if seen else ""
        cls = "dot" if seen else "tap"
        self.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" class="{cls}"{style}>{title}</circle>')

    def path(self, points: Sequence[tuple[float, float]], color: str, shaded: bool = False) -> None:
        d = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
        if shaded:
            ends = f"{points[0][0]:.1f},{self.base:.1f}", f"{points[-1][0]:.1f},{self.base:.1f}"
            self.parts.append(f'<polygon points="{ends[0]} {d} {ends[1]}" class="wash" style="fill:{COLORS[color]}"/>')
        self.parts.append(f'<polyline points="{d}" class="line" style="stroke:{COLORS[color]}"/>')

    def svg(self, said: str, cls: str = "") -> str:
        """said: what it shows, in a sentence for who can't see it. cls: "points" of a chart whose points are each by
        itself; in the others what stands over one another is of one column (dashboard.js)."""
        begins = (
            f'<svg class="{" ".join(filter(None, ("chart", cls)))}" viewBox="0 0 {self.w} {self.h}" role="img" '
            f'aria-label="{esc(said)}">'
        )
        return f"{begins}{''.join(self.parts)}</svg>"


def label_places(labels: Sequence[str], slot: float, from_last: bool) -> list[int]:
    """Which of the labels are drawn, one every slot px: as many as fit side by side, a round number apart. Of a count
    the round numbers."""
    n = len(labels)
    widest = max(map(width_of, labels), default=0)
    moved = max(0.0, (widest - slot) / 2 - RIGHT)  # by how much the last one may be, to stay on the chart
    least = (widest + APART + moved) / slot
    counted = all(label.isdigit() for label in labels) and n > 1 and int(labels[1]) - int(labels[0]) == 1
    step = next((s for s in (TENS if counted else STEPS) if s >= least), math.ceil(least))
    if counted:
        return [i for i, label in enumerate(labels) if not int(label) % step]
    return list(range(n - 1, -1, -step))[::-1] if from_last else list(range(0, n, step))


def legend(items: Sequence[tuple[str, str]]) -> str:
    """items: [(label, a colour of COLORS, or "exact": the dashed line of against, or that of a goal)]"""
    keys = []
    for label, color in items:
        look = 'class="exact"' if color == "exact" else f'style="background:{COLORS[color]}"'
        keys.append(f'<span class="lg"><i {look}></i>{esc(label)}</span>')
    return f'<div class="legend">{"".join(keys)}</div>'


def _hit(x: float, y: float, width: float, height: float, tip: str) -> str:
    """A column that says something, all of it."""
    place = f'x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}"'
    return f'<rect {place} class="hit"><title>{esc(tip)}</title></rect>'


def nothing(why: str = "Nothing in this range.") -> str:
    return f'<div class="empty-msg">{esc(why)}</div>'


def stacked_bars(
    labels: Sequence[str],
    series: Series,
    unit: Format = COUNT,
    tip: Format | None = None,
    wide: bool = True,
    from_last: bool = False,
    ref: float | None = None,
    height: int = 0,
    names: Sequence[str] = (),
    total: Format | None = None,
    none: str = "",
    airy: bool = False,
) -> str:
    """The first series is at the bottom. from_last: the last label is drawn whatever else is (a chart's today). ref
    draws a dashed line at that value ("exact" in the legend). names: what a tip calls each column, where that is not
    its label. total: how a tip says all of a column, before its parts. none: what it says of an empty one. airy: room
    between the bars, so that a few of them don't make a wall."""
    n = len(labels)
    names = names or labels
    totals = [sum((values[i] or 0) for _, _, values in series) for i in range(n)]
    highest = max([*totals, (ref or 0) * 1.05])
    if highest <= 0:
        return nothing()
    plot = Plot(nice_ticks(0, highest, whole=unit is COUNT), unit, wide, height)
    plot.x_labels(labels, from_last)
    slot = plot.width / n
    thick = min(THICKEST, max(1, slot - min(GAP, slot * 0.3)))
    if airy:
        thick = min(thick, max(SLIM, slot * AIRY))
    for i, all_of_it in enumerate(totals):
        x, told, below = plot.left + slot * i, [names[i]], 0.0
        if all_of_it <= 0:
            if none:
                plot.parts.append(_hit(x, TOP, slot, plot.height, f"{names[i]}\n{none}"))
            continue
        if total:
            told.append(total(all_of_it))
        parts = [(name, color, values[i] or 0) for name, color, values in series if (values[i] or 0) > 0]
        for part, (name, color, v) in enumerate(parts):
            bottom, top = plot.y(below), plot.y(below + v)
            last = part == len(parts) - 1
            split = 0 if last or thick < SPLIT_FROM or bottom - top <= GAP + 1 else GAP
            plot.bar(x + (slot - thick) / 2, top + split, thick, max(0.5, bottom - top - split), color, last)
            told.append(f"{name}: {(tip or unit)(v)}")
            below += v
        plot.parts.append(_hit(x, TOP, slot, plot.height, "\n".join(told)))
    if ref:
        plot.line(plot.y(ref), "ref")
    most = max(range(n), key=totals.__getitem__)
    return plot.svg(f"{names[0]} to {names[-1]}. The most is {(total or tip or unit)(totals[most])}, {names[most]}.")


def line_chart(
    labels: Sequence[str],
    series: Series,
    unit: Format = COUNT,
    tip: Format | None = None,
    ymin: float | None = None,
    wide: bool = True,
    from_last: bool = False,
    shaded: bool = False,
    instead: str = "Nothing in this range.",
    names: Sequence[str] = (),
) -> str:
    """A None among the values is a gap in the line; if there is nothing else, instead is said. The points are dots
    where they are few, else only one with no neighbour and, in a chart up to now (from_last), each line's last, with
    its value where there is one line. Where there is no room for dots, a point with no neighbour is a piece of line.
    names: what a tip calls each point, where that is not its label."""
    known = [v for _, _, values in series for v in values if v is not None]
    if not known:
        return nothing(instead)
    lo, hi = min(known), max(known)
    if ymin is not None:
        lo = ymin
    elif hi - lo < hi * LEAST_SPAN:
        least, highest = hi * LEAST_SPAN, 1.0 if unit is PERCENT else math.inf
        hi = min(highest, (lo + hi + least) / 2)
        lo = hi - least
    else:
        lo = max(0.0, lo - (hi - lo) * 0.15)
    plot = Plot(nice_ticks(lo, hi), unit, wide)
    plot.x_labels(labels, from_last)
    slot, names = plot.width / len(labels), names or labels
    for name, color, values in series:
        points = [None if v is None else (plot.left + slot * (i + 0.5), plot.y(v)) for i, v in enumerate(values)]
        for stretch in _stretches(points):
            if len(stretch) > 1:
                plot.path(stretch, color, shaded)
            elif slot < DOT:
                x, y = stretch[0]
                plot.path([(x - slot / 2 + 1, y), (x + slot / 2 - 1, y)], color, shaded)
        last = max((i for i, p in enumerate(points) if p is not None), default=None)
        few = sum(p is not None for p in points) <= FEW
        for i, point in enumerate(points):
            if point is None:
                continue
            alone = slot >= DOT and (i == 0 or points[i - 1] is None) and (points[i + 1 :] or [None])[0] is None
            said = f"{names[i]}\n{name}: {(tip or unit)(values[i])}"  # type: ignore[arg-type]
            plot.dot(*point, color, said, seen=alone or few or (from_last and i == last))
        if last is not None and from_last and len(series) == 1:
            y, before = points[last][1], points[last - 1] if last else None  # type: ignore[index]
            above = before is None or before[1] >= y
            value = (tip or unit)(values[last])  # type: ignore[arg-type]
            right = min(plot.w - 2, points[last][0] + width_of(value) / 2 + 2)  # type: ignore[index]
            plot.text(right, y - 10 if above and y > TOP + 12 else y + TEXT + 8, "end", value)
    said = "".join(f" {name} {_from_to(values, tip or unit)}." for name, _, values in series)
    return plot.svg(f"{names[0]} to {names[-1]}.{said}")


def _from_to(values: Values, named: Format) -> str:
    known = [v for v in values if v is not None]
    return f"{named(min(known))} to {named(max(known))}, last {named(known[-1])}" if known else "none"


def _stretches(points: Sequence[tuple[float, float] | None]) -> list[list[tuple[float, float]]]:
    """The points between the gaps."""
    out: list[list[tuple[float, float]]] = [[]]
    for point in points:
        if point is None:
            out.append([])
        else:
            out[-1].append(point)
    return [stretch for stretch in out if stretch]


@dataclass
class Real:
    """What happened to the predictions of one chart (against)."""

    color: str
    points: Sequence[tuple[float, float, str]]  # (predicted, real, its tip)
    joined: bool = True
    band: Sequence[tuple[float, float, float]] = ()  # (predicted, from, to): where chance alone could put the line


def against(
    real: Sequence[Real],
    unit: Unit,
    xlabel: str,
    lo: float = 0,
    hi: float = 0,
    counts: Sequence[tuple[float, float, int]] = (),
) -> str:
    """Predictions (across) against what happened (up), on two axes of the same length: on the dashed line it is as
    predicted. For a card that stands beside another. hi: 0 for what the points need. counts: (from, to, how many),
    drawn under it on the same axis."""
    if not any(r.points for r in real):
        return nothing()
    hi = hi or max(max(p[:2]) for r in real for p in r.points)
    ticks = nice_ticks(lo, hi)
    strip = 58 if counts else 0
    below = BOTTOM + LINE + strip
    plot = Plot(ticks, unit, False, min(330, max(230, round(half_width() * 0.62))) + strip, below)
    low, span = ticks[0], ticks[-1] - ticks[0]

    def x(v: float) -> float:
        return plot.left + plot.width * (v - low) / span

    named = unit.at(ticks[1] - ticks[0])
    for t in ticks:
        plot.text(min(x(t), plot.w - width_of(named(t)) / 2), plot.h - 4 - LINE, "xlab", named(t))
    plot.text(plot.left + plot.width / 2, plot.h - 4, "axlab", xlabel)
    for r in real:
        if len(r.band) > 1:
            edge = [(x(at), plot.y(max(low, a))) for at, a, _ in r.band]
            edge += [(x(at), plot.y(min(ticks[-1], b))) for at, _, b in reversed(r.band)]
            shape = " ".join(f"{a:.1f},{b:.1f}" for a, b in edge)
            plot.parts.append(f'<polygon points="{shape}" class="wash" style="fill:{COLORS[r.color]}"/>')
    ends = f'x1="{x(low):.1f}" y1="{plot.y(low):.1f}" x2="{x(ticks[-1]):.1f}" y2="{plot.y(ticks[-1]):.1f}"'
    plot.parts.append(f'<line {ends} class="ref"/>')
    for r in real:
        spots = [(x(a), plot.y(b), tip) for a, b, tip in r.points]
        if r.joined and len(spots) > 1:
            plot.path([s[:2] for s in spots], r.color)
        for a, b, tip in spots:
            plot.dot(a, b, r.color, tip)
    _strip(plot, counts, x, strip)
    at = [f"{unit(a)} {unit(b)}" for a, b, _ in real[-1].points]
    return plot.svg(f"{xlabel} and what happened, {', '.join(at)}.", "points")


def _strip(plot: Plot, counts: Sequence[tuple[float, float, int]], x: Callable[[float], float], strip: int) -> None:
    """How many there were of each prediction, between the plot and its axis."""
    most = max((n for _, _, n in counts), default=0)
    if not most:
        return
    base, room = plot.base + strip - 2, strip - 20
    plot.line(base, "grid")
    for a, b, n in counts:
        if n:
            slot, height = x(b) - x(a), max(1, room * n / most)
            thick = min(THICKEST, max(1, slot - GAP))
            plot.bar(x(a) + (slot - thick) / 2, base - height, thick, height, "muted")
            plot.parts.append(_hit(x(a), base - room, slot, room, many(n, "answer")))
