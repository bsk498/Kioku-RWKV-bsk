"""A widget as a picture, for the web page that draws Settings.

What draws itself (a preview, a graph, an add-on's own row) can't be rows. It stays a widget nobody sees, and the page
gets a picture of it: taken again only when the widget asked to be drawn again, sent again only when it looks different.
"""

from __future__ import annotations

import base64
import struct
import zlib
from typing import Any

from aqt.qt import QApplication, QGuiApplication, QImage, QPoint, QRegion, QResizeEvent, QSize, Qt, QWidget


class Taken:
    """A widget's last picture (kept on the widget, `_kc_web`)."""

    n = 0  # how many it had: a part of the picture's name
    old = True  # it asked to be drawn again since
    look = 0  # a checksum of the pixels


def of(w: Any, key: int, width: int, have: dict[str, Any], new: dict[str, str], later: bool = False) -> tuple[str, int]:
    """The name and the height of w's picture at this width. One that isn't among `have` is put there and into `new`, or
    has no name yet (`later`: it needn't be drawn now)."""
    taken = _watched(w)
    # (every graph and preview says how tall it is for its width as it is resized)
    if w.width() != width:
        _resize(w, width, w.height())
        taken.old = True
    tall = w.height() if w.minimumHeight() == w.maximumHeight() else max(w.sizeHint().height(), w.minimumHeight())
    if (w.width(), w.height()) != (width, tall):
        _resize(w, width, tall)
    name = f"p{key}:{taken.n}"
    if taken.old or name not in have:
        if later:
            return "", tall
        taken.old = False
        img = _drawn(w, width, tall)
        look = _checksum(img)
        if name not in have or look != taken.look:
            taken.n += 1
            taken.look = look
            have.pop(name, None)
            name = f"p{key}:{taken.n}"
            have[name] = True
            new[name] = png(img)
    return name, tall


def stale(w: Any) -> None:
    """w's picture has the colors of another theme."""
    taken = getattr(w, "_kc_web", None)
    if taken is not None:
        taken.old = True


def _watched(w: Any) -> Taken:
    """Its update() also says so here: nothing is drawn while it is unseen."""
    taken = getattr(w, "_kc_web", None)
    if taken is None:
        taken = w._kc_web = Taken()
        update = w.update

        def noted(*args: Any) -> None:
            taken.old = True
            update(*args)

        w.update = noted
    return taken


def _resize(w: Any, width: int, tall: int) -> None:
    """(Qt tells an unseen widget its size only once it is shown)"""
    old = w.size()
    w.resize(width, tall)
    QApplication.sendEvent(w, QResizeEvent(QSize(width, tall), old))


def _drawn(w: Any, width: int, tall: int) -> Any:
    """At the screen's pixels, without a background of its own: the card's color is under it."""
    screen = QGuiApplication.primaryScreen()
    k = max(2.0, float(screen.devicePixelRatio())) if screen is not None else 3.0
    img = QImage(round(width * k), round(tall * k), QImage.Format.Format_ARGB32_Premultiplied)
    img.setDevicePixelRatio(k)
    img.fill(Qt.GlobalColor.transparent)
    w.ensurePolished()
    # (render() takes w, and with it the tabs it is in, for shown: the window would lay itself out for that and halve
    # the web page's height, only to give it back at the next event)
    box = w.window().layout()
    if box is not None:
        box.setEnabled(False)
    try:
        w.render(img, QPoint(0, 0), QRegion(), QWidget.RenderFlag.DrawChildren)
    finally:
        if box is not None:
            box.setEnabled(True)
    return img


def _checksum(img: Any) -> int:
    bits = img.constBits()
    bits.setsize(img.sizeInBytes())
    return zlib.crc32(bits)


def png(img: Any) -> str:
    """As a data: address. Written here with zlib's quickest level: a fifth of the time Qt's own writer takes."""
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h, step = img.width(), img.height(), img.bytesPerLine()
    bits = img.constBits()
    bits.setsize(step * h)
    raw = memoryview(bits)

    def part(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(data, zlib.crc32(kind)))

    # (before each line of pixels its filter: 0, none)
    lines = b"".join([x for at in range(0, step * h, step) for x in (b"\0", raw[at : at + 4 * w])])
    file = (
        b"\x89PNG\r\n\x1a\n"
        + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
        + part(b"IDAT", zlib.compress(lines, 1))
        + part(b"IEND", b"")
    )
    return "data:image/png;base64," + base64.b64encode(file).decode("ascii")
