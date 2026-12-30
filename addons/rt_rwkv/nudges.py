"""The two reminders during a review: studying for a long time without a break (setting break_reminder_minutes), and
answering much slower than usual (slow_pace_warning). Both are off unless asked for.
"""

from __future__ import annotations

import time

from .estimate import Estimator
from .pace import overhead
from .tracker import BREAK_SECONDS, Tracker

PACE_ANSWERS = 10
SLOW = 1.5  # times the expected time
SLOW_AGAIN_SECONDS = 600


class Nudges:
    def __init__(self, tracker: Tracker, est: Estimator):
        self.tracker = tracker
        self.est = est
        self._told_slow_at = 0.0
        self._told_stretch: float | None = None  # when the stretch of study began that was told of

    def after_answer(self, conf: dict) -> None:
        if conf["slow_pace_warning"]:
            self._check_pace()
        if conf["break_reminder_minutes"]:
            self._check_break(conf["break_reminder_minutes"])

    def _check_break(self, minutes: int) -> None:
        """Once per stretch of study with no 5-minute gap."""
        answers = self.tracker.session.answers
        if not answers:
            return
        start = answers[-1].at
        for before, after in zip(reversed(answers[:-1]), reversed(answers)):
            if after.at - after.active - before.at > BREAK_SECONDS:
                break
            start = before.at - before.active
        studied = time.time() - start
        if studied >= minutes * 60 and self._told_stretch != start:
            from aqt.utils import tooltip

            self._told_stretch = start
            tooltip(
                f"You've been studying for {round(studied / 60)} minutes straight. A 5-minute break helps.", period=6000
            )

    def _check_pace(self) -> None:
        s, model = self.tracker.session, self.est.model
        recent = s.answers[-PACE_ANSWERS:]
        if len(recent) < PACE_ANSWERS or model is None or time.time() - self._told_slow_at < SLOW_AGAIN_SECONDS:
            return
        expected = sum(model.expected_seconds(a.kind) for a in recent) * overhead(s)
        actual = sum(s.trimmed_active()[-PACE_ANSWERS:])
        if expected > 0 and actual / expected > SLOW:
            from aqt.utils import tooltip

            self._told_slow_at = time.time()
            tooltip(
                "You're about 50% slower than usual over the last 10 cards. Maybe time for a short break?", period=5000
            )
