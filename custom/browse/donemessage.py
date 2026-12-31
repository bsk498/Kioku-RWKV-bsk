"""What was done with cards in Browse is said, with Undo in the message (`ios_toasts`).

Anki says nothing there when cards are suspended or buried, of deleted ones only how many they were, and its Undo is
three taps away in the menu. Here each of them comes as the capsule that a review has for it (review/undotoast.py), in
Anki's words where it has any, over the end of the list (toast.py): whether a button for chosen cards did it, Browse's
menu, a key or an add-on, as it is Browser's own operations that are listened to.

Undo is Browse's own. It takes back that very step: once anything newer was done, or a sync has emptied Anki's list of
steps, the message is gone, and a tap that was on its way does nothing. Another order, Cards and Notes or a column are
settings, which Undo leaves out: it works after them, and a list that was searched meanwhile is searched once more.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any, NamedTuple

from ..config import on
from ..core import guard, later, patch

logger = logging.getLogger(__name__)


def many(n: int, what: str) -> str:
    return f"{n:,} {what}{'' if n == 1 else 's'}"


class _Step(NamedTuple):
    undo: str  # what Anki's Undo calls it
    says: Callable[[Any, int], str]  # of so many cards
    changes: str = ""  # which cards it changes, where Anki doesn't say how many


UNDONE = "actions_unbury_unsuspend"  # (one name for both)
STEPS = {
    "suspend_cards": _Step("studying_suspend", lambda _tr, n: f"{many(n, 'card')} suspended."),
    "unsuspend_cards": _Step(UNDONE, lambda _tr, n: f"{many(n, 'card')} unsuspended.", "queue = -1"),
    "bury_cards": _Step("studying_bury", lambda tr, n: str(tr.studying_cards_buried(count=n))),
    "unbury_cards": _Step(UNDONE, lambda _tr, n: f"{many(n, 'card')} unburied.", "queue < -1"),
    "remove_notes": _Step("studying_delete_note", lambda tr, n: str(tr.browsing_cards_deleted(count=n))),
}
_up: tuple[Any, Any] | None = None  # the message on the screen, and the step it is about
_searches = 0  # how often Browse's list was searched
_before: int | None = None  # the same as the message came whose Undo runs now


@guard.safe(None)
def _listen(name: str, op: Any, cards: Any) -> None:
    """op says what it has done, once it has."""
    from .cardontop import open_window

    browser, step, own = open_window(), STEPS[name], op._success
    if browser is None:
        return
    counted = [0]
    if step.changes:
        does = op._op

        def count(col: Any) -> Any:
            from anki.utils import ids2str

            asks = f"select count() from cards where {step.changes} and id in {ids2str(cards)}"
            counted[0] = col.db.scalar(asks)
            return does(col)

        op._op = count

    def ended(done: Any) -> None:
        if own is not None and name != "remove_notes":  # (Delete's own is Anki's message)
            own(done)
        _say(browser, step, getattr(done, "count", counted[0]))

    op.success(ended)


@guard.safe(None)
def _say(browser: Any, step: _Step, n: int) -> None:
    global _up
    from aqt import utils

    from ..review import undotoast
    from ..ui import toast
    from .cardontop import open_window

    if not n:
        return
    text, there = step.says(utils.tr, n), open_window() is browser
    done = undotoast.newest(text, str(getattr(utils.tr, step.undo)()))
    if done is None or not there:
        utils.tooltip(text, parent=browser if there else None)
        return
    undo = functools.partial(undotoast.if_newest, done, functools.partial(_undo, browser, _searches))
    toast.offer(text, undotoast.words()["undo"], undo, undotoast.SHOW_MS, window=browser)
    _up = utils._tooltipLabel, done


def _undo(browser: Any, before: int) -> None:
    global _before
    import aqt

    from .cardontop import open_window

    here = open_window() is browser
    _before = before if here else None
    (browser if here else aqt.mw).undo()


def _undone(_out: Any) -> None:
    """The rows of what is back aren't in a list that was searched without it."""
    global _before
    from .cardontop import open_window

    before, _before, browser = _before, None, open_window()
    if browser is not None and before is not None and before != _searches:
        browser.search()


def _searched(_context: Any) -> None:
    global _searches
    _searches += 1


def _changed(*_what: Any) -> None:
    """Something was done, undone or synced."""
    global _up
    from aqt import utils

    from ..review import undotoast

    if _up is None:
        return
    label, done = _up
    if label is not utils._tooltipLabel:
        _up = None
    elif not undotoast.is_newest(done):
        _up = None
        utils.closeTooltip()


def _in_browser() -> None:
    from aqt.browser import browser as anki

    def around(name: str) -> None:
        @patch.around(anki, name)
        def operation(plain: Any, *args: Any, **asked: Any) -> Any:
            op = plain(*args, **asked)
            if on("ios_toasts"):
                _listen(name, op, asked.get("card_ids", ()))
            return op

    for name in STEPS:
        around(name)


def install() -> None:
    from aqt import gui_hooks

    later.when_imported("aqt.browser.browser", "Undo in Browse's messages", _in_browser)
    gui_hooks.undo_state_did_change.append(_changed)
    gui_hooks.operation_did_execute.append(_changed)
    gui_hooks.state_did_undo.append(_undone)
    gui_hooks.browser_did_search.append(_searched)
