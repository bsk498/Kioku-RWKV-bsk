"""The deck list's RWKV counts are worked out once the deck list is drawn (Phone › General › RWKV Deck List › Counts
After the List Shows, `late_deck_counts`).

Each time the deck list is drawn, the fork scores every deck that RWKV schedules to get its review count (the "…" in
the review column until then): one pass of 0.45 to 0.7 s on two to three cores on the phone. Left to itself it starts
the moment the deck tree comes back, while the main thread is still drawing, and anything there that needs the
collection right then (an add-on's config read, the deck list's own page) waits behind it, 57 to 110 ms at every return
to the deck list; a deck tapped at once opens behind it.

Here the fork's own pass, unchanged, starts once the deck list's page has loaded and 250 ms have passed (1 s at most if
the page doesn't say that it has), so drawing and the first tap come first. When a deck is tapped, or the list drawn
again, in that moment, the earlier pass never starts, which the fork would have cancelled after its first deck anyway.
While Kioku is in the background it waits until Kioku is back in front.

The fork still decides everything else: it checks again that the deck list is showing, waits for a review's re-score
that is still running, and scores the same decks the same way.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import patch
from ..core.state import in_front, watch_front

logger = logging.getLogger(__name__)

MIN_MS = 250  # after the fork asks, at least
STEP_MS = 50  # page not loaded yet: look again
MAX_MS = 1000  # page never said it loaded: start anyway


@dataclass
class _Pass:
    """The fork's pass that waits to be started."""

    start: Callable[[], None] | None = None
    web: Any = None  # the deck list's
    asked: float = 0.0  # time.monotonic() when the fork asked
    held: bool = False  # until Kioku is back in front
    started: int = 0  # passes, since Kioku started
    timer: Any = None


_pass = _Pass()


def _wait(ms: int) -> None:
    from aqt.qt import QTimer, qconnect

    if _pass.timer is None:
        _pass.timer = QTimer()
        _pass.timer.setSingleShot(True)
        qconnect(_pass.timer.timeout, _tick)
    _pass.timer.start(ms)


def defer(start: Callable[[], None], web: Any) -> None:
    """Hold the fork's pass until the deck list, in `web`, is drawn."""
    _pass.start, _pass.web = start, web
    _pass.asked, _pass.held = time.monotonic(), False
    _wait(MIN_MS)


def _tick() -> None:
    if _pass.start is None:
        return
    waited = (time.monotonic() - _pass.asked) * 1000
    if not getattr(_pass.web, "_domDone", True) and waited < MAX_MS:
        _wait(STEP_MS)
    elif not in_front():
        _pass.held = True
    else:
        _start(waited)


def _start(waited: float) -> None:
    start, _pass.start, _pass.held = _pass.start, None, False
    _pass.started += 1
    if _pass.started == 1:
        logger.info("deck list counts: first pass started %d ms after the deck list asked", waited)
    try:
        start()  # type: ignore[misc]
    except Exception:
        logger.exception("deck list counts: the fork's pass")


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive and _pass.held and _pass.start is not None:
        _pass.held, _pass.asked = False, time.monotonic()
        _wait(MIN_MS)  # Kioku's sync on return gets its moment too


def _patch() -> None:
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "run_deck_count_refresh")
    def run_deck_count_refresh(plain: Any, self: Any, refresh: Callable[[], None]) -> None:
        if not on("late_deck_counts") or getattr(self.mw, "state", None) != "deckBrowser":
            return plain(self, refresh)
        defer(lambda: plain(self, refresh), getattr(getattr(self.mw, "deckBrowser", None), "web", None))


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    after_backend("deckcounts", _patch)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
