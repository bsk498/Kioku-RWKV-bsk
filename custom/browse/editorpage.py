"""A page of Anki's editor that is loaded before there is an editor, and how one is given it (editorahead.py).

What makes it safe is what it is not: not the page of a window that closed, emptied. No note has ever been in it, so
there is nothing that could show, be saved or be lost, and a page that held a note still ends with its window. Its
fields are empty ones, made by the calls Anki makes for a note and settled by the one it saves with; only once the page
has said that this is done can it be given (`Ahead.usable`). And Anki's own code asks for its page as ever: the text it
built (word for word, with what add-ons put in), the scripts that go with it, its key and its first script (which kind
of editor) must be the waiting page's. If one isn't, the page is loaded as before.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from ..core import assets, guard

logger = logging.getLogger(__name__)

KIND = "EDITOR"  # aqt.webview.AnkiWebViewKind, aqt.mediasrv.PageContext
SETUP = "setupEditor('%s', true)"  # Anki's first script for the page: which kind of editor it is
READY = "kcEditorReady"  # (editorfields.js)
STATE = "editorState:"  # what a new editor says by itself
BLANK = re.compile(r"key:\d+:null:")  # an empty field, saved to no note
SHOWN_MS = 1000  # a window that doesn't show its page


@dataclass
class _Luck:
    """How the pages made ahead have fared."""

    given: int = 0
    missed: int = 0
    useless: int = 0  # in a row that couldn't be used
    off: bool = False  # no more of them


luck = _Luck()
# those in an editor now (not left to `destroyed`: a function that only a signal held could end the app)
_given: set[Any] = set()


class Ahead:
    """A page of Anki's editor, its fields empty, no note ever in it."""

    def __init__(self, want: Any, mode: str, fields: dict[str, Any] | None, ended: Callable[[], Any]) -> None:
        """`want`: mediasrv.LegacyPage, the text and what it is for. `ended()`: iOS has ended the page's process."""
        import aqt
        from aqt.qt import QUrl
        from aqt.webview import AnkiWebPage, AnkiWebViewKind

        self.want, self.mode, self.fields, self.ended = want, mode, fields, ended
        self.waiting = True  # for an editor to be given to
        self.started = self.loaded = self.ready = self.odd = False
        self.said: list[str] = []
        self.process, self.made = 0, time.monotonic()
        self.page = AnkiWebPage(self._heard, AnkiWebViewKind[KIND])
        self.native = self.page._web
        self.page.loadStarted.connect(self._load_started)
        self.page.loadFinished.connect(self._load_finished)
        aqt.mw.mediaServer.set_page_html(id(self), want.html, want.context)
        self.page.load(QUrl(f"{aqt.mw.serverURL()}_anki/legacyPageData?id={id(self)}"))
        self.asked, self.scripts = self.page._last_load, list(self.native._scripts)

    @property
    def usable(self) -> bool:
        return self.loaded and self.ready and not self.odd and self.process == _process(self.native)

    @guard.safe(None)
    def _heard(self, cmd: str) -> None:
        if cmd == "domDone":
            self.native.evaluate(SETUP % self.mode, None)
        elif cmd.startswith(STATE) and not self.said:
            self.said.append(cmd)
            if self.fields is not None:
                self.native.evaluate(assets.load("browse/editorfields.js", FIELDS=self.fields), None)
            else:
                self._is_ready()
        elif cmd == READY:
            self._is_ready()
        elif self.ready or not BLANK.fullmatch(cmd):  # Anki's page says nothing else: an add-on's script is in it
            self.odd = luck.off = True
            logger.info("no editor page is made ahead any more: one said %s", cmd[:40])

    def _is_ready(self) -> None:
        self.ready, self.process = True, _process(self.native)
        if not luck.given:
            logger.info("an editor's page is ready ahead, after %d ms", (time.monotonic() - self.made) * 1000)

    @guard.safe(None)
    def _load_started(self) -> None:
        if self.started and self.waiting:  # (loading again: iOS ended its process)
            self.ended()
        self.started = True

    @guard.safe(None)
    def _load_finished(self, ok: bool) -> None:
        self.loaded = ok

    @guard.safe(None)
    def forget(self, *_args: Any) -> None:
        """The server's copy of the text: nothing asks for it any more."""
        import aqt

        self.waiting = False
        _given.discard(self)
        aqt.mw.mediaServer.clear_page_html(id(self))


def _process(native: Any) -> int:
    """The process its page runs in, on the phone (webshare.py asks the same). Another than when it was ready, or none:
    iOS ended that one, and the page with it."""
    if sys.platform != "ios":
        return 0
    from ctypes import c_int

    from kioku_platform.webview import SEL, send_message

    if not native.webview.respondsToSelector_(SEL("_webProcessIdentifier")):
        return 0
    return int(send_message(native.webview, "_webProcessIdentifier", restype=c_int, argtypes=[]) or 0)


