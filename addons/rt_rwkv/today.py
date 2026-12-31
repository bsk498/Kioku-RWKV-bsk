"""The day, and what the bar shows of it: today's study time, cards and retention, the streak of study days, and the
deck's answers for the progress strip.

They are read on another thread: at the start of reviewing the collection is busy with the scheduler's own work,
and a read on the main thread waited for it (a quarter of a second on a phone). A new read starts when an answer,
the deck, the day or a change elsewhere could have changed them; until it is done the last values are shown.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import NamedTuple

from .kit import kit
from .revlog import RATED_SQL, REVIEW_LIKE_SQL
from .session import Answer, Session
from .tasks import in_background, log

# the bar's fields that need them; the progress strip does too
TODAY_FIELDS = ("goal", "today", "today_cards", "retention_today", "streak")
SEGMENTS_KEEP = 400  # answers the progress strip draws
SEGMENT_SECONDS = 120  # its longest piece
STREAK_DAYS = 800  # as far back as a streak is counted
DAY = 86400


class Day:
    """Today's number and when it ends: asked of the collection once a day, not at every estimate (each ask waits
    for the collection when another thread has it)."""

    def __init__(self, mw):
        self.mw = mw
        self._known: tuple | None = None  # (collection, number, end)

    def __call__(self) -> tuple[int, int]:
        col, known = self.mw.col, self._known
        if known is None or known[0] is not col or time.time() >= known[2]:
            known = self._known = (col, *(kit("known", "day") or (col.sched.today, col.sched.day_cutoff)))
        return known[1], known[2]

    def forget(self) -> None:
        self._known = None


class Reads(NamedTuple):
    segments: list | None = None  # [seconds, kind, button] of the deck's answers, None until the first read
    seconds: float | None = None  # studied today, all decks
    cards: int | None = None
    retention: float | None = None
    streak: int | None = None  # days


class _Strip(NamedTuple):
    """The strip's answers read so far."""

    of: tuple  # collection, decks, since when
    newest: int  # review id
    fingerprint: tuple  # of today's reviews up to that one
    segments: list


class Today:
    def __init__(self, mw, day: Day, deck_id: Callable[[], int], landed: Callable[[], None]):
        self.mw = mw
        self._day = day
        self._deck_id = deck_id
        self._landed = landed  # called once a read gave something new
        self._elsewhere = 0  # changes made outside the reviewer
        self._reads: tuple | None = None  # (key, Reads)
        self._strip: _Strip | None = None
        self._streak: tuple | None = None  # ((today, studied today), days)
        self._reading = False
        self._next: tuple | None = None  # what changed while a read was under way

    def changed_elsewhere(self) -> None:
        self._strip = self._streak = None
        self._elsewhere += 1

    def forget_collection(self) -> None:
        self._strip = self._reads = self._streak = None
        self._elsewhere += 1

    def get(self, s: Session) -> Reads:
        today, cutoff = self._day()
        key = (id(self.mw.col), cutoff, s.done, s.start, s.deck, self._elsewhere)
        if self._reads is None or self._reads[0] != key:
            self.start(key, today, cutoff, s)
        if self._reads is not None:  # (there already, if the read ran at once)
            return self._reads[1]
        return Reads(streak=self._streak[1] if self._streak else None)

    def start(self, key: tuple, today: int, cutoff: int, s: Session) -> None:
        if self._reading:
            self._next = (key, today, cutoff, s)
            return
        self._reading, self._next = True, None
        col, elsewhere = self.mw.col, self._elsewhere
        strip = self._strip if self._strip is not None and self._strip.of[0] == id(col) else None
        streak = self._streak
        answers = [a for a in s.answers if a.deck == s.deck][-300:]
        try:
            did = self._deck_id()
        except Exception:
            did = None

        def work() -> tuple:
            return read_all(col, did, cutoff - DAY, today, strip, streak, answers)

        def done(future) -> None:
            self._reading = False
            waiting, self._next = self._next, None
            if self.mw.col is col:
                self._take(key, elsewhere, future)
            if waiting is not None and waiting[0] != key and self.mw.col is not None:
                self.start(*waiting)

        in_background(self.mw, work, done)

    def _take(self, key: tuple, elsewhere: int, future) -> None:
        try:
            strip, streak, reads = future.result()
        except Exception as e:
            log("reading today's reviews failed:", e)
            return
        if elsewhere == self._elsewhere:  # nothing changed elsewhere meanwhile
            self._strip, self._streak = strip, streak
        before, self._reads = self._reads, (key, reads)
        if before is None or before[1] != reads:
            self._landed()


# ---- the reads -------------------------------------------------------------------


