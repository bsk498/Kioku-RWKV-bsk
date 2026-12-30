"""What the settings' pictures are painted with: their colors, a box, a text, the bars' small icons.

`shade` is the light-to-dark slider's place while a finger moves it: the pictures follow that, not what is saved.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPointF, QRectF, Qt

from ..bars import barstyle
from ..core.state import is_night

shade: list[int] = []


def night() -> bool:
    from ..bars import tone

    return shade[0] >= tone.TURN if shade else is_night()


def toned(color: str, dark: bool) -> str:
    """color as Light to Dark leaves it."""
    from ..bars import tone

    try:
        return tone._over(color, tone.veil(shade[0])) if shade else tone.blend(color, dark)
    except Exception:
        return color


def colours() -> dict[str, str]:
    """What the bars and the pages are drawn in, #rrggbb."""
    from ..decks import deckskin

    dark = night()
    bars_dark = dark or barstyle.coloured()  # (light text on them)
    ground = deckskin.ground(dark)
    over = barstyle.hex_rgb(*deckskin.shade(dark).card[:3])
    card = "#2c2c2c" if dark else "#f5f5f5"
    out = {
        "card": card,
        "page": card if ground is None else barstyle.hex_rgb(*ground),
        "bar": barstyle.fill(dark) if barstyle.capsule() or barstyle.coloured() else card,
        "fg": "#fcfcfc" if dark else "#101010",
        "sub": "#98989f" if dark else "#6d6d72",
        "bar_fg": "#f2f2f5" if bars_dark else "#101010",
        "bar_sub": "#c4c4cb" if bars_dark else "#6d6d72",
        "row": ("#48484d" if dark else "#ffffff") if ground is None else over,
        "new": "#5aaeff" if dark else "#0a6cff",
        "learn": "#ff6961" if dark else "#e0282e",
        "review": "#3ddc6c" if dark else "#12883c",
        "bar_new": "#5aaeff" if bars_dark else "#0a6cff",
        "bar_learn": "#ff6961" if bars_dark else "#e0282e",
        "bar_review": "#3ddc6c" if bars_dark else "#12883c",
    }
    return {k: toned(v, dark) for k, v in out.items()}


def font(px: float, weight: Any = QFont.Weight.Normal) -> QFont:
    f = QFont()
    f.setPixelSize(max(1, round(px)))
    f.setWeight(weight)
    return f


def box(p: QPainter, r: QRectF, colour: Any, radius: Any) -> None:
    """radius: one, or (top left, top right, bottom right, bottom left)."""
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(colour if isinstance(colour, (QColor, QLinearGradient)) else QColor(colour))
    if not isinstance(radius, tuple):
        p.drawRoundedRect(r, radius, radius)
        return
    a, b, c, d = (min(v, r.width() / 2, r.height() / 2) for v in radius)
    path = QPainterPath()
    path.moveTo(r.left() + a, r.top())
    path.lineTo(r.right() - b, r.top())
    path.arcTo(r.right() - 2 * b, r.top(), 2 * b, 2 * b, 90, -90)
    path.lineTo(r.right(), r.bottom() - c)
    path.arcTo(r.right() - 2 * c, r.bottom() - 2 * c, 2 * c, 2 * c, 0, -90)
    path.lineTo(r.left() + d, r.bottom())
    path.arcTo(r.left(), r.bottom() - 2 * d, 2 * d, 2 * d, 270, -90)
    path.lineTo(r.left(), r.top() + a)
    path.arcTo(r.left(), r.top(), 2 * a, 2 * a, 180, -90)
    p.drawPath(path)


def text(
    p: QPainter,
    r: QRectF,
    said: str,
    colour: str,
    px: float,
    weight: Any = QFont.Weight.Normal,
    align: Any = Qt.AlignmentFlag.AlignCenter,
) -> None:
    p.setFont(font(px, weight))
    p.setPen(QColor(colour))
    p.drawText(r, int(align | Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextSingleLine), said)


def lines(p: QPainter, x: float, y: float, colour: str) -> None:
    pen = QPen(QColor(colour), 2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for dy in (-6, 0, 6):
        p.drawLine(QPointF(x, y + dy), QPointF(x + 18, y + dy))


def dots(p: QPainter, x: float, y: float, colour: str) -> None:
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(colour))
    for dx in (-7, 0, 7):
        p.drawEllipse(QPointF(x + dx, y), 2, 2)


def pencil(p: QPainter, x: float, y: float, colour: str) -> None:
    pen = QPen(QColor(colour), 1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.drawLine(QPointF(x - 6, y + 6), QPointF(x + 6, y - 6))
    p.drawLine(QPointF(x, y + 8), QPointF(x + 8, y + 8))
