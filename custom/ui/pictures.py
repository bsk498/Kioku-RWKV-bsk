"""The small pictures in the kit's windows: switches, chevrons, − and +, ticks.

Style sheets take them as files, so each is drawn once per theme and accent into the temporary folder and read from
there afterwards; painted rows get the same picture as a pixmap. No drawing by Python runs while a page scrolls.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from typing import NamedTuple

from aqt.qt import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPointF, QRectF, Qt

from ..core.state import is_night
from .look import KNOB_H, KNOB_W, SCALE, SWITCH_H, SWITCH_W, accented, palette

# in the files' names. Change it whenever a picture below changes: a phone that has run an earlier build still has that
# build's files in its temporary folder
IMAGES = "69"


class Line(NamedTuple):
    """A picture made of strokes: its size in points, the palette's name of its colour, the pen's width, its lines."""

    width: float
    height: float
    colour: str
    pen: float
    lines: tuple[tuple[tuple[float, float], ...], ...]


_TICK = ((1.6, 7.0), (5.6, 11.0), (13.4, 1.8))
_MINUS = ((1.5, 7.0), (12.5, 7.0))
_PLUS = ((7.0, 1.5), (7.0, 12.5))

_LINES = {
    # a row that opens a page: SF chevron.right
    "chevron": Line(8.5, 14, "faint", 2.1, (((1.6, 1.6), (6.6, 7.0), (1.6, 12.4)),)),
    # a choice that opens a menu: SF chevron.up.chevron.down
    "updown": Line(10, 16, "sub", 1.8, (((1.5, 6.0), (5.0, 2.4), (8.5, 6.0)), ((1.5, 10.0), (5.0, 13.6), (8.5, 10.0)))),
    # the title bar's Back
    "back": Line(12, 21, "accent", 2.6, (((9.6, 2.0), (2.4, 10.5), (9.6, 19.0)),)),
    "minus": Line(14, 14, "fg", 1.7, (_MINUS,)),
    "plus": Line(14, 14, "fg", 1.7, (_MINUS, _PLUS)),
    "minus-off": Line(14, 14, "faint", 1.7, (_MINUS,)),
    "plus-off": Line(14, 14, "faint", 1.7, (_MINUS, _PLUS)),
    # the chosen row of a list, and of a menu
    "check": Line(15, 13, "accent", 2.2, (_TICK,)),
    "check-fg": Line(15, 13, "fg", 2.0, (_TICK,)),
    # a menu's row that opens a list of its own
    "submenu": Line(8, 13, "sub", 1.9, (((1.6, 1.6), (6.4, 6.6), (1.6, 11.6)),)),
}
SWITCHES = ("switch-on", "switch-off", "switch-on-disabled", "switch-off-disabled")

_pixmaps: dict[tuple[str, bool, str], QPixmap] = {}


def image(name: str, night: bool) -> str:
    """The path of a picture's file, drawn the first time it is asked for."""
    from ..bars import accent

    hue = accent.name()
    # (the accent is in the name, the shade isn't: it changes in steps too fine to keep pictures for)
    shown = f"{name}-{'dark' if night else 'light'}-{IMAGES}{'' if hue == 'blue' else '-' + hue}.png"
    folder = os.path.join(tempfile.gettempdir(), "kioku-custom")
    path = os.path.join(folder, shown)
    if not os.path.exists(path):
        os.makedirs(folder, exist_ok=True)
        # under a name of its own until it is whole: a file cut short (Kioku closed, the phone full) would be read at
        # every start after
        part = path + ".part"
        if _drawn(name, accented(night)).save(part, "PNG"):
            os.replace(part, path)
    return path.replace("\\", "/")


def pixmap(name: str, night: bool) -> QPixmap:
    from ..bars import accent

    key = (name, night, accent.name())
    kept = _pixmaps.get(key)
    if kept is None:
        kept = QPixmap(image(name, night))
        kept.setDevicePixelRatio(SCALE)
        _pixmaps[key] = kept
    return kept


def glyph(name: str) -> QPixmap:
    """One of the menus' symbols (symbols.py) in the grey of secondary text."""
    from . import symbols

    made = QPixmap(symbols.SIZE * SCALE, symbols.SIZE * SCALE)
    made.setDevicePixelRatio(SCALE)
    made.fill(Qt.GlobalColor.transparent)
    p = QPainter(made)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    symbols.draw(p, name, 0, 0, QColor(palette(is_night())["sub"]))
    p.end()
    return made


def round_pen(colour: QColor | str, width: float) -> QPen:
    """A pen for symbols: round ends and corners, as SF Symbols have them."""
    return QPen(QColor(colour), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)


def _drawn(name: str, colours: dict[str, str]) -> QImage:
    if name in SWITCHES:
        return _canvas(SWITCH_W, SWITCH_H, lambda p: _switch(p, name, colours))
    line = _LINES[name]

    def strokes(p: QPainter) -> None:
        p.setPen(round_pen(colours[line.colour], line.pen))
        for points in line.lines:
            path = QPainterPath(QPointF(*points[0]))
            for point in points[1:]:
                path.lineTo(QPointF(*point))
            p.drawPath(path)

    return _canvas(line.width, line.height, strokes)


def _canvas(width: float, height: float, paint: Callable[[QPainter], None]) -> QImage:
    made = QImage(round(width * SCALE), round(height * SCALE), QImage.Format.Format_ARGB32_Premultiplied)
    made.fill(Qt.GlobalColor.transparent)
    p = QPainter(made)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(SCALE, SCALE)
    paint(p)
    p.end()
    return made


def _switch(p: QPainter, name: str, colours: dict[str, str]) -> None:
    on = name.startswith("switch-on")

    def pill(x: float, y: float, width: float, height: float, colour: QColor) -> None:
        path = QPainterPath()
        path.addRoundedRect(QRectF(x, y, width, height), height / 2, height / 2)
        p.fillPath(path, colour)

    p.setOpacity(0.4 if name.endswith("disabled") else 1.0)
    pill(0, 0, SWITCH_W, SWITCH_H, QColor(colours["on" if on else "off"]))
    x, y = (SWITCH_W - 2 - KNOB_W if on else 2.0), (SWITCH_H - KNOB_H) / 2
    for lower, alpha in ((1.2, 26), (0.4, 18)):  # the knob's shadow
        pill(x, y + lower, KNOB_W, KNOB_H, QColor(0, 0, 0, alpha))
    pill(x, y, KNOB_W, KNOB_H, QColor("#ffffff"))