def read_all(
    col, did: int | None, since: int, today: int, strip: _Strip | None, streak: tuple | None, answers: list[Answer]
) -> tuple[_Strip | None, tuple, Reads]:
    """(the strip, the streak, both for the next read; what the bar shows). answers: the session's in this deck, for the
    strip when the deck's can't be read."""
    try:
        did = did or col.decks.get_current_id()
        if col.decks.is_filtered(did):  # (a card that passed has gone back to its own deck)
            strip = None
            segments = [[round(min(a.active, SEGMENT_SECONDS), 1), a.kind, a.ease] for a in answers]
        else:
            dids = tuple(sorted(col.decks.deck_and_child_ids(did)))
            strip = read_strip(col, dids, since * 1000, strip)
            segments = strip.segments
    except Exception as e:
        log("deck progress failed:", e)
        strip = None
        segments = [[round(min(a.active, SEGMENT_SECONDS), 1), a.kind, a.ease] for a in answers]
    try:
        stats = read_stats(col, since)
    except Exception:
        stats = (None, None, None)
    of_day = (today, bool(stats[1]))
    if streak is None or streak[0] != of_day:
        try:
            streak = (of_day, read_streak(col, since))
        except Exception:
            streak = (of_day, None)
    return strip, streak, Reads(segments, *stats, streak[1])


def read_stats(col, since: int) -> tuple[float, int, float | None]:
    """(seconds studied, answers, review retention) since that time."""
    ms, answers, reviews, passed = col.db.first(
        "select coalesce(sum(min(time, 60000)), 0), count(), "
        f"sum(case when {REVIEW_LIKE_SQL} then 1 else 0 end), "
        f"sum(case when {REVIEW_LIKE_SQL} and ease > 1 then 1 else 0 end) "
        f"from revlog where id > ? and {RATED_SQL}",
        since * 1000,
    )
    return (ms or 0) / 1000.0, int(answers or 0), int(passed or 0) / int(reviews) if reviews else None


def read_streak(col, start_today: int) -> int:
    """Consecutive study days ending today (or yesterday if not yet today): days with an answer. What Set Due Date,
    Forget and rescheduling write to the review log is none. Each day is one indexed look-up that stops at the first
    answer found, instead of a read of every review of all that time."""
    oldest = (start_today - STREAK_DAYS * DAY) * 1000

    def studied(day: int) -> bool:
        start = (start_today + day * DAY) * 1000
        end = start + DAY * 1000
        if end <= oldest:
            return False
        return (
            col.db.scalar(
                f"select 1 from revlog where id >= ? and id < ? and id > ? and {RATED_SQL} limit 1", start, end, oldest
            )
            is not None
        )

    day = 0 if studied(0) else -1
    days = 0
    while studied(day):
        days += 1
        day -= 1
    return days


def read_strip(col, dids: tuple, since: int, before: _Strip | None) -> _Strip:
    """The last answers of today in these decks. Only newer ones than those of `before` are read, unless the deck,
    the day or today's earlier reviews changed (an undo, a deleted review: see _fingerprint).

    The deck's answers, not the session's: the strip shows the time spent on this deck today against what is left
    in it, so it is full exactly when the deck's queue is empty."""
    of = (id(col), dids, since)
    newest = col.db.scalar("select coalesce(max(id), 0) from revlog where id > ?", since) or since
    after, segments = since, []
    if before is not None and before.of == of and _fingerprint(col, since, before.newest) == before.fingerprint:
        if newest == before.newest:
            return before
        after, segments = before.newest, before.segments
    segments = (segments + _segments(col, dids, after, newest))[-SEGMENTS_KEEP:]
    return _Strip(of, newest, _fingerprint(col, since, newest), segments)


def _fingerprint(col, since: int, upto: int) -> tuple:
    """Today's reviews up to a review id, summed up: any of them undone, deleted or changed shows as a
    difference. One pass over today's rows of the review log."""
    return tuple(
        col.db.first(
            "select count(), total(cid), total(time), total(ease) from revlog where id > ? and id <= ?", since, upto
        )
    )


def _segments(col, dids: tuple, after: int, upto: int) -> list[list]:
    decks = ",".join(str(int(d)) for d in dids)
    rows = col.db.all(
        "select r.time, r.type, r.ease, "
        "(select min(r2.id) from revlog r2 where r2.cid = r.cid) = r.id "
        "from revlog r join cards c on c.id = r.cid "
        f"where r.id > ? and r.id <= ? and (c.did in ({decks}) or c.odid in ({decks})) "
        "and r.type < 4 and r.ease > 0 order by r.id",
        after,
        upto,
    )
    out = []
    for ms, revlog_type, ease, first in rows:
        kind = "new" if (first and revlog_type == 0) else ("lrn" if revlog_type in (0, 2) else "rev")
        out.append([round(min((ms or 0) / 1000, SEGMENT_SECONDS), 1), kind, ease])
    return out
