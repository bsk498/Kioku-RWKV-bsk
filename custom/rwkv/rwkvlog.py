"""What RWKV expected of each review and whether it was remembered: what RWKV's figures and graphs are made of.

RWKV had worked it out already, before each answer: the fork keeps it beside the review log, so RWKV is never asked to
work here. An answer is noted as it is given (two of Anki's reviewer hooks). A read is a day's answers, or 30 days', by
key and off the main thread, where it can wait for RWKV's own work after an answer; what is known by then is on the
screen meanwhile."""

from __future__ import annotations

import logging
import sys
import time
from collections.abc import Callable
from typing import Any

from ..core import guard
from . import rwkvnow

logger = logging.getLogger(__name__)

DAYS = 30
DAY_MS = 86_400_000

# What the fork expected of an answer (r): as the card was answered, else worked out since from the history up to there
TABLE = "retrievability_cache.search_stats_rwkv_review_retrievability"  # (patch_ipa.py's CHECKS)
EXPECTED = f"""(select w.prediction from {TABLE} w where w.revlog_id = r.id
  and w.source in ('rwkv_review', 'rwkv_calibration_recompute') order by w.source = 'rwkv_review' desc limit 1)"""

# one answer: (when in ms, its card, a review or not, remembered or not, what RWKV expected or None)
Answer = tuple[int, int, bool, bool, float | None]
# one day: (days ago, reviews, remembered, the sum of what was expected)
Day = tuple[int, int, int, float]


class _Kept:
    def __init__(self) -> None:
        self.rows: list[Answer] | None = None  # today's answers; None before the first read
        self.until = 0.0  # when that day ends
        self.days: list[Day] = []  # the days before it
        self.reading = False
        self.asked: list[tuple[Callable[[], None], bool]] = []  # read()'s arguments, during a read
        self.table_at = 0.0  # when the fork's table is tried again (monotonic), after it couldn't be read
        self.shown = (0, 0)  # the card on the screen and its type before the answer


kept = _Kept()
_seen: dict[int, tuple[float, float]] = {}  # card -> (when, what was expected), as it was answered here


# --- the review log ---------------------------------------------------------------------------------


def select(col: Any, sql: str, *args: Any) -> list[Any]:
    """With the fork's predictions, or without: a new build may have no such table, and its file of them may not be open
    yet. Tried again a minute later; said once in the log."""
    error: Any = None
    if time.monotonic() >= kept.table_at:
        try:
            return col.db.all(sql.replace("EXPECTED", EXPECTED), *args)
        except Exception as e:
            error = e
    rows = col.db.all(sql.replace("EXPECTED", "null"), *args)
    if error is not None:  # (the table's doing, as this went)
        if not kept.table_at:
            logger.info("RWKV's stored predictions can't be read: %s", error)
        kept.table_at = time.monotonic() + 60
    return rows


def logged() -> list[tuple[int, bool, float]]:
    """Remaining Time's own list of (second, remembered, expected), for reviews the fork kept nothing for."""
    from . import rwkvprefs

    session = sys.modules.get(f"{getattr(rwkvprefs.remaining_time(), '__name__', '')}.session")
    load = getattr(session, "load_predictions", None)
    try:
        return (
            [(int(r[0]), bool(r[2]), float(r[1])) for r in load() if r[1] is not None and r[3] == "rev"] if load else []
        )
    except Exception:
        logger.exception("Remaining Time's predictions")
        return []


