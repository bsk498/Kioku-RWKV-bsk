"""How long is left: the queue's counts, RWKV's R of each review card to come, your averages of relearning, and the
time model's seconds, put together for the bar, the overview and the dashboard.

Without a trained model it goes by your averages alone; without RWKV, by your own pass rate.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable

from .averages import Averages, blended_seconds, remaining_seconds
from .histories import Histories
from .kit import kit
from .pace import Pace
from .predictor import PassPredictor
from .rwkv import Rwkv, coming, numbers
from .session import Session, Shown, kind_of, pass_rate
from .tasks import call_all, log
from .timemodel import CAP_SECONDS, TimeModel
from .today import Day, Reads, Today
from .training import SessionReplay, Trainer

SNAPSHOT_AGE = 0.25  # seconds an estimate serves again, if nothing happened


class Estimator:
    def __init__(self, mw, tracker):
        self.mw = mw
        self.tracker = tracker
        self.on_landed: list[Callable] = []  # called when a background read changed the estimate
        self._kept: tuple | None = None  # (key, when, the last snapshot)
        self._reviews: tuple | None = None  # (key, the ranking, what _reviews_left made of it)
        self.day = Day(mw)
        self.rwkv = Rwkv(mw, lambda: self.day()[0], self._landed)
        self.averages = Averages(mw, self.day, self._landed)
        self.histories = Histories(mw, self._landed)
        self.trainer = Trainer(mw, self.histories, self._changed)
        self.today = Today(mw, self.day, self.rwkv.deck_id, self._landed)
        self.replay = SessionReplay(mw)
        self.predictor = PassPredictor()
        self.pace = Pace()

    @property
    def model(self) -> TimeModel | None:
        """The time model, once there is a trained one."""
        model = self.trainer.model
        return model if model is not None and model.trained else None

    def _changed(self) -> None:
        self._kept = None

    def _landed(self) -> None:
        self._changed()
        call_all(self.on_landed)

    # ---- what changed ----------------------------------------------------------------
    def answered(self, cid: int) -> None:
        self.histories.answered(cid)
        self._changed()

    def changed_elsewhere(self, day: bool = True) -> None:
        """Cards, decks or settings changed outside the reviewer (cards moved or reset, a
        review deleted, a new day start hour): read today's answers again in full."""
        self.rwkv.changed_elsewhere()
        self.today.changed_elsewhere()
        if day:
            self.day.forget()
        self._changed()

    def forget_collection(self) -> None:
        """The profile is closing: nothing read from this collection is reused for the next."""
        self.day.forget()
        for part in (self.rwkv, self.averages, self.histories, self.today):
            part.forget_collection()
        self._reviews = None
        self._changed()

    # ---- the time left ---------------------------------------------------------------
    def _reviews_left(self, s: Session, count: int, deck_id: int | None = None) -> tuple[list, float | None, str]:
        """((card id, R) of the review cards still to come, their mean R, where it comes from)."""
        if count <= 0:
            return [], None, "none"
        try:
            did = deck_id or self.rwkv.deck_id()
        except Exception as e:
            log("the deck is not known:", e)
            did = None
        ranked = self.rwkv.ranked(did) if did is not None else None
        if ranked and ranked.cards:
            # once an answer: a card's three or four estimates (its question, RWKV's counts, the flip) differ
            # only in the time
            key = (did, count, s.stamp)
            if self._reviews is None or self._reviews[0] != key or self._reviews[1] is not ranked:
                self._reviews = (key, ranked, self._next_reviews(s, count, ranked))
            if self._reviews[2][0]:
                return self._reviews[2]
        reviews = s.of_kind("rev")
        seen = [a.p for a in reviews if a.p is not None][-30:]
        if seen:
            return [], sum(seen) / len(seen), "session"
        if len(reviews) >= 10:
            return [], pass_rate(reviews), "pass rate"
        return [], None, "prior"

    @staticmethod
    def _next_reviews(s: Session, count: int, ranked: list) -> tuple[list, float | None, str]:
        next_ones = coming(ranked, count, {a.cid for a in s.answers})
        return next_ones, next_ones.sum_r / len(next_ones) if next_ones else None, "queue"

    def _by_model(self, s: Session, counts, priors: dict, pairs: list, mean_r, now: float, wait: bool) -> float:
        model = self.model
        shared = self.pace.terms(s, now)
        new, learning, reviews = counts
        s_new = model.expected_seconds("new", **shared)
        s_lrn = model.expected_seconds("lrn", hist_n=1, hist_sum=model.mu, **shared)
        lapse = priors["a_lapse"] * s_lrn  # the relearning after an Again
        total = new * (s_new + max(0.0, priors["a_new"] - 1.0) * s_lrn)
        total += learning * priors["a_lrn"] * s_lrn
        if pairs:
            scored, more, more_r = self.histories.terms(pairs, model, wait)
            factor = math.exp(model.common_log(**shared))
            seconds = all_pass = all_again = 0.0
            for r, good, bad in scored:
                good, bad = min(good * factor, CAP_SECONDS), min(bad * factor, CAP_SECONDS)
                seconds += r * good + (1 - r) * (bad + lapse)
                all_pass += good
                all_again += bad
            n = len(scored)
            # the rest: these cards' mean times, with their own R
            seconds += more_r * all_pass / n + (more - more_r) * (all_again / n + lapse)
            # cards past the ranking's end, or without an R: the average
            total += seconds + max(0, reviews - n - more) * seconds / (n + more)
        elif reviews:
            r = mean_r if mean_r is not None else model.pass_rate("rev", priors["pass"])
            each = model.expected_seconds("rev", p=r, hist_n=3, hist_sum=3 * model.mu, **shared)
            total += reviews * (each + (1 - r) * lapse)
        return total * self.pace.factor(s)

    def remaining_for(self, s: Session, counts, deck_id=None, now=None, wait=True):
        """(seconds, the reviews' mean R, where that comes from, method). wait=False: the cards' histories not
        read yet are read in the background, and on_landed called when they are there."""
        now = now or time.time()
        priors = self.averages.get()
        pairs, mean_r, source = self._reviews_left(s, counts[2], deck_id)
        if self.model is not None:
            try:
                return self._by_model(s, counts, priors, pairs, mean_r, now, wait), mean_r, source, "model"
            except Exception as e:
                log("time model failed, using fallback:", e)
        return remaining_seconds(counts, blended_seconds(s, priors), priors, mean_r), mean_r, source, "averages"

    def deck_estimate(self, deck_id: int | None = None, counts: tuple | None = None) -> dict | None:
        """Estimate for the deck on the overview screen (no session needed). What it lacks of RWKV's ranking and of the
        cards' histories is read in the background, and on_landed called. counts: those it was last made with."""
        try:
            queued = None if counts else kit("known", "queued")  # (read already for this page, on another thread)
            counts = counts or (numbers(queued) if queued else tuple(int(x) for x in self.mw.col.sched.counts()))
        except Exception:
            return None
        s = Session(answers=self.tracker.ensure().answers)
        remaining, mean_r, _source, method = self.remaining_for(s, counts, deck_id, wait=False)
        return {"counts": counts, "remaining": remaining, "avgp": mean_r, "method": method}

    # ---- the card on screen ----------------------------------------------------------
    def card_seconds(self, s: Session, card, now: float, r: float | None) -> float:
        """Expected seconds for the card on screen."""
        kind = kind_of(card)
        if self.model is not None:
            try:
                h = self.histories.of(card.id)
                base = self.model.expected_seconds(
                    kind,
                    p=r,
                    hist_n=h.timed,
                    hist_sum=h.sum_log,
                    lapses=h.lapses,
                    last_ivl=h.last_ivl,
                    **self.pace.terms(s, now),
                )
                s.preds.setdefault(card.id, base)
                return base * self.pace.factor(s)
            except Exception as e:
                log("the card's time failed:", e)
        return blended_seconds(s, self.averages.get())[kind]

    def predict_pass(self, card, kind: str, r: float | None) -> tuple[float, str]:
        """(chance you pass this card, where the number comes from)."""
        priors = self.averages.get()
        history = None
        if r is None and card is not None:
            try:
                history = self.histories.passes(card.id)
            except Exception as e:
                log("the card's history failed:", e)
        return self.predictor.predict(r, kind, history, priors["pass" if kind == "rev" else "pass_" + kind])

    # ---- what the bar and the dashboard show -----------------------------------------
    def snapshot(self, max_age: float = SNAPSHOT_AGE, today: bool = True) -> dict:
        """The names are the page's (web/bar.js). today=False leaves out what is read of today's reviews
        (today.py), when nothing shows it."""
        s = self.tracker.ensure()
        mw = self.mw
        reviewer = mw.reviewer
        counts_shown = getattr(reviewer, "_rwkv_remaining_count_override", None)
        key = (
            s.done,
            s.start,
            len(s.stages),
            mw.state,
            getattr(reviewer, "_review_card_generation", None),
            getattr(reviewer, "state", None),  # (R and P(Again) are there from the flip on)
            None if counts_shown is None else (counts_shown[0], counts_shown[1] is None),
            bool(today),
        )
        now = time.time()
        if self._kept and self._kept[0] == key and now - self._kept[1] < max_age:
            return self._kept[2]
        reviewing = mw.state == "review"
        counts = self.rwkv.counts(s)
        remaining, mean_r, source, method = self.remaining_for(s, counts, now=now, wait=not reviewing)
        reads = self.today.get(s) if today else Reads()
        pace, active, retention = s.figures()
        out = {
            "now": now,
            "start": s.start,
            "elapsed": s.elapsed(now),
            "remaining": remaining,
            "done": s.done,
            "counts": list(counts),
            "pace": pace,
            "active": active,
            "retention": retention,
            "today_seconds": reads.seconds,
            "today_cards": reads.cards,
            "retention_today": reads.retention,
            "streak": reads.streak,
            "segments": reads.segments,  # None until the first read: the bar keeps what it shows
            "load_ms": self._last_load(s),
            "refresh_ms": s.refreshes[-1] if s.refreshes else None,
            "paint_token": self.tracker.loads.paint_token(),
            "avgp": mean_r if source in ("queue", "session") else None,
            "psource": source,
            "method": method,
            **self._card(s, reviewer.card if reviewing else None, now),
        }
        if reviewing:
            self.tracker.record_estimate(remaining)
        self._kept = (key, now, out)
        return out

    def _card(self, s: Session, card, now: float) -> dict:
        """The card on screen."""
        shown = (s.shown.get(card.id) if card else None) or Shown("", None, None)
        r = self.rwkv.r(card)
        return {
            "card_seconds": self.card_seconds(s, card, now, r) if card else None,
            "card_shown_at": shown.at,
            "rwkvp": r if r is not None else shown.p,
            "pagain": self.rwkv.p_again(card),
            "pred": shown.p_pred,
            "pred_source": shown.source or None,
        }

    @staticmethod
    def _last_load(s: Session) -> float | None:
        if s.stages:
            return s.stages[-1].get("paint") or s.stages[-1].get("show")
        return s.loads[-1] if s.loads else None
