"""An add-on's Config, Anki's JSON editor, with a form in front of it.

Switches for true and false, the − | + stepper for whole numbers, fields for text and decimals, a section for each
group of settings one level down; lists and deeper groups stay in the JSON. Settings | JSON at the top switches
between the form and Anki's editor with its help page under it. The form only rewrites the editor's text, as Anki
writes it, so Save, Restore Defaults and the add-on's own checks are Anki's."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from aqt.qt import (
    QButtonGroup,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QStackedWidget,
    Qt,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from ..ui import cards, controls, fit, look
from ..ui.adopt import fit_field
from . import parts

# Whole numbers up to this take the stepper, larger ones (a deck's id, 1612345678901) a field: Qt's spin box holds 32
# bits
SPIN_MAX = 1_000_000_000


def _label(key: str) -> str:
    text = key.replace("_", " ").strip() if "_" in key else key
    return text[:1].upper() + text[1:]


def _simple(v: Any) -> bool:
    return isinstance(v, (bool, int, float, str)) or v is None


class ConfigForm:
    """Rows for the JSON in the editor; every change rewrites it."""

    def __init__(self, ed: Any, conf: dict[str, Any]) -> None:
        self.ed, self.conf, self.write = ed, conf, ed.updateText
        self.page = cards.Page()
        shown = {k: v for k, v in conf.items() if not k.startswith("_")}
        groups = {k: v for k, v in shown.items() if isinstance(v, dict) and v}
        in_json = [k for k, v in shown.items() if not _simple(v) and k not in groups]
        rows = self._section("", [], shown)
        for key, group in groups.items():
            rows += self._section(_label(key), [key], group)
            deeper = [k for k, v in group.items() if not _simple(v)]
            if deeper:
                in_json.append(f"{key} › " + ", ".join(deeper))
        if in_json:
            card = self.page.section("In JSON")
            card.nav("Edit " + ", ".join(in_json)[:60], lambda: ed._kc_show_json(True))
        elif not rows:
            self.page.note("This add-on has no settings in its config.")
        self.page.note("Changes are kept when you tap Save.")
        self.page.finish()

    def _section(self, title: str, above: list[str], values: dict[str, Any]) -> int:
        """A card of the simple values among these, which are under above in the config. How many there are."""
        simple = [(k, v) for k, v in values.items() if _simple(v)]
        if simple:
            card = self.page.section(title)
            for key, value in simple:
                self._row(card, [*above, key], value)
        return len(simple)

    def _row(self, card: Any, path: list[str], value: Any) -> None:
        text = _label(path[-1])
        if isinstance(value, bool):
            card.switch(text, value, lambda on: self.put(path, bool(on)))
        elif isinstance(value, int) and abs(value) <= SPIN_MAX:
            spin = QSpinBox()
            spin.setRange(-SPIN_MAX, SPIN_MAX)
            spin.setValue(value)
            qconnect(spin.valueChanged, lambda v: self.put(path, int(v)))
            fit_field(spin)
            width = min(fit.text_width(spin, str(value)) + 30, 140)
            spin.setMinimumWidth(width)
            # (fit.refit puts it back: Kioku gives a spin box its desktop width as the window shows, ten digits for
            # this range, past the edge of a 393-point screen)
            spin.setProperty(fit.FIT_WIDTH, width)
            card.value(text, controls.stepper_for(spin))
        else:
            field = QLineEdit("" if value is None else str(value))
            fit_field(field)
            qconnect(field.editingFinished, lambda: self._typed(path, value, field.text()))
            card.value(text, field)

    def _typed(self, path: list[str], was: Any, text: str) -> None:
        """A field's text, as the kind of value the config has there. What isn't one is left out."""
        try:
            if isinstance(was, (int, float)):
                self.put(path, type(was)(text.strip()))
            else:
                self.put(path, None if was is None and not text else text)
        except ValueError:
            pass

    def put(self, path: list[str], value: Any) -> None:
        if getattr(self.ed, "_kc_form", self) is not self:
            return  # (another form is there since: a field of the old one loses its focus as it goes)
        target = self.conf
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        self.write(self.conf)

    def finish_typing(self) -> None:
        """What is typed in a field that still has the focus, which it tells only once it loses that."""
        field = self.ed.focusWidget()
        if isinstance(field, QLineEdit) and self.page.scroll.isAncestorOf(field):
            field.editingFinished.emit()


class Segments:
    """iOS's segmented control: a pill with the chosen segment raised."""

    def __init__(self, names: list[str], chosen: Callable[[int], None]) -> None:
        self.frame = QFrame()
        self.frame.setObjectName("kcSegments")
        box = QHBoxLayout(self.frame)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        self.group = QButtonGroup(self.frame)
        for i, name in enumerate(names):
            button = QPushButton(name)
            button.setObjectName("kcSegment")
            button.setCheckable(True)
            button.setChecked(i == 0)
            self.group.addButton(button, i)
            box.addWidget(button, 1)
        qconnect(self.group.idClicked, chosen)

    def set(self, i: int) -> None:
        self.group.button(i).setChecked(True)


