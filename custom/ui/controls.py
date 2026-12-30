"""The controls in the kit's rows: numbers with − | +, sliders, choices, and the row itself where a tap runs its
control.

A number is a value in grey with one − | + pill, a choice shows its value in grey and opens a menu at the row (a long
list opens a page), and a switch is a QCheckBox that the style sheet draws. `set_value` shows a value without telling
anyone.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QCheckBox,
    QColor,
    QComboBox,
    QEvent,
    QFrame,
    QHBoxLayout,
    QIcon,
    QLabel,
    QPainter,
    QPoint,
    QPointF,
    QPushButton,
    QRectF,
    QSignalBlocker,
    QSize,
    QSizePolicy,
    QSpinBox,
    Qt,
    QWidget,
    pyqtSignal,
    qconnect,
)

from ..core import guard
from ..core.state import is_night
from .fit import keep_short
from .look import INSET, KNOB_H, KNOB_W, NO_LIMIT, ROW_H, STEP_H, STEP_W, palette
from .pictures import pixmap, round_pen

MENU_LIMIT = 12  # choices up to this many open a menu, more a page
FAR = 4000  # px from a slider that no finger reaches


def no_taps(*widgets: QWidget) -> None:
    """What lies on a button and leaves its taps to it."""
    for w in widgets:
        w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)


class ElidedLabel(QLabel):
    """One line that ends in … (or loses its middle) when its row is too narrow. The whole text stays in the kcFull
    property (the settings search reads it)."""

    def __init__(self, text: str, mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight) -> None:
        super().__init__(text)
        self._full = text
        self._mode = mode
        self.setProperty("kcFull", text)
        policy = self.sizePolicy()
        policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
        self.setSizePolicy(policy)
        self.setMinimumWidth(24)

    def setText(self, text: str) -> None:  # noqa: N802
        self._full = text
        self.setProperty("kcFull", text)
        QLabel.setText(self, text)
        self._fit()

    def sizeHint(self) -> QSize:  # noqa: N802
        # the whole text's width: a row with room shows it all
        return QSize(self.fontMetrics().horizontalAdvance(self._full) + 2, super().sizeHint().height())

    @guard.safe()
    def resizeEvent(self, evt: Any) -> None:  # noqa: N802
        super().resizeEvent(evt)
        self._fit()

    @guard.safe()
    def changeEvent(self, evt: Any) -> None:  # noqa: N802
        super().changeEvent(evt)
        if evt is not None and evt.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._fit()

    def _fit(self) -> None:
        room = self.contentsRect().width()
        shown = self._full if room <= 0 else self.fontMetrics().elidedText(self._full, self._mode, room)
        if shown != QLabel.text(self):
            QLabel.setText(self, shown)


# --- numbers ------------------------------------------------------------------------------------


class StepButtons(QFrame):
    """One pill, − on the left half, + on the right, a short divider between. Holding a half repeats. stepped(±1)."""

    stepped = pyqtSignal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("kcStepper")
        self.setFixedSize(STEP_W, STEP_H)
        self.minus, self.plus = self._half("left", -1), self._half("right", 1)
        divider = QFrame()
        divider.setObjectName("kcStepDiv")
        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.minus)
        box.addWidget(divider, 0, Qt.AlignmentFlag.AlignVCenter)
        box.addWidget(self.plus)
        self.set_limits(True, True)

    def _half(self, side: str, delta: int) -> QPushButton:
        button = QPushButton()
        button.setObjectName("kcStep")
        button.setProperty("kcHalf", side)
        button.setIconSize(QSize(14, 14))
        button.setAutoRepeat(True)
        button.setAutoRepeatDelay(400)
        button.setAutoRepeatInterval(90)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        qconnect(button.clicked, lambda _=False: self.stepped.emit(delta))
        return button

    def set_limits(self, down: bool, up: bool) -> None:
        """Whether there is a step to take down, and up."""
        night = is_night()
        for button, name, ok in ((self.minus, "minus", down), (self.plus, "plus", up)):
            button.setEnabled(ok)
            button.setIcon(QIcon(pixmap(name if ok else f"{name}-off", night)))

    def restyle(self) -> None:
        self.set_limits(self.minus.isEnabled(), self.plus.isEnabled())


class Stepper(QWidget):
    """A number with a pill to step it."""

    valueChanged = pyqtSignal(int)
    zero = ""  # what 0 reads as ("Off")

    def __init__(self, value: int, low: int, high: int, step: int = 1, suffix: str = "") -> None:
        super().__init__()
        self._low, self._high, self._step, self._suffix = low, high, step, suffix
        self._value = self._held(value)
        box = QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(12)
        self.label = QLabel()
        self.label.setObjectName("kcStepValue")
        self.label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.buttons = StepButtons()
        self.minus, self.plus = self.buttons.minus, self.buttons.plus
        qconnect(self.buttons.stepped, self._bump)
        box.addWidget(self.label)
        box.addWidget(self.buttons)
        self._show()

    def _held(self, value: Any) -> int:
        return max(self._low, min(self._high, int(value)))

    def _bump(self, direction: int) -> None:
        new = self._held(self._value + direction * self._step)
        if new != self._value:
            self.set_value(new)
            self.valueChanged.emit(new)

    def _show(self) -> None:
        self.label.setText(self.zero if self.zero and not self._value else f"{self._value}{self._suffix}")
        self._limits(self.isEnabled())

    def _limits(self, on: bool) -> None:
        self.buttons.set_limits(on and self._value > self._low, on and self._value < self._high)

    def setEnabled(self, on: bool) -> None:  # noqa: N802
        super().setEnabled(on)
        self._limits(on)

    def value(self) -> int:
        return self._value

    def set_value(self, value: Any) -> None:
        self._value = self._held(value)
        self._show()


def stepper_for(spin: QSpinBox) -> QWidget:
    """One of Anki's spin boxes as a number of the kit's: its value as plain grey text, still editable by typing, then
    the pill, which steps the spin box itself (Anki reads and saves it)."""
    holder = QWidget()
    box = QHBoxLayout(holder)
    box.setContentsMargins(0, 0, 0, 0)
    box.setSpacing(10)
    spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
    spin.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    spin.setProperty("kcSpin", True)
    spin.setFrame(False)
    # Anki's form caps some at 170 px, and "4 hours past midnight" needs 180
    spin.setMaximumWidth(NO_LIMIT)
    buttons = StepButtons()
    holder.kc_buttons = buttons  # type: ignore[attr-defined]

    def limits(_value: int = 0) -> None:
        on = spin.isEnabled()
        buttons.set_limits(on and spin.value() > spin.minimum(), on and spin.value() < spin.maximum())

    qconnect(buttons.stepped, lambda d: (spin.stepBy(d), spin.editingFinished.emit()))
    qconnect(spin.valueChanged, limits)
    limits()
    box.addWidget(spin, 1)
    box.addWidget(buttons, 0, Qt.AlignmentFlag.AlignVCenter)
    return holder


class Slider(QWidget):
    """A thin track filled up to a wide white knob. moved(v) while a finger slides it, released(v) once, when it lets
    go, or cancelled(v), back at v, when the page scrolled instead. A drag up or down scrolls the page: the page's
    scroller gives sideways drags to what is under the finger."""

    moved = pyqtSignal(int)
    released = pyqtSignal(int)
    cancelled = pyqtSignal(int)

    def __init__(self, value: int, low: int = 0, high: int = 100) -> None:
        super().__init__()
        self._low, self._high = low, high
        self._value = max(low, min(high, int(value)))
        self._down = False
        self._before = self._value  # what it was as the finger came down
        self.setMinimumHeight(44)
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def value(self) -> int:
        return self._value

    def set_value(self, value: Any) -> None:
        self._value = max(self._low, min(self._high, int(value)))
        self.update()

    def _span(self) -> tuple[float, float]:
        """Where the knob's middle is at the low end, and how far it goes from there."""
        return KNOB_W / 2 + 1, max(1.0, self.width() - KNOB_W - 2)

    def _to(self, x: float) -> None:
        left, room = self._span()
        part = max(0.0, min(1.0, (x - left) / room))
        value = round(self._low + part * (self._high - self._low))
        if value != self._value:
            self._value = value
            self.update()
            self.moved.emit(value)

    def mousePressEvent(self, evt: Any) -> None:  # noqa: N802
        self._down, self._before = True, self._value
        self._to(evt.position().x())
        evt.accept()

    def mouseMoveEvent(self, evt: Any) -> None:  # noqa: N802
        if self._down and not self._away(evt):
            self._to(evt.position().x())
            evt.accept()

    def mouseReleaseEvent(self, evt: Any) -> None:  # noqa: N802
        if not self._down:
            return
        self._down = False
        evt.accept()
        if self._away(evt):  # a scroll after all: as it was, and nothing chosen
            self.set_value(self._before)
            self.cancelled.emit(self._value)
            return
        self._to(evt.position().x())
        self.released.emit(self._value)

    def _away(self, evt: Any) -> bool:
        """The release Qt's scroller sends, far off the screen, when it takes a touch over. Its place isn't a finger's:
        read as one, a scroll that began on the slider would set it to its low end."""
        at = evt.position()
        return not (-FAR < at.x() < self.width() + FAR and -FAR < at.y() < self.height() + FAR)

    @guard.safe()
    def paintEvent(self, _evt: Any) -> None:  # noqa: N802
        c = palette(is_night())
        left, room = self._span()
        x = left + room * (self._value - self._low) / max(1, self._high - self._low)
        y = self.height() / 2
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        if not self.isEnabled():
            p.setOpacity(0.45)
        p.setBrush(QColor(c["off"]))
        p.drawRoundedRect(QRectF(1, y - 3, self.width() - 2, 6), 3, 3)
        p.setBrush(QColor(c["accent"]))
        p.drawRoundedRect(QRectF(1, y - 3, x - 1, 6), 3, 3)
        knob = QRectF(x - KNOB_W / 2, y - KNOB_H / 2, KNOB_W, KNOB_H)
        for grow, alpha in ((1.5, 16), (0.75, 34)):  # a soft edge, drawn (no effect object)
            p.setBrush(QColor(0, 0, 0, alpha))
            p.drawRoundedRect(knob.adjusted(-grow, -grow + 1, grow, grow + 1), KNOB_H / 2 + grow, KNOB_H / 2 + grow)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(knob, KNOB_H / 2, KNOB_H / 2)
        p.end()


