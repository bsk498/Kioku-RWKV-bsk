"""The sync at the start asks first (no setting; Anki's own "Automatically sync on profile open/close" is the switch).

With nothing new here or on AnkiWeb there is no window over the first screen: syncask.py asks in the background, and
what Anki and RWKV do after the start's sync (RWKV's state is loaded, the add-ons' updates are looked for) follows its
answer, once and in Anki's order, as with automatic sync off. If there is something to sync, it is Anki's own sync, with
its window, its questions and its warnings. No answer within PATIENCE_S, or no connection, is no reason for a window
over what is in use by then: all goes on as with nothing new, and it is asked again as when back (autosync.py).

Only for the first profile opened in a run: after that the engine may answer from memory, for another profile too
(syncask.py), so a later one has Anki's sync as it is. So has every profile as it closes.

Meanwhile the first screen can be used. Two things don't wait for the answer: a review that is opened, which needs RWKV,
and Sync when it is tapped. What comes after the start's sync is then done at once, and if the answer asks for a sync
it comes by the rules for coming back.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import patch
from . import autosync, opening, syncask

logger = logging.getLogger(__name__)

PATIENCE_S = 10  # for a connection that stands still
AFTER_MS = 150  # from the end of the start's sync to what waited for it


class Question:
    """The start's sync, from its question to its answer."""

    def __init__(self, mw: Any, sync: Callable[[Callable[[bool], None]], None], after: Callable[[bool], None]) -> None:
        self.mw, self.sync = mw, sync
        self.after: Callable[[bool], None] | None = after  # what follows the start's sync; None: it has run

    def go_on(self, synced: bool = False) -> None:
        after, self.after = self.after, None
        if after is not None:
            after(synced)

    def answered(self, answer: str, status: Any) -> None:
        if _start.question is not self:
            return  # (Sync was tapped, or the profile closed)
        _start.question = None
        if status is not None:
            autosync.heard()
        elif answer == syncask.SOMETHING and not autosync.online():
            answer = syncask.FAILED  # (changed here, and no way to send it)
        try:
            if answer == syncask.SOMETHING and self.after is not None and autosync.in_front():
                after, self.after = self.after, None
                self.sync(after)
                return
            if answer == syncask.NOTHING:
                logger.info("the sync at the start: nothing new")
                syncask.nothing_new(self.mw, status)
            with opening.unhurried():
                self.go_on()
            if answer != syncask.NOTHING:
                autosync.take_over("the start's", answer == syncask.SOMETHING, status is not None)
        finally:
            _let_go()


class Start:
    def __init__(self) -> None:
        self.opening = False  # a profile has just opened: the next sync that Anki asks for is the start's
        self.question: Question | None = None
        self.waiting: list[Callable[[], None]] = []  # what comes once the start's sync is over


_start = Start()
_first = True  # no profile has been opened yet in this run of the app


def when_over(step: Callable[[], None]) -> bool:
    """step() once the start's sync is over, if it is still asking; False: it isn't, go ahead."""
    if _start.question is None:
        return False
    _start.waiting.append(step)
    return True


def _let_go() -> None:
    import aqt

    steps, _start.waiting = _start.waiting, []
    for step in steps:
        aqt.mw.progress.single_shot(AFTER_MS, step)  # (it waits while a progress window is up)


def _profile_opened() -> None:
    _start.__init__()  # type: ignore[misc]
    _start.opening = True


def _profile_closing() -> None:
    _start.__init__()  # type: ignore[misc]


def _state_changes(new: str, _old: str) -> None:
    """A review opens before the answer: RWKV's state has to load, as it does after the start's sync."""
    if _start.question is not None and new == "review":
        _start.question.go_on()


def _sync_started() -> None:
    """Sync was tapped before the answer. (The start's own sync comes here with the question over.)"""
    question, _start.question = _start.question, None
    if question is not None:
        question.go_on()
        _let_go()


def _patch() -> None:
    from aqt.main import AnkiQt

    @patch.around(AnkiQt, "maybe_auto_sync_on_open_close")
    def sync_at_start(plain: Any, self: Any, after_sync: Callable[[bool], None], **kwargs: Any) -> None:
        global _first
        starts, _start.opening = _start.opening, False
        first, _first = _first, _first and not starts

        def sync(after: Callable[[bool], None]) -> None:
            plain(self, after, **kwargs)

        if not starts or not on("enabled"):
            sync(after_sync)
            return
        if not self.can_auto_sync():
            with opening.unhurried():
                sync(after_sync)
            return
        if not first:
            sync(after_sync)
            return
        question = _start.question = Question(self, sync, after_sync)
        try:
            syncask.ask(self, question.answered, PATIENCE_S)
        except Exception:
            if _start.question is not question:  # (Anki's own sync, or what follows it: Anki's to report)
                raise
            logger.exception("asking before the sync at the start")
            question.answered(syncask.SOMETHING, None)  # (nobody knows: Anki's own)


def install() -> None:
    from aqt import gui_hooks

    _patch()
    gui_hooks.profile_did_open.append(_profile_opened)
    gui_hooks.profile_will_close.append(_profile_closing)
    gui_hooks.state_will_change.append(_state_changes)
    gui_hooks.sync_will_start.append(_sync_started)
