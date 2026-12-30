"""The start guard: a build that keeps Kioku from starting runs without the kit.

A Kioku or Anki update can move something the kit patches. compat.py says so where it can be seen, and every feature
installs inside a try/except, but a crash in native code (Qt, WebKit, RWKV's engine) can't be caught: with automatic
updates (tools/kioku_update.py publishes each new Kioku RWKV build with the kit) the app would close at every start
until a fixed build comes. So:

- Every build has a key (`key`). Until a start with that key has finished (the profile open for SETTLE_MS, or left for
  another app before that), each start is counted in Documents/.kc-start.json, before Anki is imported.
- After MAX_UNFINISHED starts in a row that didn't finish, the next runs without the kit, Kioku as it comes, and asks
  whether to turn it on again at the following start. The question comes back at each start while it is off; a new build
  tries again by itself.
- Kioku's own "Start in Safe Mode" (the app icon's quick action, or KIOKU_SAFE_MODE=1) also starts without the kit, for
  that start only.

Once a build has started fine it is never counted again: an ordinary crash later on, or iOS ending the app while it
starts in the background, switches nothing off.

This runs before the rest of the kit and stands on nothing of it but where its files are.
"""

from __future__ import annotations

import json
import logging
import os
import platform
from typing import Any

from . import assets

logger = logging.getLogger(__name__)

STATE = ".kc-start.json"
KIOKU_REQUEST = ".kioku-safe-mode"  # kioku/safemode.py REQUEST (written by the icon's quick action)
SAFE_MODE = "Kioku was started in safe mode"
MAX_UNFINISHED = 2
SETTLE_MS = 5000  # as Kioku's own safemode counts it

_documents = ""
_state: dict[str, Any] = {}  # what STATE holds: key, unfinished, proven, off
_off = ""  # why the kit is off this start ("" = on)
_asked = False
_settled = False


# --- which build ----------------------------------------------------------------------------------------------------


def build_info() -> dict[str, Any]:
    """What patch_ipa.py wrote into this build (BUILD.json), and the kit's version."""
    from .. import VERSION

    info: dict[str, Any] = {}
    try:
        with open(os.path.join(assets.KIT, "BUILD.json"), encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):  # (the kit's folder by itself, as in the tests)
        pass
    info["kit_running"] = VERSION
    return info


def key() -> str:
    """This build on this system. When it was made is in it: two builds of one version aren't the same code. So is the
    system's version: an iOS update can break a build that started fine under the one before."""
    info = build_info()
    made = [str(info.get(k, "")) for k in ("bundle_version", "anki_hash", "kit_running", "built")]
    return "|".join([*made, platform.release()])


# --- the count ------------------------------------------------------------------------------------------------------


def documents_dir() -> str:
    """Kioku's Documents, where the kit keeps its small files."""
    try:
        import kioku_platform

        return kioku_platform.documents_dir()
    except Exception:
        return os.path.join(os.path.expanduser("~"), "Documents")


