"""Undo for settings, in one order with Anki's own (the controller's Undo asks here: input/padundo.py).

Anki's Undo takes back what was done to the collection: a card, a deck, a note. It knows nothing of a setting. Here are
the settings a finger has changed since the start, each with the way back, and `take_back` undoes the newest, unless
something of Anki's came after it.

`remember` is called before such a setting is saved. What the kit saves by itself (records, the shade that goes with
light and dark) isn't remembered. The same row again within two seconds is one change: a stepper tapped five times, a
color looked for.

Anki tells after each operation what its Undo would take back next, though not when that was done. So the order is kept
here, with a `Step` in it for each operation of Anki's. A card answered and Preferences closed have theirs before Anki
has saved them (`_begins`).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from typing import Any

from ..config import save, settings
from ..core import guard, patch
from ..core.clock import now
from . import ankivalues
from .apply import TONE, apply_change

logger = logging.getLogger(__name__)

MANY = 60
SOON_S = 2.0
FALLBACK = "Setting"
MERGED_S = 60  # Anki makes one step of the edits of a note, for this long after the first
BUSY_S = 4.0  # what was begun isn't waited for any longer, once Anki has done nothing at all for this long
OFF_S = 10.0  # a control that is off is asked again for this long


@dataclass
class Change:
    name: str
    back: Callable[[], Any]
    left: Callable[[], bool]  # whether there is anything to take back (its window may be gone, or it is as it was)
    key: Any
    at: float
    typing: bool = False  # in a text field, which still has the focus
    tried: float = 0.0  # when Undo first found its control off


@dataclass(eq=False)
class Step:
    """An operation of Anki's."""

    at: float  # (one that Anki is still saving: by _idle)
    note: Any = None  # the note whose edit it is


class Gone(Exception):
    """A change that can't be taken back any more: what it was made on isn't there."""


class Off(Exception):
    """A change that can't be taken back now: its control is off for the moment (Kioku's server starts again)."""


@dataclass
class _State:
    order: list[Change | Step] = field(default_factory=list)
    name: str = ""  # what the row under the finger is called
    label: str = ""  # what Anki's Undo would take back next; "": nothing
    label_then: str = ""  # as the last operation ended
    deck: Any = None  # the deck in use as it was last chosen
    undone: bool = False  # the operation that is ending was an Undo
    taken: list[float] = field(default_factory=list)  # Undos of Anki's under way (by _idle): their steps have left
    begun: list[Step] = field(default_factory=list)  # what Anki is still saving: a card answered, Preferences
    busy: float | None = None  # since when Anki is at something
    busy_s: float = 0.0  # how long it was before
    quiet: bool = False  # something is being taken back: that is no new change


_s = _State()


# --- what a finger changes ------------------------------------------------------------------------------------------


@contextmanager
def called(name: str) -> Iterator[None]:
    """What is changed meanwhile goes by this name (a row's text)."""
    before, _s.name = _s.name, name.rstrip("… ")
    try:
        yield
    finally:
        _s.name = before


def add(name: str, back: Callable[[], Any], left: Callable[[], bool], key: Any, typing: bool = False) -> None:
    if _s.quiet:
        return
    last = _s.order[-1] if _s.order else None
    if isinstance(last, Change) and last.key == key and (last.typing or now() - last.at < SOON_S):
        last.at, last.typing = now(), typing  # (back to before the first)
        return
    _s.order.append(Change(name or _s.name or FALLBACK, back, left, key, now(), typing))
    del _s.order[:-MANY]


def remember(keys: Iterable[str], name: str = "", also: Callable[[], Any] | None = None) -> None:
    """These settings of the kit are about to be saved anew. also: what else has to go back with them."""
    from ..bars import darkmode, tone

    had = settings()
    old = {k: had.get(k) for k in keys}
    look = darkmode.look() if TONE & old.keys() else None  # (the shade turns the theme)

    def left() -> bool:
        s = settings()
        return any(s.get(k) != v for k, v in old.items())

    def back() -> None:
        save(old)
        if also is not None:
            also()
        with tone.going_back(look) if look is not None else nullcontext():
            _show(set(old))

    add(name, back, left, frozenset(old))


def change(values: dict[str, Any], name: str = "") -> None:
    """A finger's change outside Settings: remembered, saved, visible."""
    remember(values, name)
    save(values)
    apply_change(set(values))


def act(w: Any, what: str, v: Any) -> None:
    """webreader.act, remembered where it is a control of Anki's or Kioku's own. (The kit's rows remember what they
    save.)"""
    from aqt.qt import QCheckBox, QComboBox, QLineEdit, QSpinBox

    from ..bars import darkmode
    from . import webreader

    read: Callable[[Any], Any]
    if what == "set" and isinstance(w, QCheckBox):
        read = QCheckBox.isChecked
    elif what == "set" and isinstance(w, QSpinBox):
        read = QSpinBox.value
    elif what == "pick" and isinstance(w, QComboBox):
        read = QComboBox.currentIndex
    elif what == "text" and isinstance(w, QLineEdit):
        read = QLineEdit.text
    else:
        last = _s.order[-1] if _s.order else None
        if what == "done" and isinstance(last, Change) and last.key == id(w):
            last.typing = False
        webreader.act(w, what, v)
        return
    was, look = read(w), darkmode.look()
    webreader.act(w, what, v)
    if darkmode.look().theme != look.theme:  # (Anki's Theme: that can go back from anywhere)
        darkmode.remember(look, _s.name)
    elif read(w) != was:
        add("", *_of_a_control(w, what, was, read), id(w), what == "text")


