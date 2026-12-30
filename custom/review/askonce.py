"""Something of Anki's in another's place while a block runs (`instead`), and what Anki asks its engine over and over
while it draws a side of the answer bar, asked once (`read_once`).

A question asks for the card's deck options up to three times (whether the timer shows, its limit, the limit again for
the kit), for the timebox three times and for the due counts' switch twice; an answer asks for the intervals' switch
once for each button. Every one is a call or two into the engine on the main thread, and nothing changes them in
between.
"""

from __future__ import annotations

import contextlib
from collections.abc import Iterator
from typing import Any

SETTINGS = frozenset({"timeLim", "dueCounts", "estTimes"})  # of the collection: the timebox, due counts, intervals


class instead:  # noqa: N801  (it reads as what it does: `with instead(obj, "name", value):`)
    """obj.name is value while the block runs: set on obj itself and taken away after (one obj had of its own is put
    back). An object without attributes of its own is left alone. (A class, not a generator: some twenty of these run
    for each card, and it takes half the time.)"""

    __slots__ = ("before", "had", "name", "obj", "own", "value")

    def __init__(self, obj: Any, name: str, value: Any) -> None:
        self.obj, self.name, self.value = obj, name, value
        self.own = getattr(obj, "__dict__", None)

    def __enter__(self) -> None:
        if self.own is not None:
            self.had, self.before = self.name in self.own, self.own.get(self.name)
            setattr(self.obj, self.name, self.value)

    def __exit__(self, *_exc: Any) -> None:
        if self.own is None:
            return
        if self.had:
            setattr(self.obj, self.name, self.before)
        else:
            self.own.pop(self.name, None)


@contextlib.contextmanager
def read_once(col: Any) -> Iterator[None]:
    decks, conf = getattr(col, "decks", None), getattr(col, "conf", None)
    options_read = getattr(decks, "config_dict_for_deck_id", None)
    value_read = getattr(conf, "get_immutable", None)
    options: dict[Any, Any] = {}
    values: dict[Any, Any] = {}

    def config_dict_for_deck_id(did: Any) -> Any:
        if did not in options:
            options[did] = options_read(did)
        return options[did]

    def get_immutable(key: Any) -> Any:
        if key not in SETTINGS:
            return value_read(key)
        if key not in values:
            values[key] = value_read(key)  # (one that isn't there raises KeyError, as Anki's does)
        return values[key]

    with (
        instead(decks if options_read is not None else None, "config_dict_for_deck_id", config_dict_for_deck_id),
        instead(conf if value_read is not None else None, "get_immutable", get_immutable),
    ):
        yield
