"""What iOS says to whoever listens (NSNotificationCenter), on the main thread."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

_kept: list[Any] = []  # what iOS calls: nobody else holds on to it


def observe(name: str, heard: Callable[[Any], Any]) -> None:
    """heard(the notification) each time iOS posts one of this name."""
    from kioku_platform.webview import prop
    from rubicon.objc import Block, ObjCClass, at
    from rubicon.objc.runtime import objc_id

    block = Block(heard, None, objc_id)
    center = prop(ObjCClass("NSNotificationCenter"), "defaultCenter")
    queue = prop(ObjCClass("NSOperationQueue"), "mainQueue")
    _kept.extend((block, center.addObserverForName_object_queue_usingBlock_(at(name), None, queue, block)))