# --- choices ------------------------------------------------------------------------------------


def popup_choices(
    anchor: QWidget,
    options: list[tuple[str, bool]],
    chosen: Callable[[int], None],
    shown: Callable[[int], None] | None = None,
) -> None:
    """A menu of (choice, whether it is the current one) under anchor's right end. shown(i) runs as a choice is tapped
    (the row shows it), chosen(i) once the menu is off the screen."""
    from . import menus

    rows = [
        (text, lambda i=i: chosen(i), ticked, None if shown is None else lambda i=i: shown(i))
        for i, (text, ticked) in enumerate(options)
    ]
    menus.show(anchor, rows, anchor.mapToGlobal(QPoint(anchor.width(), anchor.height())), align_right=True)


def menu_combo(combo: QComboBox) -> None:
    """A combo box that opens the kit's menu instead of Qt's list."""
    if combo.property("kcPopup"):
        return
    combo.setProperty("kcPopup", True)

    def show_popup() -> None:
        if not combo.isEnabled() or combo.count() == 0:
            return
        old = combo.currentIndex()

        def shown(i: int) -> None:
            # the row shows the choice before the menu has gone; Anki hears of it (chosen) once it is off the screen
            if i != old:
                blocked = QSignalBlocker(combo)
                combo.setCurrentIndex(i)
                blocked.unblock()

        def chosen(i: int) -> None:
            try:
                if i == old or combo.currentIndex() != i:
                    return
                blocked = QSignalBlocker(combo)
                combo.setCurrentIndex(old)
                blocked.unblock()
                combo.setCurrentIndex(i)
            except RuntimeError:  # Preferences closed meanwhile
                pass

        popup_choices(combo, [(combo.itemText(i), i == old) for i in range(combo.count())], chosen, shown)

    combo.showPopup = show_popup  # type: ignore[method-assign]


