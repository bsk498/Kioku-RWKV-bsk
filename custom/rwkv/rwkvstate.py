"""RWKV's saved state still used after the app is installed again (`rwkv_keep_state`, on; it has no row in Settings:
only All Phone Changes turns it off).

The fork saves RWKV's state beside the profile and uses it at the next start if what it noted of the collection still
fits: when it was made (col.crt), and a hash of its path. iOS gives an installed app a new data folder each time, so
after an update the path is another one, the state is refused, and the whole review history is replayed: some minutes at
three cores, and a hot phone. Here the path is the collection's below Documents, the same after an install, and a state
saved with another path is used when its collection was made at the same moment.

The fork still checks the model, the replay settings and the history's hash before it uses a state, and replays
whatever is newer, so what RWKV schedules is unchanged. Each start logs whether the state was used, and why not when
it wasn't."""

from __future__ import annotations

import hashlib
import logging
import os
import sys
from typing import Any

from ..config import on
from ..core import start

logger = logging.getLogger(__name__)

SETTING = "rwkv_keep_state"
KEY, FITS = "_rwkv_collection_cache_key", "_rwkv_state_cache_metadata_compatible"  # the fork's names

_told: list[str] = []  # what kioku.log was told at this start: its first two checks


# --- the collection's place -------------------------------------------------------------------------


def _documents() -> str:
    try:
        import kioku_platform as platform

        return os.path.realpath(platform.documents_dir())
    except Exception:
        return ""


def relative_path(path: str) -> str:
    """The collection's path below Documents (unchanged if it isn't there)."""
    documents = _documents()
    try:
        real = os.path.realpath(path)
    except Exception:
        return path
    if documents and (real == documents or real.startswith(documents + os.sep)):
        return "Documents/" + os.path.relpath(real, documents).replace(os.sep, "/")
    return path


# --- the fork's side --------------------------------------------------------------------------------


def _home() -> Any:
    """Where the fork defines the two functions: aqt.rwkv.cache_metadata, which aqt.rwkv_scheduler only repeats, or
    aqt.rwkv_scheduler itself (fork builds up to 124)."""
    try:
        import aqt.rwkv.cache_metadata as home

        if callable(home.__dict__.get(KEY)):
            return home
    except ImportError:
        pass
    import aqt.rwkv_scheduler as scheduler

    return scheduler


def _collection_of(reviewer: object) -> Any:
    try:
        import aqt.rwkv.common as home
    except ImportError:
        import aqt.rwkv_scheduler as home
    return home._collection(reviewer)


def _rebind(name: str, original: Any, replacement: Any) -> int:
    """The replacement in every loaded module of the fork that has the original under this name (`from … import` made
    copies of it, which patch.around() on the one that defines it would miss)."""
    count = 0
    for module_name, module in list(sys.modules.items()):
        if module is None or not (module_name == "aqt.rwkv_scheduler" or module_name.startswith("aqt.rwkv")):
            continue
        if module.__dict__.get(name) is original:
            setattr(module, name, replacement)
            count += 1
    return count


def _patch() -> None:
    import aqt.rwkv_scheduler  # noqa: F401  (loads the fork's modules)

    home = _home()
    key, compatible = home.__dict__.get(KEY), home.__dict__.get(FITS)
    if not callable(key) or not callable(compatible):
        raise RuntimeError("the fork's saved-state key functions were not found")
    if getattr(key, "_kc_wrapped", False):
        return

    def collection_cache_key(reviewer: object) -> dict[str, object]:
        out = key(reviewer)
        if not on(SETTING):
            return out
        try:
            path = str(getattr(_collection_of(reviewer), "path", "") or "")
        except Exception:
            return out
        return {**out, "path": hashlib.sha256(relative_path(path).encode("utf8")).hexdigest()}

    def metadata_compatible(reviewer: object, metadata: dict[str, object], **kwargs: Any) -> bool:
        moved = False
        if on(SETTING) and isinstance(metadata, dict):
            try:
                now = collection_cache_key(reviewer)
            except Exception:
                now = None
            if _same_collection(metadata.get("collection"), now):
                metadata = {**metadata, "collection": now}
                moved = True
        usable = compatible(reviewer, metadata, **kwargs)
        if len(_told) < 2:
            _told.append(_verdict(moved) if usable else _refusal(metadata, reviewer, collection_cache_key))
            logger.info("RWKV saved state: %s", _told[-1])
        return usable

    collection_cache_key._kc_wrapped = True  # type: ignore[attr-defined]
    places = _rebind(KEY, key, collection_cache_key)
    _rebind(FITS, compatible, metadata_compatible)
    logger.info(
        "RWKV saved state: collection key without the install's folder (%s; %s, %d places)",
        "on" if on(SETTING) else "off",
        home.__name__,
        places,
    )


def _same_collection(stored: Any, now: Any) -> bool:
    """Saved for this collection, at another path."""
    return (
        isinstance(stored, dict)
        and isinstance(now, dict)
        and stored != now
        and now.get("created") is not None
        and stored.get("created") == now.get("created")
    )


# --- in the log -------------------------------------------------------------------------------------


def _verdict(moved: bool) -> str:
    return "usable" + (" (saved by an earlier install, in another folder)" if moved else "")


def _refusal(metadata: Any, reviewer: object, key: Any) -> str:
    why = "model, replay settings or review history differ"
    try:
        stored = metadata.get("collection") if isinstance(metadata, dict) else None
        now = key(reviewer)
        if stored != now:
            made = stored.get("created") if isinstance(stored, dict) else "?"
            why = f"another collection (created {made}, this one {now.get('created')})"
    except Exception:
        pass
    return f"not usable, replayed in full ({why})"


def install() -> None:
    start.after_backend("rwkvstate", _patch)
