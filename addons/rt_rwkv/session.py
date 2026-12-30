"""A study session: its answers and their times, how it is kept over a restart, and the list of finished ones.

The current session is user_files/current_session.json, the finished ones user_files/sessions.json. Who
feeds it from the reviewer: tracker.py.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass, field
from typing import NamedTuple

from .files import read_json, save_json, user_file
from .predictions import load_predictions  # noqa: F401  (moved; Kioku's RWKV page asks for it here)

ANSWER_CAP_SECONDS = 90
HISTORY_FILE = user_file("sessions.json")
HISTORY_KEEP = 300
FEWEST_TO_FILE = 3  # answers; a session of fewer is not kept
# of the current session, what is kept over a restart
TRAJECTORY_KEEP = 500
LOADS_KEEP = 500
STAGES_KEEP = 300


@dataclass
class Answer:
    cid: int
    kind: str  # "new" | "lrn" | "rev"
    ease: int
    at: float
    active: float  # wall seconds counted as study time for this answer
    p: float | None  # R when the card was shown
    taken: float = 0.0  # Anki's own answer time (what the review log stores)
    load_ms: float | None = None  # answer press → this card on screen
    p_again: float | None = None  # the model's P(Again) when shown
    p_pred: float | None = None  # the chance to pass, predicted before the answer
    p_ans: float | None = None  # R computed when the card is flipped
    pred_s: float | None = None  # the time model's seconds for this card when shown (before corrections)
    deck: str = ""  # the deck that was open

    @property
    def passed(self) -> bool:
        return self.ease > 1


class Shown(NamedTuple):
    """A card on screen, until its answer."""

    kind: str
    p: float | None
    at: float | None
    load_ms: float | None = None
    p_again: float | None = None
    p_pred: float | None = None
    source: str = ""  # where p_pred comes from
    deck: str = ""  # the deck that is open


class Point(NamedTuple):
    """An estimate made during the session (the dashboard draws them)."""

    elapsed: float
    remaining: float
    done: int


@dataclass
class Session:
    start: float | None = None
    answers: list[Answer] = field(default_factory=list)
    shown: dict[int, Shown] = field(default_factory=dict)  # by card id
    flipped: dict = field(default_factory=dict)  # card id -> (R, P(Again)) once flipped
    last_answer_at: float | None = None
    last_counts: tuple | None = None
    undone: int = 0  # answers undone since the last card was shown
    finished: bool = False  # the review ended because no card was left, not by leaving it
    trajectory: list[Point] = field(default_factory=list)
    deck: str = ""
    loads: list = field(default_factory=list)  # ms, answer press → next card shown
    stages: list = field(default_factory=list)  # per card, ms: save, show, addon, paint (loadtimes.py)
    refreshes: list = field(default_factory=list)  # ms, RWKV queue-count refresh
    timed_from: tuple = (0, 0)  # how many stages and refreshes there were at the dashboard's last Reset
    preds: dict = field(default_factory=dict)  # card id -> the time model's seconds when shown
    _trimmed: tuple | None = field(default=None, repr=False, compare=False)  # see trimmed_active
    _figures: tuple | None = field(default=None, repr=False, compare=False)  # see figures

    @property
    def done(self) -> int:
        return len(self.answers)

    @property
    def stamp(self) -> tuple:
        """Different after every answer, taken-back ones too: what is worked out from the answers is kept by it."""
        a = self.answers
        return (id(self), len(a), a[-1].at, a[-1].active) if a else (id(self), 0)

    def of_kind(self, kind: str) -> list[Answer]:
        return [a for a in self.answers if a.kind == kind]

    def elapsed(self, now: float | None = None) -> float:
        if self.start is None:
            return 0.0
        return (now or time.time()) - self.start

    def active_seconds(self) -> float:
        return sum(a.active for a in self.answers)

    def review_retention(self) -> float | None:
        return pass_rate(self.of_kind("rev"))

    def trimmed_active(self) -> list[float]:
        """Each answer's time with distractions trimmed (see trim_outliers)."""
        if self._trimmed is None or self._trimmed[0] != self.stamp:
            self._trimmed = (self.stamp, trim_outliers([a.active for a in self.answers]))
        return list(self._trimmed[1])

    def figures(self) -> tuple[float | None, float, float | None]:
        """(seconds_per_answer, active_seconds, review_retention), once an answer: a card has four estimates."""
        if self._figures is None or self._figures[0] != self.stamp:
            self._figures = (self.stamp, self.seconds_per_answer(), self.active_seconds(), self.review_retention())
        return self._figures[1:]

    def seconds_per_answer(self) -> float | None:
        """Pace, with walk-away answers trimmed so one distraction doesn't skew it."""
        if not self.answers:
            return None
        return sum(self.trimmed_active()) / len(self.answers)

    def summary(self) -> dict:
        """How a finished session is kept."""
        reviews = self.of_kind("rev")
        # what the whole session was expected to take, once the estimate had ten answers to go by
        projected = next((t + rem for t, rem, n in self.trajectory if n >= 10), None)
        return {
            "start": self.start,
            "end": self.answers[-1].at if self.answers else self.start,
            "n": self.done,
            "active": round(self.active_seconds(), 1),
            "new": len(self.of_kind("new")),
            "lrn": len(self.of_kind("lrn")),
            "rev": len(reviews),
            "rev_pass": sum(1 for a in reviews if a.passed),
            "projected_total": projected,
            "finished": self.finished,
            "deck": self.deck,
        }


