"""The controls the settings are made of, painted as iOS draws them: switch, segmented control, buttons, icons."""

from __future__ import annotations

from collections.abc import Sequence

from aqt.qt import (
    QAbstractButton,
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPainterPath,
    QPen,
    QRectF,
    QSize,
    QSizePolicy,
    Qt,
    QVariantAnimation,
    QWidget,
    pyqtSignal,
)

from ..device import TOUCH
from .glyphs import paint_badge, paint_glyph
from .palette import Palette, faded, mix, own
from .sizes import CTRL_H, KNOB_H, KNOB_W, SEG_H, SWITCH_H, SWITCH_W, TEXT

WHITE = QColor("#ffffff")
OFF = 0.45  # how strongly a control that is greyed out is drawn


def font(widget: QWidget, px: int, weight: QFont.Weight | None = None) -> QFont:
    f = QFont(widget.font())
    f.setPixelSize(px)
    if weight is not None:
        f.setWeight(weight)
    return f


def painter(widget: QWidget, disabled: float = 1.0) -> QPainter:
    """disabled: how strongly it paints while the widget is greyed out."""
    p = QPainter(widget)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if not widget.isEnabled():
        p.setOpacity(disabled)
    return p


def capsule(rect: QRectF, radius: float | None = None) -> QPainterPath:
    """A rounded rectangle; its ends are half circles when no radius is given."""
    path = QPainterPath()
    r = rect.height() / 2 if radius is None else radius
    path.addRoundedRect(rect, r, r)
    return path


def centred(widget: QWidget, size: float) -> QRectF:
    return QRectF((widget.width() - size) / 2, (widget.height() - size) / 2, size, size)


class KeyFocus:
    """Remembers whether the focus arrived by the keyboard: only then is a focus ring drawn, so nothing is ringed
    just because the tab opened or something was clicked."""

    _by_key = False

    def focusInEvent(self, e) -> None:
        self._by_key = e.reason() in (
            Qt.FocusReason.TabFocusReason,
            Qt.FocusReason.BacktabFocusReason,
            Qt.FocusReason.ShortcutFocusReason,
        )
        super().focusInEvent(e)
        self._focus_changed()

    def focusOutEvent(self, e) -> None:
        self._by_key = False
        super().focusOutEvent(e)
        self._focus_changed()

    def _focus_changed(self) -> None:
        self.update()

    def ring(self) -> bool:
        return self._by_key and self.hasFocus()

    def paint_ring(self, p: QPainter, shape: QPainterPath) -> None:
        if self.ring():
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(self.pal.accent, 2))
            p.drawPath(shape)


def _pressable(widget: QWidget, keyboard: bool = True) -> None:
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setFocusPolicy(Qt.FocusPolicy.TabFocus if keyboard else Qt.FocusPolicy.NoFocus)


class Icon(QWidget):
    """A line icon in one colour."""

    def __init__(self, name: str, color: QColor | str, size: int = 16):
        super().__init__()
        self.name = name
        self.color = own(color)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        color = self.color if self.isEnabled() else faded(self.color, OFF)
        paint_glyph(QPainter(self), self.name, QRectF(self.rect()), color)


class Badge(QWidget):
    """A page's icon, in a square of its colour."""

    def __init__(self, glyph: str, color: str, size: int):
        super().__init__()
        self.glyph = glyph
        self.color = QColor(color)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        paint_badge(QPainter(self), QRectF(self.rect()), self.glyph, self.color)


class Swatch(QWidget):
    """The colour at the right of a colour row."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        self.color = QColor("#888888")
        self.setFixedSize(*((28, 28) if TOUCH else (20, 20)))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        p = painter(self, OFF)
        p.setPen(QPen(faded(self.pal.fg, 0.14), 1))
        p.setBrush(self.color)
        p.drawEllipse(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5))


class Switch(KeyFocus, QAbstractButton):
    """An on/off switch: tap or click it, or press Space when it has the focus."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        self.setCheckable(True)
        _pressable(self)
        self.setFixedSize(SWITCH_W, SWITCH_H)
        self._at = 0.0  # where the knob is: 0 off, 1 on
        self._slide = QVariantAnimation(self)
        self._slide.setDuration(130)
        self._slide.valueChanged.connect(self._knob_to)
        self.toggled.connect(self._moved)

    def sizeHint(self):
        return QSize(SWITCH_W, SWITCH_H)

    def _knob_to(self, at) -> None:
        self._at = float(at)
        self.update()

    def _moved(self, on: bool) -> None:
        self._slide.stop()
        if self.isVisible():
            self._slide.setStartValue(self._at)
            self._slide.setEndValue(float(on))
            self._slide.start()
        else:
            self._knob_to(on)

    def paintEvent(self, e) -> None:
        """A capsule track and a capsule knob with a soft shadow."""
        p = painter(self, OFF)
        w, h = float(self.width()), float(self.height())
        p.fillPath(capsule(QRectF(0, 0, w, h)), mix(self.pal.on, self.pal.off, self._at))
        inset = (h - KNOB_H) / 2
        knob = QRectF(inset + (w - 2 * inset - KNOB_W) * self._at, inset, KNOB_W, KNOB_H)
        for down, alpha in ((1.5, 22), (0.5, 26)):
            p.fillPath(capsule(knob.translated(0, down)), QColor(0, 0, 0, alpha))
        p.fillPath(capsule(knob), WHITE)
        self.paint_ring(p, capsule(QRectF(1, 1, w - 2, h - 2)))


