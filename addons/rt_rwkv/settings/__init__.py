"""The settings, in the dashboard's Settings tab.

Laid out like a phone's settings: a list of pages (beside the page in a wide window, a list that opens each page
in a narrow one), and on every page rounded groups of rows with a switch, a stepper or a choice at the right and a
short note underneath. A change is saved as soon as it is made; Undo Changes goes back to how things were when the
tab was opened.

They are Qt widgets, not a web page: typing into a web view's text fields makes Qt WebEngine post macOS
accessibility updates, and with an app that watches the focused text field Qt can crash handling one of them.

panel.py is the whole, pages.py the pages, rows.py and pickers.py their rows, controls.py and stepper.py what is
at the right of them, fields.py the list of the timer's fields. sizes.py, palette.py, glyphs.py and theme.py are the
look.
"""

from __future__ import annotations

from .panel import SettingsPanel

__all__ = ["SettingsPanel"]
