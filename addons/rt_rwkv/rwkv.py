"""All that the add-on asks of the RWKV fork of Anki: R and P(Again) of the card on screen, the scores of the deck's
queue, the counts its header shows, and when its refresh of them starts and ends.

These are the fork's own private names (aqt.rwkv_scheduler, some attributes of the reviewer), read and never
changed. Any of them may be missing, on another Anki or after an update: then there is no R, and the estimate
goes by your own averages. What costs a call to the collection is asked once and kept, as RWKV's work may be
holding it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import accumulate

from .session import Session
from .tasks import in_background, log

try:
    import aqt.rwkv_scheduler as _rs  # only in the RWKV fork
except Exception:
    _rs = None

RANKED_KEEP = 6000  # lowest-R cards kept from each ranking


@dataclass(frozen=True, eq=False)
class Ranking:
    """The deck's queue, lowest R first, with what each estimate asks of it. Made on the ranking's thread: walking a
    queue of thousands three times a card held up the main one."""

    cards: list[tuple[int, float]]  # (card id, R)
    places: dict[int, int]  # card id -> its place in cards
    sums: list[float]  # of the R of the first 0, 1, 2 … cards
    mixed: list[int]  # the card ids in an order that has nothing to do with R, the same from one ranking to the next


@dataclass(frozen=True, eq=False)
class Coming:
    """The reviews still to come: the first `end` of a ranking, without those answered since."""

    ranking: Ranking
    end: int
    answered: frozenset[int]  # places before the end
    sum_r: float

    def __len__(self) -> int:
        return self.end - len(self.answered)


def ranking_of(items: list, before: Ranking | None) -> Ranking:
    """items: (R, card id), lowest first. before: the deck's last ranking, whose mixed order still holds for the cards
    that are left of it."""
    rs, ids = [r for r, _ in items], [cid for _, cid in items]
    places = dict(zip(ids, range(len(ids))))
    mixed = [cid for cid in before.mixed if cid in places] if before is not None else []
    if len(mixed) < len(ids):
        mixed = sorted(ids, key=lambda cid: (cid * 2654435761) & 0xFFFFFFFF)
    return Ranking(list(zip(ids, rs)), places, list(accumulate(rs, initial=0.0)), mixed)


def coming(ranking: Ranking, count: int, answered) -> Coming:
    """The first `count` of the cards that weren't answered."""
    cards, places = ranking.cards, ranking.places
    end, taken = min(count, len(cards)), []
    for place in sorted(places[cid] for cid in answered if cid in places):
        if place >= end:
            break
        taken.append(place)
        end = min(end + 1, len(cards))
    return Coming(ranking, end, frozenset(taken), ranking.sums[end] - sum(cards[i][1] for i in taken))


def has_rwkv() -> bool:
    return _rs is not None


def _probability(p) -> float | None:
    return float(p) if isinstance(p, (int, float)) and 0.0 <= p <= 1.0 else None


