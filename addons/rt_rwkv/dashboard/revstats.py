"""What the charts draw of the review log: its answers by day, by hour, by length and by deck.

Each function takes the collection and how many days back, and runs on another thread. An answer's time is
Anki's own, which stops at 60 seconds or what the deck's options say.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..revlog import KIND_SQL, RATED_SQL, REVIEW_LIKE_SQL, answer_kind, first_answers

KINDS = ("new", "lrn", "rev")
CAP_MS = 60000
DAY = 86400
REVIEW = 1  # KIND_SQL's
FEWEST_IN_HOUR = 20  # answers, and a hundredth of all of them, to say how an hour goes
FEWEST_OF_CARD = 3  # answers, for a card to be among those that took the most time: one left open counts 60 s
ENOUGH_REVIEWS = 50  # of a deck, to say its retention
NO_SUBDECK = "Not in a Subdeck"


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
class CardTime:
    id: int
    answers: int
    seconds: float
    again: int  # answers


@dataclass
class DeckTime:
    """A deck together with its subdecks."""

    path: str  # its full name
    name: str  # the last part of it
    answers: int = 0
    seconds: float = 0.0
    reviews: int = 0
    passed: int = 0
    inside: list[DeckTime] = field(default_factory=list)

    @property
    def retention(self) -> float | None:
        return _share(self.passed, self.reviews, ENOUGH_REVIEWS)

    def add(self, answers: int, seconds: float, reviews: int, passed: int) -> None:
        self.answers += answers
        self.seconds += seconds
        self.reviews += reviews
        self.passed += passed


@dataclass
class Spent:
    """Where the time went."""

    seconds: float  # all of it, that of cards deleted since too
    cards: list[CardTime]  # those that took the most, the first of them the most
    decks: list[DeckTime]  # the top decks, the first the one that took the most


def spent(col, days: int = 30, cards: int = 50) -> Spent:
    """By card and by deck, from one pass over the review log. A card in a filtered deck is counted in its own deck."""
    rows = col.db.all(
        "with a as (select cid, count() n, "
        f"sum(min(time, {CAP_MS})) ms, sum(ease = 1) again, sum({REVIEW_LIKE_SQL}) reviews, "
        f"sum({REVIEW_LIKE_SQL} and ease > 1) passed from revlog "
        f"where id > ? and {RATED_SQL} and time > 0 group by cid), "
        "b as (select a.*, case when c.odid then c.odid else c.did end deck from a left join cards c on c.id = a.cid) "
        "select 0, deck, sum(n), sum(ms), sum(again), sum(reviews), sum(passed) from b group by deck "
        "union all select * from (select 1, cid, n, ms, again, reviews, passed from b "
        "where deck is not null and n >= ? order by ms desc, cid limit ?)",
        _since(col, days),
        FEWEST_OF_CARD,
        cards,
    )
    names = {int(d.id): d.name for d in col.decks.all_names_and_ids()}
    by_name: dict[str, list] = {}
    for _, did, n, ms, _, reviews, passed in (r for r in rows if r[0] == 0 and r[1] is not None):
        by_name[names.get(did, str(did))] = [n, ms / 1000.0, reviews, passed]
    return Spent(
        seconds=sum(r[3] for r in rows if r[0] == 0) / 1000.0,
        cards=[CardTime(cid, n, ms / 1000.0, again) for kind, cid, n, ms, again, _, _ in rows if kind],
        decks=topics(by_name),
    )


def topics(by_name: dict[str, list]) -> list[DeckTime]:
    """The top decks with their subdecks in them and added up. by_name: what DeckTime.add takes, by a deck's full name,
    of the cards in that deck itself. Of a deck with subdecks those have a row of their own among them (its path ends
    in "::"), so that the rows add up."""
    top = DeckTime("", "")
    at = {"": top}
    for path in sorted(by_name):
        parts, above = path.split("::"), top
        for i, name in enumerate(parts):
            here = "::".join(parts[: i + 1])
            if here not in at:
                at[here] = DeckTime(here, name)
                above.inside.append(at[here])
            above = at[here]
            above.add(*by_name[path])
    for path, figures in by_name.items():
        if at[path].inside:
            at[path].inside.append(DeckTime(f"{path}::", NO_SUBDECK, *figures))
    for deck in at.values():
        deck.inside.sort(key=lambda d: (-d.seconds, d.name))
    return top.inside
