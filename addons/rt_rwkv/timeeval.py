"""How good the time model is (the dashboard's Accuracy tab): its predictions, made before the button is known,
against the answers' real times, next to what the original Remaining Time add-on would have said.
"""

from __future__ import annotations

import bisect
import math
from dataclasses import dataclass, field

from .timedata import build_examples
from .timemodel import CAP_HIT, CAP_SECONDS, EVAL_VERSION, FAIL, PaceCorrection, TimeModel, dot

OLD_WINDOW = 50  # the original add-on: mean of your last 50 answers
OLD_START = 10.0  # its guess before any answers
GROUPS = 10  # of answers, for the chart
SESSION_SLACK = 2  # seconds a session's answers may lie outside its own times


def predict_unknown(model: TimeModel, x: list[float], kind: str, p: float | None = None):
    """(expected seconds, the mixture's (weight, mean, variance) of log-seconds) for an answer whose button isn't
    known yet."""
    if p is None:
        p = model.pass_rate(kind)
    pred, mixture = 0.0, []
    for fail, weight in ((False, p), (True, 1 - p)):
        xx = x[:]
        xx[FAIL : FAIL + 3] = float(fail), float(fail and kind == "lrn"), float(fail and kind == "rev")
        mean, var = dot(model.params["w"], xx), model.variance(kind, fail)
        pred += weight * min(math.exp(mean + var / 2.0), CAP_SECONDS)
        mixture.append((weight, mean, var))
    return pred, mixture


def _log_density(y: float, mixture) -> float:
    """Log of a mixture of normals in log-seconds space."""
    total = 0.0
    for weight, mean, var in mixture:
        var = max(var, 1e-4)
        total += weight * math.exp(-((y - mean) ** 2) / (2 * var)) / math.sqrt(2 * math.pi * var)
    return math.log(max(total, 1e-300))


class OldPredictor:
    """The original add-on's predictor, replayed: every card is expected to
    take the average of your last 50 answer times (10 s with no history).
    For log loss it uses a log-normal with the mean and spread of the same
    50 log-times."""

    def __init__(self, seed=()):
        self.recent = list(seed)[-OLD_WINDOW:]

    def seconds(self) -> float:
        return sum(self.recent) / len(self.recent) if self.recent else OLD_START

    def mixture(self):
        if not self.recent:
            return ((1.0, math.log(OLD_START), 0.5),)
        logs = [math.log(t) for t in self.recent]
        mean = sum(logs) / len(logs)
        var = sum((y - mean) ** 2 for y in logs) / max(1, len(logs) - 1) if len(logs) > 1 else 0.5
        return ((1.0, mean, max(var, 0.01)),)

    def add(self, seconds: float) -> None:
        if seconds >= CAP_HIT:  # the original also skipped answers at the limit
            return
        self.recent.append(seconds)
        if len(self.recent) > OLD_WINDOW:
            self.recent.pop(0)