class Rwkv:
    def __init__(self, mw, today: Callable[[], int], landed: Callable[[], None]):
        self.mw = mw
        self._today = today  # the number of the day
        self._landed = landed  # called once a fresh ranking is ready
        self._elsewhere = 0  # changes made outside the reviewer
        self._deck: tuple | None = None  # (collection, deck being studied)
        self._scores: tuple | None = None  # (key, the fork's map, the map it gave)
        self._ranked: tuple | None = None  # (deck, the scores, how many, [(R, card id)] lowest first)
        self._ranking = False
        self._p_again: tuple | None = None  # (key, the fork's prediction, P(Again)) of the card on screen

    def changed_elsewhere(self) -> None:
        """A deck chosen or renamed, cards moved or reset."""
        self._deck = None
        self._elsewhere += 1

    def forget_deck(self) -> None:
        self._deck = None

    def forget_collection(self) -> None:
        self._deck = self._scores = self._ranked = self._p_again = None
        self._elsewhere += 1

    # ---- the card on screen ----------------------------------------------------------
    def r(self, card) -> float | None:
        if _rs is None or card is None:
            return None
        try:
            return _probability(_rs.current_reviewer_retrievability(self.mw.reviewer, card))
        except Exception:
            return None

    def r_before_flip(self, card) -> float | None:
        """The fork only predicts the card on screen when it builds the answer buttons, so fall back to the
        card's score from the last RWKV queue refresh (at most a few answers old)."""
        p = self.r(card)
        if p is not None or _rs is None or card is None:
            return p
        try:
            return _probability((self.queue_scores(self.deck_id()) or {}).get(card.id))
        except Exception:
            return None

    def p_again(self, card) -> float | None:
        """The model's probability that you press Again on the card on screen, from the prediction the fork makes
        at the flip, for this card and this showing of it. Without one the fork's diagnostics say it too, but
        they also look up the card's deck preset for a flag not used here: two calls to the collection."""
        if _rs is None or card is None:
            return None
        reviewer = self.mw.reviewer
        pred = getattr(reviewer, "_rwkv_review_prediction", None)
        showing = getattr(reviewer, "_review_card_generation", None)
        key = (card.id, showing)
        kept = self._p_again
        if kept is not None and kept[0] == key and kept[1] is pred:
            return kept[2]
        try:
            if (
                pred is None
                or getattr(pred, "card_id", None) != card.id
                or getattr(pred, "review_card_generation", None) != showing
            ):
                source = _rs.current_reviewer_diagnostics(reviewer, card, fallback_source="")
            else:
                source = pred
            buttons = getattr(source, "button_probabilities", None)
            p = _probability(buttons[0]) if buttons and len(buttons) == 4 else None
        except Exception:
            return None
        if p is not None:
            self._p_again = (key, pred, p)
        return p

    # ---- the deck's queue ------------------------------------------------------------
    def deck_id(self) -> int:
        """The deck being studied: a call that sends the whole deck over. On the review screen it can't change,
        so it is asked once per visit (forget_deck)."""
        mw = self.mw
        if mw.state != "review":
            return mw.col.decks.get_current_id()
        if self._deck is None or self._deck[0] is not mw.col:
            self._deck = (mw.col, mw.col.decks.get_current_id())
        return self._deck[1]

    def queue_scores(self, did: int) -> dict | None:
        """The fork's R of the deck's queue, by card (None when it has none for today's settings). The fork checks
        that with three calls and a hash of every deck preset, so it is asked once per card, and again when it
        installs new scores, its counts land or something changes elsewhere."""
        reviewer = self.mw.reviewer
        maps = getattr(_rs, "_rwkv_review_queue_score_maps", None)
        installed = maps.get(did) if isinstance(maps, dict) else None
        counts = getattr(reviewer, "_rwkv_remaining_count_override", None)
        key = (
            did,
            getattr(reviewer, "_review_card_generation", None),
            self._elsewhere,
            self._today(),
            None if not isinstance(counts, tuple) or len(counts) < 2 else (counts[0], counts[1] is None),
        )
        kept = self._scores
        if kept is not None and kept[0] == key and kept[1] is installed:
            return kept[2]
        scores = _rs._rwkv_review_queue_score_map_for_deck(reviewer, did)
        self._scores = (key, installed, scores)
        return scores

    def ranked(self, did: int) -> Ranking | None:
        """The deck's queue, lowest R first. Ranking a whole deck takes tens of ms, so it is done
        on another thread whenever there are new scores; until then the deck's last ranking is used."""
        if _rs is None:
            return None
        try:
            scores = self.queue_scores(did)
            if not scores:
                return None
            kept = self._ranked
            same_deck = kept is not None and kept[0] == did
            if not (same_deck and kept[1] is scores and kept[2] == len(scores)):
                self._rank(did, scores)
                kept = self._ranked  # (ranked already, if the work ran at once)
        except Exception as e:  # (scores in another form than a dict, too)
            log("queue scores unavailable:", e)
            return None
        return kept[3] if kept is not None and kept[0] == did else None

    def _rank(self, did: int, scores: dict) -> None:
        if self._ranking:
            return
        self._ranking = True
        col = self.mw.col
        kept = self._ranked
        before = kept[3] if kept is not None and kept[0] == did else None
        items = list(scores.items())  # copied on the main thread, where the fork changes them
        try:
            targets = dict(_rs._rwkv_review_queue_target_map_for_deck(self.mw.reviewer, did) or {})
        except Exception:
            targets = {}

        def work():
            ranked = [
                (p, cid)
                for cid, p in items
                if isinstance(p, (int, float)) and 0.0 <= p <= 1.0 and (cid not in targets or p < targets[cid])
            ]
            ranked.sort()
            return ranking_of(ranked[:RANKED_KEEP], before)

        def done(future) -> None:
            self._ranking = False
            try:
                ranked = future.result()
            except Exception as e:
                log("ranking queue scores failed:", e)
                return
            if self.mw.col is col:  # (not another profile's cards, after a switch meanwhile)
                self._ranked = (did, scores, len(items), ranked)
                self._landed()

        in_background(self.mw, work, done, uses_collection=False)

    # ---- the counts ------------------------------------------------------------------
    def counts(self, s: Session) -> tuple[int, int, int]:
        """(new, learning, review) as the reviewer's header shows them: the fork's own, once they are there."""
        mw = self.mw
        reviewer = mw.reviewer
        if mw.state == "review" and getattr(reviewer, "_v3", None) is not None:
            override = getattr(reviewer, "_rwkv_remaining_count_override", None)
            if override is not None and override[0] == getattr(reviewer, "_review_card_generation", 0):
                queued = override[1]
                if queued is not None:
                    s.last_counts = numbers(queued)
                    return s.last_counts
                if s.last_counts is not None:
                    return s.last_counts  # the header shows "…" while RWKV refreshes
            _, counts = reviewer._v3.counts()
        else:
            counts = mw.col.sched.counts()
        s.last_counts = tuple(int(x) for x in counts)
        return s.last_counts


def numbers(queued) -> tuple[int, int, int]:
    """The counts of an Anki QueuedCards."""
    return int(queued.new_count), int(queued.learning_count), int(queued.review_count)


def on_queue_refresh(started: Callable[[], None], finished: Callable) -> None:
    """Tells when the fork begins to work the queue's counts out again, and when they landed (with the reviewer)."""
    from aqt.reviewer import Reviewer

    begin = getattr(Reviewer, "_start_rwkv_queue_order_async", None)
    if begin is not None and not getattr(begin, "_rt_rwkv", False):

        def begin_and_tell(reviewer, request, *args, **kwargs):
            try:
                if getattr(request, "refresh_remaining_counts", True):
                    started()
            except Exception as e:
                log("the start of a queue refresh:", e)
            return begin(reviewer, request, *args, **kwargs)

        begin_and_tell._rt_rwkv = True
        Reviewer._start_rwkv_queue_order_async = begin_and_tell
    finish = getattr(Reviewer, "_finish_rwkv_remaining_count_refresh", None)
    if finish is not None and not getattr(finish, "_rt_rwkv", False):

        def finish_and_tell(reviewer, *args, **kwargs):
            result = finish(reviewer, *args, **kwargs)
            try:
                finished(reviewer)
            except Exception as e:
                log("the end of a queue refresh:", e)
            return result

        finish_and_tell._rt_rwkv = True
        Reviewer._finish_rwkv_remaining_count_refresh = finish_and_tell
