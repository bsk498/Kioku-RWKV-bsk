"""Show Answer doesn't wait for the engine; part of Speed, no switch of its own.

After each answer RWKV sorts the queue again, from a moment after the next card shows, and has Anki's collection for
parts of that: just when Show Answer is tapped. The answer is at hand by then (Anki makes both sides of a card at once),
but before it goes to the page Anki asks its engine three things, and the first would wait until the collection is free:
whether the deck plays sounds by itself, whether play buttons are hidden, and the answer's text with its pictures' names
escaped. All three have just been asked for the question of the same card. They are kept for its answer (`_kept`; one
card's, gone with the next), and asked again if there was an operation or a new setting since, or the text is another.

The answer buttons do need the engine. While a background task works on the collection (`busy`), together.py leaves the
bar for after the card, as Anki does: the main thread would wait there, and without it no page can show what it has
drawn.
"""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any

from .. import config
from ..core import patch
from ..core.start import after_backend
from ..system import speed
from .askonce import instead

logger = logging.getLogger(__name__)

_running = 0  # background tasks at work on the collection (Anki has one thread for them)


# --- is the collection in use ---------------------------------------------------------------------------------------


def busy() -> bool:
    """The collection is in use elsewhere, or will be in a moment: the engine may take a while to answer."""
    return _running > 0


def _counted(task: Any, /, **args: Any) -> Any:
    global _running
    _running += 1
    try:
        return task(**args)
    finally:
        _running -= 1  # (before Anki hears that it's done)


def _patch_tasks() -> None:
    from aqt.taskman import TaskManager

    @patch.around(TaskManager, "run_in_background")
    def run_in_background(plain: Any, self: Any, task: Any, *args: Any, **kwargs: Any) -> Any:
        if kwargs.get("uses_collection", args[2] if len(args) > 2 else True):
            task = functools.partial(_counted, task)
        return plain(self, task, *args, **kwargs)


# --- what the question has asked ------------------------------------------------------------------------------------


def _kept(reviewer: Any, side: str, hidden: tuple[Any, ...]) -> tuple[Callable, Callable, Callable]:
    """The three questions, answered from what was asked for this card's question."""
    from . import together

    card, col = reviewer.card, reviewer.mw.col
    now = (card.id, getattr(reviewer, "_review_card_generation", 0), together._operations, config.revision)
    kept = reviewer.__dict__.get("_kc_kept")
    if side == "question" or kept is None or kept[0] != now:
        kept = reviewer._kc_kept = (now, {})
    told = kept[1]

    def once(name: str, ask: Callable, only: tuple[Any, ...] | None = None) -> Callable:
        def asked(*args: Any, **kwargs: Any) -> Any:
            if kwargs or (only is not None and args != only):
                return ask(*args, **kwargs)
            if (name, args) not in told:
                told[name, args] = ask(*args)
            return told[name, args]

        return asked

    return (
        once("autoplay", card.autoplay),
        once("text", col.media.escape_media_filenames),
        once("hidden", col.get_config_bool, hidden),
    )


def _patch() -> None:
    from anki.cards import Card
    from anki.collection import Collection, Config
    from anki.media import MediaManager
    from aqt.reviewer import Reviewer

    for owner, name in ((Card, "autoplay"), (Collection, "get_config_bool"), (MediaManager, "escape_media_filenames")):
        if not hasattr(owner, name):
            raise AttributeError(f"{owner.__name__}.{name} isn't there: an update moved it")
    play_buttons = (Config.Bool.HIDE_AUDIO_PLAY_BUTTONS,)

    def keep(name: str, side: str) -> None:
        @patch.around(Reviewer, name)
        def draw(plain: Any, self: Any) -> None:
            if not speed.enabled():
                return plain(self)
            try:
                autoplay, text, hidden = _kept(self, side, play_buttons)
            except Exception:
                logger.exception("what the question has asked")
                return plain(self)
            col = self.mw.col
            with (
                instead(self.card, "autoplay", autoplay),
                instead(col.media, "escape_media_filenames", text),
                instead(col, "get_config_bool", hidden),
            ):
                plain(self)

    keep("_showQuestion", "question")
    keep("_render_answer", "answer")


def install() -> None:
    after_backend("Show Answer without the engine", _patch)
    after_backend("whether the collection is in use", _patch_tasks)
