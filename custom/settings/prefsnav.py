"""Preferences as a list of pages, each opened from its row and left with Back, as iOS Settings is.

`PrefsNav` belongs to one Preferences (`prefs.kioku_nav`). The pages are the dialog's own tabs, their bar hidden; a page
below another is one more hidden tab, added when it is opened, so whatever Anki or Kioku does with a tab still works.

Who draws them is decided as the window is made: the web page (webprefs.py), where a page is rows (rows.py, `data`) and
the tabs are only turned to and read, or widgets (ui/cards.py), where they are what is seen.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from aqt.qt import QApplication, QEvent, QObject, QScroller, Qt, QTimer, qconnect

from ..config import on
from ..core import guard
from ..rwkv import rwkvprefs
from ..ui import cards, fit, slides
from . import onelist, rows, settingsearch, tabpages, unseen
from .forms import Form
from .prefsbar import PrefsBar, no_default_buttons
from .warm import Warm

logger = logging.getLogger(__name__)


class _Shown(QObject):
    """Calls back after each Show of a window, once Kioku has added its title bar."""

    def __init__(self, window: Any, then: Callable[[], None]) -> None:
        super().__init__(window)
        self.then = then

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        if evt is not None and evt.type() == QEvent.Type.Show:
            QTimer.singleShot(0, self.then)
        return False


class PrefsNav:
    def __init__(self, prefs: Any) -> None:
        self.prefs = prefs
        self.data = unseen.unseen(prefs)  # the pages are rows, for the web page
        self.web: Any = None  # webprefs.Host, while that draws them
        self.tabs = tabs = prefs.form.tabWidget
        # the pages under the one shown, as widgets: a tab's index moves when a list of choices is taken out
        self.stack: list[Any] = []
        self._kept_at: dict[int, int | None] = {}  # id of a page left -> where it was scrolled to
        self.title = prefs.windowTitle()
        self.low = 0  # the home indicator's band, which the pages reach into (prefswindow.py)
        self.own: tuple[int, ...] | None = None  # the window's margins before that
        self.joined: dict[str, str] = {}  # Anki's pages that are on one of the kit's: title -> that page (onelist.py)
        self.placed: set[str] = set()  # those already there
        self.phone: Any = None  # the kit's pages (PhoneTab)
        self.warm: Warm | None = None
        self.bar = PrefsBar(self)
        tabs.setProperty(tabpages.IS_LIST, True)
        tabpages.hide_strips(tabs)
        no_default_buttons(prefs)
        self._list()

        self.header = cards.Header(self.back)  # (until Kioku's title bar is there)
        box = tabs.parentWidget().layout()
        if box is not None and box.indexOf(tabs) >= 0:
            box.insertWidget(box.indexOf(tabs), self.header.widget)
        qconnect(tabs.currentChanged, self.turned)
        qconnect(tabs.currentChanged, lambda _i: self.web.changed() if self.web is not None else None)
        tabs.setCurrentIndex(0)
        self.turned(0)
        prefs.installEventFilter(_Shown(prefs, self.after_show))
        QTimer.singleShot(0, self.after_show)  # (Anki shows Preferences in its own __init__, before this)

    # --- the list ------------------------------------------------------------------------------------------

    def page(self, title: str = "", large: bool = False) -> Any:
        """A new page, for whichever draws Settings."""
        return (rows if self.data else cards).Page(title, large)

    def _list(self) -> None:
        prefs, tabs = self.prefs, self.tabs
        root = self.root_page = self.page(self.title or "Preferences", large=True)
        if onelist.wanted():
            onelist.rows(self, root)
        else:
            card = root.section()
            for i in range(tabs.count()):
                # (found by its title when tapped: Kioku puts a page in a scroll area after this, and that in its place)
                text = tabpages.title(tabs, i)
                card.nav(text, lambda t=text: self.open_title(t), icon=tabpages.key(tabs.widget(i), text))
        # Anki's note that some settings need a restart, under the pages it is about and not on every one of them
        restart = getattr(prefs.form, "someSettingsLabel", None)
        if restart is not None and restart.text():
            root.note(restart.text())
            restart.setVisible(False)
        self.remaining_time: Any = None
        rwkvprefs.add_rows(self, root)
        tools = root.section()
        mw = prefs.mw
        tools.action("Check Database", mw.onCheckDB)
        tools.action("Check Media", mw.on_check_media_db)
        tools.action("Empty Cards", mw.onEmptyCards)
        tools.action("Clear Unused Tags", self._clear_unused_tags)
        root.finish()
        self.root = root.scroll
        self.search = settingsearch.attach(self, root) if on("settings_search") else None
        tabs.insertTab(0, self.root, "Preferences")
        if not self.data:
            qconnect(root.scroll.verticalScrollBar().valueChanged, self._list_moved)  # (Qt's own: no lambda)

    def _list_moved(self, _value: int) -> None:
        self.bar.list_title()

    def _clear_unused_tags(self) -> None:
        from aqt.operations.tag import clear_unused_tags

        clear_unused_tags(parent=self.prefs).run_in_background()

    # --- shown, and by whom --------------------------------------------------------------------------------

    def after_show(self) -> None:
        from . import webprefs

        tabpages.hide_strips(self.tabs)
        self.bar.find()
        if self.web is not None:
            self.web.soon.start()
        if not self.data:
            fit.refit(self.prefs)
        try:
            import kioku.windows as windows

            if windows._manager is not None:
                windows._manager._layout(self.prefs)
        except Exception:
            logger.exception("Preferences to the screen's edge")
        # (not while the web page is on its way: it would throw the pages away as it takes over)
        if self.web is None and self.warm is None and on("warm_pages") and not webprefs.wanted():
            self.warm = Warm(self)

    def busy(self) -> bool:
        """A finger is down or a page is still moving: not the moment for work."""
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton or slides.Slide._running is not None:
            return True
        if self.web is not None and self.web.shown:
            return time.monotonic() - self.web.touched < 0.5
        page = self.tabs.currentWidget()
        viewport = getattr(page, "viewport", None)
        if callable(viewport) and QScroller.hasScroller(viewport()):
            return QScroller.scroller(viewport()).state() != QScroller.State.Inactive
        return False

    def end_room(self) -> None:
        if self.data and (self.web is None or self.web.shown):  # (the web page leaves the room itself)
            return
        try:
            tabpages.end_room(self.tabs.currentWidget(), self.low)
        except Exception:
            logger.exception("room at a page's end")

    def as_widgets(self) -> None:
        """The web page can't draw Settings (webprefs.fail): the same pages again, as widgets."""
        if self.data:
            self._again_as_widgets()
        self.tabs.setVisible(True)
        self.after_show()

    def _again_as_widgets(self) -> None:
        from .phone import SECTIONS, PhoneTab

        tabs, old = self.tabs, self.phone
        at = tabpages.title(tabs, tabs.currentIndex())
        if self.remaining_time is not None and self.remaining_time.pages is not None:
            self.remaining_time.pages.commit()
        self.data = False
        quiet = tabs.blockSignals(True)
        try:
            for i in reversed(range(tabs.count())):
                page = tabs.widget(i)
                if hasattr(page, "kc_page"):
                    tabs.removeTab(i)
                    page.deleteLater()
            self.placed.clear()
            self.stack.clear()
            unseen.show(self.prefs)
            if old is not None:  # (first: it has a place in the list)
                self.phone = self.prefs.kioku_phone = PhoneTab(self.prefs, self)
                self.phone.bar_dirty, old.bar_dirty = old.bar_dirty, False
                tabs.addTab(self.phone.scroll, tabpages.PHONE)
            self._list()
            tabpages.hide_strips(tabs)
            tabs.setCurrentIndex(0)
        finally:
            tabs.blockSignals(quiet)
        self.turned(0)
        if at not in ("", tabpages.PHONE) and self.phone is not None:
            name = next((n for n in SECTIONS if onelist.title(n) == at), "")
            self.phone.go(name) if name else self.open_title(at)

    # --- from page to page ---------------------------------------------------------------------------------

    def open_title(self, title: str) -> None:
        """One of Anki's pages, or the kit's that its cards are on."""
        if title in self.joined and self.phone is not None:
            self.phone.go(self.joined[title])
        else:
            self.open_own(title)

    def open_own(self, title: str) -> None:
        for i in range(1, self.tabs.count()):
            if tabpages.title(self.tabs, i) == title:
                self.open(self.tabs.widget(i))
                return

    def open(self, widget: Any, title: str | None = None) -> None:
        """Show a page. One that isn't in the dialog yet becomes a tab."""
        tabs = self.tabs
        index = tabs.indexOf(widget)
        if index < 0:
            index = tabs.addTab(widget, title or "")
        else:
            widget = self._ready(widget)
        leaving = tabs.currentWidget()
        self.stack.append(leaving)
        self._kept_at[id(leaving)] = at = tabpages.scroll_value(leaving)
        tabpages.restore_scroll(leaving, at)  # (at rest: not coasting on under the new page)
        self._turn(lambda: tabs.setCurrentIndex(index), forward=True)

    def _ready(self, page: Any) -> Any:
        """One of the dialog's own pages, about to be opened."""
        if self.data:
            page = unseen.made(page)
            if hasattr(page, "kc_page") or Form.of(page) is not None:
                return page  # (read where it is)
            unseen.show(self.prefs, page)
        return tabpages.wrapped(self.tabs, page)

    def back(self) -> None:
        index = 0
        while self.stack:
            found = self.tabs.indexOf(self.stack.pop())
            if found >= 0:
                index = found
                break
        if index == self.tabs.currentIndex():
            return
        target = self.tabs.widget(index)
        at = self._kept_at.pop(id(target), None)

        def turn() -> None:
            self.tabs.setCurrentIndex(index)
            tabpages.restore_scroll(target, at)

        self._turn(turn, forward=False)

    def _turn(self, turn: Callable[[], Any], forward: bool) -> None:
        if self.web is not None:  # (it slides by itself)
            turn()
        else:
            slides.slide_between(self.tabs, turn, forward)

    def turned(self, index: int) -> None:
        """Another page is in front: its title, and what Back says."""
        if index == 0:
            self.stack.clear()
        elif not self.data:
            tabpages.adopt(self.tabs.widget(index))
        self.end_room()
        previous = self.tabs.indexOf(self.stack[-1]) if self.stack else 0
        back_text = tabpages.title(self.tabs, max(previous, 0)) or "Preferences"
        title = tabpages.title(self.tabs, index)
        if self.bar.widget is None:
            self.header.widget.setVisible(index != 0)
            self.header.set(back_text, title)
        else:
            self.bar.show_page(index, title, back_text)
