"""The drop-down of the top bar's usage readout: the figures, the graphs chosen in Phone › Live Usage › Drop-Down Shows,
and a Settings row, which opens in its place what the bar and the drop-down show.

It is a menu, kept between openings and built again when what it shows, the accent, light or dark or the phone's
orientation changed. The readings every 2 s run only while it is open (monitor.watch). Each figure over a graph is the
readout's own, so the two agree.

It is as wide as its figures need. More than two graphs, or graphs with no room for them under one another, stand side
by side, so that its last row stays in reach at the bottom.
"""

from __future__ import annotations

from typing import Any

import aqt
from aqt.qt import QGridLayout, QLabel, QMenu, QPoint, QTimer, QVBoxLayout, QWidgetAction, qconnect

from ..config import settings, value
from ..core import guard
from ..core.state import is_night
from ..ui import dropdown, look, menupanel, menuplace, menus
from ..ui.graph import SMALL_HEAD
from . import charts, choices, figures
from .monitor import monitor

WIDTH = 216  # with one graph across
CHART_H = 28  # a graph's own height here (Live Usage's: 96)
STACKED = 2  # graphs under one another; with more, side by side
LEAST = 150  # a graph is never narrower
AROUND = 50  # what a menu's own edges and shadow add to its width
FOOT = 64  # the Settings row and the panel's own ends
FIGURES_H = 84  # what the figures take

_menu: list[Any] = [None]  # the drop-down kept
_at: list[QPoint | None] = [None]  # where it opened: its lists of settings open there


# --- its settings -------------------------------------------------------------------------------


def _set(key: str, val: Any) -> None:
    from ..settings import undo

    undo.change({key: val}, "Live Usage")


def _open_page() -> None:
    from ..settings import settings_ui

    settings_ui.open_page("Live Usage")


def rows() -> list[Any]:
    """The Settings list: the same settings as Phone › Live Usage."""
    now = settings()

    def pick(key: str, k: str) -> None:  # (the list stays, for the next figure)
        _set(key, k)
        settings_list()

    def figure(key: str, name: str) -> Any:
        chosen = now.get(key) or ""
        return (
            f"{name}: {choices.BAR_CHOICES.get(chosen, 'None').removesuffix(' Today')}",
            [(text, lambda k=k: pick(key, k), k == chosen) for k, text in choices.offered(key).items()],
        )

    every = str(now.get("usage_every") or "")
    return [
        *(figure(key, name) for key, name in choices.BAR_KEYS.items()),
        None,
        ("Refresh", [(text, lambda k=k: _set("usage_every", k), k == every) for k, text in choices.EVERY.items()]),
        ("Drop-Down Shows", shows()),
        None,
        ("Live Usage…", _open_page),
    ]


def shows() -> list[Any]:
    now = settings()

    def flip(key: str) -> None:  # (the list stays, for the next one)
        _set(key, not now.get(key))
        menus.show(aqt.mw, shows(), _at[0], settings_list, title="Drop-Down Shows")

    offered = {"pop_summary": "Figures", **{key: f"{name} Graph" for key, name in charts.POP_CHARTS}}
    return [(name, lambda k=key: flip(k), bool(now.get(key))) for key, name in offered.items()]


@guard.safe()
def settings_list() -> None:
    if _at[0] is not None:
        menus.show(aqt.mw, rows(), _at[0], show, title="Settings")


# --- its size -----------------------------------------------------------------------------------


def _room() -> tuple[int, int]:
    """The width and height there is for the drop-down's own part: below the top bar, over its last row."""
    safe = menuplace.safe_rect()
    try:
        bar = aqt.mw.toolbarWeb
        top = bar.mapToGlobal(bar.rect().bottomLeft()).y() + 4
    except Exception:
        top = safe.top()
    wide = min(safe.width() - 16, aqt.mw.screen().geometry().width() - AROUND)  # (Qt cuts a menu at the screen's width)
    return wide, safe.bottom() - max(top, safe.top()) - FOOT


