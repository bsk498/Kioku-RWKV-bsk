"""A window's page runs in the top bar's WebKit process (`window_process`, on; no row).

Kioku gives every web view a process of its own. For a window (Statistics, Deck Options, Card Info, Add) that is most of
the wait at each opening: a process starting, nothing in its cache, none of Anki's scripts compiled. WebKit lets an app
say which web view a new one belongs with (_setRelatedWebView:, what Safari uses for a tab a page opens): the new page
runs in that one's process, which is up, still has what the last window loaded and compiled, and stays. The process is
shared, not the page: each has its own scripts, key, messages, zoom and window, and none can reach another.

Which process: the top bar's. No card ever runs in it, so a card's own scripts and a page that holds Anki's key (it may
change the collection) stay in processes apart; and what a window is busy with holds up only the bar it lies over, not
the card or the answer bar. The card preview goes with the main page: the same cards run there already, and neither page
has the key.

Which pages: Anki's own windows, by the kind Anki gives them (KINDS), and the kit's Settings: they come from Kioku's own
server and stay there. Anything else keeps a process of its own: add-ons' windows (they may open other sites), and Card
Templates, where a script that is still being written can hang its process and closing the window has to end that.

iOS may end a shared process as any other. Then recover.py draws the main window's part again and brings an open editor
back with its note, and any other window's page is loaded again (by Kioku; by `again` if it had not come yet). WebKit
puts a page that is reloaded in a process of its own, and one whose address is loaded (an editor's, `again`'s) with the
top bar's new one. While the page a window would go with has no process, the window gets its own.

WebKit ends the app when the two views' process pool or data store differ. Both are taken from the other web view
itself, every call is asked for first, and core/risky.py counts the tries: of this (SHARING) and of ending a closed
window's page (CLOSING).
"""

from __future__ import annotations

import contextlib
import functools
import logging
import time
from collections.abc import Iterator
from ctypes import c_int
from typing import Any

from ..config import on
from ..core import guard, patch
from ..core.risky import Risky

logger = logging.getLogger(__name__)

BAR, MAIN = "toolbarWeb", "web"  # the main window's web views, by Anki's names
WHOSE = {BAR: "the top bar's", MAIN: "the main page's"}
KINDS = dict.fromkeys(
    (  # aqt.webview.AnkiWebViewKind; one a new Anki adds: a process of its own
        "DECK_OPTIONS",
        "DECK_STATS",
        "BROWSER_CARD_INFO",
        "EDITOR",
        "CHANGE_NOTETYPE",
        "IMPORT_ANKI_PACKAGE",
        "IMPORT_CSV",
        "IMPORT_LOG",
        "PREFERENCES",
        "RWKV_DASHBOARD",
        "EMPTY_CARDS",
        "FIND_DUPLICATES",
    ),
    BAR,
) | {"PREVIEWER": MAIN}
SHARING = Risky(".kc-webshare-trying", "windows' pages keep a process of their own")
CLOSING = Risky(".kc-webshare-ending", "a closed window's page ends when Python lets go of it")

_wk: Any = None  # kioku_platform.webview, on iOS
_asked = ""  # which of the main window's web views the next one made is to go with
_first = True  # none has come up yet


@contextlib.contextmanager
def together() -> Iterator[None]:
    """The web view made in here runs with the top bar's (a page of the kit's own)."""
    global _asked
    _asked = BAR
    try:
        yield
    finally:
        _asked = ""


# --- the web view a new one belongs with ----------------------------------------------------------------------------


def _can(obj: Any, *names: str) -> bool:
    return all(obj.respondsToSelector_(_wk.SEL(name)) for name in names)


def _process(view: Any) -> int:
    """Its process; 0: none is running."""
    return int(_wk.send_message(view, "_webProcessIdentifier", restype=c_int, argtypes=[]) or 0)


def _beside(which: str) -> Any:
    """The WKWebView a new one goes with; None: that one stays on its own."""
    import aqt

    try:
        if not on("window_process") or not SHARING.allowed():
            return None
        view = getattr(aqt.mw, which).page()._web.webview
        if _can(view, "_webProcessIdentifier", "_close", "configuration") and _process(view):
            return view
    except Exception:  # (no main window yet, or no longer)
        logger.debug("no page to go with", exc_info=True)
    return None


