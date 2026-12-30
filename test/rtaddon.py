"""The Remaining Time add-on for the tests: its own settings in a window, and the script of its bar."""
from __future__ import annotations

import ast
import os
import re
from typing import Any


def settings_window(on_saved: Any = lambda changed: None, size: tuple[int, int] = (393, 760)) -> tuple[Any, Any]:
    """(the window, the panel in it), on screen. Closed, the window is deleted, as the dashboard is."""
    from aqt.qt import QDialog, Qt, QVBoxLayout
    from rt_rwkv.settings import SettingsPanel

    dialog = QDialog(None)
    dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    layout = QVBoxLayout(dialog)
    layout.setContentsMargins(0, 0, 0, 0)
    panel = SettingsPanel(on_saved, dialog)
    layout.addWidget(panel)
    dialog.resize(*size)
    dialog.show()
    return dialog, panel


def bar_js(addon: str) -> str:
    """What bar.py's script() puts into the card's page, for a test in which the add-on itself isn't loaded.
    addon: its folder."""
    def read(*name: str) -> str:
        with open(os.path.join(addon, *name), encoding="utf-8") as f:
            return f.read()

    names = re.search(r"^SCRIPTS = (\(.*?\))$", read("bar.py"), re.M | re.S)
    if names is None:  # a copy of the add-on in which it is one file
        return read("web", "bar.js")
    return "(() => {\n" + "\n".join(read("web", name) for name in ast.literal_eval(names[1])) + "})();\n"
