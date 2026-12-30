"""Predicted vs actual time of past sessions, in the Accuracy tab.

The time model's estimate, made before each answer, is added up over the answers a session had and compared with
the times Anki logged. That replays the review log, in the background; the part is drawn again with the result.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .. import config
from ..formats import duration, esc, many, percent, signed, when
from ..session import load_history, robust_center
from . import charts, resets
from .parts import beside, card, empty, figures, pill, table

PART = "acc-sessions"  # the element it is in
TITLE = "Past Sessions"
MOST = 60  # sessions
FEWEST_ANSWERS = 20
IN_TABLE = 8
CLOSE = 0.15  # an error below this is green
# which sessions can't be judged fairly: see _leave_out
ENOUGH_TO_JUDGE = 8
OUTLIER_SDS = 3
NEVER_TIGHTER_THAN = 1.25

WITHOUT = "left out: under 20 answers, or far off your usual times, as when a card was left open."


@dataclass
class Entry:
    """A session with its replay's result."""

    start: float
    deck: str
    status: str  # "Finished", "Left early" or "Now"
    answers: int
    predicted: float
    actual: float
    old: float  # what the original add-on's rolling average says
    live: str = ""  # what the timer itself said during the session
    left_out: str = ""  # why it isn't counted

    @property
    def error(self) -> float:
        return (self.predicted - self.actual) / self.actual

    @property
    def old_error(self) -> float:
        return (self.old - self.actual) / self.actual

    @property
    def log_ratio(self) -> float | None:
        return math.log(self.actual / self.predicted) if self.predicted > 0 else None


def html(dash, result: dict | None = None) -> str:
    """result: the replay's, once it is there."""
    conf = config.get()
    h24, since = conf["clock_24h"], resets.since("sessions")
    said = resets.said("sessions", h24)
    tools = f'<span class="acts">{"".join(resets.buttons("sessions"))}</span>'

    def instead(why: str, reset: bool = bool(since)) -> str:
        return card(TITLE, empty(why), note=f"Counted {said}." if said else "", tools=tools if reset else "")

    kept = [s for s in load_history() if s.get("start") and s.get("n") and float(s["start"]) >= since][-MOST:]
    sessions = [(float(s["start"]), float(s["end"])) for s in kept]
    current = dash.tracker.session
    if current.start and current.answers:
        kept.append({"start": current.start, "deck": current.deck, "status": "Now"})
        sessions.append((float(current.start), float(current.answers[-1].at)))
    if not sessions:
        off = "" if conf["save_data"] else " Save Data is off, so only the one going on shows."
        return instead(f"Each session shows here, whether or not you clear the deck.{off}")
    if result is None:
        model = dash.est.model
        if model is None or not model.trained:
            return instead("Shows once the time model has learned.")
        result = dash.est.replay.get(model, sessions, lambda later: dash.replace(PART, html(dash, later)))
        if result is None:
            return instead("Working out your sessions…")
    entries = _entries(kept, result)
    if not entries:
        return instead("None of these sessions is among your newest answers.")
    _leave_out(entries)
    return beside(_chart_card(entries, tools, said), card("Latest Sessions", _table(entries, h24)))


def _entries(sessions: list[dict], result: dict) -> list[Entry]:
    out = []
    for s in sessions:
        r = result.get(float(s["start"]))
        if not r or not r["n"] or r["actual"] <= 0:
            continue
        live = ""
        if s.get("finished") and s.get("projected_total") and s.get("end"):
            live = (
                f"\nThe timer said {duration(s['projected_total'])} after 10 answers, "
                f"it was {duration(s['end'] - s['start'])} by the clock"
            )
        status = s.get("status") or ("Finished" if s.get("finished") else "Left early")
        out.append(
            Entry(s["start"], s.get("deck") or "", status, r["n"], r["pred"], r["actual"], r.get("old", 0), live)
        )
    return out


def _leave_out(entries: list[Entry]) -> None:
    """Sessions that can't be judged fairly: those of a few answers, and those whose actual/predicted ratio is far
    from the usual one, as when cards were left open or the deck is much harder. Far is 3 robust standard
    deviations of its logarithm from the median, never less than 25%."""
    judged = [e.log_ratio for e in entries if e.answers >= FEWEST_ANSWERS and e.log_ratio is not None]
    middle, sd = robust_center(judged)
    band = max(OUTLIER_SDS * sd, math.log(NEVER_TIGHTER_THAN))
    for e in entries:
        if e.answers < FEWEST_ANSWERS:
            e.left_out = "Too short"
        elif len(judged) >= ENOUGH_TO_JUDGE and e.log_ratio is not None and abs(e.log_ratio - middle) > band:
            e.left_out = "Outlier"


def _chart_card(entries: list[Entry], tools: str, said: str) -> str:
    counted = [e for e in entries if not e.left_out]
    if not counted:
        return card(
            TITLE,
            empty(f"No session of {FEWEST_ANSWERS} answers or more yet."),
            note=f"Counted {said}." if said else "",
            tools=tools,
        )
    points = [
        (
            e.predicted / 60,
            e.actual / 60,
            f"{when(e.start, config.get()['clock_24h'])}, {e.answers} answers\nPredicted {duration(e.predicted)}, "
            f"took {duration(e.actual)}{e.live}",
        )
        for e in counted
    ]
    actual = sum(e.actual for e in counted)
    bias = (sum(e.predicted for e in counted) - actual) / max(1e-9, actual)
    of = figures(
        ("Usual Error", percent(sum(abs(e.error) for e in counted) / len(counted), 1), ""),
        ("Without the Model", percent(sum(abs(e.old_error) for e in counted) / len(counted), 1), ""),
        ("Overall", f"{signed(100 * bias, 1)}%", ""),
    )
    chart = charts.against([charts.Real("real", points, joined=False)], charts.MINUTES, "Predicted")
    others = len(entries) - len(counted)
    note = (
        f"{many(len(counted), 'session')}{' ' + said if said else ''}: the time your answers "
        "took, against what the time model expects of the same cards. Above the dashed line it took longer."
    )
    if others:
        note += f" {'Another one is' if others == 1 else f'Another {others} are'} {WITHOUT}"
    keys = charts.legend([("A session", "real"), ("Exactly as predicted", "exact")])
    return card(TITLE, of + keys + chart, note=note, tools=tools)


def _table(entries: list[Entry], h24: bool) -> str:
    """The newest first."""

    def error(e: Entry) -> str:
        if e.left_out:
            return pill(e.left_out)
        return pill(f"{signed(100 * e.error)}%", "good" if abs(e.error) < CLOSE else "bad")

    return table(
        ("Started", "Deck", "Status", "Answers", "Predicted", "Took", "Error"),
        [
            (
                "dim" if e.left_out else "",
                when(e.start, h24),
                esc(e.deck.split("::")[-1]),
                e.status,
                str(e.answers),
                duration(e.predicted),
                duration(e.actual),
                error(e),
            )
            for e in reversed(entries[-IN_TABLE:])
        ],
        words=3,
        over=True,
    )
