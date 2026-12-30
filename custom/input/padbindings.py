"""What a game controller's buttons do, where the kit's order differs from Kioku's.

- Outside a review (Controls… › Elsewhere) B selects and A goes back, the other way round than Kioku has them.
  That is in its defaults at each start, so Restore Defaults has it too.
- While studying, the D-pad's ↑ and ↓ scroll the card, as Kioku has it. Builds -122 to -127 put it on ← and → as well:
  those two are free again, for what was on ↑ and ↓ instead of scrolling. A job that has no other button stays.
  Which of the controller's buttons is ↑ depends on how it is held (padturn.py). -129, which brought that, looks once
  more: scrolling put on ← and → by hand, for a controller held turned, would be a quarter off again.

- Undo has a button outside a review too (Kioku gives it none there): the one it has while studying. That is L1 as Kioku
  has it, which there is Previous Item, as the D-pad's ↑ is: that goes to L2. A button with a job of the user's own is
  left alone, and the first free one taken instead. What Undo does there is padundo.py's.

Saved bindings are changed once. So Controls… shows them and can change them, and what was changed there stays.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import guard

logger = logging.getLogger(__name__)

# in the profile manager's meta: the saved bindings have been seen to
MENUS_KEY = "kioku_custom_pad_menus"
SCROLL_KEY = "kioku_custom_pad_scroll_in_hand"
UNDO_KEY = "kioku_custom_pad_undo"
UNDO, BEFORE, ITS_NEW_BUTTON = "undo", "previous", "L2"
FREE = ("X", "L2", "R2", "L3", "R3", "Menu")  # where Undo goes if its own button is taken, the first free one
SCROLL = (("scroll-up", "Up", "Right"), ("scroll-down", "Down", "Left"))  # action, its button, the one it had besides
SCROLLING = [action for action, _button, _besides in SCROLL]


def _change(done_key: str, in_defaults: Callable[[Any], Any], in_saved: Callable[[Any, Any], None]) -> None:
    if not on("enabled"):
        return
    import aqt

    from kioku import gamepad

    pm = aqt.mw.pm
    saved = gamepad.load_settings(pm.meta)  # read with Kioku's own defaults: they fill in what isn't saved
    in_defaults(gamepad)
    if not pm.meta.get(done_key):
        in_saved(gamepad, saved)
        pm.meta[done_key] = True
        gamepad.save_settings(pm, saved)
    pads = gamepad.instance()
    if pads is not None:  # it may have started before this
        pads.reload()


def _swap(bindings: dict[str, list[str]]) -> bool:
    """A and B change places, if they are where Kioku has them: anything else is the user's own and stays."""
    if "A" not in bindings.get("select", ()) or "B" not in bindings.get("back", ()):
        return False
    for items in bindings.values():
        items[:] = [{"A": "B", "B": "A"}.get(item, item) for item in items]
    return True


@guard.safe(None)
def swap_menu_buttons() -> None:
    def in_defaults(gamepad: Any) -> None:
        _swap(gamepad.DEFAULTS[gamepad.OTHER])

    def in_saved(gamepad: Any, saved: Any) -> None:
        if _swap(saved.bindings[gamepad.OTHER]):
            logger.info("controller: B selects and A goes back outside a review")

    _change(MENUS_KEY, in_defaults, in_saved)


@guard.safe(None)
def scroll_upright() -> None:
    def in_saved(gamepad: Any, saved: Any) -> None:
        review, sides = gamepad.REVIEW, (gamepad.QUESTION, gamepad.ANSWER)

        def on_it(button: str, scrolling: bool) -> list[tuple[str, str]]:
            """What a button does: (action, "Up"), or "Up@answer" for one side of the card."""
            return [
                (action, item)
                for action, items in saved.bindings[review].items()
                for item in items
                if item.partition("@")[0] == button and (action in SCROLLING) == scrolling
            ]

        was = {action: list(items) for action, items in saved.bindings[review].items()}
        for _action, _button, besides in SCROLL:
            for scroll, item in on_it(besides, True):
                saved.remove(review, scroll, item)
        for action, button, besides in SCROLL:
            for job, item in on_it(button, False):
                there = item.replace(button, besides, 1)
                if saved.owner(review, there) is None:
                    saved.remove(review, job, item)
                    saved.add(review, job, there)
            free = [side for side in sides if saved.action_for(review, button, side) in ("", action)]
            if free:  # (not where the other scroll action is: that is how they have it)
                saved.add(review, action, button if len(free) == 2 else f"{button}@{free[0]}")
        if any(was.get(scroll) and not saved.bindings[review].get(scroll) for scroll in SCROLLING):
            saved.bindings[review] = was  # (no room for it among the user's own: nothing changes)
        for name in ("Up", "Down", "Left", "Right"):
            does = [saved.action_for(review, name, side) for side in sides]
            logger.info("controller: %s is %s while studying", name, does)

    _change(SCROLL_KEY, lambda _gamepad: None, in_saved)


def _add_undo(gamepad: Any, bindings: Any) -> str:
    """Undo outside a review, on its button from the reviews if that is free there or Previous Item's. bindings: a
    gamepad.Settings. The button, or "" if it has one already or none is free."""
    there = gamepad.OTHER
    if bindings.bindings[there].get(UNDO):
        return ""
    own = [item.partition("@")[0] for item in bindings.bindings[gamepad.REVIEW].get(UNDO, ())]
    for button in (*own, *FREE):
        job = bindings.owner(there, button)
        if job == BEFORE and button in own:
            other = [b for b in bindings.bindings[there][BEFORE] if b != button]
            if not other and bindings.owner(there, ITS_NEW_BUTTON) is not None:
                continue
            bindings.add(there, UNDO, button)
            if not other:
                bindings.add(there, BEFORE, ITS_NEW_BUTTON)
            return button
        if job is None:
            bindings.add(there, UNDO, button)
            return button
    return ""


@guard.safe(None)
def undo_everywhere() -> None:
    def in_defaults(gamepad: Any) -> None:
        stock = gamepad.Settings.from_dict({})
        if _add_undo(gamepad, stock):
            gamepad.DEFAULTS[gamepad.OTHER] = stock.bindings[gamepad.OTHER]

    def in_saved(gamepad: Any, saved: Any) -> None:
        button = _add_undo(gamepad, saved)
        if button:
            logger.info("controller: %s is Undo outside a review too", button)

    _change(UNDO_KEY, in_defaults, in_saved)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(swap_menu_buttons)
    gui_hooks.main_window_did_init.append(scroll_upright)
    gui_hooks.main_window_did_init.append(undo_everywhere)
