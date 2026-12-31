"""Rows of the kit's own pages, each bound to its setting.

A page (pages/) says `phone.switch(card, "deck_swipe", "Swipe a Deck")`; the row shows the setting, and a finger on it
saves the new value and makes it visible at once (apply.py). Nothing waits for Settings to close.

`Rows` knows every row by a name, mostly its setting's, so that a change made elsewhere (another row, Reset, a style
switched) shows on it too. A row can stand for several settings (`mapped`, `switches`).

The card is one of rows.py, whose rows the web page draws, or one of ui/cards.py's, whose rows are widgets: both take
the same calls. What only the widgets need (a page with the list of a choice, a color button) is here as well.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import QCheckBox, QColor, QColorDialog, QPushButton, qconnect

from ..config import DEFAULTS, save, settings
from ..core.state import is_night
from . import styles, undo
from .apply import BAR_ANEW, apply_change

# a setting -> rows that show something of it besides its own (the first of the backgrounds is the accent's)
ALSO = {
    "accent": {"page_tint"},
    "bar_style": {"page_tint", "counts_at_side", "timer_at_side"},
    "pos_timer": {"timer_at", "timer_at_side"},
    "swipe_grade": {"swipe_right"},
    "tone_on": {"tone_level"},
    "tone_sun": {"tone_level"},
    "tone_night": {"tone_level"},
}


def put(row: Any, value: Any) -> None:
    """The row shows this value; nothing is saved."""
    row.blockSignals(True)
    if isinstance(row, QCheckBox):
        row.setChecked(bool(value))
    elif hasattr(row, "kc_detail"):  # (one that opens a page, with what is set there)
        row.kc_detail(value)
    else:
        row.set_value(value)
    row.blockSignals(False)


class Rows:
    def __init__(self, nav: Any) -> None:
        self.nav = nav  # PrefsNav; None: Settings isn't a list of pages, and all rows are on one
        self.widgets: dict[str, Any] = {}  # name -> the row, or its control
        # rows for several settings: name -> (what they show, the settings behind them)
        self.joined: dict[str, tuple[Callable[[dict[str, Any]], Any], set[str]]] = {}
        self.bar_dirty = False  # the answer bar is made again as Settings closes
        self._fresh: dict[str, Any] = {}  # the last page of each kind that open_fresh made

    def page(self, title: str) -> Any:
        from ..ui import cards

        return cards.Page(title) if self.nav is None else self.nav.page(title)

    # --- making rows ---------------------------------------------------------------------------------------

    def switch(self, card: Any, key: str, text: str) -> None:
        self.widgets[key] = card.switch(text, bool(settings().get(key)), lambda v: self.changed(key, v))

    def switches(self, card: Any, keys: tuple[str, ...], text: str) -> None:
        """One switch for settings that belong together: on while any of them is on."""

        def shown(s: dict[str, Any]) -> bool:
            return any(s.get(k) for k in keys)

        name = "+".join(keys)
        self.joined[name] = (shown, set(keys))
        self.widgets[name] = card.switch(
            text, shown(settings()), lambda v: self.changed_all(dict.fromkeys(keys, bool(v)))
        )

    def choice(self, card: Any, key: str, text: str, options: dict[str, str]) -> None:
        current = str(settings().get(key, DEFAULTS[key]))
        self.widgets[key] = self.picker(card, text, options, current, lambda v: self.changed(key, v))

    def mapped(
        self,
        card: Any,
        name: str,
        text: str,
        options: dict[str, str],
        shown: Callable[[dict[str, Any]], str],
        values: dict[str, dict[str, Any]],
    ) -> None:
        """One choice for settings that belong together: `values` is what each choice saves."""
        self.joined[name] = (shown, {k for v in values.values() for k in v})
        self.widgets[name] = self.picker(
            card, text, options, shown(settings()), lambda v: self.changed_all(values.get(v, {}))
        )

    def picker(self, card: Any, text: str, options: dict[str, str], current: str, chosen: Callable[[str], None]) -> Any:
        """The choice in use, and a tap for the others: a menu, or a page of them where the list is long."""
        if self.nav is None:
            return card.choice(text, options, current, chosen)
        return card.picker(text, options, current, lambda row: self.open_choices(row, chosen), chosen)

    def stepper(self, card: Any, key: str, text: str, low: int, high: int, unit: str, step: int = 1) -> None:
        value = int(settings().get(key, DEFAULTS[key]))
        self.widgets[key] = card.stepper(text, value, low, high, lambda v: self.changed(key, int(v)), step, unit)

    def swatches(self, card: Any, key: str, title: str, options: Callable[[], Any]) -> None:
        from .palettes import Swatches

        row = Swatches(title, options(), str(settings().get(key)), lambda v: self.changed(key, v))
        row.kc_options = options
        card._add(row)
        self.widgets[key] = row

    def color(self, card: Any, key: str, text: str) -> None:
        if self.nav is not None and self.nav.data:  # (iOS's own color picker)
            self.widgets[key] = card.color(text, lambda: str(settings().get(key)), lambda name: self.changed(key, name))
            return
        well = ColorWell(str(settings().get(key)), lambda name: self.changed(key, name))
        self.widgets[key] = card.value(text, well)

    def open_choices(self, row: Any, chosen: Callable[[str], None]) -> None:
        """A page with the choices of a row, a checkmark at the one in use; a tap takes one and goes back."""

        def pick(value: str) -> None:
            row.set_value(value)
            chosen(value)
            self.nav.back()

        def build(page: Any) -> None:
            card = page.section("")
            for value, label in row.options.items():
                card.check(label, value == row.value(), lambda v=value: pick(v))

        self.open_fresh("choices", row.title, build)

    def open_fresh(self, kind: str, title: str, build: Callable[[Any], None]) -> None:
        """A page made anew each time it is opened, in place of the last one of its kind. The search leaves it out."""
        page = self.page(title)
        page.scroll.setProperty("kcChoicePage", True)
        build(page)
        page.finish()
        old, self._fresh[kind] = self._fresh.get(kind), page
        self.nav.open(page.scroll, title)
        if old is not None:  # shown no more
            index = self.nav.tabs.indexOf(old.scroll)
            if index >= 0:
                self.nav.tabs.removeTab(index)
            old.scroll.deleteLater()

    # --- a finger on a row ---------------------------------------------------------------------------------

    def changed(self, key: str, new: Any) -> None:
        if key == "bar_style":  # (each has its own look: the other one's comes back with it)
            box = styles.box_back()
            self.changed_all(styles.switch(str(new)), box)
        else:
            self.changed_all({key: new})

    def changed_all(self, values: dict[str, Any], also: Callable[[], Any] | None = None) -> None:
        """Saved once, then made visible together. also: what Undo has to put back besides."""
        if values:
            undo.remember(values, also=also)
            save(values)
            self.show(set(values))

    def show(self, keys: set[str]) -> None:
        """These settings are other ones now: wherever they are used, and on their rows."""
        apply_change(keys)
        if keys & BAR_ANEW:
            self.bar_dirty = True
        self.refresh(keys.union(*(ALSO.get(k, ()) for k in keys)))

    def refresh(self, keys: set[str]) -> None:
        """The rows of these settings show what they are now."""
        s = settings()
        for name, row in self.widgets.items():
            shown, behind = self.joined.get(name, (None, {name}))
            if not behind & keys:
                continue
            if hasattr(row, "kc_options"):
                row.set_options(row.kc_options())
            put(row, s.get(name) if shown is None else shown(s))
        if "enabled" in keys:
            self.enable_all(bool(s["enabled"]))

    def enable_all(self, enabled: bool) -> None:
        """With All Changes off the other rows do nothing, and say so."""
        for name, row in self.widgets.items():
            if name != "enabled":
                row.setEnabled(enabled)


class ColorWell(QPushButton):
    """iOS's color well as a widget: a round swatch with a light ring. The color's code is its name for VoiceOver."""

    def __init__(self, color: str, chosen: Callable[[str], None]) -> None:
        super().__init__()
        self.color, self.chosen = color, chosen
        self.setFixedSize(30, 30)
        self.set_value(color)
        qconnect(self.clicked, lambda _=False: self._pick())

    def set_value(self, color: Any) -> None:
        self.color = color = str(color)
        ring = "rgba(255,255,255,0.28)" if is_night() else "rgba(0,0,0,0.12)"
        self.setToolTip(color)
        self.setAccessibleName(color)
        self.setStyleSheet(
            f"QPushButton {{ background: {color}; border: 2px solid {ring}; border-radius: 15px;"
            " min-width: 26px; max-width: 26px; min-height: 26px; max-height: 26px; padding: 0; }"
            f"QPushButton:pressed {{ border: 2px solid {ring}; background: {color}; }}"
        )

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self.color), self.window(), "Color")
        if chosen.isValid():
            self.set_value(chosen.name())
            self.chosen(chosen.name())
