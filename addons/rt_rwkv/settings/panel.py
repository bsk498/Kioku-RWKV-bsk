"""The settings' panel: the lists of pages and the pages, and saving what is changed on them.

A page is built the first time it is needed: when it is opened, or in a quiet moment once the list of pages is on
screen. All six at once would hold the tab up for a third of a second on a phone. The settings of a page not built yet
are those loaded.
"""

from __future__ import annotations

from collections.abc import Callable

from aqt.qt import QApplication, QHBoxLayout, QStackedWidget, Qt, QTimer, QVBoxLayout, QWidget

from .. import config
from ..tasks import log
from .navigation import Header, PageList, Sidebar
from .pages import PAGES, SettingsPage
from .palette import Palette
from .sizes import WIDE_AT
from .slide import Slider
from .theme import follow, style_sheet

SAVE_MS = 250  # after the last change
# until the next page is built: after the list is drawn and has slid in, after another page, while a finger is down
AFTER_LIST_MS, NEXT_MS, BUSY_MS = 400, 60, 180


class SettingsPanel(QWidget):
    def __init__(self, on_saved: Callable[[set[str]], None], parent: QWidget | None = None):
        """on_saved is told which settings were changed."""
        super().__init__(parent)
        self.on_saved = on_saved
        self.pal = Palette()
        self.pages: list[SettingsPage | None] = [None] * len(PAGES)
        self._page = 0  # the one last shown
        self._wide: bool | None = None
        self._narrow_before = False
        self._conf: dict = {}  # as loaded, with what a change on a page brought along
        self._opened: dict = {}  # what Undo Changes goes back to
        self._seen: dict = {}  # the settings when the panel last loaded or saved them
        self._slider = Slider(self)
        self._save_timer = self._timer(self._commit)
        self._idle = self._timer(self._build_one)

        self.setObjectName("rtSettings")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(style_sheet(self.pal))
        self._lay_out()
        self.load()
        follow(self)

    def _timer(self, then: Callable[[], None]) -> QTimer:
        timer = QTimer(self)
        timer.setSingleShot(True)
        timer.timeout.connect(then)
        return timer

    def _lay_out(self) -> None:
        entries = [page.entry for page in PAGES]
        self.sidebar = Sidebar(self.pal, entries)
        self.list = PageList(self.pal, entries)
        for pages in (self.sidebar, self.list):
            pages.picked.connect(self.open_page)
            pages.undo.connect(self.undo)
            pages.reset.connect(self.reset_all)
        self.header = Header(self.pal)
        self.header.back.connect(self._to_list)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.list)
        across = QHBoxLayout(self)
        across.setContentsMargins(0, 0, 0, 0)
        across.setSpacing(0)
        across.addWidget(self.sidebar)
        down = QVBoxLayout()
        down.setContentsMargins(0, 0, 0, 0)
        down.setSpacing(0)
        down.addWidget(self.header)
        down.addWidget(self.stack, 1)
        across.addLayout(down, 1)

    def restyle(self) -> None:
        """The theme changed: the colours, the style sheet, and all that is painted with them."""
        self.pal.refresh()
        self.setStyleSheet(style_sheet(self.pal))
        for widget in self.findChildren(QWidget):
            widget.update()
        self.update()

    # ---- the pages --------------------------------------------------------------------
    def page(self, index: int) -> SettingsPage:
        """Built now if it hasn't been."""
        page = self.pages[index]
        if page is None:
            page = self.pages[index] = PAGES[index](self.pal, self._conf, bool(self._wide))
            page.changed.connect(self._changed)
            self.stack.addWidget(page)
        return page

    def _built(self) -> list[SettingsPage]:
        return [page for page in self.pages if page is not None]

    def _build_one(self) -> None:
        """Not while a finger is down or a page slides in: it would stall the movement."""
        if None not in self.pages:
            return
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton or self._slider.moving():
            self._idle.start(BUSY_MS)
            return
        self.page(self.pages.index(None))
        if None in self.pages:
            self._idle.start(NEXT_MS)

    def open_page(self, index: int) -> None:
        self._page = index
        self.sidebar.choose(index)
        page = self.page(index)

        def switch() -> None:
            self.header.title.setText(page.entry.name)
            self.stack.setCurrentWidget(page)
            self.header.setVisible(not self._wide)

        if not self._wide and self.stack.currentWidget() is self.list:
            self._slider.switch(switch, forward=True)
        else:
            switch()

    def _to_list(self) -> None:
        def switch() -> None:
            self.stack.setCurrentWidget(self.list)
            self.header.setVisible(False)

        if not self._wide and self.stack.currentWidget() is not self.list and self.isVisible():
            self._slider.switch(switch, forward=False)
        else:
            switch()
        if self.isVisible():
            self._idle.start(AFTER_LIST_MS)

    def _set_wide(self, wide: bool) -> None:
        if wide == self._wide:
            return
        self._wide = wide
        self.sidebar.setVisible(wide)
        for page in self._built():
            page.set_wide(wide)
        if wide:
            self.open_page(self._page)
        elif not self._narrow_before:  # a phone opens the list of pages, not the first page
            self._narrow_before = True
            self._to_list()
        else:
            self.header.setVisible(self.stack.currentWidget() is not self.list)

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if self.isVisible():
            self._set_wide(self.width() >= WIDE_AT)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._set_wide(self.width() >= WIDE_AT)
        if not self._wide and not e.spontaneous():
            self._to_list()

    def hideEvent(self, e) -> None:
        self._commit()  # nothing is left waiting when the tab or the window closes
        super().hideEvent(e)

    # ---- the settings -----------------------------------------------------------------
    def load(self) -> None:
        """Shows the saved settings, which Undo Changes then goes back to."""
        if self._save_timer.isActive():
            self._commit()
        self._fill(config.get())
        self._opened = self.values()
        self._seen = dict(self._opened)
        self._show_undo()

    def _fill(self, conf: dict) -> None:
        self._conf = dict(conf)
        for page in self._built():
            page.fill(conf)

    def values(self) -> dict:
        """Every setting, as the panel has it."""
        conf = dict(self._conf)
        for page in self._built():
            conf.update(page.values())
        return conf

    def _show_undo(self) -> None:
        can = self.values() != self._opened
        self.sidebar.can_undo(can)
        self.list.can_undo(can)

    def _changed(self, along: dict) -> None:
        for setting, value in along.items():
            self._conf[setting] = value
            self._seen.pop(setting, None)  # set here, whatever the panel last saw
        self._show_undo()
        self._save_timer.start(SAVE_MS)

    def _commit(self, everything: bool = False) -> None:
        """Saves what was changed here, and lets the add-on redraw what that affects.

        Only what was changed here since the panel last loaded or saved: the bar may have been dragged or pinched on
        the card meanwhile, with this window open beside it, and the panel would put its old place back.
        everything: after Undo Changes and Reset, all that differs from what is saved."""
        self._save_timer.stop()
        try:
            new = self.values()
            saved = config.get()
            seen = saved if everything else self._seen
            changed = {k: v for k, v in new.items() if seen.get(k) != v and saved[k] != v}
            if changed:
                config.save({**saved, **changed})
            self._seen = new
        except Exception as e:
            log("saving the settings failed:", e)
            return
        if not changed:
            return
        try:
            self.on_saved(set(changed))
        except Exception as e:
            log("applying the settings failed:", e)

    def _put(self, conf: dict) -> None:
        self._fill(conf)
        self._show_undo()
        self._commit(everything=True)

    def undo(self) -> None:
        self._put(self._opened)

    def reset_all(self) -> None:
        from aqt.utils import askUser

        if askUser(
            "Reset every Remaining Time setting to its default?\n\nUndo Changes brings your settings "
            "back until you leave this tab.",
            parent=self,
            defaultno=True,
            title="Remaining Time",
        ):
            self._put(config.DEFAULTS)
