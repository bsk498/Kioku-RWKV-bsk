"""Kit code that fails is logged once and keeps running (always on).

Left alone, an error in the kit would reach the user in one of three ways:

- In a callback of Anki's hooks (a card shown, a page built): the hook takes out the callback that raised and raises
  again, so the error window appears and the feature is gone until Kioku is started again.
- In a Qt event handler written in Python (an event filter, a paintEvent): PyQt hands it to sys.excepthook, Anki's error
  window, once per event; for a paint that is on every frame.
- In what the kit does a moment later (a timer), for a window that closed in between, which is nothing to tell anyone.

So the kit's callbacks are wrapped where they sit in Anki's hooks (`wrap_hooks`; a filter's failing step passes its
value on unchanged), its event handlers carry `safe`, and `_no_gone_windows` stands before Anki's error window. The
traceback goes to kioku.log once per function, later ones are counted, and nothing is taken out. Any other error in a
timer or behind a button still shows. Anki's callbacks and other add-ons' are left as they are. Diagnostics says what
was caught (`status`).
"""

from __future__ import annotations

import functools
import logging
import sys
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

PREFIX = "kioku.custom"
_caught: dict[str, int] = {}  # the function's name -> how many times it failed


def _name(fn: Any) -> str:
    module = (getattr(fn, "__module__", "") or "").replace(PREFIX + ".", "")
    return f"{module}.{getattr(fn, '__qualname__', getattr(fn, '__name__', type(fn).__name__))}"


def _first(name: str) -> bool:
    """Count an error in this function; True for its first."""
    _caught[name] = _caught.get(name, 0) + 1
    return _caught[name] == 1


def report(fn: Any, where: str) -> None:
    """Called where the exception is being handled."""
    name = _name(fn)
    if _first(name):
        logger.exception("kept running after an error in %s (%s); later ones are counted, not logged", name, where)


def safe(default: Any = None) -> Callable[[Any], Any]:
    """For a Qt event handler (eventFilter, paintEvent…) or a callback of Kioku's: an exception is logged once and
    default returned (False: the event goes on)."""

    def wrap(fn: Any) -> Any:
        @functools.wraps(fn)
        def run(*args: Any, **kwargs: Any) -> Any:
            try:
                return fn(*args, **kwargs)
            except Exception:
                report(fn, "a Qt event")
                return default

        return run

    return wrap


class _Guarded:
    """A callback of the kit's in one of Anki's hooks. Equal to the callback itself, so that `fn in hook._hooks` and
    `hook.remove(fn)` still find it."""

    def __init__(self, fn: Any, hook: str, is_filter: bool) -> None:
        self.fn, self.hook, self.is_filter = fn, hook, is_filter

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        try:
            return self.fn(*args, **kwargs)
        except Exception:
            report(self.fn, f"hook {self.hook}")
            return args[0] if self.is_filter and args else None

    def __eq__(self, other: Any) -> bool:
        if isinstance(other, _Guarded):
            other = other.fn
        return bool(self.fn == other)

    def __hash__(self) -> int:
        return hash(self.fn)

    def __repr__(self) -> str:
        return f"<guarded {_name(self.fn)}>"


def wrap_hooks() -> int:
    """Wrap those of the kit's callbacks in Anki's hooks that aren't yet; how many that were."""
    try:
        from aqt import gui_hooks
    except Exception:
        return 0
    wrapped = 0
    for name, hook in list(vars(gui_hooks).items()):
        callbacks = getattr(hook, "_hooks", None)
        if not isinstance(callbacks, list):
            continue
        is_filter = type(hook).__name__.endswith("Filter")
        for i, fn in enumerate(callbacks):
            if not isinstance(fn, _Guarded) and (getattr(fn, "__module__", "") or "").startswith(PREFIX):
                callbacks[i] = _Guarded(fn, name, is_filter)
                wrapped += 1
    return wrapped


def _no_gone_windows() -> None:
    """Python's hook for errors that nothing caught (Anki's error window) isn't told of the kit's own work on a widget
    that is gone."""
    shown = sys.excepthook
    if getattr(shown, "_kc_gone", False):
        return

    def hook(kind: Any, error: Any, tb: Any) -> None:
        if kind is RuntimeError and "has been deleted" in str(error) and tb is not None:
            frame = _whose(tb)
            module = str(frame.f_globals.get("__name__", ""))
            if module.startswith(PREFIX):
                name = f"{module[len(PREFIX) + 1 :]}.{frame.f_code.co_qualname}"
                if _first(name):
                    logger.error("left out: %s, for a window that has closed", name, exc_info=(kind, error, tb))
                return
        shown(kind, error, tb)

    hook._kc_gone = True  # type: ignore[attr-defined]
    sys.excepthook = hook


def _whose(tb: Any) -> Any:
    """The frame that did it. ui/textsize.py's setStyleSheet is everyone's: whose work that is, its caller says."""
    while tb.tb_next is not None and tb.tb_next.tb_frame.f_globals.get("__name__") != f"{PREFIX}.ui.textsize":
        tb = tb.tb_next
    return tb.tb_frame


def status() -> str:
    """For Diagnostics."""
    if not _caught:
        return "No errors since Kioku started."
    parts = ", ".join(f"{n} ×{c}" for n, c in sorted(_caught.items(), key=lambda kv: -kv[1])[:6])
    return f"Errors caught and logged since Kioku started (kioku.log): {parts}."


def install() -> None:
    from aqt import gui_hooks

    # (start.py wraps what is there as the kit installs; more comes with the main window and with a profile)
    gui_hooks.main_window_did_init.append(wrap_hooks)
    gui_hooks.profile_did_open.append(wrap_hooks)
    gui_hooks.main_window_did_init.append(_no_gone_windows)  # Anki's own error window is in place by then
