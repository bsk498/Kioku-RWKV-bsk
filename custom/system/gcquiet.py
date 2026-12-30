"""Python's memory clean-up, out of the way of the start, of taps and of reviews.

A full collection of reference cycles walks every object Python tracks, on the main thread: 70 ms for 1.2 million of
them offscreen, 0.2 to 0.6 s with the screen frozen on a phone where RWKV's tables have filled. Anki switches the
automatic one off and runs its own as the main window is made, every 15 minutes (a review or not) and 1 s after any
window closes. Here:

- What lives as long as the app is set aside (gc.freeze), and later collections walk only what is new: the 140,000
  objects of the imported code before Anki's first collection (45 ms of the start), then, FREEZE_AFTER_MS after a
  profile is open, the collection's objects and RWKV's tables. Part of speed.py's switch, and undone when that is off.
- After a window closes, a young collection instead of a full one: what was made since the last is where that window and
  its cycles are. One that stayed open across a full collection goes with the next.
- The one every 15 minutes waits while a review is on or Kioku is away (due in between, it came just before the first
  tap): until 2 s after the review, once the next screen is drawn, or until Kioku leaves the screen. (`quiet_gc`, on.)

Every cycle is still freed by the next full collection. One that takes over LOG_MS is logged.
"""

from __future__ import annotations

import gc
import logging
import time
from typing import Any

from ..config import on
from ..core.patch import around
from ..core.start import after_backend
from ..core.state import reviewing, watch_front

logger = logging.getLogger(__name__)

FREEZE_AFTER_MS = 4000  # the start has settled, the deck list is idle
MANY = 100_000  # new objects: RWKV's tables can be in by then, and walking them would hold up the first taps
AFTER_REVIEW_MS = 2000
AFTER_WINDOW_MS = 1000  # as Anki
LOG_MS = 30


# --- what stays for good, set aside ---------------------------------------------------------------------------------

_freeze_due = False
_set_aside = False


def _patch_first_collection() -> None:
    """Anki's own first collection, as its window is made, finds what was imported set aside already."""
    from aqt.main import AnkiQt

    try:

        @around(AnkiQt, "disable_automatic_garbage_collection")
        def first(plain: Any, self: Any) -> None:
            if on("speed"):
                _freeze()
            plain(self)

    except AttributeError:
        gc.enable()  # (later.begin switched it off, for Anki to leave it so)
        raise


def _freeze() -> None:
    global _set_aside
    gc.freeze()
    _set_aside = True


def _settled() -> None:
    global _freeze_due
    _freeze_due = False
    if not on("speed"):
        return
    new = gc.get_count()[0]
    if new < MANY:
        gc.collect()  # the start's garbage first, so that none of it is kept
    _freeze()
    logger.info("gc: %d new objects set aside", new)


def freeze_soon() -> None:
    """Once, however many ask: at the start the profile opens just before the main window is done."""
    global _freeze_due
    import aqt

    if aqt.mw is not None and on("speed") and not _freeze_due:
        _freeze_due = True
        aqt.mw.progress.single_shot(FREEZE_AFTER_MS, _settled, False)


def apply() -> None:
    """speed.py's switch may have changed."""
    global _set_aside
    if not on("speed"):
        gc.unfreeze()
        _set_aside = False
    elif not _set_aside:
        freeze_soon()


# --- Anki's full collections ----------------------------------------------------------------------------------------


class Collections:
    """Anki's repeating collection, and one it left out that is still due."""

    due_since: float | None = None
    in_front = True

    def ask(self) -> None:
        """Anki's 15 minutes are over."""
        if self.in_front and not reviewing():
            self.full("every 15 minutes")
        elif self.due_since is None:
            self.due_since = time.monotonic()

    def catch_up(self, why: str) -> None:
        if self.due_since is not None and not (self.in_front and reviewing()):
            self.full(f"{why}, put off {(time.monotonic() - self.due_since) / 60:.0f} min")

    def full(self, why: str) -> None:
        self.due_since = None
        _collect(2, f"full collection ({why})")


_ankis = Collections()


def _collect(generation: int, what: str) -> None:
    started = time.perf_counter()
    found = gc.collect(generation)
    ms = (time.perf_counter() - started) * 1000
    if ms >= LOG_MS:
        logger.info("gc: %s %d ms, %d unreachable", what, ms, found)


def _after_window() -> None:
    _collect(1, "young collection after a window closed")


def _state_changed(new: str, old: str) -> None:
    if old == "review" and new != "review" and _ankis.due_since is not None:
        import aqt

        aqt.mw.progress.single_shot(AFTER_REVIEW_MS, lambda: _ankis.catch_up("after the review"), False)


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    was, _ankis.in_front = _ankis.in_front, state == Qt.ApplicationState.ApplicationActive
    if was and not _ankis.in_front:  # (iOS says Inactive on the way back too)
        _ankis.catch_up("leaving the screen")


def _patch_collections() -> None:
    from aqt.main import AnkiQt

    deferred = AnkiQt.deferred_delete_and_garbage_collect

    @around(AnkiQt, "garbage_collect_now")
    def collect(plain: Any, self: Any) -> None:
        if not on("quiet_gc"):
            return plain(self)
        _ankis.ask()

    @around(AnkiQt, "deferred_delete_and_garbage_collect")
    def window_closed(plain: Any, self: Any, obj: Any) -> None:
        if not on("quiet_gc"):
            return plain(self, obj)
        obj.deleteLater()
        self.progress.single_shot(AFTER_WINDOW_MS, _after_window, False)

    if getattr(AnkiQt, "gcWindow", None) is deferred:  # Anki's old name for it, which add-ons use
        AnkiQt.gcWindow = AnkiQt.deferred_delete_and_garbage_collect


def _started() -> None:
    watch_front(_app_state)
    freeze_soon()


def install() -> None:
    from aqt import gui_hooks

    after_backend("what stays for good set aside", _patch_first_collection)
    gui_hooks.main_window_did_init.append(_started)
    gui_hooks.profile_did_open.append(freeze_soon)
    gui_hooks.state_did_change.append(_state_changed)
    _patch_collections()
