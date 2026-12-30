"""The pieces the kit's makeovers of Anki's windows are built from: a column of readable width, buttons in Kioku's title
bar, the one wide button at the bottom, a search field, the forms' small text jobs.

Anki's widgets are moved, never replaced: its code still finds them, and their signals and shortcuts stay."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QBoxLayout,
    QColor,
    QDialogButtonBox,
    QEvent,
    QGridLayout,
    QLineEdit,
    QObject,
    QPalette,
    QPushButton,
    QSize,
    QSizePolicy,
    QTimer,
    QVBoxLayout,
    QWidget,
)

from ..config import on
from ..core import guard
from ..core.state import is_night, unmarked
from ..ui import fit, look, navbar
from . import glyphs

# what the kit has made of a window
DONE = "kcAnkiLook"  # it has looked at it, once
PLAIN = "kcAnkiPlain"  # and left it in Anki's look
ROUND_CARD = "kcRoundCard"  # it is a rounded card (roundcards.py)

TITLE_ACTIONS = "kcTitleActions"  # the names of the buttons already in a window's title bar
GLASS_ICON = "kcGlassIcon"  # a glass button's symbol, drawn again when the theme changes
SEARCH_ICON = "kcIcon"  # a search field that has its magnifier
_UNSEEN = str.maketrans("", "", "\u2068\u2069")  # Anki's marks round a name in another writing direction


def active() -> bool:
    return on("anki_windows")


def plain(text: str) -> str:
    """A button's or label's text as it reads."""
    return unmarked(text).translate(_UNSEEN)


def repolish(*widgets: Any) -> None:
    """The style sheet's rules again, after a property they ask for has changed."""
    for w in widgets:
        w.style().unpolish(w)
        w.style().polish(w)


# --- layouts ----------------------------------------------------------------------------------------


def find_layout(layout: Any, widget: Any) -> Any:
    """The layout that widget sits in: this one, or one inside it."""
    if layout is None:
        return None
    if layout.indexOf(widget) >= 0:
        return layout
    for i in range(layout.count()):
        found = find_layout(layout.itemAt(i).layout(), widget)
        if found is not None:
            return found
    return None


def out_of_box(box: Any, button: Any) -> None:
    """A button taken out of its button box, for a place of its own (left in, the box takes it back when it next lays
    itself out). Qt gives a standard one its style explicitly, and only the box keeps that up to date: without the
    second line, the next change of theme or style uses a style that is gone, and the app closes."""
    box.removeButton(button)
    button.setStyle(None)


def take_buttons(layout: Any) -> Any:
    """The button box at a window's bottom, out of its layout; None when something else is last."""
    last = layout.itemAt(layout.count() - 1) if isinstance(layout, QBoxLayout) and layout.count() else None
    if last is None or not isinstance(last.widget(), QDialogButtonBox):
        return None
    layout.takeAt(layout.count() - 1)
    return last.widget()


