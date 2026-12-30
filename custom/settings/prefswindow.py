"""Anki's Preferences window with the kit's pages in it: how it is made, looks, and goes again.

With `ankimobile` on it is a list of pages (prefsnav.py) in iOS's look, down to the screen's bottom edge. With it off it
keeps Kioku's tabs, and one more, Phone, has the kit's settings.

`install` goes around Preferences' own `__init__`, around the form's `setupUi` (the style sheet is there before the
widgets it is for) and around Kioku's layout of a window. Everything the pages need is loaded at the first opening.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on
from ..core import later, patch
from ..core.state import is_night
from . import tabpages, unseen

logger = logging.getLogger(__name__)

# Anki's app style sheet gives the tab pane a border (a line across the top once the tab bar is hidden), an offset of
# -15 px and padding. The window's own sheet wins over it; one on the tab widget had Qt style every page a second time.
PANE_RULE = "\nQTabWidget#tabWidget::pane { border: none; top: 0px; padding: 0px; margin: 0px; }\n"

# Preferences is deleted this long after it closed: by then its own short timers (the search's highlight 0.9 s, the
# title bar looked for up to 1.8 s) and what it started as it closed (its save, Remaining Time's) are done with it
FREE_MS = 3000


# --- its look -------------------------------------------------------------------------------------------------


def prefs_sheet(night: bool) -> str:
    from ..ui import sheets

    return sheets.page(night) + PANE_RULE


def dress(prefs: Any, seen: bool = False) -> None:
    """Preferences in the iOS look. seen: some of its widgets are about to be. Until then, while the web page draws
    Settings, it has only the background: its style sheet took 26 ms (offscreen), at each change of theme or tone
    twice that, for some 190 widgets nobody sees."""
    from aqt.qt import QColor, QPalette

    from ..ui import look

    night = is_night()
    if unseen.unseen(prefs) and not seen and not prefs.styleSheet():
        pal = prefs.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(look.palette(night)["bg"]))
        prefs.setPalette(pal)
        return
    sheet = prefs_sheet(night)
    if prefs.styleSheet() != sheet:  # (a change of the bars' color keeps Anki's theme: nothing to style anew)
        prefs.setStyleSheet(sheet)


def restyle_open() -> None:
    """The theme or its colors changed while Preferences is open."""
    from aqt.qt import QApplication

    from . import webprefs

    webprefs.retheme()
    for w in QApplication.topLevelWidgets():
        nav = getattr(w, "kioku_nav", None)
        if nav is None or not w.isVisible():  # (a closed one isn't styled again in the seconds before it goes)
            continue
        from ..ui import cards

        row = nav.prefs.form.theme
        blocked = row.blockSignals(True)
        row.setCurrentIndex(int(nav.prefs.mw.pm.theme().value))
        row.blockSignals(blocked)
        if getattr(nav, "phone", None) is not None:
            nav.phone.refresh({"tone_level", "bar_tint", "page_tint", "accent"})
        dress(w)
        nav.bar.paint()
        by_page = nav.web is not None and nav.web.shown and nav.bar.widget is not None
        cards.restyle(nav.bar.widget if by_page else w)


# --- as it is made --------------------------------------------------------------------------------------------


def _patch_form() -> None:
    """Its style sheet goes on before Anki builds the pages, so that each widget is styled once. Set after Anki's
    __init__, Qt styled all of it twice (by Anki's sheet as it showed, then by this): a third of the opening."""
    import aqt.forms.preferences as form

    @patch.around(form.Ui_Preferences, "setupUi")
    def setup(plain: Any, self: Any, prefs: Any) -> Any:
        from . import webprefs

        if not on("ankimobile"):
            return plain(self, prefs)
        if webprefs.ready():
            unseen.begin(prefs)
        try:
            dress(prefs)
        except Exception:
            logger.exception("Preferences' style sheet")
        result = plain(self, prefs)
        tabs = getattr(self, "tabWidget", None)
        if tabs is not None:
            tabpages.wrap_later(tabs)
            if unseen.unseen(prefs):  # (Anki shows the window next)
                tabs.setVisible(False)
        return result


def _patch_window() -> None:
    from aqt.preferences import Preferences

    @patch.around(Preferences, "__init__")
    def made(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        from . import prefskeep

        plain(self, *args, **kwargs)
        for step in (prefskeep.prepare, _free_when_closed, _fill):
            try:
                step(self)
            except Exception:
                logger.exception("Preferences: %s", step.__name__)


def _fill(prefs: Any) -> None:
    """The kit's pages, and with them the list of them all."""
    from .phone import PhoneTab

    tabs = prefs.form.tabWidget
    if not on("ankimobile"):
        prefs.kioku_phone = PhoneTab(prefs, None)
        tabs.addTab(prefs.kioku_phone.scroll, tabpages.PHONE)
        return
    try:
        _as_list(prefs, tabs)
    except Exception:
        tabpages.wrap_all(tabs)  # (they would have been one by one, from the list)
        raise


def _as_list(prefs: Any, tabs: Any) -> None:
    from aqt.qt import QWidget

    from . import tidyprefs, webprefs
    from .phone import PhoneTab
    from .prefsnav import PrefsNav

    dress(prefs)  # (there already, if all went well)
    tidyprefs.prepare(prefs)
    for i in range(tabs.count()):
        tabs.widget(i).setProperty(tabpages.ADOPT_PENDING, True)
    place = QWidget()  # Phone's, for the list: its page needs that
    tabs.addTab(place, tabpages.PHONE)
    outer = prefs.layout()
    if outer is not None:  # the pages run from edge to edge, with their cards' own margins
        m = outer.contentsMargins()
        outer.setContentsMargins(0, m.top(), 0, m.bottom())
    nav = prefs.kioku_nav = PrefsNav(prefs)
    phone = nav.phone = prefs.kioku_phone = PhoneTab(prefs, nav)
    index = tabs.indexOf(place)
    tabs.removeTab(index)
    tabs.insertTab(index, phone.scroll, tabpages.PHONE)
    place.deleteLater()
    tabs.setCurrentIndex(0)
    webprefs.attach(nav)


# --- on the screen, and after ---------------------------------------------------------------------------------


def _patch_layout() -> None:
    """Kioku keeps every window out of the band around the home indicator: the last card in sight was cut off straight
    above it. Preferences laid out as a list goes down to the screen's edge, and its pages leave that room at their
    end."""
    import kioku.windows as windows

    @patch.around(windows.WindowManager, "_layout")
    def layout(plain: Any, self: Any, w: Any) -> None:
        nav = getattr(w, "kioku_nav", None)
        own = None if nav is None else w.property(windows.OWN_MARGINS)
        if own is None:
            plain(self, w)
            return
        # (the window's own margins stay changed, not only for the call: setting them lays the window out, which comes
        # back here before the call has ended)
        if nav.own is None:
            nav.own = tuple(own)
        was, nav.low = nav.low, max(0, windows._safe_area(w).bottom())
        reached = (*nav.own[:3], nav.own[3] - nav.low)
        if tuple(own) != reached:
            w.setProperty(windows.OWN_MARGINS, reached)
        plain(self, w)
        if nav.web is not None and nav.low != was:
            nav.web.look()  # (known only now, the first time)
        nav.end_room()


def _free_when_closed(prefs: Any) -> None:
    """Kept for the next opening (prefskeep.py), or deleted, as Anki does with Browse, Add and its other windows. Anki
    only hides this one and makes another at the next opening: each stayed, some 20 MB once its pages were built, and
    Qt styled its 1,300 widgets again at every change of theme (3 s after five visits, offscreen)."""
    if not on("enabled"):
        return  # (Kioku's own way)
    import aqt
    from aqt.qt import QTimer, qconnect

    from . import prefskeep, webprefs

    def free() -> None:
        try:
            slot = getattr(aqt.dialogs, "_dialogs", {}).get("Preferences") or [None, None]
            if slot[1] is not prefs:  # (else it is the one Anki would show again)
                webprefs.release(prefs)
                prefs.deleteLater()
        except RuntimeError:  # gone already (Kioku quitting)
            pass

    def closed(*_a: Any) -> None:
        webprefs.closed(getattr(prefs, "kioku_nav", None))
        try:
            if prefskeep.keep(prefs):
                return
        except Exception:
            logger.exception("keeping Preferences")
        QTimer.singleShot(FREE_MS, free)

    qconnect(prefs.finished, closed)


def install() -> None:
    tabpages.install()
    try:
        _patch_layout()
    except Exception:
        logger.exception("Preferences to the screen's edge")
    # (as Anki loads the form, at the first Preferences)
    later.when_imported("aqt.forms.preferences", "Preferences' style sheet before its pages", _patch_form)
    unseen.install()
    _patch_window()
