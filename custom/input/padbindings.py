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
- The D-pad's two directions that don't scroll make the card's text larger and smaller while studying (padzoom.py): →
  and ←, or ↑ and ↓ where ← and → scroll. The D-pad was asked for by name, so what was there goes: a job with no other
  button to the first free one of L2, R2, L3 and R3, on the same side of the card. With none of those free it is left
  without a button, and the log says so.
  Scrolling put on a direction that zooms, in Controls…, takes it from that: the zoom then goes to the two that
  scrolling has left, once they are free (`_follow`). Up to -143 it was just gone, so -144 looks once more.
  Settings › Gestures › D-pad Scrolls With sets all four at once (`arrange`).

Saved bindings are changed once. So Controls… shows them and can change them, and what was changed there stays.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core import guard, patch
from . import padzoom
from .padzoom import ACROSS, ALONG

logger = logging.getLogger(__name__)

# in the profile manager's meta: the saved bindings have been seen to
MENUS_KEY = "kioku_custom_pad_menus"
SCROLL_KEY = "kioku_custom_pad_scroll_in_hand"
UNDO_KEY = "kioku_custom_pad_undo"
ZOOM_KEY = "kioku_custom_pad_zoom"
ZOOM_AGAIN_KEY = "kioku_custom_pad_zoom_again"
MOVES_KEY = "kioku_custom_pad_zoom_moves"  # scrolling has taken a direction that zoomed, and the zoom has no other yet
UNDO, BEFORE, ITS_NEW_BUTTON = "undo", "previous", "L2"
FREE = ("X", "L2", "R2", "L3", "R3", "Menu")  # where Undo goes if its own button is taken, the first free one
SCROLL = (("scroll-up", "Up", "Right"), ("scroll-down", "Down", "Left"))  # action, its button, the one it had besides
SCROLLING = [action for action, _button, _besides in SCROLL]
FOR_ZOOM = ("L2", "R2", "L3", "R3")  # where a job goes that zooming takes the button of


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


def _zoom_pair(does: Callable[[str], str]) -> tuple[str, str] | None:
    """The directions that zoom in and out on a side of the card. does: a button's action there."""
    free = [name for name in (*ACROSS, *ALONG) if does(name) not in SCROLLING]
    for pair in (ACROSS, ALONG):
        if set(pair) <= set(free):
            return pair
    return (free[0], free[1]) if len(free) == 2 else None  # (one of each pair scrolls, or no two are left)


def _take(gamepad: Any, saved: Any, name: str, side: str) -> list[str]:
    """This button does nothing on this side of the card any more. What it did there."""
    other = gamepad.ANSWER if side == gamepad.QUESTION else gamepad.QUESTION
    did = []
    for action, items in saved.bindings[gamepad.REVIEW].items():
        for item in [i for i in items if gamepad.overlaps(i, f"{name}@{side}")]:
            items.remove(item)
            if item == name:  # (it was for both)
                items.append(f"{name}@{other}")
            did.append(action)
    return did


def _sides(gamepad: Any) -> tuple[str, str]:
    return gamepad.QUESTION, gamepad.ANSWER


def _add_zoom(gamepad: Any, saved: Any) -> list[str]:
    """Zoom in and out on the D-pad. What to say of it in the log."""
    sides = _sides(gamepad)
    pairs = {s: _zoom_pair(lambda name, s=s: saved.action_for(gamepad.REVIEW, name, s)) for s in sides}
    lost = _lost(gamepad, saved, {side: pair or () for side, pair in pairs.items()})
    for n, action in enumerate((padzoom.IN, padzoom.OUT)):
        saved.bindings[gamepad.REVIEW].setdefault(
            action, []
        )  # (or Kioku fills in the defaults' as it reads them again)
        _bind(gamepad, saved, action, {side: pair[n] for side, pair in pairs.items() if pair})
    return _elsewhere(gamepad, saved, lost)


