"""The Session tab: the session so far, its answers one by one, and how its projected length went."""

from __future__ import annotations

import time

from .. import config
from ..estimate import Estimator
from ..formats import NONE, clock, duration, esc, many, percent, seconds, when
from ..session import Session
from ..tasks import in_background
from . import charts, revstats
from .parts import KINDS, button, card, empty, tile, tile_inside, tiles, top

SHOWN = 150  # answers, in a wide window
NARROWEST = 4  # px, the room of one
LONGEST_BAR = 120  # seconds
TODAY_TILE = "today-tile"


def html(session: Session, estimator: Estimator, today: tuple[float, int] | None) -> str:
    """today: the minutes and answers last read (read_today)."""
    begins = top(_said(session), button("Reset Session", "rt:reset", "End this session and count from zero"))
    figures = begins + tiles(*_tiles(session, _snapshot(session, estimator), today))
    if not session.answers:
        return figures + card("Seconds per Answer", empty("Answer a few cards and the session's charts appear here."))
    return figures + _answers_card(session) + _projection_card(session)


def _said(s: Session) -> str:
    if not s.start:
        return "Starts with your next card"
    h24 = config.get()["clock_24h"]
    today = time.time() - s.start < 12 * 3600
    began = f"Started {clock(s.start, h24) if today else when(s.start, h24)}"
    deck = s.deck.split("::")[-1]
    return f"{esc(deck)}<br>{began}" if deck else began


def _snapshot(session: Session, estimator: Estimator) -> dict | None:
    if not session.start:
        return None
    try:
        return estimator.snapshot(max_age=2.0, today=False)  # (today's figures are read here)
    except Exception:
        return None


def _tiles(s: Session, snapshot: dict | None, today: tuple[float, int] | None) -> list[str]:
    remaining = snapshot["remaining"] if snapshot else None
    how = {"model": "by the time model"}.get(snapshot["method"], "by your averages") if snapshot else ""
    done_at = NONE
    if remaining is not None and remaining < 86400:
        done_at = clock(time.time() + remaining, config.get()["clock_24h"])
    out = [
        tile("Remaining", duration(remaining), how),
        tile("Done At", done_at, "at this pace" if done_at != NONE else ""),
        tile(
            "Elapsed",
            duration(s.elapsed()) if s.start else NONE,
            f"{duration(s.active_seconds())} active" if s.answers else "no answers yet" if s.start else "not started",
        ),
        tile("Answers", str(s.done), "this session"),
        tile("Pace", seconds(s.seconds_per_answer()), "per answer"),
        tile("Retention", percent(s.review_retention()), "of this session's reviews"),
        tile(*_today(today), el_id=TODAY_TILE),
    ]
    if snapshot and snapshot.get("avgp") is not None:
        out.append(tile("Recall to Come", percent(snapshot["avgp"]), "RWKV's R, cards left"))
    return out


def _today(read: tuple[float, int] | None) -> tuple[str, str, str]:
    if read is None:
        return "Today", NONE, ""
    minutes, answers = read
    return "Today", duration(60 * minutes), f"{many(answers, 'answer')} in total"


def read_today(dash) -> None:
    """Today's figures, put into their tile once read. The review log is not read on the main thread: a queue being
    worked out can hold the collection for seconds, and the window would stand still until then."""
    col, web = dash.mw.col, dash.web

    def done(future) -> None:
        if future.exception() is None and dash.web is web:
            dash.today = future.result()
            dash.replace(TODAY_TILE, tile_inside(*_today(dash.today)))

    in_background(dash.mw, lambda: revstats.today(col), done)


def _shown() -> int:
    """The newest answers of a session that the page is wide enough for."""
    return min(SHOWN, charts.page_width() // NARROWEST)


def _answers_card(s: Session) -> str:
    shown = s.answers[-_shown() :]
    before = s.done - len(shown)

    def lengths(of) -> list[float]:
        return [round(min(a.active, LONGEST_BAR), 1) if of(a) else 0 for a in shown]

    bars = charts.stacked_bars(
        [str(before + i + 1) for i in range(len(shown))],
        [
            ("Review", "rev", lengths(lambda a: a.kind == "rev" and a.passed)),
            ("New", "new", lengths(lambda a: a.kind == "new")),
            ("Learning", "lrn", lengths(lambda a: a.kind == "lrn" and a.passed)),
            ("Again", "again", lengths(lambda a: a.kind != "new" and not a.passed)),
        ],
        charts.SECONDS,
        from_last=True,
    )
    title = f"Seconds per Answer, Last {len(shown)}" if before else "Seconds per Answer"
    return card(title, charts.legend([*KINDS, ("Again", "again")]) + bars)


def _projection_card(s: Session) -> str:
    points = s.trajectory[-_shown() :]
    if len(points) < 2:
        return ""
    chart = charts.line_chart(
        [str(p.done) for p in points],
        [
            ("Whole session", "accent", [(p.elapsed + p.remaining) / 60 for p in points]),
            ("Elapsed", "muted", [p.elapsed / 60 for p in points]),
        ],
        charts.MINUTES,
        ymin=0,
        from_last=True,
    )
    return card(
        "How Long It Will Take",
        charts.legend([("Whole session, as estimated", "accent"), ("Elapsed", "muted")]) + chart,
        note="A flat line is an estimate that holds. It rises when you slow down or more cards come due.",
    )
