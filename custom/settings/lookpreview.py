"""Pictures of Kioku in the settings, as they make it look now.

`LookPreview`: two small screens side by side, the deck list and a card with its answer, at the top of Appearance: the
bars, their color, the background, the covers, light or dark. `BarPreview`: the answer bar alone at its real size, at
the top of Answer Bar. Neither shows for a part that is turned off (phone.sync_previews).

Painted when a setting changes; no timer, no web view.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPointF,
    QRectF,
    QSizePolicy,
    Qt,
    QWidget,
)

from ..bars import accent, barstyle
from ..config import on, settings
from ..core import guard
from ..decks import covers, deckskin
from ..review import barsettings
from .barpicture import WIDE, AnswerBar, draw_top_bar
from .painting import box, colours, dots, night, text, toned

DECKS = (("Medicine", "32", "185"), ("Languages", "12", "48"), ("History", "0", "7"))


def draw_decks(p: QPainter, w: float, h: float, c: dict[str, str]) -> None:
    dark = night()
    box(p, QRectF(0, 0, w, h), c["page"], 0)
    ours = on("ios_pages")  # (else the deck list is Anki's: its plain page, no covers)
    rgb = deckskin.tint_rgb(night=dark) if ours else None
    if rgb is not None:
        light = QLinearGradient(0, h * 0.12, w, h * 0.8)
        one, two = deckskin.shade(dark).glow
        for at, alpha in ((0.0, 0.0), (0.3, one), (0.75, two), (1.0, 0.0)):
            glow = QColor(*rgb)
            glow.setAlphaF(alpha)
            light.setColorAt(at, glow)
        box(p, QRectF(0, 0, w, h), light, 0)
    y = draw_top_bar(p, w, c, links=not barstyle.capsule(), links_only=True) + 12
    if barstyle.capsule():
        text(p, QRectF(20, y, w - 40, 38), "Decks", c["fg"], 32, QFont.Weight.Bold, Qt.AlignmentFlag.AlignLeft)
        y += 48
    row_h = {"compact": 46, "roomy": 66}.get(deckskin.density(), 56)
    foot = h - (56 + 18 if barstyle.capsule() else 0)
    decks = DECKS[: max(1, min(len(DECKS), int((foot - 8 - y) // row_h)))]
    card = QColor(c["row"])
    if deckskin.ground(dark) is not None:
        card.setAlphaF(deckskin.shade(dark).card[3])
    inks = deckskin.inks(dark)

    def count_ink(count: str, key: str) -> str:
        name, usual = ("fg-faint", "sub") if count == "0" else (f"state-{key}", key)
        return toned(inks[name], dark) if name in inks else c[usual]

    box(p, QRectF(16, y, w - 32, row_h * len(decks)), card, 26)
    for i, (name, new, due) in enumerate(decks):
        r = QRectF(16, y + i * row_h, w - 32, row_h)
        x = r.left() + 18
        if ours and on("deck_covers"):
            a, b = covers.cover_colours(-1 - i, (1, 2, 3)[i])
            tile = QLinearGradient(x, r.center().y() - 15, x + 30, r.center().y() + 15)
            tile.setColorAt(0, QColor(a))
            tile.setColorAt(1, QColor(b))
            cover = QRectF(x, r.center().y() - 15, 30, 30)
            box(p, cover, tile, 9)
            text(p, cover, name[0], "#ffffff", 16, QFont.Weight.Bold)
            x += 42
        text(p, QRectF(x, r.top(), r.width() - 160, r.height()), name, c["fg"], 19, align=Qt.AlignmentFlag.AlignLeft)
        for count, key, right in ((new, "new", 66), (due, "review", 16)):
            text(
                p,
                QRectF(r.right() - right - 60, r.top(), 60, r.height()),
                count,
                count_ink(count, key),
                17,
                QFont.Weight.DemiBold,
                Qt.AlignmentFlag.AlignRight,
            )
        if i:
            p.setPen(QPen(QColor(127, 127, 127, 60), 1))
            p.drawLine(QPointF(r.left() + 18, r.top()), QPointF(r.right(), r.top()))
    study = QRectF(w / 2 - 80, y + row_h * len(decks) + 22, 160, 40)
    if study.bottom() < foot - 6:
        box(p, study, toned(accent.colour(dark), dark), 20)
        text(p, study, "Study Now", "#ffffff", 17, QFont.Weight.DemiBold)
    if barstyle.capsule():
        r = QRectF(barstyle.SIDE, h - 56 - 18, w - 2 * barstyle.SIDE, 56)
        box(p, r, c["bar"], 28)
        fifth = (r.width() - 8) / 5
        pill = QColor(255, 255, 255, 42) if barstyle.coloured() or dark else QColor(120, 120, 128, 40)
        box(p, QRectF(r.left() + 4, r.top() + 4, fifth, 48), pill, 24)
        for i, name in enumerate(("Decks", "Add", "Browse", "Stats", "Sync")):
            text(p, QRectF(r.left() + 4 + i * fifth, r.top(), fifth, 56), name, c["bar_fg"], 14, QFont.Weight.DemiBold)


def draw_card(p: QPainter, w: float, h: float, c: dict[str, str]) -> None:
    dark = night()
    box(p, QRectF(0, 0, w, h), c["card"], 0)
    y = draw_top_bar(p, w, c, links=True) + 40
    text(p, QRectF(0, y, w, 30), "What does an iris do?", c["fg"], 24)
    p.setPen(QPen(QColor(127, 127, 127, 120), 1))
    p.drawLine(QPointF(40, y + 50), QPointF(w - 40, y + 50))
    text(
        p,
        QRectF(0, y + 66, w, 30),
        "It sets the pupil's size",
        toned(accent.colour(dark), dark),
        24,
        QFont.Weight.DemiBold,
    )
    bar = AnswerBar(barsettings.live_settings(), w) if on("bottombar") else None
    foot = 0.0 if bar is None else bar.height
    if on("tools_overlay"):
        left = str(settings().get("tools_position")) == "left"
        at = QPointF(37 if left else w - 37, h - foot - 34)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(120, 120, 128, 80))
        p.drawEllipse(at, 21, 21)
        dots(p, at.x(), at.y(), c["sub"])
    if bar is not None:
        bar.paint(p, 0, h - foot, c)


class LookPreview(QWidget):
    """The deck list and a card, side by side."""

    PAGE_W, GAP, TALL, SHORT = 440.0, 12, 212, 136

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(self.TALL)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Preview of the deck list and a card")

    def refresh(self) -> None:
        self.update()

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        # (a phone in landscape: room for the settings under it too)
        self.setFixedHeight(self.SHORT if self.width() >= 560 and self.window().height() < 560 else self.TALL)

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            self._paint(p)
        except Exception:
            guard.logger.exception("the look's preview")
        finally:
            p.end()

    def _paint(self, p: QPainter) -> None:
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        c = colours()
        # (in landscape two wide pages, so the bars at the bottom show there too)
        wide = self.width() >= WIDE
        width = (self.width() - self.GAP) / 2 if wide else min((self.width() - self.GAP) / 2, 230.0)
        left = (self.width() - self.GAP - 2 * width) / 2
        page_w = (
            max(self.PAGE_W, width / (self.height() / (430 if self.height() > 180 else 300))) if wide else self.PAGE_W
        )
        k = width / page_w
        for i, draw in enumerate((draw_decks, draw_card)):
            r = QRectF(left + i * (width + self.GAP), 0.5, width, self.height() - 1)
            path = QPainterPath()
            path.addRoundedRect(r, 18, 18)
            p.save()
            p.setClipPath(path)
            p.translate(r.topLeft())
            p.scale(k, k)
            draw(p, page_w, r.height() / k, c)
            p.restore()
            p.setPen(QPen(QColor(127, 127, 127, 90), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)


class BarPreview(QWidget):
    """The answer bar at its real size, on the card's colour."""

    def __init__(self) -> None:
        super().__init__()
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName("Preview of the answer bar")
        self.refresh()

    @staticmethod
    def _scale() -> float:
        try:
            from ..core import pagescale

            return max(0.5, min(2.0, float(pagescale.ratio())))
        except Exception:
            return 1.0

    def refresh(self) -> None:
        self.live = barsettings.live_settings()
        self._fit()
        self.update()

    def _fit(self) -> None:
        k = self._scale()
        self.setFixedHeight(round((AnswerBar(self.live, max(1, self.width()) / k).height + 10) * k))

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._fit()

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        try:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect()), 14, 14)
            p.setClipPath(path)
            c, k = colours(), self._scale()
            p.scale(k, k)
            w, h = self.width() / k, self.height() / k
            box(p, QRectF(0, 0, w, h), c["card"], 0)
            bar = AnswerBar(self.live, w)
            bar.paint(p, 0, h - bar.height, c)
        except Exception:
            guard.logger.exception("the answer bar's preview")
        finally:
            p.end()
