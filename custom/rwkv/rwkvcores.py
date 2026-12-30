"""How many threads RWKV's engine may use (`rwkv_threads`; Phone › General › RWKV › Cores for RWKV; default: all, as the
fork is built).

The engine is Rust, linked into Kioku's binary, and shares its number crunching out over a pool of threads (rayon), one
for each core: six on an iPhone 15. For about two minutes after a launch they keep two to three cores busy, and iOS
calls the phone's thermal state serious. With fewer the same work takes longer; no result is computed differently.

rayon reads RAYON_NUM_THREADS once, when its pool is first used, so the number is put in the environment at the very
start, before Anki's engine exists, and holds for the whole session. No setting can be read that early (no profile is
open), so the choice is kept in a small file in Documents too. What it does to the heat is in the Profiling Log: its
minute lines have the thermal state, the CPU's share and the busiest threads."""

from __future__ import annotations

import logging
import os

from ..config import value

logger = logging.getLogger(__name__)

FILE = ".kc-rwkv-threads"
ENV = "RAYON_NUM_THREADS"
CHOICES = (2, 3, 4)  # (0 in the setting: every core)

_documents = ""
_asked = 0  # what this start asked for
_found = ""  # a value somebody else had set


def _path() -> str:
    return os.path.join(_documents, FILE)


def _wanted() -> int:
    return int(value("rwkv_threads") or 0)


def choose(documents: str) -> None:
    """At the very start (fastpb.choose)."""
    global _documents, _asked, _found
    _documents = documents
    _found = os.environ.get(ENV, "")
    try:
        with open(_path(), encoding="utf-8") as f:
            n = int(f.read().strip() or 0)
    except (OSError, ValueError):
        return
    if n in CHOICES:
        os.environ[ENV] = str(n)
        _asked = n


def set_threads(n: int) -> None:
    """From the settings page; takes effect at the next start."""
    if not _documents:
        return
    try:
        if n in CHOICES:
            with open(_path(), "w", encoding="utf-8") as f:
                f.write(str(n))
        elif os.path.exists(_path()):
            os.remove(_path())
    except OSError:
        logger.exception("RWKV threads")


def _threads(n: int) -> str:
    return f"{n} threads" if n else "all cores"


def status() -> str:
    """For the settings page."""
    now = _threads(_asked) + (f" ({ENV}={_found})" if _found and not _asked else "")
    then = f" From the next start: {_threads(_wanted())}." if _wanted() != _asked else ""
    return f"Now: {now}.{then}"


def _started() -> None:
    if _wanted() != _asked:  # (the file follows the setting: a profile from a backup, a reset)
        set_threads(_wanted())
    if _asked:
        logger.info("RWKV threads: %d asked for at this start (%s); the engine's default is one per core", _asked, ENV)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.profile_did_open.append(_started)
