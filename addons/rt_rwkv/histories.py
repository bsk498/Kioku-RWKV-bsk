"""What the review log knows of single cards: how long their answers took and how often you passed them.

The time model needs it for the reviews to come (up to 400 are scored one by one) and for the card on screen.
A card's history is read once and kept until the card is answered. Those of the cards coming up are read ahead,
among the collection's own tasks: on the main thread the next card would wait for the read, at times until RWKV is
done with the collection.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from itertools import islice
from typing import NamedTuple

from .revlog import KIND_SQL, RATED_SQL
from .rwkv import Coming
from .tasks import in_background, log
from .timemodel import TimeModel, log_seconds

MAX_SCORED_CARDS = 400
AHEAD = 50  # cards whose histories are read before they are needed
CHUNK = 400  # cards per query


class History(NamedTuple):
    timed: int  # answers with a time
    sum_log: float  # of their log-seconds
    lapses: int
    last_ivl: int  # days


class Terms(NamedTuple):
    """Of the reviews to come, what the time of day and the pace don't change."""

    scored: list[tuple[float, float, float]]  # (R, seconds if you pass, if Again) of each card scored one by one
    more: int  # how many more there are
    more_r: float  # the sum of their R


def sample_cards(coming: Coming) -> tuple[list, list]:
    """(the cards scored one by one, those that come into it next), as (card id, R). More than MAX_SCORED_CARDS: a
    sample over the whole range of R (the lowest alone are slower and failed more often than the rest), by a hash of
    the id, so the same cards stay in it from one answer to the next and their histories are read once."""
    ranking, end, answered = coming.ranking, coming.end, coming.answered
    if len(coming) <= MAX_SCORED_CARDS:
        return [ranking.cards[i] for i in range(end) if i not in answered], []
    places = (ranking.places[cid] for cid in ranking.mixed)
    left = (ranking.cards[i] for i in places if i < end and i not in answered)
    return list(islice(left, MAX_SCORED_CARDS)), list(islice(left, AHEAD))


def read_histories(col, cids: list[int]) -> tuple[dict[int, History], dict[int, tuple[int, int]]]:
    """({cid: History}, {cid: (rated answers, passes)}) from the review log."""
    histories, passes = {}, {}
    for i in range(0, len(cids), CHUNK):
        chunk = cids[i : i + CHUNK]
        sums = {c: [0, 0.0, 0, 0] for c in chunk}
        rated = {c: [0, 0] for c in chunk}
        rows = col.db.all(
            f"select cid, ease, time, {KIND_SQL}, ivl from revlog where {RATED_SQL} "
            f"and cid in ({','.join(str(int(c)) for c in chunk)}) order by id"
        )
        for cid, ease, ms, kind_sql, ivl in rows:
            rated[cid][0] += 1
            rated[cid][1] += ease > 1
            card = sums[cid]
            if ms and ms > 0:
                card[0] += 1
                card[1] += log_seconds(ms)
            if kind_sql == 1 and ease == 1:
                card[2] += 1
            if ivl and ivl > 0:
                card[3] = ivl
        histories.update((c, History(*s)) for c, s in sums.items())
        passes.update((c, tuple(r)) for c, r in rated.items())
    return histories, passes


