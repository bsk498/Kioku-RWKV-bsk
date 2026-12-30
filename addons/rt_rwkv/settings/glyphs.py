"""Line icons, drawn on a 24-unit grid: they need no image files and no SVG plugin."""

from __future__ import annotations

import math

from aqt.qt import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QRectF, Qt

_EIGHTHS = [k * math.pi / 4 for k in range(8)]

# M and L move and draw to a point, Z closes; D is a dot; C a circle (centre, radius); R a rounded rectangle (x, y, w,
# h, radius) and F a filled one; A an arc (centre, radius, start, sweep in degrees) drawn on from the last point, A0
# on its own
_GLYPHS: dict[str, list[tuple]] = {
    "clock": [("C", 12, 12, 8.5), ("M", 12, 7.5), ("L", 12, 12), ("L", 15, 14)],
    "list": [op for y in (7, 12, 17) for op in (("D", 5, y), ("M", 9.5, y), ("L", 19.5, y))],
    "progress": [("R", 2.5, 8.5, 19, 7, 3.5), ("F", 2.5, 8.5, 11.5, 7, 3.5)],
    "home": [
        *(("M", 3.5, 11), ("L", 12, 4), ("L", 20.5, 11)),  # the roof
        *(("M", 6, 9.5), ("L", 6, 19.5), ("L", 18, 19.5), ("L", 18, 9.5)),
        *(("M", 10, 19.5), ("L", 10, 14.5), ("L", 14, 14.5), ("L", 14, 19.5)),  # the door
    ],
    "bell": [
        *(("M", 6, 16.5), ("L", 6, 11), ("A", 12, 11, 6, 180, -180), ("L", 18, 16.5)),
        *(("L", 19.5, 18.5), ("L", 4.5, 18.5), ("Z",)),
        *(("M", 10.3, 21.3), ("L", 13.7, 21.3)),
    ],
    "keyboard": [
        ("R", 2.5, 6, 19, 12, 2.5),
        *(("D", x, 10) for x in (6.6, 10.2, 13.8, 17.4)),
        *(("M", 8, 14), ("L", 16, 14)),
    ],
    "dashboard": [
        *(op for x, y in ((5.5, 11), (11, 5), (16.5, 13)) for op in (("M", x, 19.5), ("L", x, y))),
        *(("M", 2.5, 19.5), ("L", 21.5, 19.5)),
    ],
    "newsession": [("A0", 12, 12, 8.5, 180, 312), ("M", 3.5, 4.5), ("L", 3.5, 9), ("L", 8, 9)],
    "days": [
        ("R", 3.5, 5, 17, 15.5, 2.5),
        *(("M", 16, 3), ("L", 16, 7), ("M", 8, 3), ("L", 8, 7), ("M", 3.5, 11), ("L", 20.5, 11)),
    ],
    "accuracy": [("C", 12, 12, 8.5), ("C", 12, 12, 4.5), ("D", 12, 12)],
    "settings": [
        *(("C", 12, 12, 2.8), ("C", 12, 12, 6.4)),
        *(
            (kind, 12 + r * math.cos(angle), 12 + r * math.sin(angle))
            for angle in _EIGHTHS
            for kind, r in (("M", 6.4), ("L", 9.2))
        ),
    ],
    "chev-right": [("M", 9.5, 6), ("L", 15.5, 12), ("L", 9.5, 18)],
    "chev-left": [("M", 14.5, 6), ("L", 8.5, 12), ("L", 14.5, 18)],
    "updown": [("M", 8, 9.5), ("L", 12, 5.5), ("L", 16, 9.5), ("M", 8, 14.5), ("L", 12, 18.5), ("L", 16, 14.5)],
    "plus": [("M", 12, 5.5), ("L", 12, 18.5), ("M", 5.5, 12), ("L", 18.5, 12)],
    "minus": [("M", 5.5, 12), ("L", 18.5, 12)],
    "x": [("M", 7.5, 7.5), ("L", 16.5, 16.5), ("M", 16.5, 7.5), ("L", 7.5, 16.5)],
    "grip": [op for y in (8, 12, 16) for op in (("M", 5, y), ("L", 19, y))],
    "check": [("M", 5.5, 12.5), ("L", 10, 17), ("L", 18.5, 7.5)],
}
_paths: dict[str, tuple[QPainterPath, QPainterPath]] = {}


def _path(name: str) -> tuple[QPainterPath, QPainterPath]:
    """What is drawn with the pen, and what is filled."""
    if name in _paths:
        return _paths[name]
    stroke, fill = QPainterPath(), QPainterPath()
    for kind, *n in _GLYPHS[name]:
        if kind == "M":
            stroke.moveTo(*n)
        elif kind == "L":
            stroke.lineTo(*n)
        elif kind == "Z":
            stroke.closeSubpath()
        elif kind == "D":  # a stub, which the pen's round cap makes a disc
            stroke.moveTo(*n)
            stroke.lineTo(n[0] + 0.01, n[1])
        elif kind in ("R", "F"):
            (stroke if kind == "R" else fill).addRoundedRect(QRectF(*n[:4]), n[4], n[4])
        else:
            x, y, r = n[:3]
            box = QRectF(x - r, y - r, 2 * r, 2 * r)
            if kind == "C":
                stroke.addEllipse(box)
                continue
            if kind == "A0":
                stroke.arcMoveTo(box, n[3])
            stroke.arcTo(box, n[3], n[4])
    _paths[name] = stroke, fill
    return stroke, fill


def paint_glyph(p: QPainter, name: str, rect: QRectF, color: QColor, width: float = 2.0) -> None:
    stroke, fill = _path(name)
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(rect.x(), rect.y())
    p.scale(rect.width() / 24.0, rect.height() / 24.0)
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(stroke)
    if not fill.isEmpty():
        p.fillPath(fill, color)
    p.restore()


def paint_badge(p: QPainter, rect: QRectF, glyph: str, color: QColor) -> None:
    """A rounded square with a white icon, as beside each page's name."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    square = QPainterPath()
    square.addRoundedRect(rect, rect.width() * 0.25, rect.width() * 0.25)
    p.fillPath(square, color)
    inset = rect.width() * 0.19
    paint_glyph(p, glyph, rect.adjusted(inset, inset, -inset, -inset), QColor("#ffffff"), 2.1)
    p.restore()


def swatch_icon(color: QColor, ring: QColor, checked: bool = False) -> QIcon:
    """A colour in a menu, with a tick on the chosen one."""
    dpr = 2.0
    px = QPixmap(int(16 * dpr), int(16 * dpr))
    px.setDevicePixelRatio(dpr)
    px.fill(Qt.GlobalColor.transparent)
    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(ring, 1))
    p.setBrush(color)
    p.drawEllipse(QRectF(1, 1, 14, 14))
    if checked:
        mark = QColor("#000000" if color.lightnessF() > 0.62 else "#ffffff")
        paint_glyph(p, "check", QRectF(3.5, 3.5, 9, 9), mark, 3.2)
    p.end()
    return QIcon(px)
