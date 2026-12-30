"""The rows' icons in Preferences and Phone, as in iOS Settings: a white shape on a coloured rounded square.

The shapes are drawn for the kit, on a grid of 24. Each icon is drawn once and kept; where QtSvg is missing the rows go
without.
"""

from __future__ import annotations

import logging
from functools import cache

from aqt.qt import QByteArray, QColor, QPainter, QPainterPath, QPixmap, QRectF, Qt

from .look import SCALE

logger = logging.getLogger(__name__)

SIZE = 30  # points, as iOS 26 Settings
RADIUS = 7.5
INSET = 0.17  # of the square, round the shape

_S = 'fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"'
_F = 'fill="#fff"'

GLYPHS = {
    # Preferences
    "appearance": f'<circle cx="12" cy="12" r="8" {_S}/><path d="M12 4a8 8 0 0 1 0 16z" {_F}/>',
    "review": f'<rect x="4" y="7" width="12" height="13" rx="2" {_S}/><path d="M8 4h10a2 2 0 0 1 2 2v11" {_S}/>',
    "editing": f'<path d="M5 19l1-4L16 5l3 3L9 18z" {_S}/><path d="M14 7l3 3" {_S}/>',
    "network": f'<circle cx="12" cy="12" r="8" {_S}/><ellipse cx="12" cy="12" rx="3.5" ry="8" {_S}/>'
    f'<path d="M4 12h16" {_S}/>',
    "backups": f'<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3" {_S}/><path d="M4 4v4h4" {_S}/><path d="M12 8v4l3 2" {_S}/>',
    "services": f'<rect x="4" y="4" width="7" height="7" rx="1.5" {_F}/><rect x="13" y="4" width="7" '
    f'height="7" rx="1.5" {_F}/><rect x="4" y="13" width="7" height="7" rx="1.5" {_F}/>'
    f'<rect x="13" y="13" width="7" height="7" rx="1.5" {_S}/>',
    "labs": f'<path d="M9 4h6M10 4v5l-5 9a1.5 1.5 0 0 0 1.3 2h11.4a1.5 1.5 0 0 0 1.3-2l-5-9V4" {_S}/>'
    f'<path d="M7.5 15h9" {_S}/>',
    "phone": f'<rect x="7" y="3" width="10" height="18" rx="2.5" {_S}/><path d="M11 18h2" {_S}/>',
    # a gear
    "advanced": f'<circle cx="12" cy="12" r="5" {_S}/><circle cx="12" cy="12" r="1.8" {_F}/>'
    f'<path d="M12 3.5v2.5M12 18v2.5M3.5 12H6M18 12h2.5M6 6l1.8 1.8M16.2 16.2L18 18'
    f'M6 18l1.8-1.8M16.2 7.8L18 6" {_S}/>',
    # Phone
    "answer_bar": f'<rect x="3" y="5" width="18" height="14" rx="2" {_S}/>'
    f'<path d="M6 15h2.5M10.75 15h2.5M15.5 15H18" stroke="#fff" stroke-width="3" '
    f'stroke-linecap="round"/>',
    "card_text": f'<path d="M3 19l5-13 5 13M4.8 14.5h6.4" {_S}/><path d="M15 19l3-7.5 3 7.5M16 16.5h4" {_S}/>',
    "top_bar": f'<rect x="3" y="5" width="18" height="14" rx="2" {_S}/><path d="M3 9.5h18" {_S}/>'
    f'<path d="M5 5h14a2 2 0 0 1 2 2v2.5H3V7a2 2 0 0 1 2-2z" {_F}/>',
    "gestures": f'<circle cx="12" cy="12" r="3" {_F}/><circle cx="12" cy="12" r="7.5" {_S}/>',
    "usage": f'<path d="M4 20V13M9.3 20V8M14.7 20v-9M20 20V5" {_S}/>',
    "rwkv": f'<path d="M3 16l4.5-6 4 4.5L16 6l5 8" {_S}/><circle cx="16" cy="6" r="1.6" {_F}/>',
    "remaining": f'<circle cx="12" cy="13" r="7.5" {_S}/><path d="M12 9v4l2.5 2" {_S}/><path d="M10 3h4" {_S}/>',
    # a swatch and its brush stroke
    "design": f'<path d="M12 3.6a8.4 8.4 0 1 0 0 16.8c1.7 0 2-1.1 1.5-2.1-.7-1.4.1-2.8 1.7-2.8h2.1a3.1 3.1 0 0 0 '
    f'3.1-3.1C20.4 7.2 16.6 3.6 12 3.6z" {_S}/><circle cx="8" cy="11" r="1.3" {_F}/>'
    f'<circle cx="11.5" cy="7.8" r="1.3" {_F}/><circle cx="15.6" cy="9.6" r="1.3" {_F}/>',
    # a stack of decks
    "decks": f'<rect x="3.5" y="9.5" width="17" height="10.5" rx="2.5" {_S}/><path d="M6 6.4h12M8.2 3.4h7.6" {_S}/>',
    # two arrows in a circle
    "start": f'<path d="M19.6 10.2A8 8 0 0 0 5.4 7.6M4.4 13.8a8 8 0 0 0 14.2 2.6" {_S}/>'
    f'<path d="M5 3.6v4.2h4.2M19 20.4v-4.2h-4.2" {_S}/>',
    # a sparkle
    "whatsnew": f'<path d="M12 3l2.2 6.3L20.5 12l-6.3 2.2L12 20.5l-2.2-6.3L3.5 12l6.3-2.7z" {_F}/>',
}

COLOURS = {  # iOS 26's system colours
    "appearance": "#0088ff",
    "review": "#ff8d28",
    "editing": "#34c759",
    "network": "#00c3d0",
    "backups": "#6155f5",
    "services": "#cb30e0",
    "labs": "#ff2d55",
    "phone": "#8e8e93",
    "advanced": "#636366",
    "design": "#ff2d55",
    "answer_bar": "#00c8b3",
    "card_text": "#cb30e0",
    "top_bar": "#6155f5",
    "gestures": "#ff8d28",
    "whatsnew": "#6155f5",
    "usage": "#ff9500",
    "decks": "#0088ff",
    "start": "#00c0e8",
    "rwkv": "#5e5ce6",
    "remaining": "#0088ff",
}

# Anki's Preferences tabs by their widget names (their titles are translated)
TABS = {
    "appearanceTab": "appearance",
    "tab_3": "review",
    "tab_1": "editing",
    "tab_2": "network",
    "tab": "backups",
    "tab_31": "services",
    "labsTab": "labs",
}
PHONE = {
    "Appearance": "design",
    "Decks": "decks",
    "Answer Bar": "answer_bar",
    "Cards": "card_text",
    "Top Bar": "top_bar",
    "Gestures": "gestures",
    "Start and Sync": "start",
    "Live Usage": "usage",
    "General": "advanced",
}


@cache
def pixmap(name: str) -> QPixmap | None:
    """The icon, or None when it can't be drawn."""
    try:
        from PyQt6.QtSvg import QSvgRenderer

        px = SIZE * SCALE
        image = QPixmap(px, px)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, px, px), RADIUS * SCALE, RADIUS * SCALE)
        painter.fillPath(path, QColor(COLOURS[name]))
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{GLYPHS[name]}</svg>'
        inset = px * INSET
        QSvgRenderer(QByteArray(svg.encode())).render(painter, QRectF(inset, inset, px - 2 * inset, px - 2 * inset))
        painter.end()
        image.setDevicePixelRatio(SCALE)
        return image
    except Exception:
        logger.exception("icon %s", name)
        return None
