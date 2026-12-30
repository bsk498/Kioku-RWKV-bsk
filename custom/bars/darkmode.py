"""Dark Mode's switch in the review's ⋯ menu.

On: Anki's theme is remembered (`light_before`) and becomes Dark. Off: back to what was remembered, else Light.

The main screen turns at once: the card and the bars are web pages, a script each, and the strip behind the clock.
Qt's restyle of every widget is most of a theme change's time and nothing of it shows there, so it follows a moment
later, once iOS has shown the pages.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, NamedTuple

from ..config import save, settings, value
from ..core.state import is_night

logger = logging.getLogger(__name__)

SETTLE_MS = 120  # from the pages' turn to Qt's part
_pending: list[tuple[Any, Callable[[], None]]] = []  # (timer, Qt's part), while one waits


def show_first(night: bool) -> None:
    """What the main screen shows, light or dark now; Anki's theme stays as it is until Qt's part."""
    import aqt
    from aqt.theme import theme_manager

    from . import pagecolour, strip

    before = theme_manager.night_mode
    theme_manager.night_mode = night
    try:
        pagecolour.turning()
        for name in ("web", "toolbarWeb", "bottomWeb"):
            web = getattr(aqt.mw, name, None)
            if web is None or not web.isVisible():
                continue
            try:
                web.on_theme_did_change()
            except Exception:
                logger.exception("turning a page %s first", "dark" if night else "light")
        strip.turn_first()
    finally:
        theme_manager.night_mode = before


def _then(work: Callable[[], None]) -> None:
    """Qt's part of the change, once the pages have been drawn."""
    from aqt.qt import QTimer

    finish_pending()
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(finish_pending)
    _pending.append((timer, work))
    timer.start(SETTLE_MS)


def finish_pending() -> None:
    """Qt's part, if one still waits: now (its time has come, or the switch was tapped again)."""
    if not _pending:
        return
    timer, work = _pending.pop()
    timer.stop()
    try:
        work()
    except Exception:
        logger.exception("Dark Mode: Qt's part")


def set_dark(dark: bool, by_hand: bool = True) -> None:
    """by_hand: a change of its own, for Undo. (Not where the shade between light and dark has passed the middle.)"""
    import aqt
    from aqt.theme import Theme, theme_manager

    from . import covers

    finish_pending()
    mw = aqt.mw
    if dark and is_night():
        return
    if by_hand:
        remember(look())
    if dark:
        save({"light_before": {"theme": int(mw.pm.theme().value)}})
        with covers.fading():
            show_first(True)
        _then(lambda: mw.set_theme(Theme.DARK))
        return
    before = settings().get("light_before") or {}
    save({"light_before": None})  # restored now: nothing left to remember
    theme = Theme.FOLLOW_SYSTEM if before.get("theme") == Theme.FOLLOW_SYSTEM.value else Theme.LIGHT
    with covers.fading():
        show_first(False)

    def light() -> None:
        mw.set_theme(theme)
        if theme_manager.night_mode:  # following a phone that is itself dark
            mw.set_theme(Theme.LIGHT)

    _then(light)


# --- for Undo -----------------------------------------------------------------------------------------------------


class Look(NamedTuple):
    theme: int  # Anki's setting
    night: bool
    before: Any  # what the switch goes back to
    level: Any  # the shade between light and dark (tone.py), which a change of theme moves to its end
    held: float  # until when the sun waits, as it does after a change by hand (tone.py)


def look() -> Look:
    import aqt

    from . import tone

    finish_pending()  # (until then the theme is still the one before)
    return Look(int(aqt.mw.pm.theme().value), is_night(), value("light_before"), value("tone_level"), tone.held())


def remember(was: Look, name: str = "Dark Mode") -> None:
    """Light and dark are about to change, or just have."""
    from ..settings import undo
    from . import tone

    undo.add(name, lambda: _back(was), lambda: look()[:2] != was[:2] and not tone.sun_moved_on(was), "theme")


def put_back(was: Look) -> None:
    """To this theme, if it is another now."""
    if look()[:2] != was[:2]:
        _back(was)


def _back(was: Look) -> None:
    import aqt
    from aqt.theme import Theme

    from ..settings import undo
    from ..settings.apply import apply_change
    from . import covers, tone

    finish_pending()
    save({"light_before": was.before, "tone_level": was.level})
    tone.hold(was.held)
    with covers.fading():
        show_first(was.night)

    def then() -> None:
        with tone.own_turn():
            aqt.mw.set_theme(Theme(was.theme))
            apply_change({"tone_level"})  # (a turn that waits for the next card waits on)
        for nav in undo.shown():
            row = nav.prefs.form.theme
            blocked = row.blockSignals(True)  # (Anki sets the theme at a change of it)
            row.setCurrentIndex(was.theme)
            row.blockSignals(blocked)

    _then(then)
