"""Settings: opening it, and installing what makes it.

    prefswindow   Anki's Preferences window: its look, the kit's pages in it, kept or deleted once closed (prefskeep)
    prefsnav      its pages as a list, Back, the title bar (prefsbar); tabpages: the window's tabs, which the pages are
    onelist       Anki's pages and the kit's in one list, by subject; tidyprefs: what Anki's leave out
    phone, pages  the kit's own pages; controls binds their rows to settings, apply shows a changed one at once
    webprefs      the web page that draws the list and its pages. webhost: the view and what goes to and fro; webreader:
                  a page as rows (rows: the kit's, forms: Anki's, pictures: what draws itself); webpage: what it is made
                  of; unseen: what isn't done for the widgets under it
    settingsearch the field over the list; searchwidgets, warm: where widgets draw Settings
    lookpreview   the pictures of the settings (barpicture, painting), and palettes to choose a color from
    styles        a look for each bar style
    migrate       settings stored by older versions

☰ › Settings opens the list, other places a page of it. Every change is saved and shown at once, none waits for Close.
"""

from __future__ import annotations

import logging
from typing import Any

import aqt

from . import migrate, prefswindow

logger = logging.getLogger(__name__)


def open_preferences() -> None:
    """Settings, on its list."""
    prefs = aqt.dialogs.open("Preferences", aqt.mw)
    nav = getattr(prefs, "kioku_nav", None)
    if nav is not None:
        _to_list(nav)


def open_page(title: str) -> None:
    """One of the kit's pages, by its name."""
    from .phone import SECTIONS

    phone = getattr(open_settings(), "kioku_phone", None)
    if phone is not None and phone.nav is not None and title in SECTIONS:
        phone.go(title)


def open_settings() -> Any:
    """Preferences where the kit's pages are: on Phone, or on the list if that has them. What is opened next goes back
    to it."""
    from . import onelist

    prefs = aqt.dialogs.open("Preferences", aqt.mw)
    phone = getattr(prefs, "kioku_phone", None)
    if phone is None:
        return prefs
    nav = getattr(prefs, "kioku_nav", None)
    if nav is None:
        prefs.form.tabWidget.setCurrentWidget(phone.scroll)
        return prefs
    _to_list(nav)
    if not onelist.wanted():
        nav.open(phone.scroll)
    return prefs


def _to_list(nav: Any) -> None:
    nav.stack.clear()
    nav.tabs.setCurrentIndex(0)


def _keep_ready() -> None:
    from . import prefskeep

    try:
        prefskeep.install()
    except Exception:
        logger.exception("Preferences kept ready")


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(migrate.run)
    gui_hooks.main_window_did_init.append(_keep_ready)
    gui_hooks.theme_did_change.append(prefswindow.restyle_open)
    prefswindow.install()
