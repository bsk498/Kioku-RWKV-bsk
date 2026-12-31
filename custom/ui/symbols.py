"""The symbols at the end of menu rows and beside sliders: SF Symbols' shapes, simplified and drawn by the kit, and
which of Anki's rows gets which.

Each shape is a function that draws around the middle of a box of SIZE points, 0, 0 being its centre.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from aqt.qt import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPointF, QRectF, Qt

from ..core.state import unmarked
from . import textsize
from .pictures import round_pen

SIZE = 19  # a symbol's box, px
SWATCH = 25  # a colour's square, px
_HALF = SIZE / 2

_SHAPES: dict[str, Callable[[QPainter], None]] = {}


def draw(p: QPainter, name: str, x: float, y: float, colour: QColor) -> None:
    """The symbol in the box whose top left corner is at x, y. An unknown name draws nothing."""
    shape = _SHAPES.get(name)
    if shape is None:
        return
    p.save()
    p.translate(x + _HALF, y + _HALF)
    p.setPen(round_pen(colour, 1.7))
    p.setBrush(Qt.BrushStyle.NoBrush)
    shape(p)
    p.restore()


def draw_back(p: QPainter, x: float, middle: float, colour: QColor) -> None:
    """The chevron of a list's way back, larger than the symbols."""
    p.setPen(round_pen(colour, 2.2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    _shape(p, (x + 6.5, middle - 7), (x, middle), (x + 6.5, middle + 7))


def draw_swatch(p: QPainter, colours: str, x: float, y: float) -> None:
    """A square running from the first of two colours ("#rrggbb #rrggbb") to the second."""
    first, second = colours.split()
    box = QRectF(x, y, SWATCH, SWATCH)
    fill = QLinearGradient(box.topLeft(), box.bottomRight())
    fill.setColorAt(0, QColor(first))
    fill.setColorAt(1, QColor(second))
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(255, 255, 255, 70), 0.7))
    p.setBrush(fill)
    p.drawRoundedRect(box.adjusted(0.5, 0.5, -0.5, -0.5), 7, 7)
    p.restore()


# --- which row gets which -----------------------------------------------------------------------

# rows of the kit's own, by their text
_OWN = {
    "Keep Screen On": "sun",
    "Dark Mode": "moon",
    "Phone Layout…": "sliders",
    "Settings…": "sliders",
    "Review Settings…": "gear",
    "Unmark Note": "star",
    "Edit Previous Card": "pencil",
}
# Anki's rows, by the names of their translations
_ANKI = {
    "studying_bury_card": "eye.slash",
    "studying_bury_note": "eye.slash",
    "actions_suspend_card": "pause.circle",
    "studying_suspend_note": "pause.circle",
    "actions_options": "gear",
    "actions_card_info": "info",
    "actions_previous_card_info": "clock",
    "studying_mark_note": "star",
    "studying_delete_note": "trash",
    "actions_replay_audio": "speaker",
    "studying_pause_audio": "pause",
    "studying_audio_5s": "backward",
    "studying_audio_and5s": "forward",
    "studying_record_own_voice": "mic",
    "studying_replay_own_voice": "play",
    "actions_auto_advance": "play.circle",
    # a deck's gear
    "actions_rename": "pencil",
    "actions_export": "share",
    "actions_delete": "trash",
}
_ANKI_WITH_ELLIPSIS = {  # "Set Due Date…"
    "actions_forget_card": "reset",
    "actions_set_due_date": "calendar",
    "actions_create_copy": "copy",
}

_by_label: dict[str, str] = {}


def for_row(text: str) -> str | None:
    """The symbol of a menu's row, by what it says."""
    label = unmarked(text.split("\t")[0])
    if label.startswith("Text Size"):  # (what a tap does: cardtext.size_label)
        return "textformat" if label.endswith(" 100%") else "reset"
    if not _by_label:
        _by_label.update(table())
    return _by_label.get(label)


def table() -> dict[str, str]:
    """Each row's text in Anki's language, and its symbol. A translation an update renamed loses its own symbol only."""
    from aqt.utils import tr

    found = dict(_OWN)
    for names, ellipsis in ((_ANKI, False), (_ANKI_WITH_ELLIPSIS, True)):
        for name, symbol in names.items():
            try:
                label = getattr(tr, name)()
                found[unmarked(tr.actions_with_ellipsis(action=label) if ellipsis else label)] = symbol
            except Exception:
                continue
    return found


# --- the shapes ---------------------------------------------------------------------------------


def _symbol(name: str) -> Callable[[Any], Any]:
    def put(shape: Any) -> Any:
        _SHAPES[name] = shape
        return shape

    return put


def _line(p: QPainter, x1: float, y1: float, x2: float, y2: float) -> None:
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _ring(p: QPainter, radius: float, x: float = 0, y: float = 0) -> None:
    p.drawEllipse(QPointF(x, y), radius, radius)


def _shape(p: QPainter, *points: tuple[float, float], closed: bool = False) -> None:
    path = QPainterPath(QPointF(*points[0]))
    for point in points[1:]:
        path.lineTo(QPointF(*point))
    if closed:
        path.closeSubpath()
    p.drawPath(path)


