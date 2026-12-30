"""Predicts whether you'll pass the card on screen, before you answer.

RWKV's raw R can be badly calibrated for a given person, so this refits it on
your own logged answers (predictions.py): logistic regression on logit(R) and
card kind, fitted with Newton's method (pure Python) once 20 more answers are
logged and kept in user_files/predictor.json. It uses R as known before the card is
flipped (the card's score from the last RWKV queue refresh), because the fork
only computes the fresh R and P(Again) after the flip. Before there's
enough data, or on cards RWKV doesn't score, it falls back to the card's own
pass history shrunk toward your average for that kind of card.
"""

from __future__ import annotations

import math

from .files import read_json, save_json, user_file
from .predictions import Prediction, load_predictions, logged_after
from .tasks import in_background, log

PREDICTOR_FILE = user_file("predictor.json")
MIN_ROWS = 150
LEARN_FROM = 20  # answers logged since the last fit
HIST_SHRINK = 4.0
STEEPEST = 10  # a weight beyond this comes of answers that were all passed: no place to go on from
FEATURES = ["bias", "logit_R", "learning_step"]


def logit(p: float) -> float:
    p = min(max(p, 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1 / (1 + math.exp(-z))
    e = math.exp(z)
    return e / (1 + e)


def features(r: float, kind: str) -> list[float]:
    return [1.0, logit(r), 1.0 if kind != "rev" else 0.0]


def _chance(w: list[float], x: list[float]) -> float:
    return sigmoid(sum(a * b for a, b in zip(w, x)))


def fit_logistic(xs, ys, ridge: float = 1.0, iters: int = 25, w=None) -> list[float]:
    """Logistic regression on rows of FEATURES ([1, logit R, learning step]) by Newton's method,
    from the weights w (zeros if none). Rows with the same features are summed first (R is
    logged to four decimals and the step is a flag: 20,000 rows are a few thousand points) and
    the three features are written out: about seven times faster than a loop over rows and
    features, and the main thread waits for Python while this runs."""
    from .timefit import solve  # (here: nothing is fitted as the app starts)

    if xs and len(xs[0]) != len(FEATURES):
        raise ValueError("expected rows of FEATURES")
    points: dict[tuple[float, float], list] = {}
    for x, y in zip(xs, ys):
        at = points.setdefault((x[1], x[2]), [0, 0])
        at[0] += 1
        at[1] += y
    rows = [(b, c, n, passed) for (b, c), (n, passed) in points.items()]
    w0, w1, w2 = w if w else (0.0, 0.0, 0.0)
    exp = math.exp
    for _ in range(iters):
        g0 = g1 = g2 = 0.0
        h00 = h01 = h02 = h11 = h12 = h22 = 0.0
        for b, c, n, passed in rows:
            z = w0 + w1 * b + w2 * c
            if z >= 0:
                p = 1 / (1 + exp(-z))
            else:
                e = exp(z)
                p = e / (1 + e)
            g = passed - n * p  # n rows' gradient
            v = n * p * (1 - p)
            vb, vc = v * b, v * c
            g0 += g
            g1 += g * b
            g2 += g * c
            h00 += v
            h01 += vb
            h02 += vc
            h11 += vb * b
            h12 += vb * c
            h22 += vc * c
        # the ridge on every weight but the bias
        g1 -= ridge * w1
        g2 -= ridge * w2
        step = solve([[h00, h01, h02], [h01, h11 + ridge, h12], [h02, h12, h22 + ridge]], [g0, g1, g2])
        w0, w1, w2 = w0 + step[0], w1 + step[1], w2 + step[2]
        if max(abs(x) for x in step) < 1e-6:
            break
    return [w0, w1, w2]


def metrics(ps: list[float], ys: list[int]) -> dict | None:
    if not ys:
        return None
    n = len(ys)

    def log_of(p: float) -> float:
        return math.log(min(max(p, 1e-6), 1 - 1e-6))

    return {
        "logloss": -sum(y * log_of(p) + (1 - y) * log_of(1 - p) for p, y in zip(ps, ys)) / n,
        "brier": sum((p - y) ** 2 for p, y in zip(ps, ys)) / n,
        # accuracy of "you'll pass" when p >= 0.5
        "accuracy": sum(1 for p, y in zip(ps, ys) if (p >= 0.5) == bool(y)) / n,
        "mean_pred": sum(ps) / n,
        "actual": sum(ys) / n,
        "n": n,
    }


def train(rows: list[list], w: list[float] | None = None) -> dict | None:
    """The weights from the logged predictions, None with too few. w: the last ones, from which the same are found
    sooner. How well it does is seen in the answers after it (dashboard/predictor_part.py)."""
    logged = [p for p in map(Prediction.read, rows) if p is not None]
    data = [p for p in logged if p.r_unflipped is not None]
    if len(data) < MIN_ROWS:
        return None
    xs, ys = [features(p.r_unflipped, p.kind) for p in data], [int(p.passed) for p in data]
    found = fit_logistic(xs, ys, w=w) if w and max(map(abs, w)) < STEEPEST else None
    return {
        "w": found if found and max(map(abs, found)) < STEEPEST else fit_logistic(xs, ys),
        "n": len(data),
        "until": max(p.at for p in logged),
    }


class PassPredictor:
    def __init__(self) -> None:
        self.fit: dict | None = None  # what train() gave
        self.training = False
        self.unlearned = 0  # answers logged since the last fit

    def predict(self, r: float | None, kind: str, history=None, base: float = 0.85) -> tuple[float, str]:
        """(the chance you pass, where it comes from). history: (answers, passes) of the card."""
        if r is not None:
            if self.fit is not None:
                return _chance(self.fit["w"], features(r, kind)), "RWKV, calibrated to you"
            return r, "RWKV R (not yet calibrated)"
        if history and history[0] > 0:
            n, passed = history
            return (passed + HIST_SHRINK * base) / (n + HIST_SHRINK), "this card's history"
        return base, "your average"

    def load(self) -> bool:
        """The last fit, and how many answers came after it: short sittings add up over the app's starts."""
        saved = read_json(PREDICTOR_FILE)
        fit = saved.get("fit") if isinstance(saved, dict) and saved.get("features") == FEATURES else None
        if not (isinstance(fit, dict) and len(fit.get("w") or ()) == len(FEATURES)):
            return False
        self.fit = fit
        self.unlearned = logged_after(fit.get("until", 0), LEARN_FROM)
        return True

    def retrain(self, mw, answers: int = LEARN_FROM) -> None:
        """answers: how many were logged since the last call. A few change nothing one could see in a fit over
        thousands, and leaving a review after them would cost as much as after a long one: they wait for more.

        Beside the collection's tasks, not among them: the RWKV queue's refresh, started just after an answer, would
        wait for it. The rows are read there too, after a write under way."""
        self.unlearned += answers
        if self.training or (self.fit is not None and self.unlearned < LEARN_FROM):
            return
        self.training, self.unlearned = True, 0
        last = self.fit["w"] if self.fit else None

        def work():
            fit = train(load_predictions(), last)
            if fit is not None:
                save_json(PREDICTOR_FILE, {"features": FEATURES, "fit": fit})
            return fit

        def done(future) -> None:
            self.training = False
            try:
                self.fit = future.result() or self.fit
            except Exception as e:
                log("pass predictor training failed:", e)

        in_background(mw, work, done, uses_collection=False)
