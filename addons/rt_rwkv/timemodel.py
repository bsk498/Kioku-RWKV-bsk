"""How long an answer takes: a model per card, trained on Anki's own review log.

Ridge regression on log(seconds), one shared design with
  - the card's kind (new / learning / review), whether the answer was Again, and their interaction
  - the card's own history: shrunken mean log-time of its previous answers, how many there were, its lapses,
    its last interval
  - your pace right now: mean log-time of the previous answers of this sitting (a 10-minute break ends one)
  - minutes into the sitting, time of day
Expected seconds for a card whose button isn't known yet: p * E[t | pass] + (1 - p) * E[t | Again], where p is
RWKV's R for review cards (when there is one) or your pass rate for that kind. E[t | ...] = exp(mu + sigma² / 2)
with a residual variance per kind and outcome.

Pure Python, no numpy: it runs wherever Anki does. timefit.py trains it, timeeval.py says how good it is.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Sequence
from operator import mul

CAP_SECONDS = 60.0  # Anki's own limit on an answer's time, unless the preset says otherwise
MIN_SECONDS = 1.0
CAP_HIT = CAP_SECONDS - 0.5  # an answer at the limit: true time unknown
LOG_CAP_HIT = math.log(CAP_HIT)
SITTING_BREAK = 600  # seconds between answers that start a new sitting
PACE_WINDOW = 30
EVAL_VERSION = 5  # of meta's holdout (timeeval.evaluate): a model with an older one is trained again
HISTORY_SHRINK = 2.0  # pseudo-answers pulling a card's history to the mean
KINDS = ("new", "lrn", "rev")

FEATURES = [
    "bias",
    "k_lrn",
    "k_rev",
    "fail",
    "fail_lrn",
    "fail_rev",
    "hist",  # shrunken card mean log-time minus global mean
    "hist_n",  # log1p(previous answers of this card)
    "lapses",  # log1p(previous lapses)
    "ivl",  # log1p(last interval days), reviews only
    "pace",  # sitting mean log-time minus global mean
    "pace_n",  # log1p(answers so far this sitting), capped
    "sitting_min",  # log1p(minutes into sitting)
    "hour_sin",
    "hour_cos",
]
FAIL = FEATURES.index("fail")  # and fail_lrn, fail_rev after it
# the terms every card of a sitting shares: log E[t] is linear, so they factor out
_SHARED = tuple(FEATURES.index(f) for f in ("pace", "pace_n", "sitting_min", "hour_sin", "hour_cos"))
_OWN = tuple(i for i in range(len(FEATURES)) if i not in _SHARED)


def log_seconds(ms: float) -> float:
    """An answer's time as the model sees it: its logarithm, between 1 and 60 s."""
    return math.log(min(max(ms / 1000.0, MIN_SECONDS), CAP_SECONDS))


def hour_of(at: float | None = None) -> float:
    """The time of day, summer time as it was then."""
    t = time.localtime(at)
    return t.tm_hour + t.tm_min / 60.0


def feature_vector(
    kind: str,
    fail: bool,
    hist_n: int,
    hist_sum: float,
    lapses: int,
    last_ivl: int,
    pace_vals: Sequence[float],
    sitting_min: float,
    hour: float,
    mu: float,
    pace_count: int | None = None,
) -> list[float]:
    hist = (hist_sum + HISTORY_SHRINK * mu) / (hist_n + HISTORY_SHRINK) - mu
    pace = sum(pace_vals) / len(pace_vals) - mu if pace_vals else 0.0
    return [
        1.0,
        1.0 if kind == "lrn" else 0.0,
        1.0 if kind == "rev" else 0.0,
        1.0 if fail else 0.0,
        1.0 if fail and kind == "lrn" else 0.0,
        1.0 if fail and kind == "rev" else 0.0,
        hist,
        math.log1p(hist_n),
        math.log1p(lapses),
        math.log1p(max(last_ivl, 0)) if kind == "rev" else 0.0,
        pace,
        math.log1p(min(len(pace_vals) if pace_count is None else pace_count, PACE_WINDOW)),
        math.log1p(max(sitting_min, 0.0)),
        math.sin(2 * math.pi * hour / 24.0),
        math.cos(2 * math.pi * hour / 24.0),
    ]


def dot(w: Sequence[float], x: Sequence[float]) -> float:
    return sum(map(mul, w, x))