def _parsed(ed: Any) -> dict[str, Any] | None:
    try:
        value = json.loads(ed.form.editor.toPlainText())
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def adopt(ed: Any) -> bool:
    """The form in front of ed's editor. False: its config isn't one of settings."""
    from aqt.utils import showWarning

    conf = _parsed(ed)
    if conf is None:
        return False
    f, layout = ed.form, ed.layout()
    ed._kc_form = ConfigForm(ed, conf)
    f.splitter.setOrientation(Qt.Orientation.Vertical)
    f.editor.setLineWrapMode(f.editor.LineWrapMode.WidgetWidth)
    stack = QStackedWidget()
    stack.addWidget(ed._kc_form.page.scroll)
    index = max(0, layout.indexOf(f.splitter))
    layout.removeWidget(f.splitter)
    stack.addWidget(f.splitter)

    def show_json(json_too: bool) -> None:
        fresh = None if json_too else _parsed(ed)
        if fresh is None:
            stack.setCurrentIndex(1)
            segments.set(1)
            if not json_too:
                showWarning("The JSON isn't valid, so the form can't show it. Fix it here first.", parent=ed)
            return
        old = stack.widget(0)  # (a new form each time: the text may have changed)
        ed._kc_form = ConfigForm(ed, fresh)
        stack.insertWidget(0, ed._kc_form.page.scroll)
        stack.removeWidget(old)
        old.deleteLater()
        stack.setCurrentIndex(0)
        segments.set(0)

    segments = Segments(["Settings", "JSON"], lambda i: show_json(i == 1))
    ed._kc_show_json = show_json
    layout.insertWidget(index, _band(segments.frame))
    layout.insertWidget(index + 1, stack, 1)
    m = layout.contentsMargins()
    layout.setContentsMargins(0, m.top(), 0, m.bottom())
    _bottom(ed, lambda: show_json(False) if stack.currentIndex() == 0 else None)
    return True


def _band(segments: Any) -> Any:
    """The segments as wide as the form's column, in the middle of a wide screen."""
    top = QWidget()
    inside = QVBoxLayout(top)
    inside.setContentsMargins(look.INSET, 6, look.INSET, 4)
    inside.addWidget(segments)
    top.setMaximumWidth(fit.column() + 2 * look.INSET)
    band = QWidget()
    across = QHBoxLayout(band)
    across.setContentsMargins(0, 0, 0, 0)
    across.addWidget(top, 1)
    return band


def _bottom(ed: Any, show_form: Callable[[], None]) -> None:
    box, standard = ed.form.buttonBox, QDialogButtonBox.StandardButton
    box.setContentsMargins(look.INSET, 0, look.INSET, 0)  # (the dialog runs from edge to edge)
    parts.form_buttons(box)
    restore, save = box.button(standard.RestoreDefaults), box.button(standard.Ok)
    if restore is not None:
        # Anki puts the defaults in the JSON alone: the form shows them too, or its next switch would undo them
        qconnect(restore.clicked, lambda _=False: show_form())
    if save is not None:
        keys = save.shortcut()
        save.setText("Save")
        save.setShortcut(keys)  # (Qt drops a button's shortcut with its text)
        qconnect(save.pressed, lambda: ed._kc_form.finish_typing())  # (by its shortcut the field keeps the focus)


def fill_buttons(box: Any) -> None:
    """Save, Cancel and Restore Defaults are too wide for one row of a phone, so Kioku stacks them, and Qt sizes a
    stacked box to its widest button: across the page instead, as Custom Study's OK."""
    expanding = QSizePolicy.Policy.Expanding
    if box.orientation() == Qt.Orientation.Vertical and box.sizePolicy().horizontalPolicy() != expanding:
        box.setSizePolicy(expanding, QSizePolicy.Policy.Fixed)
