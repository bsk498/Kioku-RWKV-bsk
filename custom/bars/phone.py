"""What the phone says of itself: battery, network, the time as its status bar writes it, and whether that bar shows.

For the group in the top bar (batteryicon.py), the CPU readout and syncs. Each reading asks iOS when it is called, and
is None where iOS doesn't say; a source that isn't there is asked once a run (`_off`).

- The battery to 1 %: the I/O Registry's battery service (iOS's sandbox usually keeps apps out of it), then IOKit's
  power source information, then UIDevice's level in steps of 5 %.
- Wi-Fi or cellular from SCNetworkReachability (a local check, nothing is sent), 5G or LTE from CoreTelephony. iOS
  doesn't give apps the signal's bars.
"""

from __future__ import annotations

import ctypes
import functools
import logging
import sys
import time
from ctypes import c_char_p, c_int, c_long, c_uint, c_uint8, c_uint16, c_uint32, c_void_p
from typing import Any

from ..config import on

logger = logging.getLogger(__name__)

_off: set[str] = set()  # sources that aren't there


def _framework(name: str) -> Any:
    return ctypes.CDLL(f"/System/Library/Frameworks/{name}.framework/{name}")


def _typed(lib: Any, name: str, result: Any, *takes: Any) -> None:
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = result, list(takes)


# --- the battery ------------------------------------------------------------------------------------

CHARGING, FULL = 2, 3  # UIDeviceBatteryState
SERVICES = (b"AppleSmartBattery", b"AppleARMPMUCharger", b"AppleSmartBatteryManager")
# raw charge first (mAh, unrounded), then the percentage the service keeps
CAPACITIES = (("AppleRawCurrentCapacity", "AppleRawMaxCapacity"), ("CurrentCapacity", "MaxCapacity"))


def battery() -> tuple[float | None, int, bool]:
    """Level 0 to 1 (None if unknown), UIDeviceBatteryState, Low Power Mode."""
    if sys.platform != "ios":
        return None, 0, False
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import ObjCClass

        device = prop(ObjCClass("UIDevice"), "currentDevice")
        if not prop(device, "isBatteryMonitoringEnabled"):
            device.setBatteryMonitoringEnabled_(True)
        state = int(prop(device, "batteryState"))
        low = bool(prop(prop(ObjCClass("NSProcessInfo"), "processInfo"), "isLowPowerModeEnabled"))
        level = _registry_level()
        if level is None:
            level = _source_level()
        if level is None:
            level = float(prop(device, "batteryLevel"))
        return (level if level >= 0 else None), state, low
    except Exception:
        logger.exception("battery state")
        return None, 0, False


def _part(described: Any, current_key: str, most_key: str, over: float = 1.0) -> float | None:
    """A capacity in an NSDictionary as a part of the most."""
    from rubicon.objc import at, py_from_ns

    current, most = described.objectForKey_(at(current_key)), described.objectForKey_(at(most_key))
    if current is None or most is None:
        return None
    current, most = float(py_from_ns(current)), float(py_from_ns(most))
    return min(1.0, current / most) if most > 0 and 0 <= current <= most * over else None


@functools.cache
def _registry() -> tuple[Any, Any, int]:
    """IOKit, CoreFoundation and the battery's service (0: none)."""
    iokit, cf = _framework("IOKit"), _framework("CoreFoundation")
    _typed(iokit, "IOServiceMatching", c_void_p, c_char_p)
    _typed(iokit, "IOServiceGetMatchingService", c_uint, c_uint, c_void_p)  # (takes the dictionary)
    _typed(iokit, "IORegistryEntryCreateCFProperties", c_int, c_uint, ctypes.POINTER(c_void_p), c_void_p, c_uint)
    _typed(cf, "CFRelease", None, c_void_p)
    found = (iokit.IOServiceGetMatchingService(0, iokit.IOServiceMatching(name)) for name in SERVICES)
    return iokit, cf, next((service for service in found if service), 0)


def _registry_level() -> float | None:
    if "registry" in _off or sys.platform != "ios":
        return None
    try:
        from rubicon.objc import ObjCInstance
        from rubicon.objc.runtime import objc_id

        iokit, cf, service = _registry()
        props = c_void_p()
        if service:
            iokit.IORegistryEntryCreateCFProperties(service, ctypes.byref(props), None, 0)
        if props.value:
            described = ObjCInstance(objc_id(props.value))
            cf.CFRelease(props.value)  # (rubicon holds its own reference)
            levels = (_part(described, *keys, over=1.05) for keys in CAPACITIES)
            level = next((one for one in levels if one is not None), None)
            if level is not None:
                return level
    except Exception:
        pass
    _off.add("registry")
    return None


@functools.cache
def _sources() -> tuple[Any, Any]:
    iokit, cf = _framework("IOKit"), _framework("CoreFoundation")
    _typed(iokit, "IOPSCopyPowerSourcesInfo", c_void_p)
    _typed(iokit, "IOPSCopyPowerSourcesList", c_void_p, c_void_p)
    _typed(iokit, "IOPSGetPowerSourceDescription", c_void_p, c_void_p, c_void_p)
    _typed(cf, "CFArrayGetCount", c_long, c_void_p)
    _typed(cf, "CFArrayGetValueAtIndex", c_void_p, c_void_p, c_long)
    _typed(cf, "CFRelease", None, c_void_p)
    return iokit, cf