def _of_a_control(
    w: Any, what: str, was: Any, read: Callable[[Any], Any]
) -> tuple[Callable[[], Any], Callable[[], bool]]:
    """The way back of a control in Preferences, and whether there is anything to take back. With Settings open it is
    the control itself, or the one in its place if Preferences was made anew since. Closed, it goes by where Anki keeps
    the value: in the collection (its own Undo has it), in the profile (put back there), or nowhere it tells (Kioku's
    own rows, which save as they are touched)."""
    from . import webreader

    find = ankivalues.finder(w)  # (None: not one of Anki's)
    stored = ankivalues.of(w.objectName(), w) if find is not None else None
    collections = find is not None and w.objectName() in ankivalues.of_the_collection()

    def there() -> Any:
        try:
            if w.window().isVisible():
                return w
        except RuntimeError:  # Preferences was made anew since
            pass
        return next((c for c in (find(nav.prefs.form) for nav in shown()) if c is not None), None) if find else None

    def back() -> None:
        control = there()
        if stored is not None and (control is None or stored.asks):
            stored.write(was)
            if control is not None:
                ankivalues.show(control, was)
            return
        control = control or w
        if not control.isEnabled():
            raise Off
        webreader.act(control, what, was)
        if what == "text":  # (Kioku's rows save as the finger leaves the field)
            webreader.act(control, "done", None)

    def left() -> bool:
        control = there()
        if stored is not None and (control is None or stored.asks):
            return bool(stored.read() != was)
        if control is None and collections:
            return False
        try:
            changed = bool(read(control or w) != was)
        except RuntimeError:
            raise Gone from None
        if changed and control is None and find is not None:  # (One-Way Sync Next Time: done as Settings closed)
            raise Gone
        return changed

    return back, left


# --- taken back -----------------------------------------------------------------------------------------------------


def _left(one: Change) -> bool:
    try:
        return one.left()
    except RuntimeError:  # its control is gone
        return False


def newest() -> Change | None:
    """The change that Undo would take back now. None: it is Anki's turn."""
    _given_up()
    while _s.order:
        last = _s.order[-1]
        if isinstance(last, Step):
            if _s.label or last in _s.begun:
                return None
        elif _left(last):
            return last
        _s.order.pop()  # (it is as it was, or Anki's list was emptied since: a sync)
    return None


def take_back() -> str:
    """Undo the newest change: what to say, or "" if it is Anki's turn."""
    from aqt.utils import tr

    try:
        one = newest()
    except Gone:  # (nothing older in its place, either: that isn't what was asked for)
        return f"{_s.order.pop().name} can't be undone any more"  # type: ignore[union-attr]
    if one is None:
        return ""
    _s.order.pop()
    _s.quiet = True
    try:
        one.back()
    except Off:
        one.tried = one.tried or now()
        if now() - one.tried > OFF_S:
            return f"{one.name} can't be undone any more"
        _s.order.append(one)
        return f"{one.name} can't be undone just now"
    except Exception:
        logger.exception("taking back %s", one.name)
    finally:
        _s.quiet = False
    _drawn_again()
    return str(tr.undo_action_undone(action=one.name))


def anki_takes() -> bool:
    """Anki's Undo is about to run: its step leaves the order now, so that a second press before it has ended goes on
    from there. False: it has nothing left but what it is taking back already."""
    _given_up()
    if _s.order and isinstance(_s.order[-1], Step):
        _s.order.pop()
        _s.taken.append(_idle())
        return True
    return not _s.taken


def anki_can() -> bool:
    return bool(_s.label or (_s.order and _s.order[-1] in _s.begun))


def look_again() -> None:
    """What Anki's Undo would take back, asked anew: an add-on that saves in Anki's old way empties its list and says
    nothing. Not while Anki is at something, which would be waited for."""
    import aqt

    if not getattr(aqt.mw, "_background_op_count", 0):
        aqt.mw.update_undo_actions()
        _s.label_then = _s.label


def _begins() -> None:
    """Anki is about to save something that Undo is to count from now on: its step is in the order already as that
    ends (_did)."""
    step = Step(_idle())
    _s.order.append(step)
    del _s.order[:-MANY]
    _s.begun.append(step)


def _idle() -> float:
    """A clock that stands still while Anki is at something: an answer behind a long search is still to come."""
    return (now() if _s.busy is None else _s.busy) - _s.busy_s


def _blocks() -> None:
    _s.busy = now()


def _blocked() -> None:
    if _s.busy is not None:
        _s.busy_s += now() - _s.busy
        _s.busy = None


