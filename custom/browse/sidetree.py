"""When the rows of Browse's sidebar are made, and what Anki's own list of them does differently (browsetree.py).

Each Browse window's list has a `Side`, unless the setting was off when it opened: then it is Anki's in everything.
Loaded with Anki's own sidebar, not before.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from anki.collection import Config, SearchNode
from aqt.browser.sidebar import tree as anki_tree
from aqt.browser.sidebar.item import SidebarItemType
from aqt.browser.sidebar.model import SidebarModel
from aqt.browser.sidebar.tree import SidebarTreeView
from aqt.qt import QAbstractItemView, QGuiApplication, QItemSelectionModel, QTimer, qconnect, sip
from aqt.utils import tr

from ..core import guard, patch
from ..input import scrollpaint
from . import sidepage
from .browsetree import by_page, side_of, wanted
from .shape import PHONE
from .siderows import Decks, Tags, hang, has_rows, locate

AHEAD_MS = 700  # after Browse opened: its first search and its editor come before the sidebar


class Side:
    """One Browse window's sidebar."""

    def __init__(self, view: Any) -> None:
        self.view = view
        self.made: int | None = None  # when the collection had last changed as the rows were made
        self.old = False  # asked for anew while nobody saw the sidebar
        self.opening = False  # Anki asks because the sidebar has come into sight
        self.scheduled = False  # Anki asks once more, a moment after the window has come
        self.asked = False  # the sidebar has been opened by hand
        self.ahead: Any = None
        self.below = False  # rows in open rows are being opened
        self.searched = False  # Anki's list shows what was found in it (a search closes and opens rows there)
        self.page: sidepage.Page | None = None

    def begin(self) -> None:
        """Its window is there."""
        self.scheduled = True
        self.page = sidepage.begin(self)
        self.ahead = QTimer(self.view)  # (gone with it)
        self.ahead.setSingleShot(True)
        self.ahead.timeout.connect(self.before)
        self.ahead.start(AHEAD_MS)

    def seen(self) -> bool:
        return self.view.isVisible() or self.page is not None and self.page.seen()

    def early(self) -> bool:
        """The window is opening, and with it for a moment the sidebar, which a phone held upright starts without."""
        if self.made is not None or self.asked or self.ahead is None or not self.ahead.isActive():
            return False
        # (the screen's width: Kioku hasn't sized the window yet)
        return QGuiApplication.primaryScreen().availableGeometry().width() < PHONE

    @guard.safe(None)
    def before(self) -> None:
        """Before the sidebar is opened for the first time."""
        if self.page is not None:
            made = self.page.web is not None
            self.page.make()
            if made:  # (as Browse began: it had the window's first size)
                self.page.draw_ahead()
        if self.made is None:
            self.make()

    def make(self, current: Any = None, only_new: bool = False) -> None:
        """The rows, in the background; `only_new`: if they aren't those of the collection as it is."""
        view = self.view
        if current is None and view.model() is not None and view.currentIndex().isValid():
            current = view.model().item_for_index(view.currentIndex())
        only_new = only_new and not self.old
        self.old = False

        def op(col: Any) -> Any:
            mod = col.mod
            if only_new and mod == self.made:
                return None
            root = view._root_tree()
            self.made = mod
            return root

        def done(root: Any) -> None:
            if root is not None and not sip.isdeleted(view):
                self.take(root, current)

        anki_tree.QueryOp(parent=view.browser, op=op, success=done).run_in_background()

    def take(self, root: Any, current: Any) -> None:
        """What Anki does with new rows (the end of SidebarTreeView.refresh)."""
        view = self.view
        view.setUpdatesEnabled(False)
        old = view.model()
        if old is not None:
            old.deleteLater()
        view.setModel(SidebarModel(view, root))
        self.searched = False
        if view.current_search and not by_page(view):
            view.search_for(view.current_search)
        else:
            self.open_below(root)
        if current is not None:
            view.restore_current(current)
        view.setUpdatesEnabled(True)
        qconnect(view._selection_model().selectionChanged, view._on_selection_changed)
        if self.page is not None:
            self.page.new_rows()

    def open_below(self, item: Any) -> None:
        """The rows under an open one that are open as well. Those of a closed one wait until it opens."""
        view, model = self.view, self.view.model()
        was, self.below = self.below, True
        try:
            for child in item.children:
                if child.expanded and has_rows(child):
                    view.setExpanded(model.index_for_item(child), True)
                    self.open_below(child)
        finally:
            self.below = was

    def keep(self, saves: Any) -> None:
        """Anki's operation that saves a row as open or closed. These rows know of it: they aren't older than the
        collection for it, and aren't made again."""
        op = getattr(saves, "_op", None)
        if callable(op):

            def noted(col: Any) -> Any:
                was = col.mod
                out = op(col)
                if self.made == was:
                    self.made = col.mod
                return out

            saves._op = noted
        saves.run_in_background(initiator=self.view)


# --- in Anki's class ------------------------------------------------------------------------------------------------


def _instead(name: str) -> Callable[[Any], Any]:
    """def f(plain, side, view, …): in a list with a Side, in place of Anki's."""

    def put(fn: Any) -> Any:
        @patch.around(SidebarTreeView, name)
        def method(plain: Any, view: Any, *args: Any, **kwargs: Any) -> Any:
            side = side_of(view)
            return plain(view, *args, **kwargs) if side is None else fn(plain, side, view, *args, **kwargs)

        return fn

    return put