class Histories:
    def __init__(self, mw, landed: Callable[[], None]):
        self.mw = mw
        self._landed = landed  # called once histories that were missing are there
        self.read = read_histories
        self._kept: dict[int, History] = {}
        self._passes: dict[int, tuple[int, int]] = {}
        self._logs: dict[int, tuple[float, float]] = {}  # card id -> the model's TimeModel.card_logs
        self._terms: tuple | None = None  # (pairs, the logs, the model, Terms)
        self._answers: list[int] = []  # every card answered, in turn (see mark)
        self._reading_ahead = False

    def of(self, cid: int) -> History:
        """Read now, on this thread, if it isn't there."""
        self._have([cid])
        return self._kept[cid]

    def passes(self, cid: int) -> tuple[int, int]:
        """(rated answers, passes)"""
        self._have([cid])
        return self._passes[cid]

    def _have(self, cids: list[int]) -> None:
        missing = [c for c in cids if c not in self._kept]
        if missing:
            histories, passes = self.read(self.mw.col, missing)
            self._kept.update(histories)
            self._passes.update(passes)

    def answered(self, cid: int) -> None:
        """The card's history has changed."""
        self._answers.append(cid)
        for kept in (self._kept, self._passes, self._logs):
            kept.pop(cid, None)

    def forget_collection(self) -> None:
        self._terms = None
        for kept in (self._kept, self._passes, self._logs, self._answers):
            kept.clear()

    # ---- for the estimate ------------------------------------------------------------
    def terms(self, coming: Coming, model: TimeModel, wait: bool) -> Terms:
        """coming: the reviews to come. wait=False: cards whose history isn't there yet count as
        average ones for now, and are read in the background."""
        kept = self._terms
        if kept is not None and kept[0] is coming and kept[1] is self._logs and kept[2] is model:
            return kept[3]
        sample, after = sample_cards(coming)
        cids = [c for c, _ in sample]
        if wait:
            missing = [c for c in cids if c not in self._logs]
            self._have(missing)
            for c in missing:
                self._logs[c] = model.card_logs("rev", *self._kept[c])
        else:
            first = (coming.ranking.cards[i][0] for i in range(coming.end) if i not in coming.answered)
            self._read_ahead(cids, [c for c, _ in after] + list(islice(first, AHEAD)), model)
        average = model.card_logs("rev", 3, 3 * model.mu)
        scored = []
        for c, r in sample:
            good, bad = self._logs.get(c, average)
            scored.append((r, math.exp(good), math.exp(bad)))
        out = Terms(scored, len(coming) - len(sample), coming.sum_r - sum(r for _, r in sample))
        self._terms = (coming, self._logs, model, out)
        return out

    def _read_ahead(self, cids: list[int], soon: list[int], model: TimeModel) -> None:
        """The histories of these cards, and of the ones needed soon."""
        lacking = [c for c in cids if c not in self._logs]
        soon = [c for c in dict.fromkeys(soon) if c not in self._logs]
        if self._reading_ahead or not (lacking or len(soon) >= AHEAD // 2):
            return
        self._reading_ahead = True
        col, had, mark = self.mw.col, self._logs, self.mark()
        cids = list(dict.fromkeys(lacking + soon))

        def work():
            histories, passes = self.read(col, cids)
            return histories, passes, card_logs(model, histories)

        def done(future) -> None:
            self._reading_ahead = False
            try:
                histories, passes, logs = future.result()
            except Exception as e:
                log("reading the cards' histories failed:", e)
                return
            if self.mw.col is not col or self._logs is not had:
                return  # (another profile, or another model, by now)
            self.without_answered(mark, histories, passes, logs)
            self._kept.update(histories)
            self._passes.update(passes)
            self._logs.update(logs)
            if lacking:  # what is shown was worked out without them
                self._terms = None
                self._landed()

        in_background(self.mw, work, done)

    # ---- after a training ------------------------------------------------------------
    def scored_cards(self) -> list[int]:
        return list(self._logs)

    def mark(self) -> int:
        """Taken before a read on another thread, for without_answered after it."""
        return len(self._answers)

    def without_answered(self, mark: int, *parts: dict[int, tuple]) -> None:
        """Cards answered since the mark are left out of what was read: their history has changed."""
        for cid in self._answers[mark:]:
            for part in parts:
                part.pop(cid, None)

    def replace(self, histories: dict, passes: dict, logs: dict) -> None:
        """All of them, with the terms of a newly trained model."""
        self._kept, self._passes, self._logs = histories, passes, logs


def card_logs(model: TimeModel, histories: dict[int, History]) -> dict[int, tuple[float, float]]:
    return {c: model.card_logs("rev", *h) for c, h in histories.items()}
