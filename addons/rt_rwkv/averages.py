"""Your averages of the last 30 days: how long an answer takes by the card's kind, how often you pass, and how many
more answers a new, learning or failed card needs that day.

The estimate counts the relearning to come by them, and goes by them alone until the time model is trained. They
are read from the review log once a day on another thread (about a second on a phone) and kept in
user_files/priors.json; until the read is done the last ones serve, so no screen waits for it.
"""

from __future__ import annotations

from collections.abc import Callable

from .files import read_json, save_json, user_file
from .revlog import KIND_SQL, RATED_SQL, answer_kind, first_answers
from .session import Session
from .tasks import in_background, log

DAYS = 30
PRIORS_FILE = user_file("priors.json")
PRIOR_WEIGHT = 8  # answers a prior counts for, beside the session's own
PRIOR_OVERHEAD = 1.05  # the time between answers, on top of Anki's own timer
CAP_MS = 60000

DEFAULT_PRIORS = {
    "a_new": 3.0,  # answers a new card needs on its first day
    "a_lrn": 1.6,  # answers left for a card in the learning queue
    "a_lapse": 2.0,  # relearning answers after Again on a review
    "t_new": 15.0,  # seconds
    "t_lrn": 8.0,
    "t_rev": 8.0,
    "pass": 0.9,  # of reviews
    "pass_new": 0.6,
    "pass_lrn": 0.8,
}


def _later_learning(entries: list, day_of: Callable[[int], int]) -> list[int]:
    """For each of a card's answers: its learning answers later the same day."""
    later = [0] * len(entries)
    seen: dict[int, int] = {}
    for i in range(len(entries) - 1, -1, -1):
        day = day_of(entries[i][0])
        later[i] = seen.get(day, 0)
        if entries[i][1] != 1:
            seen[day] = later[i] + 1
    return later


def priors_from_revlog(rows, first_ids: dict, day_cutoff: int) -> dict[str, float]:
    """rows: (id_ms, cid, kind (KIND_SQL), ease, time_ms) ordered by cid, id."""
    start_of_today = day_cutoff - 86400

    def day_of(rid: int) -> int:
        return (rid // 1000 - start_of_today) // 86400

    by_card: dict[int, list] = {}
    for rid, cid, kind_sql, ease, ms in rows:
        by_card.setdefault(cid, []).append((rid, kind_sql, ease, ms))
    seen: dict[str, list] = {key: [] for key in DEFAULT_PRIORS}
    for cid, entries in by_card.items():
        for (rid, kind_sql, ease, ms), later in zip(entries, _later_learning(entries, day_of)):
            kind = answer_kind(kind_sql, first_ids.get(cid) == rid)
            if ms and ms > 0:
                seen["t_" + kind].append(min(ms, CAP_MS) / 1000.0)
            if kind != "rev":
                seen["a_" + kind].append(1 + later)
                seen["pass_" + kind].append(ease > 1)
            else:
                seen["pass"].append(ease > 1)
                if ease == 1:
                    seen["a_lapse"].append(later)
    out = {}
    for key, values in seen.items():
        enough = 20 if key.startswith("pass") else 5
        out[key] = sum(values) / len(values) if len(values) >= enough else DEFAULT_PRIORS[key]
        if key.startswith("t_"):
            out[key] *= PRIOR_OVERHEAD
    return out


class Averages:
    def __init__(self, mw, day: Callable[[], tuple[int, int]], landed: Callable[[], None]):
        self.mw = mw
        self._day = day  # (today's number, when today ends)
        self._landed = landed  # called once a read gave new ones
        self.settled = True  # False while the app starts: the review log is left alone
        self._values: dict | None = None
        self._of_day: int | None = None  # the day they were read
        self._reading = False

    def get(self) -> dict[str, float]:
        today, cutoff = self._day()
        if self._values is None:
            self._load(today)
        if self._of_day != today and self.settled:
            self._read(today, cutoff)
        return self._values

    def forget_collection(self) -> None:
        self._values = self._of_day = None

    def _load(self, today: int) -> None:
        saved = read_json(PRIORS_FILE)
        got = saved.get("priors") if isinstance(saved, dict) else None
        if not (isinstance(got, dict) and set(DEFAULT_PRIORS) <= set(got)):
            self._values = dict(DEFAULT_PRIORS)
            return
        self._values = {k: float(got[k]) for k in DEFAULT_PRIORS}
        if saved.get("day") == today and saved.get("crt") == self.mw.col.crt:
            self._of_day = today

    def _read(self, today: int, cutoff: int) -> None:
        if self._reading:
            return
        self._reading = True
        col = self.mw.col
        created = col.crt  # tells one collection's day numbers from another's

        def work():
            since = (cutoff - (DAYS + 1) * 86400) * 1000
            rows = col.db.all(
                f"select id, cid, {KIND_SQL}, ease, time from revlog where id > ? and {RATED_SQL} order by cid, id",
                since,
            )
            return priors_from_revlog(rows, first_answers(col, since), cutoff)

        def done(future) -> None:
            self._reading = False
            if self.mw.col is not col:
                return  # the profile was closed meanwhile
            self._of_day = today
            try:
                new = future.result()
            except Exception as e:
                log("the averages of the review log failed:", e)  # the last good ones stay, for today
                return
            changed, self._values = new != self._values, new
            save_json(PRIORS_FILE, {"day": today, "crt": created, "priors": new})
            if changed:
                self._landed()

        in_background(self.mw, work, done)


def blended_seconds(session: Session, priors: dict) -> dict[str, float]:
    """Seconds an answer takes by kind: this session's own, shrunk toward the averages."""
    out = {}
    trimmed = session.trimmed_active()
    for kind in ("new", "lrn", "rev"):
        own = [t for a, t in zip(session.answers, trimmed) if a.kind == kind and t > 0]
        out[kind] = (sum(own) + PRIOR_WEIGHT * priors["t_" + kind]) / (len(own) + PRIOR_WEIGHT)
    return out


def remaining_seconds(counts, seconds: dict, priors: dict, p_review: float | None) -> float:
    """The whole queue by the averages alone."""
    n_new, n_lrn, n_rev = counts
    fail = 1.0 - (p_review if p_review is not None else priors["pass"])
    return (
        n_new * (seconds["new"] + max(0.0, priors["a_new"] - 1.0) * seconds["lrn"])
        + n_lrn * priors["a_lrn"] * seconds["lrn"]
        + n_rev * (seconds["rev"] + fail * priors["a_lapse"] * seconds["lrn"])
    )
