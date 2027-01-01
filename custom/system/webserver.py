"""Anki's local web server, which every page, picture and script comes from, sleeps until a request comes.

- Waitress's loop wakes Python every second, for the whole session, to look for idle connections. Here it sleeps up to
  IDLE_LOOP_SECONDS, and an idle connection closes after 2 to 2.5 minutes instead of 2. (`battery`, on; no row)
- Always on: a listener that is gone is closed. iOS takes an app's listening socket back once it's suspended. Waitress
  then finds the socket ready, fails to accept, logs a traceback and goes round again without a pause: 99 % of a core
  and 6,100 tracebacks a second (offscreen). Kioku starts a new server when the app comes back, but the old loop would
  go on for the rest of the session.
"""

from __future__ import annotations

import logging
import time
from typing import Any

from ..config import on
from ..core import guard
from ..core.patch import around

logger = logging.getLogger(__name__)

ANKIS_SECONDS = 1
IDLE_LOOP_SECONDS = 30
DEAD_ACCEPTS = 20  # so many failed in a row...
DEAD_WINDOW = 2.0  # ...within so many seconds: the listener is gone
LOGGED = 3  # of them as Waitress has it, the others quietly


class LoopTimeout:
    """Waitress's select() timeout, read as a server's loop starts."""

    def __get__(self, settings: Any, _owner: type) -> float:
        return IDLE_LOOP_SECONDS if on("battery") else ANKIS_SECONDS


class Fails:
    """A listener's failed accepts in a row."""

    count = 0
    since = 0.0

    def another(self) -> bool:
        """One more. True: that is what a dead listener does."""
        now = time.monotonic()
        if self.count == 0 or self.count >= DEAD_ACCEPTS:
            self.count, self.since = 0, now
        self.count += 1
        return self.count >= DEAD_ACCEPTS and now - self.since <= DEAD_WINDOW


@guard.safe(None)
def _serve_again() -> None:
    import aqt

    from kioku import mediaserver

    if aqt.mw is not None:
        aqt.mw.taskman.run_on_main(mediaserver.ensure_running)


def _listener_died(server: Any, why: str) -> None:
    """On the server's own loop thread: closed, so that select() stops reporting it. Kioku serves again if it is in
    front. From build 128 on it also ends the old loop, through the pipe that wakes it: the server's own close() would
    close that too, and Kioku then write to whatever file has its number by now. Before, nobody does: the loop ends by
    itself once the pipe is closed."""
    from waitress.wasyncore import dispatcher

    from kioku import mediaserver

    logger.warning("local web server: listener stopped accepting (%s); closed it", why)
    try:
        server.accepting = False
        if hasattr(mediaserver, "_stop"):
            dispatcher.close(server)  # (the listener alone: out of the loop's map, socket closed)
        else:
            server.close()
    except Exception:
        logger.exception("closing the dead listener")
    _serve_again()


def install() -> None:
    from waitress.adjustments import Adjustments
    from waitress.server import BaseWSGIServer

    Adjustments.asyncore_loop_timeout = LoopTimeout()

    @around(BaseWSGIServer, "accept")
    def accept(plain: Any, self: Any) -> Any:
        error = None
        try:
            connection = plain(self)
            if connection is not None:
                self._kc_fails = None
                return connection
        except OSError as e:
            error = e
        fails = getattr(self, "_kc_fails", None) or Fails()
        self._kc_fails = fails
        if fails.another():
            self._kc_fails = None
            _listener_died(self, repr(error) if error else "nothing to accept")
        elif error is not None and fails.count <= LOGGED:
            raise error
        return None
