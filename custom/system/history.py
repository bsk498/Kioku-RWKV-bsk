"""Review Heatmap's read of the review history, kept and topped up (`history_reads`, on; Phone › General).

Each time the deck list or a deck's page is drawn, the add-on asks the collection for the number of reviews on every day
there has ever been one: a pass over the whole history with a time-zone conversion per review, on the main thread. With
hundreds of thousands of reviews that froze a phone for 1 to 2 s on every visit.

The answer is kept with what the history looked like when it was read: how many reviews it held, the newest one, and
for a deck's page which cards the deck held. The next ask compares those in one small read of the indexes. Unchanged:
the kept answer. Only newer reviews: just those are read, by the same query, and added. Anything else (a review removed
or put into the past, an undo, a card that moved, another time zone): the full read. So the add-on gets the list its
own query gives.

Only reads of exactly the add-on's shape are answered here; nothing of Anki's or RWKV's is. Kept across starts in the
profile's folder, a few kB a screen. With Profiling on, each build of the kit compares one kept answer with a full read;
one that differed would end all of this until the next start.
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import logging
import os
import re
import time
from collections.abc import Callable
from functools import lru_cache
from typing import Any, NamedTuple

from .. import VERSION
from ..config import on

logger = logging.getLogger(__name__)

FILE = "kioku_custom_history.json"
FILE_VERSION = 1
KEEP_S = 0.05  # a read quicker than this isn't worth keeping
MAX_ENTRIES = 8

Rows = list[list[int]]  # [day, number of reviews], by day
Read = Callable[..., Any]  # DBProxy._query as it was: read(db, sql, *args, first_row_only=False)


# --- the add-on's query (its activity.py, _cards_done) --------------------------------------------------------------

SHAPE = re.compile(
    r"^SELECT CAST\(STRFTIME\('%s', id / 1000 - (-?\d+), 'unixepoch', 'localtime', 'start of day'\) "
    r"AS int\) AS day, COUNT\(\) FROM revlog(?: WHERE (.+?))? GROUP BY day ORDER BY day$"
)
PLAIN = re.compile(r"^(?:day >= -?\d+|ease >= 1)$")
ANY_CARD = "cid IN (SELECT id FROM cards)"
IN_DECKS = re.compile(r"^cid IN \(SELECT id FROM cards WHERE did IN \(([-\d, ]*)\)\)$")


class Shape(NamedTuple):
    offset: str  # s from UTC midnight to the start of Anki's day
    conditions: list[str]
    cards: str  # what tells the cards it covers from others: their number and the sum of their ids, as SQL; "": all


@lru_cache(maxsize=64)
def shape_of(sql: str) -> Shape | None:
    """None: not the add-on's query, or one with a condition not known here."""
    match = SHAPE.match(" ".join(sql.split()))
    if match is None:
        return None
    conditions, cards = (match[2].split(" AND ") if match[2] else []), ""
    for condition in conditions:
        decks = IN_DECKS.match(condition)
        if PLAIN.match(condition):
            continue
        if cards or not (decks or condition == ANY_CARD):
            return None
        cards = "(select count() from cards), (select sum(id) from cards)"
        if decks:  # (one walk through the cards)
            cards = f"n, s from (select count() n, sum(id) s from cards where did in ({decks[1]}))"
    return Shape(match[1], conditions, cards)


def newer_sql(shape: Shape, low: int, high: int) -> str:
    """The same query for reviews after low, up to high. Each looks up its own card: "cid IN (every card of the deck)"
    would go through all of those first."""
    wanted = [f"id > {int(low)}", f"id <= {int(high)}"]
    for condition in shape.conditions:
        decks = IN_DECKS.match(condition)
        if decks or condition == ANY_CARD:
            in_decks = f" AND did IN ({decks[1]})" if decks else ""
            condition = f"EXISTS (SELECT 1 FROM cards WHERE cards.id = revlog.cid{in_decks})"
        wanted.append(condition)
    return (
        f"SELECT CAST(STRFTIME('%s', id / 1000 - {shape.offset}, 'unixepoch', 'localtime', 'start of day') "
        f"AS int) AS day, COUNT() FROM revlog WHERE {' AND '.join(wanted)} GROUP BY day ORDER BY day"
    )


# --- what is kept ---------------------------------------------------------------------------------------------------


@dataclasses.dataclass
class Entry:
    """An answer, and the history it was read from."""

    rows: Rows
    n: int  # reviews in the whole history
    hi: int  # the newest one's id
    sig: list[int] | None  # the cards it covers (Shape.cards)
    cost: float = 0.0  # s the full read took


@dataclasses.dataclass
class Counts:
    kept: int = 0
    topped: int = 0
    full: int = 0
    full_s: float = 0.0
    saved_s: float = 0.0
    checks: int = 0
    check_s: float = 0.0


def _copy(rows: Any) -> Rows:
    return [list(row) for row in rows]


def _clean(rows: Any) -> bool:
    return all(len(r) == 2 and type(r[0]) is int and type(r[1]) is int for r in rows)


def _merged(rows: Rows, newer: Any) -> Rows:
    counts = {row[0]: row[1] for row in rows}
    for day, count in newer:
        counts[day] = counts.get(day, 0) + count
    return [[day, counts[day]] for day in sorted(counts)]


