"""What the charts draw of the review log: its answers by day, by hour, by length and by deck.

Each function takes the collection and how many days back, and runs on another thread. An answer's time is
Anki's own, which stops at 60 seconds or what the deck's options say.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from ..revlog import KIND_SQL, RATED_SQL, REVIEW_LIKE_SQL, answer_kind, first_answers

KINDS = ("new", "lrn", "rev")
CAP_MS = 60000
DAY = 86400
REVIEW = 1  # KIND_SQL's
FEWEST_IN_HOUR = 20  # answers, and a hundredth of all of them, to say how an hour goes


def _since(col, days: int) -> int:
    """The id of the review log where the last so many days begin (today is one)."""
    return (col.sched.day_cutoff - days * DAY) * 1000


def _answers(col, days: int) -> list:
    """(id, card, KIND_SQL, ease, ms), oldest first."""
    return col.db.all(
        f"select id, cid, {KIND_SQL}, ease, min(time, {CAP_MS}) from revlog "
        f"where id > ? and {RATED_SQL} and time > 0 order by id",
        _since(col, days),
    )


def _share(part: float, whole: int, fewest: int) -> float | None:
    """None from too few answers to say."""
    return part / whole if whole >= fewest else None


@dataclass
class Daily:
    """The answers of each day, the last one today."""

    labels: list[str]
    minutes: dict[str, list[float]]  # by kind
    total_minutes: list[float]
    total_cards: list[int]
    sec_per_card: list[float | None]
    retention: list[float | None]
    review_retention: float | None  # over all of them

    @property
    def study_days(self) -> int:
        return sum(1 for n in self.total_cards if n)


def day_label(cutoff: int, offset: int) -> str:
    """offset 0 is today, -1 yesterday."""
    noon = time.localtime(cutoff + (offset - 1) * DAY + DAY // 2)
    return f"{time.strftime('%b', noon)} {noon.tm_mday}"


def daily(col, days: int = 30) -> Daily:
    firsts = first_answers(col, _since(col, days))
    cutoff = col.sched.day_cutoff
    first_day = cutoff - days * DAY
    minutes = {k: [0.0] * days for k in KINDS}
    cards = {k: [0] * days for k in KINDS}
    passed = [0] * days
    for rid, cid, kind_sql, ease, ms in _answers(col, days):
        i = (rid // 1000 - first_day) // DAY
        if not 0 <= i < days:
            continue
        kind = answer_kind(kind_sql, firsts.get(cid) == rid)
        minutes[kind][i] += ms / 60000.0
        cards[kind][i] += 1
        if kind == "rev":
            passed[i] += ease > 1
    total_cards = [sum(cards[k][i] for k in KINDS) for i in range(days)]
    total_minutes = [sum(minutes[k][i] for k in KINDS) for i in range(days)]
    return Daily(
        labels=[day_label(cutoff, i - days + 1) for i in range(days)],
        minutes=minutes,
        total_minutes=total_minutes,
        total_cards=total_cards,
        sec_per_card=[_share(60 * m, n, 1) for m, n in zip(total_minutes, total_cards)],
        retention=[_share(p, n, 5) for p, n in zip(passed, cards["rev"])],
        review_retention=_share(sum(passed), sum(cards["rev"]), 1),
    )


def today(col) -> tuple[float, int]:
    """Minutes and answers."""
    d = daily(col, 1)
    return d.total_minutes[0], d.total_cards[0]


@dataclass
class ByHour:
    labels: list[str]
    answers: list[int]
    sec_per_card: list[float | None]
    review_sec: list[float | None]
    retention: list[float | None]


def by_hour(col, days: int = 90, h24: bool = False) -> ByHour:
    answers, reviews, passed = [0] * 24, [0] * 24, [0] * 24
    seconds, review_seconds = [0.0] * 24, [0.0] * 24
    for rid, _cid, kind_sql, ease, ms in _answers(col, days):
        h = time.localtime(rid / 1000).tm_hour
        answers[h] += 1
        seconds[h] += ms / 1000.0
        if kind_sql == REVIEW:
            reviews[h] += 1
            passed[h] += ease > 1
            review_seconds[h] += ms / 1000.0
    few = max(FEWEST_IN_HOUR, sum(answers) // 100)  # (an hour with a handful of answers says nothing)
    return ByHour(
        labels=[f"{h}:00" if h24 else f"{(h + 11) % 12 + 1}{'a' if h < 12 else 'p'}" for h in range(24)],
        answers=answers,
        sec_per_card=[_share(s, n, few) for s, n in zip(seconds, answers)],
        review_sec=[_share(s, n, few) for s, n in zip(review_seconds, reviews)],
        retention=[_share(p, n, few) for p, n in zip(passed, reviews)],
    )


SPEED_GROUPS = ("rev_pass", "rev_again", "lrn", "new")


@dataclass
class Group:
    """The answers of one kind."""

    bins: list[int]  # how many of each length
    seconds: list[float]

    @property
    def median(self) -> float | None:
        return sorted(self.seconds)[len(self.seconds) // 2] if self.seconds else None

    @property
    def mean(self) -> float | None:
        return sum(self.seconds) / len(self.seconds) if self.seconds else None


def distribution(col, days: int = 30, bin_s: int = 3) -> tuple[list[str], dict[str, Group]]:
    """The bins' labels (where each begins, in seconds), and the answers in them by SPEED_GROUPS."""
    firsts = first_answers(col, _since(col, days))
    count = 60 // bin_s
    groups = {k: Group([0] * count, []) for k in SPEED_GROUPS}
    for rid, cid, kind_sql, ease, ms in _answers(col, days):
        kind = answer_kind(kind_sql, firsts.get(cid) == rid)
        if kind == "rev":
            kind = "rev_pass" if ease > 1 else "rev_again"
        seconds = ms / 1000.0
        groups[kind].bins[min(int(seconds // bin_s), count - 1)] += 1
        groups[kind].seconds.append(seconds)
    return [f"{i * bin_s}s" for i in range(count)], groups


@dataclass
class DeckTime:
    name: str
    answers: int
    seconds: float
    retention: float | None


def by_deck(col, days: int = 30, top: int = 12) -> list[DeckTime]:
    """The decks the most time went to."""
    rows = col.db.all(
        "select c.did, sum(a.n), sum(a.ms), sum(a.reviews), sum(a.passed) from "
        f"(select cid, count(*) n, sum(min(time, {CAP_MS})) ms, sum({REVIEW_LIKE_SQL}) reviews, "
        f"sum({REVIEW_LIKE_SQL} and ease > 1) passed from revlog "
        f"where id > ? and {RATED_SQL} and time > 0 group by cid) a "
        "join cards c on c.id = a.cid group by c.did order by sum(a.ms) desc limit ?",
        _since(col, days),
        top,
    )
    return [
        DeckTime(_deck_name(col, did), n, ms / 1000.0, _share(passed, reviews, 10))
        for did, n, ms, reviews, passed in rows
    ]


def _deck_name(col, did: int) -> str:
    try:
        return col.decks.name(did)
    except Exception:
        return str(did)