def read_today(col: Any, start: int) -> list[Answer]:
    rows = select(
        col,
        "select r.id, r.cid, r.type = 1, r.ease > 1, EXPECTED from revlog r "
        "where r.id > ? and r.ease between 1 and 4 order by r.id",
        start,
    )
    kept_there: dict[tuple[int, bool], float] | None = None  # by Remaining Time
    out: list[Answer] = []
    for at, card, review, ok, p in rows:
        if p is None and review:
            when, here = _seen.get(card, (0.0, 0.0))
            if abs(when - at) < 10_000:
                p = here
            else:
                if kept_there is None:
                    kept_there = {(second, good): v for second, good, v in logged()}
                spots = ((at // 1000 + i, bool(ok)) for i in range(3))
                p = next((kept_there[k] for k in spots if k in kept_there), None)
        out.append((int(at), int(card), bool(review), bool(ok), None if p is None else float(p)))
    return out


def read_days(col: Any, start: int) -> list[Day]:
    """The 29 days before today, the oldest first."""
    since = start - (DAYS - 1) * DAY_MS
    rows = select(
        col,
        # (materialized: a prediction is looked up once a review, not at each mention)
        "with seen as materialized (select r.id as id, r.ease > 1 as ok, EXPECTED as p from revlog r "
        "where r.id > ? and r.id <= ? and r.type = 1 and r.ease between 1 and 4) "
        f"select 1 + (? - id) / {DAY_MS} as day, count(), sum(ok), sum(p) from seen "
        "where p is not null group by day order by day desc",
        since,
        start,
        start,
    )
    if rows:
        return [(int(day), int(n), int(ok), float(p)) for day, n, ok, p in rows]
    days: dict[int, tuple[int, int, float]] = {}
    for second, ok, p in logged():
        if since < second * 1000 <= start:
            ago = 1 + (start - second * 1000) // DAY_MS
            n, good, total = days.get(ago, (0, 0, 0.0))
            days[ago] = n + 1, good + ok, total + p
    return [(ago, *day) for ago, day in sorted(days.items(), reverse=True)]


@guard.safe(None)
def read(then: Callable[[], None], with_days: bool = False) -> None:
    """Read again, and then(). One read at a time: what is asked for meanwhile follows it."""
    import aqt

    mw = aqt.mw
    col = mw.col
    if col is None:
        return
    if kept.reading:
        kept.asked.append((then, with_days))
        return
    kept.reading = True

    def work() -> tuple[int, list[Answer], list[Day] | None]:
        end = int(col.sched.day_cutoff)
        start = (end - 86400) * 1000
        return end, read_today(col, start), read_days(col, start) if with_days else None

    def done(future: Any) -> None:
        kept.reading = False
        try:
            if mw.col is col:
                kept.until, kept.rows, found = future.result()
                if found is not None:
                    kept.days = found
        except Exception:
            if mw.col is col:  # (else closed under it)
                logger.exception("today's answers")
        asked, kept.asked = kept.asked, []
        for told in (then, *(t for t, _d in asked)):
            try:
                told()
            except RuntimeError:  # (what asked for it is gone)
                pass
        if any(d for _t, d in asked) and not with_days:
            read(asked[-1][0], with_days=True)

    # (beside RWKV's own work after an answer, not in the line behind it)
    mw.taskman.run_in_background(work, done, uses_collection=False)


# --- what is known ----------------------------------------------------------------------------------


def known() -> bool:
    """Today's answers were read once."""
    return kept.rows is not None and time.time() < kept.until


def today() -> list[Answer]:
    return kept.rows if kept.rows is not None and known() else []


def cards() -> list[tuple[bool, float]]:
    """Today's reviews RWKV had expected something of: (remembered, expected)."""
    return [(ok, p) for _at, _card, review, ok, p in today() if review and p is not None]


def days() -> list[Day]:
    """read_days(), with today as it is now."""
    now = cards()
    return [*kept.days, (0, len(now), sum(ok for ok, _p in now), sum(p for _ok, p in now))] if now else list(kept.days)


def expected(rows: list[tuple[bool, float]]) -> float | None:
    return sum(p for _ok, p in rows) / len(rows) if rows else None


def remembered(rows: list[tuple[bool, float]]) -> float | None:
    return sum(ok for ok, _p in rows) / len(rows) if rows else None


# --- as it happens ----------------------------------------------------------------------------------


def forget(*_args: Any) -> None:
    """Another profile. (A read under way finds its collection gone.)"""
    kept.rows, kept.until, kept.days, kept.table_at = None, 0.0, [], 0.0
    _seen.clear()


def _question(card: Any) -> None:
    kept.shown = (card.id, card.type)


@guard.safe(None)
def _answered(reviewer: Any, card: Any, ease: int) -> None:
    """The next look has it at once, before the review log is read again."""
    p = rwkvnow.recall(reviewer, card)
    now = time.time() * 1000
    if p is not None:
        _seen[card.id] = (now, p)
    if kept.rows is not None and known():
        kept.rows.append((int(now), card.id, kept.shown == (card.id, 2), ease > 1, p))


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.profile_will_close.append(forget)
    gui_hooks.reviewer_did_show_question.append(_question)
    gui_hooks.reviewer_did_answer_card.append(_answered)
