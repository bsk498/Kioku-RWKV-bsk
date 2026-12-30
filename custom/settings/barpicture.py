"""The answer bar and the top bar, painted as the settings make them now.

From the settings the bars themselves use (barsettings.live_settings), so a picture can't show a bar that isn't there.
Measures are the page's px; who paints scales them.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QFont, QFontMetricsF, QPainter, QRectF, Qt

from ..bars import barstyle
from ..config import on, value
from ..review import barlayout
from ..review.barlayout import WIDE
from .painting import box, dots, font, lines, night, pencil, text, toned

ABOVE = 28  # the line over the buttons in a capsule of one row (web/review/bottombar.css)
INTERVALS = ("10m", "1d", "4d", "9d")
LABELS = ("Again", "Hard", "Good", "Easy")
TIME = "0:12"
COUNTS = (("12", "bar_new"), ("+", "bar_sub"), ("3", "bar_learn"), ("+", "bar_sub"), ("148", "bar_review"))


def counts_width(size: float, parts: Any = COUNTS) -> float:
    fm = QFontMetricsF(font(size, QFont.Weight.DemiBold))
    return sum(fm.horizontalAdvance(t) for t, _k in parts) + (len(parts) - 1) * 5


def draw_counts(p: QPainter, x: float, r: QRectF, c: dict[str, str], size: float, parts: Any = COUNTS) -> None:
    fm = QFontMetricsF(font(size, QFont.Weight.DemiBold))
    for count, key in parts:
        tw = fm.horizontalAdvance(count)
        text(p, QRectF(x - 2, r.top(), tw + 4, r.height()), count, c[key], size, QFont.Weight.DemiBold)
        x += tw + 5


class AnswerBar:
    """The answer bar on a screen this wide, on its answer side."""

    def __init__(self, live: dict[str, Any], width: float) -> None:
        self.vars, self.classes, self.place = live["vars"], live["classes"], live["place"]
        self.width = width
        self.caps, self.wide = barstyle.capsule(), width >= WIDE
        self.one = self.caps and self.wide  # everything in one row
        self.button, self.under = self.px("btn-h"), max(4.0, self.px("pad"))
        self.strip = 4.0 if self.has("no-strip") else self.px("strip-h")
        # where the counts and the timer are, of those that show
        self.placed = {i: self.place[i][self.wide] for i in ("counts", "timer") if not self.has(f"hide-{i}")}

    def px(self, name: str) -> float:
        return float(str(self.vars["--kc-" + name]).removesuffix("px"))

    def has(self, name: str) -> bool:
        return bool(self.classes.get("kc-" + name))

    @property
    def height(self) -> float:
        """With the space under it."""
        if not self.caps:
            return self.strip + self.button + self.under
        if self.wide:
            return 5 + self.under + self.button + 12 + (ABOVE if "above" in self.placed.values() else 0)
        return 5 + self.under + 3 + self.strip + self.button + 8

    def paint(self, p: QPainter, x: float, y: float, c: dict[str, str]) -> None:
        inner = self._ground(p, x, y, c)
        if self.one:
            line = QRectF(inner.left(), inner.bottom() - self.button, inner.width(), self.button)
        else:
            line = QRectF(inner.left(), inner.top(), inner.width(), self.strip)
        used = self._tools(p, inner, line, c)
        self._figures(p, inner, line, used, c)
        if self.one:
            left, right = used["left"], used["right"]
            if self.place.get("mid"):
                left = right = max(left, right)
            row = QRectF(inner.left() + left + 4, line.top(), inner.width() - left - right - 8, self.button)
        else:
            row = QRectF(inner.left(), line.bottom(), inner.width(), self.button)
        self._buttons(p, row)

    def _ground(self, p: QPainter, x: float, y: float, c: dict[str, str]) -> QRectF:
        """What is under everything. Back comes the room on it."""
        if self.caps:
            side = 16 if self.wide else barstyle.SIDE
            body = QRectF(x + side, y + 5, self.width - 2 * side, self.height - 5 - self.under)
            box(p, body, c["bar"], self.px("cap-w" if self.wide else "cap-n"))
            return body.adjusted(6, 6, -6, -6) if self.wide else body.adjusted(8, 3, -8, -8)
        box(p, QRectF(x, y, self.width, self.height), c["bar"], 0)
        edge = 0 if self.has("edges") else 6
        return QRectF(x + edge, y, self.width - 2 * edge, self.strip + self.button)

    def _tools(self, p: QPainter, inner: QRectF, line: QRectF, c: dict[str, str]) -> dict[str, float]:
        """Edit and More. Back comes what they take of each end."""
        inset = 22 if self.one else self.px("inset") + 10
        ends = {"left": inner.left() + inset, "right": inner.right() - inset}
        used = {"left": 0.0, "right": 0.0}
        for key, draw in (("edit", pencil), ("more", dots)):
            at = self.place[key]
            if at in ends and not self.has("no-strip"):
                draw(p, ends[at], line.center().y(), c["bar_fg"] if self.caps else c["bar_sub"])
                used[at] = 44.0
        return used

    def _figures(self, p: QPainter, inner: QRectF, line: QRectF, used: dict[str, float], c: dict[str, str]) -> None:
        """The counts and the timer, added to what is used of the ends."""
        size, timer = self.px("scount"), self.px("tsize")
        widths = {"counts": counts_width(size), "timer": QFontMetricsF(font(timer)).horizontalAdvance(TIME)}
        for at in ("left", "above", "right"):
            here = [i for i in self.placed if self.placed[i] == at]
            if not here:
                continue
            total = sum(widths[i] for i in here) + 12 * (len(here) - 1)
            r = line
            if at == "left":
                x = inner.left() + used["left"] + 2
            elif at == "right":
                x = inner.right() - used["right"] - 2 - total
            else:
                x = line.center().x() - total / 2
                if self.one:
                    r = QRectF(inner.left(), inner.top() - 2, inner.width(), ABOVE + 2)
            for i in here:
                if i == "counts":
                    draw_counts(p, x, r, c, size)
                else:
                    text(p, QRectF(x, r.top(), widths[i] + 4, r.height()), TIME, c["bar_sub"], timer)
                x += widths[i] + 12
            if at in used:
                used[at] += total + 14

    def _corners(self, i: int, last: int) -> Any:
        """The i-th button's, as `box` takes them."""
        radius = self.px("radius")
        if self.one:
            return self.px("end-w")
        if self.caps:  # (the bar's own corners are near the lower ones)
            end = self.px("end-n")
            return (radius, radius, end if i == last else radius, end if i == 0 else radius)
        edge = 0 if self.has("edges") else radius
        left, right = edge if i == 0 else radius, edge if i == last else radius
        return (left, right, right, left)

    def _buttons(self, p: QPainter, row: QRectF) -> None:
        gap, last, dark = self.px("gap"), len(LABELS) - 1, night()
        width = (row.width() - gap * last) / (last + 1)
        interval, label = self.px("ivl"), self.px("label")
        for i in range(last + 1):
            which = last - i if self.has("lefty") else i
            r = QRectF(row.left() + i * (width + gap), row.top(), width, self.button)
            box(p, r, toned(str(self.vars[f"--kc-c{which + 1}"]), dark), self._corners(i, last))
            if self.has("no-labels"):
                text(p, r, INTERVALS[which], "#ffffff", interval, QFont.Weight.DemiBold)
                continue
            upper = QRectF(r.left(), r.center().y() - interval - 1, width, interval + 2)
            text(p, upper, INTERVALS[which], "#ffffff", interval, QFont.Weight.DemiBold)
            text(p, QRectF(r.left(), r.center().y() + 1, width, label + 4), LABELS[which], "#ffffff", label)


