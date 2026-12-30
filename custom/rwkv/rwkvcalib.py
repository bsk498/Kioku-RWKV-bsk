"""Settings › RWKV › Calibration: does what RWKV expects come true?

The reviews are put in groups by what RWKV had expected of them, 5% wide, and each group's share remembered is drawn
over it: on the dashed line RWKV is exact, above it more was remembered than it thought. The predictions are the ones
the fork keeps beside the review log (rwkvlog.py), so nothing is worked out here. The days before today are read once
the page is on the screen, a month at a time and off the main thread; today's reviews are added as they are answered."""

from __future__ import annotations

import logging
import math
from collections.abc import Callable, Iterable
from typing import Any

from aqt.qt import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QPointF, QRectF, Qt, QTimer

from ..core import guard
from . import rwkvlog, rwkvnow
from .rwkvgraphs import REMEMBERED, Graph, _ink, _line

logger = logging.getLogger(__name__)

TITLE = "Calibration"
RANGES = {"7": "Last 7 Days", "30": "Last 30 Days", "90": "Last 90 Days", "365": "Last Year", "0": "All Reviews"}
COUNT = 20  # groups of 5% each
FEWEST = 10  # reviews of a group, for a dot
MONTH = 30 * rwkvlog.DAY_MS
AGAIN_MS = 4000  # after a read that failed

# the reviews of a group: (how many, remembered, the sum of what was expected)
Group = tuple[int, int, float]
NONE: Group = (0, 0, 0.0)

# (materialized: the prediction is looked up once a review, not at each mention)
SQL = f"""with seen as materialized (select r.ease > 1 as ok, EXPECTED as p from revlog r
  where r.id > ? and r.id <= ? and r.type = 1 and r.ease between 1 and 4)
select min({COUNT - 1}, cast(p * {COUNT} as int)) as g, count(), sum(ok), sum(p) from seen group by g"""


def add(a: Group, b: Group) -> Group:
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def total(groups: Iterable[Group]) -> Group:
    out = NONE
    for g in groups:
        out = add(out, g)
    return out


def grouped(rows: Iterable[tuple[bool, float]]) -> list[Group]:
    """Of (remembered, expected)."""
    out = [NONE] * COUNT
    for ok, p in rows:
        at = max(0, min(COUNT - 1, int(p * COUNT)))
        out[at] = add(out[at], (1, int(ok), p))
    return out


def error(groups: list[Group]) -> float | None:
    """How far a group's share remembered is from what was expected of it, by the usual (quadratic) mean."""
    n = total(groups)[0]
    return math.sqrt(sum((ok - p) ** 2 / count for count, ok, p in groups if count) / n) if n else None


def read_groups(col: Any, start: int, days: int, wanted: Callable[[], bool] = lambda: True) -> tuple[list[Group], int]:
    """The reviews of the days before today (start: when it began, ms; days: with today, 0 for all), and how many of
    them RWKV had expected nothing of. A month at a time: what the main thread asks the collection waits for no more
    than that. (wanted: no longer, and the rest is left out)"""
    since = start - (days - 1) * rwkvlog.DAY_MS if days else (col.db.scalar("select min(id) from revlog") or start) - 1
    out, without, until = [NONE] * COUNT, 0, start
    while until > since and wanted():
        rows = rwkvlog.select(col, SQL, max(since, until - MONTH), until)
        for g, n, ok, p in rows:
            if g is None:
                without += n
            else:
                out[max(0, int(g))] = add(out[max(0, int(g))], (int(n), int(ok), float(p)))
        until -= MONTH
    if not total(out)[0]:  # (Remaining Time's own list, where the fork kept nothing)
        out = grouped((ok, p) for second, ok, p in rwkvlog.logged() if since < second * 1000 <= start)
        without = max(0, without - total(out)[0])
    return out, without


def chance(n: int, remembered: float) -> float:
    """How far off chance alone could put a group of n (95%)."""
    return 1.96 * math.sqrt(max(remembered * (1 - remembered), 0.25 / n) / n)


