"""Preferences while the web page draws Settings: nothing is done for widgets nobody sees.

Anki makes its Preferences as ever, since its form holds the settings and its code fills it in and saves from it. But
the form is only read (forms.Form), never shown, so what only its showing needs is left out until it is shown after all
(`show`: a page no row can stand for, as Experiments; webprefs.fail):

- Kioku fitting every widget to the screen, twice as the window opens and again each time it is opened;
- the web view of Experiments, which loads a page of Anki's with some forty requests: made when that page is opened;
- Kioku's Advanced page (its sync server's storage counted, iOS asked for the location status every second): made when
  the page its cards are on is opened, or a search needs it.

Which way a Preferences goes is decided as it begins (webprefs.ready) and marked on it.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on
from ..core import patch

logger = logging.getLogger(__name__)

PROPERTY = "kcUnseen"


def unseen(w: Any) -> bool:
    try:
        return bool(w.property(PROPERTY))
    except RuntimeError:  # deleted
        return False


def begin(prefs: Any) -> None:
    prefs.setProperty(PROPERTY, True)


class Labs:
    """Preferences' web view, until its page is opened (or something else is asked of it)."""

    def __init__(self, prefs: Any, make: Any) -> None:
        from aqt.qt import QScrollArea

        # (a scroll area: Kioku shows a dialog without one, or a web view, as a small card)
        self.kc: tuple[Any, Any, Any] = (prefs, make, QScrollArea())
        prefs.form.labsTab.layout().addWidget(self.kc[2])

    def cleanup(self) -> None:
        pass

    def kc_make(self) -> Any:
        prefs, make, stand_in = self.kc
        if prefs.web is self:
            stand_in.setParent(None)
            stand_in.deleteLater()
            make(prefs)
            from . import prefskeep

            prefs._kc_web_cleanup = None  # (this one's)
            prefskeep.hold_web(prefs)
        return prefs.web

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_") or name == "kc":
            raise AttributeError(name)
        return getattr(self.kc_make(), name)


class Advanced:
    """Kioku's Advanced page, until it is wanted. (ankidroid: only Android has it, and this is not used there.)"""

    ankidroid = None

    def __init__(self, prefs: Any, make: Any) -> None:
        from aqt.qt import QWidget

        self.kc = (prefs, make)
        self.scroll = QWidget()
        self.scroll.kc_make = self.kc_make  # type: ignore[attr-defined]

    def kc_make(self) -> Any:
        """The page itself, in this one's place."""
        prefs, make = self.kc
        if prefs.kioku_advanced is self:
            tabs = prefs.form.tabWidget
            real = make(prefs)
            index, now = tabs.indexOf(self.scroll), tabs.currentWidget()
            quiet = tabs.blockSignals(True)
            try:
                text = tabs.tabText(index)
                tabs.removeTab(index)
                tabs.insertTab(index, real.scroll, text)
                tabs.setCurrentWidget(real.scroll if now is self.scroll else now)
            finally:
                tabs.blockSignals(quiet)
            for name in self.scroll.dynamicPropertyNames():
                real.scroll.setProperty(name.data().decode(), self.scroll.property(name.data().decode()))
            self.scroll.deleteLater()
            prefs.kioku_advanced = real
            from . import tidyprefs

            if on("tidy_prefs"):
                tidyprefs.sync_server(prefs)
        return prefs.kioku_advanced

    def __getattr__(self, name: str) -> Any:  # (what a newer Kioku asks of it)
        if name.startswith("_") or name == "kc":
            raise AttributeError(name)
        return getattr(self.kc_make(), name)


def advanced(prefs: Any) -> Any:
    """Kioku's Advanced page, once it is made."""
    tab = getattr(prefs, "kioku_advanced", None)
    return None if isinstance(tab, Advanced) else tab


def made(page: Any) -> Any:
    """One of Preferences' pages, made now if it was left for later."""
    make = getattr(page, "kc_make", None)
    return page if make is None else make().scroll


def show(prefs: Any, page: Any = None) -> None:
    """Its widgets are about to be seen, or only page's: what was left for later is made, and fitted to the screen."""
    import kioku.windows as windows

    from . import prefswindow

    prefswindow.dress(prefs, seen=True)
    if page is None or page is prefs.form.labsTab:
        make = getattr(prefs.web, "kc_make", None)
        if make is not None:
            make()
    if page is None:
        if isinstance(getattr(prefs, "kioku_advanced", None), Advanced):
            prefs.kioku_advanced.kc_make()
        prefs.setProperty(PROPERTY, False)
    if prefs.isVisible():  # (else Kioku does, as the window opens)
        windows._fit_children(prefs if page is None else page, windows._available())


def _patch_fitting() -> None:
    import kioku.windows as windows

    def leave(name: str, answer: Any) -> None:
        @patch.around(windows, name)
        def fit(plain: Any, w: Any, *args: Any) -> Any:
            return answer if unseen(w) else plain(w, *args)

    leave("_fit_children", None)
    leave("_scroll_dialog", None)
    leave("_is_small_dialog", False)  # (it fills the screen)


def _patch_labs() -> None:
    from aqt.preferences import Preferences

    @patch.around(Preferences, "_setup_webview")
    def setup(plain: Any, self: Any) -> None:
        if unseen(self):
            self.web = Labs(self, plain)
        else:
            plain(self)


def _patch_advanced() -> None:
    """Through the class's __new__, so that it stays the class it is: what an add-on wraps of it counts when the page is
    made. (Not patch.around: there may be no __new__ but object's, which takes no arguments.)"""
    import kioku.advanced as advanced

    cls = advanced.AdvancedTab
    new = cls.__new__

    def fresh(kind: Any, *args: Any, **kwargs: Any) -> Any:
        return new(kind) if new is object.__new__ else new(kind, *args, **kwargs)

    def make(prefs: Any) -> Any:
        tab = fresh(cls, prefs)
        tab.__init__(prefs)
        return tab

    def __new__(kind: Any, *args: Any, **kwargs: Any) -> Any:
        if kind is cls and len(args) == 1 and not kwargs and unseen(args[0]):
            return Advanced(args[0], make)
        return fresh(kind, *args, **kwargs)

    cls.__new__ = staticmethod(__new__)


def install() -> None:
    for part in (_patch_fitting, _patch_labs, _patch_advanced):
        try:
            part()
        except Exception:
            logger.exception("%s", part.__name__)
