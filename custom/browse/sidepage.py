"""The rows of Browse's sidebar as a web page (browsetree.py says why, and what stands behind it).

iOS scrolls the page by itself, as it does Settings (webprefs.py) and the deck list: nothing of Kioku's runs for a step
of a scroll, where Qt drew the rows on the processor and copied the whole window for each. The page has the rows in open
ones; those of another are sent as it is opened (sidedata.py: what is sent; sidelook.py: how it looks; and
web/browse/sidepage.js, which also moves the rows sideways, for a finger that clearly goes there).

A tap on a row searches for it, one on its arrow opens or closes it, a finger that stays opens the row's menu. Each
comes back as a row's number (`Page.told`) and does to Anki's own list, which is behind the page with the same rows,
what a finger on that one did. What is typed in the field above (sidefield.py) leaves the rows with it in their names,
under the ones they are in (sidefind.py).

iOS draws a page only once it is in a window, so the first look at the sidebar was at an empty one. The page is drawn in
Browse's window before the sidebar opens, in a view nobody sees (`draw_ahead`), and says when that is done. A sidebar
opened sooner has Anki's list until then (`_swap`), and so has one whose page iOS has ended.

If the page doesn't start or fails (`fail`), Anki's list is what is seen, until the next start; kioku.log says why.
"""

from __future__ import annotations

import json
import logging
import sys
from typing import TYPE_CHECKING, Any

from aqt import gui_hooks
from aqt.browser.sidebar.toolbar import SidebarTool
from aqt.qt import QColor, QItemSelectionModel, QTimer
from aqt.utils import getText, tr
from aqt.webview import AnkiWebView

from ..config import on
from ..core import guard, state, uikit
from . import sidefind, sidelook, sidewidth
from .sidedata import Rows, as_json
from .sidefield import Field

if TYPE_CHECKING:
    from .sidetree import Side

logger = logging.getLogger(__name__)

READY_MS = 2500  # the page has this long to start, and to show what it was sent
DRAWN_MS = 600  # and so long, in sight with its rows, to say that it is drawn
TRIES = 2  # so often it is sent again: iOS stops a page while Kioku is behind another app
TYPED_MS, ANKIS_MS = 150, 600  # after the last letter: the page's rows, those of Anki's list
CHOOSE = QItemSelectionModel.SelectionFlag.ClearAndSelect
failed = ""  # why it isn't tried again until the next start


def possible() -> bool:
    from ..decks import sidebar

    return sys.platform == "ios" and not sidebar.tablet()


def begin(side: Side) -> Page | None:
    """For a Browse window's sidebar."""
    return Page(side) if on("ankimobile") and possible() and not failed else None