def useless(why: str) -> None:
    """Three in a row that couldn't be used: none any more."""
    luck.useless += 1
    if luck.useless > 2 and not luck.off:
        luck.off = True
        logger.info("no editor page is made ahead any more: %s", why)


# --- given to an editor ---------------------------------------------------------------------------------------------


@contextlib.contextmanager
def instead(ahead: Ahead) -> Iterator[None]:
    """The web view Kioku makes for a page in here is the waiting one."""
    import kioku.webengine as webengine

    platform, native = webengine.platform, ahead.native
    own = platform.WebView
    platform.WebView = type(own.__name__, (own,), {"__new__": lambda cls: native, "__init__": lambda self: None})
    try:
        yield
    finally:
        platform.WebView = own


def give(ahead: Ahead, page: Any) -> None:
    """page is an editor's new page, its web view the waiting one: what Anki and Kioku do to load it is answered
    here."""
    native, ahead.waiting = ahead.native, False
    cls = type(native)

    def scripts(new: Any) -> None:
        if new is native._scripts or list(new) != native._scripts:  # (else: they are in it)
            cls.set_user_scripts(native, new)

    def load(url: str, headers: Any = None) -> None:
        del native.load_url, native.set_user_scripts
        if _is_it(ahead, url, headers):
            _when_shown(ahead, page, url, headers)
        else:
            useless("another text")  # (every time: an add-on's work)
            _missed(ahead, url, headers, "another text")

    native.set_user_scripts, native.load_url = scripts, load
    with contextlib.suppress(TypeError):
        ahead.page.destroyed.disconnect(native.close)  # (the new page closes it)
    ahead.page.setParent(page)
    _given.add(ahead)
    page.destroyed.connect(ahead.forget)  # (until then: a reload can still ask for it)


def _is_it(ahead: Ahead, url: str, headers: Any) -> bool:
    try:
        import aqt

        asked, had = ahead.asked
        base, _, n = url.partition("?id=")
        return (
            base == asked.partition("?id=")[0]
            and (headers or {}) == (had or {})
            and ahead.native._scripts == ahead.scripts
            and aqt.mw.mediaServer.get_page(int(n)) == ahead.want
        )
    except Exception:
        logger.exception("the editor page that was ready")
        return False


def _missed(ahead: Ahead, url: str, headers: Any, why: str) -> None:
    """Another page after all. Nothing the waiting one says can come into it: it has been still since it was ready."""
    luck.missed += 1
    logger.info("the editor page that was ready isn't used: %s", why)
    ahead.native.evaluate("document.documentElement.style.display = 'none'", None)  # (it isn't to be seen)
    ahead.native.load_url(url, headers)


def _when_shown(ahead: Ahead, page: Any, url: str, headers: Any) -> None:
    """Once it is in its window, where a page that has to be loaded gets its first scripts too: one of them asks for the
    keyboard."""
    from aqt.qt import QTimer, sip

    native = ahead.native

    @guard.safe(None)
    def go(put: Callable[[], Any] = lambda: None) -> None:
        if "attach" not in vars(native) or sip.isdeleted(page):
            put()
            return
        del native.attach
        queue = page.view()._pendingActions  # (Anki's scripts, held until the page is there)
        if not ahead.usable:  # iOS ended its process just now: Kioku loads it again, which is what those wait for
            ahead.ended()
            put()
            QTimer.singleShot(3 * SHOWN_MS, late)
        elif queue and queue[0] == ("eval", (SETUP % ahead.mode, None)):
            del queue[0]
            put()
            _loaded(ahead, url)
        else:
            _missed(ahead, url, headers, "another kind of editor")
            put()

    @guard.safe(None)
    def late() -> None:
        if not sip.isdeleted(page) and not page.view()._domDone:
            _missed(ahead, url, headers, "its process ended")

    native.attach = lambda widget: go(lambda: type(native).attach(native, widget))
    QTimer.singleShot(SHOWN_MS, go)


def _loaded(ahead: Ahead, url: str) -> None:
    """What WebKit would say now, for what has happened already."""
    luck.given += 1
    luck.useless = 0
    native = ahead.native
    native.evaluate(f"history.replaceState(null, '', {json.dumps(url)})", None)  # (what a reload asks for)
    native.on_load_started()
    for cmd in ("domDone", *ahead.said):
        _say(native, cmd)
    native.on_load_finished(True)


@guard.safe(None)
def _say(native: Any, cmd: str) -> None:
    native.on_channel_call("py", "cmd", [cmd])