class Curve(Graph):
    """What was remembered (up) of what RWKV expected (across), and under it how many reviews each group has."""

    strip = 30  # px, the bars of the reviews' numbers
    foot = strip + 24

    def __init__(self, groups: Callable[[], list[Group] | None]) -> None:
        self.groups = groups
        self.now: list[Group] = []
        super().__init__("Remembered at Each R", "How much was remembered of what RWKV expected")
        self.chart_h = 176
        self.setFixedHeight(self.sizeHint().height())

    def look(self) -> None:
        self.now = self.groups() or []

    def spots(self) -> list[tuple[int, float, float]]:
        """The groups with enough reviews: (reviews, expected, remembered)."""
        return [(n, p / n, ok / n) for n, ok, p in self.now if n >= FEWEST]

    def values(self) -> list[float]:
        """The dots, how far down chance alone could put them, and where the reviews begin, but for the lowest few."""
        spots = self.spots()
        if not spots:
            return []
        few, least = 0.02 * total(self.now)[0], 0
        while few >= self.now[least][0]:
            few -= self.now[least][0]
            least += 1
        return [least / COUNT + 0.04, *(v for n, e, r in spots for v in (e, max(0.0, r - chance(n, r))))]

    def empty(self) -> str:
        if self.groups() is not None:
            return "Not enough reviews with a prediction yet"
        return "Your reviews couldn't be read" if now.failed else "Reading your reviews…"

    def key(self, p: QPainter, r: QRectF, font: QFont, fg: str, surface: str) -> float:
        if not self.spots():
            return 0
        text = "Exactly as predicted"
        w = QFontMetrics(font).horizontalAdvance(text)
        p.setPen(QColor(fg))
        p.drawText(r, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), text)
        y = r.center().y() + 0.5
        self._dashed(p, fg, QPointF(r.right() - w - 27, y), QPointF(r.right() - w - 7, y))
        return w + 34

    @staticmethod
    def _dashed(p: QPainter, color: str, a: QPointF, b: QPointF) -> None:
        pen = QPen(QColor(color), 1.5)
        pen.setDashPattern([4, 2.7])
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        p.setPen(pen)
        p.drawLine(a, b)

    def x(self, v: float, area: QRectF) -> float:
        return area.left() + area.width() * (max(self.low, min(1.0, v)) - self.low) / max(0.01, 1 - self.low)

    def draw(self, p: QPainter, area: QRectF, surface: str) -> None:
        clear = 28 / max(28.0, area.width())  # (of the lowest figure, which stands in that corner)
        begins = QPointF(area.left() + clear * area.width(), area.bottom() - clear * area.height())
        self._dashed(p, self._sub(), begins, area.topRight())
        dots = [(n, QPointF(self.x(e, area), self.y(r, area)), r) for n, e, r in self.spots()]
        ink = _ink(REMEMBERED)
        above, under = QPainterPath(), []
        for i, (n, at, r) in enumerate(dots):
            off = chance(n, r)
            up = QPointF(at.x(), self.y(r + off, area))
            above.lineTo(up) if i else above.moveTo(up)
            under.append(QPointF(at.x(), self.y(r - off, area)))
        for point in reversed(under):
            above.lineTo(point)
        wash = QColor(ink)
        wash.setAlphaF(0.14)
        p.fillPath(above, wash)
        path = QPainterPath(dots[0][1])
        for _n, at, _r in dots[1:]:
            path.lineTo(at)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(_line(ink, 2))
        p.drawPath(path)
        p.setPen(QPen(QColor(surface), 2))
        p.setBrush(ink)
        for _n, at, _r in dots:
            p.drawEllipse(at, 4.5, 4.5)
        self.ends(p, area, surface)

    def _sub(self) -> str:
        from ..ui import graph

        return str(graph.surface(self.panel)[0]["sub"])

    def under(self, p: QPainter, area: QRectF, color: str) -> None:
        if not self.values():
            return
        base, most = area.bottom() + 10 + self.strip, max(n for n, _ok, _p in self.now)
        fill = QColor(color)
        fill.setAlphaF(0.55)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        for i, (n, _ok, _p) in enumerate(self.now):
            left, right = self.x(i / COUNT, area) + 1, self.x((i + 1) / COUNT, area) - 1
            if n and i / COUNT >= self.low - 0.001:
                tall = max(1.0, self.strip * n / most)
                p.drawRoundedRect(QRectF(left, base - tall, right - left, tall), min(2.0, tall / 2), min(2.0, tall / 2))
        p.setFont(self.small(10))
        p.setPen(QColor(color))
        line = QRectF(area.left(), base + 3, area.width(), 14)
        top = Qt.AlignmentFlag.AlignTop
        lowest, highest, fm = f"{self.low * 100:.0f}%", "100%", p.fontMetrics()
        p.drawText(line, Qt.AlignmentFlag.AlignLeft | top, lowest)
        p.drawText(line, Qt.AlignmentFlag.AlignRight | top, highest)
        side = fm.horizontalAdvance(highest) + 6
        between = line.adjusted(side, 0, -side, 0)
        said = "What RWKV expected, and how many reviews"
        if fm.horizontalAdvance(said) > between.width():
            said = "What RWKV expected"
        said = fm.elidedText(said, Qt.TextElideMode.ElideRight, int(between.width()))
        p.drawText(between, Qt.AlignmentFlag.AlignHCenter | top, said)