def _load() -> dict[str, Any]:
    try:
        with open(os.path.join(_documents, STATE), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save() -> None:
    if not _documents:
        return
    path = os.path.join(_documents, STATE)
    try:
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(_state, f)
        os.replace(path + ".tmp", path)
    except OSError:
        logger.exception("start guard: can't save %s", STATE)


def _kioku_safe_mode_asked() -> bool:
    if os.environ.get("KIOKU_SAFE_MODE") == "1":
        return True
    if os.path.exists(os.path.join(_documents, KIOKU_REQUEST)):
        return True
    try:
        import kioku_platform

        asked = getattr(kioku_platform, "safe_mode_requested", None)
        return bool(asked is not None and asked())
    except Exception:
        return False


def begin(documents: str | None = None) -> str:
    """At the start, before any feature installs: why the kit stays off this time, or "" to install it. Counts the start
    while the build is unproven."""
    global _documents, _state, _off
    _documents = documents if documents is not None else documents_dir()
    current = key()
    _state = _load()
    if _state.get("key") != current:
        previous = _state.get("key")
        _state = {"key": current, "unfinished": 0, "proven": False, "off": ""}
        if previous:
            logger.info("start guard: new build (%s, before %s)", current, previous)
    if _kioku_safe_mode_asked():
        _off = SAFE_MODE
        logger.warning("start guard: %s; the phone layout is off for this start", _off)
        return _off
    if _state.get("off"):
        _off = str(_state["off"])
        logger.warning("start guard: the phone layout is off (%s)", _off)
        return _off
    if not _state.get("proven"):
        unfinished = int(_state.get("unfinished") or 0)
        if unfinished >= MAX_UNFINISHED:
            info = build_info()
            _off = (
                f"Kioku didn't finish starting {unfinished} times in a row with this build "
                f"(Kioku {info.get('kioku', '?')} build {info.get('bundle_version', '?')}, "
                f"Anki {info.get('anki', '?')})"
            )
            _state.update(off=_off, unfinished=0)
            _save()
            logger.warning("start guard: %s; the phone layout is off", _off)
            return _off
        _state["unfinished"] = unfinished + 1
        _save()
    return ""


def settled() -> None:
    """The profile has been open for SETTLE_MS: this build starts fine."""
    global _settled
    if _settled or _off:
        return
    _settled = True
    if not _state.get("proven"):
        _state.update(proven=True, unfinished=0, off="")
        _save()
        logger.info("start guard: this build started fine (%s)", _state.get("key"))


def steady() -> bool:
    """This start is past the point where a crash would count against the build."""
    return _settled or not _documents


def turn_on_next_start() -> None:
    _state.update(off="", unfinished=0, proven=False)
    _save()


def status() -> str:
    if _off:
        return f"off this start: {_off}"
    if _state.get("proven"):
        return "this build has started fine"
    counted = _state.get("unfinished", 0)
    return f"first starts of this build: {counted} counted, off after {MAX_UNFINISHED} that don't finish"


# --- a start that has finished --------------------------------------------------------------------------------------


def _profile_opened() -> None:
    """Finished SETTLE_MS from now, or sooner if Kioku was in front and leaves it (the person switched away: the start
    went through; only a crash or a hang during the start counts).

    Not being in front yet says nothing: Qt runs Python's part of an ordinary start before UIKit calls the app active,
    so this start may have the worst still to come."""
    from aqt.qt import QGuiApplication, Qt, QTimer

    front = _app_active()
    QTimer.singleShot(SETTLE_MS, settled)
    app = QGuiApplication.instance()
    if app is not None:

        def changed(state: object) -> None:
            nonlocal front
            if state == Qt.ApplicationState.ApplicationActive:
                front = True
            elif front:
                settled()

        app.applicationStateChanged.connect(changed)


def _app_active() -> bool:
    try:
        from aqt.qt import QGuiApplication, Qt

        return QGuiApplication.applicationState() == Qt.ApplicationState.ApplicationActive
    except Exception:
        return True


# --- while the kit is off -------------------------------------------------------------------------------------------


def _ask() -> None:
    """Say that it is off, and offer it back."""
    global _asked
    if _asked or not _off or _off == SAFE_MODE:
        return
    _asked = True
    try:
        from aqt.qt import QMessageBox

        box = QMessageBox()
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle("Phone Layout")
        box.setText(
            "The phone layout is off for now.\n\n"
            f"{_off}. Kioku runs as it comes until the phone layout is turned on again or "
            "a newer build is installed. Your collection and settings are unchanged."
        )
        on = box.addButton("Turn On at Next Start", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Keep Off", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is on:
            turn_on_next_start()
            logger.info("start guard: turned on again for the next start")
    except Exception:
        logger.exception("start guard question")


def install(off: bool) -> None:
    """Counts this start as finished once it is, or asks, while the kit is off. Anki's hooks only: nothing else of the
    kit is installed then."""
    from aqt import gui_hooks

    if off:
        from aqt.qt import QTimer

        gui_hooks.main_window_did_init.append(lambda: QTimer.singleShot(800, _ask))
    else:
        gui_hooks.profile_did_open.append(_profile_opened)
