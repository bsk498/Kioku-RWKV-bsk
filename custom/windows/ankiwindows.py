"""Anki's own windows in the iOS look (`anki_windows`; Phone › General › Look › iOS Look for Anki's Windows).

Anki's windows are desktop dialogs: 13 px text, radio buttons, spin boxes with arrows, a row of small buttons at the
bottom, a filter box that opens the keyboard over its list. Each is made over once, after Kioku has fitted it to the
screen (the late pass of WindowManager._adopt). Every widget Anki's code refers to is kept and keeps its signals, so
the windows work as before: only where things sit and how they look changes. A window that fills the screen has no
Cancel, Close or Help at the bottom (Back cancels), and the button that does the work is one wide capsule.

WINDOWS says which function makes over each window and what it reads of it; a window where something of that is
missing (an update moved it) keeps Anki's look, and compat.py names it. Any other window of Anki's, or a plain QDialog
of an add-on, is a form (forms.py): a page of rows, or a card of rows; what isn't a form keeps Anki's look. Message
boxes and progress windows are alerts.py's, add-ons' own windows addonsui.py's."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from aqt.qt import QApplication, QDialog, QMainWindow, QProgressBar

from ..core import guard, patch
from ..core.start import run
from ..core.state import is_night
from ..ui import cards, sheets
from . import alertpanel, parts, roundcards, sheet
from .parts import DONE, PLAIN, ROUND_CARD

logger = logging.getLogger(__name__)

# window: the function that makes it over, in a module of this package loaded when such a window first opens
WINDOWS = {
    "CustomStudy": "customstudy.window",
    "TagLimit": "customstudy.tags",
    "StudyDeck": "choosers.window",
    "GetTextDialog": "prompts.card",
    "Models": "notetypes.note_types",
    "FieldDialog": "notetypes.fields",
    "Browser": "browsewindow.window",
    "AddCards": "addcards.add_cards",
    "EditCurrent": "addcards.edit_current",
    "NewDeckStats": "pagewindows.statistics",
    "BrowserPreviewer": "pagewindows.preview",
    "CardLayout": "pagewindows.card_types",
    "CardInfoDialog": "pagewindows.card_info",
}
# window: what that function reads of it
NEEDS: dict[str, tuple[str, ...]] = {
    "CustomStudy": (
        "form.radioNew",
        "form.radioRev",
        "form.radioForgot",
        "form.radioAhead",
        "form.radioPreview",
        "form.radioCram",
        "form.groupBox",
        "form.spin",
        "form.preSpin",
        "form.postSpin",
        "form.title",
        "form.cardType",
        "form.buttonBox",
    ),
    "TagLimit": ("form.activeCheck", "form.activeList", "form.label", "form.inactiveList", "form.buttonBox"),
    "StudyDeck": ("form.label", "form.filter", "form.list", "form.buttonBox"),
    "GetTextDialog": ("qlabel", "l"),
    "Models": ("form.modelsList", "form.buttonBox"),
    "FieldDialog": (
        "form.fieldList",
        "form.fieldAdd",
        "form.fieldDelete",
        "form.fieldRename",
        "form.fieldPosition",
        "form.buttonBox",
    ),
    "Browser": ("form.searchEdit", "form.tableView"),
    "AddCards": ("form.modelArea", "form.deckArea", "form.horizontalLayout", "form.verticalLayout_3", "form.buttonBox"),
    "NewDeckStats": (
        "form.web",
        "form.deckArea",
        "form.buttonBox",
        "form.verticalLayout",
        "form.horizontalLayout_3",
        "form.horizontalLayout_4",
    ),
    "BrowserPreviewer": ("bbox", "vbox", "_web", "_replay", "_prev", "_next"),
    "CardLayout": (
        "buttons",
        "mainArea",
        "tform.front_button",
        "tform.back_button",
        "pform.preview_front",
        "pform.preview_back",
        "topAreaForm.card_type_label",
        "tform.changes_affect_label",
        "topArea",
        "pform.horizontalLayout",
        "pform.cloze_number_combo",
        "tform.horizontalLayout",
        "topAreaForm.horizontalLayout",
        "topAreaForm.templatesBox",
        "add_field_button",
    ),
}
# windows another part of the kit makes over, or that keep their own look
OTHERS = {
    "Preferences",
    "AddonsDialog",
    "ConfigEditor",
    "ProfileManager",
    "QMessageBox",
    "QProgressDialog",
    "ProgressDialog",
    "QFileDialog",
    "QColorDialog",
    "QFontDialog",
    "QInputDialog",
    "QWizard",
    "AnkiQt",
}


def is_anki(w: Any) -> bool:
    """Anki's windows, and plain QDialogs: Anki builds some from a form, add-ons too, and roundcards.py's stands in for
    Qt's in some of Anki's modules."""
    cls = type(w)
    if cls.__name__ in OTHERS:
        return False
    return (
        cls.__name__ == "QDialog"
        or (cls.__module__ or "").startswith(("aqt.", "anki."))
        or getattr(cls, "_kc_anki_dialog", False)
    )


def _has(obj: Any, path: str) -> bool:
    for part in path.split("."):
        obj = getattr(obj, part, None)
        if obj is None:
            return False
    return True


# --- making a window over ---------------------------------------------------------------------------


def make_over(w: Any, card: bool) -> None:
    """After Kioku fitted w (card: shown as a card in the middle)."""
    if w.property(DONE):
        return
    w.setProperty(DONE, True)
    name = type(w).__name__
    missing = [path for path in NEEDS.get(name, ()) if not _has(w, path)]
    if missing:
        logger.warning("%s: Anki's look (not found: %s)", name, ", ".join(missing))
    if missing or not (_known(w, name) if name in WINDOWS else _form(w, card)):
        w.setProperty(PLAIN, True)
        return
    cards.restyle(w)
    logger.info("%s (%s): iOS look", name, w.windowTitle())


def _known(w: Any, name: str) -> bool:
    if name == "StudyDeck":
        w.form.list.setUniformItemSizes(True)
    style(w)
    module, _, function = WINDOWS[name].partition(".")
    getattr(importlib.import_module(f"{__package__}.{module}"), function)(w)
    return True


def _form(w: Any, card: bool) -> bool:
    from . import forms

    made = forms.card(w) if card else forms.page(w)
    if made:
        style(w)
        alertpanel.even_buttons(w)
    elif not card:
        forms.under_page_window(w)
    return made


def style(w: Any) -> None:
    """The window's style sheet, in the theme in use."""
    from . import browsewindow, pagewindows

    name, night = type(w).__name__, is_night()
    if name == "Browser":
        browsewindow.style(w)
        return
    w.setStyleSheet(
        sheet.page(night)
        + sheet.extra(night)
        + sheets.title_bar(night)  # (after the page's: its rules for buttons made the title bar's capsules plain text)
        + (roundcards.sheet(night) if w.property(ROUND_CARD) is True else "")
        + pagewindows.sheet(name, night)
    )