def _given_up() -> None:
    """What was begun and never ended: a card that wasn't answered after all, an Undo that found nothing."""
    at = _idle()
    _s.taken = [one for one in _s.taken if at - one < BUSY_S]
    for step in [one for one in _s.begun if at - one.at >= BUSY_S]:
        _s.begun.remove(step)
        if step in _s.order:
            _s.order.remove(step)


def _drawn_again() -> None:
    for nav in shown():
        if nav.web is not None:
            nav.web.soon.start()


def shown() -> list[Any]:
    """The Preferences on the screen (none or one)."""
    from aqt.qt import QApplication

    return [w.kioku_nav for w in QApplication.topLevelWidgets() if hasattr(w, "kioku_nav") and w.isVisible()]


def _show(keys: set[str]) -> None:
    """Wherever they are used, and on their rows if Settings is open."""
    navs = [nav for nav in shown() if nav.phone is not None]
    if not navs:
        apply_change(keys)
    for nav in navs:
        nav.phone.show(keys)
        pages = getattr(nav.remaining_time, "pages", None)
        if pages is not None:
            pages.refresh()


# --- what Anki does meanwhile ---------------------------------------------------------------------------------------


@guard.safe(None)
def _state(info: Any) -> None:
    _s.label = str(info.undo_text) if info.can_undo else ""


@guard.safe(None)
def _undid(_out: Any) -> None:
    _s.undone = True


@guard.safe(None)
def _did(changes: Any, handler: Any = None) -> None:
    """An operation has ended (Anki has said by now what its Undo would take back next)."""
    then, _s.label_then = _s.label_then, _s.label
    _given_up()
    if _s.undone:
        _s.undone = False
        last = next((one for one in reversed(_s.order) if isinstance(one, Step)), None)
        if _s.taken:
            _s.taken.pop(0)
        elif last is not None:
            _s.order.remove(last)
    elif _s.label and (_s.label != then or _another(changes, handler)):
        if _s.begun:
            _s.begun.pop(0)
        else:
            _s.order.append(Step(now(), _note(changes, handler)))
            del _s.order[:-MANY]
    if _named("browsing_select_deck"):
        _s.deck = _deck()
    if getattr(changes, "config", False):  # (an Undo, or a window over Settings: RWKV's Setup sets some of them)
        for nav in shown():  # (its page would show, and save, the values from before)
            ankivalues.read_again(nav.prefs)
        _drawn_again()


def _named(name: str) -> bool:
    """Would Anki's Undo take back a step of this name (Anki's, in its translations)?"""
    from aqt.utils import tr

    return str(getattr(tr, name)()) in _s.label


def _deck() -> Any:
    import aqt

    return aqt.mw.col.decks.get_current_id()


KINDS = ("card", "note", "deck", "tag", "notetype", "deck_config", "config")


def _found(changes: Any) -> set[str]:
    return {k for k in KINDS if getattr(changes, k, False)}


def _note(changes: Any, handler: Any) -> Any:
    """The note that an editor has saved (it does at every pause in the typing)."""
    return getattr(getattr(handler, "note", None), "id", None) if _found(changes) == {"note"} else None


def _another(changes: Any, handler: Any) -> bool:
    """With the same name for Undo as before: whether this was one more of those (a second card answered). Not if Undo
    doesn't know it (a deck or a tag folded, a setting of the collection, everything drawn again), nor if Anki has made
    it one with the last (the same note edited on)."""
    found = _found(changes)
    if found == {"config"}:  # Preferences closed once more, or another deck opened; else a list folded
        if _named("browsing_select_deck"):
            return bool(_deck() != _s.deck)
        return handler is None and _named("preferences_preferences")
    if not found - {"config"} or len(found) == len(KINDS) or (found <= {"deck", "tag"} and handler is not None):
        return False
    note, last = _note(changes, handler), next((one for one in reversed(_s.order) if isinstance(one, Step)), None)
    if note is not None and last is not None and last.note == note and now() - last.at < MERGED_S:
        _s.order.remove(last)  # (the step is as new as what was typed last)
        _s.order.append(last)
        return False
    return True


def _answers(ease: Any, _reviewer: Any, _card: Any) -> Any:
    if ease[0]:
        _begins()
    return ease


def forget(*_args: Any) -> None:
    global _s
    _s = _State()


def install() -> None:
    import aqt.preferences
    from aqt import gui_hooks

    # (the hooks first: an update that moves set_preferences costs the early step of Preferences alone)
    gui_hooks.undo_state_did_change.append(_state)
    gui_hooks.state_did_undo.append(_undid)
    gui_hooks.operation_did_execute.append(_did)
    gui_hooks.reviewer_will_answer_card.append(_answers)
    gui_hooks.profile_will_close.append(forget)
    gui_hooks.backend_will_block.append(_blocks)
    gui_hooks.backend_did_block.append(_blocked)

    @patch.around(aqt.preferences, "set_preferences")
    def saves(plain: Any, *, parent: Any, preferences: Any) -> Any:
        """Preferences was closed with a change in it. (The timebox's length is stored already: no step of Anki's.)"""
        mw = aqt.mw
        if getattr(mw, "_background_op_count", 0) or preferences != mw.col.get_preferences():
            _begins()
        return plain(parent=parent, preferences=preferences)
