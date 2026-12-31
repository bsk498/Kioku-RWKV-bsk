"""Pages of grouped lists, as iOS's Settings has them: rounded cards of rows on the grouped background, section titles
above the cards, notes under them.

A `Page` scrolls; `section()` gives the next `Card`, whose methods add a row each and return the row's control. All of
it is Qt widgets that sheets.page styles by their names (kcCard, kcRow, kcNav…). settings/rows.py has a Page and a Card
with the same calls for the web page that Settings usually is, so what builds a page builds it once.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QScroller,
    QSignalBlocker,
    QSizePolicy,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..core import guard
from ..core.state import is_night
from .barbuttons import CHEVRON, GLASS, glass_back
from .controls import ElidedLabel, Fold, PickerRow, Slider, StepButtons, Stepper, TapRow, menu_combo, no_taps
from .fit import column, follow_choice, hug, keep_short, readable
from .look import INSET, ROW_H
from .pictures import glyph, pixmap
from .sheets import polish


@guard.safe()
def scrolls(scroll: QScrollArea, body: QWidget) -> None:
    """A page's drawing while it scrolls, as the kit has it everywhere (input.scrolling)."""
    from ..input.scrollpaint import soft_top, solid

    solid(body)
    soft_top(scroll, body)


@guard.safe()
def _drags(scroll: QScrollArea) -> None:
    """A drag scrolls, as Kioku's own pages do, and runs out as the iPhone's lists."""
    from ..input.flicks import coast
    from ..input.scrollpaint import repaint_when_still

    QScroller.grabGesture(scroll.viewport(), QScroller.ScrollerGestureType.LeftMouseButtonGesture)
    coast(scroll)
    repaint_when_still(scroll)


