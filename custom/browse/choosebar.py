"""What can be done with the cards that are chosen in Browse (choosing.py), where the editor stands otherwise: Select
All, how many there are and Done, and under them a button each for what Anki has in its menus.

Every button triggers Anki's own action, so Undo, the scheduler and add-ons see nothing new, and is pale while Anki has
the action turned off, and while a search runs: a list that comes under Add Tags' question or an open Flag menu would
have the first of its cards tagged. Anki's Suspend, Mark and flags go by the card in use: with a suspended one there,
Suspend wakes all. Here they go by all of the cards: Suspend, until all are suspended.

What was done is said, with Undo (donemessage.py). Delete Notes asks first when it takes more than what was chosen, or
many notes (askdelete.py).
"""

from __future__ import annotations

import functools
from typing import Any

from aqt.qt import (
    QAbstractButton,
    QColor,
    QFont,
    QFontMetrics,
    QGridLayout,
    QLabel,
    QPainter,
    QPen,
    QPoint,
    QPushButton,
    QRectF,
    QSizePolicy,
    Qt,
    QWidget,
)

from ..core import guard
from ..core.state import is_night
from ..ui import look, menus, symbols, textsize
from . import askdelete
from .browseopen import searching, waits
from .donemessage import many

HEAD, APART = 44, 8  # points: how high the line with Done is, and between two things in it
LOW, TALL, WIDE = 48, 72, 180  # a button's height at least and at most, and its width at most
GAP = 6
CORNER = 16
TEXT, SMALL = 14, 10  # its name, and the smallest it gets in a narrow window
NARROW = 280  # the whole at most needs this much
UNDER = 5  # between symbol and name
# Anki's action (its menu, for the flags), the name, the symbol; in BACK those once all of the cards are that already
SUSPEND, FLAG, MARK, DELETE = "actionToggle_Suspend", "menuFlag", "actionToggle_Mark", "actionDelete"
BUTTONS = (
    (SUSPEND, "Suspend", "pause.circle"),
    (FLAG, "Flag", "flag"),
    ("actionChange_Deck", "Change Deck", "deck"),
    ("actionAdd_Tags", "Add Tags", "tag.plus"),
    ("actionRemove_Tags", "Remove Tags", "tag.minus"),
    ("action_set_due_date", "Set Due Date", "calendar"),
    (MARK, "Mark", "star"),
    (DELETE, "Delete Notes", "trash"),  # (all of a note goes, whichever of its cards is chosen)
)
BACK = {SUSPEND: ("Unsuspend", "play.circle"), MARK: ("Unmark", "star")}
ACROSS = 3


class Button(QAbstractButton):
    """A symbol with its name under it."""

    def __init__(self, bar: Any, action: str, name: str, symbol: str) -> None:
        super().__init__(bar)
        self.action = action
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(LOW)
        self.setMaximumSize(WIDE, TALL)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)  # (a keyboard's and a controller's; a tap leaves it in the list)
        self.name(name, symbol)

    def name(self, name: str, symbol: str) -> None:
        self.symbol = symbol
        self.setText(name)
        self.setAccessibleName(name)
        self.update()

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        c = look.palette(is_night())
        ink = QColor(c["faint"] if not self.isEnabled() else c["danger"] if self.action == DELETE else c["accent"])
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(ink, 2) if self.hasFocus() else QPen(QColor(c["glass_rim"]), 1))
        p.setBrush(QColor(c["pressed" if self.isDown() else "card"]))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), CORNER, CORNER)
        room = self.width() - 12
        family = self.font().family()
        font = _font(family, _size(family, textsize.px(TEXT), room))
        p.setFont(font)
        metrics = QFontMetrics(font)
        lines = 1 if metrics.horizontalAdvance(self.text()) <= room else 2
        high = metrics.height() * lines
        under = UNDER if lines == 1 else 2
        top = (self.height() - symbols.SIZE - under - high) / 2
        symbols.draw(p, self.symbol, (self.width() - symbols.SIZE) / 2, top, ink)
        p.setPen(ink)
        how = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap
        p.drawText(QRectF(6, top + symbols.SIZE + under, room, high), int(how), self.text())
        p.end()