def _lost(gamepad: Any, saved: Any, names: dict[str, tuple[str, ...]]) -> dict[str, list[str]]:
    """These buttons, by the card's side, are free now. A job they had: the sides on which it was taken. (Not scrolling
    and zooming, which get their buttons here.)"""
    lost: dict[str, list[str]] = {}
    for side, taken in names.items():
        for name in taken:
            for job in _take(gamepad, saved, name, side):
                if job not in SCROLLING and job not in padzoom.LABELS:
                    lost.setdefault(job, []).append(side)
    return lost


def _elsewhere(gamepad: Any, saved: Any, lost: dict[str, list[str]]) -> list[str]:
    """Jobs without a button get a free one. What to say of it."""
    said = []
    for job, gone in lost.items():
        has = saved.bindings[gamepad.REVIEW][job]
        gone = [
            s for s in dict.fromkeys(gone) if not any(gamepad.overlaps(i, i.partition("@")[0] + "@" + s) for i in has)
        ]
        if not gone:
            continue  # (it has another button there)
        free = (b for b in FOR_ZOOM if all(saved.owner(gamepad.REVIEW, f"{b}@{s}") is None for s in gone))
        button = next(free, "")
        if button:
            _bind(gamepad, saved, job, dict.fromkeys(gone, button))
        said.append(f"{gamepad.action_label(job)} is {'on ' + button if button else 'without a button'} now")
    return said


def _bind(gamepad: Any, saved: Any, action: str, on_side: dict[str, str]) -> None:
    """These buttons, all free there, for an action on each side of the card: one binding where it is the same."""
    if len(on_side) == 2 and len(set(on_side.values())) == 1:
        saved.add(gamepad.REVIEW, action, next(iter(on_side.values())))
        return
    for side, name in on_side.items():
        saved.add(gamepad.REVIEW, action, f"{name}@{side}")


@guard.safe(None)
def zoom_beside() -> None:
    if not padzoom.known():
        return  # (All Changes is off, or an update moved what it needs)

    def in_defaults(gamepad: Any) -> None:
        review = gamepad.DEFAULTS[gamepad.REVIEW]
        taken = [item for items in review.values() for item in items]
        for action, name in padzoom.BUTTONS.items():
            review.setdefault(action, [] if any(gamepad.overlaps(name, item) for item in taken) else [name])

    def in_saved(gamepad: Any, saved: Any) -> None:
        for said in _add_zoom(gamepad, saved):
            logger.info("controller: the D-pad zooms now, and %s", said)
        for action in padzoom.LABELS:
            has = saved.bindings[gamepad.REVIEW].get(action)
            logger.info("controller: %s: %s", padzoom.LABELS[action], ", ".join(has or ("no button",)))

    _change(ZOOM_KEY, in_defaults, in_saved)


def _zooming(gamepad: Any, saved: Any, side: str) -> list[str]:
    """The directions that zoom on this side of the card."""
    return [n for n in padzoom.DIRECTIONS if saved.action_for(gamepad.REVIEW, n, side) in padzoom.LABELS]


@guard.safe(None)
def zoom_again() -> None:
    """Once, for a D-pad on which scrolling had taken the zoom's place."""
    if not padzoom.known():
        return

    def in_saved(gamepad: Any, saved: Any) -> None:
        if all(len(_zooming(gamepad, saved, side)) == 2 for side in _sides(gamepad)):
            return
        for said in _add_zoom(gamepad, saved):
            logger.info("controller: the D-pad zooms again, and %s", said)
        for side in _sides(gamepad):
            logger.info("controller: on the %s %s zoom", side, _zooming(gamepad, saved, side) or "no directions")

    _change(ZOOM_AGAIN_KEY, lambda _gamepad: None, in_saved)


