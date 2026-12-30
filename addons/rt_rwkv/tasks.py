"""Runs the add-on's work and callbacks so that a failure ends in the log, never in Anki.

Anki runs the background tasks that use the collection one at a time, on one thread: its own too (each
answer, the RWKV queue's refresh, the deck list's counts, the sync when a profile opens). Work that doesn't
touch the collection (a fit, a ranking) says so and runs beside them instead of holding them up.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable


def log(*args) -> None:
    print("[rt_rwkv]", *args)


def call_all(callbacks: Iterable[Callable], *args) -> None:
    """Every callback, whatever the ones before it did."""
    for callback in list(callbacks):
        try:
            callback(*args)
        except Exception as e:
            log("a callback failed:", repr(e))


def in_background(mw, work: Callable, done: Callable, uses_collection: bool = True) -> None:
    """work() on another thread, then done(future) on the main one."""
    if not uses_collection:
        try:
            mw.taskman.run_in_background(work, done, uses_collection=False)
            return
        except TypeError:  # an Anki without uses_collection
            pass
    mw.taskman.run_in_background(work, done)
