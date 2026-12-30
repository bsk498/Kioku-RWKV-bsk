"""RWKV's own page in Settings (RWKV in Preferences' list, RWKV Details… in the drop-down): how it is, what it
expected of today's reviews and of the last 30 days', and its settings.

What it shows is known as it opens or comes a moment later (rwkvlog.py, rwkvnow.py). Its Calibration row is a page of
its own (rwkvcalib.py). The fork's own window, a web page laid out for a computer that reads the whole review history at
every opening, is the last row, for its files and the charts only it has. This module is loaded when the page is first
opened."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QEvent, QObject, QTimer, qconnect

from ..config import on
from ..core import guard
from ..settings import webprefs
from . import rwkvcalib, rwkvlog, rwkvnow
from .rwkvgraphs import Cards, Days

TITLE = "RWKV"


class Live(QObject):
    """While the page is on the screen: the answers are read as it comes there, how RWKV is each second."""

    def __init__(
        self,
        scroll: Any,
        fill: Callable[[], None],
        read: Callable[[Callable[[], None]], None],
        left: Callable[[], None] = lambda: None,
    ) -> None:
        """read: the page's answers, then what it is given. left: the page went from the screen."""
        super().__init__(scroll)
        self.fill, self.read, self.left = fill, read, left
        self.watching, self.was = False, rwkvnow.changing()
        self.timer = QTimer(self)
        self.timer.setInterval(1000)
        qconnect(self.timer.timeout, self._tick)
        scroll.installEventFilter(self)

    def shown(self, is_on: bool) -> None:
        """(also webprefs, whose page stands for the widgets')"""
        if is_on == self.watching:
            return
        self.watching = is_on
        if is_on:
            self.was = rwkvnow.changing()
            self.fill()
            self.read(self.told)
            self.timer.start()
        else:
            self.timer.stop()
            self.left()

    def told(self) -> None:
        """What was asked for is read."""
        if self.watching:
            self.fill()
            webprefs.again()

    def _tick(self) -> None:
        was, self.was = self.was, rwkvnow.changing()
        if was != self.was:
            self.fill()

    @guard.safe(False)
    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            self.shown(event.type() == QEvent.Type.Show)
        return False


def build(page: Any, phone: Any) -> None:
    """The page's rows (settings_ui makes the page), and what keeps them up to date."""
    percent = rwkvnow.percent
    card = page.section()
    status, size, saved = (card.info(name, "–") for name in ("Status", "Model", "Last Saved"))
    here = card.figure("This Card")

    card = page.section("Today")
    graph = Cards()
    card._add(graph)
    predicted, right, answered = (card.info(name, "–") for name in ("Predicted", "Remembered", "Answered"))
    page.note("A dot is a review, as high as RWKV expected you to remember it. A red ring is one you forgot.")

    card = page.section(f"Last {rwkvlog.DAYS} Days")
    lines = Days()
    card._add(lines)
    predicted_30, right_30 = (card.info(name, "–") for name in ("Predicted", "Remembered"))
    card.nav(rwkvcalib.TITLE, lambda: phone.go(rwkvcalib.TITLE) if phone.nav is not None else open_theirs())
    page.note("The closer the two lines, the better RWKV knows your memory.")

    phone._cores(page)
    card = page.section()
    card.nav("Files and Comparison", open_theirs)
    page.note(
        "Kioku's own RWKV window. It reads your whole review history, so it opens slowly. What RWKV schedules is set "
        "in each deck's options."
    )

    def fill() -> None:
        status.setText(rwkvnow.state()[1])
        size.setText(rwkvnow.model() or "–")
        saved.setText(rwkvnow.saved() or "–")
        p = rwkvnow.this_card()
        here.set("This Card", percent(p))
        here.setVisible(p is not None)
        rows = rwkvlog.cards()
        predicted.setText(percent(rwkvlog.expected(rows)))
        right.setText(percent(rwkvlog.remembered(rows)))
        answered.setText(f"{len(rwkvlog.today()):,}" if rwkvlog.known() else "–")
        month = rwkvlog.days()
        n = sum(r[1] for r in month)
        predicted_30.setText(percent(sum(r[3] for r in month) / n if n else None))
        right_30.setText(percent(sum(r[2] for r in month) / n if n else None))
        graph.update()
        lines.update()

    target = getattr(page, "outer", None) or page.scroll
    page._kc_live = target.kc_live = Live(target, fill, lambda told: rwkvlog.read(told, with_days=True))
    fill()


def open_theirs() -> None:
    """The fork's own window."""
    import aqt

    aqt.mw.rwkv_dashboard.open()


@guard.safe(None)
def open_page() -> None:
    """RWKV's page in Settings, or the fork's window where Settings is Kioku's own."""
    from ..settings import settings_ui

    phone = getattr(settings_ui.open_settings(), "kioku_phone", None) if on("ankimobile") else None
    if phone is None or phone.nav is None:
        open_theirs()
    else:
        phone.go(TITLE)