def _follow(gamepad: Any, meta: dict[str, Any], saved: Any) -> None:
    """Controls… is about to save: where scrolling has taken a direction from the zoom, that goes to the two that are
    left. A direction that was taken from it by hand, or given another job, stays so."""
    review, sides = gamepad.REVIEW, _sides(gamepad)
    before = gamepad.load_settings(meta)
    if any(saved.action_for(review, n, s) in SCROLLING for s in sides for n in _zooming(gamepad, before, s)):
        meta[MOVES_KEY] = True
    if not meta.get(MOVES_KEY):
        return
    done = True
    for side in sides:
        does = {n: saved.action_for(review, n, side) for n in padzoom.DIRECTIONS}
        pair = _zoom_pair(lambda name, does=does: does[name])
        if pair is None:
            done = False  # (scrolling is being moved: one of its buttons at a time)
        elif all(does[n] == "" or does[n] in padzoom.LABELS for n in pair):
            for name in pair:
                _take(gamepad, saved, name, side)
            for action, name in zip((padzoom.IN, padzoom.OUT), pair):
                _bind(gamepad, saved, action, {side: name})
    for action in padzoom.LABELS:
        _join(gamepad, saved.bindings[review].get(action, []))
    if done:
        meta.pop(MOVES_KEY, None)


def _join(gamepad: Any, items: list[str]) -> None:
    """A button bound for each side of the card is one binding for both."""
    for name in padzoom.DIRECTIONS:
        halves = [f"{name}@{side}" for side in _sides(gamepad)]
        if all(half in items for half in halves):
            items[:] = [i for i in items if i not in halves] + [name]


# --- Settings › Gestures › D-pad Scrolls With -------------------------------------------------------------------------


WAYS = {"upright": (ALONG, ACROSS), "sideways": (ACROSS, ALONG)}  # the two that scroll, the two that zoom


@guard.safe("own")
def way() -> str:
    """Which of WAYS the D-pad has while studying; "own": some other one. By the controller as it is held."""
    from kioku import gamepad

    pads = gamepad.instance()
    saved = pads.settings if pads is not None else gamepad.load_settings(gamepad._meta())
    for name, (scroll, zoom) in WAYS.items():
        wanted = dict(zip((*scroll, *zoom), (*SCROLLING, *padzoom.LABELS)))
        if all(saved.action_for(gamepad.REVIEW, n, s) == job for n, job in wanted.items() for s in _sides(gamepad)):
            return name
    return "own"


def arrange(name: str) -> dict[str, Any] | None:
    """All four directions, for both sides of the card. What was saved before (for `put_back`); None: nothing done."""
    import aqt

    from kioku import gamepad

    if name not in WAYS or not padzoom.known():
        return None
    saved = gamepad.load_settings(aqt.mw.pm.meta)
    before = saved.to_dict()
    scroll, zoom = WAYS[name]
    lost = _lost(gamepad, saved, dict.fromkeys(_sides(gamepad), padzoom.DIRECTIONS))
    for action, button in zip((*SCROLLING, *padzoom.LABELS), (*scroll, *zoom)):
        saved.add(gamepad.REVIEW, action, button)
    for said in _elsewhere(gamepad, saved, lost):
        logger.info("controller: %s", said)
    aqt.mw.pm.meta.pop(MOVES_KEY, None)
    _store(gamepad, saved)
    return before


def put_back(before: dict[str, Any]) -> None:
    from kioku import gamepad

    _store(gamepad, gamepad.Settings.from_dict(before))


def _store(gamepad: Any, saved: Any) -> None:
    import aqt

    gamepad.save_settings(aqt.mw.pm, saved)
    pads = gamepad.instance()
    if pads is not None:
        pads.reload()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(swap_menu_buttons)
    gui_hooks.main_window_did_init.append(scroll_upright)
    gui_hooks.main_window_did_init.append(undo_everywhere)
    gui_hooks.main_window_did_init.append(zoom_beside)
    gui_hooks.main_window_did_init.append(zoom_again)

    from kioku import gamepad

    @patch.around(gamepad.ControlsDialog, "save")
    def save(plain: Any, self: Any) -> None:
        if on("enabled") and padzoom.known():
            guard.safe(None)(_follow)(gamepad, self.pm.meta, self.settings)
        plain(self)
