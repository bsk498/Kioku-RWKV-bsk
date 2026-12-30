"""The Predictions tab: whether RWKV's R is right for this person, how well the answers are predicted, and how long the
cards took to load.

Everything on it but the session's own figures is counted from the logged answers, so it moves with each one, and one
Reset at the top starts all of it over. It reads up to 20,000 of them, on another thread.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, replace

from .. import config
from ..formats import NONE, many, percent, signed
from ..predictions import KEEP, Prediction, load_predictions
from ..rwkv import has_rwkv
from ..session import Session, pass_rate
from . import charts, loads_part, predictor_part, resets
from .calibration import CHANCE, Bins, chart
from .parts import NOT_SAVING, beside, card, empty, figures, table, top

CALIBRATION = "Calibration"
WELL = 5  # points: a gap below this is good calibration
ENOUGH_FOR_VERDICT = 30

EXPLAINED = (
    "<b>R</b> is the chance RWKV gives you to recall a card, just before you answer it. RWKV-Instant shows the "
    "lowest R first, so a session begins with the cards you have most likely forgotten. A long break lowers them all."
)


@dataclass
class Given:
    """What the tab shows of things that change on the main thread, read there."""

    session: Session
    waiting: list  # predictions not written yet
    fitted: bool  # the pass predictor has learned
    rwkv: bool  # the fork's scheduler is there
    h24: bool
    saving: bool


def given(dash) -> tuple[Given]:
    s = dash.tracker.session
    stages, refreshes = s.timed_from
    copied = replace(s, answers=list(s.answers), stages=s.stages[stages:], refreshes=s.refreshes[refreshes:])
    conf = config.get()
    waiting = list(dash.tracker.pending_predictions)
    return (
        Given(copied, waiting, dash.est.predictor.fit is not None, has_rwkv(), conf["clock_24h"], conf["save_data"]),
    )


def html(g: Given) -> str:
    logged = [p for p in map(Prediction.read, load_predictions() + g.waiting) if p is not None]
    since = resets.since("calibration")
    counted = [p for p in logged if p.at >= since] if since else logged
    begins = top(_said(counted, g), *resets.buttons("calibration"))
    explained = card("What R Means", f'<p class="said">{EXPLAINED}</p>')
    if not logged and not g.rwkv:
        return begins + card(CALIBRATION, empty("These charts need RWKV, the scheduler of Kioku.")) + explained
    seen = sum(1 for p in logged if p.r_unflipped is not None)
    timed_since = max(since, resets.since(resets.LOADS))
    loads = [p.load_ms for p in counted if p.load_ms is not None and p.at >= timed_since]
    return (
        begins
        + beside(
            _calibration_card(counted, g.saving, bool(since), len(logged) >= KEEP),
            predictor_part.card_of(counted, g.saving, seen, g.fitted),
        )
        + beside(_session_card(g.session), explained)
        + loads_part.cards(loads, g.session, g.saving)
    )


def _said(counted: list[Prediction], g: Given) -> str:
    n = many(len(counted), "answer")
    since = resets.said("calibration", g.h24)
    if not since and counted:
        t = time.localtime(min(p.at for p in counted))
        since = f"since {time.strftime('%b', t)} {t.tm_mday}, {t.tm_year}"
    off = "" if g.saving else "<br>Save Data is off: new answers aren't added"
    return f"{n}{' ' + since if since else ''}{off}"


def _calibration_card(counted: list[Prediction], saving: bool, reset: bool, full: bool) -> str:
    known = [p for p in counted if p.r is not None]
    if not known:
        nothing = "No answers since the reset yet." if reset else "It fills in as you answer cards in an RWKV deck."
        return card(CALIBRATION, empty(nothing if saving else NOT_SAVING))
    reviews = Bins((p.r, p.passed) for p in known if p.kind == "rev")
    steps = Bins((p.r, p.passed) for p in known if p.kind != "rev")
    keys = [("Reviews", "real"), ("Learning steps", "muted"), ("Exactly as predicted", "exact")]
    of = figures(
        ("Predicted", percent(reviews.mean), "exact"),
        ("Remembered", percent(reviews.pass_rate), "real"),
        ("Difference", f"{signed(reviews.gap)} pts" if reviews.n else NONE, ""),
    )
    drawn = chart(reviews, "RWKV's R", steps, other="Learning steps")
    note = f"{many(reviews.n, 'review')}. {_verdict(reviews)}"
    if reviews.banded:
        note += f"{CHANCE} "
    if reviews.n and (reviews.points() or steps.points()):  # (else there is no chart)
        note += "The bars show how often you see each R."
    if full:
        note += f" The newest {KEEP:,} answers are kept."
    return card(CALIBRATION, of + charts.legend(keys) + drawn, note=note)


def _verdict(reviews: Bins) -> str:
    if reviews.n < ENOUGH_FOR_VERDICT:
        return ""
    if abs(reviews.gap) < WELL:
        return "RWKV knows your memory well. "
    more = reviews.gap > 0
    return (
        f"You remember <b>{'more' if more else 'less'}</b> than RWKV predicts, so the line is "
        f"{'above' if more else 'below'} the dashed one. "
    )


def _session_card(s: Session) -> str:
    title = "This Session"
    reviews = [a for a in s.of_kind("rev") if a.p is not None]
    called = [a for a in s.answers if a.p_pred is not None]
    if not reviews and not called:
        return card(title, empty("Predicted and real, once you have answered a few cards."))
    rows = []
    if reviews:
        mean = sum(a.p for a in reviews) / len(reviews)
        rows.append((f"Recall of {many(len(reviews), 'review')}", percent(mean), percent(pass_rate(reviews))))
        lost = sum(1 for a in reviews if not a.passed)
        rows.append(("Reviews forgotten", f"{sum(1 - a.p for a in reviews):.1f}", str(lost)))
    if called:
        passed = sum(1 for a in called if a.passed)
        rows.append((f"Passed of {many(len(called), 'answer')}*", f"{sum(a.p_pred for a in called):.1f}", str(passed)))
    note = "* Adjusted to you, as the Predicted field shows it." if called else ""
    return card(title, table(("", "Predicted", "Real"), rows), note=note)
