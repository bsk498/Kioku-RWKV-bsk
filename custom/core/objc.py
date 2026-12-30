"""Methods of Objective-C classes that aren't Kioku's Python, answered here first (iOS only).

Qt's view controller and scene delegate, and Kioku's navigation delegate, are asked by iOS and have no hook for it.
`override` puts a small ctypes function in the place of one of their methods; what was there runs when it asks for it.
"""

from __future__ import annotations

import ctypes
import logging
from collections.abc import Callable
from ctypes import c_bool, c_char_p, c_void_p
from functools import cache
from typing import Any

logger = logging.getLogger(__name__)

_overridden: dict[
    tuple[bytes, bytes], tuple[Any, Any]
] = {}  # (ours, theirs) by class and method: both have to stay alive
_missing: set[tuple[bytes, bytes]] = set()


@cache
def lib() -> Any:
    """Apple's runtime, with the types of the calls used here."""
    objc = ctypes.CDLL("/usr/lib/libobjc.dylib")
    for name, answers, takes in (
        ("objc_getClass", c_void_p, [c_char_p]),
        ("sel_registerName", c_void_p, [c_char_p]),
        ("class_getInstanceMethod", c_void_p, [c_void_p, c_void_p]),
        ("class_addMethod", c_bool, [c_void_p, c_void_p, c_void_p, c_char_p]),
        ("method_getImplementation", c_void_p, [c_void_p]),
        ("method_setImplementation", c_void_p, [c_void_p, c_void_p]),
        ("method_getTypeEncoding", c_char_p, [c_void_p]),
    ):
        function = getattr(objc, name)
        function.restype, function.argtypes = answers, takes
    return objc


def override(cls: bytes, selector: bytes, answers: Any, takes: tuple[Any, ...], ours: Callable[..., Any]) -> bool:
    """-[cls selector] is ours(plain, *arguments) from now on, once however often it is asked for; plain() runs what was
    there with the same arguments. If ours fails, what was there runs, unless it did already. False: iOS or Qt has no
    such method any more."""
    if (cls, selector) in _overridden:
        return True
    objc = lib()
    owner, name = objc.objc_getClass(cls), objc.sel_registerName(selector)
    method = objc.class_getInstanceMethod(owner, name) if owner else None
    if not method:
        if (cls, selector) not in _missing:
            _missing.add((cls, selector))
            logger.warning("no -[%s %s]: not changed", cls.decode(), selector.decode())
        return False
    kind = ctypes.CFUNCTYPE(answers, c_void_p, c_void_p, *takes)
    theirs = kind(objc.method_getImplementation(method))

    def answer(receiver: int, command: int, *arguments: Any) -> Any:
        given: list[Any] = []

        def plain() -> Any:
            given.append(theirs(receiver, command, *arguments))
            return given[-1]

        try:
            return ours(plain, *arguments)
        except Exception:
            logger.exception("-[%s %s]", cls.decode(), selector.decode())
            return given[-1] if given else plain()

    c_answer = kind(answer)
    at = ctypes.cast(c_answer, c_void_p)
    _overridden[cls, selector] = c_answer, theirs
    # Added to the class if it only inherits the method: changed where that is, it would be every such class's.
    if not objc.class_addMethod(owner, name, at, objc.method_getTypeEncoding(method)):
        objc.method_setImplementation(method, at)
    return True