class _Configurations:
    """In the place of the class WKWebViewConfiguration while Kioku makes one web view."""

    def __init__(self, own: Any, view: Any) -> None:
        self.own, self.view, self.used = own, view, False

    def __getattr__(self, name: str) -> Any:
        return getattr(self.own, name)

    def alloc(self) -> Any:
        return self

    def init(self) -> Any:
        config = self.own.alloc().init()
        try:
            self.used = self._relate(config)
        except Exception:
            logger.exception("a window's page keeps a process of its own")
        return config if self.used else self.own.alloc().init()

    def _relate(self, config: Any) -> bool:
        theirs = _wk.prop(self.view, "configuration")
        if not _can(config, "setProcessPool:", "setWebsiteDataStore:", "_setRelatedWebView:"):
            return False
        if not _can(theirs, "processPool", "websiteDataStore"):
            return False
        pool, store = _wk.prop(theirs, "processPool"), _wk.prop(theirs, "websiteDataStore")
        if pool is None or store is None:
            return False
        config.setProcessPool_(pool)
        config.setWebsiteDataStore_(store)
        _wk.send_message(config, "_setRelatedWebView:", self.view, restype=None, argtypes=[_wk.objc_id])
        return True


def _patch_view() -> None:
    """Kioku's web view, as it is made and closed. `_kc_shares` on it: whose process its page is in, "" for its own."""
    wk = _wk

    @patch.around(wk.WebView, "__init__")
    def made(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        global _asked
        which, _asked = _asked, ""
        view = _beside(which) if which else None
        if view is None or not SHARING.begin():
            plain(self, *args, **kwargs)
            return
        own = wk.WKWebViewConfiguration
        wk.WKWebViewConfiguration = ready = _Configurations(own, view)
        self._kc_shares, self._kc_made = "", time.monotonic()
        try:
            plain(self, *args, **kwargs)
            self._kc_shares = which if ready.used else ""
        finally:
            wk.WKWebViewConfiguration = own
            if not self._kc_shares:
                SHARING.no_crash()

    @patch.around(wk.WebView, "close")
    def closed(plain: Any, self: Any, *_destroyed: Any) -> None:
        plain(self)
        if on("window_process"):
            _soon(functools.partial(_end, self))


@guard.safe(None)
def _soon(what: Any) -> None:
    from aqt.qt import QTimer

    QTimer.singleShot(0, what)  # (the window it was in is gone by then: Anki takes no answers for it)


@guard.safe(None)
def _end(web: Any) -> None:
    """A closed window's page ends here, its timers and sound with it, and its process if it had one of its own.

    Kioku only takes the view off the screen; the page would go on until Python lets go of the view. That is at the next
    full collection: Anki holds each closed web view for another 5 s, past the young collection that follows a window
    (gcquiet), and the full ones are 15 minutes apart and wait for a review to end."""
    from aqt.qt import QTimer

    if _can(web.webview, "_close") and CLOSING.allowed() and CLOSING.begin():
        _wk.send_message(web.webview, "_close", restype=None, argtypes=[])
        if not CLOSING.works:
            QTimer.singleShot(1000, CLOSING.worked)  # (the app is still there)
    if getattr(web, "_kc_shares", ""):
        SHARING.no_crash()


@guard.safe(False)
def again(pointer: int | None) -> bool:
    """A web view's process ended (recover.py asks). True for a window's page that was still on its way: opened just as
    iOS had ended the top bar's process, say. WebKit has nothing to reload then and the window would stay empty; its
    address is loaded instead, once."""
    from aqt.qt import QTimer

    for web in list(_wk._views.values()) if _wk else ():
        if web.webview.ptr.value == pointer and getattr(web, "_kc_shares", ""):
            page = web.on_load_finished.__self__
            if page._loading is not None:
                web._kc_shares = ""  # (once; if that process ends too, it is Kioku's to reload)
                SHARING.no_crash()
                QTimer.singleShot(0, functools.partial(page.load, page._loading[1]))
                return True
    return False


# --- which pages ----------------------------------------------------------------------------------------------------


def _patch_page() -> None:
    from aqt.webview import AnkiWebPage

    @patch.around(AnkiWebPage, "__init__")
    def made(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
        global _asked
        kind = kwargs.get("kind", args[1] if len(args) > 1 else None)
        _asked = _asked or KINDS.get(getattr(kind, "name", ""), "")
        try:
            plain(self, *args, **kwargs)
        finally:
            _asked = ""
        web = getattr(self, "_web", None)
        if _first and getattr(web, "_kc_shares", ""):
            self.loadFinished.connect(functools.partial(_loaded, web))


@guard.safe(None)
def _loaded(web: Any, ok: bool) -> None:
    """The first one is up."""
    global _first
    import aqt

    if not _first or not web._kc_shares:
        return
    if not ok:
        SHARING.no_crash()
        return
    _first = False
    SHARING.worked()
    process = _process(web.webview)
    same = process == _process(getattr(aqt.mw, web._kc_shares).page()._web.webview)
    logger.info(
        "windows' pages run in the main window's processes: the first one, in %s, was loaded after %d ms",
        WHOSE[web._kc_shares] if same else "another",
        (time.monotonic() - web._kc_made) * 1000,
    )


def install() -> None:
    global _wk
    try:
        from kioku_platform import webview
    except ImportError:
        return
    if getattr(webview, "WKWebViewConfiguration", None) is None:
        return  # (not iOS)
    _wk = webview
    _patch_view()
    _patch_page()
