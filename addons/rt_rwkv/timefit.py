"""Trains the time model (timemodel.py) on the review log. Runs once a day on a background thread: about a second
on a computer for the 60,000 answers it takes, several on a phone.
"""

from __future__ import annotations

import math
import time

from .timedata import Example, build_examples
from .timeeval import evaluate
from .timemodel import FEATURES, KINDS, LOG_CAP_HIT, TimeModel, dot

RIDGE = 1.0
FEWEST = 500  # answers to train on
ENOUGH = 20  # answers of a kind, for a rate or variance of its own


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting; a is n x n, b length n."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        m[col], m[pivot] = m[pivot], m[col]
        p = m[col][col]
        if abs(p) < 1e-12:
            continue
        for r in range(n):
            if r != col:
                f = m[r][col] / p
                if f:
                    mr, mc = m[r], m[col]
                    for c in range(col, n + 1):
                        mr[c] -= f * mc[c]
    return [m[i][n] / m[i][i] if abs(m[i][i]) > 1e-12 else 0.0 for i in range(n)]


def _normal_equations(examples: list[Example], before=None) -> tuple[list[list[float]], list[float]]:
    """(XᵀX, Xᵀy). before: those of the examples that come before these ones, which are added to."""
    n = len(FEATURES)
    xtx = [row[:] for row in before[0]] if before else [[0.0] * n for _ in range(n)]
    xty = before[1][:] if before else [0.0] * n
    for x, y, *_ in examples:
        for i in range(n):
            xi = x[i]
            if xi:
                row = xtx[i]
                for j in range(i, n):
                    row[j] += xi * x[j]
                xty[i] += xi * y
    for i in range(n):
        for j in range(i):
            xtx[i][j] = xtx[j][i]
    return xtx, xty


def _known(examples: list[Example]) -> list[Example]:
    return [e for e in examples if e.y < LOG_CAP_HIT]


def fit(examples: list[Example], ridge: float = RIDGE, sums=None) -> dict:
    """The model's params. Answers at Anki's 60 s limit are left out as targets: their real time is
    unknown (usually stepping away), and the timer trims those pauses anyway.
    They still count toward card history and pace in build_examples."""
    examples = _known(examples)
    sums = sums or _normal_equations(examples)
    xtx, xty = [row[:] for row in sums[0]], sums[1]
    for i in range(1, len(FEATURES)):  # the bias isn't penalised
        xtx[i][i] += ridge
    w = solve(xtx, xty)
    # residual variance per kind and outcome
    sse: dict[str, float] = {}
    count: dict[str, int] = {}
    for x, y, kind, fail, _ in examples:
        r = y - dot(w, x)
        key = f"{kind}_{int(fail)}"
        sse[key] = sse.get(key, 0.0) + r * r
        count[key] = count.get(key, 0) + 1
    pass_rate = {}
    for kind in KINDS:
        fails = [e.fail for e in examples if e.kind == kind]
        pass_rate[kind] = 1 - sum(fails) / len(fails) if len(fails) >= ENOUGH else 0.85
    return {
        "w": w,
        "var": {k: sse[k] / count[k] for k in sse if count[k] >= ENOUGH},
        "allvar": sum(sse.values()) / max(1, sum(count.values())),
        "pass": pass_rate,
    }


def train_from_revlog(rows, first_ids: dict, holdout: float = 0.15) -> TimeModel | None:
    """Fits on the older part, reports accuracy on the newest `holdout` share, then refits on everything. None
    with too few answers. rows and first_ids as in build_examples."""
    examples, mu = build_examples(rows, first_ids)
    if len(examples) < FEWEST:
        return None
    cut = int(len(examples) * (1 - holdout))
    older, newest = examples[:cut], examples[cut:]
    sums = _normal_equations(_known(older))
    metrics = evaluate(TimeModel(fit(older, sums=sums), mu), newest, warm_up=older)
    sums = _normal_equations(_known(newest), sums)
    meta = {"trained_at": time.time(), "n_train": len(examples), "holdout": metrics, "spread": _spread(sums[0])}
    return TimeModel(fit(examples, sums=sums), mu, meta)


def _spread(xtx) -> list[float]:
    """Each feature's standard deviation, from the sums of its products with the bias and with itself."""
    n = xtx[0][0]
    return [math.sqrt(max(0.0, xtx[i][i] / n - (xtx[0][i] / n) ** 2)) for i in range(len(FEATURES))]
