"""Browse on a phone held upright: the card on top, the list of cards under it (`card_on_top`; Cards and Review ›
Actions › Card on Top in Browse).

The list is where the thumb is. The keyboard comes up over it, and not over the field that is being typed in.

- The search field stays over both, where it was.
- Anki knows the two by their places in a splitter. It hides the second one, the card, while more than one is chosen,
  and saves their heights by their places. `Parts` answers for them as if the list still came first.
- Hidden, the card would give its room to the list. From the bottom that pulls the rows up from under the finger that
  chooses them: the room stays, for what can be done with them (choosing.py).
- Held sideways (Anki has the two beside each other), and on an iPad, everything is as Anki has it.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import guard, later, patch
from ..core.state import is_night
from .browseopen import counts, waits
from .choosing import chooses, placed
from .shape import PHONE

SHARE = 46  # of a hundred: the card's, until the bar between the two has been moved
KEPT = "kcCardOnTop"  # in the profile, beside Anki's own: the heights it saved are from this order
NEEDS = (
    "splitter",
    "widget",
    "verticalLayoutWidget",
    "fieldsArea",
    "gridLayout",
    "verticalLayout",
    "verticalLayout_2",
    "verticalLayout_3",
)


def wanted(b: Any) -> bool:
    from aqt.qt import Qt

    return on("card_on_top") and b.width() < PHONE and b.form.splitter.orientation() == Qt.Orientation.Vertical


def _turned(state: Any) -> Any:
    """What Qt saves of a splitter, with its two sizes the other way round (their number and they are at 8)."""
    raw = bytes(state)
    return type(state)(raw[:12] + raw[16:20] + raw[12:16] + raw[20:]) if raw[8:12] == b"\0\0\0\2" else state


class Parts:
    """The splitter's two parts for whoever asks it for them: 0 the list, 1 the card."""

    def __init__(self, b: Any) -> None:
        from aqt.qt import QLabel, Qt

        self.form = form = b.form
        self.said = QLabel(form.verticalLayoutWidget)  # in the card's place
        self.said.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.said.hide()
        form.verticalLayout.addWidget(self.said, 1)
        self.stretch(1)
        form.splitter.widget, form.splitter.saveState = self.part, self.state
        self.restyle()

    def part(self, n: int) -> Any:
        return self.form.fieldsArea if n == 1 else self.form.widget  # (hidden as what is in it: its room stays)

    def state(self) -> Any:
        from aqt.qt import QSplitter

        return _turned(QSplitter.saveState(self.form.splitter))

    def stretch(self, n: int) -> None:
        """Both grow and shrink with the window (Anki's card keeps its height, and the list is what is left)."""
        policy = self.form.verticalLayoutWidget.sizePolicy()
        policy.setVerticalStretch(n)
        self.form.verticalLayoutWidget.setSizePolicy(policy)

    def restyle(self) -> None:
        from ..ui import look

        colour = look.palette(is_night())["sub"]
        self.said.setStyleSheet(f"QLabel {{ color: {colour}; font-size: 15px; background: transparent; }}")

    def say(self, b: Any) -> None:
        """How many are chosen, in the card's place when it isn't one."""
        if chooses(b):  # (said over the buttons)
            self.said.hide()
            return
        there, chosen, notes = counts(b)
        kind = "note" if notes else "card"
        if chosen == 1:
            text = ""
        elif chosen:
            text = f"{chosen:,} {kind}s selected"
        elif there:
            text = f"Tap a {kind} to see it here."
        else:
            text = "" if waits(b) else "No Results"
        self.said.setText(text)
        self.said.setVisible(chosen != 1)

    def forget(self) -> None:
        for name in ("widget", "saveState"):
            self.form.splitter.__dict__.pop(name, None)

    def end(self) -> None:
        self.forget()
        self.stretch(0)
        self.form.verticalLayout.removeWidget(self.said)
        self.said.hide()
        self.said.deleteLater()