class Page:
    def __init__(self, side: Side) -> None:
        self.side, self.view = side, side.view
        self.web: Any = None
        self.field: Field | None = None
        self.soon: Any = None  # the timers: the rows once more, for all that changed together
        self.late: Any = None  # ...and no answer has come
        self.slow: Any = None  # ...and it doesn't say that it is drawn
        self.ready = False  # its script runs
        self.drawn = False  # iOS has drawn its rows: it can be seen
        self.place: Any = None  # iOS's view in which it is drawn before that
        self.failed = False
        self.ended = False
        self.data = Rows()
        self.sent = ""  # what the page has ("": not known exactly, a finger has opened a row there or chosen one)
        self.due = True  # it lacks something
        self.count = 0  # what was sent last: the page says it back once it shows it
        self.turns = 0  # so many of the rows that were opened and closed on it are known here
        self.tries = 0
        self.words = ""  # what is typed
        self.found: sidefind.Found | None = None
        self.had: dict[str, str] = {}  # its look

    # whether it is what is seen ----------------------------------------------------------------------------

    def on(self) -> bool:
        """It stands for Anki's list (which does what the sidebar's Select tool is for by itself)."""
        return self.web is not None and not self.failed and self.view.tool == SidebarTool.SEARCH

    def seen(self) -> bool:
        return self.web is not None and self.web.isVisible()

    def make(self) -> None:
        if self.web is not None or self.failed or self.ended or failed or not possible():
            return
        try:
            self._make()
        except Exception as e:
            logger.exception("Browse's sidebar as a page")
            self.fail(repr(e))

    def _make(self) -> None:
        from ..system import webshare
        from ..ui import textsize

        box = self.view.parentWidget()
        with webshare.together():
            web = AnkiWebView(parent=box, title="browser sidebar")
        web.hide()
        web.setMinimumHeight(1)
        web.sizeHint = self.view.sizeHint  # (sideways, the sidebar is as wide as Qt takes this to be)
        web.requiresCol = False
        web.set_bridge_command(self.told, self)
        web.setZoomFactor(1 / textsize.factor())
        self.had = sidelook.look()
        web.page().setBackgroundColor(QColor(self.had["bg"]))
        self.web = web
        self.soon, self.late = self._timer(self.push, 0), self._timer(self.silent, READY_MS)
        self.slow = self._timer(self.come, DRAWN_MS)
        web.setHtml(sidelook.html(self.had, ""))
        self.field = Field(self)
        box.layout().addWidget(web, 1, 0, 1, 2)
        gui_hooks.theme_did_change.append(self.theme)
        self.tool()

    @guard.safe(None)
    def draw_ahead(self) -> None:
        """Into Browse's window, unseen, as large as it will be seen."""
        if self.web is None or self.failed or self.web.isVisible() or sys.platform != "ios":
            return
        self._leave_place()
        browser = self.view.browser
        self.place = uikit.unseen_place(browser, sidewidth.share(browser))
        uikit.put_page(self.web, self.place)

    def _leave_place(self) -> None:
        place, self.place = self.place, None
        if place is not None:
            place.removeFromSuperview()

    @guard.safe(None)
    def _take_place(self) -> None:
        """In sight: into the sidebar at once. (Kioku puts it there a turn of the event loop later.)"""
        if self.place is not None and self.web.isVisible():
            uikit.put_page(self.web, uikit.view_of(self.web))
            self._leave_place()

    def _swap(self) -> None:
        """What is seen: the page once it is drawn, else Anki's list."""
        page = self.on() and self.drawn
        if page and self.view.hasFocus():  # (hidden, it would hand it to the field, and up came the keyboard)
            self.view.browser.form.tableView.setFocus()
        self.view.setVisible(not page)
        self.web.setVisible(page)
        if page:
            self._take_place()
        elif self.on() and self.place is None:
            self.draw_ahead()

    def _not_drawn(self) -> None:
        """What was drawn is gone, with the page's process."""
        if self.drawn and self.web is not None:
            self.drawn = False
            self._swap()

    @guard.safe(None)
    def come(self) -> None:
        """It is drawn (or has its rows, and doesn't say so)."""
        self.slow.stop()
        if self.web is None or self.drawn:
            return
        self.drawn = True
        self._swap()
        self.push()  # (what was tapped in the list meanwhile)

    def _timer(self, fn: Any, ms: int) -> QTimer:
        timer = QTimer(self.web)
        timer.setSingleShot(True)
        timer.setInterval(ms)
        timer.timeout.connect(fn)
        return timer

    def tool(self) -> None:
        """The page or Anki's list, whichever the sidebar's tool is for."""
        if self.web is None:
            return
        here = self.on()
        self._swap()
        self.view.searchBar.timer.setInterval(TYPED_MS if here else ANKIS_MS)
        if here:
            if self.side.searched:  # (which rows are open there is what the search opened)
                self.side.make()
            else:
                self.push()
            self.find(self.view.current_search or "")
        elif self.view.current_search:
            self.view.search_for(self.view.current_search)
        else:
            from . import browseside

            browseside.measure(self.view)

    @guard.safe(None)
    def opened(self, visible: bool) -> None:
        """The sidebar has come into sight, or gone."""
        if not visible:
            if self.late is not None:
                self.late.stop()
                self.slow.stop()
            return
        if self.side.early():  # (Browse is still being made, and Kioku hides the sidebar in a moment: Side.before)
            return
        self.make()
        if not self.on():
            return
        self._take_place()
        self.tries = 0
        if self.had != sidelook.look():
            self.theme()
        elif self.due:
            self.push()
        else:  # (iOS may have ended the page's process meanwhile)
            self.count += 1
            self.js("here", self.count)
        self.late.start()

    def end(self) -> None:
        """Its window closes."""
        self.ended = True
        if self.web is None:
            return
        for timer in (self.soon, self.late, self.slow):
            timer.stop()
        if self.theme in gui_hooks.theme_did_change._hooks:
            gui_hooks.theme_did_change.remove(self.theme)
        web, self.web = self.web, None
        web.cleanup()
        self._leave_place()

    def fail(self, why: str) -> None:
        global failed
        logger.error("Browse's sidebar by Anki's own list: %s", why)
        failed = why or "failed"
        self.failed = True
        self.words = ""
        self.tool()
        self._leave_place()

    # what is on it -----------------------------------------------------------------------------------------

    def js(self, name: str, *args: Any) -> None:
        if self.ready and self.web is not None:
            self.web.eval(f"kcs.{name}({', '.join(as_json(a) for a in args)})")

    def _icons(self) -> None:
        """Rows are about to be sent: the drawings the page doesn't have yet, first."""
        styles = self.data.styles()
        if styles is not None:
            self.js("icons", styles)

    def _chosen(self) -> int:
        index = self.view.currentIndex()
        return self.data.number(self.view.model().item_for_index(index)) if index.isValid() else 0

    @guard.safe(None)
    def push(self) -> None:
        """Everything, if that isn't what the page has."""
        if not self.ready or self.view.model() is None or not self.on():
            return
        self.due = False
        now = as_json([self.data.within(self.view.model().root), self._chosen()])
        self._icons()
        if now != self.sent:
            self.sent = now
            self.count += 1
            self.web.eval(f"kcs.show({now[1:-1]}, {self.count}, {self.turns})")
            if self.side.seen():
                self.late.start()

    def _unknown(self) -> None:
        """What the page shows may be old."""
        self.sent, self.due = "", True

    def turned(self) -> None:
        """A row was opened or closed from here (the menu's Expand and Collapse): once for all of them."""
        self._unknown()
        if self.soon is not None and self.on():
            self.soon.start()

    def new_rows(self) -> None:
        """Another tree."""
        self.data.another_tree()
        self.found = None
        if self.web is not None and self.on():
            self.push()
            self.filter()

    @guard.safe(None)
    def theme(self) -> None:
        self.data.drawn_anew()
        self._unknown()
        self.had = sidelook.look()
        if self.web is None or self.field is None:
            return
        self.web.page().setBackgroundColor(QColor(self.had["bg"]))
        self.js("look", self.had, "")
        self.field.dress()
        self.push()
        self.filter()

    @guard.safe(None)
    def silent(self) -> None:
        """No answer to what was sent."""
        self._unknown()
        if not self.on() or not self.side.seen() or not state.in_front():
            return
        self.tries += 1
        if self.tries > 1:  # (once can be Kioku itself that stood still)
            self._not_drawn()
        if self.tries > TRIES:
            self.fail("the page did not answer" if self.ready else "the page did not start")
        else:
            self.push()
            self.late.start()

    # what is typed above -----------------------------------------------------------------------------------

    def find(self, text: str) -> None:
        """(as Anki's list's search_for, which waits for the last letter and calls this)"""
        words = sidefind.plain(text.strip())
        self.view.current_search = text.strip() or None
        if words == self.words:
            return
        self.words = words
        if words:
            self.filter()
            return
        self.js("found", None)
        index = self.view.currentIndex()
        if not index.isValid():
            self.push()
            return
        above = index.parent()  # (as Anki's list does: what was found and tapped is where it belongs)
        while above.isValid():
            self.view.setExpanded(above, True)
            above = above.parent()
        self.push()
        self.js("reveal", self._chosen())

    @guard.safe(None)
    def filter(self) -> None:
        if not self.words or self.view.model() is None:
            return
        if self.found is None:
            self.found = sidefind.Found(self.view.model().root)
        found = self.found
        inside, more = found.search(self.words)

        def rows(entry: int) -> list:
            out = []
            for n in inside.get(entry, ()):
                under = inside.get(n)
                row = self.data.one(found.item(n), bool(under))
                if under:
                    row.append(rows(n))
                out.append(row)
            return out

        got = rows(-1)
        self._icons()
        note = f"{more:,} more. Keep typing to narrow it down." if more else "" if got else "No Results"
        self.js("found", self.words, got, note)

    # what a finger does ------------------------------------------------------------------------------------

    def told(self, message: str) -> Any:
        if not message.startswith("kcs:"):
            return False
        m = json.loads(message[4:])
        what, number, v = m["do"], m["id"], m["v"]
        if what == "error":
            logger.error("the sidebar's page: %s", v)
        elif what == "ready":
            self._not_drawn()  # (it is ready again)
            self.ready = True
            self._unknown()
            self.js("icons", self.data.styles(new_only=False))
            self.push()
            self.filter()
        elif what == "shown":
            if v == self.count:
                self.late.stop()
                self.tries = 0
                if not self.drawn and self.side.seen():
                    self.slow.start()
        elif what == "drawn":
            self.come()
        elif what == "again":
            self._unknown()
            QTimer.singleShot(0, self.push)
        elif what == "rest":
            self.view.searchBar.clearFocus()
        else:
            # (not inside the page's own call: a menu waits for an answer)
            QTimer.singleShot(0, lambda: self.work(what, number, v))
        return None

    @guard.safe(None)
    def work(self, what: str, number: int, v: Any) -> None:
        if what == "open":
            self.turns = v[1]
        item = self.data.items.get(number)
        if item is None or not self.on():
            return
        view = self.view
        index = view.model().index_for_item(item)
        if what == "open":
            self._swing(item, index, number, bool(v[0]))
            return
        view.selectionModel().setCurrentIndex(index, CHOOSE)
        self.sent = ""
        if what == "tap":
            view._on_search(index)
        elif what == "hold":
            from ..input import haptics

            haptics.impact(1, "flip_tick")
            view.show_context_menu(item, index)

    def _swing(self, item: Any, index: Any, number: int, opened: bool) -> None:
        """The arrow. The page has turned it by itself."""
        rows = None
        if self.words:
            if opened:
                rows = [self.data.one(child, False) for child in item.children]
        else:
            due, waits = self.due, self.soon.isActive()
            self.view.setExpanded(index, opened)
            self.due = due  # (turned() was told as well, but this one the page has)
            if not waits:
                self.soon.stop()
            if opened:
                rows = self.data.within(item)
        self._icons()
        if rows is not None:
            self.js("kids", number, rows, bool(self.words))
        self.sent = ""

    def rename(self, item: Any) -> None:
        """What Anki writes into the row itself."""
        text, ok = getText(
            tr.actions_new_name(), parent=self.view.browser, title=tr.actions_rename(), default=item.name
        )
        if ok:
            self.view._on_rename(item, text)
            self.turned()
