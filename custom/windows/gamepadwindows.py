"""How Kioku's gamepad windows look (gamepadlook.py puts it on them as each is made): grouped cards for the lists, an
action with its buttons in grey and a chevron, a binding with Remove in red; blue buttons, in cards; Studying /
Elsewhere and Question / Answer / Both as segmented controls. The button picker is an alert."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QColor,
    QDialogButtonBox,
    QEvent,
    QFont,
    QFontMetrics,
    QLabel,
    QObject,
    QPushButton,
    QSizePolicy,
    Qt,
    QTimer,
)
from PyQt6 import sip

from ..core import guard
from ..core.state import is_night, unmarked
from ..ui import look, navbar, sheets, textsize
from . import alerts, parts, rowlist
from .alertpanel import PAD, SHADOW, TOP, Alert, colours, style_sheet
from .gamepadlook import STYLED

_Standard = QDialogButtonBox.StandardButton


def window_sheet(night: bool) -> str:
    """For a window that fills the screen. The title bar's rules come last: a window's own sheet wins over the app's,
    and _sheet's rules for buttons and labels reach the bar too."""
    c = look.palette(night)
    title = f"QWidget#{navbar.TITLE_BAR} QLabel {{ color: {c['fg']}; font-size: 17px; font-weight: 600; }}\n"
    return _sheet(night) + title + sheets.bar_buttons(night) + sheets.title_bar(night)


def restyle(w: Any) -> None:
    w.setStyleSheet(window_sheet(is_night()))


def _track(night: bool) -> str:
    return "#1c1c1e" if night else "#e3e3e8"


def _sheet(night: bool) -> str:
    c, track, chosen = look.palette(night), _track(night), "#636366" if night else "#ffffff"
    return f"""
QDialog {{ background: {c["bg"]}; }}
QLabel {{ color: {c["sub"]}; font-size: 13px; background: transparent; }}
QLabel[kcBig="true"] {{ color: {c["fg"]}; font-size: 34px; font-weight: 600; }}
QLabel[kcWhere="true"] {{ color: {c["sub"]}; font-size: 15px; }}
QLabel[kcWarn="true"] {{ color: {c["danger"]}; font-size: 15px; }}
QListWidget {{ background: {c["card"]}; border: none; border-radius: 26px; outline: none;
  padding: 0; font-size: 17px; color: {c["fg"]}; }}
QPushButton {{ background: {c["card"]}; color: {c["accent"]}; border: none; border-radius: 26px;
  font-size: 17px; min-height: 52px; padding: 0 16px; }}
QPushButton:pressed {{ background: {c["pressed"]}; }}
QPushButton:disabled {{ color: {c["sub"]}; }}
QPushButton[kcDanger="true"] {{ color: {c["danger"]}; }}
QPushButton[kcMain="true"] {{ font-weight: 600; }}
QTabWidget::pane {{ border: none; top: 0; background: transparent; padding: 0; margin: 0; }}
QTabWidget > QStackedWidget {{ background: transparent; }}
QTabWidget::tab-bar {{ alignment: center; }}
QTabBar {{ qproperty-drawBase: 0; }}
QTabBar::tab {{ background: {track}; color: {c["fg"]}; border: none; font-size: 14px;
  padding: 7px 22px; margin: 0 0 10px 0; min-width: 96px; }}
QTabBar::tab:first {{ border-top-left-radius: 15px; border-bottom-left-radius: 15px; }}
QTabBar::tab:last {{ border-top-right-radius: 15px; border-bottom-right-radius: 15px; }}
QTabBar::tab:selected {{ background: {chosen}; font-weight: 600; border-radius: 15px; }}
/* Question / Answer / Both as a segmented control */
QRadioButton {{ color: {c["fg"]}; font-size: 14px; background: {track}; padding: 8px 0;
  border: none; }}
QRadioButton::indicator {{ width: 0; height: 0; margin: 0; image: none; border: none; background: transparent; }}
QRadioButton:checked {{ background: {chosen}; font-weight: 600; border-radius: 15px; }}
QRadioButton[kcSeg="first"] {{ border-top-left-radius: 15px; border-bottom-left-radius: 15px; }}
QRadioButton[kcSeg="last"] {{ border-top-right-radius: 15px; border-bottom-right-radius: 15px; }}
"""


# --- the lists --------------------------------------------------------------------------------------


class _Rows(rowlist.RowPainter):
    """Kioku's texts as rows: "Again\\n    A, B" the action and its buttons, "Remove A (answer)" a binding."""

    mark_gap = 8
    line_end = look.INSET

    def __init__(self, view: Any, remove: bool) -> None:
        super().__init__(view)
        self.remove = remove
        self.pressed = _Pressed(view)

    def row(self, index: Any) -> rowlist.Row:
        text = str(index.data() or "")
        if self.remove:
            return rowlist.Row(text.removeprefix("Remove "), "Remove", danger=True)
        name, _, buttons = text.partition("\n")
        return rowlist.Row(name.strip(), buttons.strip(), mark="chevron")

    def paint(self, p: Any, option: Any, index: Any) -> None:
        if index.row() == self.pressed.row:
            p.fillRect(option.rect, QColor(look.palette(is_night())["pressed"]))
        super().paint(p, option, index)


