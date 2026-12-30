"""Less for every script Anki and the kit run in a page, and nothing drawn under the pages.

Anki runs several scripts a card, and was made for Qt's own web engine. In Kioku a page is iOS's view, on top of Qt's.

- A script nobody wants an answer from sends none back. Kioku's bridge makes a native completion block for each, and
  WebKit returns the value to Python to be thrown away.
- Anki asks Qt to draw a web view again after every script and at each side of a card, for a fault of Qt's web engine.
  In Kioku Qt would fill the page's whole area three layers deep and put it on the screen, under the page, where nobody
  sees it: five to nine times a card, each a Metal frame the main thread can wait for. It isn't asked to.
- Show Answer doesn't ask the page what was typed (a script and its answer, there and back between two processes) when
  the card has no field to type in: the page can only say "nothing".
- The scripts each page starts with (Kioku's and Anki's, 17 kB) are put into the view when they or its zoom have
  changed, not before every load.

Part of speed.py's switch.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..config import on
from ..core.patch import around
from ..core.start import after_backend

logger = logging.getLogger(__name__)

TYPED_ANSWER = "getTypedAnswer();"

Then = Callable[[Any], None] | None  # what a script's value is given to


def _patch_scripts(view: Any, text: Callable[[str], Any]) -> None:
    """Kioku's web view; text(str) is a string of Apple's."""

    @around(view, "evaluate")
    def evaluate(plain: Any, self: Any, js: str, callback: Then) -> None:
        if callback is not None or not on("speed"):
            return plain(self, js, callback)
        try:
            self.webview.evaluateJavaScript_completionHandler_(text(js + "\n;void 0"), None)
        except Exception:
            logger.exception("running a script without a result")
            plain(self, js, callback)

    @around(view, "set_user_scripts")
    def set_user_scripts(plain: Any, self: Any, scripts: Any, *args: Any, **kwargs: Any) -> None:
        now = (getattr(self, "_zoom", None), list(scripts), args, kwargs)
        if on("speed") and self.__dict__.get("_kc_scripts") == now:
            return
        self._kc_scripts = None  # (not known if the next line fails)
        plain(self, scripts, *args, **kwargs)
        self._kc_scripts = now


def covered(web: Any) -> bool:
    """iOS's web view lies over this Qt widget (Qt's own web engine draws in it)."""
    page = getattr(web, "_page", None)
    return getattr(getattr(page, "_web", None), "webview", None) is not None


def _patch_hidden_drawing() -> None:
    from aqt.webview import AnkiWebView

    @around(AnkiWebView, "_evalWithCallback")
    def _eval(plain: Any, self: Any, js: str, cb: Then) -> None:
        if cb is not None or not on("speed") or not covered(self):
            return plain(self, js, cb)
        self.page().runJavaScript(js)

    def draw(plain: Any, self: Any, *args: Any) -> None:
        if not on("speed") or not covered(self):
            plain(self, *args)

    around(AnkiWebView, "update")(draw)
    around(AnkiWebView, "repaint")(draw)


def _patch_typed_answer() -> None:
    from aqt.reviewer import Reviewer

    @around(Reviewer, "_getTypedAnswer")
    def typed(plain: Any, self: Any) -> Any:
        """Anki's own method runs unchanged, its checks included; only its question to the page is answered here."""
        web = getattr(self, "web", None)
        if not on("speed") or getattr(self, "typeCorrect", None) or web is None:
            return plain(self)  # (a type-in field: the page has the text)
        ask = web.evalWithCallback

        def answer_now(js: str, callback: Callable[[Any], None]) -> None:
            if js.strip() == TYPED_ANSWER:
                callback(None)
            else:
                ask(js, callback)

        web.evalWithCallback = answer_now
        try:
            return plain(self)
        finally:
            web.__dict__.pop("evalWithCallback", None)


def install() -> None:
    after_backend("nothing drawn under the pages", _patch_hidden_drawing)
    after_backend("Show Answer without asking the page", _patch_typed_answer)
    try:
        from kioku_platform.webview import WebView
        from rubicon.objc import at
    except ImportError as e:  # (without Kioku's iOS layer)
        logger.info("not here: %s", e)
    else:
        _patch_scripts(WebView, at)