class Column(QWidget):
    """Widgets one under another, at most a readable width (ui/fit.py) and centred (an iPad). The side margins follow
    the width here, in the resize itself."""

    def __init__(self, widgets: tuple[Any, ...], spacing: int, margins: tuple[int, int, int, int]) -> None:
        super().__init__()
        self.setObjectName("kcPageBody")
        self.side = margins[0]
        box = QVBoxLayout(self)
        box.setContentsMargins(*margins)
        box.setSpacing(spacing)
        for w in widgets:
            box.addWidget(w)

    def set_side(self, side: int) -> None:
        self.side = side
        m = self.layout().contentsMargins()
        self.layout().setContentsMargins(side, m.top(), side, m.bottom())

    @guard.safe(None)
    def resizeEvent(self, evt: Any) -> None:  # noqa: N802
        m = self.layout().contentsMargins()
        side = self.side + max(0, (self.width() - fit.column() - 2 * look.INSET) // 2)
        if m.left() != side:
            self.layout().setContentsMargins(side, m.top(), side, m.bottom())
        super().resizeEvent(evt)


def column(*widgets: Any, spacing: int = 12, margins: tuple[int, int, int, int] = (0, 0, 0, 0)) -> Column:
    return Column(widgets, spacing, margins)


def in_column(widget: Any, stretch: int = 0) -> None:
    """widget, where it is, inside a column of its own: the lists and bottom buttons of a window that fills an iPad."""
    parent = widget.parentWidget()
    if parent is None or getattr(widget, "_kc_column", False):
        return
    layout = find_layout(parent.layout(), widget)
    if not isinstance(layout, (QGridLayout, QBoxLayout)):
        return
    index = layout.indexOf(widget)
    cell = layout.getItemPosition(index) if isinstance(layout, QGridLayout) else None
    layout.removeWidget(widget)
    holder = column(widget)
    if stretch:  # (the list before the space under it)
        holder.layout().setStretchFactor(widget, 10)
        holder.layout().addStretch(1)
    if cell is not None:
        layout.addWidget(holder, *cell)
    else:
        layout.insertWidget(index, holder, stretch)
    widget._kc_column = True


def inset_column(widget: Any) -> None:
    """widget's column 16 from the screen's sides, as the cards above it, in place of the dialog's own margins."""
    holder = widget.parentWidget()
    if not isinstance(holder, Column) or holder.parentWidget() is None:
        return
    row = find_layout(holder.parentWidget().layout(), holder)
    if row is None:
        return
    m = row.contentsMargins()
    row.setContentsMargins(0, m.top(), 0, m.bottom())
    holder.set_side(look.INSET)


# --- the title bar ----------------------------------------------------------------------------------


def title_bar(w: Any) -> Any:
    """Kioku's title bar over this window, or None."""
    import kioku.windows as windows

    bar = getattr(windows, "TitleBar", None)
    return w.findChild(bar) if bar is not None else None


def glass(button: Any, symbol: str, name: str) -> None:
    """A button as a round glass one with a symbol of glyphs.py; its name for VoiceOver."""
    keys = button.shortcut()
    button.setText("")  # (Qt drops a button's shortcut with its text)
    button.setShortcut(keys)
    button.setIcon(glyphs.icon(symbol, is_night()))
    button.setIconSize(QSize(glyphs.SIZE, glyphs.SIZE))
    button.setProperty(navbar.CAPSULE, False)
    button.setProperty(navbar.GLASS, True)
    button.setProperty(GLASS_ICON, symbol)
    button.setFixedSize(42, 42)
    button.setToolTip(name)
    button.setAccessibleName(name)
    repolish(button)


def title_action(w: Any, name: str, run: Callable[[], None], symbol: str = "") -> Any:
    """A button at the right of the title bar, once per window and name; with a symbol, a round glass one."""
    bar = title_bar(w)
    if bar is None:
        return None
    there = set(w.property(TITLE_ACTIONS) or [])
    if name in there:
        return None
    button = bar.add_action(name, lambda _=False: run())
    if symbol:
        glass(button, symbol, name)
    right = getattr(bar, "_right", None)
    if right is not None and right.layout() is not None:
        right.layout().setSpacing(8)
        navbar.fit_right(right)
    w.setProperty(TITLE_ACTIONS, sorted(there | {name}))
    return button


# --- the buttons at the bottom ----------------------------------------------------------------------


class _Wide(QObject):
    """One button takes its box's free width, by its stretch in the box's own row. QDialogButtonBox builds that row
    again after a style change or a button added, so it is set again then. (Not a minimum width: one that followed the
    box's made the window grow without end.)"""

    def __init__(self, box: Any, button: Any) -> None:
        super().__init__(box)
        self.box, self.button, self.pending = box, button, False
        box.installEventFilter(self)
        self.fit()

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if not self.pending and evt.type() in (QEvent.Type.LayoutRequest, QEvent.Type.Show, QEvent.Type.StyleChange):
            self.pending = True
            QTimer.singleShot(0, self.fit)
        return False

    def fit(self) -> None:
        self.pending = False
        layout = self.box.layout()
        if not isinstance(layout, QBoxLayout):
            return
        index = layout.indexOf(self.button)
        if index >= 0 and layout.stretch(index) != 1:  # (setting it lays the row out again)
            layout.setStretch(index, 1)


def wide(box: Any, button: Any) -> None:
    """button as the wide blue capsule of this button box (one per box)."""
    button.setProperty("kcWide", True)
    button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    if getattr(box, "_kc_wide", None) is None:
        box._kc_wide = _Wide(box, button)


def hide(button: Any) -> None:
    button.setVisible(False)


def bottom_buttons(box: Any) -> None:
    """A window that fills the screen: Cancel, Close and Help off the bottom (Back cancels, as in every other window),
    the button that does the work one wide capsule, others plain text."""
    role = QDialogButtonBox.ButtonRole
    shown = []
    for button in box.buttons():
        kind = box.buttonRole(button)
        button.setAutoDefault(False)
        button.setDefault(False)
        if kind in (role.RejectRole, role.HelpRole):
            hide(button)
            continue
        shown.append(button)
        if kind in (role.AcceptRole, role.YesRole, role.ApplyRole):
            wide(box, button)
        else:
            button.setProperty("kcPlain", True)
    repolish(*shown)
    box.setCenterButtons(True)
    if not shown:
        box.setVisible(False)


def form_buttons(box: Any) -> None:
    """The buttons of a window that keeps them all: the one that saves filled in the accent colour, Cancel and the like
    grey, Restore Defaults and Help as text."""
    role = QDialogButtonBox.ButtonRole
    for button in box.buttons():
        kind = box.buttonRole(button)
        button.setAutoDefault(False)
        button.setDefault(False)
        if kind in (role.AcceptRole, role.YesRole, role.ApplyRole):
            button.setProperty("kcProminent", True)
        elif kind in (role.ResetRole, role.HelpRole, role.ActionRole):
            button.setProperty("kcPlain", True)
        repolish(button)


# --- fields -----------------------------------------------------------------------------------------


def placeholder(edit: Any) -> None:
    """An empty field's words in the theme's grey."""
    pal = edit.palette()
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(look.palette(is_night())["sub"]))
    edit.setPalette(pal)


def search_field(line: Any) -> None:
    """The magnifier and the word Search in an empty search field."""
    line.setPlaceholderText("Search")
    if not line.property(SEARCH_ICON):
        line.addAction(glyphs.icon("search", is_night()), QLineEdit.ActionPosition.LeadingPosition)
        line.setProperty(SEARCH_ICON, True)
    placeholder(line)


def redraw_symbols(w: Any) -> None:
    """A window's symbols and placeholders in the theme in use."""
    night = is_night()
    for button in w.findChildren(QPushButton):
        if button.property(GLASS_ICON):
            button.setIcon(glyphs.icon(str(button.property(GLASS_ICON)), night))
    for edit in w.findChildren(QLineEdit):
        if edit.property(SEARCH_ICON):
            for action in edit.actions():
                action.setIcon(glyphs.icon("search", night))
            placeholder(edit)
