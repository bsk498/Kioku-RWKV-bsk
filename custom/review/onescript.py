"""Fewer scripts and messages per card; part of Speed, no switch of its own.

On the phone each script for a page, and each message back, is a hop between two processes through Python's main thread.
As Anki sends them, an answer takes five scripts and three messages, and the next card thirteen and two or three. All
scripts pass Anki's own queue (AnkiWebView), so it's done there:

1. What one step sends to one page goes as one script: `hold` keeps the page's queue while the step runs (together.py).
   The parts stay in the order Anki asked for them, and each is tried by itself: an error in one doesn't stop the
   others. Only calls of Anki's and the kit's own are put together (KNOWN); any other script goes as it is, in its
   place. A script that wants an answer is never held.
2. What the page shows already isn't sent again (KEPT): the flag, the mark, the sync button's colour, a timebox that is
   off. Forgotten whenever the page is loaded.
3. Anki tells every page about every operation (onOperationDidExecute), and only the editor's listens: the main window's
   three pages aren't told.
4. The card's page sends `updateToolbar` with each side and `repaintNeeded` with each answer. Where Python would do
   nothing with them (system/speed.py), the page keeps them to itself (web/review/onescript.js, told with each side:
   `side`).
"""

from __future__ import annotations

import inspect
import logging
import re
from typing import Any

from ..config import on
from ..core import assets, pages, patch
from ..core.start import after_backend
from ..system import pagescripts, speed

logger = logging.getLogger(__name__)

# whole statements, their texts made by json.dumps: these can share a script
KNOWN = (
    "_setQAInteractionEnabled(",
    "_showQuestion(",
    "_showAnswer(",
    "_drawFlag(",
    "_drawMark(",
    "setReviewerTransitionActive(",
    "showQuestion(",
    "showAnswer(",
    "setTimeboxProgress(",
    "setRemainingCounts(",
    "if (typeof kcLimit ",
    "window.kcUndoToast && ",
    "window.kcTell && ",
    "window.rtBar && ",
)
NO_TIMEBOX = "setTimeboxProgress(0, 0, 0);"
KEPT = ("_drawFlag(", "_drawMark(", "updateSyncColor(", "setTimeboxProgress(")
_KEPT = re.compile(r"\w+\((?:\d+|true|false|0, 0, 0)\);?")  # (a timebox that runs counts on by itself)
QUIET = ("MAIN", "TOP_TOOLBAR", "BOTTOM_TOOLBAR")  # AnkiWebViewKind: pages without an onOperationDidExecute


def side(quiet: bool, tell: str) -> str:
    """In front of a side for the card's page. quiet: nobody waits for its two messages; tell: the side together.py
    wants to hear of once it's in the page, "" for none."""
    return f'window.kcTell && kcTell({quiet:d}, "{tell}");'


def quiet(web: Any) -> bool:
    """Python would do nothing with the card page's two messages."""
    from ..bars import barstyle

    return speed.enabled() and on("topbar") and (barstyle.coloured() or barstyle.capsule()) and pagescripts.covered(web)


# --- the queue ------------------------------------------------------------------------------------------------------


class hold:  # noqa: N801  (as askonce.instead)
    """What the block sends to this page goes when it ends, as one script."""

    __slots__ = ("web",)

    def __init__(self, web: Any) -> None:
        self.web = web

    def __enter__(self) -> None:
        own = self.web.__dict__
        own["_kc_held"] = own.get("_kc_held", 0) + 1

    def __exit__(self, *_exc: Any) -> None:
        own = self.web.__dict__
        own["_kc_held"] -= 1
        if not own["_kc_held"]:
            self.web._maybeRunActions()


def later(web: Any, js: str) -> None:
    """Sent with the page's next script; at the latest when the operation under way is done (_patch_operations)."""
    waiting = getattr(web, "_pendingActions", None)
    if not isinstance(waiting, list) or not speed.enabled():
        web.eval(js)
    else:
        waiting.append(("eval", (js, None)))


def shows(web: Any, js: str) -> bool:
    """The page was last told this (one of KEPT)."""
    return js in getattr(web, "__dict__", {}).get("_kc_shown", {}).values()


def _again(web: Any, js: str) -> bool:
    """The page shows this already."""
    shown = web.__dict__.setdefault("_kc_shown", {})
    if js.startswith(KEPT) and _KEPT.fullmatch(js):
        name = js[: js.index("(") + 1]
        if shown.get(name) == js:
            return True
        shown[name] = js
    elif shown and not js.startswith(KNOWN[:3]):  # (a card's text can say anything)
        for name in KEPT:
            if name in js:
                shown.pop(name, None)  # done some other way: not known any more
    return False


def _tidy(web: Any, actions: list) -> None:
    """The queue without what the page shows already, and with neighbours in one script."""
    out: list = []
    parts: list[str] = []

    def join() -> None:
        if len(parts) > 1:
            out.append(("eval", ("".join(f"try{{{js}\n}}catch(e){{console.error(e)}}\n" for js in parts), None)))
        elif parts:
            out.append(("eval", (parts[0], None)))
        parts.clear()

    for action in actions:
        name, args = action
        if name != "eval":
            web.__dict__.pop("_kc_shown", None)  # another page
        elif _again(web, args[0]) and args[1] is None:
            continue
        elif args[1] is None and args[0].startswith(KNOWN):
            parts.append(args[0])
            continue
        join()
        out.append(action)
    join()
    actions[:] = out


def _patch_queue() -> None:
    from aqt.webview import AnkiWebView

    code = getattr(inspect.unwrap(AnkiWebView._maybeRunActions), "__code__", None)
    if not {"_pendingActions", "_domDone"} <= set(getattr(code, "co_names", ())):
        raise AttributeError("AnkiWebView's queue of scripts isn't there: an update changed it")

    @patch.around(AnkiWebView, "_maybeRunActions")
    def run(plain: Any, self: Any) -> None:
        waiting, own = self._pendingActions, self.__dict__
        if not self._domDone or not waiting:
            own.pop("_kc_shown", None)  # the page is loading, or has just loaded
        elif own.get("_kc_held") and waiting[-1][0] == "eval" and waiting[-1][1][1] is None:
            return  # (one that wants an answer is never held)
        elif speed.enabled():
            try:
                _tidy(self, waiting)
            except Exception:
                logger.exception("putting scripts together")
        plain(self)


def _patch_operations() -> None:
    from aqt.webview import AnkiWebView, AnkiWebViewKind

    quiet_pages = {getattr(AnkiWebViewKind, name, None) for name in QUIET}

    @patch.around(AnkiWebView, "on_operation_did_execute")
    def told(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        if not speed.enabled() or getattr(self, "_kind", None) not in quiet_pages:
            plain(self, *args, **kwargs)
        elif self._pendingActions:
            self._maybeRunActions()  # what `later` left, if nothing else took it along


def _page_content(content: Any, _context: Any) -> None:
    if speed.enabled():
        content.head += assets.script("review/onescript.js")


def install() -> None:
    after_backend("one script per page and step", _patch_queue)
    after_backend("operations told only to the pages that listen", _patch_operations)
    pages.dress(_page_content, "Reviewer")