def _rays(p: QPainter, inner: float, outer: float) -> None:
    for k in range(8):
        c, s = math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)
        _line(p, inner * c, inner * s, outer * c, outer * s)


def _letters(p: QPainter, text: str, size: float, box: QRectF) -> None:
    font = QFont(p.font())
    font.setPixelSize(textsize.px(size))
    font.setWeight(QFont.Weight.Medium)
    p.setFont(font)
    p.drawText(box, int(Qt.AlignmentFlag.AlignCenter), text)


@_symbol("gear")
def _gear(p: QPainter) -> None:
    _rays(p, 6.2, 8.6)
    _ring(p, 6.0)
    _ring(p, 2.4)


@_symbol("sun")
def _sun(p: QPainter) -> None:
    _ring(p, 3.6)
    _rays(p, 6.2, 8.4)


@_symbol("moon")
def _moon(p: QPainter) -> None:
    whole, cut = QPainterPath(), QPainterPath()
    whole.addEllipse(QPointF(0, 0), 7.4, 7.4)
    cut.addEllipse(QPointF(4.4, -3.4), 6.2, 6.2)
    p.drawPath(whole.subtracted(cut))


@_symbol("star")
def _star(p: QPainter) -> None:
    points = []
    for k in range(10):
        radius, angle = (3.6 if k % 2 else 8.2), -math.pi / 2 + k * math.pi / 5
        points.append((radius * math.cos(angle), 0.6 + radius * math.sin(angle)))
    _shape(p, *points, closed=True)


@_symbol("eye.slash")
def _eye_slash(p: QPainter) -> None:
    lids = QPainterPath(QPointF(-8.4, 0))
    lids.quadTo(0, -8.2, 8.4, 0)
    lids.quadTo(0, 8.2, -8.4, 0)
    p.drawPath(lids)
    _ring(p, 2.6)
    _line(p, -7, -7, 7, 7)


@_symbol("pause.circle")
def _pause_circle(p: QPainter) -> None:
    _ring(p, 8.0)
    _line(p, -2.2, -3.6, -2.2, 3.6)
    _line(p, 2.2, -3.6, 2.2, 3.6)


@_symbol("pause")
def _pause(p: QPainter) -> None:
    _line(p, -3, -6.5, -3, 6.5)
    _line(p, 3, -6.5, 3, 6.5)


@_symbol("copy")
def _copy(p: QPainter) -> None:
    front = QRectF(-7.5, -4.5, 10.5, 12.5)
    p.drawRoundedRect(front, 2.2, 2.2)
    around, cover = QPainterPath(), QPainterPath()
    around.addRect(QRectF(-_HALF - 2, -_HALF - 2, SIZE + 4, SIZE + 4))
    cover.addRoundedRect(front.adjusted(-1.6, -1.6, 1.6, 1.6), 3, 3)
    # the sheet behind, as far as the front one doesn't hide it
    p.setClipPath(around.subtracted(cover), Qt.ClipOperation.IntersectClip)
    p.drawRoundedRect(QRectF(-3.0, -8.5, 10.5, 12.5), 2.2, 2.2)


@_symbol("trash")
def _trash(p: QPainter) -> None:
    _line(p, -7.5, -4.8, 7.5, -4.8)
    _line(p, -2.4, -7.4, 2.4, -7.4)
    _shape(p, (-5.8, -4.8), (-4.8, 7.8), (4.8, 7.8), (5.8, -4.8))
    _line(p, -1.6, -1.6, -1.4, 4.6)
    _line(p, 1.6, -1.6, 1.4, 4.6)


@_symbol("play.circle")
def _play_circle(p: QPainter) -> None:
    _ring(p, 8.0)
    _shape(p, (-2.2, -3.8), (4.0, 0), (-2.2, 3.8), closed=True)


@_symbol("play")
def _play(p: QPainter) -> None:
    _shape(p, (-4.5, -7), (6.5, 0), (-4.5, 7), closed=True)


@_symbol("speaker")
def _speaker(p: QPainter) -> None:
    _shape(p, (-8, -2.8), (-5, -2.8), (-0.8, -6.8), (-0.8, 6.8), (-5, 2.8), (-8, 2.8), closed=True)
    p.drawArc(QRectF(-2.5, -4, 6, 8), -60 * 16, 120 * 16)
    p.drawArc(QRectF(-3.5, -7.5, 11, 15), -60 * 16, 120 * 16)


@_symbol("forward")
def _forward(p: QPainter, sign: int = 1) -> None:
    for at in (-4.0, 3.0):
        _shape(p, (sign * (at - 3), -5.5), (sign * (at + 4), 0), (sign * (at - 3), 5.5), closed=True)


@_symbol("backward")
def _backward(p: QPainter) -> None:
    _forward(p, -1)


@_symbol("mic")
def _mic(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(-3, -8.4, 6, 10.4), 3, 3)
    p.drawArc(QRectF(-6, -5, 12, 10.4), 180 * 16, 180 * 16)
    _line(p, 0, 5.4, 0, 8.4)