class PickerRow(QPushButton):
    """A row that shows its current choice in grey. With a few choices a tap opens a menu at the row (up and down
    chevrons); with many, the list of choices as a page (opened(row); a chevron)."""

    def __init__(
        self,
        text: str,
        options: dict[str, str],
        current: str,
        opened: Callable[[PickerRow], None] | None,
        chosen: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__()
        self.setObjectName("kcNav")
        self.title = text
        self.options = dict(options)
        self._key = current if current in options else next(iter(options))
        self._opened, self._chosen = opened, chosen
        self.menu_mode = chosen is not None and (len(options) <= MENU_LIMIT or opened is None)
        name = QLabel(text)
        keep_short(name)
        self.detail = QLabel()
        self.detail.setObjectName("kcValue")
        self.mark = QLabel()
        no_taps(name, self.detail, self.mark)
        h = QHBoxLayout(self)
        h.setContentsMargins(INSET, 0, INSET, 0)
        h.setSpacing(8)
        h.addWidget(name, 1)
        h.addWidget(self.detail)
        h.addWidget(self.mark)
        self.setMinimumHeight(ROW_H)
        self.restyle()
        self._show()
        qconnect(self.clicked, lambda _=False: self._tapped())

    def restyle(self) -> None:
        self.mark.setPixmap(pixmap("updown" if self.menu_mode else "chevron", is_night()))

    def _tapped(self) -> None:
        if not self.menu_mode:
            if self._opened is not None:
                self._opened(self)
            return
        keys, was, chosen = list(self.options), self._key, self._chosen

        def pick(i: int) -> None:
            if keys[i] != was and chosen is not None:
                chosen(keys[i])

        choices = [(self.options[key], key == was) for key in keys]
        popup_choices(self.detail, choices, pick, lambda i: self.set_value(keys[i]))

    def _show(self) -> None:
        self.detail.setText(self.options.get(self._key, ""))
        self.setAccessibleName(f"{self.title}, {self.detail.text()}")

    def value(self) -> str:
        return self._key

    def set_value(self, key: Any) -> None:
        key = key if key in self.options else str(key)  # (Processor Cores: a number, its options' names text)
        if key in self.options:
            self._key = key
            self._show()


# --- rows ---------------------------------------------------------------------------------------


class TapRow(QWidget):
    """A row whose whole width takes the tap of the control at its end, which is 32 px of the row's 52 and may be as
    narrow as a switch. tap(x) runs the control; the control's own taps never come here."""

    tap: Callable[[int], None] | None = None
    _down = False

    def __init__(self) -> None:
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # (a found row's flash, kcFlash)

    def tap_switch(self, check: QCheckBox) -> None:
        self.tap = lambda _x: check.click() if check.isEnabled() else None

    def mousePressEvent(self, e: Any) -> None:  # noqa: N802
        self._down = e.button() == Qt.MouseButton.LeftButton and self.tap is not None
        e.setAccepted(self._down)

    def mouseReleaseEvent(self, e: Any) -> None:  # noqa: N802
        # (a drag that scrolls: the scroller lets the press go far outside the row)
        down, self._down = self._down, False
        if down and self.tap is not None and self.rect().contains(e.position().toPoint()):
            self.tap(int(e.position().x()))


class Fold(QWidget):
    """The handle under a picture over a page: a tap folds the picture away or brings it back, on every page (webpage
    has the web page's own)."""

    def __init__(self, picture: QWidget) -> None:
        super().__init__()
        self.picture = picture
        self.setFixedHeight(26)
        self._apply()

    def _apply(self) -> None:
        from ..config import settings

        self.folded = bool(settings().get("previews_folded"))
        self.picture.setVisible(not self.folded)
        self.setAccessibleName("Show preview" if self.folded else "Hide preview")
        self.update()

    def showEvent(self, event: Any) -> None:  # noqa: N802
        super().showEvent(event)
        self._apply()  # (another page's handle may have been the last)

    def mousePressEvent(self, event: Any) -> None:  # noqa: N802
        event.accept()

    def mouseReleaseEvent(self, event: Any) -> None:  # noqa: N802
        if self.rect().contains(event.position().toPoint()):
            from ..config import save

            save({"previews_folded": not self.folded})
            self._apply()

    @guard.safe()
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(round_pen(palette(is_night())["sub"], 2.4))
        x, y, up = self.width() / 2, self.height() / 2, -2.2 if self.folded else 2.2
        if self.folded:
            wide = self.fontMetrics().horizontalAdvance("Preview")
            p.drawText(self.rect().adjusted(0, 0, -30, 0), int(Qt.AlignmentFlag.AlignCenter), "Preview")
            x += wide / 2 + 4
        p.drawPolyline([QPointF(x - 9, y + up), QPointF(x, y - up), QPointF(x + 9, y + up)])
