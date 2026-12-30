"""Putting something around one of Anki's or Kioku's own functions.

    @around(Reviewer, "nextCard")
    def next_card(plain, self):
        plain(self)      # Anki's, or what an earlier feature made of it
        _shown(self)

The one way the kit changes a function that has no hook. A name that an update moved raises at once: the feature is then
left out and named in Diagnostics, and Anki's own way stays (start.run). Installing twice changes nothing, and
`points()` lists everything the kit has put itself around: what to look at when a new Kioku comes.

Qt's slots: Qt sees that a slot takes fewer arguments than its signal has only from the slot itself, and what is put
here takes any number. For a method that a signal calls, name the arguments that don't matter: `def pressed(plain,
self, *_more)`.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import Any

_points: list[tuple[str, str]] = []


def _whose(fn: Any) -> str:
    """Where a function of the kit's is: what tells one that is put twice from two alike."""
    code = getattr(fn, "__code__", None)
    line = f":{code.co_firstlineno}" if code is not None else ""
    return f"{getattr(fn, '__module__', '?')}.{getattr(fn, '__qualname__', repr(fn))}{line}"


def around(owner: Any, name: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Calls to owner.name, a class's or a module's, go to the function below, with the one that was there as
    `plain`."""
    where = f"{getattr(owner, '__name__', owner)}.{name}"

    def put(fn: Callable[..., Any]) -> Callable[..., Any]:
        kept = inspect.getattr_static(owner, name, None)
        plain = getattr(owner, name, None)
        if plain is None:
            raise AttributeError(f"{where} isn't there: an update moved it")
        by = getattr(fn, "_kc_by", None) or _whose(fn)
        there = plain
        while there is not None:
            if getattr(there, "_kc_by", None) == by:
                return there
            there = getattr(there, "__wrapped__", None)

        @functools.wraps(plain)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            return fn(plain, *args, **kwargs)

        wrapped._kc_by = by  # type: ignore[attr-defined]
        # (`plain` of a class method knows its class already: called on an object, that isn't given)
        loose = isinstance(kept, (staticmethod, classmethod))
        setattr(owner, name, staticmethod(wrapped) if loose else wrapped)
        _points.append((where, by))
        return wrapped

    return put


def after(owner: Any, name: str, then: Callable[[], Any]) -> None:
    """then() each time owner.name has run, also when that raised."""

    def run(plain: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return plain(*args, **kwargs)
        finally:
            then()

    run._kc_by = _whose(then)  # type: ignore[attr-defined]
    around(owner, name)(run)


def points() -> list[tuple[str, str]]:
    """(Anki's or Kioku's function, the kit's one around it), in the order they were put there."""
    return list(_points)