class History:
    """The kept answers of the open profile."""

    def __init__(self) -> None:
        self.off = False  # one was wrong, or this failed
        self.path = ""  # the profile's file; "": not read yet
        self.changed = False  # since the file was written
        self.checked = False  # a kept answer has been compared with a full read by this build
        self.entries: dict[str, Entry] = {}  # by time zone and query, the last used last
        self.counts = Counts()
        self._said = (0, 0, 0)

    # ... an answer

    def answer(self, db: Any, sql: str, read: Read) -> Any:
        """The rows of the add-on's read; None: this isn't one, or it isn't for here."""
        shape = None if self.off else shape_of(sql)
        if shape is None or not on("history_reads"):
            return None
        self.load()
        key = f"{time.strftime('%z')}{'/'.join(time.tzname)}|{sql}"
        started = time.perf_counter()
        entry = self.entries.pop(key, None)
        now = self._look(db, read, shape, entry.hi if entry else 1 << 62)
        if entry is None or not self._good(entry, now, db, read, shape):
            return self._read_all(key, db, sql, read, shape, now)
        self.entries[key] = entry
        self.counts.saved_s += max(0.0, entry.cost - (time.perf_counter() - started))
        rows = _copy(entry.rows)
        if not self.checked and on("profiling"):
            return self._check(db, sql, read, rows)
        return rows

    def _look(self, db: Any, read: Read, shape: Shape, above: int) -> tuple[int, int, int, list[int] | None]:
        """Reviews in the history, the newest one's id, how many are newer than `above`, and the cards covered."""
        sql = (
            "select (select count() from revlog), (select max(id) from revlog), "
            "(select count() from revlog where id > ?)" + (f", {shape.cards}" if shape.cards else "")
        )
        started = time.perf_counter()
        n, hi, newer, *cards = read(db, sql, int(above), first_row_only=True)[0]
        self.counts.check_s += time.perf_counter() - started
        self.counts.checks += 1
        return n or 0, hi or 0, newer or 0, (cards if shape.cards else None)

    def _good(self, entry: Entry, now: tuple[Any, ...], db: Any, read: Read, shape: Shape) -> bool:
        """The kept answer is right, or can be made so with the reviews made since."""
        n, hi, newer, cards = now
        if cards != entry.sig:
            return False
        if (n, hi) == (entry.n, entry.hi):
            self.counts.kept += 1
            return True
        if newer <= 0 or n != entry.n + newer or hi <= entry.hi:
            return False
        rows = read(db, newer_sql(shape, entry.hi, hi))
        if not _clean(rows):
            return False
        entry.rows, entry.n, entry.hi = _merged(entry.rows, rows), n, hi
        self.changed = True
        self.counts.topped += 1
        return True

    def _read_all(self, key: str, db: Any, sql: str, read: Read, shape: Shape, before: tuple[Any, ...]) -> Any:
        started = time.perf_counter()
        rows = read(db, sql)
        cost = time.perf_counter() - started
        self.counts.full += 1
        self.counts.full_s += cost
        if cost < KEEP_S or not _clean(rows):
            return rows
        n, hi, _newer, cards = before
        if self._look(db, read, shape, hi) == (n, hi, 0, cards):  # (nothing was added while it was read)
            self.entries[key] = Entry(_copy(rows), n, hi, cards, round(cost, 3))
            while len(self.entries) > MAX_ENTRIES:
                del self.entries[next(iter(self.entries))]
            self.changed = True
        return rows

    def _check(self, db: Any, sql: str, read: Read, rows: Rows) -> Any:
        """The rows to use: these, or the full read's when they differ."""
        self.checked = True
        full = read(db, sql)
        if _copy(full) == rows:
            logger.info("history reads: a kept answer checked against a full read: the same (%d days)", len(rows))
            self.changed = True  # (for the file to say that this build has checked)
            return rows
        logger.error(
            "history reads: a kept answer differed from a full read (%d days kept, %d read); "
            "switched off until the next launch",
            len(rows),
            len(full),
        )
        self.off = True
        self.forget()
        return full

    # ... and the file

    def load(self) -> None:
        import aqt

        path = os.path.join(aqt.mw.pm.profileFolder(), FILE)
        if self.path == path:
            return
        self.path = path
        self.entries.clear()
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if data.get("v") != FILE_VERSION:
                return
            self.checked = self.checked or data.get("checked") == VERSION
            kept = {key: Entry(**entry) for key, entry in data.get("entries", {}).items()}
            self.entries.update((key, entry) for key, entry in kept.items() if _clean(entry.rows))
        except FileNotFoundError:
            pass
        except Exception:
            logger.info("history reads: the kept file couldn't be read; starting afresh")

    def save(self) -> None:
        """As Kioku leaves the front, or the profile closes."""
        self._say()
        if not self.changed or not self.path:
            return
        self.changed = False
        entries = {key: dataclasses.asdict(entry) for key, entry in self.entries.items()}
        data = {"v": FILE_VERSION, "checked": VERSION if self.checked else "", "entries": entries}
        try:
            with open(f"{self.path}.tmp", "w", encoding="utf-8") as f:
                json.dump(data, f, separators=(",", ":"))
            os.replace(f"{self.path}.tmp", self.path)
        except OSError:
            logger.exception("history reads: saving")

    def forget(self) -> None:
        """Everything kept, the file included."""
        self.entries.clear()
        self.changed = False
        if self.path:
            with contextlib.suppress(OSError):
                os.remove(self.path)

    def close(self) -> None:
        """The profile closes: the next one has a file of its own."""
        self.save()
        self.entries.clear()
        self.path = ""

    def _say(self) -> None:
        c = self.counts
        if self._said == (c.kept, c.topped, c.full):
            return
        self._said = c.kept, c.topped, c.full
        logger.info(
            "history reads: %d kept, %d topped up, %d in full (%.1f s); about %.1f s of waiting saved; "
            "a check takes %.0f ms",
            *self._said,
            c.full_s,
            c.saved_s,
            c.check_s / c.checks * 1000 if c.checks else 0.0,
        )
