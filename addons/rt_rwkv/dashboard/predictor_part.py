"""How well the answers are predicted (predictor.py), in the Predictions tab: each prediction as it was made before
the answer, against the answer."""

from __future__ import annotations

from ..formats import NONE, percent, signed
from ..predictions import Prediction
from ..predictor import LEARN_FROM, MIN_ROWS, metrics
from . import charts
from .calibration import CHANCE, Bins, chart
from .parts import NOT_SAVING, card, empty, figures, table

TITLE = "Adjusted to You"
WHAT = "The Predicted field shows R corrected by how your own answers went"


def card_of(counted: list[Prediction], saving: bool, seen: int, fitted: bool) -> str:
    """seen: the answers it can learn from, also those before a reset. fitted: it has, before it shows R as it is."""
    made = [p for p in counted if p.predicted is not None and p.r_unflipped is not None]
    if not fitted:
        so_far = f"It starts after {MIN_ROWS} answers, {seen} so far."
        return card(TITLE, empty(f"{WHAT}. {so_far}{'' if saving else ' ' + NOT_SAVING}"))
    if not made:
        return card(TITLE, empty(f"{WHAT}. How well that does shows here after your next answers."))
    adjusted = Bins((p.predicted, p.passed) for p in made)
    of = figures(
        ("Predicted", percent(adjusted.mean), "exact"),
        ("Passed", percent(adjusted.pass_rate), "real"),
        ("Difference", f"{signed(adjusted.gap)} pts", ""),
    )
    keys = [("All answers", "real"), ("Exactly as predicted", "exact")]
    note = (
        f"{WHAT}, relearned every {LEARN_FROM} answers. Each prediction here was made before its answer, "
        f"{len(made):,} in all. {CHANCE + ' ' if adjusted.banded else ''}Right: a pass where it said 50% or more, or "
        "an Again where it said less. Of log loss and Brier score, lower is better."
    )
    drawn = chart(adjusted, "Predicted", name="", outcome="Passed")
    return card(TITLE, of + charts.legend(keys) + drawn + _compared(made), note=note)


def _compared(made: list[Prediction]) -> str:
    flipped = [p for p in made if p.p_again is not None]
    rows = (
        ("Adjusted to you", metrics([p.predicted for p in made], [p.passed for p in made])),
        ("RWKV's R as it is", metrics([p.r_unflipped for p in made], [p.passed for p in made])),
        ("RWKV after the flip", metrics([1 - p.p_again for p in flipped], [p.passed for p in flipped])),
    )
    return table(("Prediction", "Right", "Log Loss", "Brier"), [(name, *_figures(m)) for name, m in rows])


def _figures(m: dict | None) -> tuple[str, str, str]:
    if not m:
        return NONE, NONE, NONE
    return percent(m["accuracy"]), f"{m['logloss']:.3f}", f"{m['brier']:.3f}"
