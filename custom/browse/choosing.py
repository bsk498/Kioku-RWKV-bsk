"""Choosing several cards in Browse: hold one, tap the others (`long_press_select`).

A hold picked a row before as well, but the next tap opened its card and dropped all the others: ten cards took ten
holds. Now a tap adds its row or takes it away, until Done is tapped or none is left. Meanwhile what can be done with
the cards stands where the editor is (choosebar.py), however they were chosen: held, Select All, or with a keyboard's
Shift and Cmd, which stay Anki's.

- The first hold takes the card that is held, and that alone. The one that is open doesn't come along: it may be out of
  sight, and Anki opens one by itself after a search, after Delete, and with Browse. A further hold is like a tap, not a
  stretch of rows: who is used to holding each card would have picked what is in between.
- The rows are Qt's selection, as ever. A tap is a click with Ctrl to the list, a hold a selection of its own.
- One card chosen by anything else (Anki's Delete goes to the next one, a search that finds none of the chosen ones to
  its first) is one that opens: choosing is over. After a search or a sort those that are found again stay chosen, if
  they are fewer than 500; of more Anki keeps one (Table.SELECTION_LIMIT).
- Suspend and Mark in Browse's menu go by all of them too while it lasts (`tick`), and by the open card again after it.
- Keys and a game controller: up and down go to a row and drop none, with a frame round it; Return, Space or the button
  that selects picks it. On a card that button begins, as a hold does.
- An iPad, and a phone on its side: Anki takes the editor's part of the window away while several are chosen. It stays,
  for the buttons, and the list with it at its width.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable, Iterator
from typing import Any, NamedTuple

from aqt.qt import QColor, QEvent, QItemSelectionModel, QObject, QPainter, QPen, QRectF, Qt, QTimer, QWidget

from ..config import on
from ..core import guard, later, patch
from ..core.state import is_night
from .browseopen import counts, waits

KEY = "long_press_select"
AT_ONCE = 500  # cards whose state is asked for on the main thread (0.2 ms); more of them in the background

PICKS = (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Select, Qt.Key.Key_Space)
HELD_KEYS = Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.MetaModifier
Flag = QItemSelectionModel.SelectionFlag


class Goes(NamedTuple):
    """What Delete Notes takes."""

    notes: int
    cards: int
    others: int  # cards that weren't chosen: a note goes with all of its own


class States(NamedTuple):
    """What the chosen cards are, or all the cards of the notes."""

    suspended: bool = False
    marked: bool = False
    flag: int | None = None  # the one that all of them have (0: none has one)
    goes: Goes | None = None


class Choosing(QObject):
    """A Browse window's."""

    def __init__(self, browser: Any) -> None:
        view = browser.form.tableView
        super().__init__(view)
        self.browser, self.view = browser, view
        self.on = False
        self.by_hand = False  # what changes now is the user's choice
        self.found: bool | None = None  # Anki chooses again after a search: whether any of the chosen ones is there
        self.states = States()
        self.bar: Any = None
        self.frame: Any = None
        self.said = 0  # how many, to VoiceOver
        self.asked = 0
        self.ask = QTimer(self)
        self.ask.setSingleShot(True)
        self.ask.setInterval(0)
        self.ask.timeout.connect(self.look)
        view._kc_choosing = self  # (ListTaps finds it there)
        view.selectionModel().selectionChanged.connect(self.changed)
        view.selectionModel().currentChanged.connect(self.tick)  # (after Anki, whose ticks go by the row in use)
        view.installEventFilter(self)

    def many(self) -> int:
        return counts(self.browser)[1]

    def ids(self) -> list[int]:
        """The chosen cards, or notes. (Table.get_selected_card_ids asks Qt for each row: 85 ms for 40,000.)"""
        items = self.browser.table._model._items
        return [n for part in self.view.selectionModel().selection() for n in items[part.top() : part.bottom() + 1]]

    # --- chosen -----------------------------------------------------------------------------------------------------

    @contextlib.contextmanager
    def choice(self) -> Iterator[None]:
        self.by_hand = True
        try:
            yield
        finally:
            self.by_hand = False

    def keys(self, held: Any) -> Any:
        """What a tap is to the list, by the keys that are held."""
        return Qt.KeyboardModifier.ControlModifier if self.on and on(KEY) and not held & HELD_KEYS else held

    def hold(self, index: Any) -> None:
        how = Flag.Toggle if self.on else Flag.ClearAndSelect
        with self.choice():
            self.view.selectionModel().setCurrentIndex(index, how | Flag.Rows)
        if not self.on and self.many():  # (one that was chosen already)
            self.begin()

    @guard.safe(None)
    def changed(self, *_rows: Any) -> None:
        """Other rows are chosen."""
        found, self.found = self.found, None
        n = self.many()
        if n > 1 and on(KEY):
            self.begin()
        elif n and self.on and on(KEY) and (self.by_hand or found):
            self.show()
        else:
            self.end()

    def begin(self) -> None:
        self.on = True
        self.place()
        self.show()

    def done(self) -> None:
        """(None is chosen then, as when the last one is taken away: a card opens with a tap.)"""
        self.view.selectionModel().clearSelection()
        self.end()
        self.view.setFocus()

    def end(self) -> None:
        if not self.on:
            return
        self.on = False
        self.said = 0
        self.asked += 1
        if self.frame is not None:
            self.frame.hide()
        self.bar.hide()
        b, form = self.browser, self.browser.form
        one = self.many() == 1
        form.fieldsArea.setVisible(one)
        parts = getattr(b, "_kc_parts", None)
        if parts is None:
            form.verticalLayoutWidget.setVisible(one)
        else:
            parts.say(b)
        b.updateTitle()
        b.on_current_row_changed()  # (its menu's ticks: `tick`)

    # --- shown ------------------------------------------------------------------------------------------------------

    def place(self) -> None:
        """The buttons in the editor's place."""
        from .choosebar import Bar

        form = self.browser.form
        if self.bar is None:
            self.bar = Bar(self)
            form.verticalLayout.addWidget(self.bar, 1)
        parts = getattr(self.browser, "_kc_parts", None)
        if parts is not None:
            parts.said.hide()
        form.fieldsArea.setVisible(False)
        self.bar.setVisible(True)
        form.verticalLayoutWidget.setVisible(True)

    def show(self) -> None:
        from ..ui import a11y

        there, n, _notes = counts(self.browser)
        if n != self.said:
            self.said = n
            a11y.say(f"{n:,} Selected")
        self.bar.say(n, there)
        self.browser.updateTitle()  # (which leaves the number to the buttons)
        self.asked += 1  # (what was asked of others)
        self.ask.start()

    @guard.safe(None)
    def again(self) -> None:
        """Anki has seen to its editor and its menus for the rows that are chosen now."""
        if self.on:
            if self.many():
                self.place()
                self.show()
            else:
                self.end()

    # --- what all of them are ---------------------------------------------------------------------------------------

    @guard.safe(None)
    def look(self, then: Callable[[], Any] | None = None) -> None:
        """then() once it is known, if the same are still chosen."""
        b = self.browser
        if not self.on:
            return
        self.asked += 1
        asked = self.asked

        def have(states: States) -> None:
            if asked == self.asked:
                self.states = states
                self.tick()
                self.bar.name()
                if then is not None:
                    then()

        if waits(b):  # (the engine is busy with the search, which ends with a look at the rows that are chosen then)
            then = None
            have(States())
            return
        notes, ids = b.table.is_notes_mode(), self.ids()
        if len(ids) <= AT_ONCE:
            have(_states(b.col, ids, notes))
            return
        from aqt.operations import QueryOp

        QueryOp(parent=b, op=lambda col: _states(col, ids, notes), success=have).run_in_background()

    @guard.safe(None)
    def tick(self, *_rows: Any) -> None:
        """Browse's menu does what the buttons do: Toggle Suspend and Toggle Mark turn over what is ticked there, by the
        card in use otherwise."""
        if not self.on:
            return
        form = self.browser.form
        for name, are in (("actionToggle_Suspend", self.states.suspended), ("actionToggle_Mark", self.states.marked)):
            action = getattr(form, name, None)
            if action is not None:
                action.setChecked(are)

    # --- keys -------------------------------------------------------------------------------------------------------

    @guard.safe(False)
    def eventFilter(self, _view: Any, event: Any) -> bool:  # noqa: N802
        kind = event.type()
        if kind == QEvent.Type.Resize and self.frame is not None:
            self.frame.follow()
        if kind != QEvent.Type.KeyPress or not on(KEY):
            return False
        key, at = event.key(), self.view.currentIndex()
        if event.modifiers() & HELD_KEYS:
            self.by_hand = True  # (Qt chooses as the key goes on to the list)
            QTimer.singleShot(0, self.key_done)
            return False
        if key in PICKS and at.isValid() and (self.on or (key != Qt.Key.Key_Space and not event.spontaneous())):
            self.hold(at)  # (Kioku's own key, for a controller; a keyboard's Return does nothing in Anki's list)
        elif self.on and (row := self.step(key)) is not None:
            to = self.view.model().index(row, self.view.horizontalHeader().logicalIndex(0))
            self.view.selectionModel().setCurrentIndex(to, Flag.NoUpdate)
            self.view.scrollTo(to)
        else:
            return False
        if self.on:
            if self.frame is None:
                self.frame = _Frame(self.view)
            self.frame.come()
        return True

    def key_done(self) -> None:
        self.by_hand = False

    def step(self, key: Any) -> int | None:
        """The row that a key goes to."""
        rows, at = self.view.model().rowCount(), max(self.view.currentIndex().row(), 0)
        page = max(1, self.view.viewport().height() // max(1, self.view.rowHeight(at)) - 1)
        to = {
            Qt.Key.Key_Up: at - 1,
            Qt.Key.Key_Down: at + 1,
            Qt.Key.Key_PageUp: at - page,
            Qt.Key.Key_PageDown: at + page,
            Qt.Key.Key_Home: 0,
            Qt.Key.Key_End: rows - 1,
        }.get(key)
        return None if to is None or not rows else min(max(to, 0), rows - 1)


def _states(col: Any, ids: Any, notes: bool) -> States:
    from anki.consts import QUEUE_TYPE_SUSPENDED
    from anki.tags import MARKED_TAG
    from anki.utils import ids2str

    these = ids2str(ids)
    cards = f"from cards where {'nid' if notes else 'id'} in {these}"
    of = these if notes else f"(select nid {cards})"
    awake = col.db.scalar(f"select 1 {cards} and queue != {QUEUE_TYPE_SUSPENDED} limit 1")
    plain = col.db.scalar(f"select 1 from notes where id in {of} and tags not like ? limit 1", f"% {MARKED_TAG} %")
    flags = col.db.list(f"select distinct flags & 7 {cards} limit 2")
    gone, chosen = col.db.first(f"select count(distinct nid), count() {cards}")
    every = chosen if notes else col.db.scalar(f"select count() from cards where nid in {of}")
    return States(not awake, not plain, flags[0] if len(flags) == 1 else None, Goes(gone, every, every - chosen))


class _Frame(QWidget):
    """Round the row that the keys are at."""

    def __init__(self, view: Any) -> None:
        super().__init__(view.viewport())
        self.view = view
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        view.verticalScrollBar().valueChanged.connect(self.follow)

    def come(self) -> None:
        self.show()
        self.follow()
        self.raise_()

    @guard.safe(None)
    def follow(self, *_at: Any) -> None:
        at = self.view.currentIndex()
        if self.isHidden() or not at.isValid():
            return
        row = self.view.visualRect(at.siblingAtColumn(self.view.horizontalHeader().logicalIndex(0)))
        self.setGeometry(0, row.y(), self.view.viewport().width(), row.height())

    @guard.safe(None)
    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        from ..ui import look

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(look.palette(is_night())["accent"]), 2))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 2, -1, -2), 12, 12)
        p.end()


