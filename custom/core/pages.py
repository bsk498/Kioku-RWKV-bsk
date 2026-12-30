"""The kit's part in Anki's web pages: what it adds to them, and what they say back.

    pages.dress(_page_content, "Reviewer")    # _page_content(content, context) as Anki makes the card's page
    pages.listen("kc-hold", _held)            # pycmd("kc-hold:menu") in a page calls _held("menu", context)

One callback in each of Anki's two hooks, whatever the number of features: a page is offered only to those that asked
for its screen, and Anki's own messages (every grade is one) pass all of them by with one look at their first letters.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import guard

SIGN = "kc"  # every message of the kit's pages starts with it

_dressers: list[tuple[frozenset[str], Callable[[Any, Any], None]]] = []
_listeners: dict[str, tuple[frozenset[str], Callable[[str, Any], Any]]] = {}


def dress(add: Callable[[Any, Any], None], *screens: str) -> None:
    """add(content, context) for each page of these screens, by the name of Anki's class ("Reviewer", "TopToolbar");
    with none named, for every page. In the order they were asked for."""
    from aqt import gui_hooks

    if _dress not in gui_hooks.webview_will_set_content._hooks:
        gui_hooks.webview_will_set_content.append(_dress)
    if (entry := (frozenset(screens), add)) not in _dressers:
        _dressers.append(entry)


def _dress(content: Any, context: Any) -> None:
    screen = type(context).__name__
    for screens, add in _dressers:
        if not screens or screen in screens:
            try:
                add(content, context)
            except Exception:
                guard.report(add, "a page")


def listen(name: str, act: Callable[[str, Any], Any], *screens: str) -> None:
    """act(what follows the colon, context) when a page of these screens (none named: any page) says pycmd("name") or
    pycmd("name:…"). What it returns is the answer the page gets."""
    from aqt import gui_hooks

    if not name.startswith(SIGN) or ":" in name:
        raise ValueError(f"a message's name starts with {SIGN!r} and has no colon: {name!r}")
    if _listeners.setdefault(name, (frozenset(screens), act)) != (frozenset(screens), act):
        raise ValueError(f"{name!r} is heard by {_listeners[name][1].__module__} already")
    if _hear not in gui_hooks.webview_did_receive_js_message._hooks:
        gui_hooks.webview_did_receive_js_message.append(_hear)


def _hear(handled: tuple[bool, Any], message: str, context: Any) -> tuple[bool, Any]:
    if not message.startswith(SIGN):
        return handled
    name, _, rest = message.partition(":")
    screens, act = _listeners.get(name, (None, None))
    if act is None or screens and type(context).__name__ not in screens:
        return handled
    try:
        return True, act(rest, context)
    except Exception:
        guard.report(act, "a page's message")
        return True, None
