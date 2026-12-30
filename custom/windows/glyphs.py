"""The small symbols of the kit's makeovers of Anki's windows, drawn once per theme: a search field's magnifier, and a
glass button's three dots, sidebar, share, arrows and loudspeaker."""

from __future__ import annotations

from collections.abc import Callable

from aqt.qt import QColor, QIcon, QImage, QPainter, QPixmap, QPointF, QRectF, Qt

from ..ui import look

SIZE = 22  # points
SCALE = 3  # pixels a point: the phone's

_icons: dict[tuple[str, str, str], QIcon] = {}


def _pen(p: QPainter, width: float) -> None:
    pen = p.pen()
    pen.setWidthF(width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)


def _line(p: QPainter, *points: tuple[float, float]) -> None:
    p.drawPolyline([QPointF(x, y) for x, y in points])


def _search(p: QPainter) -> None:
    _pen(p, 2.0)
    p.drawEllipse(QRectF(4.0, 4.0, 10.5, 10.5))
    _line(p, (13.2, 13.2), (18.0, 18.0))


def _sidebar(p: QPainter) -> None:
    pen = p.pen()  # (its frame with the pen's square ends)
    pen.setWidthF(1.7)
    p.setPen(pen)
    p.drawRoundedRect(QRectF(2.5, 4.5, 17.0, 13.0), 3.2, 3.2)
    p.drawLine(QPointF(8.6, 4.5), QPointF(8.6, 17.5))
    pen.setWidthF(1.3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    for y in (8.0, 10.6):
        p.drawLine(QPointF(4.8, y), QPointF(6.3, y))


def _back(p: QPainter) -> None:
    _pen(p, 1.8)
    _line(p, (13.6, 4.6), (7.4, 11.0), (13.6, 17.4))


def _forward(p: QPainter) -> None:
    _pen(p, 1.8)
    _line(p, (8.4, 4.6), (14.6, 11.0), (8.4, 17.4))


def _speaker(p: QPainter) -> None:
    _pen(p, 1.8)
    body = ((2.6, 8.4), (5.6, 8.4), (9.8, 4.8), (9.8, 17.2), (5.6, 13.6), (2.6, 13.6))
    p.drawPolygon([QPointF(x, y) for x, y in body])
    p.drawArc(QRectF(8.6, 7.2, 7.6, 7.6), -50 * 16, 100 * 16)
    p.drawArc(QRectF(6.4, 3.8, 13.4, 14.4), -50 * 16, 100 * 16)


def _share(p: QPainter) -> None:
    _pen(p, 1.8)
    _line(p, (8.0, 8.4), (5.0, 8.4), (5.0, 18.6), (17.0, 18.6), (17.0, 8.4), (14.0, 8.4))
    p.drawLine(QPointF(11.0, 2.8), QPointF(11.0, 12.8))
    _line(p, (7.8, 6.0), (11.0, 2.8), (14.2, 6.0))


def _more(p: QPainter) -> None:
    p.setBrush(p.pen().color())
    p.setPen(Qt.PenStyle.NoPen)
    for x in (5.0, 11.0, 17.0):
        p.drawEllipse(QPointF(x, 11.0), 1.9, 1.9)


_GLYPHS: dict[str, Callable[[QPainter], None]] = {
    "search": _search,
    "sidebar": _sidebar,
    "back": _back,
    "forward": _forward,
    "speaker": _speaker,
    "share": _share,
    "more": _more,
}


def _pixmap(img: QImage) -> QPixmap:
    pm = QPixmap.fromImage(img)
    pm.setDevicePixelRatio(SCALE)
    return pm


def icon(name: str, night: bool) -> QIcon:
    grey, full = ("#98989f", "#ffffff") if night else ("#8a8a8e", "#000000")
    ink = grey if name == "search" else full
    faint = look.palette(night)["faint"]  # (follows the shade in use)
    key = (name, ink, faint)
    if key in _icons:
        return _icons[key]
    img = QImage(SIZE * SCALE, SIZE * SCALE, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(SCALE, SCALE)
    p.setPen(QColor(ink))
    _GLYPHS[name](p)
    p.end()
    made = QIcon(_pixmap(img))
    p = QPainter(img)  # off: Qt's own picture for it is nearly the same
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(img.rect(), QColor(faint))
    p.end()
    made.addPixmap(_pixmap(img), QIcon.Mode.Disabled)
    _icons[key] = made
    return made
