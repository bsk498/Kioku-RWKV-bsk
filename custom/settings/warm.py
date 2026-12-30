"""Settings' pages got ready while the list is in front, so that a tap opens them at once (`warm_pages`).

One page at a time: the kit's are built and Anki's made into lists, then the search's list of settings. Only where the
widgets draw Settings. The web page needs none of it, a page of rows is made in no time as it is tapped; there the same
steps run for the search alone, once one begins (`then`, called at the end).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from functools import partial
from typing import Any

from . import tabpages
from .phone import SECTIONS

logger = logging.getLogger(__name__)


class Warm:
    """The steps, in time that nobody needs. A page takes 10–60 ms on a computer and several times that on a phone, so
    the first waits until the list has been still for a second: begun as soon as a scroll stopped, it held up the start
    of the next swipe. No step runs while a finger is down or anything moves. They end with the window."""

    STILL_MS = 1000
    STEP_MS = 100
    SEARCH_MS = 10  # between two while someone searches: room for the keyboard's frames

    def __init__(self, nav: Any, then: Callable[[], Any] | None = None) -> None:
        from aqt.qt import QTimer, qconnect

        self.nav = nav
        self.then = then
        self.todo: list[Callable[[], Any]] = []
        if nav.phone is not None:
            self.todo += [partial(nav.phone.page_for, title) for title in SECTIONS]
        if not nav.data:
            self.todo += [partial(self._list, nav.tabs.widget(i)) for i in range(1, nav.tabs.count())]
        if nav.search is not None:
            self.todo.append(nav.search.index)
        self.done = 0
        self.whole = False  # every page is ready (else the window closed first: prefskeep.reopen)
        self.moved = time.monotonic()
        self.timer = QTimer(nav.prefs)
        self.timer.setSingleShot(True)
        qconnect(self.timer.timeout, self._step)
        finished = getattr(nav.prefs, "finished", None)
        if finished is not None:
            qconnect(finished, lambda _c=0: self.todo.clear())
        self.timer.start(0 if then else self.STILL_MS)

    def _list(self, page: Any) -> None:
        tabpages.adopt(tabpages.wrapped(self.nav.tabs, page))

    def _step(self) -> None:
        if not self.todo:
            logger.info("settings pages ready: %d", self.done)
            if self.then is not None and self.whole:
                self.then()
            return
        now = time.monotonic()
        if self.nav.busy():
            self.moved = now
        if self.then is None and (now - self.moved) * 1000 < self.STILL_MS:
            self.timer.start(self.STEP_MS)
            return
        job = self.todo.pop(0)
        try:
            job()
            self.done += 1
        except RuntimeError:  # the window is gone
            self.todo.clear()
            return
        except Exception:
            logger.exception("get a settings page ready")
        self.whole = not self.todo
        self.timer.start(self.STEP_MS if self.then is None else self.SEARCH_MS)
