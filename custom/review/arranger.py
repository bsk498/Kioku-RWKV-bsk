"""The settings' picture of the two bars, to drag the due counts and the card's timer to their places in
(Phone › Answer Bar › Layout; barlayout.py has the places)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QColor,
    QEvent,
    QFontMetricsF,
    QPainter,
    QPen,
    QPointF,
    QRectF,
    QSizePolicy,
    Qt,
    QWidget,
)

from ..config import on, settings
from ..core import guard
from .barlayout import ITEMS, PLACES, places, where


class Arranger(QWidget):
    """The two bars drawn plainly, with the counts and the timer to drag to a place."""

    TALL, CHIP, COUNTS_W, TIMER_W = {False: 236, True: 176}, 28.0, 66.0, 48.0

    def __init__(self, wide: bool, chosen: Callable[[str, str], None]) -> None:
        """chosen(item, place) once a drag ended on another place."""
        super().__init__()
        self.wide, self.chosen = wide, chosen
        self._drag: str | None = None
        self._at, self._grip = QPointF(), QPointF()
        self.setFixedHeight(self.TALL[wide])
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents)
        self.refresh()

    def refresh(self) -> None:
        s = settings()
        self.at = {i: where(i, self.wide, s) for i in self.items(s)}
        self.setAccessibleName(
            "Picture of the bars. " + ", ".join(f"{ITEMS[i]}: {PLACES[p]}" for i, p in self.at.items())
        )
        self.update()

    @staticmethod
    def items(s: dict[str, Any]) -> list[str]:
        return [
            i for i, shown in (("counts", s.get("strip_counts")), ("timer", s.get("pos_timer") != "hidden")) if shown
        ]

    # --- where everything is -----------------------------------------------------------------------------------------

    def screen(self) -> QRectF:
        w = float(self.width()) if self.wide else min(float(self.width()), 290.0)
        return QRectF((self.width() - w) / 2, 0.5, w, self.height() - 1)

    def _w(self, item: str) -> float:
        return self.COUNTS_W if item == "counts" else self.TIMER_W

    def bars(self) -> tuple[QRectF, QRectF]:
        r = self.screen()
        above = "above" in self.at.values() or self._drag is not None
        low = 48.0 + (32 if above else 0) if self.wide else 86.0
        return (
            QRectF(r.left() + 8, r.top() + 8, r.width() - 16, 34),
            QRectF(r.left() + 8, r.bottom() - 8 - low, r.width() - 16, low),
        )

    def slots(self) -> dict[str, QRectF]:
        """Each place, wide enough for the counts and clear of the next one."""
        top, low = self.bars()
        row = low.bottom() - 24 if self.wide else low.top() + 19
        w, h = self.COUNTS_W, self.CHIP
        return {
            "left": QRectF(low.left() + 34, row - h / 2, w, h),
            "right": QRectF(low.right() - 34 - w, row - h / 2, w, h),
            "above": QRectF(low.center().x() - w / 2, (low.top() + 19 if self.wide else row) - h / 2, w, h),
            "top": QRectF(top.left() + 40, top.center().y() - h / 2, w, h),
        }

    def chips(self) -> dict[str, QRectF]:
        """Where the counts and the timer are (not the held one: that is under the finger)."""
        out: dict[str, QRectF] = {}
        for place, slot in self.slots().items():
            here = [i for i in self.at if self.at[i] == place and i != self._drag]
            total = sum(self._w(i) for i in here)
            x = {"right": slot.right() - total, "above": slot.center().x() - total / 2}.get(place, slot.left())
            for i in here:
                out[i] = QRectF(x, slot.top(), self._w(i), slot.height())
                x += self._w(i)
        return out

    def target(self) -> str | None:
        """The place the held item would take."""
        if self._drag is None:
            return None
        mid = self._at - self._grip
        slots = {k: v for k, v in self.slots().items() if k in places(self._drag)}

        def far(k: str) -> float:
            d = slots[k].center() - mid
            return d.x() ** 2 + (1.6 * d.y()) ** 2

        return min(slots, key=far)

    # --- a finger on the counts or the timer drags them; anywhere else the page scrolls ------------------------------

    def begin(self, at: QPointF) -> bool:
        for item, r in self.chips().items():
            if r.adjusted(-3, -8, 3, 8).contains(at):
                self._drag, self._at, self._grip = item, at, at - r.center()
                self.update()
                return True
        return False

    def move_to(self, at: QPointF) -> None:
        if self._drag is not None:
            self._at = at
            self.update()

    def end(self, drop: bool = True) -> None:
        item, place = self._drag, self.target()
        self._drag = None
        if drop and item and place and self.at.get(item) != place:
            self.at[item] = place
            self.chosen(item, place)
        self.update()

    def event(self, e: Any) -> bool:
        kind = e.type()
        if kind in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd, QEvent.Type.TouchCancel):
            points = e.points()
            if kind == QEvent.Type.TouchBegin:
                took = bool(points) and self.begin(points[0].position())
                e.setAccepted(took)
                return took
            if self._drag is None:
                return False
            if kind == QEvent.Type.TouchUpdate and points:
                self.move_to(points[0].position())
            elif kind != QEvent.Type.TouchUpdate:
                self.end(kind == QEvent.Type.TouchEnd)
            e.accept()
            return True
        return super().event(e)

    def mousePressEvent(self, e: Any) -> None:  # noqa: N802
        e.setAccepted(self.begin(e.position()))

    def mouseMoveEvent(self, e: Any) -> None:  # noqa: N802
        self.move_to(e.position())

    def mouseReleaseEvent(self, _e: Any) -> None:  # noqa: N802
        self.end()

    # --- drawing -----------------------------------------------------------------------------------------------------

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
            self._paint(p)
        finally:
            p.end()

    def _paint(self, p: QPainter) -> None:
        from ..settings import painting

        colours, chips = painting.colours(), self.chips()
        self._paint_screen(p, colours)
        self._paint_buttons(p, colours, chips)
        if self._drag is not None:
            self._paint_places(p)
        for item, at in chips.items():
            self._chip(p, item, at, colours)
        if self._drag is not None:
            self._paint_held(p, self._drag, colours)

    def _paint_screen(self, p: QPainter, c: dict[str, str]) -> None:
        """The screen with its two bars, a card of two lines and the top bar's menu and title."""
        from ..bars import barstyle
        from ..settings import painting

        screen, (top, low) = self.screen(), self.bars()
        painting.box(p, screen, c["card"], 20)
        p.setPen(QPen(QColor(127, 127, 127, 90), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(screen, 20, 20)
        if barstyle.capsule():
            painting.box(p, top, c["bar"], 17)
            painting.box(p, low, c["bar"], 18)
        else:  # Classic: edge to edge
            left, w = screen.left(), screen.width()
            over = QRectF(left, screen.top(), w, top.bottom() - screen.top() + 2)
            under = QRectF(left, low.top(), w, screen.bottom() - low.top())
            painting.box(p, over, c["bar"], (20, 20, 0, 0))
            painting.box(p, under, c["bar"], (0, 0, 20, 20))
        if low.top() - top.bottom() > 34:
            middle = (top.bottom() + low.top()) / 2
            for part, y in ((0.5, middle - 10), (0.34, middle + 4)):
                w = screen.width() * part
                painting.box(p, QRectF(screen.center().x() - w / 2, y, w, 5), QColor(127, 127, 127, 70), 2.5)
        p.save()
        p.translate(top.left() + 12, top.center().y())
        p.scale(0.85, 0.85)
        painting.lines(p, 0, 0, c["bar_fg"])
        p.restore()
        title = QRectF(top.right() - 60, top.top(), 48, top.height())
        painting.text(p, title, "RWKV", c["bar_fg"], 13, painting.QFont.Weight.DemiBold, Qt.AlignmentFlag.AlignRight)

    def _row(self, chips: dict[str, QRectF]) -> QRectF:
        """The answer buttons' room."""
        low = self.bars()[1]
        if not self.wide:
            return QRectF(low.left() + 6, low.bottom() - 48, low.width() - 12, 42)

        def used(place: str) -> float:
            room = sum(self._w(i) for i in chips if self.at[i] == place)
            return 38 + (max(room, self.COUNTS_W) if self._drag else room)  # (each place clear while one is chosen)

        left, right = used("left"), used("right")
        if on("buttons_centered"):
            left = right = max(left, right)
        return QRectF(low.left() + left, low.bottom() - 42, low.width() - left - right, 36)

    def _paint_buttons(self, p: QPainter, c: dict[str, str], chips: dict[str, QRectF]) -> None:
        """The answer bar's own: Edit, More and the four buttons, as the settings have them."""
        from ..settings import painting
        from .barsettings import live_settings

        live, night, low = live_settings(), painting.night(), self.bars()[1]
        line = low.bottom() - 24 if self.wide else low.top() + 19
        for name, draw in (("edit", painting.pencil), ("more", painting.dots)):
            side = live["place"][name]
            if side in ("left", "right"):
                draw(p, low.left() + 18 if side == "left" else low.right() - 18, line, c["bar_fg"])
        row = self._row(chips)
        gap, radius = 3.0, max(3.0, 0.7 * float(live["vars"]["--kc-radius"].removesuffix("px")))
        wide = (row.width() - 3 * gap) / 4
        for i, which in enumerate((4, 3, 2, 1) if live["classes"]["kc-lefty"] else (1, 2, 3, 4)):
            colour = QColor(painting.toned(live["vars"][f"--kc-c{which}"], night))
            colour.setAlphaF(0.35 if self._drag else 1.0)
            painting.box(p, QRectF(row.left() + i * (wide + gap), row.top(), wide, row.height()), colour, radius)

    @staticmethod
    def _tint() -> QColor:
        from ..bars import accent
        from ..settings import painting

        return QColor(accent.colour(painting.night()))

    def _paint_places(self, p: QPainter) -> None:
        """Where the held item can go, the place it would take filled."""
        to, slots = self.target(), self.slots()
        for name in slots.keys() & places(str(self._drag)).keys():
            tint, chosen = self._tint(), name == to
            line = Qt.PenStyle.SolidLine if chosen else Qt.PenStyle.DashLine
            p.setPen(QPen(tint if chosen else QColor(160, 160, 168, 200), 1.4, line))
            tint.setAlphaF(0.4 if chosen else 0.0)
            p.setBrush(tint)
            p.drawRoundedRect(slots[name], 9, 9)

    def _paint_held(self, p: QPainter, item: str, c: dict[str, str]) -> None:
        from ..settings import painting

        at = QRectF(0, 0, self._w(item), self.CHIP)
        at.moveCenter(self._at - self._grip)
        painting.box(p, at, c["bar"], 9)
        p.setPen(QPen(self._tint(), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(at, 9, 9)
        self._chip(p, item, at, c, False)

    def _chip(self, p: QPainter, item: str, r: QRectF, c: dict[str, str], ground: bool = True) -> None:
        from ..settings import painting

        if ground:  # (what can be held: a quiet key)
            painting.box(p, r.adjusted(2, 2, -2, -2), QColor(127, 127, 135, 60), 8)
        if item == "timer":
            painting.text(p, r, "0:12", c["bar_fg"], 13)
            return
        font = painting.font(13, painting.QFont.Weight.DemiBold)
        fm = QFontMetricsF(font)
        parts = (("12", "bar_new"), ("3", "bar_learn"), ("148", "bar_review"))
        x = r.center().x() - (sum(fm.horizontalAdvance(t) for t, _k in parts) + 12) / 2
        for text, name in parts:
            w = fm.horizontalAdvance(text)
            place = QRectF(x - 2, r.top(), w + 4, r.height())
            painting.text(p, place, text, c[name], 13, painting.QFont.Weight.DemiBold)
            x += w + 6