class Read:
    """What the page shows: the range chosen, and its reviews."""

    def __init__(self) -> None:
        self.days = 90
        self.col: Any = None  # whose they are
        self.kept: dict[int, tuple[int, list[Group], int]] = {}  # range -> (its today, groups, without a prediction)
        self.asked = 0
        self.failed = False  # the last time

    def _found(self) -> tuple[int, list[Group], int] | None:
        import aqt

        kept = self.kept.get(self.days)
        return kept if kept and self.col is aqt.mw.col and kept[0] == int(rwkvlog.kept.until) else None

    def groups(self) -> list[Group] | None:
        """With today's as they are now. None: not read yet."""
        kept = self._found()
        return [add(a, b) for a, b in zip(kept[1], grouped(rwkvlog.cards()))] if kept else None

    def without(self) -> int:
        kept = self._found()
        return kept[2] + sum(review and p is None for _at, _c, review, _ok, p in rwkvlog.today()) if kept else 0

    @guard.safe(None)
    def read(self, then: Callable[[], None], tries: int = 3) -> None:
        """The range's reviews, once today's are known. Another range asked for meanwhile is the one that is told. A
        read that fails (the collection closed for a full sync) is told too, and tried again a few times."""
        import aqt

        mw = aqt.mw
        self.asked += 1
        self.failed = False
        asked, days = self.asked, self.days

        def wanted() -> bool:
            return asked == self.asked

        def failed() -> None:
            if wanted():
                self.failed = True
                then()
                if tries > 1:
                    QTimer.singleShot(AGAIN_MS, lambda: self.read(then, tries - 1) if wanted() else None)

        def today_read() -> None:
            col = mw.col
            if col is None or not wanted():
                return
            if not rwkvlog.known():
                failed()
                return
            until = int(rwkvlog.kept.until)

            def work() -> tuple[list[Group], int]:
                return read_groups(col, (until - 86400) * 1000, days, wanted)

            def done(future: Any) -> None:
                try:
                    found = future.result()
                except Exception:
                    if mw.col is col:  # (else closed under it)
                        logger.exception("the reviews for RWKV's calibration")
                    failed()
                    return
                if wanted() and mw.col is col:
                    if self.col is not col:  # (another profile's)
                        self.col, self.kept = col, {}
                    self.kept[days] = (until, *found)
                    then()

            mw.taskman.run_in_background(work, done, uses_collection=False)

        if mw.col is None:
            failed()
        else:
            rwkvlog.read(today_read)

    def stop(self) -> None:
        self.asked += 1


now = Read()


def _points(v: float) -> str:
    text = f"{v * 100:+.1f}"
    return f"{text if float(text) else text[1:]} pts".replace("-", "−")


def build(page: Any, _phone: Any) -> None:
    """The page's rows, and what keeps them up to date."""
    from .rwkvlive import Live

    percent = rwkvnow.percent
    card = page.section()
    card.picker("Range", RANGES, str(now.days), None, lambda v: chosen(v))
    curve = Curve(now.groups)
    card._add(curve)
    names = ("Predicted", "Remembered", "Difference", "Average Error", "Reviews", "Without a Prediction")
    predicted, right, gap, off, count, without = (card.info(name, "–") for name in names)
    page.note(
        "On the dashed line RWKV is exact, above it you remember more. The pale band is how far off chance alone could "
        "put it. Files and Comparison can predict older reviews too."
    )
    card = page.section("Remembered by R")
    tenths = [card.info(f"R {10 * i}–{10 * i + 10}%", "–") for i in reversed(range(COUNT // 2))]

    def fill() -> None:
        groups = now.groups()
        n, ok, p = total(groups or [])
        predicted.setText(percent(p / n if n else None))
        right.setText(percent(ok / n if n else None))
        gap.setText(_points((ok - p) / n) if n else "–")
        wrong = error(groups or [])
        off.setText("–" if wrong is None else f"{wrong * 100:.1f} pts")
        count.setText("–" if groups is None else f"{n:,}")
        none = now.without() if groups is not None else 0
        without.setText(f"{none:,}")
        without.setVisible(none > 0)
        for i, row in enumerate(reversed(tenths)):
            n, ok, _p = add(*groups[2 * i : 2 * i + 2]) if groups else NONE
            row.setText(f"{percent(ok / n)} of {n:,}" if n else "–")
            row.setVisible(n > 0 or (groups is None and i == len(tenths) - 1))
        curve.update()

    def chosen(v: str) -> None:
        now.days = int(v)
        fill()
        now.read(live.told)

    target = getattr(page, "outer", None) or page.scroll
    page._kc_live = target.kc_live = live = Live(target, fill, now.read, now.stop)
    fill()
