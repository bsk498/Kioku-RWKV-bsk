"""How fast you are now: the sitting the session is in, the time between answers, and how your recent answers
compared with what the time model said of them.
"""

from __future__ import annotations

from .session import Session, robust_center
from .timemodel import PACE_WINDOW, SITTING_BREAK, PaceCorrection, hour_of, log_seconds

USUAL_OVERHEAD = 1.05
OVERHEAD_SHRINK = 15  # answers
OVERHEAD_WINDOW = 100


def sitting(s: Session) -> tuple[list[float], float]:
    """(the log-times of the sitting's last answers, when it began) as of the session's last answer"""
    first = len(s.answers)
    next_at = s.answers[-1].at if s.answers else 0.0
    for i in range(len(s.answers) - 1, -1, -1):
        if next_at - s.answers[i].at > SITTING_BREAK:
            break
        first = i
        next_at = s.answers[i].at - s.answers[i].active
    times = [t for a in s.answers[first:] if (t := a.taken or a.active) > 0]
    return [log_seconds(1000 * t) for t in times[-PACE_WINDOW:]], next_at


def overhead(s: Session) -> float:
    """Wall time between answers vs Anki's own answer time, shrunk toward
    1.05 for the first answers so the estimate doesn't jump."""
    pairs = [(a.taken, t) for a, t in zip(s.answers, s.trimmed_active()) if a.taken > 0 and t > 0][-OVERHEAD_WINDOW:]
    if not pairs:
        return USUAL_OVERHEAD
    # Extra seconds between answers beyond Anki's own timer (loading, flipping).
    # A long pause is a distraction, not overhead: cap each answer's extra time
    # at the median + 3 robust SDs (at least 3 s).
    extra = [max(0.0, t - taken) for taken, t in pairs]
    mid, sd = robust_center(extra)
    cap = max(3.0, mid + 3 * sd)
    active = sum(taken + min(e, cap) for (taken, _), e in zip(pairs, extra))
    ratio = min(max(active / sum(taken for taken, _ in pairs), 1.0), 1.5)
    w = len(pairs) / (len(pairs) + OVERHEAD_SHRINK)
    return (1 - w) * USUAL_OVERHEAD + w * ratio


def correction(s: Session) -> float:
    """How your recent focused answers compared with the model's predictions
    for them (see timemodel.PaceCorrection)."""
    recent = s.answers[-2 * PaceCorrection.WINDOW :]
    return PaceCorrection.from_pairs((a.taken, a.pred_s) for a in recent if a.pred_s and a.taken > 0).factor()


class Pace:
    """Both, kept: one card's estimates ask several times."""

    def __init__(self) -> None:
        self._now: tuple | None = None
        self._sitting: tuple | None = None
        self._factor: tuple | None = None

    def terms(self, s: Session, now: float) -> dict:
        """The model's terms every card of the sitting shares (TimeModel.expected_seconds)."""
        key = (s.stamp, now)
        if self._now is None or self._now[0] != key:
            if self._sitting is None or self._sitting[0] != s.stamp:
                self._sitting = (s.stamp, *sitting(s))
            _, pace, began = self._sitting
            if not s.answers or now - s.answers[-1].at > SITTING_BREAK:
                pace, began = [], now
            minutes = (now - began) / 60.0
            self._now = (key, {"pace_vals": pace, "sitting_min": minutes, "hour": hour_of(now)})
        return self._now[1]

    def factor(self, s: Session) -> float:
        """What the model's seconds are multiplied by: the overhead and the correction."""
        if self._factor is None or self._factor[0] != s.stamp:
            self._factor = (s.stamp, overhead(s) * correction(s))
        return self._factor[1]
