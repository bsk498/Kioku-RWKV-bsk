"""The rows whose value is picked from a menu, from the colour panel, or by pressing keys."""

from __future__ import annotations

from collections.abc import Sequence

from aqt.qt import (
    QColor,
    QColorDialog,
    QEvent,
    QHBoxLayout,
    QKeySequence,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMenu,
    QPoint,
    Qt,
    QTimer,
    QWidget,
    pyqtSignal,
)

from ..device import TOUCH
from .controls import ClearButton, Icon, Swatch
from .glyphs import swatch_icon
from .palette import Palette, faded, own
from .rows import Row
from .sizes import CTRL_H

COLOR_PRESETS = [
    ("Red", "#e5484d"),
    ("Orange", "#f59e0b"),
    ("Yellow", "#eab308"),
    ("Green", "#22a55b"),
    ("Teal", "#14b8a6"),
    ("Blue", "#3b82f6"),
    ("Indigo", "#6366f1"),
    ("Purple", "#a855f7"),
    ("Pink", "#ec4899"),
    ("Grey", "#6b7280"),
]


def _beside(*widgets: QWidget, spacing: int) -> QWidget:
    box = QWidget()
    h = QHBoxLayout(box)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(spacing)
    for w in widgets:
        h.addWidget(w)
    return box


class MenuRow(Row):
    """A row that shows its value and opens a menu of others when it is pressed."""

    changed = pyqtSignal()

    def __init__(self, title: str, right: QWidget, spacing: int):
        self.value_label = QLabel()
        self.value_label.setObjectName("rtValue")
        control = _beside(self.value_label, right, spacing=spacing)
        control.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        super().__init__(title, control=control, clickable=True)
        self.clicked.connect(self.open_menu)

    def value(self) -> str:
        return self._value

    def set_value(self, value: str) -> None:
        self._value = value
        self._show()

    def pick(self, value: str) -> None:
        if value != self._value:
            self.set_value(value)
            self.changed.emit()

    def _show(self) -> None:
        raise NotImplementedError

    def _fill(self, menu: QMenu) -> None:
        raise NotImplementedError

    def open_menu(self) -> None:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._fill(menu)
        x = max(0, self.width() - menu.sizeHint().width() - 8)
        menu.popup(self.mapToGlobal(QPoint(x, self.height() - 4)))


class ChoiceRow(MenuRow):
    """options: (value, label) each, or None for a dividing line."""

    def __init__(self, pal: Palette, title: str, options: Sequence[tuple[str, str] | None]):
        self.options = options
        self.names = dict(o for o in options if o)
        super().__init__(title, Icon("updown", pal.sub, 16 if TOUCH else 13), spacing=4)
        self.set_value("")

    def set_value(self, value: str) -> None:
        super().set_value(value if value in self.names else next(iter(self.names)))

    def _show(self) -> None:
        self.value_label.setText(self.names[self._value])

    def _fill(self, menu: QMenu) -> None:
        menu.setProperty("kcChecks", True)  # Kioku's menus: the tick at the left of the chosen row
        for option in self.options:
            if option is None:
                menu.addSeparator()
                continue
            value, label = option
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(value == self._value)
            action.triggered.connect(lambda _=False, value=value: self.pick(value))


class ColorRow(MenuRow):
    """A colour, or "" for the theme's own (fallback)."""

    def __init__(self, pal: Palette, title: str, fallback: QColor | str):
        self.pal = pal
        self.fallback = own(fallback)
        self.swatch = Swatch(pal)
        super().__init__(title, self.swatch, spacing=8)
        self.set_value("")

    def set_value(self, value: str | None) -> None:
        super().set_value(value or "")

    def _preset(self) -> str | None:
        """The name of the colour, when it is one of the presets."""
        return next((name for name, value in COLOR_PRESETS if value.lower() == self._value.lower()), None)

    def _show(self) -> None:
        self.value_label.setText(self._preset() or "Custom" if self._value else "Theme")
        self.swatch.color = QColor(self._value) if self._value else self.fallback
        self.swatch.update()

    def _fill(self, menu: QMenu) -> None:
        ring = faded(self.pal.fg, 0.25)

        def add(label: str, color: QColor, chosen: bool, then) -> None:
            action = menu.addAction(swatch_icon(color, ring, chosen), label)
            action.setIconVisibleInMenu(True)
            action.triggered.connect(lambda _=False: then())

        preset = self._preset()
        add("Theme Colour", self.fallback, not self._value, lambda: self.pick(""))
        menu.addSeparator()
        for name, value in COLOR_PRESETS:
            add(name, QColor(value), name == preset, lambda value=value: self.pick(value))
        menu.addSeparator()
        if self._value and preset is None:
            add(f"Custom ({self._value.upper()})…", QColor(self._value), True, self._pick_custom)
        else:
            menu.addAction("Custom…").triggered.connect(lambda _=False: self._pick_custom())

    def _pick_custom(self) -> None:
        color = QColorDialog.getColor(
            QColor(self._value) if self._value else QColor(self.fallback), self, "Choose a Colour"
        )
        if color.isValid():
            self.pick(color.name())


class KeyRow(Row):
    """A keyboard shortcut: click the box and press the keys; the cross takes it away."""

    changed = pyqtSignal()

    def __init__(self, pal: Palette, title: str):
        self.clear = ClearButton(pal)
        self.clear.setToolTip("Remove this shortcut")
        self.edit = QKeySequenceEdit()
        self.edit.setObjectName("rtKeys")
        if hasattr(self.edit, "setMaximumSequenceLength"):  # (Qt 6.5)
            self.edit.setMaximumSequenceLength(1)  # one combination of keys, not a chain of them
        self.edit.setFixedSize(132 if TOUCH else 122, CTRL_H)
        super().__init__(title, control=_beside(self.clear, self.edit, spacing=2))
        self.title.setWordWrap(True)  # a long name wraps rather than push the box past the group's edge
        self.line = self.edit.findChild(QLineEdit)
        if self.line is not None:
            self.line.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.line.installEventFilter(self)
        self.clear.clicked.connect(self.edit.clear)
        self.edit.keySequenceChanged.connect(self._typed)
        self._show()

    def eventFilter(self, obj, e):
        if obj is self.line and e.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            QTimer.singleShot(0, self._show)
        return False

    def _show(self) -> None:
        """What an empty box says too: Qt puts its own prompt back whenever the keys change."""
        self.clear.setVisible(not self.edit.keySequence().isEmpty())
        if self.line is not None:
            self.line.setPlaceholderText("Press the Keys" if self.line.hasFocus() else "None")

    def _typed(self, *_) -> None:
        self._show()
        self.changed.emit()

    def value(self) -> str:
        return self.edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText)

    def set_value(self, text: str | None) -> None:
        self.edit.setKeySequence(QKeySequence(text or ""))
        self._show()
