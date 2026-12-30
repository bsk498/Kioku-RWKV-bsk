"""How long the next card takes: from an answer's press until it is saved, the card handed to the page and
drawn, and how long the fork's refresh of the queue's counts takes. The dashboard's "Card load time" and the
bar's Load and Refresh fields show them.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from .session import Session

LONGEST_LOAD_MS = 60_000  # more is an interruption, not a load
LONGEST_REFRESH_MS = 120_000


class _Step:
    """One answer press and the card after it."""

    def __init__(self, pressed: float):
        self.pressed = pressed
        self.token = ""  # which card the page reports as drawn
        self.ms: dict[str, float] = {}  # as the session keeps it: save, show, addon, paint

    def now(self) -> float:
        return round(1000 * (time.perf_counter() - self.pressed), 1)

    @property
    def shown(self) -> bool:
        return "show" in self.ms


class LoadTimes:
    def __init__(self, session: Callable[[], Session]):
        self._session = session  # the current one
        self.pressed_at: float | None = None  # an answer whose next card isn't shown yet
        self._step: _Step | None = None
        self._refresh_started: float | None = None

    def pressed(self) -> None:
        self._file()
        self.pressed_at = time.perf_counter()
        self._step = _Step(self.pressed_at)

    def saved(self) -> None:
        if self._step is not None:
            self._step.ms.setdefault("save", self._step.now())

    def card_shown(self, cid: int) -> float | None:
        """The next card goes to the page: its load time, if it came after an answer."""
        if self.pressed_at is None:
            return None
        took = 1000 * (time.perf_counter() - self.pressed_at)
        self.pressed_at = None
        if took >= LONGEST_LOAD_MS:
            return None
        loads = self._session().loads
        loads.append(round(took, 1))
        if self._step is not None:
            self._step.ms["show"] = loads[-1]
            self._step.token = f"{cid}-{len(loads)}"
        return loads[-1]

    def add_own(self, ms: float) -> None:
        """This add-on's own share of it."""
        if self._step is not None and self._step.shown:
            self._step.ms["addon"] = round(self._step.ms.get("addon", 0.0) + ms, 1)

    def paint_token(self) -> str | None:
        """What the page reports back once the card is drawn (None: nothing to wait for)."""
        return self._step.token if self._step is not None and self._step.shown else None

    def painted(self, token: str) -> None:
        if self._step is not None and self._step.shown and self._step.token == token:
            self._step.ms["paint"] = self._step.now()
            self._file()

    def left_review(self) -> None:
        """No next card: the time until the next visit's first one is not a load time."""
        self.pressed_at = None
        self._file()

    def _file(self) -> None:
        step, self._step = self._step, None
        if step is not None and step.shown:
            self._session().stages.append(step.ms)

    # --- the fork's refresh of the queue's counts ---
    def refresh_started(self) -> None:
        self._refresh_started = time.perf_counter()

    def refresh_finished(self) -> None:
        if self._refresh_started is None:
            return
        ms = 1000 * (time.perf_counter() - self._refresh_started)
        self._refresh_started = None
        if ms < LONGEST_REFRESH_MS:
            self._session().refreshes.append(round(ms, 1))
