"""How much room a Browse window has: what the modules of this package go by."""

from __future__ import annotations

from typing import Any

PHONE = 600  # Qt px of width; under it Kioku shows a window as on a phone (its windows._phone_width)


def upright(browser: Any) -> bool:
    """A phone held upright: the sidebar takes most of the width."""
    from ..decks import sidebar

    return browser.width() < PHONE and not sidebar.tablet()
