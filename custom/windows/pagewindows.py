"""Anki's windows that are a web page with buttons under it: Statistics, the card Preview, Card Types, Card Info.

The page has the window, and what is under it is one low row: Statistics' deck, as Add shows it, with Save PDF as a
share button in the title bar; Preview's Replay Audio, Back Side Only, ‹ and ›; Card Types' Add Field, Flip and Save,
its template over the preview while the phone is upright. Close, Cancel and Help are off the bottom, as in the kit's
other windows (Back closes, and asks about changes where Anki does).

ankiwindows.WINDOWS names these functions. The buttons are Anki's own, moved: Anki enables them, and their shortcuts and
add-ons' handlers stay. Left to itself, Kioku puts a row that is too wide for the screen in a column, over the page."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QBoxLayout,
    QCheckBox,
    QDialogButtonBox,
    QEvent,
    QFrame,
    QHBoxLayout,
    QObject,
    QPoint,
    QPushButton,
    QShortcut,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..core import guard
from ..ui import look, menus, navbar
from . import choosers, parts

BAR = "kcLowBar"
STEP = "kcStep"  # ‹ and ›: wider than the round ones, they are tapped again and again
MAIN = "kcMain"  # the button that saves
# windows that are a page and little else: the page's own colour round it, no seam
PAGES = {"NewDeckStats", "BrowserPreviewer", "CardInfoDialog"}
WINDOWS = PAGES | {"CardLayout"}
UPRIGHT = 700  # a window narrower than this has Card Types' two halves one over the other
# Card Types' two halves: their names close over them, room between Front, Back and Styling
CARD_TYPES = """
QGroupBox { margin-top: 26px; }
QGroupBox::title { top: 0px; }
QRadioButton { padding-right: 12px; }
QComboBox#templatesBox, QComboBox#cloze_number_combo { min-height: 36px; padding-right: 0px; }
QComboBox#templatesBox::drop-down, QComboBox#cloze_number_combo::drop-down { width: 10px; }
"""


def sheet(name: str, night: bool) -> str:
    """The last part of the style sheet of a window of this name: the row's capsules, 44 high, a switch in it filled
    when on; and what else each kind of window needs."""
    if name not in WINDOWS:
        return ""
    c, more = look.palette(night), CARD_TYPES
    if name in PAGES:
        from aqt import colors
        from aqt.theme import theme_manager

        canvas, c = theme_manager.var(colors.CANVAS), {**c, "glass": theme_manager.var(colors.CANVAS_ELEVATED)}
        more = f"""
QDialog, QWidget#kcPageBody, QWidget#{navbar.TITLE_BAR} {{ background: {canvas}; }}
QFrame#kcCard {{ background: {c["glass"]}; }}
"""
    button, check = f"QWidget#{BAR} QPushButton", f"QWidget#{BAR} QCheckBox"
    states = ", ".join([button + s for s in ("", ":hover", ":focus", ":default", ":flat")] + [check])
    return f"""{more}
{states} {{ background: {c["glass"]}; color: {c["fg"]}; border: 1px solid {c["glass_rim"]}; border-radius: 22px;
  outline: none; margin: 0px; padding: 0 16px; min-height: 42px; max-height: 42px; min-width: 0px;
  font-size: 17px; font-weight: 500; spacing: 0px; }}
{button}[kcGlass="true"] {{ padding: 0; min-width: 42px; max-width: 42px; }}
{button}[{STEP}="true"] {{ padding: 0; min-width: 58px; max-width: 58px; }}
{button}:pressed, {check}:pressed {{ background: {c["pressed"]}; }}
{button}:disabled {{ color: {c["faint"]}; }}
{button}[{MAIN}="true"], {check}:checked {{ background: {c["accent"]}; color: #ffffff; border-color: {c["accent"]};
  font-weight: 600; }}
{button}[{MAIN}="true"]:pressed {{ color: rgba(255,255,255,0.65); }}
{check}::indicator {{ width: 0px; height: 0px; image: none; border: none; }}
"""


# --- the low row ------------------------------------------------------------------------------------


def _bar(*widgets: Any, spacing: int = 8) -> Any:
    """The low row, in a readable width and clear of the screen's sides. None among the widgets: free room."""
    bar = QWidget()
    bar.setObjectName(BAR)
    row = QHBoxLayout(bar)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(spacing)
    for w in widgets:
        if w is None:
            row.addStretch(1)
            continue
        w.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # (no ring round the first one)
        row.addWidget(w, 1 if w.property(MAIN) else 0)
    return _low(bar)


