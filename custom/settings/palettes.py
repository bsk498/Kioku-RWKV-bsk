"""The palettes of Appearance (Color, Background, Accent): a title, the choice's name, and a circle for each color.

Where the web page draws Settings the circles are its own, made from `options` (rows.Drawn).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QColor, QFont, QLinearGradient, QPainter, QPen, QPointF, QRectF, QSize, QSizePolicy, Qt, QWidget

from ..bars import accent, barstyle
from ..core.state import is_night
from ..decks import deckskin
from .painting import night


class Swatches(QWidget):
    """A palette: the title and the choice's name, then a circle for each colour."""

    SIZE, STEP, TOP, SIDE = 32, 44, 40, 16

    def __init__(
        self, title: str, options: list[tuple[str, str, Any]], current: str, chosen: Callable[[str], None]
    ) -> None:
        """options: (key, name, colour): "#rrggbb", or two for a circle in two halves."""
        super().__init__()
        self.title, self.options, self._value, self.chosen = title, options, current, chosen
        self._down: int | None = None
        self.setObjectName("kcSwatches")  # (sheets.page: a row's text size)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self._name()

    def value(self) -> str:
        return self._value

    def set_value(self, key: Any) -> None:
        self._value = str(key)
        self._name()
        self.update()

    def set_options(self, options: list[tuple[str, str, Any]]) -> None:
        self.options = options
        self.update()

    def _name(self) -> None:
        self.setAccessibleName(f"{self.title}: {self._shown()}")

    def _shown(self) -> str:
        return next((name for key, name, _c in self.options if key == self._value), "")

    def _columns(self, width: int) -> int:
        return max(1, int((width - 2 * self.SIDE + self.STEP - self.SIZE) // self.STEP))

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        rows = -(-len(self.options) // self._columns(width))
        return self.TOP + rows * self.STEP + 4

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(300, self.heightForWidth(max(300, self.width())))

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.setFixedHeight(self.heightForWidth(self.width()))

    def circle(self, i: int) -> QRectF:
        cols = self._columns(self.width())
        # (spread over the row's width, so the last circle ends where the rows' chevrons do)
        step = (self.width() - 2 * self.SIDE - self.SIZE) / max(1, cols - 1) if len(self.options) > cols else self.STEP
        return QRectF(self.SIDE + (i % cols) * step, self.TOP + (i // cols) * self.STEP + 2, self.SIZE, self.SIZE)

    def _at(self, pos: Any) -> int | None:
        return next(
            (i for i in range(len(self.options)) if self.circle(i).adjusted(-6, -6, 6, 6).contains(QPointF(pos))), None
        )

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        self._down = self._at(event.position())
        if self._down is None:
            event.ignore()  # (the page's to scroll)

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802
        i, self._down = self._at(event.position()), None
        if i is None or not self.isEnabled():
            return
        key = self.options[i][0]
        if key != self._value:
            self.set_value(key)
            self.chosen(key)

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        from ..ui import look

        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        c = look.palette(is_night())
        if not self.isEnabled():
            p.setOpacity(0.4)
        font = QFont(self.font())
        p.setFont(font)
        p.setPen(QColor(c["fg"]))
        head = QRectF(self.SIDE, 6, self.width() - 2 * self.SIDE, self.TOP - 8)
        p.drawText(head, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.title)
        p.setPen(QColor(c["sub"]))
        p.drawText(head, int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), self._shown())
        for i, (key, _name, colour) in enumerate(self.options):
            r = self.circle(i)
            if key == self._value:
                p.setPen(QPen(QColor(c["accent"]), 2.4))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(r.adjusted(-3.5, -3.5, 3.5, 3.5))
            first, second = colour if isinstance(colour, tuple) else (colour, colour)
            fill = QLinearGradient(r.topLeft(), r.bottomRight())
            fill.setColorAt(0, QColor(first))
            if first != second:
                fill.setColorAt(0.49, QColor(first))
                fill.setColorAt(0.51, QColor(second))
            fill.setColorAt(1, QColor(second))
            p.setPen(QPen(QColor(127, 127, 127, 90), 1))
            p.setBrush(fill)
            p.drawEllipse(r)
        p.end()


# --- what there is to choose from ----------------------------------------------------------------------------------


def background_options() -> list[tuple[str, str, Any]]:
    dark = night()

    def wash(rgb: tuple[int, int, int]) -> str:
        under = (70, 70, 74) if dark else (255, 255, 255)
        return barstyle.hex_rgb(*(round(u + (v - u) * 0.62) for u, v in zip(under, rgb)))

    out: list[tuple[str, str, Any]] = [
        (
            "accent",
            deckskin.OTHER_TINTS["accent"],
            (wash(deckskin.tint_rgb("accent") or (0, 0, 0)), accent.colour(dark)),
        ),
        ("plain", deckskin.OTHER_TINTS["plain"], "#2c2c2e" if dark else "#f5f5f5"),
        ("day", deckskin.OTHER_TINTS["day"], (wash(deckskin.DAY[0][1]), wash(deckskin.DAY[3][1]))),
    ]
    return out + [(key, name, wash(rgb)) for key, (name, rgb) in deckskin.TINTS.items()]


def bar_options() -> list[tuple[str, str, Any]]:
    dark = night()
    return [
        (key, name, ("#ffffff", "#3e3e42") if key == "theme" else barstyle.fill(dark, key))
        for key, name in barstyle.CHOICES.items()
    ]


def heat_options() -> list[tuple[str, str, Any]]:
    return [("accent", "Same as Buttons and Links", accent.colour(night())), *accent_options()]


def accent_options() -> list[tuple[str, str, Any]]:
    return [(key, value[0], value[2 if night() else 1]) for key, value in accent.COLOURS.items()]
