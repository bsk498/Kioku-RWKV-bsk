"""Add-ons in the iOS look (`addon_look`; Phone › General › iOS Look for Add-ons).

Anki's Add-ons dialog is a list with a switch on each row (addonslist.py), an add-on's Config a form (addonconfig.py).
Add-ons' own settings windows get the look too: switches for check boxes, the grouped background, cards for group boxes,
capsules at the bottom; pages made only of group boxes, labels and fields become grouped lists, as Preferences' do. A
window whose layout the kit doesn't recognise keeps it, in the look's colours and controls."""

from __future__ import annotations

import logging
from typing import Any

from aqt.qt import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QScrollArea,
    QSpinBox,
    QTabWidget,
)

from ..config import on
from ..core import patch
from ..core.start import run
from ..core.state import is_night
from ..ui import adopt, cards, fit
from . import parts, sheet

logger = logging.getLogger(__name__)

STYLED = "kcAddonLook"


def _active() -> bool:
    return on("addon_look")


def _look(w: Any) -> None:
    w.setProperty(STYLED, True)
    w.setStyleSheet(sheet.page(is_night()))
    cards.restyle(w)


# --- Anki's Add-ons and Config ----------------------------------------------------------------------


def _addons_opened(dlg: Any) -> None:
    """addons_dialog_will_show: Anki's dialog has its rows."""
    if not _active():
        return
    from . import addonslist

    try:
        dlg._kc_addons = addonslist.AddonsList(dlg)
        _look(dlg)
    except Exception:
        logger.exception("the Add-ons dialog")


def _config_opened(ed: Any) -> None:
    from . import addonconfig

    try:
        if addonconfig.adopt(ed):
            _look(ed)
    except Exception:
        logger.exception("an add-on's Config")


# --- add-ons' own windows ---------------------------------------------------------------------------


def _is_addon_window(w: Any) -> bool:
    module = type(w).__module__ or ""
    return not module.startswith(("aqt", "anki", "kioku", "PyQt", "sip", "builtins", "__main__"))


def _has_settings(w: Any) -> bool:
    """Check boxes, numbers, choices or groups: a dashboard of charts or a web page keeps its own look."""
    return any(w.findChild(kind) is not None for kind in (QCheckBox, QSpinBox, QComboBox, QGroupBox))


def make_over(w: Any) -> None:
    """An add-on's own window, after Kioku has fitted it to the screen."""
    if w.property(STYLED):
        return
    w.setProperty(STYLED, True)
    w.setStyleSheet(sheet.page(is_night()))
    pages = [tabs.widget(i) for tabs in w.findChildren(QTabWidget) for i in range(tabs.count())]
    pages += [s for s in w.findChildren(QScrollArea) if s.widget() is not None and s.widget() not in pages]
    lists = 0
    for page in pages:
        try:
            lists += bool(adopt.adopt_page(page))
        except Exception:
            logger.exception("a page of an add-on's window")
    for box in w.findChildren(QDialogButtonBox):
        parts.form_buttons(box)
    cards.restyle(w)
    logger.info("add-on window %s: iOS look, %d of %d pages as lists", type(w).__name__, lists, len(pages))


def _watch_windows() -> None:
    import kioku.windows as windows

    @patch.around(windows.WindowManager, "_adopt")
    def adopt(plain: Any, self: Any, w: Any, early: bool = False) -> None:
        plain(self, w, early)
        if early or not isinstance(w, QDialog) or not _active():
            return
        try:
            if getattr(w, "_kc_form", None) is not None:
                from . import addonconfig

                fit.refit(w)
                addonconfig.fill_buttons(w.form.buttonBox)
            elif _is_addon_window(w) and w.isVisible() and _has_settings(w):
                make_over(w)
        except Exception:
            logger.exception("an add-on's window")


def _restyle() -> None:
    """The theme changed."""
    for w in QApplication.topLevelWidgets():
        if w.property(STYLED):
            w.setStyleSheet(sheet.page(is_night()))
            cards.restyle(w)


def install() -> None:
    import aqt.addons
    from aqt import gui_hooks

    @patch.around(aqt.addons.ConfigEditor, "__init__")
    def config_editor(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        plain(self, *args, **kwargs)
        if _active():
            _config_opened(self)

    if hasattr(aqt.addons.AddonsDialog, "_explain_classic_list"):
        # (fork build 128 has a table and makes the old list when it is asked for. Kioku asks first, at every opening,
        # and then a message says that "an add-on" did)
        @patch.around(aqt.addons.AddonsDialog, "_explain_classic_list")
        def explain(plain: Any, self: Any) -> None:
            if getattr(self, "_kc_addons", None) is None:
                plain(self)

    gui_hooks.addons_dialog_will_show.append(_addons_opened)
    gui_hooks.theme_did_change.append(_restyle)
    run("addonsui (add-ons' own windows)", _watch_windows)
