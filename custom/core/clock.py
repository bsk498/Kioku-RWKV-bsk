"""A clock that goes on while the phone sleeps, for questions such as "how long was Kioku away".

On Apple's systems time.monotonic() is mach_absolute_time(), which stands still while the device sleeps: after an hour
in a pocket it may have counted a few minutes. CLOCK_MONOTONIC counts the sleep there, and like the other it never jumps
when the date is set. (On Linux and Android it is what time.monotonic() reads anyway.)
"""

from __future__ import annotations

import time


def now() -> float:
    try:
        return time.clock_gettime(time.CLOCK_MONOTONIC)
    except (AttributeError, OSError):  # Windows
        return time.monotonic()