class Segmented(KeyFocus, QWidget):
    """Two or three choices side by side; the chosen one is raised. options: [(key, label)]"""

    changed = pyqtSignal()

    def __init__(self, pal: Palette, options: Sequence[tuple[str, str]]):
        super().__init__()
        self.pal = pal
        self.keys = [key for key, _ in options]
        self.labels = [label for _, label in options]
        self._chosen = 0
        _pressable(self)
        self._px = 14 if TOUCH else 12
        measure = QFontMetrics(font(self, self._px, QFont.Weight.DemiBold))
        self._parts, x = [], 2
        for label in self.labels:
            w = measure.horizontalAdvance(label) + (30 if TOUCH else 22)
            self._parts.append(QRectF(x, 2, w, SEG_H - 4))
            x += w
        self.setFixedSize(x + 2, SEG_H)

    def value(self) -> str:
        return self.keys[self._chosen]

    def set_value(self, key: str) -> None:
        self._chosen = self.keys.index(key) if key in self.keys else 0
        self.update()

    def _pick(self, i: int) -> None:
        i = max(0, min(len(self.keys) - 1, i))
        if i != self._chosen:
            self._chosen = i
            self.update()
            self.changed.emit()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            x = e.position().x()
            self._pick(sum(1 for part in self._parts if x >= part.left()) - 1)

    def keyPressEvent(self, e) -> None:
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1}.get(e.key())
        if step is None:
            super().keyPressEvent(e)
        else:
            self._pick(self._chosen + step)

    def paintEvent(self, e) -> None:
        p = painter(self, OFF)
        w, h = float(self.width()), float(self.height())
        p.fillPath(capsule(QRectF(0, 0, w, h)), self.pal.field)
        for i, (part, label) in enumerate(zip(self._parts, self.labels)):
            chosen = i == self._chosen
            if chosen:
                p.fillPath(capsule(part.translated(0, 1)), QColor(0, 0, 0, 20))
                p.fillPath(capsule(part), self.pal.raised)
            p.setPen(self.pal.fg)
            p.setFont(font(self, self._px, QFont.Weight.DemiBold if chosen else QFont.Weight.Medium))
            p.drawText(part, Qt.AlignmentFlag.AlignCenter, label)
        self.paint_ring(p, capsule(QRectF(1, 1, w - 2, h - 2)))


class ClearButton(QAbstractButton):
    """The cross that empties a box."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        self.setFixedSize(28, CTRL_H)
        _pressable(self, keyboard=False)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)

    def paintEvent(self, e) -> None:
        p = painter(self)
        if self.isEnabled() and (self.isDown() or (self.underMouse() and not TOUCH)):
            behind = capsule(QRectF(self.rect()).adjusted(2, 2, -2, -2), 6)
            p.fillPath(behind, faded(self.pal.fg, 0.16 if self.isDown() else 0.08))
        paint_glyph(p, "x", centred(self, 12), self.pal.sub if self.isEnabled() else faded(self.pal.sub, 0.3), 2.2)


class RoundButton(KeyFocus, QAbstractButton):
    """The green + or the red − beside a field."""

    def __init__(self, pal: Palette):
        super().__init__()
        self.pal = pal
        self.adding = False
        self.setFixedSize(*((24, 24) if TOUCH else (20, 20)))
        _pressable(self)

    def paintEvent(self, e) -> None:
        p = painter(self)
        if self.isDown():
            p.setOpacity(0.6)
        disc = QPainterPath()
        disc.addEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        p.fillPath(disc, self.pal.on if self.adding else self.pal.danger)
        paint_glyph(p, "plus" if self.adding else "minus", centred(self, (self.width() - 2) * 0.6), WHITE, 3.0)
        self.paint_ring(p, disc)


class LinkButton(KeyFocus, QAbstractButton):
    """Text that acts: Undo Changes, Reset All Settings…"""

    def __init__(self, pal: Palette, text: str, color: QColor):
        super().__init__()
        self.pal = pal
        self.setText(text)
        self.color = own(color)
        _pressable(self)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

    def sizeHint(self):
        measure = QFontMetrics(font(self, TEXT))
        return QSize(measure.horizontalAdvance(self.text()) + 4, max(CTRL_H, measure.height() + 8))

    def paintEvent(self, e) -> None:
        p = painter(self)
        p.setFont(font(self, TEXT))
        if not self.isEnabled():
            p.setPen(faded(self.pal.sub, 0.6))
        else:
            p.setPen(faded(self.color, 0.5) if self.isDown() else self.color)
        left = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        p.drawText(QRectF(2, 0, self.width() - 2, self.height()), left, self.text())
        if self.ring():
            p.setPen(QPen(self.pal.accent, 1))
            p.drawLine(2, self.height() - 4, self.width() - 2, self.height() - 4)
