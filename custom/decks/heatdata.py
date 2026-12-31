"""What the heat map shows (heatmap.py): the reviews of every day there was one, and the cards due on the days ahead.

A day is Anki's: it begins at "Next day starts at", and is counted back from the end of today in steps of 24 hours, as
Statistics, Browse ("prop:rated=-3") and Remaining Time count. So a day here has the reviews that Browse then lists. A
review is an answer: what Set Due Date, Forget or rescheduling write to the review log is none.

The review log is read whole once and then kept, with what it looked like: how many reviews it held, the newest one, the
newest one made here, and for one deck's which cards the deck held. The next read compares those. Unchanged: the kept
days. Only newer reviews: just those are read and added. Anything else (a review undone or synced into the past, a card
that moved, a clock that was changed): all of it again. Undo takes the newest one made here, which isn't the newest of
all where another device's clock is ahead. Kept across starts in the profile's folder, some 4 kB for a deck and year.

Every read is one that Anki's own indexes answer, as each return to the list waits for them. How many reviews there are
and the newest one are asked apart: asked together, SQLite goes through the whole log. So are a deck's cards, those in
it now (did) and its own that lie in a filtered deck (odid); and of the few new reviews, the card of each is looked up.

Read on the thread that counts the decks (deckread.py), never while a page waits for it.
"""

from __future__ import annotations

import contextlib
import dataclasses
import datetime
import json
import logging
import os
import threading
import time
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

DAY = 86400
AHEAD = 730  # days
FILE = "kioku_custom_heatmap.json"
FILE_VERSION = 2
RETIRED = "kioku_custom_history.json"  # (the same, of the add-on this took the place of)
MAX_KEPT = 24
FEW = 3000  # reviews: looking up the card of each is quicker than finding all of a deck's cards
RATED = "r.ease > 0 and r.type < 4"  # (as Remaining Time's streak: rt_rwkv/revlog.py)


Decks = tuple[int, ...]  # ids, subdecks among them; none: every review there is


@dataclasses.dataclass(frozen=True)
class Heat:
    """Days are numbers from today on: 0 is today, -1 yesterday."""

    today: int  # its date, as days since 1970
    done: dict[int, int]  # reviews
    due: dict[int, int]  # cards


@dataclasses.dataclass(frozen=True)  # (another thread may be writing it to the file)
class Kept:
    days: dict[int, int]  # by the day's number since 1970
    n: int  # reviews in the whole log
    hi: int  # the newest one's id
    own: int  # ... and that of the newest one made here up to now (and not synced yet); none: hi
    cards: list[int]  # the deck's cards: how many, and a sum over their ids (_held)


def less(all_of_it: Heat, part: Heat) -> Heat:
    def take(a: dict[int, int], b: dict[int, int]) -> dict[int, int]:
        return {day: count - b.get(day, 0) for day, count in a.items() if count > b.get(day, 0)}

    return Heat(all_of_it.today, take(all_of_it.done, part.done), take(all_of_it.due, part.due))


class Figures(NamedTuple):
    average: int  # reviews a day, of the days with any
    learned: int  # % of the days since the first one
    longest: int  # days in a row
    current: int


def figures(done: dict[int, int]) -> Figures:
    """The current streak ends today, or yesterday while today has no review yet."""
    days = sorted(day for day, count in done.items() if count > 0 and day <= 0)
    if not days:
        return Figures(0, 0, 0, 0)
    longest = run = 1
    for before, day in zip(days, days[1:]):
        run = run + 1 if day == before + 1 else 1
        longest = max(longest, run)
    total = sum(done[day] for day in days)
    return Figures(
        round(total / len(days)), round(100 * len(days) / (1 - days[0])), longest, run if days[-1] >= -1 else 0
    )


