"""How wide things are in the kit's rows: a page's column, a label, a choice, a number, and when a row's label goes
above its control instead of beside it.

Text is measured in the font the style sheet gives rows (17 px at Text Size): before a window shows, its widgets still
have Qt's own.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QComboBox,
    QEvent,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QLabel,
    QLineEdit,
    QObject,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QStyle,
    QStyleOptionComboBox,
    QStylePainter,
    Qt,
    QWidget,
    qconnect,
)

from ..core import guard
from ..core.state import unmarked
from .look import INSET, NO_LIMIT, READABLE, STEP_W
from .textsize import px

FIT_WIDTH = "kcFitWidth"  # a number's width in its row (refit)
_FOLLOWS = "kcFollowChoice"


# --- a page and its rows ------------------------------------------------------------------------


def column() -> int:
    """The widest a page's cards get: all the width a phone has, also in landscape (Qt keeps a window's layout clear of
    the notch by itself); READABLE on an iPad."""
    from ..decks import sidebar

    screen = QGuiApplication.primaryScreen()
    if screen is not None and min(screen.size().width(), screen.size().height()) < sidebar.TABLET:
        return NO_LIMIT - 2 * INSET
    return READABLE


def readable(scroll: QScrollArea, body: QWidget) -> None:
    """The page's column at most column() wide (plus its insets), centred in the scroll area. No event filter:
    QScrollArea honours the widget's maximum width and places it by its alignment."""
    body.setMaximumWidth(column() + 2 * INSET)
    scroll.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)


def row_width() -> int:
    """The width of a row's content on this screen: the screen less the page's and the row's margins."""
    screen = QGuiApplication.primaryScreen()
    width = screen.availableGeometry().width() if screen is not None else 393
    return max(280, min(width, 700) - 4 * INSET)


# --- text ---------------------------------------------------------------------------------------


def text_width(w: QWidget, text: str) -> int:
    font = QFont(w.font())
    font.setPixelSize(px(17))
    return QFontMetrics(font).horizontalAdvance(text)


def keep_short(label: QLabel) -> None:
    """A short label stays on one line: a wide value beside it squeezes "Swipe right" onto two. Long ones wrap."""
    width = text_width(label, label.text())
    if width <= 150:
        label.setMinimumWidth(width + 2)


# --- choices ------------------------------------------------------------------------------------


def choice_width(combo: QComboBox, limit: int) -> int:
    """The width that shows the choice made and the chevrons, up to limit. Not the longest choice's: a tap opens the
    kit's menu, so that one never needs room (and measuring all 90 names of Anki's languages loads the fonts of as many
    scripts, 59 ms of opening Appearance)."""
    return min(text_width(combo, combo.currentText()) + 58, limit)


def follow_choice(combo: QComboBox, limit: int) -> None:
    """The box at least as wide as its choice, now and when another is made."""
    first = combo.property(_FOLLOWS) is None
    combo.setProperty(_FOLLOWS, limit)
    combo.setMinimumWidth(choice_width(combo, limit))
    if first:
        qconnect(
            combo.currentIndexChanged,
            lambda _i, c=combo: c.setMinimumWidth(choice_width(c, int(c.property(_FOLLOWS)))),
        )


def hug(combo: QComboBox) -> None:
    """A choice beside its label shows its value against the chevrons, as a Phone page's choice does. The box keeps its
    width (Kioku's 8 characters at least), so a tap anywhere on it still opens the menu: only the text moves, by each
    item's own alignment, which QComboBox draws its current text with, and the style sheet's kcHug rules."""
    combo.setProperty("kcHug", True)
    right = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
    for i in range(combo.count()):
        combo.setItemData(i, right, Qt.ItemDataRole.TextAlignmentRole)


class _Elide(QObject):
    @guard.safe(False)
    def eventFilter(self, obj: QObject | None, evt: QEvent | None) -> bool:
        if evt is None or evt.type() != QEvent.Type.Paint or not isinstance(obj, QComboBox):
            return False
        opt = QStyleOptionComboBox()
        obj.initStyleOption(opt)
        field = obj.style().subControlRect(
            QStyle.ComplexControl.CC_ComboBox, opt, QStyle.SubControl.SC_ComboBoxEditField, obj
        )
        metrics = obj.fontMetrics()
        room = field.width() - 2  # (Qt's label sits 1 px in at each side)
        if metrics.horizontalAdvance(opt.currentText) <= room:
            return False  # (Qt draws it)
        opt.currentText = metrics.elidedText(opt.currentText, Qt.TextElideMode.ElideRight, room)
        p = QStylePainter(obj)
        p.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        p.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)
        p.end()
        return True


def elide(combo: Any) -> None:
    """A choice too long for the row ends in "…": Qt cuts a combo box's text off mid-word."""
    if getattr(combo, "_kc_elide", None) is None:
        combo._kc_elide = _Elide(combo)
        combo.installEventFilter(combo._kc_elide)


# --- a control beside its label -----------------------------------------------------------------


def spin_width(spin: QSpinBox) -> int:
    """The width of the widest number the box takes, with what it puts before and after it."""
    digits = max(len(str(spin.minimum())), len(str(spin.maximum())))
    return text_width(spin, f"{spin.prefix()}{'8' * digits}{spin.suffix()}") + 12


def _need(w: QWidget) -> int:
    """The width a control needs to show its value in full."""
    if isinstance(w, QComboBox):
        return 160 if w.isEditable() else choice_width(w, NO_LIMIT)
    if isinstance(w, QSpinBox):
        return spin_width(w) + STEP_W + 10
    if isinstance(w, QLineEdit):
        return max(150, text_width(w, w.placeholderText()) + 12)
    if isinstance(w, QPushButton):
        return text_width(w, unmarked(w.text())) + 26
    return w.sizeHint().width()


def stacks(title: QLabel, controls: list[QWidget]) -> bool:
    """Whether a row's label goes above its controls: beside it they would be cut off."""
    shown = [w for w in controls if not w.isHidden()] or controls
    if not shown:
        return False
    # a wrapped label is never narrower than its longest word (an email address)
    word = max(text_width(title, part) for part in title.text().split() or [""])
    label = max(min(text_width(title, title.text()), 150), word)
    return label + sum(_need(w) + 10 for w in shown) > row_width()


def refit(window: QWidget) -> None:
    """The numbers of a window's rows at the width set for their row again: Kioku sets each spin box's minimum to its
    desktop size when a window shows, wider than the screen with a label beside it."""
    for spin in window.findChildren(QSpinBox):
        width = spin.property(FIT_WIDTH)
        if width and spin.minimumWidth() != width:
            spin.setMinimumWidth(int(width))
