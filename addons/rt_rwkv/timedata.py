"""The review log replayed answer by answer, each as the time model (timemodel.py) would have seen it: the card's
history, your pace and the sitting as they stood just before.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import NamedTuple

from .revlog import answer_kind
from .timemodel import PACE_WINDOW, SITTING_BREAK, feature_vector, hour_of, log_seconds


class Example(NamedTuple):
    x: list[float]
    y: float  # log seconds
    kind: str
    fail: bool
    id_ms: int


@dataclass  # (slots=True needs Python 3.10)
class CardState:
    """A card's history while the review log is replayed."""

    n: int = 0
    sum_y: float = 0.0
    lapses: int = 0
    last_ivl: int = 0

    def answered(self, y: float, lapsed: bool, ivl: int) -> None:
        self.n += 1
        self.sum_y += y
        self.lapses += lapsed
        if ivl and ivl > 0:
            self.last_ivl = ivl


def build_examples(rows, first_ids: dict, mu: float | None = None) -> tuple[list[Example], float]:
    """rows: (id_ms, cid, ease, ivl, time_ms, type) of the review log in id order, first_ids: {cid: its first
    answer's id}. Returns (examples, the mean log-time): each as it stood just before its answer."""
    usable = [r for r in rows if r[5] in (0, 1, 2) and r[4] and r[4] > 0]
    if mu is None:
        ys = [log_seconds(r[4]) for r in usable]
        mu = sum(ys) / len(ys) if ys else math.log(8.0)
    cards: dict[int, CardState] = {}
    pace: list[float] = []  # of this sitting
    sitting_start = last_at = None
    out = []
    for rid, cid, ease, ivl, ms, kind_sql in usable:
        at = rid / 1000.0
        if last_at is None or at - last_at > SITTING_BREAK:
            sitting_start = at
            pace = []
        card = cards.get(cid)
        if card is None:
            card = cards[cid] = CardState()
        kind = answer_kind(kind_sql, first_ids.get(cid) == rid)
        fail = ease == 1
        x = feature_vector(
            kind,
            fail,
            card.n,
            card.sum_y,
            card.lapses,
            card.last_ivl,
            pace[-PACE_WINDOW:],
            (at - sitting_start) / 60.0,
            hour_of(at),
            mu,
        )
        y = log_seconds(ms)
        out.append(Example(x, y, kind, fail, rid))
        card.answered(y, kind_sql == 1 and fail, ivl)
        pace.append(y)
        last_at = at
    return out, mu