class _Pressed(QObject):
    """The row under a finger, for its pressed look: the list keeps no selection."""

    def __init__(self, view: Any) -> None:
        super().__init__(view)
        self.view, self.row = view, -1
        view.viewport().installEventFilter(self)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.MouseButtonPress:
            self.to(self.view.indexAt(evt.position().toPoint()).row())
        elif kind in (QEvent.Type.MouseButtonRelease, QEvent.Type.Leave, QEvent.Type.Hide):
            self.to(-1)
        return False

    def to(self, row: int) -> None:
        if row != self.row:
            self.row = row
            self.view.viewport().update()


def _list(view: Any, remove: bool) -> None:
    rowlist.bare(view)
    view.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    view.setUniformItemSizes(True)
    view.setItemDelegate(_Rows(view, remove))


def _as_tall_as_rows(view: Any) -> None:
    def fit(*_more: Any) -> None:
        if not sip.isdeleted(view):  # (its rows go as the window does)
            view.setFixedHeight(view.count() * rowlist.ROW)

    model = view.model()
    for signal in (model.rowsInserted, model.rowsRemoved, model.modelReset):
        signal.connect(fit)
    fit()
    view.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)


# --- the windows ------------------------------------------------------------------------------------


def controls(dialog: Any) -> None:
    _page(dialog)
    for view in dialog.lists.values():
        _list(view, remove=False)


def bindings(dialog: Any) -> None:
    _page(dialog)
    _list(dialog.list, remove=True)
    _as_tall_as_rows(dialog.list)
    dialog.layout().addStretch(1)


def _page(dialog: Any) -> None:
    """A window that fills the screen. Close leaves its bottom, as Kioku's Back closes it; a button left alone in the
    box (Controls' Restore Defaults) goes across the window, as its other buttons."""
    layout = dialog.layout()
    for box in dialog.findChildren(QDialogButtonBox):
        _plain_buttons(box)
        close = box.button(_Standard.Close)
        if close is not None:
            parts.hide(close)
        shown = [b for b in box.buttons() if b is not close]
        if len(shown) == 1 and layout.indexOf(box) >= 0:
            parts.out_of_box(box, shown[0])
            layout.insertWidget(layout.indexOf(box), shown.pop())
        box.setVisible(bool(shown))
    for button in dialog.findChildren(QPushButton):
        button.setProperty("kcDanger", unmarked(button.text()).startswith("Delete"))
    _margins(layout)
    dialog.setProperty(STYLED, True)
    restyle(dialog)


def _plain_buttons(box: Any) -> None:
    for button in box.buttons():
        button.setAutoDefault(False)
        button.setDefault(False)


def _margins(layout: Any) -> None:
    layout.setContentsMargins(look.INSET, 12, look.INSET, 16)
    layout.setSpacing(12)


def picker(dialog: Any) -> None:
    for label in dialog.findChildren(QLabel):
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    for label, kind in ((dialog.pressed, "kcBig"), (dialog.where, "kcWhere"), (dialog.warning, "kcWarn")):
        label.setProperty(kind, True)
        label.setFont(QFont())  # (Kioku's own larger font would win over the style sheet's size)
    radios = list(dialog.sides.values())
    if radios:
        for radio, place in zip(radios, ("first", *["middle"] * (len(radios) - 2), "last"), strict=True):
            radio.setProperty("kcSeg", place)
        for layout in _layouts(dialog.layout()):
            if any(layout.indexOf(r) >= 0 for r in radios):
                layout.setSpacing(0)
        dialog._kc_centred = _Centred(dialog, radios)
    _plain_buttons(dialog.box)
    if alerts.dress(dialog, _PickerAlert):
        side = SHADOW + PAD
        dialog.layout().setContentsMargins(side, SHADOW + TOP, side, side)
        dialog.layout().setSpacing(12)
        return
    dialog.box.button(_Standard.Ok).setProperty("kcMain", True)
    _margins(dialog.layout())
    dialog.setProperty(STYLED, True)
    restyle(dialog)


def _layouts(layout: Any) -> Iterator[Any]:
    """layout and every layout inside it."""
    yield layout
    for i in range(layout.count()):
        inside = layout.itemAt(i).layout()
        if inside is not None:
            yield from _layouts(inside)


class _PickerAlert(Alert):
    def rules(self, night: bool) -> str:
        a = colours(night)
        return f"""{_sheet(night)}{style_sheet(night)}
QPushButton:default:disabled {{ background: {a["button"]}; color: {a["dim"]}; font-weight: 500; }}
/* the segments' track round the chosen one (white on the white panel) */
QRadioButton {{ border: 2px solid {_track(night)}; }}
"""


class _Centred(QObject):
    """A radio button can't centre its text: each segment's left padding is set so that it is, again after the window
    resizes (a rotation) and another is chosen (bold text is wider)."""

    def __init__(self, dialog: Any, radios: list[Any]) -> None:
        super().__init__(dialog)
        self.radios = radios
        dialog.installEventFilter(self)
        for radio in radios:
            radio.toggled.connect(self.apply)
        QTimer.singleShot(0, self.apply)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            QTimer.singleShot(0, self.apply)
        return False

    def apply(self, *_more: Any) -> None:
        for radio in self.radios:
            font = radio.font()
            font.setPixelSize(textsize.px(14))
            font.setBold(radio.isChecked())
            text = QFontMetrics(font).horizontalAdvance(radio.text())
            radio.setStyleSheet(f"QRadioButton {{ padding-left: {max(4, (radio.width() - text) // 2)}px; }}")
