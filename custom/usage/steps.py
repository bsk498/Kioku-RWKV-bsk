"""How long each step of a review takes, and a review session's report, for Profiling (profiling.py). Imported when that
first goes on."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import aqt

from ..config import on, settings
from ..core import guard, patch
from . import profilelog, readings, screentimes, stalls
from .sampler import Sampler

SLOW_MS = 50

# the RWKV fork's functions that the reviewer calls (aqt.rwkv_scheduler.<name>), timed and otherwise left as they are
RWKV_STEPS = (
    "update_reviewer_scheduling_states",
    "set_answer_rwkv_metadata",
    "record_reviewer_answer",
    "refresh_answered_card_queue_score",
    "prepare_reviewer_queue_order",
    "update_reviewer_queue_intervening_reviews",
    "prepare_reviewer_queue_order_async_work",
    "score_reviewer_queue_order_async_work",
    "install_reviewer_queue_order_async_result",
    "recover_reviewer_queue_state",
    "reviewer_queue_order_refresh_due",
)


@dataclass
class Session:
    """A review, from its first card to leaving it."""

    start: float  # time.monotonic()
    answers: int  # those counted before it
    battery: float | None  # 0 to 1
    thermal: int | None


_steps: dict[str, list[float]] = {}  # each step's times in this session, ms
_session: Session | None = None
_sampler: Sampler | None = None
_answers = 0  # since Kioku started (the scheduler's own count starts again when a sync reloads the collection)


# --- the steps ----------------------------------------------------------------------------------


def _timer(step: str, sides: bool) -> Callable[..., Any]:
    """What goes around a step. sides: the log says whether it ran on the main thread."""

    def run(plain: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        if not on("profiling"):
            return plain(*args, **kwargs)
        start = time.perf_counter()
        try:
            return plain(*args, **kwargs)
        finally:
            ms = (time.perf_counter() - start) * 1000
            name = step
            if sides:
                name += " (main)" if threading.current_thread() is threading.main_thread() else " (background)"
            _steps.setdefault(name, []).append(ms)
            if ms >= SLOW_MS:
                profilelog.write(f"slow {name}: {ms:.0f} ms")

    return run


def _time(owner: Any, name: str, step: str, sides: bool = False) -> None:
    if callable(getattr(owner, name, None)):
        patch.around(owner, name)(_timer(step, sides))


def _time_steps() -> None:
    from aqt.deckbrowser import DeckBrowser
    from aqt.overview import Overview
    from aqt.reviewer import Reviewer

    # (not _showEaseButtons: with a timer around it review/together.py takes the kit for an add-on that changed the
    # drawing, and the answer buttons are made twice for every card. pace.py has their time)
    for name in ("_answerCard", "nextCard", "_showQuestion", "_showAnswer"):
        _time(Reviewer, name, f"Reviewer.{name}")
    _time(DeckBrowser, "refresh", "DeckBrowser.refresh")
    _time(Overview, "refresh", "Overview.refresh")


def _time_rwkv() -> None:
    from anki.decks import DeckManager

    # read from the engine and decoded from JSON at each call; the fork reads a card's deck options several times
    _time(DeckManager, "config_dict_for_deck_id", "rwkv.deck options read", sides=True)
    import aqt.rwkv_scheduler as rwkv

    for name in RWKV_STEPS:
        _time(rwkv, name, f"rwkv.{name}", sides=True)


# --- a review session ---------------------------------------------------------------------------


def _on_state(new: str, old: str) -> None:
    global _session
    if not on("profiling"):
        _session = None
    elif new == "review" and old != "review":
        _begin()
    elif old == "review" and new != "review" and _session is not None:
        session, _session = _session, None
        for line in _report(session):
            profilelog.write(line)


def _begin() -> None:
    global _session
    _session = Session(time.monotonic(), _answers, readings.battery().level, readings.thermal())
    profilelog.write(f"review started: settings {settings()}")
    _steps.clear()
    stalls.clear()
    _sampling(False)
    _sampling(True)  # this session's samples only
    aqt.mw.progress.single_shot(1500, lambda: profilelog.write(_bar_heights()), False)


def _bar_heights() -> str:
    mw = aqt.mw
    try:
        menu = mw.form.menubar.height() if mw.form.menubar.isVisible() else 0
        return (
            f"menu row {menu} px, top bar {mw.toolbarWeb.height()} px, "
            f"bottom bar {mw.bottomWeb.height()} px, card {mw.web.height()} px"
        )
    except Exception:
        return "bar heights unavailable"


def _report(session: Session) -> list[str]:
    from ..decks import inplace

    lines = [_summary(session)]
    lines += [f"{name}: {_spread(times)}" for name, times in screentimes.taken.items()]
    lines.append(f"deck list and deck pages: {inplace.status()}")
    if _sampler is not None:
        lines += _sampler.report()
    return lines + stalls.report()


def _summary(session: Session) -> str:
    cards, minutes = _answers - session.answers, (time.monotonic() - session.start) / 60
    battery, level = "", readings.battery().level
    if session.battery is not None and level is not None:
        used = (session.battery - level) * 100
        battery = f", battery {session.battery * 100:.0f}% → {level * 100:.0f}% ({used:.0f} points"
        battery += f", {used / cards * 100:.1f} per 100 cards)" if cards > 0 else ")"
    parts = [
        f"review ended: {cards} cards in {minutes:.1f} min{battery}",
        f"thermal {session.thermal} → {readings.thermal()}",
        *(f"{name} {_spread(times)} total={sum(times) / 1000:.1f} s" for name, times in sorted(_steps.items())),
    ]
    return "; ".join(parts)


def _spread(times: list[float]) -> str:
    import statistics  # (12 ms of every start, for this line)

    return f"n={len(times)} median={statistics.median(times):.0f} ms max={max(times):.0f} ms"


def _answered(*_args: Any) -> None:
    global _answers
    _answers += 1


# --- on and off ---------------------------------------------------------------------------------


def _sampling(want: bool) -> None:
    global _sampler
    if want and _sampler is None:
        _sampler = Sampler(lambda: _answers)
        _sampler.start()
    elif not want and _sampler is not None:
        _sampler.stop.set()
        _sampler = None


def apply(want: bool) -> None:
    """Profiling switched on or off."""
    _sampling(want)
    stalls.watch(want)


def start() -> None:
    """The timers and the hooks go in, once: they stay, and ask whether Profiling is on."""
    from aqt import gui_hooks

    from ..core.start import after_backend

    for part in (_time_steps, _time_rwkv, stalls.time_backend):
        after_backend("profiling", part)
    gui_hooks.state_did_change.append(_on_state)
    gui_hooks.reviewer_did_answer_card.append(_answered)
    screentimes.install()
    guard.wrap_hooks()
