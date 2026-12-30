"""Live usage: readings of what Kioku costs the phone, for Phone › Live Usage, the top bar's readout and its drop-down.

Kept small on purpose. Nothing runs in the background; in front there are

- a reading a minute (`monitor`) for the last two hours' graphs;
- one every 2 s while Live Usage or the drop-down is on screen, for their "Now" graphs;
- one every 5 s (`usage_every`) while the readout shows something that changes.

A reading takes only what somebody shows: the processor time and the memory always (a system call each); the battery and
the heat, which go through Objective-C, for the minute's reading, a graph on screen or a readout that has them; each
thread's time for Live Usage alone.
"""

from __future__ import annotations

import collections
import logging
import time
from collections.abc import Callable
from typing import Any

from aqt.qt import QTimer

from ..config import on, value
from ..core import guard
from ..core.state import in_front, watch_front
from . import choices, drain, readings, threads
from .readings import Sample

logger = logging.getLogger(__name__)

FAST_MS = 2000  # the live page
MINUTE_MS = 60_000
FAST_KEEP = 90  # 3 minutes of 2 s readings
FAST_ROOM = 180  # as many when the readout is read each second
MINUTE_KEEP = 120  # 2 hours

Listener = Callable[[], None]


class Monitor:
    def __init__(self) -> None:
        self.fast: collections.deque[Sample] = collections.deque(maxlen=FAST_ROOM)
        self.minutes: collections.deque[Sample] = collections.deque(maxlen=MINUTE_KEEP)
        self.threads: list[tuple[str, float]] = []  # (kind of thread, % of one core), busiest first
        self.started = time.time()
        self.cpu_start = readings.cpu_seconds()
        self.listeners: list[Listener] = []  # called after each fast reading
        self.watching: dict[Listener, bool] = {}  # what is on screen: its redraw, whether it shows the threads
        self._last: dict[str, tuple[float, float]] = {}  # "fast" or "minute": (when, processor seconds)
        self._thread_last: tuple[float, threads.Times | None] | None = None
        self._timers: dict[str, QTimer] = {}

    @property
    def watchers(self) -> int:
        """Live pages and drop-downs on screen."""
        return len(self.watching)

    @property
    def latest(self) -> Sample | None:
        return self.fast[-1] if self.fast else self.minutes[-1] if self.minutes else None

    # a reading ----------------------------------------------------------------------------------

    def sample(self, stream: str) -> Sample:
        """A reading for a stream, "fast" or "minute", of what is shown. (What isn't asked for keeps its last value, the
        battery, or is None, the heat.)"""
        wanted = choices.shown()
        graphs = stream == "minute" or bool(self.watching)
        battery = readings.battery(fresh=graphs or not choices.BATTERY_FIGURES.isdisjoint(wanted))
        s = Sample(
            time.time(),
            self._cpu_share(stream),
            readings.memory_mb(),
            battery.level,
            battery.charging,
            battery.low,
            readings.thermal() if graphs or "heat" in wanted else None,
        )
        (self.minutes if stream == "minute" else self.fast).append(s)
        if stream == "fast" and self._threads_shown():
            self._read_threads()
        return s

    def _cpu_share(self, stream: str) -> float | None:
        """% of one core since this stream's last reading."""
        now, cpu = time.monotonic(), readings.cpu_seconds()
        last = self._last.get(stream)
        self._last[stream] = (now, cpu)
        if last is None or now - last[0] < 0.2:
            return None
        return max(0.0, (cpu - last[1]) / (now - last[0]) * 100)

    def _threads_shown(self) -> bool:
        return any(self.watching.values())

    def _read_threads(self) -> None:
        now, times = time.monotonic(), threads.times()
        if self._thread_last is not None and times is not None:
            self.threads = threads.groups(self._thread_last[1], times, now - self._thread_last[0])
        self._thread_last = (now, times)

    def restart(self, active: bool) -> None:
        """Kioku came to the front (active) or left it: no average across the time away. The count starts again as it
        comes back, so that the first reading after has a figure."""
        self._last.clear()
        self._thread_last = None
        if not active:
            return
        now, cpu = time.monotonic(), readings.cpu_seconds()
        self._last.update(fast=(now, cpu), minute=(now, cpu))
        # (the level from before would stand as the first one back: what the battery lost meanwhile counted as used
        # here)
        readings.forget_battery()
        if self._threads_shown():
            self._read_threads()

    # figures ------------------------------------------------------------------------------------

    def cpu_average(self, seconds: float) -> float | None:
        since = time.time() - seconds
        found = [s.cpu for s in self.fast if s.t >= since and s.cpu is not None]
        return sum(found) / len(found) if found else None

    def newest(self, field: str) -> Any:
        """The latest fast reading of the memory or the heat, which not every reading takes."""
        return next((v for s in reversed(self.fast) if (v := getattr(s, field)) is not None), None)

    def _levels(self, fast: int = FAST_ROOM) -> list[Sample]:
        """The readings with the battery's level, in order: the minutes', and the last `fast` of the others."""
        found = [s for s in (*self.minutes, *list(self.fast)[-fast:]) if s.level is not None]
        found.sort(key=lambda s: s.t)
        return found

    def drain_per_hour(self) -> float | None:
        """Battery % an hour since it was unplugged, once that can be measured."""
        return drain.per_hour(self._levels())

    def drain_estimate(self) -> drain.Rate:
        """(the battery's use to show, whether it is measured)."""
        return drain.estimate(self._levels(), last_drain())

    def drain_series(self) -> list[tuple[float, float | None]]:
        """Battery % an hour through the last two hours, at each minute's reading and now."""
        return drain.series(self._levels(fast=1))

    # timers -------------------------------------------------------------------------------------

    def schedule(self) -> None:
        """Start or stop each timer for what is wanted now."""
        every = choices.every_ms()
        if self.watching:
            every = min(FAST_MS, every)
        elif not choices.timed():
            every = 0
        front = in_front()
        self._run("minute", MINUTE_MS if front and on("monitor") else 0, self._minute_tick)
        self._run("fast", every if front else 0, self._fast_tick)

    def _run(self, name: str, ms: int, tick: Listener) -> None:
        """This timer every ms; 0: not at all. One that runs at that pace already is left to it."""
        timer = self._timers.get(name)
        if not ms:
            if timer is not None:
                timer.stop()
            return
        if timer is None:
            timer = self._timers[name] = QTimer()
            timer.timeout.connect(tick)
        if not timer.isActive() or timer.interval() != ms:
            timer.start(ms)

    @guard.safe()
    def _minute_tick(self) -> None:
        self.sample("minute")

    @guard.safe()
    def _fast_tick(self) -> None:
        self.sample("fast")
        for listener in list(self.listeners):
            try:
                listener()
            except RuntimeError:  # its page is gone, and no longer on screen
                self.unwatch(listener)
            except Exception:
                logger.exception("live usage listener")

    # what is on screen --------------------------------------------------------------------------

    def listen(self, listener: Listener, wanted: bool = True) -> None:
        """listener() after each fast reading, or no longer. (Readings are taken for it only if it is watching, or the
        readout's.)"""
        if wanted and listener not in self.listeners:
            self.listeners.append(listener)
        elif not wanted and listener in self.listeners:
            self.listeners.remove(listener)

    def watch(self, listener: Listener, details: bool = False) -> None:
        """A page or drop-down came on screen: listener after each reading, at least every 2 s. details: it shows where
        the processor time goes."""
        timer = self._timers.get("fast")
        if timer is None or not timer.isActive():
            # nothing was read: the first figure from now, not the average since a graph was last open
            self._last["fast"] = (time.monotonic(), readings.cpu_seconds())
        self.watching[listener] = details
        self.listen(listener)
        last = self.fast[-1] if self.fast else None
        if last is None or (last.thermal is None and time.time() - last.t >= 1):
            self.sample("fast")  # something to draw now
        else:
            self.with_heat(last)  # (just taken for the readout: no second share of the CPU over a moment)
        if details and self._thread_last is None:
            self._read_threads()  # the first share of threads is one reading away
        self.schedule()

    def with_heat(self, s: Sample | None) -> None:
        """This reading with the heat, if it was taken without."""
        if s is not None and s.thermal is None:
            s.thermal = readings.thermal()

    def unwatch(self, listener: Listener) -> None:
        self.watching.pop(listener, None)
        self.listen(listener, False)
        if not self._threads_shown():
            self._thread_last = None  # no share across the time nothing showed it
        self.schedule()


monitor = Monitor()


def last_drain() -> float | None:
    """The last session's battery use, % an hour (`drain_last`)."""
    kept = value("drain_last")
    return float(kept) if isinstance(kept, (int, float)) and 0 < kept < 200 else None


def _keep_drain() -> None:
    """As Kioku leaves the front: this session's battery use, for the next one's first minutes."""
    from ..config import save

    rate = monitor.drain_per_hour()
    kept = last_drain()
    if rate and (kept is None or abs(rate - kept) >= 0.5):
        save({"drain_last": round(rate, 1)})


@guard.safe()
def _front_changed(_state: Any) -> None:
    active = in_front()
    if not active:
        _keep_drain()
    monitor.restart(active)
    monitor.schedule()


def _start() -> None:
    watch_front(_front_changed)
    monitor.sample("minute")
    monitor.schedule()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)


def apply() -> None:
    """moved: readout.apply"""
    from . import readout

    readout.apply()


def _push_bar() -> None:
    """moved: readout.push"""
    from . import readout

    readout.push()
