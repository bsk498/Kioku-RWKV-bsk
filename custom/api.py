"""What an add-on may ask of the kit. These names stay; everything else in the package can move.

try:
    from kioku.custom import api
except ImportError:
    api = None  # Anki on a computer, or a Kioku without the kit
"""

from __future__ import annotations

from typing import Any

from . import config


def slides() -> bool:
    """Whether settings pages slide in (Slide Between Pages)."""
    return config.on("slide_pages")


def slide_cover(host: Any, old: Any, forward: bool, colour: Any, ms: int) -> Any:
    """The slide from `old`, a picture of the page that goes, moved by the iPhone itself. None where that can't be."""
    from .settings import nativeslide

    return nativeslide.cover(host, old, forward, colour, ms)


def coast(area: Any) -> None:
    """A flick in this scroll area runs out as in the iPhone's own lists."""
    from .input import flicks

    flicks.coast(area)


def deck_name() -> str:
    """The current deck's name without asking the collection, which RWKV may be holding; "" when it isn't at hand."""
    from .decks import inplace

    return inplace.deck_name()


def known(what: str) -> Any:
    """What the screen in front was made from and still holds: "day" (today's number and its end) or "queued"; else
    None."""
    from .decks import inplace

    return inplace.known(what)
