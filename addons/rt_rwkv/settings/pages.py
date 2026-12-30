"""The six pages. Each keeps some of the settings: one in a row, or in a pair of rows, that has value() and
set_value()."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from aqt.qt import pyqtSignal

from .. import config
from .controls import Icon
from .fields import FieldsEditor
from .navigation import Entry
from .page import Page
from .palette import Palette
from .pickers import ChoiceRow, ColorRow, KeyRow
from .rows import Section, SegmentedRow, StepperRow, SwitchRow

REGIONS = [
    ("top-left", "Top Left"),
    ("top-center", "Top Centre"),
    ("top-right", "Top Right"),
    None,
    ("left-column", "Left Side, Stacked"),
    ("center-column", "Middle, Stacked"),
    ("right-column", "Right Side, Stacked"),
    None,
    ("bottom-left", "Bottom Left"),
    ("bottom-center", "Bottom Centre"),
    ("bottom-right", "Bottom Right"),
    None,
    ("free-column", "Where I Drop It"),
]
HOME_POSITIONS = [
    ("below", "Under the Deck List"),
    None,
    ("top-right", "Top-Right Corner"),
    ("bottom-left", "Bottom-Left Corner"),
    ("bottom-right", "Bottom-Right Corner"),
]
HOME_BUTTONS = {
    "dashboard": "Dashboard",
    "newsession": "Reset Session",
    "days": "Daily Charts",
    "accuracy": "Model Accuracy",
    "settings": "Settings",
}
ANSWER_COLOURS = [  # setting, name, the colour without one
    ("prog_pass_color", "Passed Review", "#22a55b"),
    ("prog_again_color", "Again", "#e5484d"),
    ("prog_learn_color", "Learning Step", "#f59e0b"),
    ("prog_new_color", "New Card", "#3b82f6"),
]


class SettingsPage(Page):
    entry: Entry

    # What the person changed is on the page. The settings to be changed with it, which have no row, come along.
    changed = pyqtSignal(object)

    def __init__(self, pal: Palette, conf: dict, wide: bool):
        super().__init__(pal, self.entry.name)
        self.rows: dict[str, Any] = {}  # setting -> what keeps it
        self._filling = False
        self.build()
        self.fill(conf)
        self.finish(wide)

    def build(self) -> None:
        raise NotImplementedError

    def sync(self) -> None:
        """Shows only the rows that apply, and greys out what a switch has turned off."""

    def along(self, setting: str) -> dict:
        """The settings that change with this one."""
        return {}

    def keep(self, setting: str, row: Any) -> Any:
        """The row keeps the setting."""
        self.rows[setting] = row
        row.changed.connect(lambda: self._row_changed(setting))
        return row

    def _row_changed(self, setting: str) -> None:
        if self._filling:
            return
        self.sync()
        self.changed.emit(self.along(setting))

    def fill(self, conf: dict) -> None:
        self._filling = True
        try:
            for setting, row in self.rows.items():
                row.set_value(conf[setting])
        finally:
            self._filling = False
        self.sync()

    def values(self) -> dict:
        return {setting: row.value() for setting, row in self.rows.items()}


class TimerPage(SettingsPage):
    entry = Entry("Timer", "clock", "#0088ff")

    def build(self) -> None:
        pal = self.pal
        self.section().add(self.keep("bar_enabled", SwitchRow(pal, "Show Timer While Reviewing")))
        self.place = self.section("Layout")
        self.place.add(self.keep("bar_region", ChoiceRow(pal, "Position", REGIONS)))
        self.stack_rows = [
            self.place.add(self.keep("column_vertical", StepperRow(pal, "Height in Portrait", 5, 95, 1, "%"))),
            self.place.add(
                self.keep("column_vertical_landscape", StepperRow(pal, "Height in Landscape", 5, 95, 1, "%"))
            ),
            self.place.add(self.keep("column_background", SwitchRow(pal, "Panel Behind the Timer"))),
        ]
        self.text = self.section(
            "Text",
            "Labels are the small names such as LEFT and ETA. With 24-Hour Time the "
            "finish time reads 22:15 instead of 10:15 PM.",
        )
        self.text.add(self.keep("bar_font_size", StepperRow(pal, "Text Size", 9, 28, 1, " px")))
        self.text.add(self.keep("bar_opacity", StepperRow(pal, "Opacity", 20, 100, 5, "%")))
        self.text.add(self.keep("label_color", ColorRow(pal, "Label Colour", pal.sub)))
        self.text.add(self.keep("value_color", ColorRow(pal, "Number Colour", pal.fg)))
        self.text.add(self.keep("clock_24h", SwitchRow(pal, "24-Hour Time")))

    def along(self, setting: str) -> dict:
        """A position picked here holds with the phone on its side too: landscape follows it again, until the bar is
        next dropped somewhere with the phone sideways."""
        return {"bar_region_landscape": ""} if setting == "bar_region" else {}

    def sync(self) -> None:
        shown = self.rows["bar_enabled"].value()
        stacked = "column" in self.rows["bar_region"].value()
        self.place.setEnabled(shown)
        self.text.setEnabled(shown)
        for row in self.stack_rows:
            row.setVisible(stacked)
        self.place.set_note(
            "Stacked puts one field on each line. Height is where the middle of the "
            "stack sits, from the top. Portrait applies while the card area is taller "
            "than it is wide, Landscape while it is wider."
            if stacked
            else ""
        )
        self.place.group.update()


class FieldsPage(SettingsPage):
    entry = Entry("Fields", "list", "#34c759")

    def build(self) -> None:
        editor = self.keep("bar_fields", FieldsEditor(self.pal))
        self.column.addWidget(editor)
        self.first = editor.on


class ProgressPage(SettingsPage):
    entry = Entry("Progress Bar", "progress", "#ff8d28")

    def build(self) -> None:
        pal = self.pal
        bar = self.section(
            note="A thin bar on the timer. It fills with the time you've spent on today's deck "
            "against the estimate for what's left, so it's full when the deck is done."
        )
        bar.add(self.keep("bar_progress", SwitchRow(pal, "Show Progress Bar")))
        self.colours = self.section("Colours")
        styles = [("solid", "One Colour"), ("answers", "By Answer")]
        self.colours.add(self.keep("prog_style", SegmentedRow(pal, "Colour the Bar", styles)))
        self.one = self.colours.add(self.keep("prog_solid_color", ColorRow(pal, "Bar", "#3b82f6")))
        self.each = [
            self.colours.add(self.keep(setting, ColorRow(pal, name, colour)))
            for setting, name, colour in ANSWER_COLOURS
        ]
        self.colours.add(self.keep("prog_track_color", ColorRow(pal, "Unfilled Part", "#d4d4d8")))

    def sync(self) -> None:
        one = self.rows["prog_style"].value() == "solid"
        self.colours.setVisible(self.rows["bar_progress"].value())
        self.one.setVisible(one)
        for row in self.each:
            row.setVisible(not one)
        self.colours.set_note("" if one else "One segment for each answer, coloured by how it went.")
        self.colours.group.update()


class ButtonRows:
    """Which buttons the deck list has: a switch for each."""

    def __init__(self, pal: Palette, section: Section, changed: Callable[[], None]):
        self.switches = {
            key: section.add(SwitchRow(pal, HOME_BUTTONS[key], icon=Icon(key, pal.sub, 18)))
            for key in config.HOME_BUTTONS
        }
        for row in self.switches.values():
            row.changed.connect(changed)

    def value(self) -> list[str]:
        return [key for key, row in self.switches.items() if row.value()]

    def set_value(self, keys: list[str]) -> None:
        for key, row in self.switches.items():
            row.set_value(key in keys)


class HomePage(SettingsPage):
    entry = Entry("Home Screen", "home", "#6155f5")

    def build(self) -> None:
        pal = self.pal
        self.section().add(self.keep("home_buttons", SwitchRow(pal, "Show Buttons on the Home Screen")))
        self.buttons = self.section("Buttons")
        self.rows["home_button_items"] = ButtonRows(pal, self.buttons, lambda: self._row_changed("home_button_items"))
        self.looks = self.section("Appearance")
        styles = [("icons", "Icons"), ("labels", "Icons and Names")]
        self.looks.add(self.keep("home_button_style", SegmentedRow(pal, "Show As", styles)))
        self.looks.add(self.keep("home_button_position", ChoiceRow(pal, "Position", HOME_POSITIONS)))
        overview = self.section(
            "Deck Overview", "Adds a line such as “About 42m to finish today's cards” to a deck's overview screen."
        )
        overview.add(self.keep("overview_estimate", SwitchRow(pal, "Show Time to Finish")))

    def sync(self) -> None:
        shown = self.rows["home_buttons"].value()
        self.buttons.setEnabled(shown)
        self.looks.setEnabled(shown)


class MinutesRows:
    """A number of minutes, or 0 for off: a switch, and the number under it while it is on."""

    def __init__(self, switch: SwitchRow, minutes: StepperRow, start: int):
        """start: what the switch turns on while the saved number is 0."""
        self.switch, self.minutes, self.start = switch, minutes, start

    def value(self) -> int:
        return self.minutes.value() if self.switch.value() else 0

    def set_value(self, minutes: int) -> None:
        self.switch.set_value(minutes > 0)
        self.minutes.set_value(minutes if minutes > 0 else self.start)

    def sync(self) -> None:
        self.minutes.setVisible(self.switch.value())
        self.minutes.parentWidget().update()


class SessionsPage(SettingsPage):
    entry = Entry("Sessions and Reminders", "bell", "#ff383c")

    def build(self) -> None:
        self.timed: list[MinutesRows] = []
        sessions = self.section(
            "Sessions",
            "A session keeps going, even after Anki restarts, until you stop answering "
            "for this long. With this off it lasts until you start a new one.",
        )
        self._minutes(sessions, "idle_new_session_minutes", "New Session After a Break", "Break Length", 1440, 60)
        goal = self.section(
            "Daily Goal", "Add the Daily Goal field on the Fields page to see your progress on the timer."
        )
        self._minutes(goal, "daily_goal_minutes", "Daily Study Goal", "Goal", 1440, 60)
        reminders = self.section(
            "Reminders",
            "The break reminder appears once you've studied this long without a "
            "5-minute pause. The slow-down warning appears when your last 10 answers "
            "took 50% longer than expected.",
        )
        self._minutes(reminders, "break_reminder_minutes", "Break Reminder", "After Studying For", 600, 45)
        reminders.add(self.keep("slow_pace_warning", SwitchRow(self.pal, "Slow-Down Warning")))
        data = self.section(
            "Data",
            "Each answer's prediction and each session, for the dashboard and for Predicted to learn from. "
            "Off, nothing new is kept and the rest stays. Anki's own history isn't affected.",
        )
        data.add(self.keep("save_data", SwitchRow(self.pal, "Save Data")))

    def _minutes(self, section: Section, setting: str, switch: str, minutes: str, most: int, start: int) -> None:
        rows = MinutesRows(
            section.add(SwitchRow(self.pal, switch)),
            section.add(StepperRow(self.pal, minutes, 1, most, 5, " min")),
            config.DEFAULTS[setting] or start,
        )
        for row in (rows.switch, rows.minutes):
            row.changed.connect(lambda: self._row_changed(setting))
        self.rows[setting] = rows
        self.timed.append(rows)

    def sync(self) -> None:
        for rows in self.timed:
            rows.sync()


class ShortcutsPage(SettingsPage):
    entry = Entry("Shortcuts", "keyboard", "#8e8e93")

    def build(self) -> None:
        reviewing = self.section(
            "While Reviewing",
            "Click a box and press the keys. These two take effect the next time you start reviewing.",
        )
        self.anywhere = self.section("Anywhere in Anki")
        for section, setting, name in (
            (reviewing, "reset_shortcut", "Reset the Session"),
            (reviewing, "toggle_shortcut", "Hide or Show the Timer"),
            (self.anywhere, "dashboard_shortcut", "Open the Dashboard"),
        ):
            section.add(self.keep(setting, KeyRow(self.pal, name)))

    def sync(self) -> None:
        clash = ""
        used: dict[str, str] = {}
        for row in self.rows.values():
            keys, name = row.value(), row.title.text()
            if keys in used:
                clash = f"“{used[keys]}” and “{name}” use the same keys."
            elif keys:
                used[keys] = name
        self.anywhere.set_note(clash, warn=True)


PAGES: list[type[SettingsPage]] = [TimerPage, FieldsPage, ProgressPage, HomePage, SessionsPage, ShortcutsPage]
