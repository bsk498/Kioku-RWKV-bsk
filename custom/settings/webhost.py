"""The web view that draws Settings, lent to one Preferences at a time (webprefs.py makes it).

`Host` keeps its page on what the Preferences in front shows. It sends what webreader.Reader makes of that, webpage.py's
script draws it, and a tap there comes back to the row it was on (`Host.work`). What can't be put into rows (Anki's
Experimental page, a web page itself) is shown by its own widgets.

Sent as {key, pin, b}: the page, the picture over it, its blocks. Told back: "kc:{n, id, do, v}", the n-th thing told,
the row, what was done, its value. The page gets n back with the rows as they are then, and knows which taps are in.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

from aqt.qt import QTimer

from ..config import on, save
from ..core import guard
from ..core.state import in_front
from ..ui import fit, look
from . import pictures, undo, webpage
from .webreader import Reader, Unsuited

logger = logging.getLogger(__name__)

READY_MS = 2500  # the page has this long to start, and to show what it was sent
TRIES = 3  # what isn't answered is sent this often
SLIDE_MS = 470  # the next page has slid in: what is out of sight on it can be drawn
POLL_MS = 1000  # values that change by themselves (Live Usage, the sync server) are looked at this often


def _json(v: Any) -> str:
    return json.dumps(v, separators=(",", ":"))


class Told(str):
    """JSON already."""


class Host:
    """The web view, lent to one Preferences at a time."""

    def __init__(self, web: Any, shelf: Any, fail: Callable[[str], None]) -> None:
        self.web, self.shelf = web, shelf
        self.fail = fail  # the page can't draw Settings: the widgets take over
        self.ready = False
        self.nav: Any = None
        self.shown = False  # the web page, not the widgets, is what is on the screen
        self.sent: Any = ""  # the page as last sent
        self.top: Any = None  # the page's widget
        self.live: Any = None  # a page's own readings (Live Usage)
        self.ids: dict[int, Any] = {}
        self.pics: dict[str, Any] = {}  # the pictures the page has
        self.seen = 0  # the last thing the page told
        self.scrolled = False
        self.resting = False  # the window has closed, and a tap may still arrive
        self.quick = True  # the next page comes without a slide
        self.entries: Any = None  # the search's, once the page has them
        self.touched = 0.0
        self.doing = 0  # what the page told last, while it is done
        self.tries = 0
        self.soon, self.poll, self.late, self.slide = QTimer(), QTimer(), QTimer(), QTimer()
        for timer, fn, ms, once in (
            (self.soon, self.push, 0, True),
            (self.slide, self.push, SLIDE_MS, True),
            (self.poll, self.push, POLL_MS, False),
            (self.late, self.silent, READY_MS, True),
        ):
            timer.setInterval(ms)
            timer.setSingleShot(once)
            timer.timeout.connect(fn)

    def alive(self) -> bool:
        try:
            self.web.objectName()
            return True
        except RuntimeError:  # deleted with the window it was in
            return False

    def js(self, name: str, *args: Any) -> None:
        self.web.eval(f"kc.{name}({', '.join(a if isinstance(a, Told) else _json(a) for a in args)})")

    # --- a Preferences comes and goes ----------------------------------------------------------------------

    def join(self, nav: Any) -> None:
        if self.nav is not None and self.nav is not nav:
            self.leave()
        self.nav = nav
        self.entries = None  # (another Preferences' settings)
        self._forget()
        tabs = nav.tabs
        box = tabs.parentWidget().layout()
        box.insertWidget(box.indexOf(tabs), self.web, 1)
        self.fresh()
        self.changed()

    def _forget(self) -> None:
        """The pictures of the last Preferences' widgets, which the page would keep until Kioku ends."""
        gone = [name for name in self.pics if name.startswith("p")]
        if gone:
            for name in gone:
                del self.pics[name]
            self.js("forget", gone)

    def fresh(self) -> None:
        """At its list, at the top, with nothing searched for."""
        self.top, self.sent, self.quick, self.scrolled, self.resting = None, "", True, False, False
        self.look()
        self.js("fresh")

    def leave(self) -> None:
        """Back on its shelf, before the window it is in goes."""
        nav, self.nav, self.top = self.nav, None, None
        self.rest()
        self.ids = {}
        self.shown = False  # (left on, it would stay hidden in the next Preferences: every page of Settings blank)
        try:
            self.web.hide()
            self.web.setParent(self.shelf)
        except RuntimeError:
            pass
        if nav is not None:
            nav.web = None

    def rest(self) -> None:
        """The window closed."""
        self.resting = True
        self.soon.stop()
        self.poll.stop()
        self.late.stop()
        self.slide.stop()
        self._live(None)

    # --- what is on the screen -----------------------------------------------------------------------------

    def _live(self, top: Any) -> None:
        old, self.live = self.live, getattr(top, "kc_live", None)
        if old is not self.live:
            for part, shown in ((old, False), (self.live, True)):
                if part is not None:
                    try:
                        part.shown(shown)
                    except Exception:
                        logger.exception("a page's own readings")

    def _widgets(self, shown: bool) -> None:
        """The page by its own widgets, or by the web page."""
        self.shown = not shown
        self.web.setVisible(not shown)
        self.nav.tabs.setVisible(shown)
        if shown:
            self.nav.end_room()

    @guard.safe(None)
    def changed(self) -> None:
        """Another page (PrefsNav): the tabs have turned to it already, unseen."""
        if self.nav is None or self.resting:
            return
        top = self.nav.tabs.currentWidget()
        self._live(top)
        self.top, self.sent = top, ""
        self.seen = max(
            self.seen, self.doing
        )  # (no row of this page waits for an answer: it needn't be sent again for one)
        self.slide.start()
        self.push()

    @guard.safe(None)
    def push(self) -> None:
        """The page as it is now, if that isn't what the web page has."""
        if self.nav is None or self.top is None:
            return
        reader = Reader(self.width(), self.pics, self.web.height() if self.slide.isActive() else 0)
        try:
            page = reader.page(self.top)
        except Unsuited as e:
            logger.info("%s keeps its own widgets (%s)", self.nav.prefs.windowTitle(), e)
            self.poll.stop()
            self._widgets(True)
            return
        except RuntimeError:  # its widgets are gone
            return
        except Exception as e:
            logger.exception("a settings page")
            self.fail(f"{type(e).__name__}: {e}")
            return
        self.ids.update(reader.ids)
        if not reader.left:
            self.slide.stop()
        if not self.shown or self.web.isHidden():
            self._widgets(False)
        self._watch()
        if reader.new:
            self.js("pics", reader.new)
        now = _json(page)
        if (now, self.seen) == self.sent:
            return
        self.sent = (now, self.seen)
        self.js("show", Told(now), self.seen, self.quick or not on("slide_pages"))
        self.quick = False
        self.late.start()

    def _watch(self) -> None:
        """Looked at again every second, unless only a finger changes the page: that is a push of its own."""
        model = getattr(self.top, "kc_page", None)
        if model is not None and not model.moves():
            self.poll.stop()
        elif not self.poll.isActive() and self.nav.prefs.isVisible():  # (kept while closed: PrefsNav.after_show)
            self.poll.start()

    @guard.safe(None)
    def silent(self) -> None:
        """No answer to what was sent: sent again, as iOS stops the page while Kioku is behind another app."""
        if self.nav is None or not self.web.isVisible() or not in_front():
            self.sent = ""  # (nor does a page nobody sees: Settings closed)
            return
        self.tries += 1
        if self.tries >= TRIES:
            self.fail("the page did not answer")
            return
        self.sent = ""
        self.push()

    def width(self) -> int:
        """A card's width in Qt px, which are the page's px."""
        w = self.web.width() if self.shown else 0
        if w <= 0:
            w = self.nav.prefs.contentsRect().width()
        return max(200, min(w, fit.column() + 2 * look.INSET) - 2 * look.INSET)

    def look(self) -> None:
        self.js("look", webpage.look(getattr(self.nav, "low", 0)))

    def retheme(self) -> None:
        self.web.page().setBackgroundColor(webpage.ground())
        for w in self.ids.values():
            pictures.stale(w)
        self.look()
        self.soon.start()

    # --- what the page tells -------------------------------------------------------------------------------

    def told(self, message: str) -> Any:
        if not message.startswith("kc:"):
            return False
        m = json.loads(message[3:])
        what, v = m["do"], m["v"]
        if what == "error":
            logger.error("the settings page: %s", v)  # (if it can't go on, `silent` sees that)
        elif what == "ready":  # (again, when iOS had ended the page's process)
            again, self.ready = self.ready, True
            self.pics.clear()
            if again and self.nav is not None:
                self.fresh()
                self.changed()
        elif what == "shown":
            self.late.stop()
            self.tries = 0
        elif what == "busy":
            self.touched = time.monotonic()
        elif what == "title":
            self.scrolled = bool(v)
            if self.nav is not None:
                self.nav.bar.list_title()
        elif what == "index":
            QTimer.singleShot(0, self.index)
        else:  # (not inside the page's own call: a tap may ask something, and wait for the answer)
            QTimer.singleShot(0, lambda: self.work(m["n"], m["id"], what, v))
        return None

    @guard.safe(None)
    def index(self) -> None:
        """The search was touched: the names of all settings. Every page has to be built for them, in steps."""
        nav = self.nav
        if nav is None or nav.search is None:
            return
        if nav.search.entries is None:
            from .warm import Warm

            if nav.warm is None or not nav.warm.todo:
                nav.warm = Warm(nav, self.index)
            return
        self.entries = nav.search.entries
        self.js("index", [[e.title, " › ".join(e.path)] for e in self.entries])

    @guard.safe(None)
    def work(self, n: int, key: Any, what: str, v: Any) -> None:
        if self.nav is None:
            return
        self.touched = time.monotonic()
        self.doing = int(n)
        try:
            if isinstance(key, str):  # a search's result
                self.entries[int(key[1:])].go()
                return
            if what == "fold":  # the preview over the page put away or brought back: for every page that has one
                save({"previews_folded": bool(v)})
                return
            w = self.ids.get(int(key))
            if w is not None:
                with undo.called(self.name(w, int(key))):
                    undo.act(w, what, v)
        except RuntimeError:  # its page was made again meanwhile
            pass
        finally:
            self.seen, self.doing = max(self.seen, int(n)), 0
            if self.nav is not None and what != "done":
                self.soon.start()

    def name(self, w: Any, key: int) -> str:
        """What the page calls this row, or the row that this control is in. A single word (Again, Left, Show) says
        too little by itself: the heading over it comes first."""
        own = getattr(w, "title", "") or getattr(w, "name", "")
        name = own if isinstance(own, str) else ""
        page = json.loads(self.sent[0]) if self.sent else {}
        top = over = str(self.nav.prefs.windowTitle())
        for block in page.get("b", ()):
            if block["k"] in ("h1", "h2", "gap"):
                over = block.get("t") or top
            for row in block.get("r", ()):
                if row.get("id") == key or any(c.get("id") == key for c in row.get("c", ())):
                    name = name or row.get("t", "")
                    return f"{over} › {name}" if name and " " not in name and over not in ("", name) else name
        return name

    def reveal(self, row: Any) -> None:
        """A search's result: its row in sight, lit for a moment."""
        if self.shown and row is not None and self.ids.get(row.n) in (row, getattr(row, "w", row)):
            self.js("reveal", row.n)