class TimeModel:
    """The trained weights. meta: when it was trained, on how many answers, and how it did (timeeval.evaluate)."""

    def __init__(self, params: dict | None = None, mu: float | None = None, meta: dict | None = None):
        self.params = params  # timefit.fit
        self.mu = mu  # the mean log-time of all answers
        self.meta = meta or {}

    @property
    def trained(self) -> bool:
        return self.params is not None

    def pass_rate(self, kind: str, otherwise: float = 0.85) -> float:
        return self.params["pass"].get(kind, otherwise)

    def variance(self, kind: str, fail: bool) -> float:
        return self.params["var"].get(f"{kind}_{int(fail)}", self.params["allvar"])

    def expected_seconds(
        self,
        kind: str,
        *,
        p: float | None = None,
        hist_n: int = 0,
        hist_sum: float = 0.0,
        lapses: int = 0,
        last_ivl: int = 0,
        pace_vals: Sequence[float] = (),
        sitting_min: float = 0.0,
        hour: float | None = None,
        pace_count: int = PACE_WINDOW,
    ) -> float:
        """Expected seconds for one answer of a card of this kind.
        pace_count defaults to a warmed-up sitting: upcoming cards come after
        the ones already answered, so the slow first-cards effect is skipped."""
        if hour is None:
            hour = hour_of()
        if p is None:
            p = self.pass_rate(kind)
        p = min(max(p, 0.0), 1.0)
        out = []
        for fail in (False, True):
            x = feature_vector(
                kind,
                fail,
                hist_n,
                hist_sum,
                lapses,
                last_ivl,
                list(pace_vals)[-PACE_WINDOW:],
                sitting_min,
                hour,
                self.mu,
                pace_count,
            )
            mean = dot(self.params["w"], x)
            out.append(min(math.exp(mean + self.variance(kind, fail) / 2.0), CAP_SECONDS))
        return p * out[0] + (1 - p) * out[1]

    # --- many cards of one sitting: exp(common_log) times exp(card_logs), capped, is the same ---
    def common_log(
        self,
        pace_vals: Sequence[float] = (),
        sitting_min: float = 0.0,
        hour: float | None = None,
        pace_count: int = PACE_WINDOW,
    ) -> float:
        if hour is None:
            hour = hour_of()
        pace = list(pace_vals)[-PACE_WINDOW:]
        x = feature_vector("rev", False, 0, 0.0, 0, 0, pace, sitting_min, hour, self.mu, pace_count)
        w = self.params["w"]
        return sum(w[i] * x[i] for i in _SHARED)

    def card_logs(
        self, kind: str, hist_n: int = 0, hist_sum: float = 0.0, lapses: int = 0, last_ivl: int = 0
    ) -> tuple[float, float]:
        """(log mean seconds if you pass, if Again) without the shared terms, residual variance included."""
        w = self.params["w"]
        out = []
        for fail in (False, True):
            x = feature_vector(kind, fail, hist_n, hist_sum, lapses, last_ivl, [], 0.0, 0.0, self.mu, 0)
            out.append(sum(w[i] * x[i] for i in _OWN) + self.variance(kind, fail) / 2.0)
        return out[0], out[1]

    def to_json(self) -> str:
        return json.dumps({"params": self.params, "mu": self.mu, "meta": self.meta, "features": FEATURES})

    @classmethod
    def from_json(cls, text: str) -> TimeModel:
        """Untrained, when it was made for other features."""
        d = json.loads(text)
        if d.get("features") != FEATURES:
            return cls()
        return cls(d["params"], d["mu"], d.get("meta"))


class PaceCorrection:
    """Scales the model by how your recent focused answers compared with its
    predictions: total actual / total predicted over the last 50, eased in over
    the first 25 and kept within 0.7-1.4. This is the self-correction that lets a
    plain rolling average track your speed, applied on top of the model."""

    WINDOW = 50
    SHRINK = 25.0

    def __init__(self) -> None:
        self.recent: list[tuple[float, float]] = []  # (actual, predicted)

    def factor(self) -> float:
        actual = sum(a for a, _ in self.recent)
        predicted = sum(p for _, p in self.recent)
        if predicted <= 0:
            return 1.0
        w = len(self.recent) / (len(self.recent) + self.SHRINK)
        return min(max(1 + w * (actual / predicted - 1), 0.7), 1.4)

    def add(self, actual: float, predicted: float | None) -> None:
        if actual >= CAP_HIT or not predicted or predicted <= 0:
            return
        self.recent.append((actual, predicted))
        if len(self.recent) > self.WINDOW:
            self.recent.pop(0)

    @classmethod
    def from_pairs(cls, pairs) -> PaceCorrection:
        c = cls()
        for actual, predicted in pairs:
            c.add(actual, predicted)
        return c