@dataclass
class _Predictions:
    """What one predictor said of the answers under the limit, and the negative log-likelihood of each."""

    seconds: list[float] = field(default_factory=list)
    nll: list[float] = field(default_factory=list)

    def add(self, seconds: float, y: float, mixture) -> None:
        self.seconds.append(seconds)
        self.nll.append(-_log_density(y, mixture))

    def chunk_error(self, actual: list[float], chunk: int) -> float:
        """The mean error of the total over `chunk` answers in a row."""
        errors = []
        for s in range(0, len(actual) - chunk + 1, chunk):
            total = sum(actual[s : s + chunk])
            errors.append(abs(sum(self.seconds[s : s + chunk]) - total) / total)
        return _mean(errors)

    def mean_error(self, actual: list[float]) -> float:
        return _mean([abs(p - a) for p, a in zip(self.seconds, actual)])

    def groups(self, actual: list[float]) -> list[list[float]]:
        """The answers in tenths by how long they were predicted to take, each as [the mean predicted, the mean time
        they took, how many]."""
        ranked = sorted(zip(self.seconds, actual))
        n = len(ranked)
        cuts = [n * i // GROUPS for i in range(GROUPS + 1)]
        tenths = [ranked[a:b] for a, b in zip(cuts, cuts[1:]) if b > a]
        return [[round(_mean([p for p, _ in t]), 2), round(_mean([a for _, a in t]), 2), len(t)] for t in tenths]

    def stats(self, actual: list[float]) -> dict:
        n = len(actual)
        if n < 2:
            return {}
        preds = self.seconds
        ma, mp = sum(actual) / n, sum(preds) / n
        sse = sum((a - q) ** 2 for a, q in zip(actual, preds))
        sst = sum((a - ma) ** 2 for a in actual)
        spp = sum((q - mp) ** 2 for q in preds)
        cov = sum((a - ma) * (q - mp) for a, q in zip(actual, preds))
        log_sse = sum((math.log(a) - math.log(max(q, 1e-6))) ** 2 for a, q in zip(actual, preds))
        return {
            "logloss": sum(self.nll) / n,
            "rmse_s": math.sqrt(sse / n),
            "mae_s": self.mean_error(actual),
            "r2": 1 - sse / sst if sst > 0 else 0.0,
            "corr": cov / math.sqrt(sst * spp) if sst > 0 and spp > 0 else 0.0,
            "bias_s": mp - ma,
            "rmse_log": math.sqrt(log_sse / n),
        }


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else float("nan")


def evaluate(model: TimeModel, examples, chunk: int = 50, warm_up=()) -> dict:
    """Per-answer and per-chunk accuracy of expected seconds when the button
    is NOT known (uses the kind's pass rate), vs the original add-on's
    rolling 50-answer average, both warmed up on the answers before the holdout.

    Answers that hit the 60 s limit (usually stepping away) have no true time, so every metric leaves them out,
    matching what the model is trained on."""
    before = [math.exp(e.y) for e in warm_up[-3 * OLD_WINDOW :]]
    old = OldPredictor(t for t in before if t < CAP_HIT)
    correction = PaceCorrection()
    for e in warm_up[-3 * PaceCorrection.WINDOW :]:
        correction.add(math.exp(e.y), predict_unknown(model, e.x, e.kind)[0])
    ours, theirs = _Predictions(), _Predictions()
    actual: list[float] = []
    for e in examples:
        seconds = math.exp(e.y)
        raw, mixture = predict_unknown(model, e.x, e.kind)
        if seconds < CAP_HIT:
            c = correction.factor()
            ours.add(raw * c, e.y, [(weight, mean + math.log(c), var) for weight, mean, var in mixture])
            theirs.add(old.seconds(), e.y, old.mixture())
            actual.append(seconds)
        correction.add(seconds, raw)
        old.add(seconds)
    return {
        "n": len(examples),
        "eval_version": EVAL_VERSION,
        "cap_hits": len(examples) - len(actual),
        "mae_s": ours.mean_error(actual),
        "baseline_mae_s": theirs.mean_error(actual),
        "chunk_err": ours.chunk_error(actual, chunk),
        "baseline_chunk_err": theirs.chunk_error(actual, chunk),
        "total_bias": (sum(ours.seconds) - sum(actual)) / max(1e-9, sum(actual)),
        "model": ours.stats(actual),
        "baseline": theirs.stats(actual),
        "groups": ours.groups(actual),
        "baseline_groups": theirs.groups(actual),
    }


def _replay_from(examples, start: float) -> int:
    """Where to begin, for predictors as they were at that time: 50 answers under the limit before it (neither
    remembers more)."""
    i = bisect.bisect_left([e.id_ms for e in examples], 1000 * (start - SESSION_SLACK))  # (key= needs Python 3.10)
    warm = max(OLD_WINDOW, PaceCorrection.WINDOW)
    while i and warm:
        i -= 1
        warm -= math.exp(examples[i].y) < CAP_HIT
    return i


def session_errors(model: TimeModel, rows, first_ids: dict, sessions) -> dict[float, dict]:
    """Per-session predicted vs actual answer time, replaying the review log (rows and first_ids as in
    timedata.build_examples). sessions: [(start_s, end_s)].

    Returns {start: {n, pred, actual, old, cap}}: pred sums the model's per-card estimate made before the button is
    known, actual the logged answer times (1-60 s, like the model), old the original add-on's rolling 50-answer
    average; cap counts the answers at the limit."""
    if not sessions:
        return {}
    examples, _ = build_examples(rows, first_ids, mu=model.mu)
    spans = sorted((float(s), float(e)) for s, e in sessions)
    starts = [s for s, _ in spans]
    out: dict[float, dict] = {}
    old = OldPredictor()
    correction = PaceCorrection()
    for e in examples[_replay_from(examples, starts[0]) :]:
        at, seconds = e.id_ms / 1000.0, math.exp(e.y)
        old_pred = old.seconds()
        old.add(seconds)
        raw, _ = predict_unknown(model, e.x, e.kind)
        pred = raw * correction.factor()
        correction.add(seconds, raw)
        j = bisect.bisect_right(starts, at + SESSION_SLACK) - 1
        if j < 0 or at > spans[j][1] + SESSION_SLACK:
            continue
        r = out.setdefault(spans[j][0], {"n": 0, "pred": 0.0, "actual": 0.0, "old": 0.0, "cap": 0})
        if seconds >= CAP_HIT:  # stepped away: real time unknown, left out on both sides
            r["cap"] += 1
            continue
        r["n"] += 1
        r["pred"] += pred
        r["actual"] += seconds
        r["old"] += old_pred
    return out