@functools.lru_cache(8)
def _size(family: str, full: int, room: int) -> int:
    """The type that all the names have: one line for each, if that makes it only slightly smaller, else two at most."""
    names = [name for _action, name, _symbol in BUTTONS] + [name for name, _symbol in BACK.values()]
    halves = [half for name in names for half in (name.rpartition(" ")[0], name.rpartition(" ")[2])]
    for texts, least in ((names, round(full * 0.87)), (halves, SMALL)):
        for size in range(full, least - 1, -1):
            if _widest(family, size, texts) <= room:
                return size
    return SMALL


def _widest(family: str, size: int, texts: list[str]) -> int:
    metrics = QFontMetrics(_font(family, size))
    return max(metrics.horizontalAdvance(text) for text in texts)


def _font(family: str, size: int) -> Any:
    font = QFont(family)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight(500))
    return font


def _wide(w: Any, text: str) -> int:
    """How wide text is in w's type."""
    w.ensurePolished()
    return QFontMetrics(w.font()).horizontalAdvance(text) + 1


class Bar(QWidget):
    def __init__(self, choosing: Any) -> None:
        super().__init__(choosing.browser.form.verticalLayoutWidget)
        self.choosing, self.browser = choosing, choosing.browser
        form = self.browser.form
        self.all, self.count, self.done = QPushButton("Select All"), QLabel(), QPushButton("Done")
        self.count.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.head = head = QGridLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setHorizontalSpacing(APART)
        for n, (w, side) in enumerate(((self.all, "Left"), (self.count, "HCenter"), (self.done, "Right"))):
            w.setFixedHeight(HEAD)
            head.addWidget(w, 0, n, Qt.AlignmentFlag[f"Align{side}"])
        head.setColumnStretch(0, 1)
        head.setColumnStretch(2, 1)
        for button in (self.all, self.done):
            button.setAutoDefault(False)
            button.setCursor(Qt.CursorShape.ArrowCursor)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.all.clicked.connect(self.select_all)
        self.done.clicked.connect(self.over)
        box = QGridLayout(self)
        box.setContentsMargins(0, 0, 0, GAP)
        box.setSpacing(GAP)
        box.addLayout(head, 0, 1, 1, ACROSS)
        self.buttons = [Button(self, *button) for button in BUTTONS if hasattr(form, button[0])]
        for n, button in enumerate(self.buttons):
            # (Delete at the end of the last row, with a place left free before it)
            at = ACROSS * ACROSS - 1 if button.action == DELETE else n
            box.addWidget(button, 1 + at // ACROSS, 1 + at % ACROSS)
            button.clicked.connect(self.act)
            action = getattr(form, button.action)
            (action.menuAction() if button.action == FLAG else action).changed.connect(self.pale)
        self.every = getattr(form, "actionSelectAll", None)
        if self.every is not None:
            self.every.changed.connect(self.pale)
        for column in range(1, ACROSS + 1):
            box.setColumnStretch(column, 100)
        for side in (0, ACROSS + 1):  # (what is over on a wide window)
            box.setColumnStretch(side, 1)
        for row in range(1, ACROSS + 1):
            box.setRowStretch(row, 100)
        box.setRowStretch(ACROSS + 1, 1)
        self.n = 0
        self.everything = False
        self.pale()
        self.restyle()

    def restyle(self) -> None:
        c = look.palette(is_night())  # (sizes as they are: textsize.py scales a sheet's)
        self.setStyleSheet(
            f"QLabel {{ color: {c['fg']}; font-size: 17px; font-weight: 600; background: transparent; }}"
            f" QPushButton {{ color: {c['accent']}; font-size: 17px; padding: 0; background: transparent; border: none;"
            f" min-height: {HEAD}px; }}"
            f" QPushButton:pressed {{ color: {c['sub']}; }} QPushButton:disabled {{ color: {c['faint']}; }}"
            " QPushButton:focus { text-decoration: underline; }"
        )
        self.all.setStyleSheet("QPushButton { text-align: left; }")
        self.done.setStyleSheet("QPushButton { text-align: right; font-weight: 600; }")
        for button in self.buttons:
            button.update()
        for w in (self.all, self.done):  # (never cut: the number between them gives way)
            w.setMinimumWidth(max(HEAD, _wide(w, w.text())))
        # (beside the list, which gives way)
        least = self.all.minimumWidth() + self.done.minimumWidth() + _wide(self.count, "00,000") + 2 * APART
        self.setMinimumWidth(max(least, min(NARROW, ACROSS * textsize.px(88) + 2 * GAP)))
        self.fit()

    # --- said -------------------------------------------------------------------------------------------------------

    def say(self, n: int, there: int) -> None:
        self.n = n
        self.everything = n >= there
        self.fit()
        self.pale()

    def fit(self) -> None:
        """How many: the number alone where there is no room for more."""
        room = self.head.geometry().width() - self.all.minimumWidth() - self.done.minimumWidth() - 2 * APART
        text = f"{self.n:,} Selected"
        self.count.setText(text if _wide(self.count, text) <= room else f"{self.n:,}")
        self.count.setAccessibleName(text)

    @guard.safe(None)
    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self.fit()  # (the layout has gone before)

    def pale(self) -> None:
        """What can't be done now."""
        form, busy = self.browser.form, searching(self.browser)
        self.all.setEnabled((self.every is None or self.every.isEnabled()) and not self.everything)
        for button in self.buttons:
            button.setEnabled(not busy and getattr(form, button.action).isEnabled())

    def name(self) -> None:
        """Suspend and Mark, or the way back when all are. VoiceOver hears how many notes Delete takes."""
        states = self.choosing.states
        already = {SUSPEND: states.suspended, MARK: states.marked}
        names = {action: (name, symbol) for action, name, symbol in BUTTONS}
        for button in self.buttons:
            if button.action in BACK:
                button.name(*(BACK if already[button.action] else names)[button.action])
            elif button.action == DELETE and states.goes is not None:
                button.setAccessibleName(f"Delete {many(states.goes.notes, 'Note')}")

    # --- tapped -----------------------------------------------------------------------------------------------------

    def over(self) -> None:
        self.choosing.done()

    def select_all(self) -> None:
        self.browser.form.tableView.setFocus()
        if self.every is None or waits(self.browser):  # (those that are found)
            self.browser.table.select_all()
        else:
            self.every.trigger()

    def act(self) -> None:
        button, form = self.sender(), self.browser.form
        form.tableView.setFocus()  # (Anki's Delete asks for it, and a controller goes on there)
        action = getattr(form, button.action)
        if button.action == FLAG:
            self.flags(button)
            return
        if button.action == DELETE:
            self.choosing.look(self.delete)  # (counted in the background if they are many)
            return
        if button.action in BACK:  # (the trigger turns it over: Anki has it as the card in use is)
            action.setChecked(button.text() == BACK[button.action][0])
        action.trigger()

    def delete(self) -> None:
        goes, ids = self.choosing.states.goes, self.choosing.ids()

        def yes() -> None:
            """(A sync may have changed the list behind the question.)"""
            if self.choosing.on and self.choosing.ids() == ids and not searching(self.browser):
                self.browser.form.tableView.setFocus()
                self.browser.form.actionDelete.trigger()

        if askdelete.asks(goes):
            askdelete.show(self.browser, goes, yes)
        else:
            yes()

    def flags(self, button: Any) -> None:
        """Anki's flags side by side, as where a card is held in review, and what an add-on has put with them. One is
        marked, and taken off by a tap, if all of the cards have it."""
        from ..ui.menupalette import Choice, Palette

        night, form = is_night(), self.browser.form
        flags = [(flag, getattr(form, flag.action)) for flag in self.browser.mw.flags.all()]
        choices = [
            Choice(
                flag.label,
                "flag",
                flag.icon.current_color(night),
                flag.index == self.choosing.states.flag,
                functools.partial(self.set_flag, flag.index, action),
            )
            for flag, action in flags
        ]
        others = [action for action in form.menuFlag.actions() if action not in [a for _flag, a in flags]]
        at = button.mapToGlobal(QPoint(0, button.height()))
        menus.show(button, [Palette("Flag", choices), *others], at)

    def set_flag(self, flag: int, action: Any) -> None:
        """Anki takes a flag off if the card in use has it: that card may be the only one, or not even chosen."""
        b, off = self.browser, flag == self.choosing.states.flag
        if b.current_card is not None and off == (b.current_card.user_flag() == flag):
            action.trigger()
            return
        from aqt.operations.card import set_card_flag

        set_card_flag(parent=b, card_ids=b.selected_cards(), flag=0 if off else flag).run_in_background()