@_symbol("info")
def _info(p: QPainter) -> None:
    _ring(p, 8.0)
    _line(p, 0, -0.8, 0, 4.4)
    p.setBrush(p.pen().color())
    p.setPen(Qt.PenStyle.NoPen)
    _ring(p, 1.15, y=-3.8)


@_symbol("clock")
def _clock(p: QPainter) -> None:
    _ring(p, 8.0)
    _line(p, 0, 0, 0, -4.6)
    _line(p, 0, 0, 3.4, 2.0)


@_symbol("calendar")
def _calendar(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(-7.5, -6, 15, 13.5), 2.6, 2.6)
    _line(p, -7.5, -2, 7.5, -2)
    _line(p, -3.6, -8.2, -3.6, -5)
    _line(p, 3.6, -8.2, 3.6, -5)


@_symbol("reset")
def _reset(p: QPainter) -> None:
    p.drawArc(QRectF(-7, -7, 14, 14), 100 * 16, 290 * 16)
    _shape(p, (-5.6, -8.4), (-1.2, -7.0), (-4.4, -3.6))


@_symbol("sliders")
def _sliders(p: QPainter) -> None:
    for y, knob in ((-5.5, 3.5), (0.0, -3.0), (5.5, 1.5)):
        _line(p, -8, y, 8, y)
        p.setBrush(p.pen().color())
        _ring(p, 2.1, knob, y)
        p.setBrush(Qt.BrushStyle.NoBrush)


@_symbol("pencil")
def _pencil(p: QPainter) -> None:
    p.rotate(45)
    p.drawRoundedRect(QRectF(-2.6, -8.6, 5.2, 13.2), 1.2, 1.2)
    _shape(p, (-2.6, 4.6), (0, 8.8), (2.6, 4.6))
    _line(p, -2.6, -5.6, 2.6, -5.6)


@_symbol("flag")
def _flag(p: QPainter) -> None:
    _line(p, -6.2, -8.4, -6.2, 8.8)
    p.setBrush(p.pen().color())
    cloth = QPainterPath(QPointF(-6.2, -7.6))
    cloth.cubicTo(-2.4, -9.6, 0.6, -5.4, 7.2, -7.4)
    cloth.lineTo(7.2, 1.6)
    cloth.cubicTo(0.6, 3.6, -2.4, -0.6, -6.2, 1.4)
    cloth.closeSubpath()
    p.drawPath(cloth)


@_symbol("deck")
def _deck(p: QPainter) -> None:
    p.drawRoundedRect(QRectF(-8, -2.6, 16, 10.6), 2.4, 2.4)
    _line(p, -6, -5.6, 6, -5.6)
    _line(p, -4, -8.4, 4, -8.4)


def _label(p: QPainter) -> None:
    """A luggage label, its lower right corner left free."""
    p.save()
    around, cover = QPainterPath(), QPainterPath()
    around.addRect(QRectF(-_HALF - 2, -_HALF - 2, SIZE + 4, SIZE + 4))
    cover.addRect(QRectF(1.4, 1.4, 12, 12))
    p.setClipPath(around.subtracted(cover), Qt.ClipOperation.IntersectClip)
    _shape(p, (-8.2, -8.2), (-1.4, -8.2), (6.8, 0), (0, 6.8), (-8.2, -1.4), closed=True)
    p.setBrush(p.pen().color())
    p.setPen(Qt.PenStyle.NoPen)
    _ring(p, 1.4, -4.6, -4.6)
    p.restore()


@_symbol("tag.plus")
def _tag_plus(p: QPainter) -> None:
    _label(p)
    _line(p, 2.6, 5.8, 9, 5.8)
    _line(p, 5.8, 2.6, 5.8, 9)


@_symbol("tag.minus")
def _tag_minus(p: QPainter) -> None:
    _label(p)
    _line(p, 2.6, 5.8, 9, 5.8)


@_symbol("share")
def _share(p: QPainter) -> None:
    _shape(p, (-3.2, -2.6), (-6.6, -2.6), (-6.6, 8.2), (6.6, 8.2), (6.6, -2.6), (3.2, -2.6))
    _line(p, 0, -8.8, 0, 3.0)
    _line(p, -3.4, -5.6, 0, -8.8)
    _line(p, 3.4, -5.6, 0, -8.8)


@_symbol("text.smaller")
def _text_smaller(p: QPainter, size: float = 12) -> None:
    _letters(p, "A", size, QRectF(-_HALF - 1, -_HALF, SIZE - 5, SIZE))
    _line(p, 2, -4.5, 8, -4.5)


@_symbol("text.larger")
def _text_larger(p: QPainter) -> None:
    _text_smaller(p, 15)
    _line(p, 5, -7.5, 5, -1.5)


@_symbol("textformat")
def _textformat(p: QPainter) -> None:
    _letters(p, "Aa", 15, QRectF(-_HALF, -_HALF, SIZE, SIZE))