class Store:
    """The open profile's."""

    def __init__(self) -> None:
        self.path = ""  # its file; "": not read yet
        self.changed = False  # since the file was written
        self._one = threading.Lock()  # (a drawing that wasn't read for asks on the main thread)
        # (of both, the last used last)
        self.kept: dict[str, Kept] = {}  # by the hour a day starts at (UTC) and the decks
        self.last: dict[Decks, tuple[tuple[Any, ...], Heat]] = {}  # the state of the collection, and the answer

    # ... an answer

    def read(self, col: Any, decks: Decks = ()) -> Heat:
        with self._one:
            return self._read(col, decks)

    def _read(self, col: Any, decks: Decks) -> Heat:
        self.load()
        ends = col.sched.day_cutoff
        starts, today = ends % DAY, ends // DAY - 1
        state = (id(col), ends, *col.db.first("select mod, (select max(id) from revlog) from col"))
        last = self.last
        if decks in last and last[decks][0] == state:
            return last[decks][1]
        days = self._days(col.db, decks, starts)
        heat = Heat(
            _date(ends, col.get_config("rollover", 4)),
            {day - today: count for day, count in days.items() if day <= today},
            _due(col.db, decks, col.sched.today),
        )
        _put_last(last, decks, (state, heat))
        return heat

    def known(self, decks: Decks = ()) -> Heat | None:
        """The last answer, whatever has been studied since; asks nothing."""
        return self.last[decks][1] if decks in self.last else None

    def today(self) -> int:
        """Today's date, without asking either: as last read, or by the clock and Anki's usual hour."""
        now = time.time()
        for (_col, ends, *_), heat in self.last.values():
            if ends - DAY <= now < ends:
                return heat.today
        return (datetime.datetime.fromtimestamp(now - 4 * 3600).date() - datetime.date(1970, 1, 1)).days

    def _days(self, db: Any, decks: Decks, starts: int) -> dict[int, int]:
        key, cards = f"{starts}|{_ids(decks)}", _cards(decks)
        all_kept = self.kept  # (what is read while `forget` empties it is not kept)
        kept = all_kept.get(key)
        n, hi, own, newer, there = db.first(
            "select (select count() from revlog), (select coalesce(max(id), 0) from revlog), "
            "(select max(id) from revlog where usn = -1 and id <= ?3), "
            "(select count() from revlog where id > ?1), (select count() from revlog where id in (?1, ?2))",
            *((kept.hi, kept.own) if kept else (0, 0)),
            int(time.time() * 1000),
        )
        held = _held(db, decks) if decks else [0, 0]
        days: dict[int, int] = {}
        if kept is None or kept.cards != held or there != len({kept.hi, kept.own}) or n != kept.n + newer:
            rows = _read(db, starts, cards, 0, hi, "cards" if held[0] * 80 < n else "log")
        else:
            days.update(kept.days)
            rows = _read(db, starts, cards, kept.hi, hi, "reviews" if newer <= FEW else "log") if newer else []
        for day, count in rows:
            days[day] = days.get(day, 0) + count
        now = Kept(days, n, hi, own or hi, held)
        _put_last(all_kept, key, now)
        self.changed = self.changed or now != kept
        return days

    # ... and the file

    def load(self) -> None:
        import aqt

        folder = aqt.mw.pm.profileFolder()
        path = os.path.join(folder, FILE)
        if self.path == path:
            return
        self.path = path
        self.kept, self.last = {}, {}
        with contextlib.suppress(OSError):
            os.remove(os.path.join(folder, RETIRED))
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if data["v"] == FILE_VERSION:
                self.kept = {
                    key: Kept(
                        {int(day): int(count) for day, count in days}, int(n), int(hi), int(own), list(map(int, cards))
                    )
                    for key, (days, n, hi, own, cards) in data["kept"].items()
                }
        except FileNotFoundError:
            pass
        except Exception:
            logger.info("heat map: the kept days couldn't be read; starting afresh")

    def save(self) -> None:
        """As Kioku leaves the front, or the profile closes."""
        if not self.changed or not self.path:
            return
        self.changed = False
        kept = {key: [list(k.days.items()), k.n, k.hi, k.own, k.cards] for key, k in list(self.kept.items())}
        try:
            with open(f"{self.path}.tmp", "w", encoding="utf-8") as f:
                f.write(
                    json.dumps({"v": FILE_VERSION, "kept": kept}, separators=(",", ":"))
                )  # (json.dump: 7 times slower)
            os.replace(f"{self.path}.tmp", self.path)
        except OSError:
            logger.exception("heat map: saving the kept days")

    def forget(self) -> None:
        """Something has written to the review log from Python: old reviews may be others now."""
        if not self.path:
            with contextlib.suppress(Exception):  # (no profile yet)
                self.load()
        self.changed = self.changed or bool(self.kept)
        self.kept = {}
        # (read anew when next asked for; `known` has them until then)
        self.last = {decks: ((*state[:2], "old"), heat) for decks, (state, heat) in list(self.last.items())}

    def close(self) -> None:
        """The profile closes: the next one has a file of its own."""
        self.save()
        self.path = ""
        self.kept, self.last = {}, {}


