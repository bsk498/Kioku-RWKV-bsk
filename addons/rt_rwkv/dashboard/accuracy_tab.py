"""The Accuracy tab: how it did in past sessions (replay_part.py), how well the time model does on answers held out
from its training, and what it learnt of this person.
"""

from __future__ import annotations

import math

from .. import config
from ..formats import esc, percent, seconds, signed, when
from ..timemodel import EVAL_VERSION, FEATURES, TimeModel
from . import charts, replay_part
from .parts import beside, button, card, empty, table, tile, tiles, top

FLAGS = {  # factors that are there or not
    "k_lrn": "A learning step, not a new card",
    "k_rev": "A review, not a new card",
    "fail": "Pressing Again",
    "fail_lrn": "Again on a learning step, extra",
    "fail_rev": "Again on a review, extra",
}
AMOUNTS = {  # factors there is more or less of: what more than usual of it does (TimeModel's spread)
    "hist": "Slow on this card before",
    "hist_n": "Seen many times",
    "lapses": "Forgotten often",
    "ivl": "A long interval",
    "pace": "Slow in this sitting",
    "pace_n": "Many cards into the sitting",
    "sitting_min": "Many minutes into the sitting",
}
NOTICEABLE = 0.02  # a factor closer than this to ×1 makes no difference
ANSWERS_TITLE = "One Answer"


def html(dash, training: bool = False) -> str:
    """training: one was started for the tab, which is drawn again after it."""
    trainer = dash.est.trainer
    if not training and trainer.busy:
        trainer.retrain(on_done=lambda _model: dash.rebuild("accuracy"))  # (under way: only told when it is done)
        training = True
    retrain = button("Training…" if training else "Retrain Now", "rt:retrain")
    model = dash.est.model
    if model is None or not model.trained:
        said, out = (
            "The time model hasn't learned yet",
            card("Time Model", empty("It learns from your review history by itself, once there are 500 answers.")),
        )
        sessions = ""
    else:
        said, held_out = _said(model), model.meta.get("holdout", {})
        sessions = tiles(*_tiles(held_out))
        if held_out.get("groups") and held_out.get("eval_version") == EVAL_VERSION:
            out = _answers_card(held_out, model)
        else:
            if not training:  # (not after one that failed: it would start itself again, for ever)
                trainer.retrain(force=True, on_done=lambda new: new and dash.rebuild("accuracy"))
            out = card(ANSWERS_TITLE, empty("The time model is learning again. It takes a few seconds."))
        out = beside(out, _factors_card(model))
    return f'{top(said, retrain)}{sessions}<div id="{replay_part.PART}">{replay_part.html(dash)}</div>{out}'


def _said(model: TimeModel) -> str:
    """How much it has learned from: the newest answers up to a number, which stands still from there on."""
    used, in_log = model.meta.get("n_train", 0), model.meta.get("in_log", 0)
    of = (
        f"your newest {used:,} of {in_log:,} answers" if in_log > used * 1.01 else f"your {max(used, in_log):,} answers"
    )
    return f"Learned from {of}<br>{esc(when(model.meta.get('trained_at', 0), config.get()['clock_24h']))}"


def _tiles(held_out: dict) -> list[str]:
    def before(share: str) -> str:
        return f"{share} without the model"

    bias = 100 * held_out.get("total_bias", 0)
    return [
        tile(
            "Error over 50 Answers",
            percent(held_out.get("chunk_err"), 1),
            before(percent(held_out.get("baseline_chunk_err"), 1)),
        ),
        tile(
            "Overall",
            f"{signed(bias, 1)}%",
            "expects too long" if bias >= 0.05 else "expects too short" if bias <= -0.05 else "spot on",
        ),
    ]


def _answers_card(held_out: dict, model: TimeModel) -> str:
    def points(key: str, name: str) -> list[tuple[float, float, str]]:
        return [
            (p, a, f"{name}, {n:,} answers\nPredicted {seconds(p)}\nTook {seconds(a)}")
            for p, a, n in held_out.get(key, [])
        ]

    ours, old = points("groups", "Time model"), points("baseline_groups", "Without it")
    keys = [("Time model", "real"), ("Without it", "muted"), ("Exactly as predicted", "exact")]
    lo = min(min(p[:2]) for p in ours + old)
    drawn = charts.against(
        [charts.Real("muted", old), charts.Real("real", ours)], charts.SECONDS, "Predicted", 0 if lo < 4 else lo
    )
    note = (
        f"Before it learned from all of them, it was tested on your newest {held_out.get('n', 0):,} answers, the last "
        "15%. It uses 60,000 at most, so that number stops near 9,000. Each dot is a tenth of them. Without the model, "
        "a card is expected to take as long as your last 50 did."
    )
    body = charts.legend(keys) + drawn + _metrics(held_out.get("model", {}), held_out.get("baseline", {}))
    return card(ANSWERS_TITLE, body, note=note)


METRICS = (  # (its name, its key in timeeval's results, its format)
    ("Usual error", "mae_s", "{:.2f}s"),
    ("Error, large ones weigh more", "rmse_s", "{:.2f}s"),
    ("Correlation", "corr", "{:.2f}"),
    ("Log loss", "logloss", "{:.3f}"),
)


def _metrics(model: dict, old: dict) -> str:
    def figure(shown: str, v: float) -> str:
        out = shown.format(v)
        return out.replace("-", "−") if out.strip("-0.s") else out.lstrip("-")

    rows = [
        (name, figure(shown, model[key]), figure(shown, old[key]))
        for name, key, shown in METRICS
        if model.get(key) is not None and old.get(key) is not None
    ]
    return table(("", "Time Model", "Without It"), rows)


def _factors_card(model: TimeModel) -> str:
    """The factors that make a difference, the strongest first, each a bar to the right (slower) or left (faster)."""
    w = dict(zip(FEATURES, model.params["w"]))
    spread = dict(zip(FEATURES, model.meta.get("spread") or [1.0] * len(FEATURES)))
    factors = [(name, w[f]) for f, name in FLAGS.items()]
    factors += [(name, w[f] * spread[f]) for f, name in AMOUNTS.items()]
    factors.append(_hour(w, config.get()["clock_24h"]))
    factors.sort(key=lambda f: -abs(f[1]))
    strong = [(name, math.exp(by)) for name, by in factors if abs(math.exp(by) - 1) >= NOTICEABLE]
    if not strong:
        return card("What Makes You Slower", empty("Nothing stands out."))
    most = max(abs(times - 1) for _, times in strong)
    rows = "".join(
        f'<div class="factor"><span>{esc(name)}</span>'
        f'<i class="{"slow" if times > 1 else "fast"}"><b style="width:{50 * abs(times - 1) / most:.1f}%"></b></i>'
        f"<em>{signed(100 * (times - 1))}%</em></div>"
        for name, times in strong
    )
    note = "How much longer (+) or shorter (−) an answer takes with each, learned from your history."
    if len(strong) < len(factors):
        note += " Each of the others makes less than 2%."
    return card("What Makes You Slower", rows, note=note)


def _hour(w: dict[str, float], h24: bool) -> tuple[str, float]:
    """The time of day is one wave over 24 hours: how far it goes up, and when."""
    sine, cosine = w.get("hour_sin", 0.0), w.get("hour_cos", 0.0)
    hour = round(math.atan2(sine, cosine) / (2 * math.pi) * 24) % 24
    said = f"{hour}:00" if h24 else f"{(hour + 11) % 12 + 1} {'AM' if hour < 12 else 'PM'}"
    return f"Around {said}", math.hypot(sine, cosine)