def _low(w: Any) -> Any:
    return parts.column(w, margins=(look.INSET, 8, look.INSET, 6))


def _under(layout: Any, page: Any, row: Any) -> None:
    """row as the window's last, all the height over it the page's."""
    layout.setStretchFactor(page, 1)
    layout.addWidget(row)


def _never_stacked(*widgets: Any) -> None:
    """Kioku leaves a row alone that holds a widget with this property, however wide it is (its `_own_row`)."""
    import kioku.windows as windows

    for w in widgets:
        w.setProperty(getattr(windows, "WRAPPED_PROPERTY", "kiokuWrappedText"), True)


def _more(dlg: Any, buttons: Callable[[], list[Any]]) -> Any:
    """⋯ with an add-on's own buttons in its menu; the keys they have still work (Qt gives a hidden button none)."""
    more = QPushButton()
    more.setAutoDefault(False)
    parts.glass(more, "more", "More")

    def menu() -> None:
        rows = [
            (parts.plain(b.text()), b.click, b.isChecked() if b.isCheckable() else None)
            for b in buttons()
            if b.isEnabled()
        ]
        at = more.mapToGlobal(QPoint(more.width(), -8))  # its lower right corner over the ⋯
        menus.show(more, rows, at, corner=(True, True))

    qconnect(more.clicked, lambda _=False: menu())
    for b in buttons():
        if not b.shortcut().isEmpty():
            qconnect(QShortcut(b.shortcut(), dlg).activated, b.click)
    return more


# --- the windows ------------------------------------------------------------------------------------


def statistics(dlg: Any) -> None:
    f = dlg.form
    f.horizontalLayout_3.removeWidget(f.deckArea)
    f.horizontalLayout_4.removeWidget(f.deckArea)
    f.verticalLayout.setSpacing(0)
    card = QFrame()
    card.setObjectName("kcCard")
    box = QVBoxLayout(card)
    box.setContentsMargins(0, 0, 0, 0)
    box.addWidget(f.deckArea)
    choosers.row(f.deckArea)
    f.deckArea.layout().setDirection(QBoxLayout.Direction.LeftToRight)  # (Kioku put it in a column for a long name)
    card.setMinimumHeight(look.ROW_H)  # (one row: its corners are half of it)
    _under(f.verticalLayout, f.web, _low(card))
    role = QDialogButtonBox.ButtonRole.ActionRole
    save = next((b for b in f.buttonBox.buttons() if f.buttonBox.buttonRole(b) == role), None)
    parts.bottom_buttons(f.buttonBox)
    if save is not None and parts.title_action(dlg, parts.plain(save.text()), save.click, symbol="share") is not None:
        save.setVisible(False)
        if all(b.isHidden() for b in f.buttonBox.buttons()):  # (else: an add-on's own button)
            f.buttonBox.hide()
            f.horizontalLayout_3.setContentsMargins(0, 0, 0, 0)


def preview(dlg: Any) -> None:
    box = dlg.bbox
    replay, back, forward = dlg._replay, dlg._prev, dlg._next
    side = box.findChild(QCheckBox)
    row = [replay, *([side] if side is not None else []), None, back, forward]
    for b in row:
        if b is not None:
            parts.out_of_box(box, b)
    parts.glass(replay, "speaker", parts.plain(replay.text()))
    symbols = ("back", "forward") if back.text() == "<" else ("forward", "back")  # (Anki turns them for right to left)
    parts.glass(back, symbols[0], "Previous")
    parts.glass(forward, symbols[1], "Next")
    if box.buttons():  # an add-on's own buttons: behind ⋯, the row stays one row
        row.insert(row.index(None), _more(dlg, box.buttons))
    box.hide()
    if side is not None:
        _never_stacked(side)
    # (a large Interface Size, or a ⋯ as well: ‹ and › round too)
    tight = min(dlg.width(), dlg.height()) < 380 or len(row) > 5
    for b in (back, forward):
        b.setProperty(STEP, not tight)
        b.setProperty(navbar.GLASS, tight)
    holder = _bar(*row, spacing=4 if tight else 8)
    replay.parentWidget().setLayoutDirection(Qt.LayoutDirection.LeftToRight)
    for b in row:
        if isinstance(b, QPushButton):
            b.setFixedSize(60 if b.property(STEP) else 44, 44)
    dlg.vbox.setSpacing(0)
    _under(dlg.vbox, dlg._web, holder)