store = Store()


def _put_last(kept: dict[Any, Any], key: Any, entry: Any) -> None:
    kept.pop(key, None)
    kept[key] = entry
    while len(kept) > MAX_KEPT:
        del kept[next(iter(kept))]


# --- the reads ------------------------------------------------------------------------------------------------------


def _ids(decks: Decks) -> str:
    return ",".join(str(int(did)) for did in decks)


def _cards(decks: Decks) -> str:
    """The decks' cards, of the table cards; "": all. A card in a filtered deck is its own deck's too."""
    return f"(did in ({_ids(decks)}) or odid in ({_ids(decks)}))" if decks else ""


def _date(end: int, rollover: int) -> int:
    """The date of the day that ends then: it has the name of the one it began on, "4 hours past midnight"."""
    noon = datetime.datetime.fromtimestamp(end - DAY - rollover * 3600 + DAY // 2)
    return (noon.date() - datetime.date(1970, 1, 1)).days


def _held(db: Any, decks: Decks) -> list[int]:
    """The decks' cards (_cards): how many, and a sum over their ids. Not of the ids as they are: cards made one after
    the other have them in a row, and 1 and 4 come to as much as 2 and 3."""
    ids = _ids(decks)
    each = "coalesce(sum(id % 2000003 * (id % 2000029) * (id % 2000039) % 4294967291), 0)"  # (never over 63 bits)
    (here, some), (out, others) = db.all(
        f"select count(), {each} from cards where did in ({ids}) union all "
        f"select count(), {each} from cards where odid != 0 and odid in ({ids}) and did not in ({ids})"
    )
    return [here + out, some + others]


def _due(db: Any, decks: Decks, today: int) -> dict[int, int]:
    """The cards of each day by the index; then those in filtered decks, whose day there is taken away again (-1) for
    the one they have in their own (1). A card in one is its own deck's too."""
    here, cards = (f"did in ({_ids(decks)}) and", f"{_cards(decks)} and") if decks else ("", "")
    day = "case when odue != 0 then odue else due end"
    return {
        due - today: count
        for due, count in db.execute(
            "select day, sum(n) from ("
            f"select due as day, count() as n from cards where {here} queue in (2, 3) and due between ?1 and ?2 "
            "group by due union all "
            f"select due, -1 from cards where odid != 0 and {here} queue in (2, 3) and due between ?1 and ?2 union all "
            f"select {day}, 1 from cards where odid != 0 and {cards} queue in (2, 3) and {day} between ?1 and ?2"
            ") group by day having sum(n) > 0",
            today,
            today + AHEAD,
        )
    }


def _read(db: Any, starts: int, cards: str, above: int, last: int, by: str) -> list[list[int]]:
    """[day, reviews] of these cards' reviews with an id above that one, up to the last one counted. `by`: what is gone
    through; "cards": the deck's, where it has few of all, each one's reviews looked up; "reviews": the new ones, where
    they are few, each one's card looked up; "log": the review log, once, beside a list of the deck's cards."""
    if not cards:
        log = "revlog r where"
    elif by == "cards":
        log = f"cards c cross join revlog r on r.cid = c.id where {cards} and"
    elif by == "reviews":
        log = f"revlog r cross join cards c on c.id = r.cid where {cards} and"
    else:
        log = f"revlog r where +r.cid in (select id from cards where {cards}) and"
    return db.all(
        f"select (r.id / 1000 - ?) / {DAY}, count() from {log} r.id > ? and r.id <= ? and {RATED} group by 1",
        starts,
        above,
        last,
    )
