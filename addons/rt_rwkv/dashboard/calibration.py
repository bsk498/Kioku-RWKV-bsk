"""Predictions against what happened: of the cards given a chance of about so much, how many were passed."""

from __future__ import annotations

import math
from collections.abc import Iterable

from ..formats import many, percent
from . import charts

FEWEST = 10  # answers, for a dot on the chart
CHANCE = "The pale band is how far off chance alone could put it."
FINE = 500  # answers, for dots 5% apart instead of 10%


class Bins:
    """Predictions by how high they are. pairs: (the chance given, passed or not)."""

    def __init__(self, pairs: Iterable[tuple[float, bool]]) -> None:
        kept = list(pairs)
        self.n = len(kept)
        self.size = 0.05 if self.n >= FINE else 0.1
        of = round(1 / self.size)
        self.counts, self._predicted, self._passed = [0] * of, [0.0] * of, [0] * of
        for chance, passed in kept:
            i = min(of - 1, max(0, int(chance / self.size + 1e-9)))
            self.counts[i] += 1
            self._predicted[i] += chance
            self._passed[i] += bool(passed)

    @property
    def mean(self) -> float | None:
        return sum(self._predicted) / self.n if self.n else None

    @property
    def pass_rate(self) -> float | None:
        return sum(self._passed) / self.n if self.n else None

    @property
    def gap(self) -> float:
        """How many points more were passed than predicted."""
        return 100 * ((self.pass_rate or 0) - (self.mean or 0))

    def points(self, name: str = "", outcome: str = "Remembered") -> list[tuple[float, float, str]]:
        """(predicted, passed, a tip) of each with enough answers. name: where there is another line beside it."""
        out = []
        for i, n in enumerate(self.counts):
            if n >= FEWEST:
                chance, passed = self._predicted[i] / n, self._passed[i] / n
                of = f"{name}, {many(n, 'answer')}" if name else many(n, "answer")
                out.append((chance, passed, f"{of}\nPredicted {percent(chance)}\n{outcome} {percent(passed)}"))
        return out

    def band(self) -> list[tuple[float, float, float]]:
        """(predicted, from, to): where the true share lies with 95% certainty (Wilson)."""
        out = []
        for i, n in enumerate(self.counts):
            if n >= FEWEST:
                p, z = self._passed[i] / n, 1.96
                middle, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
                out.append(
                    (self._predicted[i] / n, (middle - half) / (1 + z * z / n), (middle + half) / (1 + z * z / n))
                )
        return out

    @property
    def banded(self) -> bool:
        """The band is drawn from one dot to the next."""
        return len(self.points()) > 1

    def strip(self) -> list[tuple[float, float, int]]:
        return [(i * self.size, (i + 1) * self.size, n) for i, n in enumerate(self.counts)]


def chart(
    main: Bins,
    xlabel: str,
    beside: Bins | None = None,
    name: str = "Reviews",
    other: str = "",
    outcome: str = "Remembered",
) -> str:
    """beside: another kind of answers, in grey. outcome: what a pass is called."""
    shown = [b for b in (main, beside) if b is not None]
    lowest = min((p[0] for b in shown for p in b.points()), default=0)
    real = [charts.Real("real", main.points(name, outcome), band=main.band())]
    if beside is not None:
        real.insert(0, charts.Real("muted", beside.points(other, outcome)))
    if not any(r.points for r in real):
        return charts.nothing(f"The chart needs {FEWEST} answers with about the same chance.")
    lo = 0 if lowest < 0.5 else 0.5
    begins = charts.nice_ticks(lo, 1)[0]
    counts = [c for c in main.strip() if c[0] >= begins - 1e-9]
    return charts.against(real, charts.PERCENT, xlabel, lo, 1, counts)
