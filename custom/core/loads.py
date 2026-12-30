"""Two pages asked for soon after each other in one web view: the scripts of the second run in the second.

It happens with the last card of a deck, a sync at the start, a tap on another tab while a review's page loads.

- Anki takes the first page's "I'm ready" for the second's, and runs the second's scripts, a review's first card, in the
  page that is going away. So each load has a name in the page it brings, and when it isn't clear which page is ready,
  the one that is there is asked (WHICH).
- WebKit's word that the first was broken off, which also comes when that is ready and a picture of it still loading,
  makes Kioku load the second again 0.2 s later, without what scripts have put into it. WebKit tells the end of a load
  that another one replaces before that one starts, or never (WebCore's FrameLoader.cpp): the ends of the loads before
  are counted off, and "broken off" isn't a failure.
- A finished deck's page that is left as soon as it is up: its question to Anki, broken off, comes up as an error in a
  box ("TypeError: Load failed"), and answered late it takes Anki out of the next deck's review.

Part of speed.py's switch. (Anki's own pages handed to WebKit with loadSimulatedRequest, not fetched from the server in
this app, were tried: while RWKV computes, a review's first card came 25 to 51 ms later.)
"""

from __future__ import annotations

import functools
import logging
import sys
from collections.abc import Callable
from typing import Any

from ..config import on
from . import guard
from .patch import around
from .start import after_backend

logger = logging.getLogger(__name__)

HERE, ADDRESS = "http://127.0.0.1", "/_anki/legacyPageData?id="  # Anki's web server, and a page it keeps
NAME = "X-Kc-Load"
# The load that brought the page that is there, "?" after it while not all of it is. "": not a page of these. null: it
# can't say.
WHICH = (
    "(function(){var first=document.firstChild,name=first&&/^kc\\d+$/.test(first.data)?first.data:'';"
    "return !name&&/legacyPageData/.test(location)?null:name+(document.readyState=='loading'?'?':'')})()"
)
BROKEN_OFF = (-999, 102)  # NSURLErrorCancelled; WebKit's "Frame load interrupted"
LEFT = ("TypeError: Load failed", "TypeError: cancelled")  # what a page says of a question to Anki that was broken off
TURN_MS = 1000  # WebKit told of a failure that can be another load's: not there after this long, it was this one's

_loads = 0


class Load:
    """The last load of a web view (its _kc_load)."""

    def __init__(self, before: Load | None) -> None:
        self.name = ""  # in the page it brings ("": not one Anki's server keeps)
        self.there = False  # its page has said it's ready
        self.over = False  # WebKit has told its end
        self.again = False  # Kioku is about to ask for it once more: what this one says isn't taken
        self.doubt = before is not None and not before.there  # "ready" can be the page's before (whatever WebKit told)
        on_way = before is not None and not before.over
        self.owed = before.owed + 1 if before is not None and on_way else 0  # so many ends are the loads' before


def _load_of(page: Any) -> Load | None:
    return page._web.__dict__.get("_kc_load")


def _address(page: Any) -> str:
    """What Kioku's page was last told to load; "": setHtml came after it."""
    return (getattr(page, "_last_load", None) or ("",))[0]


def _open(web: Any, load: Load) -> bool:
    """Still this load's turn, and nobody knows yet whether its page is there?"""
    from kioku_platform import webview

    waiting = web.__dict__.get("_kc_load") is load and not load.there and not load.again
    return waiting and any(web is other for other in webview._views.values())


def _ask(web: Any, load: Load, then: Callable[[Any], Any]) -> None:
    """Which page is there? (then: its name; None: it can't say), if that isn't known otherwise by now."""

    @guard.safe(None)
    def told(which: Any) -> None:
        if _open(web, load):
            then(which)

    if _open(web, load):
        web.evaluate(WHICH, told)


@guard.safe(False)
def _broken_off() -> bool:
    """The failure Kioku's delegate is being told of: only that another load took this one's place (or it was stopped)?

    Kioku passes on that a load failed, not the error: that is read where its delegate has it."""
    from kioku_platform.webview import prop

    frame: Any = sys._getframe(1)
    while frame is not None and not frame.f_code.co_name.startswith("webView_didFail"):
        frame = frame.f_back
    error = frame.f_locals.get("error") if frame is not None else None
    return error is not None and int(prop(error, "code")) in BROKEN_OFF


# --- Kioku's web view and page --------------------------------------------------------------------------------------


