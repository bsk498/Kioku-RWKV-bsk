"""Where Anki keeps what its own rows in Preferences set, for an Undo from outside (undo.py).

What is the collection's, Preferences saves in one operation as it closes, which Anki's Undo knows. What is the
profile's or the app's it doesn't: those rows are here, each with how its value is read and written.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from types import SimpleNamespace
from typing import Any, NamedTuple


class Value(NamedTuple):
    read: Callable[[], Any]
    write: Callable[[Any], None]
    asks: bool = False  # its control has something to say when it is changed: it is left out of an Undo


SAME = ("reduce_motion", "minimalist_mode", "spacebar_rates_card", "hide_top_bar", "hide_bottom_bar", "network_timeout")
NAMED = {
    "topBarComboBox": ("top_bar_hide_mode", "set_top_bar_hide_mode"),
    "bottomBarComboBox": ("bottom_bar_hide_mode", "set_bottom_bar_hide_mode"),
    "check_for_updates": ("check_for_updates", "set_update_check"),
    "check_for_addon_updates": ("check_for_addon_updates", "set_check_for_addon_updates"),
}
IN_PROFILE = {"syncOnProgramOpen": "autoSync", "syncMedia": "syncMedia"}
MEDIA_MIN = 15  # as Preferences.update_network
KEYS = "preferences_answer_keys"  # the box with a field for each answer, which have no names of their own

Finder = Callable[[Any], Any]  # Preferences' form: this row's control in it, or None


def finder(w: Any) -> Finder | None:
    """How this control is found again in a Preferences made anew. None: it isn't one of Anki's."""
    form, name = getattr(w.window(), "form", None), w.objectName()
    if form is None:
        return None
    if name and getattr(form, name, None) is w:
        return lambda form: getattr(form, name, None)
    fields = _keys(form)
    if w not in fields:
        return None
    at = fields.index(w)
    return lambda form: next(iter(_keys(form)[at:]), None)


def _keys(form: Any) -> list[Any]:
    from aqt.qt import QLineEdit

    box = getattr(form, KEYS, None)
    return box.findChildren(QLineEdit) if box is not None else []


def of(name: str, w: Any) -> Value | None:
    """The value of this row of Preferences, if it isn't the collection's."""
    import aqt

    pm = aqt.mw.pm
    if name in SAME or name in NAMED:
        get, put = NAMED.get(name, (name, f"set_{name}"))
        return _saved(getattr(pm, get), getattr(pm, put))
    if name in IN_PROFILE:
        key = IN_PROFILE[name]
        return _saved(lambda: bool(pm.profile.get(key, True)), lambda v: pm.profile.update({key: v}))
    if name == "autoSyncMedia":
        return _saved(
            lambda: pm.periodic_sync_media_minutes() != 0,
            lambda v: pm.set_periodic_sync_media_minutes(MEDIA_MIN if v else 0),
        )
    if name == "custom_sync_url":
        return _saved(lambda: pm.custom_sync_url() or "", pm.set_custom_sync_url)
    if name == "lang":  # (asks for a new start)
        return _saved(_language, lambda at: pm.setLang(_languages()[at]))._replace(asks=True)
    if not name:
        ease = _keys(w.window().form).index(w) + 1
        return _saved(lambda: pm.get_answer_key(ease) or "", partial(pm.set_answer_key, ease))
    return None


def _languages() -> list[str]:
    import anki.lang

    return [code for _name, code in anki.lang.langs]


def _language() -> int:
    import aqt
    from aqt.preferences import Preferences

    return Preferences.current_lang_index(aqt.mw)  # type: ignore[arg-type]  (it asks anki.lang alone)


def _saved(read: Callable[[], Any], write: Callable[[Any], Any]) -> Value:
    def put(v: Any) -> None:
        import aqt

        from . import prefskeep

        write(v)
        aqt.mw.pm.save()
        prefskeep.drop()  # (the one kept for the next opening shows, and would save, the other value)

    return Value(read, put)


# --- a control, whatever its kind -----------------------------------------------------------------------------------


def shown(control: Any) -> Any:
    for name in ("isChecked", "value", "currentIndex", "text"):
        read = getattr(control, name, None)
        if read is not None:
            return read()
    return None


def show(control: Any, value: Any, quiet: bool = True) -> None:
    """quiet: what listens to the control isn't told."""
    blocked = control.blockSignals(True) if quiet else None
    for name in ("setChecked", "setValue", "setCurrentIndex", "setText"):
        write = getattr(control, name, None)
        if write is not None:
            write(value)
            break
    if quiet:
        control.blockSignals(blocked)


# --- the collection's -----------------------------------------------------------------------------------------------


class _Told:
    """In the place of Preferences' form: what Anki would fill in, by the names of the controls."""

    def __init__(self) -> None:
        from aqt.qt import QPushButton

        self.told: dict[str, Any] = {}
        self.url_schemes = QPushButton()  # (the one button that Anki connects on the way)

    def __getattr__(self, name: str) -> Any:
        def tell(value: Any) -> None:
            self.told[name] = value

        return SimpleNamespace(setChecked=tell, setValue=tell, setCurrentIndex=tell, setText=tell)


def _filled(preferences: Any) -> tuple[Any, dict[str, Any]]:
    """Anki's own filling in of Preferences, for these values of the collection."""
    from aqt.preferences import Preferences

    col = SimpleNamespace(get_preferences=lambda: preferences)
    now = SimpleNamespace(mw=SimpleNamespace(col=col), form=_Told())
    Preferences.setup_collection(now)  # type: ignore[arg-type]
    return now, now.form.told


_names: set[str] = set()


def of_the_collection() -> set[str]:
    """The rows that Anki keeps in the collection."""
    import aqt

    if not _names:
        _names.update(_filled(aqt.mw.col.get_preferences())[1])
    return _names


def read_again(prefs: Any) -> None:
    """An open Preferences shows what the collection has now, but for what a finger has changed in it since it opened.
    Closing, it saves only what differs from there."""
    _, had = _filled(prefs.old_prefs)
    now, has = _filled(prefs.mw.col.get_preferences())
    for name, value in has.items():
        control = getattr(prefs.form, name, None)
        if value != had.get(name) and shown(control) == had.get(name):
            show(control, value, quiet=False)
    prefs.prefs, prefs.old_prefs = now.prefs, now.old_prefs