def restyle_all() -> None:
    """The theme changed. A window left in Anki's look stays so, its card's own colours apart."""
    from . import browsewindow

    for w in QApplication.topLevelWidgets():
        if not w.isVisible():
            continue
        if w.property(DONE) and not w.property(PLAIN):
            style(w)
            alertpanel.even_buttons(w)
            cards.restyle(w)
            parts.redraw_symbols(w)
            if type(w).__name__ == "Browser":
                browsewindow.restyle(w)
        elif w.property(ROUND_CARD):
            roundcards.restyle(w)


# --- when Kioku has fitted it -----------------------------------------------------------------------


def _watch_windows() -> None:
    import kioku.windows as windows

    @patch.around(windows.WindowManager, "_adopt")
    def adopt(plain: Any, self: Any, w: Any, early: bool = False) -> None:
        plain(self, w, early)
        if not isinstance(w, (QDialog, QMainWindow)) or not is_anki(w):
            return
        try:
            if early:
                if type(w).__name__ == "StudyDeck" and parts.active():  # (filled next: one row is measured, not each)
                    w.form.list.setUniformItemSizes(True)
                _fade(w)
            elif parts.active() and _wanted(w):
                card = self._border(w) is not None if hasattr(self, "_border") else False
                make_over(w, card)
                if card:  # (its new size, in the middle again)
                    avail = windows._available()
                    windows._center(w, windows._card_size(w, avail), avail)
                    roundcards.watch(w)
        except Exception:
            logger.exception("Anki's window %s", type(w).__name__)


def _wanted(w: Any) -> bool:
    """On the screen, not made over yet, and neither an alert nor a progress window."""
    return (
        w.isVisible()
        and not w.property(DONE)
        and not w.property(alertpanel.ALERT)
        and w.findChild(QProgressBar) is None
    )


def _fade(w: Any) -> None:
    """A window that fills the screen fades in, and out as it closes (`page_moves`). Cards and alerts have their own."""
    import kioku.windows as windows

    from ..bars import covers

    if (
        w.property(alertpanel.ALERT)
        or w.property(ROUND_CARD) is True
        or windows._is_small_dialog(w, windows._available())
        or w.findChild(QProgressBar) is not None
    ):
        return
    covers.fade_window(w)
    if not hasattr(w, "_kc_closing"):
        w._kc_closing = covers.Closing(w)


def _keep_rows() -> None:
    """Kioku stacks a grid too wide for the phone into one column, a label over its field. Where each widget was stays
    known, or adopt.py would make a row of each ("Limit to", "1", "cards selected by", "Oldest seen first")."""
    import kioku.windows as windows

    @patch.around(windows, "_stack_grid")
    @guard.safe()
    def stack(plain: Any, grid: Any) -> None:
        places = {}
        for i in range(grid.count()):
            item = grid.itemAt(i)
            held = item.widget()
            if held is None:  # (not `or`: a choice without items is false in Python)
                held = item.layout()
            if held is not None:
                places[id(held)] = grid.getItemPosition(i)[:2]
        grid._kc_pos = places  # (adoptplan.py reads it)
        plain(grid)


def install() -> None:
    from aqt import gui_hooks

    from . import browsewindow, choosers

    _watch_windows()
    gui_hooks.theme_did_change.append(restyle_all)
    # each of these goes without: the rest of the look doesn't need it
    for step in (
        _keep_rows,
        choosers.install,
        roundcards.install,
        browsewindow.install,
    ):
        run(f"ankiwindows ({step.__module__.rpartition('.')[2]})", step)
