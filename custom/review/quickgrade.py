"""A graded card is saved without making a window first; part of Speed, no switch of its own.

Anki saves every answer as an operation with a progress window: a dialog with a label, a bar and a style sheet is made
before the save starts, hidden, shown only if the save takes over 0.6 s, and thrown away. The save takes a few ms, so
nobody ever sees it, and making it is the longest single piece of the main thread's work between the tap and the next
card. An operation that starts between two cards gets a stand-in: it keeps what Anki sets on the window (`_Later`), and
the window is made, with all of that, if Anki shows it. The rest is as it is: the operation counts as running, Anki's
timers wait for it, the cursor, the 0.6 s.

The two timers for that window (the cursor's, the 0.6 s) go with it: Anki stops them when the operation is over, but
leaves them the main window's, two more (5 kB) for every card answered, until the app ends.
"""

from __future__ import annotations

import contextlib
import functools
import logging
from typing import Any

from ..core import patch
from ..core.start import after_backend
from ..system import speed
from .askonce import instead

logger = logging.getLogger(__name__)

TIMERS = ("_busy_cursor_timer", "_show_timer")


class _Later:
    """Anki's ProgressDialog, made when it shows."""

    def __init__(self, parent: Any = None) -> None:
        self._parent, self._said, self._window = parent, [], None

    def show(self) -> None:
        import aqt.progress

        window = aqt.progress.ProgressDialog(self._parent)
        for path, args, kwargs in self._said:
            functools.reduce(getattr, path, window)(*args, **kwargs)
        self._window = window
        aqt.mw.progress._win = window
        window.show()

    @property
    def wantCancel(self) -> bool:  # noqa: N802
        return self._window is not None and self._window.wantCancel

    def __getattr__(self, name: str) -> Any:
        if name.startswith("__"):
            raise AttributeError(name)
        return getattr(self._window, name) if self._window is not None else _Said(self._said, (name,))


class _Said:
    """window.form.label.setText("…"), written down."""

    def __init__(self, said: list, path: tuple) -> None:
        self._said, self._path = said, path

    def __getattr__(self, name: str) -> Any:
        return _Said(self._said, (*self._path, name))

    def __call__(self, *args: Any, **kwargs: Any) -> None:
        self._said.append((self._path, args, kwargs))


def _patch() -> None:
    import aqt.progress as progress

    # all three or none: Anki's own _closeWin asks Qt whether the window is gone, which raises for a stand-in
    for name in ("start", "_closeWin", "finish"):
        if not hasattr(progress.ProgressManager, name):
            raise AttributeError(f"ProgressManager.{name} isn't there: an update moved it")

    @patch.around(progress.ProgressManager, "start")
    def start(plain: Any, self: Any, *args: Any, **kwargs: Any) -> Any:
        between = getattr(getattr(self.mw, "reviewer", None), "state", None) == "transition"
        if not (between and self._levels == 0 and speed.enabled()):
            return plain(self, *args, **kwargs)
        try:
            with instead(progress, "ProgressDialog", _Later):
                return plain(self, *args, **kwargs)
        except Exception:
            logger.exception("the progress window's stand-in")
            self._levels = 0
            return plain(self, *args, **kwargs)

    @patch.around(progress.ProgressManager, "_closeWin")
    def close(plain: Any, self: Any) -> None:
        if isinstance(self._win, _Later):
            self._win = None  # never shown: nothing to close
        plain(self)

    @patch.around(progress.ProgressManager, "finish")
    def finish(plain: Any, self: Any) -> None:
        timers = [(name, getattr(self, name, None)) for name in TIMERS]
        plain(self)
        for name, timer in timers:
            if timer is not None and getattr(self, name, None) is None and speed.enabled():
                with contextlib.suppress(RuntimeError):  # (Qt has deleted it: the app is ending)
                    timer.deleteLater()


def install() -> None:
    after_backend("answers saved without a window made first", _patch)
