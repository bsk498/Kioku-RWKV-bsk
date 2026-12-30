"""What the phone and iOS say about Kioku: its processor time, its memory, the phone's heat and battery.

Each takes a few microseconds, and nothing is sent anywhere. The web pages run in iOS's own WebKit processes and are not
counted.
"""

from __future__ import annotations

import logging
import os
import resource
import sys
import time
from dataclasses import dataclass
from typing import Any, NamedTuple

logger = logging.getLogger(__name__)

HEAT = {0: "Normal", 1: "Fair", 2: "Serious", 3: "Critical"}
HEAT_LOGGED = {0: "nominal", 1: "fair", 2: "serious", 3: "critical"}  # (as iOS calls them, in the logs)


@dataclass(slots=True)
class Sample:
    """One reading."""

    t: float  # time.time()
    cpu: float | None  # % of one core since the reading before
    mem: float | None  # MB
    level: float | None  # the battery, 0 to 1
    charging: bool
    low: bool  # Low Power Mode
    thermal: int | None  # 0 to 3


def cpu_seconds() -> float:
    """The processor time of all of Kioku's threads so far: Python, Qt, Anki's engine and RWKV."""
    used = resource.getrusage(resource.RUSAGE_SELF)
    return used.ru_utime + used.ru_stime


# --- memory -------------------------------------------------------------------------------------

_mach: Any = None  # libSystem with task_info ready; False when it can't be used


def memory_mb() -> float | None:
    """The process's footprint (Mach's phys_footprint, what Xcode and iOS's memory limit count), else its resident
    size."""
    global _mach
    if sys.platform in ("ios", "darwin") and _mach is not False:
        try:
            return _footprint() / 1048576
        except OSError:  # (Mach said no: this reading only)
            logger.debug("no memory footprint", exc_info=True)
        except Exception:
            logger.warning("memory footprint unavailable", exc_info=True)
            _mach = False
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1048576
    except Exception:
        return None


def _footprint() -> int:
    global _mach
    import ctypes

    if _mach is None:
        lib = ctypes.CDLL(None)
        lib.task_info.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32)]
        lib.task_info.restype = ctypes.c_int
        _mach = lib
    task = ctypes.c_uint32.in_dll(_mach, "mach_task_self_").value
    info = (ctypes.c_uint64 * 64)()
    words = ctypes.c_uint32(128)  # its size, in 32-bit words
    if _mach.task_info(task, 22, info, ctypes.byref(words)) != 0:  # TASK_VM_INFO
        raise OSError("task_info")
    # phys_footprint is at byte 144, where iOS gives that much; resident_size at 16
    return info[18] if words.value * 4 >= 152 else info[2]


# --- heat ---------------------------------------------------------------------------------------


def thermal() -> int | None:
    """iOS's own reading of the phone's heat: 0 to 3 (HEAT)."""
    if sys.platform != "ios":
        return None
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import ObjCClass

        return int(prop(prop(ObjCClass("NSProcessInfo"), "processInfo"), "thermalState"))
    except Exception:
        return None


# --- battery ------------------------------------------------------------------------------------

BATTERY_EVERY_S = 30  # the level moves in 1 % steps: no need to read it each time


class Battery(NamedTuple):
    level: float | None = None  # 0 to 1
    charging: bool = False
    low: bool = False  # Low Power Mode


_battery = Battery()
_battery_at = float("-inf")


def battery(fresh: bool = True) -> Battery:
    """The battery, read at most every 30 s. fresh=False: the last reading, however old (nothing on screen shows it)."""
    global _battery, _battery_at
    if sys.platform != "ios":
        return Battery()
    now = time.monotonic()
    if not fresh or now - _battery_at < BATTERY_EVERY_S:
        return _battery
    try:
        from ..bars import phone

        level, state, low = phone.battery()
        _battery = Battery(level, state in (phone.CHARGING, phone.FULL), bool(low))
    except Exception:
        _battery = Battery()
    _battery_at = now
    return _battery


def forget_battery() -> None:
    """The next reading is a new one: that clock stands still while the phone sleeps."""
    global _battery, _battery_at
    _battery, _battery_at = Battery(), float("-inf")