def draw_top_bar(p: QPainter, w: float, c: dict[str, str], links: bool, links_only: bool = False) -> float:
    """The top bar across a screen w page px wide; returns where it ends."""
    h = float(int(value("top_height"))) + 3
    if barstyle.capsule():
        r = QRectF(barstyle.SIDE, 8, w - 2 * barstyle.SIDE, h)
        box(p, r, c["bar"], h / 2)
        end = r.bottom() + 4
    else:
        r = QRectF(0, 0, w, h + 8)
        box(p, r, c["bar"], 0)
        r = r.adjusted(0, 6, 0, 0)
        end = r.bottom()
    y = r.center().y()
    lines(p, r.left() + 16, y, c["bar_fg"])
    size = float(int(value("top_text")))
    text(
        p,
        QRectF(r.right() - 90, r.top(), 76, r.height()),
        "RWKV",
        c["bar_fg"],
        size,
        QFont.Weight.DemiBold,
        Qt.AlignmentFlag.AlignRight,
    )
    counts = 0.0
    if not links_only and on("bottombar") and on("strip_counts") and barlayout.where("counts", w >= WIDE) == "top":
        counts = counts_width(size, COUNTS[::2])
        draw_counts(p, r.left() + 48, r, c, size, COUNTS[::2])
    if links:
        text(
            p,
            QRectF(r.left() + 50 + counts, r.top(), r.width() - 150 - counts, r.height()),
            "Decks   Add   Browse   Stats",
            c["bar_fg"],
            size,
            QFont.Weight.DemiBold,
        )
    return end
