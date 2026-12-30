"""RWKV and Remaining Time in Preferences: two rows in its main list, in a group under Anki's pages.

RWKV opens its page (rwkvlive.py). Remaining Time, while the add-on is installed, opens the kit's own pages for its
settings (rtpages.py); the add-on's Settings… (Tools › Remaining Time, its dashboard's gear) comes to them too. Where
they can't be shown the add-on opens its own window for them. Remaining Time… in a menu opens the dashboard."""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on

logger = logging.getLogger(__name__)

RT_NAME = "rt_rwkv"
TITLE = "Remaining Time"
STATUS = "RWKV"


def _is_it(module: Any) -> bool:
    try:
        return callable(getattr(module, "settings_pages", None)) and getattr(module, "addon", None) is not None
    except Exception:
        return False


def remaining_time() -> Any:
    """The Remaining Time add-on's module, if it is installed and running. (Its folder can have another name: any add-on
    with its settings' interface is it.)"""
    if _is_it(sys.modules.get(RT_NAME)):
        return sys.modules[RT_NAME]
    for name, module in list(sys.modules.items()):
        if "." not in name and _is_it(module) and hasattr(module, "settings_opener"):
            return module
    return None


# --- the rows ---------------------------------------------------------------------------------------


def _status_window() -> Any:
    import aqt

    return getattr(getattr(aqt, "mw", None), "rwkv_dashboard", None)


def add_rows(nav: Any, root: Any) -> None:
    """Under Anki's pages in Preferences' list (nav: PrefsNav)."""
    try:
        from ..system import builtin

        rt, status = remaining_time(), _status_window()
        if rt is None and status is None and not builtin.here():
            return
        card = root.section()
        if status is not None:
            card.nav(STATUS, lambda: _open_status(nav), icon="rwkv")
        if rt is not None:
            nav.remaining_time = RemainingTimePages(nav, rt)
            card.nav(TITLE, nav.remaining_time.open, icon="remaining")
        elif builtin.here():
            card.nav(TITLE, lambda: nav.phone.go(TITLE, builtin.page), detail="Off", icon="remaining")
    except Exception:
        logger.exception("RWKV rows")


def _open_status(nav: Any) -> None:
    """RWKV's page, or the fork's window where Settings is Kioku's own."""
    phone = getattr(nav, "phone", None)
    try:
        if phone is not None:
            phone.go(STATUS)
        else:
            _status_window().open()
    except Exception:
        logger.exception("RWKV's page")


class RemainingTimePages:
    """The add-on's settings among the pages of one Preferences window; made when they are first opened."""

    def __init__(self, nav: Any, rt: Any) -> None:
        self.nav, self.rt = nav, rt
        self.pages: Any = None

    def _widget(self) -> Any:
        from . import rtpages

        if self.pages is None:
            self.pages = rtpages.Pages(self.nav, self.rt)
            finished = getattr(self.nav.prefs, "finished", None)
            if finished is not None:
                finished.connect(lambda *_a: self.pages.commit())
        return self.pages.fresh()

    def open(self, at_once: bool = False) -> None:
        """at_once: Preferences is opening on this page (the add-on's Settings…). It is there as the window comes, as
        iOS opens a page of Settings from elsewhere, with Back to Preferences' list."""
        try:
            widget = self._widget()
            if not at_once:
                self.nav.open(widget, TITLE)
                return
            tabs = self.nav.tabs
            index = tabs.addTab(widget, TITLE)
            self.nav.stack[:] = [tabs.widget(0)]
            tabs.setCurrentIndex(index)
        except Exception:
            logger.exception("Remaining Time: settings")


# --- from elsewhere ---------------------------------------------------------------------------------


def can_open() -> bool:
    """These pages are in Preferences as a list, which can be off."""
    return on("ankimobile") and remaining_time() is not None


def open_dashboard() -> None:
    """⋯ and ☰ › Remaining Time…: its dashboard, whose gear opens the settings."""
    try:
        remaining_time().addon.dashboard.show("session")
    except Exception:
        logger.exception("Remaining Time: dashboard")
        open_remaining_time()


def open_remaining_time() -> bool:
    """The add-on's Settings…: Preferences, on Remaining Time's page. False: the add-on's own Settings opens instead."""
    import aqt

    if not can_open():
        return False
    prefs = None
    try:
        slot = getattr(aqt.dialogs, "_dialogs", {}).get("Preferences") or [None, None]
        was_open = slot[1] is not None
        prefs = aqt.dialogs.open("Preferences", aqt.mw)
        nav = getattr(prefs, "kioku_nav", None)
        pages = getattr(nav, "remaining_time", None)
        if pages is None:  # (the list or its rows could not be built)
            if not was_open:
                prefs.close()  # (not two windows)
            return False
        nav.stack.clear()
        nav.tabs.setCurrentIndex(0)
        pages.open(at_once=True)
        return True
    except Exception:
        logger.exception("Remaining Time: open")
        return prefs is not None  # (Preferences stays if it opened, and not the add-on's Settings as well)


def _hand_over(*_args: Any) -> None:
    """Once add-ons are loaded: the add-on's Settings… comes here."""
    rt = remaining_time()
    if rt is not None and hasattr(rt, "settings_opener"):
        rt.settings_opener = open_remaining_time


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_hand_over)
    gui_hooks.profile_did_open.append(_hand_over)