def on_top(b: Any) -> bool:
    return getattr(b, "_kc_parts", None) is not None


@guard.safe(None)
def place(b: Any) -> None:
    """The two as they are to be, if they aren't."""
    top = wanted(b)
    if top == on_top(b) or not all(hasattr(b.form, name) for name in NEEDS):
        return
    from aqt.browser.layout import QSplitterHandleEventFilter

    form, split = b.form, b.form.splitter
    known = hasattr(b, "singleCard")  # (not yet while the window is being made)
    one = b.singleCard if known else not waits(b)
    if top:
        _card_first(b)
        form.verticalLayoutWidget.setVisible(True)
        form.fieldsArea.setVisible(one)
        if known:
            b._kc_parts.say(b)
    else:
        _list_first(b)
        form.verticalLayoutWidget.setVisible(one)
    placed(b)
    # (a double tap on the bar between them makes them alike: the bar is another one now)
    alike = split.findChild(QSplitterHandleEventFilter)
    if alike is not None:
        split.handle(1).installEventFilter(alike)
    if b.isVisible():
        from .beside import aside

        over = form.verticalLayout_3
        over.activate() if over.isEnabled() else over.setGeometry(over.geometry())  # (off beside an open sidebar)
        aside(b)


def _card_first(b: Any) -> None:
    import aqt

    form = b.form
    form.verticalLayout_2.removeItem(form.gridLayout)  # the search field
    form.splitter.insertWidget(0, form.verticalLayoutWidget)
    form.verticalLayout_3.insertLayout(0, form.gridLayout)
    form.verticalLayout_3.setSpacing(2)
    b._kc_parts = Parts(b)
    if not (aqt.mw.pm.profile or {}).get(KEPT):
        form.splitter.setSizes([10 * SHARE, 1000 - 10 * SHARE])


def _list_first(b: Any) -> None:
    form = b.form
    form.verticalLayout_3.removeItem(form.gridLayout)
    b._kc_parts.end()
    b._kc_parts = None
    form.splitter.insertWidget(0, form.widget)
    form.verticalLayout_2.insertLayout(0, form.gridLayout)


@guard.safe(None)
def _say(b: Any) -> None:
    """Another card is chosen, or several, or none."""
    if on_top(b):
        b._kc_parts.say(b)


def open_window() -> Any:
    """The Browse window there is, or None."""
    import aqt

    b = aqt.dialogs._dialogs["Browser"][1]
    return b if b is not None and not getattr(b, "_closeEventHasCleanedUp", True) else None


@guard.safe(None)
def refresh() -> None:
    """The setting has changed."""
    b = open_window()
    if b is not None:
        place(b)


@guard.safe(None)
def _theme() -> None:
    b = open_window()
    if on_top(b):
        b._kc_parts.restyle()


def _in_browser() -> None:
    from aqt.browser.browser import Browser

    @patch.around(Browser, "set_layout")
    def set_layout(plain: Any, b: Any, *args: Any, **kwargs: Any) -> None:
        plain(b, *args, **kwargs)
        place(b)

    @patch.around(Browser, "resizeEvent")
    def resized(plain: Any, b: Any, event: Any) -> None:
        plain(b, event)
        place(b)

    @patch.around(Browser, "_closeWindow")
    def close(plain: Any, b: Any) -> None:
        import aqt

        parts = getattr(b, "_kc_parts", None)
        if parts is not None and aqt.mw.pm.profile is not None:
            aqt.mw.pm.profile[KEPT] = True
        plain(b)
        if parts is not None:  # (nothing asks for them any more, and it all can go)
            parts.forget()


def install() -> None:
    from aqt import gui_hooks

    later.when_imported("aqt.browser.browser", "Browse with the card on top", _in_browser)
    gui_hooks.browser_did_change_row.append(_say)
    gui_hooks.theme_did_change.append(_theme)
