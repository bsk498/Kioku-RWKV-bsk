"""Game controller buttons arrive once (`pad_presses_once`; Phone › Gestures › Controller Buttons Once; acts only while
Kioku's gamepad support is on).

Kioku reads controllers through Apple's Game Controller framework (kioku_platform.gamepad) and runs the action bound to
each button. Since iOS/iPadOS 26 the system can also turn controller input into UIKit "presses" with no keyboard key
attached (arrows, select, menu, play/pause), and each button then arrives twice. Qt's iOS view turns such presses into
Qt key events by their type, whether or not they carry a key. In Kioku that meant that every D-pad press also moved the
keyboard focus (and in the button picker of Controls… flipped the Question / Answer / Both choice, so a binding was
saved for the wrong side), that Menu opened a context menu and Select pressed whatever had focus, and that a press while
studying ran its action and Anki's key for it.

Here the presses with no key are dropped before Qt sees them (SDL settled on the same; a GCEventInteraction on the
window had no effect there). Hardware keyboard presses always carry a key and are untouched. Qt's view (QUIView) and its
text responders (QIOSTextResponder) get the filter; presses that reach a web view first are passed up to Qt's view,
where they're dropped.

A D-pad that the controller's own report leaves out, but iOS sends as keyless presses, is taken from those (`_relay`).
The first press of each button in a session goes to the log, with where it came from; the first drop too.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from ctypes import c_void_p
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, patch
from . import padturn

logger = logging.getLogger(__name__)

CLASSES = (b"QUIView", b"QIOSTextResponder")
SELECTORS = (
    b"pressesBegan:withEvent:",
    b"pressesChanged:withEvent:",
    b"pressesEnded:withEvent:",
    b"pressesCancelled:withEvent:",
)
PRESS_TYPES = {0: "up", 1: "down", 2: "left", 3: "right", 4: "select", 5: "menu", 6: "play/pause"}
# a press's type: the controller's name for it
DIRECTIONS = {"up": "Up", "down": "Down", "left": "Left", "right": "Right"}
RELAY_MS = 80  # the controller's own report of the same press has come by then
STICK_S = 0.5  # iOS may send the left stick as presses too: this long after it, one is a copy


@dataclass
class _Pad:
    """What the controller's own report has said so far."""

    dpad: bool = False  # it has the D-pad
    own_at: dict[str, float] = field(default_factory=dict)  # direction: when it last had it down
    told: set[str] = field(default_factory=set)  # buttons whose first press is in the log


_pad = _Pad()
_hooks: list[Any] = []  # (C hook, the original), kept alive
_dropped = False  # one was, and the log has it
_listening = False  # Kioku's own report comes past here


def active() -> bool:
    if not on("pad_presses_once"):
        return False
    try:
        from kioku import gamepad

        pads = gamepad.instance()
        return pads is not None and bool(pads.settings.enabled)
    except Exception:
        return False


# --- iOS's presses --------------------------------------------------------------------------------------------------


def _sorted(presses: int) -> tuple[list[Any], list[str]]:
    """(the presses with a key, the types of those without)."""
    from rubicon.objc import ObjCInstance
    from rubicon.objc.runtime import objc_id, send_message

    keyed, keyless = [], []
    for press in ObjCInstance(objc_id(presses)).allObjects():
        key = send_message(press, "key", restype=objc_id, argtypes=[])
        if getattr(key, "value", key):
            keyed.append(press)
        else:
            kind = int(send_message(press, "type", restype=ctypes.c_long, argtypes=[]))
            keyless.append(PRESS_TYPES.get(kind, str(kind)))
    return keyed, keyless


def _without_copies(presses: int, selector: bytes) -> int:
    """The set of presses Qt may have: this one, one without the keyless, or 0 (none is left)."""
    global _dropped
    if not presses or not active():
        return presses
    keyed, keyless = _sorted(presses)
    if not keyless:
        return presses
    if not _dropped:
        _dropped = True
        logger.info(
            "controller presses: iOS also sent %s as keyless presses; dropped (the controller's own report is used)",
            ", ".join(keyless),
        )
    _relay(keyless, selector)
    if not keyed:
        return 0
    from rubicon.objc import ObjCClass

    return ObjCClass("NSSet").setWithArray_(keyed).ptr.value


