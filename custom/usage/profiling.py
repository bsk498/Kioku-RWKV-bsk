"""Profiling: how long the steps of a review take on this phone, and what a session costs (`profiling`, off by default).

While it is on, Documents/kioku-profile.log gets

- a line for each step over 50 ms (steps.py): answering a card, fetching the next one, drawing question and answer, the
  deck list and a deck's page; Python's own time, with the RWKV work that runs there;
- at the end of a review session: cards, minutes, battery, the phone's heat, the median and the slowest of each step;
- how high the top and bottom bars are, to compare layouts;
- how long each change of screen took, from the tap to the first frame (screentimes.py);
- once a minute the CPU, the heat and the busiest threads, and at a session's end which code each thread was in
  (sampler.py);
- each time the main thread was held up, and the slow calls of Anki's engine on it (stalls.py).

None of it is in place, or even imported, until Profiling first goes on: the timers are called about 80 times a card.
Once in, they stay and ask whether it is on. (With All Phone Changes off it is off too.)
"""

from __future__ import annotations

from typing import Any

from ..config import on

_steps: Any = None  # steps.py, once Profiling has been on


def _start() -> None:
    global _steps
    if _steps is None:
        from . import steps

        _steps = steps
        steps.start()


def apply() -> None:
    """Profiling switched on or off."""
    want = on("profiling")
    if want:
        _start()
    if _steps is not None:
        _steps.apply(want)


def _state_will_change(*_args: Any) -> None:
    """With Profiling on from the last time, the timers go in before the first deck list is drawn (the settings can be
    read once the main window exists)."""
    if _steps is None and on("profiling"):
        _start()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.state_will_change.append(_state_will_change)
    gui_hooks.main_window_did_init.append(apply)
