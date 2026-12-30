"""The app's Home Screen icon: Kioku's own, or Anki's logo (`app_icon`; Preferences › Look).

patch_ipa.py puts the others into the IPA as alternate icons (their pictures beside Kioku's, their names under
CFBundleAlternateIcons in Info.plist). Choosing one asks iOS to switch, which it confirms with a message of its own.
Nothing runs unless the choice changes, but for one look after the start: a choice made before a reinstall comes back.

iOS picks between an icon's light, dark and tinted picture by itself only from an asset catalogue, which only Xcode can
make, so each is an icon of its own to choose.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import value

logger = logging.getLogger(__name__)

CHOICES = {
    "kioku": "Kioku",
    "kioku_dark": "Kioku, Dark",
    "kioku_tinted": "Kioku, Tinted",
    "anki": "Anki",
    "anki_dark": "Anki, Dark",
    "anki_tinted": "Anki, Tinted",
}
NAMES = {  # as patch_ipa.py names them
    "anki": "Anki",
    "anki_dark": "AnkiDark",
    "anki_tinted": "AnkiTinted",
    "kioku_dark": "KiokuDark",
    "kioku_tinted": "KiokuTinted",
}
FILES = {key: ("AnkiIcon" if key == "anki" else name + "Icon") for key, name in NAMES.items()}


def picture(choice: str) -> str:
    """The largest of the icon's files at the top of the app; "" for Kioku's own (drawn)."""
    return f"{FILES[choice]}60x60@3x.png" if choice in FILES else ""


def _app() -> Any:
    from rubicon.objc import ObjCClass

    return ObjCClass("UIApplication").sharedApplication


def available() -> bool:
    """Whether this IPA carries the Anki icon (patched with its images)."""
    if sys.platform != "ios":
        return False
    try:
        from rubicon.objc import ObjCClass

        info = ObjCClass("NSBundle").mainBundle.infoDictionary
        icons = info.objectForKey_("CFBundleIcons")
        alternates = icons.objectForKey_("CFBundleAlternateIcons") if icons is not None else None
        return alternates is not None and alternates.objectForKey_(NAMES["anki"]) is not None
    except Exception:
        logger.exception("alternate icons")
        return False


def current() -> str:
    try:
        name = _app().alternateIconName  # (rubicon gives the property or its method)
        name = name() if callable(name) else name
    except Exception:
        return "kioku"
    return next((choice for choice, known in NAMES.items() if name is not None and str(name) == known), "kioku")


def apply() -> None:
    """Switch to the chosen icon if the Home Screen shows another."""
    want = value("app_icon")
    if want not in CHOICES or not available() or want == current():
        return
    try:
        from rubicon.objc import at

        app = _app()
        if not app.supportsAlternateIcons:
            return
        name = at(NAMES[want]) if want in NAMES else None
        try:
            app.setAlternateIconName(name, completionHandler=None)
        except TypeError:
            app.setAlternateIconName_completionHandler_(name, None)
    except Exception:
        logger.exception("switching the app icon")


def _later() -> None:
    import aqt

    aqt.mw.progress.single_shot(2000, apply, False)  # (so that iOS can show its message)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_later)
