"""Tools › Add-ons as an iOS list: one row per add-on with its name, a grey line under one that isn't for this Anki,
and a switch that turns it on or off. A tap on the row opens its actions in a menu (Settings…, View Page, View Files,
Delete). Get Add-ons, Install from File and Check for Updates are a card of their own, with the buttons other add-ons
put in the dialog.

Every action is Anki's own: the row is chosen in Anki's hidden list and Anki's handler runs, so its checks, questions
and hooks are kept."""

from __future__ import annotations

import logging
from typing import Any

from aqt.qt import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPoint,
    QPushButton,
    QSizePolicy,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..ui import cards, look, menus
from .parts import plain

logger = logging.getLogger(__name__)

# Anki's widgets, by their names in its form: they stay, hidden, for its handlers
FOR_ONE = ("viewPage", "config", "viewFiles", "toggleEnabled", "delete_2")
FOR_ALL = ("getAddons", "installFromFile", "checkForUpdates")


class AddonsList:
    """The list over one of Anki's Add-ons dialogs."""

    def __init__(self, dlg: Any) -> None:
        self.dlg, self.form = dlg, dlg.form
        self.page = self._made()
        for name in ("label", "addonList", *FOR_ALL, *FOR_ONE):
            getattr(self.form, name).setVisible(False)
        self.holder = QWidget(dlg)
        box = QVBoxLayout(self.holder)
        box.setContentsMargins(0, 0, 0, 0)
        box.addWidget(self.page.scroll)
        outer = dlg.layout()
        outer.setContentsMargins(0, 0, 0, 0)
        _no_spacers(outer)
        outer.insertWidget(0, self.holder, 1)
        for i in range(1, outer.count()):  # (build 128 gives its column, hidden now, half of the width)
            outer.setStretch(i, 0)
        self._follow()

    def _follow(self) -> None:
        """The rows again each time Anki fills its own list."""
        redraw = self.dlg.redrawAddons

        def redraw_addons(*args: Any, **kwargs: Any) -> None:
            redraw(*args, **kwargs)
            try:
                self.rebuild()
            except Exception:
                logger.exception("the add-ons' rows")

        self.dlg.redrawAddons = redraw_addons

    def rebuild(self) -> None:
        """A page of new rows, scrolled as the last one was."""
        old, at = self.page.scroll, self.page.scroll.verticalScrollBar().value()
        self.page = self._made()
        box = self.holder.layout()
        box.removeWidget(old)
        old.deleteLater()
        box.addWidget(self.page.scroll)
        if at:
            self.page.scroll.show()
            box.activate()
            self.page.layout.activate()
            self.page.scroll.verticalScrollBar().setValue(at)

    def _made(self) -> Any:
        page = cards.Page()
        addons = getattr(self.dlg, "addons", [])
        if addons:
            card = page.section("Installed")
            for i, addon in enumerate(addons):
                card._add(self._row(i, addon))
        page.note(f"{self.form.label.text()} Tap an add-on for its settings and files.".strip())
        card = page.section()
        for button in [getattr(self.form, name) for name in FOR_ALL] + self._others():
            card.action(plain(button.text()), button.click)
        page.finish()
        return page

    def _others(self) -> list[Any]:
        """The buttons other add-ons put in the dialog, which hide as they go in the card."""
        known = {getattr(self.form, name) for name in FOR_ALL + FOR_ONE}
        found = self.dlg.findChildren(QPushButton, options=Qt.FindChildOption.FindDirectChildrenOnly)
        others = [b for b in found if b not in known and b.text()]
        for button in others:
            button.setVisible(False)
        return others

    def _row(self, index: int, addon: Any) -> Any:
        name = addon.human_name()
        row = QPushButton()
        row.setObjectName("kcNav")
        row.setMinimumHeight(look.ROW_H + (10 if not addon.enabled or not addon.compatible() else 0))
        across = QHBoxLayout(row)
        across.setContentsMargins(look.INSET, 6, look.INSET, 6)
        across.setSpacing(10)
        title = QLabel(name)
        title.setWordWrap(True)
        title.setProperty("kcGreyed", self.dlg.should_grey(addon))
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(title)
        note = self._note(addon)
        if note:
            under = QLabel(note)
            under.setProperty("kcSubtitle", True)
            texts.addWidget(under)
        across.addLayout(texts, 1)
        switch = QCheckBox()
        switch.setChecked(bool(addon.enabled))
        switch.setAccessibleName(f"{name} on")
        qconnect(switch.toggled, lambda _on: self._toggle(index))
        across.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        qconnect(row.clicked, lambda _=False: self._actions(index, row))
        return row

    def _note(self, addon: Any) -> str:
        from ..decks import heataddon
        from ..system import builtin

        if heataddon.replaced(addon.dir_name):
            return "Built into Kioku now. You can delete this."
        if not addon.compatible():
            try:
                return f"Needs {self.dlg.compatible_string(addon)}"
            except Exception:
                return "Not compatible with this Anki"
        return "Comes with Kioku" if addon.dir_name == builtin.NAME and builtin.here() else ""

    def _choose(self, index: int) -> None:
        """This add-on alone in Anki's list, for its handlers."""
        self.form.addonList.clearSelection()  # (setCurrentRow adds to what build 128 chose again after a change)
        self.form.addonList.setCurrentRow(index)

    def _toggle(self, index: int) -> None:
        self._choose(index)
        self.dlg.onToggleEnabled()

    def _actions(self, index: int, row: Any) -> None:
        self._choose(index)
        f, dlg = self.form, self.dlg
        items: list[Any] = [
            (name or plain(button.text()), run)
            for button, name, run in (
                (f.config, "Settings…", dlg.onConfig),
                (f.viewPage, "", dlg.onViewPage),
                (f.viewFiles, "", dlg.onViewFiles),
            )
            if button.isEnabled()
        ]
        items += [None, (plain(f.delete_2.text()), dlg.onDelete)]
        at = row.mapToGlobal(QPoint(row.width() - look.INSET, row.height() // 2))
        menus.show(row, items, at, align_right=True)


def _no_spacers(layout: Any) -> None:
    """The spacers in Anki's columns, whose buttons are all hidden, take no width: the cards are as far from the
    screen's right edge as from its left."""
    for i in range(layout.count()):
        column = layout.itemAt(i).layout()
        if column is None:
            continue
        for j in range(column.count()):
            spacer = column.itemAt(j).spacerItem()
            if spacer is not None:
                spacer.changeSize(0, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Minimum)
        column.invalidate()
