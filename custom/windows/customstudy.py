"""Custom Study: its six kinds as a list to choose from, the number under a heading that says what it counts, what to
cram as a menu, how many cards there are as a note, and one wide button. Then its list of tags (tags)."""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..ui import cards, controls, look
from . import parts, rowlist
from .parts import plain


def window(dlg: Any) -> None:
    f = dlg.form
    radios = [f.radioNew, f.radioRev, f.radioForgot, f.radioAhead, f.radioPreview, f.radioCram]
    _put_away(dlg, [*radios, f.groupBox], f.buttonBox)
    page = cards.Page()
    kinds = page.section("Study")
    ticks = [
        (radio, kinds.check(plain(radio.text()), radio.isChecked(), lambda r=radio: r.click()).kc_tick)
        for radio in radios
    ]
    detail = page.section(" ")
    amount = controls.stepper_for(f.spin)
    f.spin.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    f.spin.setProperty("kcLead", True)  # (the value is the row's text: black, not a grey detail)
    row, inside = detail._row("")
    inside.takeAt(0).widget().deleteLater()  # (its empty title)
    inside.addWidget(amount, 1)
    detail._add(row)
    cram = detail.picker(
        plain(f.groupBox.title()) or "Cards",
        {str(i): f.cardType.item(i).text() for i in range(f.cardType.count())},
        str(max(0, f.cardType.currentRow())),
        None,
        lambda key: f.cardType.setCurrentRow(int(key)),
    )
    available = page.note("")
    page.finish()

    outer = QVBoxLayout(dlg)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    outer.addWidget(page.scroll, 1)
    outer.addWidget(parts.column(f.buttonBox, margins=(look.INSET, 8, look.INSET, 12)))
    parts.bottom_buttons(f.buttonBox)
    ok = f.buttonBox.button(QDialogButtonBox.StandardButton.Ok)

    def sync(*_args: Any) -> None:
        """What Anki's handler has put in its own widgets, on the page."""
        for radio, tick in ticks:
            tick(radio.isChecked())
        counts, unit = f.preSpin.text().strip(), f.postSpin.text().strip()
        detail.header.setText(counts[:1].upper() + counts[1:])
        suffix = f" {unit}" if unit else ""
        if f.spin.suffix() != suffix:
            f.spin.setSuffix(suffix)
        cram.setVisible(not f.cardType.isHidden())
        cram.set_value(str(max(0, f.cardType.currentRow())))
        available.setText(f.title.text())
        available.setVisible(not f.title.isHidden() and bool(f.title.text()))
        if ok is not None:
            ok.setText(plain(ok.text()))

    for radio in radios:
        qconnect(radio.clicked, sync)  # (after Anki's own handler, connected first)
    qconnect(f.spin.valueChanged, sync)
    sync()


def _put_away(dlg: Any, widgets: list[Any], box: Any) -> None:
    """Anki's widgets hidden, still there for its code; the dialog's layout off it."""
    old = dlg.layout()
    keep = QWidget(dlg)
    keep.hide()
    kept = QVBoxLayout(keep)
    for w in [*widgets, box]:
        if old is not None:
            old.removeWidget(w)
    for w in widgets:
        kept.addWidget(w)
    if old is not None:
        spare = QWidget()
        spare.setLayout(old)
        spare.deleteLater()


def tags(dlg: Any) -> None:
    """Two lists of tags to choose several from: a tick on the chosen ones, a tap ticks or unticks. "Require one or more
    of these tags" is a switch in a row over them."""
    f, layout = dlg.form, dlg.layout()
    if layout is None:
        return
    for view in (f.activeList, f.inactiveList):
        view.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        rowlist.look(view)
    row = _switch_row(plain(f.activeCheck.text()).rstrip(":"), f.activeCheck, layout)
    layout.insertWidget(0, row)
    f.label.setProperty("kcSectionLabel", True)
    f.label.setText(plain(f.label.text()).rstrip(":"))
    parts.repolish(f.label)
    layout.setContentsMargins(look.INSET, 8, look.INSET, 8)
    layout.setSpacing(10)
    parts.bottom_buttons(f.buttonBox)
    for widget, stretch in ((row, 0), (f.activeList, 1), (f.label, 0), (f.inactiveList, 1), (f.buttonBox, 0)):
        parts.in_column(widget, stretch)


def _switch_row(text: str, check: Any, layout: Any) -> QFrame:
    check.setText("")
    row = QFrame()
    row.setObjectName("kcCard")
    row.setMinimumHeight(look.ROW_H)
    inside = QHBoxLayout(row)
    inside.setContentsMargins(look.INSET, 6, look.INSET, 6)
    title = QLabel(text)
    title.setWordWrap(True)
    title.setProperty("kcRowLabel", True)
    inside.addWidget(title, 1)
    layout.removeWidget(check)
    inside.addWidget(check)
    return row