def patch_tree() -> None:
    @patch.around(SidebarTreeView, "__init__")
    def begin(plain: Any, view: Any, *args: Any, **kwargs: Any) -> None:
        plain(view, *args, **kwargs)
        if wanted():
            view._kc_sidebar = Side(view)

    _making()
    _opening()
    _drawing()


def _making() -> None:
    @_instead("refresh")
    def refresh(_plain: Any, side: Side, _view: Any, new_current: Any = None) -> None:
        by_itself = side.opening or side.scheduled
        if not side.opening:
            side.scheduled = False
        if side.seen() and not side.early():
            side.make(new_current, only_new=by_itself)
        else:
            side.old = side.old or not by_itself

    @_instead("restore_current")
    def restore_current(_plain: Any, _side: Side, view: Any, current: Any) -> None:
        found = locate(view.model().root, current)
        if found is None:
            return
        index = view.model().index_for_item(found)
        view._selection_model().setCurrentIndex(index, QItemSelectionModel.SelectionFlag.SelectCurrent)
        if view.isVisible():
            view.scrollTo(index, QAbstractItemView.ScrollHint.PositionAtCenter)

    # (the next two as Anki has them, but for the last line)
    @_instead("_tag_tree")
    def tag_tree(_plain: Any, side: Side, view: Any, root: Any) -> None:
        tags = view.col.tags.tree()
        top = view._section_root(
            root=root,
            name=tr.browsing_sidebar_tags(),
            icon="icons:tag-outline.svg",
            collapse_key=Config.Bool.COLLAPSE_TAGS,
            type=SidebarItemType.TAG_ROOT,
        )
        top.search_node = SearchNode(tag="_*")
        top.add_simple(
            name=tr.browsing_sidebar_untagged(),
            icon="icons:tag-off-outline.svg",
            type=SidebarItemType.TAG_NONE,
            search_node=SearchNode(negated=SearchNode(tag="_*")),
        )
        hang(top, tags.children, "", Tags(view, side.keep))

    @_instead("_deck_tree")
    def deck_tree(_plain: Any, side: Side, view: Any, root: Any) -> None:
        decks = view.col.decks.deck_tree()
        top = view._section_root(
            root=root,
            name=tr.browsing_sidebar_decks(),
            icon="icons:book-outline.svg",
            collapse_key=Config.Bool.COLLAPSE_DECKS,
            type=SidebarItemType.DECK_ROOT,
        )
        top.search_node = SearchNode(deck="_*")
        current = top.add_simple(
            name=tr.browsing_current_deck(),
            icon="icons:book-clock-outline.svg",
            type=SidebarItemType.DECK_CURRENT,
            search_node=SearchNode(deck="current"),
        )
        current.id = view.mw.col.decks.selected()
        hang(top, decks.children, "", Decks(view, side.keep))

    @_instead("cleanup")
    def cleanup(plain: Any, side: Side, view: Any) -> None:
        plain(view)
        if side.page is not None:
            side.page.end()


def _opening() -> None:
    @_instead("_on_expansion")
    def on_expansion(plain: Any, side: Side, view: Any, index: Any) -> None:
        if side.below:
            return
        plain(view, index)
        if not view.current_search:
            side.open_below(view.model().item_for_index(index))
            if side.page is not None:
                side.page.turned()

    @_instead("_on_collapse")
    def on_collapse(plain: Any, side: Side, view: Any, index: Any) -> None:
        plain(view, index)
        if not view.current_search and side.page is not None:
            side.page.turned()

    @_instead("search_for")
    def search_for(plain: Any, side: Side, view: Any, text: str) -> None:
        if side.page is not None and side.page.on():
            side.page.find(text)
        else:
            side.searched = bool(text.strip())
            plain(view, text)

    @patch.around(SidebarTreeView, "edit")
    def edit(plain: Any, view: Any, *args: Any) -> Any:
        """Rename, in the row's menu: the row isn't there to be written in while the page is what is seen."""
        if len(args) == 1 and by_page(view):
            side_of(view).page.rename(view.model().item_for_index(args[0]))
            return None
        return plain(view, *args)


def _drawing() -> None:
    @patch.around(SidebarTreeView, "scrollContentsBy")
    def scroll_contents_by(plain: Any, view: Any, dx: int, dy: int) -> None:
        """Qt draws all rows again at each step of a scroll that is longer than about 40 points (it compares the step,
        in points, with the number of rows in sight): 4 ms instead of 0.7."""
        rows = view.viewport()
        if dx or not 0 < abs(dy) < rows.height() or scrollpaint.fractional() or not wanted():
            plain(view, dx, dy)
            return
        view.scrollDirtyRegion(0, dy)
        rows.scroll(0, dy)

    tool = SidebarTreeView.tool  # (a property)

    def set_tool(view: Any, value: Any) -> None:
        tool.fset(view, value)
        side = side_of(view)
        if side is not None and side.page is not None:
            side.page.tool()

    SidebarTreeView.tool = property(tool.fget, set_tool)