def _source_level() -> float | None:
    if "sources" in _off or sys.platform != "ios":
        return None
    held = []
    try:
        from rubicon.objc import ObjCInstance
        from rubicon.objc.runtime import objc_id

        iokit, cf = _sources()
        info = iokit.IOPSCopyPowerSourcesInfo()
        if not info:
            return None
        held.append(info)
        sources = iokit.IOPSCopyPowerSourcesList(info)
        if not sources:
            return None
        held.append(sources)
        for i in range(cf.CFArrayGetCount(sources)):
            described = iokit.IOPSGetPowerSourceDescription(info, cf.CFArrayGetValueAtIndex(sources, i))
            if described:
                level = _part(ObjCInstance(objc_id(described)), "Current Capacity", "Max Capacity")
                if level is not None:
                    return level
    except Exception as e:
        logger.info("battery to 1 %% unavailable (%s: %s); using UIDevice's 5 %% steps", type(e).__name__, e)
        _off.add("sources")
    finally:
        for one in reversed(held):
            cf.CFRelease(one)
    return None


# --- the network ---------------------------------------------------------------------------------------

REACHABLE, NEEDS_CONNECTION, CELLULAR = 1 << 1, 1 << 2, 1 << 18  # SCNetworkReachabilityFlags
RADIO = {
    "CTRadioAccessTechnologyNR": "5G",
    "CTRadioAccessTechnologyNRNSA": "5G",
    "CTRadioAccessTechnologyLTE": "LTE",
    "CTRadioAccessTechnologyeHRPD": "3G",
    "CTRadioAccessTechnologyCDMAEVDORevB": "3G",
    "CTRadioAccessTechnologyCDMAEVDORevA": "3G",
    "CTRadioAccessTechnologyCDMAEVDORev0": "3G",
    "CTRadioAccessTechnologyHSUPA": "3G",
    "CTRadioAccessTechnologyHSDPA": "3G",
    "CTRadioAccessTechnologyWCDMA": "3G",
    "CTRadioAccessTechnologyCDMA1x": "1X",
    "CTRadioAccessTechnologyEdge": "E",
    "CTRadioAccessTechnologyGPRS": "G",
}


class _Address(ctypes.Structure):
    """sockaddr_in"""

    _fields_ = [
        ("len", c_uint8),
        ("family", c_uint8),
        ("port", c_uint16),
        ("addr", c_uint32),
        ("zero", ctypes.c_char * 8),
    ]


@functools.cache
def _reachability() -> tuple[Any, Any]:
    sc = _framework("SystemConfiguration")
    _typed(sc, "SCNetworkReachabilityCreateWithAddress", c_void_p, c_void_p, ctypes.POINTER(_Address))
    _typed(sc, "SCNetworkReachabilityGetFlags", c_uint8, c_void_p, ctypes.POINTER(c_uint32))
    anywhere = _Address(16, 2, 0, 0)  # 0.0.0.0: "the internet", no lookup
    ref = sc.SCNetworkReachabilityCreateWithAddress(None, ctypes.byref(anywhere))
    if not ref:
        raise OSError("no reachability")
    return sc, ref


def no_network_source() -> bool:
    """iOS can't tell whether there is a connection."""
    return "network" in _off


def network() -> str | None:
    """'wifi', a cellular type ('5G', 'LTE', …, or 'cell'), or None when offline or unknown."""
    if sys.platform != "ios" or "network" in _off:
        return None
    try:
        sc, ref = _reachability()
        flags = c_uint32(0)
        if not sc.SCNetworkReachabilityGetFlags(ref, ctypes.byref(flags)):
            return None
        if not flags.value & REACHABLE or flags.value & NEEDS_CONNECTION:
            return None
        return (_radio() or "cell") if flags.value & CELLULAR else "wifi"
    except Exception:
        logger.warning("network state unavailable", exc_info=True)
        _off.add("network")
        return None


@functools.cache
def _telephony() -> Any:
    from rubicon.objc import ObjCClass

    _framework("CoreTelephony")
    return ObjCClass("CTTelephonyNetworkInfo").alloc().init()


def _radio() -> str | None:
    if "radio" in _off:
        return None
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import py_from_ns

        kinds = prop(_telephony(), "serviceCurrentRadioAccessTechnology")
        found = (RADIO.get(str(kind)) for kind in (py_from_ns(kinds).values() if kinds is not None else ()))
        return next((label for label in found if label), None)
    except Exception:
        logger.warning("cellular type unavailable", exc_info=True)
        _off.add("radio")
        return None


# --- the time, and iOS's own status bar --------------------------------------------------------------------


@functools.cache
def twenty_four() -> bool:
    """The phone has a 24-hour clock (Settings › General › Date & Time). Asked again when Kioku comes back to the front
    (`cache_clear`): it can't change before."""
    if sys.platform != "ios":
        return False
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import ObjCClass, at

        locale = prop(ObjCClass("NSLocale"), "currentLocale")
        pattern = str(ObjCClass("NSDateFormatter").dateFormatFromTemplate_options_locale_(at("j"), 0, locale))
        return "H" in pattern or "k" in pattern
    except Exception:
        return False


def clock() -> str:
    """The time as the status bar shows it: 9:41, with AM or PM if `status_ampm` is on, or 21:41 on a 24-hour phone."""
    now = time.localtime()
    if twenty_four():
        return f"{now.tm_hour:02d}:{now.tm_min:02d}"
    half = ("\u00a0AM", "\u00a0PM")[now.tm_hour >= 12] if on("status_ampm") else ""
    return f"{(now.tm_hour % 12) or 12}:{now.tm_min:02d}{half}"


def status_bar_showing() -> bool | None:
    """Whether iOS shows its status bar now (None if unknown)."""
    if sys.platform != "ios":
        return None
    try:
        import kioku_platform as platform
        from kioku_platform.webview import prop

        manager = prop(prop(platform.key_window(), "windowScene"), "statusBarManager")
        return not bool(prop(manager, "isStatusBarHidden"))
    except Exception:
        return None
