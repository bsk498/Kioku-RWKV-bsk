"""One method of iOS's looked up, not whole classes.

Kioku drives iOS from Python through rubicon-objc. At the first use of a method by its name rubicon reads every method
of the object's class and of all classes above it (UIView has thousands), copies them from class to class, and lets go
of the classes above at Python's next collection. Apple's runtime finds one method by its name: here it is asked for
the one that is called, and a class keeps the one above it. Rubicon also makes a new C type for each block WebKit hands
over (one for every message from a page and every page load), which ctypes keeps for good, 8 kB each; here there is one
for each of the four kinds of block.

Measured with rubicon's and Kioku's own code on a stand-in for Apple's runtime with tables of about iOS's size: the
three web views of a start 3 ms and 1 MB instead of 46 ms and 24 MB, the first script after a window closed 2 ms
instead of 15, any script to a page 22 us instead of 76, 60 kB less a card.

It has to be in before anything makes a web view. Part of speed.py's switch.
"""

from __future__ import annotations

import functools
import logging
from typing import Any

from ..config import on

logger = logging.getLogger(__name__)

_on = True  # the switch, kept: this is asked several times for every call to iOS


def apply() -> None:
    """After the switch changed."""
    global _on
    _on = on("speed")


def _patch_methods(api: Any) -> None:
    """How rubicon finds an object's method or property by its name."""
    from rubicon.objc.runtime import SEL, libobjc

    objects, classes, bound = api.ObjCInstance, api.ObjCClass, api.ObjCBoundMethod
    find, own_method = objects.__dict__["__getattr__"], classes.__dict__["_cache_method"]
    above = classes.__dict__["superclass"]

    class Plain(bound):  # type: ignore[misc,valid-type]
        """A method without arguments; with some, the longer names that start with this one are looked at."""

        def __call__(self, *args: Any, **kwargs: Any) -> Any:
            if args or kwargs:
                return find(self.receiver, self.name)(*args, **kwargs)
            return self.method(self.receiver)

    def superclass(self: Any) -> Any:
        known = self.__dict__
        if "_kc_above" not in known:
            type.__setattr__(self, "_kc_above", above.fget(self))
        return known["_kc_above"]

    @functools.wraps(own_method)
    def cache_method(self: Any, name: str) -> Any:
        if not _on:
            return own_method(self, name)
        with self.cache_lock:
            method = self.instance_methods.get(name)
            if method is None:
                found = libobjc.class_getInstanceMethod(self, SEL(name))
                if found.value is None:
                    return None
                method = self.instance_methods[name] = api.ObjCMethod(found)
            return method

    @functools.wraps(find)
    def get(self: Any, name: str) -> Any:
        if _on and name[:1] != "_":
            cls = self.objc_class
            if name[-1:] == "_":  # load_withOptions_: the whole name of a method
                method = cls._cache_method(name.replace("_", ":"))
                if method is not None:
                    return bound(method, self)
            elif "_" not in name:
                method = cls._cache_property_accessor(name)
                if method is not None:
                    return method(self)
                method = cls._cache_method(name)
                if method is not None:
                    plain = Plain(method, self)
                    plain.name = name
                    return plain
        return find(self, name)

    classes.superclass, classes._cache_method, objects.__getattr__ = property(superclass), cache_method, get


def _patch_rubicon() -> None:
    """Not through patch.around: these run for every call to iOS, and two of them aren't plain functions."""
    from rubicon.objc import api

    places = [(api.ObjCClass, "superclass"), (api.ObjCClass, "_cache_method"), (api.ObjCInstance, "__getattr__")]
    rubicons = [(owner, name, owner.__dict__[name]) for owner, name in places]
    one_type = api.create_block_descriptor_struct
    try:
        _patch_methods(api)
        api.create_block_descriptor_struct = functools.lru_cache(maxsize=None)(one_type)
        # one of each: a class's method with arguments, methods without, a property
        text = api.NSString.stringWithString_(api.at("abc"))
        if text.length != 3 or api.NSObject.alloc().init() is None:
            raise RuntimeError("rubicon's look-ups gave something else")
    except Exception:
        for owner, name, its in rubicons:
            setattr(owner, name, its)
        api.create_block_descriptor_struct = one_type
        raise


def install() -> None:
    apply()
    try:
        _patch_rubicon()
    except ImportError as e:  # (without Kioku's iOS layer)
        logger.info("not here: %s", e)