def columns(graphs: int, wide: int, high: int, figures_h: int) -> int:
    """How many graphs stand side by side: one, two when there are more than STACKED, and as many as it takes for the
    room's height, less what the figures take of it, if they fit its width."""
    each = CHART_H + SMALL_HEAD
    most = max(1, min(graphs, wide // LEAST))
    for n in range(1, most + 1):
        if figures_h + -(-graphs // n) * each <= high and (n > 1 or graphs <= STACKED):
            return n
    return most


# --- the drop-down ------------------------------------------------------------------------------


def _chosen() -> tuple[str, ...]:
    """What the drop-down shows, and the looks it is built for."""
    from ..bars import accent

    shown = [key for key in ("pop_summary", *(key for key, _name in charts.POP_CHARTS)) if value(key)]
    return (*shown, *(["pill"] if choices.pill() else []), accent.name())


class DropDown(QMenu):
    def __init__(self, parent: Any) -> None:
        super().__init__(parent)
        self.setProperty("kcSmall", True)  # (as narrow as the graphs)
        menupanel.dress(self)
        self.chosen = _chosen()
        self.room = _room()
        self.watching = False
        self.tiles: dropdown.Tiles | None = None  # the figures, with the readout as a capsule
        self.words: QLabel | None = None  # else in two lines
        graphs = [key for key, _name in charts.POP_CHARTS if key in self.chosen]
        with_figures = "pop_summary" in self.chosen
        self.across = columns(len(graphs), *self.room, FIGURES_H if with_figures else 0)

        holder = dropdown.Holder()
        box = QVBoxLayout(holder)
        box.setContentsMargins(0, 4, 0, 2)
        box.setSpacing(0)
        self.wide = self._add_figures(box) if with_figures else self._width()
        holder.setFixedWidth(self.wide)
        self.charts = self._add_charts(box, graphs)

        act = QWidgetAction(self)
        act.setDefaultWidget(holder)
        self.addAction(act)
        self.addSeparator()
        self.addAction("Settings\t›", lambda: QTimer.singleShot(0, settings_list))  # (once this has closed)
        qconnect(self.aboutToShow, self._shown)
        qconnect(self.aboutToHide, self._hidden)

    def _width(self, needed: int = 0) -> int:
        most = self.room[0]
        return min(most, max(self.across * min(WIDTH, most // self.across), needed))

    def _add_figures(self, box: QVBoxLayout) -> int:
        """Returns the width the drop-down takes with them."""
        if choices.pill():
            self.tiles = dropdown.Tiles(3 if self.across > 1 else 2)
            self.tiles.fill(figures.figures(monitor))
            box.addWidget(self.tiles)
            return self._width(self.tiles.needed())
        width = self._width()
        self.words = words = QLabel(figures.summary(monitor))
        words.setObjectName("kcPopFigures")
        words.setContentsMargins(18, 6, 12, 6)
        words.setWordWrap(True)
        words.setStyleSheet(f"font-size: 13px; color: {look.palette(is_night())['fg']};")
        words.ensurePolished()  # (measured in its own size of text)
        words.setFixedSize(width, words.heightForWidth(width))
        box.addWidget(words)
        return width

    def _add_charts(self, box: QVBoxLayout, graphs: list[str]) -> list[charts.Chart]:
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)
        box.addLayout(grid)
        made = []
        for i, key in enumerate(graphs):
            chart = charts.pop_chart(key, monitor)
            chart.compact(CHART_H)
            chart.setObjectName("kcPopChart")
            chart.inset = 18  # in line with the Settings row's text and the line above it
            chart.panel = True
            chart.setFixedWidth(self.wide // self.across)
            grid.addWidget(chart, *divmod(i, self.across))
            made.append(chart)
        grid.setColumnStretch(self.across, 1)
        return made

    def fits(self) -> bool:
        """Still right to open again: nothing else to show, the phone not turned, no longer words in the figures."""
        if self.chosen != _chosen() or self.room != _room():
            return False
        if self.tiles is not None:
            self.tiles.fill(figures.figures(monitor))
            return min(self.tiles.needed(), self.room[0]) <= self.wide
        return self.words is None or self.words.heightForWidth(self.wide) <= self.words.height()

    def redraw(self) -> None:
        """After a reading. (Once the drop-down is deleted this raises RuntimeError, and the monitor stops calling
        it.)"""
        if self.tiles is not None:
            self.tiles.fill(figures.figures(monitor))
        if self.words is not None:
            text = figures.summary(monitor)
            if self.words.text() != text:
                self.words.setText(text)
        for chart in self.charts:
            chart.refresh()

    def _shown(self) -> None:
        if not self.watching:
            self.watching = True
            monitor.watch(self.redraw)
            self.redraw()

    def _hidden(self) -> None:
        if self.watching:
            self.watching = False
            monitor.unwatch(self.redraw)


def _kept() -> DropDown:
    """The drop-down as it is wanted now."""
    monitor.with_heat(monitor.fast[-1] if monitor.fast else None)  # (before the figures are measured)
    if _menu[0] is not None and not _menu[0].fits():
        dropdown.drop(_menu)
    if _menu[0] is None:
        _menu[0] = DropDown(aqt.mw)
    return _menu[0]


@guard.safe()
def show() -> None:
    """The readout was tapped: the drop-down under it."""

    def opened(at: QPoint) -> None:
        _at[0] = at

    if aqt.mw is not None:
        dropdown.under("kc-usage", _kept, opened)


def theme_changed() -> None:
    """The panel is styled once: built again for the other theme."""
    dropdown.drop(_menu)
