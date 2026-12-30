"""Remaining Time (the add-on) comes with the app, so that it needn't be installed.

patch_ipa.py puts its files beside the kit's (addons/rt_rwkv), compiled with the rest of the app. Before Anki loads the
add-ons they are copied to where add-ons are, when there is none there or an older one. It stays an add-on like any
other: its row and switch in Add-ons, its settings (meta.json) and what it has recorded (user_files) are kept. At every
other start two small files are read and compared.

Switched off or deleted in Add-ons it stays so, with later builds too (`rt_built_in`: the last one put there). Settings
› Remaining Time turns it on again.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import shutil
from typing import Any

from ..config import on, save, value
from ..core import assets, guard, patch
from ..core.start import after_backend

logger = logging.getLogger(__name__)

NAME = "rt_rwkv"
HERE = os.path.join(assets.KIT, "addons", NAME)
MANIFEST = "manifest.json"
NEW = ".kc-new"
RETIRED = "kioku_patch"  # an add-on that carried single files of the kit to apps that are gone by now


def _manifest(folder: str) -> dict[str, Any]:
    try:
        with open(os.path.join(folder, MANIFEST), encoding="utf-8") as f:
            got = json.load(f)
        return got if isinstance(got, dict) and isinstance(got.get("mod"), int) else {}
    except (OSError, ValueError):
        return {}


def here() -> bool:
    """This app has the add-on in it."""
    return os.path.exists(os.path.join(HERE, MANIFEST))


def _there(manager: Any) -> bool:
    return os.path.exists(os.path.join(manager.addonsFolder(NAME), "__init__.py"))


def _older(old: dict[str, Any], ours: dict[str, Any]) -> bool:
    """(build: patch_ipa's, of the files. The same number with other files is this app's version too)"""
    mod = old.get("mod", 0)
    return bool(mod < ours["mod"] or (mod == ours["mod"] and old.get("build") != ours.get("build")))


def _retire(manager: Any) -> None:
    folder = manager.addonsFolder(RETIRED)
    if _manifest(folder).get("package") == RETIRED:
        manager.deleteAddon(RETIRED)
        logger.info("%s taken out: everything in it is in the app", RETIRED)


@guard.safe(None)
def ensure(manager: Any) -> None:
    """Before the add-ons load."""
    _retire(manager)
    ours = _manifest(HERE)
    if not ours or not on("enabled"):
        return
    last = value("rt_built_in")
    if _there(manager):
        if _older(_manifest(manager.addonsFolder(NAME)), ours):
            _put(manager, ours)
    elif not last:  # (else it was deleted in Add-ons)
        _put(manager, ours)
    if last != ours["mod"]:
        save({"rt_built_in": ours["mod"]})


def _put(manager: Any, ours: dict[str, Any]) -> None:
    there = manager.addonsFolder(NAME)
    files = [
        os.path.relpath(os.path.join(folder, name), HERE) for folder, _dirs, names in os.walk(HERE) for name in names
    ]
    _copy_beside(there, files)
    # the manifest last: Kioku closed in the middle of this does it again at the next start
    for name in files:
        if name != MANIFEST:
            os.replace(os.path.join(there, name) + NEW, os.path.join(there, name))
    _clear(there, {*files, MANIFEST + NEW, "meta.json"})
    meta = manager.addonMeta(NAME)
    meta.update({k: ours[k] for k in ("name", "mod") if k in ours})
    manager.writeAddonMeta(NAME, meta)
    os.replace(os.path.join(there, MANIFEST) + NEW, os.path.join(there, MANIFEST))
    logger.info("Remaining Time %s put in place", ours["mod"])


def _copy_beside(there: str, files: list[str]) -> None:
    """Each beside its place first: with no storage left, the version there stays whole."""
    try:
        for name in files:
            path = os.path.join(there, name)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            shutil.copyfile(os.path.join(HERE, name), path + NEW)
    except OSError:
        for name in files:
            with contextlib.suppress(OSError):
                os.remove(os.path.join(there, name) + NEW)
        raise


def _clear(there: str, keep: set[str]) -> None:
    """What this version no longer has, but for what the add-on recorded."""
    for folder, dirs, names in os.walk(there):
        if folder == there and "user_files" in dirs:
            dirs.remove("user_files")
        for name in names:
            if os.path.relpath(os.path.join(folder, name), there) not in keep:
                os.remove(os.path.join(folder, name))


def turn_on() -> None:
    """On again from the next start, put back if it was deleted."""
    import aqt
    from aqt.utils import tooltip

    manager = aqt.mw.addonManager
    if not _there(manager):
        _put(manager, _manifest(HERE))
    if not manager.isEnabled(NAME):
        manager.toggleEnabled(NAME, True)
    tooltip("Remaining Time is on from the next start.")


def page(page: Any) -> None:
    """Settings › Remaining Time while it isn't running."""
    page.section().action("Turn On", turn_on)
    page.note(
        "Remaining Time comes with Kioku, and is off or was deleted in Add-ons. It starts with Kioku the next time."
    )


def _patch() -> None:
    from aqt.addons import AddonManager

    @patch.around(AddonManager, "loadAddons")
    def load(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        ensure(self)
        return plain(self, *args, **kwargs)


def install() -> None:
    if here():
        after_backend("Remaining Time, built in", _patch)
