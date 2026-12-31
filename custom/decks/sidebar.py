"""iPad: decks on the left, the deck or its cards on the right (`side_by_side`; Phone › Decks).

On an iPad held sideways a deck's page and its reviews have the decks beside them: covers, names and what is due, the
current one marked. A tap goes to that deck; the arrow opens or folds its subdecks. The deck list itself already is
that list, so there it isn't shown twice.

No web view, and nothing runs while you review: one Qt list (sidelist.py), whose figures are those the deck list showed
last, read again in the background when a deck's page opens. Cards can be dragged onto a deck in Browse: carddrag.py.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import guard
from . import covers, deckfind

logger = logging.getLogger(__name__)

WIDE = 1000  # Qt px of main window for it to come
TABLET = 700  # the screen's shorter side


class _Side:
    dock: Any = None  # sidelist.Dock, once it was wanted
    tree: Any = None  # the figures it shows, as Anki's tree


def tablet() -> bool:
    from aqt.qt import QGuiApplication

    screen = QGuiApplication.primaryScreen()
    if sys.platform != "ios" or screen is None:
        return False
    size = screen.size()
    return min(size.width(), size.height()) >= TABLET


def wanted() -> bool:
    import aqt

    mw = aqt.mw
    return bool(
        on("side_by_side") and mw is not None and mw.state in ("overview", "review") and mw.width() >= WIDE and tablet()
    )


def _rows(tree: Any, keep: set[int] | None = None) -> list[dict[str, Any]]:
    """The decks as the deck list has them: folded ones' subdecks left out; `keep`: only these (Due Only)."""
    out: list[dict[str, Any]] = []
    roots = covers.roots()

    def add(node: Any) -> None:
        if keep is not None and node.deck_id not in keep:
            return
        name, level = str(node.name), int(node.level) - 1
        out.append(
            {
                "id": int(node.deck_id),
                "name": name,
                "level": level,
                "due": int(node.review_count) + int(node.learn_count),
                "new": int(node.new_count),
                "kids": bool(node.children),
                "folded": bool(node.collapsed),
                "root": roots.get(name) if level == 0 else None,  # (what its cover is by, asked as it is painted)
            }
        )
        if not node.collapsed:
            for child in node.children:
                add(child)

    for child in tree.children:
        add(child)
    return out


@guard.safe(None)
def _tapped(d: dict[str, Any], arrow: bool) -> None:
    import aqt

    mw = aqt.mw
    if arrow:
        _fold(d["id"])
    elif d["id"] != _Side.dock.decks.current or mw.state != "overview":
        from aqt.operations.deck import set_current_deck

        set_current_deck(parent=mw, deck_id=d["id"]).success(
            lambda _: mw.progress.single_shot(0, mw.onOverview)
        ).run_in_background()


def _fold(did: int) -> None:
    import aqt
    from anki.decks import DeckCollapseScope, DeckId
    from aqt.operations.deck import set_deck_collapsed

    node = aqt.mw.col.decks.find_deck_in_tree(_Side.tree, DeckId(did)) if _Side.tree is not None else None
    if node is None:
        return
    node.collapsed = not node.collapsed
    set_deck_collapsed(
        parent=aqt.mw, deck_id=node.deck_id, collapsed=node.collapsed, scope=DeckCollapseScope.REVIEWER
    ).run_in_background(initiator=_Side)
    _fill()


def _fill() -> None:
    import aqt

    if _Side.tree is not None:
        current = int(aqt.mw.col.decks.selected())
        keep = deckfind.kept(getattr(aqt.mw, "deckBrowser", None), _Side.tree, current)
        _Side.dock.decks.fill(_rows(_Side.tree, keep), current)


def _dock() -> Any:
    """The dock, in the main window."""
    import aqt
    from aqt.qt import QMainWindow, Qt

    from .sidelist import Dock

    dock, add = Dock(_tapped), QMainWindow.addDockWidget
    try:
        from kioku import maindocks

        add = maindocks._add_dock_widget  # Qt's own: Kioku's stacks add-ons' panels when narrow
    except Exception:
        logger.debug("Kioku's docks", exc_info=True)
    add(aqt.mw, Qt.DockWidgetArea.LeftDockWidgetArea, dock)
    return dock


def _listed() -> Any:
    """The deck list's own tree, with RWKV's figures."""
    import aqt

    return getattr(getattr(aqt.mw.deckBrowser, "_render_data", None), "tree", None)


@guard.safe(None)
def update(*_args: Any) -> None:
    import aqt

    mw = aqt.mw
    if mw is None or getattr(mw, "col", None) is None:
        return
    if not wanted():
        if _Side.dock is not None and _Side.dock.isVisible():
            _Side.dock.hide()
        return
    if _Side.dock is None:
        _Side.dock = _dock()
    if _Side.tree is None:
        _Side.tree = _listed()
    _fill()
    if not _Side.dock.isVisible():
        _Side.dock.show()


def _read() -> None:
    """The figures again, in the background, for a deck's page (not between cards)."""
    import aqt
    from aqt.operations import QueryOp

    if not wanted():
        return

    def got(tree: Any) -> None:
        _Side.tree = tree
        update()

    QueryOp(parent=aqt.mw, op=lambda col: col.sched.deck_due_tree(), success=got).run_in_background()


def _state(new: str, old: str) -> None:
    if new == "overview" and old == "deckBrowser":
        _Side.tree = _listed()
    update()
    if new == "overview" and (old != "deckBrowser" or _Side.tree is None):
        _read()


def _theme() -> None:
    if _Side.dock is not None:
        _Side.dock.restyle()


def _watch() -> None:
    import aqt
    from aqt.qt import QEvent, QObject, QTimer

    class Width(QObject):
        def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
            if evt.type() == QEvent.Type.Resize and evt.size().width() != evt.oldSize().width():
                QTimer.singleShot(0, update)
            return False

    if tablet():
        aqt.mw._kc_sidebar_watch = Width(aqt.mw)
        aqt.mw.installEventFilter(aqt.mw._kc_sidebar_watch)


def _closed() -> None:
    _Side.tree = None
    if _Side.dock is not None:
        _Side.dock.hide()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_watch)
    gui_hooks.state_did_change.append(_state)
    gui_hooks.theme_did_change.append(_theme)
    gui_hooks.profile_will_close.append(_closed)
