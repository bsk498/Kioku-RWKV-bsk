"""Preferences kept built after it closes, and shown again at the next opening (`keep_prefs`).

Anki builds Preferences anew at every opening: its own pages, Kioku's Advanced, the kit's and their style sheet. That is
the slowest step of moving around the app (87 ms offscreen, several times that on the phone; a menu takes 1 ms).

The one built last is kept, hidden, and Anki's dialog manager is handed it again as long as what it shows can't have
changed since it saved: no settings of the kit saved since (config.revision), no change of theme, no sync, no operation
that changed the collection's config, the same profile and collection, and KEEP_S at most since it closed. Anything else
drops it, and the next opening builds a new one. Preferences saves every value as it closes, so a kept one shows exactly
what is stored.

While it is kept, its Labs page is not cleaned up (dropping it does that), and Kioku's Advanced › Background doesn't ask
iOS for its status every second. Reopened, Advanced's server, gamepad and background lines are read again and the list
goes back to its top.
"""

from __future__ import annotations

import logging
import time
from typing import Any, NamedTuple

from .. import config
from ..core import patch
from . import unseen

logger = logging.getLogger(__name__)

KEEP_S = 15 * 60  # the safety net


class Kept(NamedTuple):
    prefs: Any
    closed: float  # (monotonic)
    revision: int  # the kit's settings then
    profile: str | None


class _State:
    kept: Kept | None = None
    changes = 0  # goes up when Anki's own settings may have changed from outside (`changed`)


_s = _State()


def _shape() -> tuple[bool, ...]:
    """The switches that decide how Preferences is made: another setting of them, another Preferences. So is one made
    of widgets because the web page wasn't up yet, once that is."""
    from . import webprefs

    return (*(config.on(k) for k in ("one_list", "tidy_prefs", "web_settings")), webprefs.ready())


def _profile() -> str | None:
    import aqt

    return getattr(getattr(aqt.mw, "pm", None), "name", None)


# --- a Preferences is made, and closes -----------------------------------------------------------------------------


def prepare(prefs: Any) -> None:
    """A new Preferences."""
    prefs._kc_shape = _shape()
    hold_web(prefs)


def hold_web(prefs: Any) -> None:
    """Its Labs page's clean-up waits until it is dropped. (Called again once that page is made: unseen.Labs)"""
    web = getattr(prefs, "web", None)
    real = getattr(web, "cleanup", None)
    if web is None or real is None or getattr(prefs, "_kc_web_cleanup", None) is not None:
        return
    prefs._kc_web_cleanup = real

    def cleanup() -> None:
        if not config.on("keep_prefs"):
            real()

    try:
        web.cleanup = cleanup
    except Exception:
        prefs._kc_web_cleanup = None


def keep(prefs: Any) -> bool:
    """Preferences closed: kept for the next opening (True), or to be deleted."""
    if (
        not config.on("keep_prefs")
        or getattr(prefs, "_kc_changes", _s.changes) != _s.changes
        or getattr(prefs, "_kc_shape", _shape()) != _shape()
    ):
        _really_clean(prefs)
        return False
    if _s.kept is not None and _s.kept.prefs is not prefs:
        _free(_s.kept.prefs)
    _s.kept = Kept(prefs, time.monotonic(), config.revision, _profile())
    timer = _status_timer(prefs)
    if timer is not None:
        timer.stop()
    return True


def _status_timer(prefs: Any) -> Any:
    return getattr(getattr(unseen.advanced(prefs), "background", None), "timer", None)


def _really_clean(prefs: Any) -> None:
    real = getattr(prefs, "_kc_web_cleanup", None)
    if real is not None:
        prefs._kc_web_cleanup = None
        try:
            real()
        except Exception:
            logger.exception("Preferences' Labs page")


# --- dropped -------------------------------------------------------------------------------------------------------


def _free(prefs: Any, now: bool = False) -> None:
    from . import webprefs

    _really_clean(prefs)
    webprefs.release(prefs)
    try:
        if now:
            from PyQt6 import sip

            prefs.hide()
            sip.delete(prefs)
        else:
            prefs.deleteLater()
    except RuntimeError:  # gone already
        pass
    except Exception:
        logger.exception("dropping the kept Preferences")
        try:
            prefs.deleteLater()
        except RuntimeError:
            pass


def drop(*_args: Any, now: bool = False, **_kwargs: Any) -> None:
    """Something it shows may have changed: the next opening builds a new one."""
    old, _s.kept = _s.kept, None
    if old is not None:
        _free(old.prefs, now)