class Page:
    """A scrolling page of section titles and cards. large: a large title at the top, as iOS Settings' first page."""

    def __init__(self, title: str = "", large: bool = False) -> None:
        self.title = title
        self.scroll = QScrollArea()
        self.scroll.setObjectName("kcPage")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = _back()
        self.layout = QVBoxLayout(body)
        self.layout.setContentsMargins(INSET, 4, INSET, 28)
        self.layout.setSpacing(0)
        self.scroll.setWidget(body)
        self._stretch = False
        self.large: QLabel | None = None
        if large and title:
            self.large = QLabel(title)
            self.large.setObjectName("kcLargeTitle")
            self.layout.addWidget(self.large)
        readable(self.scroll, body)
        _drags(self.scroll)
        scrolls(self.scroll, body)

    def pin(self, widget: QWidget) -> QWidget:
        """Keep widget above the scrolling part (the answer bar's preview stays in sight while the settings below it
        scroll). The page is then self.outer."""
        top = _back()
        top_box = QVBoxLayout(top)
        top_box.setContentsMargins(INSET, 8, INSET, 10)
        top_box.addWidget(widget)
        # as wide as the cards below it, centred with them. The holder's layout centres it: an aligned item would
        # shrink to its size hint
        top.setMaximumWidth(column() + 2 * INSET)
        top.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.pinned = _back()
        row = QHBoxLayout(self.pinned)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(top)
        row.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.outer = _back()
        box = QVBoxLayout(self.outer)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(self.pinned)
        box.addWidget(self.scroll, 1)
        return self.outer

    def pin_picture(self, w: QWidget) -> QWidget:
        """A picture pinned in a card. What is returned shows and hides it."""
        card = Card()
        card.picture(w)
        card.box.addWidget(Fold(w.parentWidget() or w))
        self.pin(card.frame)
        return self.pinned

    def section(self, title: str = "") -> Card:
        head: QWidget
        if title:
            head = QLabel(title)
            head.setObjectName("kcSection")
            head.setWordWrap(True)
        else:
            head = QWidget()
            head.setFixedHeight(20 if (self.layout.count() or self.large) else 12)
        self.layout.addWidget(head)
        card = Card()
        card.header = head
        self.layout.addWidget(card.frame)
        return card

    def note(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("kcNote")
        label.setWordWrap(True)
        self.layout.addWidget(label)
        return label

    def widget(self, w: QWidget) -> None:
        self.layout.addWidget(w)

    def finish(self) -> None:
        if not self._stretch:
            self.layout.addStretch(1)
            self._stretch = True


def _back() -> QWidget:
    """A widget with the page's background."""
    w = QWidget()
    w.setObjectName("kcPageBody")
    return w


class Card:
    """Rows in one rounded box, with hairlines between them."""

    header: QWidget | None = None  # its section's title, or the space above it

    def __init__(self) -> None:
        self.frame = QFrame()
        self.frame.setObjectName("kcCard")
        self.box = QVBoxLayout(self.frame)
        self.box.setContentsMargins(0, 0, 0, 0)
        self.box.setSpacing(0)
        self.rows = 0
        self._last_sep: QFrame | None = None  # the hairline above the last row
        self._last_row: QWidget | None = None

    # rows ---------------------------------------------------------------------------------------

    def _add(self, row: QWidget) -> None:
        self._last_sep = None
        if self.rows:
            self._last_sep = QFrame()
            self._last_sep.setObjectName("kcSep")
            self.box.addWidget(self._last_sep)
        self.box.addWidget(row)
        self.rows += 1
        # the row's place in the group: its pressed highlight has the card's corners there
        if self._last_row is not None:
            self._last_row.setProperty("kcPos", "first" if self.rows == 2 else "middle")
        row.setProperty("kcPos", "only" if self.rows == 1 else "last")
        self._last_row = row

    def _row(self, text: str | None = None) -> tuple[TapRow, QHBoxLayout]:
        """An empty row, with its name at the left if it has one."""
        row = TapRow()
        row.setObjectName("kcRow")
        row.setMinimumHeight(ROW_H)
        h = QHBoxLayout(row)
        h.setContentsMargins(INSET, 6, INSET, 6)
        h.setSpacing(10)
        if text is not None:
            label = QLabel(text)
            label.setWordWrap(True)
            label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
            keep_short(label)
            h.addWidget(label, 1)
        return row, h

    def _button(self, tapped: Callable[[], None]) -> tuple[QPushButton, QHBoxLayout]:
        """An empty row that is a button."""
        button = QPushButton()
        button.setObjectName("kcNav")
        button.setMinimumHeight(ROW_H)
        qconnect(button.clicked, lambda _=False: tapped())
        h = QHBoxLayout(button)
        h.setContentsMargins(INSET, 0, INSET, 0)
        return button, h

    def value(self, text: str, widget: QWidget) -> QWidget:
        """A name, and any widget at the row's end."""
        row, h = self._row(text)
        h.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
        self._add(row)
        return widget

    # settings -----------------------------------------------------------------------------------

    def switch(self, text: str, checked: bool, changed: Callable[[bool], None]) -> QCheckBox:
        row, h = self._row(text)
        check = QCheckBox()
        check.setAccessibleName(text)  # (VoiceOver: the label beside it is another widget)
        check.setChecked(checked)
        qconnect(check.toggled, lambda on: changed(bool(on)))
        h.addWidget(check, 0, Qt.AlignmentFlag.AlignVCenter)
        row.tap_switch(check)
        self._add(row)
        return check

    def choice(self, text: str, options: dict[str, str], current: str, changed: Callable[[str], None]) -> QComboBox:
        combo = QComboBox()
        for key, label in options.items():
            combo.addItem(label, key)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        qconnect(combo.currentIndexChanged, lambda i: changed(str(combo.itemData(i))))
        follow_choice(combo, 230)
        combo.setMaximumWidth(230)
        menu_combo(combo)
        hug(combo)

        def set_value(key: Any) -> None:  # (as the kit's other controls have it: shown, not told)
            blocked = QSignalBlocker(combo)
            combo.setCurrentIndex(max(0, combo.findData(str(key))))
            blocked.unblock()

        combo.set_value = set_value  # type: ignore[attr-defined]
        self.value(text, combo)
        return combo

    def stepper(
        self,
        text: str,
        value: int,
        low: int,
        high: int,
        changed: Callable[[int], None],
        step: int = 1,
        suffix: str = "",
    ) -> Stepper:
        row, h = self._row(text)
        stepper = Stepper(value, low, high, step, suffix)
        stepper.setAccessibleName(text)
        qconnect(stepper.valueChanged, lambda v: changed(int(v)))
        h.addWidget(stepper, 0, Qt.AlignmentFlag.AlignVCenter)

        def tap(x: int) -> None:  # above, below or just beside the − | + pill: its nearer half
            pill = stepper.buttons
            left = pill.mapTo(row, pill.rect().topLeft()).x()
            if x >= left - 10:
                (stepper.minus if x < left + pill.width() / 2 else stepper.plus).click()

        row.tap = tap
        self._add(row)
        return stepper

    def slider(
        self,
        text: str,
        value: int,
        ends: tuple[str, str],
        moved: Callable[[int], None],
        released: Callable[[int], None],
        dropped: Callable[[], None] | None = None,
        low: int = 0,
        high: int = 100,
    ) -> Slider:
        """A slider across the row, between two of the menus' symbols. dropped(): the page scrolled instead."""
        row, h = self._row()
        slider = Slider(value, low, high)
        slider.setAccessibleName(text)
        qconnect(slider.moved, lambda v: moved(int(v)))
        qconnect(slider.released, lambda v: released(int(v)))
        if dropped is not None:
            qconnect(slider.cancelled, lambda _v: dropped())
        h.setSpacing(12)
        h.addWidget(_symbol(ends[0]), 0, Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(slider, 1, Qt.AlignmentFlag.AlignVCenter)
        h.addWidget(_symbol(ends[1]), 0, Qt.AlignmentFlag.AlignVCenter)
        self._add(row)
        return slider

    def picker(
        self,
        text: str,
        options: dict[str, str],
        current: str,
        opened: Callable[[PickerRow], None] | None,
        chosen: Callable[[str], None] | None = None,
    ) -> PickerRow:
        row = PickerRow(text, options, current, opened, chosen)
        self._add(row)
        return row

    def check(self, text: str, checked: bool, chosen: Callable[[], None]) -> QPushButton:
        """A row of a list of choices: the text, and a tick on the one chosen (kc_tick(on))."""
        button, h = self._button(chosen)
        label, mark = QLabel(text), QLabel()
        mark.setObjectName("kcCheck")
        no_taps(label, mark)
        h.addWidget(label, 1)
        h.addWidget(mark)

        def tick(on: bool) -> None:
            if on:
                mark.setPixmap(pixmap("check", is_night()))
            else:
                mark.clear()
            button.setAccessibleName(text + (", selected" if on else ""))

        button.kc_tick = tick  # type: ignore[attr-defined]
        tick(checked)
        self._add(button)
        return button

    # doing and telling --------------------------------------------------------------------------

    def nav(
        self, text: str, opened: Callable[[], None], detail: str = "", icon: str | None = None, subtitle: str = ""
    ) -> QPushButton:
        """A row that opens a page: an icon (icons.py), its name over a subtitle, a value in grey, a chevron."""
        button, h = self._button(opened)
        h.setSpacing(8)
        badge = _badge(icon) if icon else None
        if badge is not None:
            h.addWidget(badge)
            h.addSpacing(8)
        title = ElidedLabel(text)
        no_taps(title)
        if subtitle:
            sub = ElidedLabel(subtitle, Qt.TextElideMode.ElideMiddle)
            sub.setProperty("kcSubtitle", True)
            no_taps(sub)
            v = QVBoxLayout()
            v.setSpacing(1)
            v.setContentsMargins(0, 8, 0, 8)
            v.addWidget(title)
            v.addWidget(sub)
            h.addLayout(v, 1)
        else:
            h.addWidget(title, 1)
        if detail:
            value = QLabel(detail)
            value.setObjectName("kcValue")
            no_taps(value)

            def told(now: str) -> None:
                value.setText(now)
                button.setAccessibleName(text + (f", {now}" if now else ""))

            button.kc_detail = told  # type: ignore[attr-defined]
            h.addWidget(value)
        chevron = QLabel()
        chevron.setObjectName("kcChevron")
        chevron.setPixmap(pixmap("chevron", is_night()))
        no_taps(chevron)
        h.addWidget(chevron)
        button.setAccessibleName(text + (f", {detail or subtitle}" if detail or subtitle else ""))
        self._add(button)
        if icon and self._last_sep is not None:  # under a row with an icon the line starts at the text
            self._last_sep.setProperty("kcIconSep", True)
        return button

    def action(self, text: str, run: Callable[[], None], danger: bool = False) -> QPushButton:
        """A row that does something, in the accent (danger: in red)."""
        button = QPushButton(text)
        button.setObjectName("kcAction")
        if danger:
            button.setProperty("kcDanger", True)
        qconnect(button.clicked, lambda _=False: run())
        self._add(button)
        return button

    def info(self, text: str, detail: str) -> QLabel:
        """A row that only tells something, its value in grey (selectable, to copy a build number)."""
        label = QLabel(detail)
        label.setObjectName("kcValue")
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value(text, label)
        return label

    def figure(self, text: str) -> Figure:
        return Figure(self, text)

    def picture(self, w: QWidget) -> None:
        """A row of one picture."""
        self._add(padded(w))

    def note_row(self, text: str, detail: str) -> QWidget:
        """A row that tells something in two lines: the title, a grey line under it."""
        row = QWidget()
        row.setObjectName("kcRow")
        row.setMinimumHeight(ROW_H)
        v = QVBoxLayout(row)
        v.setContentsMargins(INSET, 10, INSET, 10)
        v.setSpacing(2)
        title, sub = QLabel(text), QLabel(detail)
        sub.setProperty("kcSubtitle", True)
        for label in (title, sub):
            label.setWordWrap(True)
            v.addWidget(label)
        self._add(row)
        return row


class Figure:
    """A row whose name and value change while it is looked at (Live Usage)."""

    def __init__(self, card: Card, text: str) -> None:
        self.value = card.info(text, "")
        self.row, self.line = self.value.parentWidget(), card._last_sep
        self.name = self.row.layout().itemAt(0).widget()

    def set(self, text: str, value: str, waiting: bool = False) -> None:
        """waiting: the name only says that something is on its way ("Collecting…"), and is grey."""
        self.name.setText(text)
        self.value.setText(value)
        if bool(self.name.property("kcPending")) != waiting:
            self.name.setProperty("kcPending", waiting)
            polish(self.name)

    def setVisible(self, on: bool) -> None:  # noqa: N802
        self.row.setVisible(on)
        if self.line is not None:
            self.line.setVisible(on)


class Header:
    """The back button and a title above a stack of pages, when Kioku's own title bar can't be used."""

    def __init__(self, back: Callable[[], None]) -> None:
        self.widget = QWidget()
        self.widget.setObjectName("kcHeader")
        self.widget.setMinimumHeight(52)
        h = QHBoxLayout(self.widget)
        h.setContentsMargins(12, 4, 12, 4)
        self.back = QPushButton()
        glass_back(self.back)
        qconnect(self.back.clicked, lambda _=False: back())
        self.title = QLabel()
        self.title.setObjectName("kcTitle")
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        right = QWidget()
        right.setFixedWidth(42)
        h.addWidget(self.back)
        h.addWidget(self.title, 1)
        h.addWidget(right)

    def set(self, back_text: str, title: str) -> None:
        self.back.setToolTip(back_text)
        self.title.setText(title)


# --- parts --------------------------------------------------------------------------------------


def padded(widget: QWidget) -> QWidget:
    """widget inside a row with the cards' inner margins."""
    holder = QWidget()
    box = QVBoxLayout(holder)
    box.setContentsMargins(10, 10, 10, 10)
    box.addWidget(widget)
    return holder


def _symbol(name: str) -> QLabel:
    label = QLabel()
    label.setObjectName("kcGlyph")
    label.setProperty("kcGlyph", name)
    label.setPixmap(glyph(name))
    return label


def _badge(icon: str) -> QLabel | None:
    from . import icons

    picture = icons.pixmap(icon)
    if picture is None:
        return None
    label = QLabel()
    label.setPixmap(picture)
    label.setFixedSize(icons.SIZE, icons.SIZE)
    no_taps(label)
    return label


def restyle(root: QWidget) -> None:
    """After a change of theme or accent: the pictures inside rows follow (colours come from the style sheet)."""
    night = is_night()
    for w in root.findChildren(QWidget):
        if isinstance(w, (StepButtons, PickerRow)):
            w.restyle()
        elif isinstance(w, Slider):
            w.update()
        elif isinstance(w, QLabel):
            name = w.objectName()
            if name == "kcChevron":
                w.setPixmap(pixmap("chevron", night))
            elif name == "kcGlyph":
                w.setPixmap(glyph(w.property("kcGlyph")))
            elif name == "kcCheck" and not w.pixmap().isNull():
                w.setPixmap(pixmap("check", night))
        elif isinstance(w, QPushButton) and (
            # (a glass button with a picture of its own is its owner's to redraw)
            w.property(CHEVRON) or (w.property(GLASS) and not w.property("kcGlassIcon"))
        ):
            glass_back(w, night)