# --- for the rest of the kit ----------------------------------------------------------------------------------------


def of(browser: Any) -> Choosing | None:
    return getattr(browser.form.tableView, "_kc_choosing", None)


def chooses(browser: Any) -> bool:
    """Cards are being chosen, and their number stands over the buttons."""
    choosing = of(browser)
    return choosing is not None and choosing.on


def placed(browser: Any) -> None:
    """The window's two parts have changed places."""
    if chooses(browser):
        of(browser).place()  # type: ignore[union-attr]


# --- around Anki's functions ----------------------------------------------------------------------------------------


def _in_browser() -> None:
    from aqt.browser.browser import Browser
    from aqt.browser.table import Table

    @patch.around(Browser, "setupSearch")
    def setup(plain: Any, browser: Any, *args: Any, **kwargs: Any) -> None:
        Choosing(browser)  # (before the first cards come)
        plain(browser, *args, **kwargs)

    @patch.around(Table, "_qualify_selected_rows")
    def qualify(plain: Any, table: Any, rows: Any, *current: Any) -> Any:
        choosing = of(table.browser)
        if choosing is not None:
            choosing.found = bool(rows)
        return plain(table, rows, *current)

    @patch.around(Browser, "updateTitle")
    def update_title(plain: Any, browser: Any) -> None:
        if chooses(browser):
            browser.setWindowTitle("Browse")
        else:
            plain(browser)


def _row(browser: Any) -> None:
    choosing = of(browser)
    if choosing is not None:
        choosing.again()


def _operated(changes: Any, _handler: Any) -> None:
    from .cardontop import open_window

    b = open_window()
    if b is not None and chooses(b) and (changes.card or changes.note):
        # (Anki comes after this: with one card chosen it shows its editor again for the note that has changed)
        QTimer.singleShot(0, of(b).again)  # type: ignore[union-attr]


def _theme() -> None:
    from .cardontop import open_window

    b = open_window()
    choosing = of(b) if b is not None else None
    if choosing is not None and choosing.bar is not None:
        choosing.bar.restyle()


def install() -> None:
    from aqt import gui_hooks

    later.when_imported("aqt.browser.browser", "choosing cards in Browse", _in_browser)
    gui_hooks.browser_did_change_row.append(_row)
    gui_hooks.operation_did_execute.append(_operated)
    gui_hooks.theme_did_change.append(_theme)
