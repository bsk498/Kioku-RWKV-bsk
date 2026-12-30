"""reviewer.js, the card page's own script: a third of it at a review's start, and read before the first one.

- Two thirds of it are fabric, which draws image occlusion's editor. A review has it because the shapes of its masks can
  be turned into the editor's, which it never does (it draws them itself); yet it ran at each review's start. `lighter`
  has it run when something asks for it. (The editor's own script has a fabric of its own.)
- For the first review WebKit has to fetch the script and to make code of it. It keeps the file, and the code for a
  while, but lets go of both when the app leaves the screen. So a deck's page that has been up for a moment runs the
  script once in a frame (web/review/cardscript.js): what it sets up stays in there and goes with it, at once when a
  finger comes down or the page ends.

The script is changed as Anki's server hands it out; a file with another text than this knows is left as it is.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from ..config import on
from ..core import assets, guard, pages, patch
from ..core.start import after_backend
from ..core.state import watch_front

logger = logging.getLogger(__name__)

SCRIPT = "data/web/js/reviewer.js"
_RUN, _USED = b"__toESM(require_fabric(), 1);", re.compile(rb"\d?\.fabric\.\w")
_LATER = b"{ get fabric() { return require_fabric().fabric; } };"

_cold = True  # WebKit doesn't have the script


# --- fabric only when asked for -------------------------------------------------------------------------------------


def lighter(script: bytes) -> bytes:
    """reviewer.js with fabric run where it is first used; the file as it is unless its text is what this knows."""
    parts = script.split(b"import_fabric")
    runs = 0
    for i, part in enumerate(parts[1:], 1):
        name, _, rest = part.partition(b" = ")
        if parts[i - 1].endswith(b"var ") and len(name) < 3 and rest.startswith(_RUN):
            parts[i] = name + b" = " + _LATER + rest[len(_RUN) :]
            runs += 1
        elif not (parts[i - 1].endswith(b"new ") and _USED.match(part)):
            runs = 0
            break
    if not runs or script.count(b"require_fabric()") != runs:
        logger.warning("reviewer.js has changed: fabric runs at each review's start")
        return script
    return b"import_fabric".join(parts)


def _patch_server() -> None:
    import aqt.mediasrv

    @patch.around(aqt.mediasrv, "_builtin_data")
    def builtin_data(plain: Any, path: str) -> bytes:
        data = plain(path)
        return lighter(data) if path == SCRIPT and on("enabled") else data  # (WebKit asks once and keeps it)


# --- read before the first review -----------------------------------------------------------------------------------


def _address() -> str:
    """The script's address, as the review's page asks for it (Reviewer._initWeb names it first); "": not known."""
    import inspect

    import aqt
    from aqt.reviewer import Reviewer

    names = inspect.unwrap(Reviewer._initWeb).__code__.co_consts
    name = next((n for n in names if isinstance(n, str) and n.endswith(".js")), None)
    found = re.search(r'src="([^"]+)"', aqt.mw.web.bundledScript(name)) if name else None
    return found[1] if found else ""


def _reader() -> str:
    return assets.load("review/cardscript.js")


def _page_content(content: Any, _context: Any) -> None:
    if _cold and on("enabled"):
        content.body += f'<script id="kc-now-read">{_reader()}</script>'  # (kc-now-: decks/inplace.py)


def _asked(_rest: str, _context: Any) -> str:
    """The deck's page has been up for a moment: the address to read, "" for none."""
    global _cold
    import aqt

    if not (_cold and on("enabled") and aqt.mw.state == "overview" and getattr(aqt.mw.web, "_domDone", True)):
        return ""
    _cold = False
    return _address()


@guard.safe(None)
def _app_state(state: Any) -> None:
    global _cold
    import aqt
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationSuspended:
        _cold = True
    elif state == Qt.ApplicationState.ApplicationActive and _cold and on("enabled") and aqt.mw.state == "overview":
        aqt.mw.web.eval(_reader())


def _state(new: str, _old: str) -> None:
    global _cold
    if new == "review":
        _cold = False


def install() -> None:
    from aqt import gui_hooks

    after_backend("cardscript", _patch_server)
    pages.dress(_page_content, "Overview")
    pages.listen("kcread", _asked)
    gui_hooks.state_did_change.append(_state)
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
