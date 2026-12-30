"""Settings drawn as one web page (`web_settings`; General › Redesigned Parts › Fast Settings).

Qt draws its widgets itself, on the processor, three pixels a point, for every step of a scroll: Settings, some 1,300 of
them, scrolled slowly. As a web page iOS scrolls it, on the graphics chip.

The web view is made once, a few seconds after the start, and lent to each Preferences in turn (webhost.Host): making
one takes longer than opening Settings should. While it is there the widgets are never shown (unseen.py). If the page
doesn't start or fails, they draw everything until Kioku starts again (`fail`), and the log says why.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..config import on
from ..core import guard
from ..core.state import reviewing

logger = logging.getLogger(__name__)

SPARE_MS = 5000  # after the start: the web view is made
# host: the web view and its Preferences. failed: why it is given up for this start. test: also where there is no iOS.
# later: to be made once the review is over
_s: dict[str, Any] = {"host": None, "failed": "", "test": False, "later": False}


def possible() -> bool:
    return sys.platform == "ios" or bool(_s["test"])


def wanted() -> bool:
    return possible() and not _s["failed"] and on("ankimobile") and on("web_settings")


def ready() -> bool:
    """The page is up and waiting for a Preferences."""
    host = _s["host"]
    return host is not None and host.ready and host.alive() and wanted()


def fail(why: str) -> None:
    """The widgets take over, for the rest of this start."""
    logger.error("Settings by its own widgets: %s", why)
    _s["failed"] = why or "failed"
    host, _s["host"] = _s["host"], None
    if host is None:
        return
    nav = host.nav
    host.leave()
    if nav is not None:
        try:
            nav.as_widgets()
        except RuntimeError:  # gone meanwhile
            pass
        except Exception:
            logger.exception("Settings by its own widgets")


# --- called as a Preferences is made, shown, closed and deleted (prefswindow, prefskeep) --------------------------


@guard.safe(None)
def attach(nav: Any) -> None:
    """A new Preferences: drawn by the web page if that was up as it began (unseen.py), else by its widgets."""
    nav.web = None
    if not nav.data:
        make()
    elif not ready():
        nav.as_widgets()
    else:
        nav.web = _s["host"]
        nav.web.join(nav)


def release(prefs: Any) -> None:
    """Before a Preferences is deleted."""
    host = _s["host"]
    if host is not None and host.nav is not None and host.nav.prefs is prefs:
        host.leave()


@guard.safe(None)
def closed(nav: Any) -> None:
    if getattr(nav, "web", None) is not None:
        nav.web.rest()


@guard.safe(None)
def reopened(nav: Any) -> None:
    """The Preferences kept from before, shown again."""
    host = getattr(nav, "web", None)
    if host is not None and host.alive():
        host.fresh()
        host.changed()
    elif getattr(nav, "data", False):  # (its pages are data, which only the web page draws)
        attach(nav)


@guard.safe(None)
def again() -> None:
    """What the page on the screen shows has come: drawn now, not at its next look in a second."""
    host = _s["host"]
    if host is not None and host.shown:
        host.soon.start()


@guard.safe(None)
def retheme() -> None:
    host = _s["host"]
    if host is not None and host.ready and host.alive():
        host.retheme()


# --- the web view -------------------------------------------------------------------------------------------------


def make() -> None:
    """The web view, on a shelf: a hidden child of the main window."""
    if not wanted() or (_s["host"] is not None and _s["host"].alive()):
        return
    import aqt
    from aqt.qt import QWidget
    from aqt.webview import AnkiWebView

    from ..system import webshare
    from ..ui import textsize
    from . import webpage
    from .webhost import Host

    shelf = QWidget(aqt.mw)
    shelf.hide()
    with webshare.together():
        web = AnkiWebView(parent=shelf, title="kioku settings")
    web.setMinimumHeight(1)
    web.requiresCol = False  # (Anki drops a page's messages while the collection is closed: a full sync)
    host = _s["host"] = Host(web, shelf, fail)
    web.set_bridge_command(host.told, host)
    # Qt's scale, not the cards' Text Size: the page's px are Qt's, and its text sizes come from textsize
    web.setZoomFactor(1 / textsize.factor())
    web.page().setBackgroundColor(webpage.ground())
    web.setHtml(webpage.html())


@guard.safe(None)
def _spare() -> None:
    """Made ready, but not in the middle of a review, which a new web view holds up for a moment: once it is over."""
    if wanted() and _s["host"] is None:
        _s["later"] = reviewing()
        if not _s["later"]:
            make()


def _soon() -> None:
    from aqt.qt import QTimer

    QTimer.singleShot(SPARE_MS, _spare)


def _state_changed(new: str, _old: str) -> None:
    if _s["later"] and new != "review":
        _s["later"] = False
        _soon()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.profile_did_open.append(_soon)
    gui_hooks.state_did_change.append(_state_changed)