def kind_of(card) -> str:
    if card.type == 0:
        return "new"
    if card.queue in (1, 3) or card.type in (1, 3):
        return "lrn"
    return "rev"


def pass_rate(answers: list[Answer]) -> float | None:
    return sum(1 for a in answers if a.passed) / len(answers) if answers else None


# ---- answer times without the distractions ---------------------------------------

TRIM_WINDOW = 200
TRIM_MIN_CEILING = 20.0  # never trim an answer below this many seconds


def median(ordered: list[float]) -> float:
    n = len(ordered)
    return ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2


def robust_center(values) -> tuple[float, float]:
    """(median, robust standard deviation from the MAD) of a list."""
    ordered = sorted(values)
    if not ordered:
        return 0.0, 0.0
    mid = median(ordered)
    return mid, 1.4826 * median(sorted(abs(x - mid) for x in ordered))


def trim_outliers(times: list[float], window: int = TRIM_WINDOW) -> list[float]:
    """Cap answer times at a robust ceiling: median + 3 robust SDs of the last
    `window` log-times, at least 20 s and at most ANSWER_CAP_SECONDS. Long
    pauses (stepping away, a phone call) stop distorting the pace."""
    recent = [math.log(max(t, 0.5)) for t in times[-window:] if t > 0]
    ceiling = ANSWER_CAP_SECONDS
    if len(recent) >= 10:
        mid, sd = robust_center(recent)
        ceiling = min(max(math.exp(mid + 3 * sd), TRIM_MIN_CEILING), ANSWER_CAP_SECONDS)
    return [min(t, ceiling) for t in times]


# ---- the finished sessions -------------------------------------------------------


def load_history() -> list[dict]:
    data = read_json(HISTORY_FILE)
    return data if isinstance(data, list) else []


def append_history(session: Session) -> None:
    if session.done >= FEWEST_TO_FILE and session.start is not None:
        save_json(HISTORY_FILE, (load_history() + [session.summary()])[-HISTORY_KEEP:])


# ---- the current one, over a restart ----------------------------------------------


def session_to_dict(s: Session) -> dict:
    return {
        "version": 1,
        "start": s.start,
        "answers": [dict(a.__dict__) for a in s.answers],  # asdict() is ten times slower
        "last_answer_at": s.last_answer_at,
        "last_counts": list(s.last_counts) if s.last_counts else None,
        "finished": s.finished,
        "trajectory": s.trajectory[-TRAJECTORY_KEEP:],
        "deck": s.deck,
        "loads": s.loads[-LOADS_KEEP:],
        "refreshes": s.refreshes[-LOADS_KEEP:],
        "stages": [dict(x) for x in s.stages[-STAGES_KEEP:]],  # copies: the save runs on another thread
        "timed_from": [
            max(0, n - max(0, len(of) - keep))  # (of what is kept)
            for n, of, keep in zip(s.timed_from, (s.stages, s.refreshes), (STAGES_KEEP, LOADS_KEEP))
        ],
    }


def session_from_dict(d: dict) -> Session | None:
    if not isinstance(d, dict) or d.get("version") != 1 or d.get("start") is None:
        return None
    known, deck = set(Answer.__dataclass_fields__), d.get("deck") or ""
    answers, elsewhere = [], int(d.get("deck_from") or 0)  # (of -131: how many were given before this deck was opened)
    for i, a in enumerate(d.get("answers") or []):
        try:
            answers.append(
                Answer(**{"deck": deck if i >= elsewhere else "", **{k: v for k, v in a.items() if k in known}})
            )
        except TypeError:
            continue
    return Session(
        start=d["start"],
        answers=answers,
        last_answer_at=d.get("last_answer_at"),
        last_counts=tuple(d["last_counts"]) if d.get("last_counts") else None,
        finished=bool(d.get("finished")),
        trajectory=[Point(*t) for t in d.get("trajectory") or []],
        deck=deck,
        loads=list(d.get("loads") or []),
        refreshes=list(d.get("refreshes") or []),
        stages=list(d.get("stages") or []),
        timed_from=tuple(d.get("timed_from") or (0, 0)),
    )