def changed(*_args: Any, **_kwargs: Any) -> None:
    """A sync, another collection, an operation that changed the config. One open at the time isn't kept as it closes
    either: its fields have the values from before, and a change made in it later would save those over the newer
    ones."""
    _s.changes += 1
    drop()


def _op_changed(changes: Any, _handler: Any = None) -> None:
    """(answering a card changes cards and the queues, not the config)"""
    if getattr(changes, "config", True):
        changed()


# --- shown again ---------------------------------------------------------------------------------------------------


def kept() -> Any:
    return None if _s.kept is None else _s.kept.prefs


def take() -> Any:
    """The kept Preferences if it can be shown again as it is, else None (and it is dropped)."""
    old = _s.kept
    if old is None:
        return None
    if not _fine(old):
        drop()
        return None
    _s.kept = None
    return old.prefs


def _fine(old: Kept) -> bool:
    import aqt

    mw = aqt.mw
    try:
        old.prefs.isVisible()
    except RuntimeError:  # deleted under it
        return False
    return (
        config.on("keep_prefs")
        and time.monotonic() - old.closed < KEEP_S
        and old.revision == config.revision
        and getattr(mw, "col", None) is not None
        and old.profile == _profile()
        and getattr(old.prefs, "mw", None) is mw
    )


def reopen(prefs: Any) -> None:
    """Shown again: at the top of its list, Advanced's live lines read again."""
    nav = getattr(prefs, "kioku_nav", None)
    if nav is not None:
        try:
            _to_top(nav)
        except Exception:
            logger.exception("Preferences' list")
        from . import webprefs

        webprefs.reopened(nav)
    tab = unseen.advanced(prefs)
    for name in ("server", "gamepad", "background"):
        refresh = getattr(getattr(tab, name, None), "_refresh", None)
        if refresh is not None:
            try:
                refresh()
            except Exception:
                logger.exception("Advanced › %s", name)
    timer = _status_timer(prefs)
    if timer is not None:
        timer.start(1000)
    prefs.show()
    prefs.raise_()
    prefs.activateWindow()


def _to_top(nav: Any) -> None:
    from . import tabpages
    from .warm import Warm

    nav.stack.clear()
    nav.tabs.setCurrentIndex(0)
    if nav.data:
        return
    if nav.search is not None and nav.search.field.text():
        nav.search.field.clear()
        nav.search.show()
    tabpages.restore_scroll(nav.tabs.widget(0), 0)
    if nav.warm is not None and not nav.warm.whole:  # closed before its pages were ready
        nav.warm = Warm(nav)


# --- hooked in -----------------------------------------------------------------------------------------------------


def _patch_theme() -> None:
    """The kept Preferences goes before a change of theme, not at the event loop's next turn: Qt restyles every widget
    at once, hidden ones too, which took 0.7 s offscreen with one hidden Preferences."""
    from aqt.theme import ThemeManager

    @patch.around(ThemeManager, "apply_style")
    def apply_style(plain: Any, self: Any) -> None:
        if _s.kept is not None:
            try:
                import aqt

                change = (
                    self._determine_night_mode() != self.night_mode
                    or aqt.mw.pm.get_widget_style() != self._current_widget_style
                )
            except Exception:
                change = True
            if change:
                drop(now=True)
        plain(self)


def install() -> None:
    import aqt
    from aqt import gui_hooks

    slot = getattr(aqt.dialogs, "_dialogs", {}).get("Preferences")
    # (what makes the window is an entry in the dialog manager's list, not a function patch.around can reach)
    if slot is None or getattr(slot[0], "_kc_keep", False):
        return
    create = slot[0]

    def creator(*args: Any, **kwargs: Any) -> Any:
        prefs = take()
        if prefs is not None:
            try:
                reopen(prefs)
                return prefs
            except Exception:
                logger.exception("showing the kept Preferences again")
                drop()
        before = _s.changes
        prefs = create(*args, **kwargs)
        prefs._kc_changes = before
        return prefs

    creator._kc_keep = True  # type: ignore[attr-defined]
    slot[0] = creator
    _patch_theme()
    for hook, fn in (
        ("sync_will_start", drop),
        ("sync_did_finish", changed),
        ("theme_did_change", drop),
        ("profile_will_close", drop),
        ("collection_did_load", changed),
        ("operation_did_execute", _op_changed),
    ):
        h = getattr(gui_hooks, hook, None)
        if h is not None:
            h.append(fn)
