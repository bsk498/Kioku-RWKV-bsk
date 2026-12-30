"""Phone › Live Usage: what the top bar's readout and its drop-down show, then graphs and figures of what Kioku costs
the phone.

The page is built from rows (ui/cards.py, or settings/rows.py for the web page); it asks for a reading every 2 s only
while it is on screen (_Live).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from aqt.qt import QEvent, QObject

from ..core import guard
from . import charts, choices, figures, readings, threads
from .monitor import Monitor, monitor


def build(page: Any, phone: Any) -> None:
    """phone: Phone's settings, which makes the rows of a setting."""
    _settings(page, phone)
    redraws = [_now(page), _where(page), _hours(page), _stats(page)]

    def redraw() -> None:
        for part in redraws:
            part(monitor)

    target = getattr(page, "outer", None) or page.scroll
    page._kc_live = target.kc_live = _Live(target, redraw)


class _Live(QObject):
    """Readings every 2 s while the page shows; it is drawn again after each."""

    def __init__(self, scroll: Any, redraw: Callable[[], None]) -> None:
        super().__init__(scroll)
        self.redraw = redraw
        self.watching = False
        scroll.installEventFilter(self)

    def shown(self, on: bool) -> None:
        """(settings/webprefs too, whose web page stands for the widgets')"""
        if on == self.watching:
            return
        self.watching = on
        if on:
            monitor.watch(self.redraw, details=True)
            self.redraw()
        else:
            monitor.unwatch(self.redraw)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        kind = event.type()
        if kind in (QEvent.Type.Show, QEvent.Type.Hide):
            self.shown(kind == QEvent.Type.Show)
        return False


# --- the settings -------------------------------------------------------------------------------


def _settings(page: Any, phone: Any) -> None:
    readout = page.section("Top Bar")
    for key, name in choices.BAR_KEYS.items():
        phone.choice(readout, key, f"{name} Figure", choices.BAR_CHOICES)
    offer(phone.widgets)
    phone.choice(readout, "usage_every", "Refresh", choices.EVERY)
    phone.switch(readout, "usage_pill", "Show as a Pill")
    pop = page.section("Drop-Down Shows")
    phone.switch(pop, "pop_summary", "Figures")
    for key, name in charts.POP_CHARTS:
        phone.switch(pop, key, f"{name} Graph")
    page.note(
        "Tap the figure in the top bar to open its drop-down. Battery use is an estimate from your last "
        "session until this one is measured."
    )


def offer(rows: dict[str, Any]) -> None:
    """Each of the readout's rows offers what the other two don't show (asked for again after a change of one)."""
    for key in choices.BAR_KEYS:
        row = rows.get(key)
        if hasattr(row, "options"):  # (a row of the web page or a widget; not a combo box)
            row.options = choices.offered(key)


# --- the readings -------------------------------------------------------------------------------
# Each part adds its rows and returns what fills them in after a reading.

Redraw = Callable[[Monitor], None]


def _graphs(card: Any, made: list[charts.Chart]) -> Redraw:
    """Graphs one under another. No line between them: each ends in its own bottom hairline, and the card's 8 px under
    it would make a pair."""
    for chart in made:
        card._add(chart)
        if card._last_sep is not None:
            card._last_sep.hide()

    def redraw(_m: Monitor) -> None:
        for chart in made:
            chart.refresh()

    return redraw


def _now(page: Any) -> Redraw:
    card = page.section("Now (last 3 minutes)")
    redraw = _graphs(card, [charts.cpu(monitor, "CPU (100% = one core busy)"), charts.memory(monitor, "Memory")])
    page.note("Kioku's own use, read every 2 seconds while this page is open. A short spike after each answer is RWKV.")
    return redraw


def _where(page: Any) -> Redraw:
    """A row for each kind of thread, busiest first. A kind seen keeps its row while the page is open, at 0% when idle,
    so that the page doesn't grow and shrink under the finger as kinds come and go every 2 s."""
    card = page.section("Where the CPU Goes")
    rows = [card.figure("") for _kind in threads.KINDS]
    rows[0].set("Collecting…", "", True)
    for row in rows[1:]:
        row.setVisible(False)
    seen: list[str] = []

    def redraw(m: Monitor) -> None:
        shares = dict(m.threads)
        seen.extend(kind for kind in shares if kind not in seen)
        if not seen:
            rows[0].set("Not available on this device" if len(m.fast) > 2 else "Collecting…", "", True)
            return
        for row, kind in zip(rows, sorted(seen, key=lambda kind: -shares.get(kind, 0.0))):
            row.set(kind, f"{shares.get(kind, 0.0):.0f}%", False)
            row.setVisible(True)

    return redraw


def _hours(page: Any) -> Redraw:
    card = page.section("Last 2 Hours (each minute)")
    return _graphs(
        card,
        [
            charts.cpu_hours(monitor, "CPU"),
            charts.level(monitor, "Battery"),
            charts.drain(monitor, "Battery Use (% per hour)"),
            charts.heat(monitor, "Heat (Normal to Critical)"),
            charts.memory_hours(monitor, "Memory"),
        ],
    )


def _stats(page: Any) -> Redraw:
    card = page.section("Battery and Heat")
    names = ("Battery Use", "Time Left", "Level", "Low Power Mode", "Heat", "Memory", "This Session")
    rows = {name: card.info(name, "–") for name in names}

    def redraw(m: Monitor) -> None:
        for name, text in _said(m).items():
            rows[name].setText(text)

    return redraw


def _said(m: Monitor) -> dict[str, str]:
    last = m.latest
    use = drain, measured = m.drain_estimate()
    left = figures.time_left(m, use)
    if last is not None and last.charging:
        rate = "Charging"
        left = "Charging"
    else:
        rate = "Not enough data yet"
        if drain is not None:
            rate = f"{drain:.1f}% per hour" + ("" if measured else " (estimate)")
    low = "–" if last is None or last.level is None else "On" if last.low else "Off"
    used, up = readings.cpu_seconds() - m.cpu_start, time.time() - m.started
    return {
        "Battery Use": rate,
        "Time Left": left or "Not enough data yet",
        "Level": figures.pct(figures.level(last)),
        "Low Power Mode": low,
        "Heat": figures.heat(None if last is None else last.thermal),
        "Memory": figures.mb(m.newest("mem")),
        "This Session": f"{used / 60:.1f} CPU min in {up / 60:.0f} min",
    }
