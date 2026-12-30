"""How the add-on reads the review log: what counts as a review, and the queries several parts share.

They take the collection itself (never mw.col): a read on another thread could otherwise find the next
profile's, or none.
"""

from __future__ import annotations

# The RWKV fork logs reviews done before their nominal due date (most RWKV-Instant
# reviews) as type 3 "Filtered". Anki's own retention graph counts any rated
# answer with a last interval of a day or more as a review; do the same.
REVIEW_LIKE_SQL = "(type = 1 or (type = 3 and (lastIvl >= 1 or lastIvl <= -86400)))"
# every rated answer as 0 learning, 1 review, 2 relearning
KIND_SQL = f"(case when {REVIEW_LIKE_SQL} then 1 when type = 2 then 2 else 0 end)"
RATED_SQL = "(type in (0, 1, 2, 3) and ease > 0)"


def first_answers(col, since: int, op: str = ">") -> dict[int, int]:
    """{card id: its first answer's id} of the cards with an answer after (or, op ">=", from) that id."""
    return dict(
        col.db.all(
            "select cid, min(id) from revlog where cid in "
            f"(select distinct cid from revlog where id {op} ?) group by cid",
            since,
        )
    )


def newest_answers(col, count: int) -> tuple[list, dict[int, int]]:
    """The newest rated answers, oldest first, as (id, card, ease, interval, ms, kind), and each of their
    cards' first answer."""
    rows = col.db.all(
        f"select id, cid, ease, ivl, time, {KIND_SQL} from revlog where {RATED_SQL} order by id desc limit ?",
        count,
    )
    rows.reverse()
    return rows, first_answers(col, rows[0][0], ">=") if rows else {}


def count_answers(col) -> int:
    """All the rated answers there are."""
    return col.db.scalar(f"select count() from revlog where {RATED_SQL}") or 0


def answer_kind(kind_sql: int, first: bool) -> str:
    """ "new", "lrn" or "rev" of an answer: KIND_SQL's number, and whether it is its card's first."""
    if kind_sql == 1:
        return "rev"
    return "new" if first and kind_sql == 0 else "lrn"
