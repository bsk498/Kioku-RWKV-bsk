"""Where the heat comes from, while Profiling is on: a thread that looks every 2 s at which code each of Kioku's threads
is in, and writes a line a minute with the CPU (of the app's own processes, not the web pages'), the phone's heat, the
cards answered, the screen and the busiest threads."""

from __future__ import annotations

import collections
import sys
import threading
import time
from collections.abc import Callable
from typing import Any, NamedTuple

import aqt

from ..core import guard
from . import profilelog, readings, threads

SAMPLE_SECONDS = 2.0
MINUTE_SAMPLES = 30

IDLE = "idle"
IDLE_FILES = ("threading", "queue", "selectors", "socket", "concurrent", "time")
IDLE_CALLS = {
    "wait",
    "acquire",
    "sleep",
    "select",
    "poll",
    "get",
    "_wait_for_tstate_lock",
    "accept",
    "recv",
    "read",
    "readline",
    "join",
    "kqueue",
    "control",
}


def short(filename: str) -> str:
    """aqt/rwkv_scheduler, addons21/rt_rwkv/__init__, …"""
    parts = filename.replace("\\", "/").split("/")
    parts = parts[parts.index("addons21") :] if "addons21" in parts else parts[-2:]
    return "/".join(parts).removesuffix(".py")


def place(frame: Any) -> str:
    return f"{short(frame.f_code.co_filename)}:{frame.f_code.co_name}"


def where(frame: Any) -> str:
    """Where a thread is: its innermost Python function, and the nearest caller that is an add-on's or RWKV's."""
    code = frame.f_code
    if code.co_name in IDLE_CALLS and any(name in code.co_filename for name in IDLE_FILES):
        return IDLE
    here, caller = place(frame), frame.f_back
    while caller is not None:
        filename = caller.f_code.co_filename
        if "addons21" in filename or "rwkv" in filename:
            via = place(caller)
            return here if via == here else f"{here} ← {via}"
        caller = caller.f_back
    return here


class _Reading(NamedTuple):
    at: float
    cpu: float  # seconds so far
    thermal: int | None
    answers: int
    threads: threads.Times | None


class Sampler(threading.Thread):
    def __init__(self, answers: Callable[[], int]) -> None:
        super().__init__(name="kc-profiler", daemon=True)
        self.answers = answers  # the cards answered so far
        self.stop = threading.Event()
        self.counts: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
        self.shares: list[float] = []  # each minute's CPU, % of one core
        self.heat: list[str] = []  # its changes
        self.first = self.last = self._reading()

    def _reading(self) -> _Reading:
        return _Reading(time.monotonic(), readings.cpu_seconds(), readings.thermal(), self.answers(), threads.times())

    def run(self) -> None:
        samples = 0
        while not self.stop.wait(SAMPLE_SECONDS):
            self._sample()
            samples += 1
            if samples % MINUTE_SAMPLES == 0:
                self._minute()

    @guard.safe()
    def _sample(self) -> None:
        names = {t.ident: t.name for t in threading.enumerate()}
        for ident, frame in sys._current_frames().items():
            if ident != self.ident:
                self.counts[names.get(ident, f"thread {ident}")][where(frame)] += 1

    @guard.safe()
    def _minute(self) -> None:
        before, now = self.last, self._reading()
        self.last = now
        seconds = max(0.001, now.at - before.at)
        minute, share = (now.at - self.first.at) / 60, (now.cpu - before.cpu) / seconds * 100
        self.shares.append(share)
        heat = _heat(now.thermal)
        if now.thermal != before.thermal:
            self.heat.append(f"{_heat(before.thermal)} → {heat} at {minute:.0f} min")
        level = readings.battery().level
        battery = "" if level is None else f", battery {level * 100:.0f}%"
        busy = _shares(before, now, 4)
        profilelog.write(
            f"minute {minute:.0f}: CPU {share:.0f}% of one core, thermal {heat}, {now.answers - before.answers} cards, "
            f"screen {getattr(aqt.mw, 'state', '?')}{battery}" + (f" | {busy}" if busy else "")
        )

    def report(self) -> list[str]:
        lines = []
        if self.shares:
            average, most = sum(self.shares) / len(self.shares), max(self.shares)
            lines.append(f"CPU {average:.0f}% of one core on average, {most:.0f}% in the busiest minute")
        if self.heat:
            lines.append("thermal " + ", ".join(self.heat))
        if busy := _shares(self.first, self.last, 8):
            lines.append(f"CPU by thread (% of one core): {busy}")
        lines.append(
            "where each Python thread was, sampled every 2 s (a wait inside a native "
            "call counts as being in the function that made it):"
        )
        busy_first = sorted(self.counts.items(), key=lambda kv: kv[1][IDLE] - kv[1].total())
        for thread, counted in busy_first:
            top = [(place_, n) for place_, n in counted.most_common() if place_ != IDLE][:6]
            if top:
                lines.append(f"  {thread}: " + "; ".join(f"{n * 100 // counted.total()}% {at}" for at, n in top))
        return lines


def _heat(thermal: int | None) -> Any:
    return readings.HEAT_LOGGED.get(thermal, thermal)


def _shares(before: _Reading, now: _Reading, top: int) -> str:
    """The busiest threads between two readings; "" where iOS doesn't say, or for one reading."""
    if before is now or not before.threads or not now.threads:
        return ""
    found = threads.busiest(before.threads, now.threads, now.at - before.at, top)
    return ", ".join(f"{name} {share:.0f}%" for name, share in found)