def card_info(dlg: Any) -> None:
    for box in dlg.findChildren(QDialogButtonBox):
        parts.bottom_buttons(box)


def card_types(dlg: Any) -> None:
    from aqt.utils import tr

    row = dlg.buttons
    buttons = [w for w in (row.itemAt(i).widget() for i in range(row.count())) if isinstance(w, QPushButton)]
    save = next((b for b in buttons if b.text() == tr.actions_save()), None)
    if save is None:
        return
    save.setProperty(MAIN, True)
    shown, others = [], []
    for b in buttons:
        row.removeWidget(b)
        if b.text() in (tr.actions_help(), tr.actions_cancel()):
            b.hide()
        elif b is dlg.add_field_button or b.text() == tr.card_templates_flip():
            shown.append(b)
        elif b is not save:  # an add-on's own
            b.hide()
            others.append(b)
    holder = _bar(*shown, *([_more(dlg, lambda: others)] if others else []), save)
    dlg.layout().setContentsMargins(0, 4, 0, 0)
    dlg.layout().setSpacing(0)
    for area in (dlg.topArea, dlg.mainArea):
        area.setContentsMargins(look.INSET, 0, look.INSET, 0)
    _under(dlg.layout(), dlg.mainArea, holder)
    dlg._kc_turn = _Halves(dlg)
    _short_names(dlg)
    _one_choice(dlg)
    for r in (dlg.topAreaForm.horizontalLayout, dlg.pform.horizontalLayout, dlg.tform.horizontalLayout):
        r.setDirection(QBoxLayout.Direction.LeftToRight)
    _never_stacked(dlg.topAreaForm.templateOptions, dlg.pform.preview_front, dlg.tform.front_button)


class _Halves(QObject):
    """Card Types' template and preview: one over the other upright, side by side with room for both."""

    def __init__(self, dlg: Any) -> None:
        super().__init__(dlg)
        self.dlg, self.split = dlg, dlg.mainArea
        # (Anki keeps the divider as the window closes, which way round included: the kit's turn of it isn't Anki's)
        own, keep, upright = self.split.saveState(), self.split.saveState, Qt.Orientation.Vertical
        self.split.saveState = lambda: own if self.split.orientation() == upright else keep()
        dlg.installEventFilter(self)
        self.fit()

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() == QEvent.Type.Resize:
            self.fit()
        return False

    def fit(self) -> None:
        way = Qt.Orientation.Vertical if self.dlg.width() < UPRIGHT else Qt.Orientation.Horizontal
        if self.split.orientation() != way:
            self.split.setOrientation(way)
            self.split.setSizes([1000] * self.split.count())
        # (sideways there is no room for "Changes below will affect …" as well)
        self.dlg.tform.changes_affect_label.setVisible(way == Qt.Orientation.Vertical)


def _short_names(dlg: Any) -> None:
    """Front and Back: "Front Template" under "Template" and "Front Preview" under "Preview" are cut off on a phone, and
    "Card Type:" takes the choice's room under a title that says Card Types."""
    from aqt.utils import tr

    for button in (dlg.tform.front_button, dlg.pform.preview_front):
        button.setText(tr.notetypes_front_field())
    for button in (dlg.tform.back_button, dlg.pform.preview_back):
        button.setText(tr.notetypes_back_field())
    dlg.topAreaForm.card_type_label.hide()


def _one_choice(dlg: Any) -> None:
    """A cloze note type has one template, so its choice is greyed: the choice of the cloze takes that place."""
    top, front = dlg.topAreaForm, dlg.pform
    cloze = front.cloze_number_combo
    if not cloze.isHidden():
        front.horizontalLayout.removeWidget(cloze)
        top.horizontalLayout.insertWidget(top.horizontalLayout.indexOf(top.templatesBox), cloze, 30)
        top.templatesBox.hide()