def _install_on(objc: Any, cls: Any, selector: bytes) -> bool:
    signature = ctypes.CFUNCTYPE(None, c_void_p, c_void_p, c_void_p, c_void_p)
    sel = objc.sel_registerName(selector)
    inherited = objc.class_getInstanceMethod(cls, sel)
    if not inherited:
        return False
    slot: list[Any] = [None]

    def hook(receiver: int, cmd: int, presses: int, event: int) -> None:
        try:
            left = _without_copies(presses, selector)
        except Exception:
            logger.exception("controller presses")
            left = presses
        if left or not presses:
            slot[0](receiver, cmd, left, event)

    c_hook = signature(hook)
    if objc.class_addMethod(cls, sel, ctypes.cast(c_hook, c_void_p), b"v@:@@"):
        original = objc.method_getImplementation(inherited)
    else:
        original = objc.method_setImplementation(objc.class_getInstanceMethod(cls, sel), ctypes.cast(c_hook, c_void_p))
    slot[0] = signature(original)
    _hooks.append((c_hook, slot))
    return True


@guard.safe(None)
def _filter_presses() -> None:
    if sys.platform != "ios" or _hooks:
        return
    from ..core import objc as objc_mod

    objc = objc_mod.lib()
    done = []
    for name in CLASSES:
        cls = objc.objc_getClass(name)
        if cls and all(_install_on(objc, cls, sel) for sel in SELECTORS):
            done.append(name.decode())
    logger.info("controller presses: filter on %s", ", ".join(done) or "nothing (no Qt view classes)")


# --- the controller's own report ------------------------------------------------------------------------------------


def _relay(types: list[str], selector: bytes) -> None:
    """A direction iOS sends, where the controller's own report has no D-pad."""
    from aqt.qt import QTimer

    from kioku import gamepad

    if selector.startswith(b"pressesChanged") or not _listening:
        return
    down = selector.startswith(b"pressesBegan")

    def late(name: str) -> None:
        pads = gamepad.instance()
        # (from the left stick, which iOS may send as well, it is down already or just was)
        own = _pad.dpad or time.monotonic() - _pad.own_at.get(name, -9.0) < STICK_S
        if pads is not None and not (down and own):
            pads.button(name, down, "press")

    for kind in types:
        if kind in DIRECTIONS:
            QTimer.singleShot(RELAY_MS, lambda name=DIRECTIONS[kind]: late(name))


def _listen() -> None:
    """What `_relay` needs to know of the controller's own report, and each button's first press for the log."""
    global _listening
    from kioku import gamepad

    @patch.around(gamepad.Gamepads, "button")
    def button(plain: Any, self: Any, name: str, pressed: bool, source: str = "button") -> None:
        kind = source.partition(":")[0]
        if kind == "dpad":  # (not padstick's "hat", which a stick's first push can be too)
            _pad.dpad = True
        if pressed and kind != "press":
            _pad.own_at[name] = time.monotonic()
        if pressed and name not in _pad.told:
            _pad.told.add(name)
            _first(self, name, kind)
        plain(self, name, pressed, source)

    _listening = True


@guard.safe(None)
def _first(pads: Any, name: str, kind: str) -> None:
    held = padturn.in_hand(name)
    turned = f" ({held} as it is held)" if held != name else ""
    logger.info("controller: first %s%s, from %s: %s", name, turned, kind, pads.action_for(held) or "does nothing here")


def _map_elements() -> None:
    """Kioku's controller reader looks up the element the Game Controller framework reports as changed: the D-pad, a
    stick, a trigger or a button. Also map the D-pad's four direction buttons and each stick's axes to the same entries,
    in case iOS reports those instead (then the D-pad works only through the keyless presses dropped above). An element
    still unknown is logged once by class."""
    from kioku_platform import gamepad as platform_pad
    from kioku_platform.webview import prop

    address = platform_pad._address
    unknown: set[str] = set()

    @guard.safe(None)
    def map_parts(pad: Any) -> None:
        for entry in list(pad.elements.values()):
            kind, _name, what = entry
            if kind in ("dpad", "stick"):
                for part in what.values() if kind == "dpad" else what:
                    pad.elements.setdefault(address(part), entry)

    @patch.around(platform_pad._Pad, "__init__")
    def made(plain: Any, self: Any, controller: Any) -> None:
        plain(self, controller)
        map_parts(self)

    @patch.around(platform_pad._Pad, "_changed")
    def changed(plain: Any, self: Any, pad: Any, element: Any) -> Any:
        try:
            if address(element) not in self.elements:
                from rubicon.objc import ObjCInstance
                from rubicon.objc.runtime import objc_id

                name = str(prop(ObjCInstance(objc_id(address(element))), "className"))
                if name not in unknown:
                    unknown.add(name)
                    logger.info("controller: change on an element Kioku doesn't read (%s)", name)
        except Exception:
            pass
        return plain(self, pad, element)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_filter_presses)
    guard.safe(None)(_listen)()  # whatever the switch says now: it can be turned on later
    if sys.platform == "ios" and on("pad_presses_once"):
        _map_elements()  # before Kioku's gamepad support starts (main_window_did_init)