def _load_url(plain: Any, self: Any, url: str, headers: dict[str, str] | None = None, *more: Any, **named: Any) -> None:
    global _loads
    before = self.__dict__.pop("_kc_load", None)
    if on("speed"):
        load = self._kc_load = Load(before)
        if url.startswith(HERE) and ADDRESS in url:
            _loads += 1
            load.name = f"kc{_loads}"
            headers = {**(headers or {}), NAME: load.name}
    plain(self, url, headers, *more, **named)


def _message(plain: Any, self: Any, obj: str, method: str, args: list, *more: Any, **named: Any) -> Any:
    """A page's message to Python; "domDone" is its "I'm ready"."""
    load = _load_of(self) if args[:1] == ["domDone"] else None
    if load is None or not _address(self):
        return plain(self, obj, method, args, *more, **named)

    def up(which: Any) -> Any:
        if which in (load.name, None):
            load.there, load.owed = True, 0  # (what WebKit still tells is of this one)
            return plain(self, obj, method, args, *more, **named)

    if not load.doubt or load.there:
        return up(load.name)
    _ask(self._web, load, up)
    return None


def _finished(plain: Any, self: Any, ok: bool) -> None:
    """WebKit's end of a load."""
    load = _load_of(self)
    if load is None or load.over or not _address(self).startswith(HERE):
        plain(self, ok)
        return
    others, load.owed = load.owed, max(0, load.owed - 1)
    load.over = not others
    broken_off = not ok and _broken_off()

    def end() -> None:
        self._retried |= load.there  # (what is there isn't asked for again)
        load.again = not (ok or self._retried)  # (Kioku tries twice; what is slow twice may still come)
        plain(self, ok)

    def missing(which: Any) -> None:
        if which not in (load.name, load.name + "?", "?"):
            end()

    if ok or load.there or not (others or broken_off):
        end()
    elif not (others and broken_off):
        # whose end it is, isn't sure (one before that never started has none): is this one there soon?
        from aqt.qt import QTimer

        QTimer.singleShot(TURN_MS, guard.safe(None)(functools.partial(_ask, self._web, load, missing)))


def _alert(plain: Any, self: Any, text: str) -> None:
    load = _load_of(self) if text in LEFT else None
    if load is not None and not load.over:
        logger.info("a page that is being left: %s", text)
        return
    plain(self, text)


# --- Anki's web server ----------------------------------------------------------------------------------------------


def _patch_server() -> None:
    """Into a page Anki's server keeps goes the name of the load it is fetched by: a comment before everything else."""
    from aqt import mediasrv
    from flask import request

    @guard.safe(None)
    def put_name(answer: Any) -> None:
        name = request.headers.get(NAME, "")
        if name[:2] == "kc" and name[2:].isdigit() and answer.status_code == 200:
            answer.set_data(b"<!--%s-->%s" % (name.encode(), answer.get_data()))

    @around(mediasrv, "legacy_page_data")
    def page_data(plain: Any) -> Any:
        answer = plain()
        put_name(answer)
        return answer


def _patch_congrats() -> None:
    """A finished deck's page asks how things stand; if the deck has cards, Anki goes to the deck's page: from there
    only, not out of a review or the deck list that was opened since."""
    import aqt
    from aqt import mediasrv

    ankis = mediasrv.post_handlers["congratsInfo"]

    def deck_page() -> None:
        if aqt.mw.state == "overview":
            aqt.mw.moveToState("overview")

    @functools.wraps(ankis)
    def congrats_info() -> bytes:
        if not on("speed"):
            return ankis()
        if not aqt.mw.col.sched._is_finished():
            aqt.mw.taskman.run_on_main(deck_page)
        return mediasrv.raw_backend_request("congrats_info")()

    mediasrv.post_handlers["congratsInfo"] = congrats_info


def install() -> None:
    try:
        from kioku_platform.webview import WebView

        from kioku.webengine import QWebEnginePage
    except ImportError as e:  # (without Kioku's iOS layer)
        logger.info("not here: %s", e)
        return
    around(WebView, "load_url")(_load_url)
    around(QWebEnginePage, "_on_channel_call")(_message)
    around(QWebEnginePage, "_on_load_finished")(_finished)
    around(QWebEnginePage, "_on_alert")(_alert)
    after_backend("two pages soon after each other", _patch_server)
    after_backend("a finished deck's page that is left", _patch_congrats)
