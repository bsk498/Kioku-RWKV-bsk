"""Where the sun stands, worked out on the phone from its time zone: no location permission, no network.

Within about half an hour of the real sunrise and sunset inside most time zones. For the shade that follows the sun
(tone.py).
"""

from __future__ import annotations

import logging
import math
import os
import sys
import time
from datetime import UTC, datetime, timedelta

logger = logging.getLogger(__name__)

RAMP_MIN = 45  # minutes before and after sunrise and sunset
STEP_MS = 4 * 60 * 1000
MAX_WAIT_MS = 3 * 3600 * 1000

# (latitude, longitude) by time zone: the largest city or the middle of the zone. Others: the zone's own hour for the
# longitude, 40° north.
ZONES = {
    "America/New_York": (40.0, -77.5),
    "America/Detroit": (42.3, -83.0),
    "America/Toronto": (43.7, -79.4),
    "America/Chicago": (38.5, -91.5),
    "America/Denver": (39.7, -106.0),
    "America/Phoenix": (33.4, -112.1),
    "America/Los_Angeles": (37.0, -120.0),
    "America/Anchorage": (61.2, -149.9),
    "Pacific/Honolulu": (21.3, -157.9),
    "America/Indiana/Indianapolis": (39.8, -86.2),
    "America/Kentucky/Louisville": (38.3, -85.8),
    "America/Boise": (43.6, -116.2),
    "America/Vancouver": (49.3, -123.1),
    "America/Halifax": (44.6, -63.6),
    "America/Puerto_Rico": (18.4, -66.1),
    "America/Mexico_City": (19.4, -99.1),
    "America/Sao_Paulo": (-23.5, -46.6),
    "America/Argentina/Buenos_Aires": (-34.6, -58.4),
    "America/Bogota": (4.7, -74.1),
    "America/Lima": (-12.0, -77.0),
    "Europe/London": (52.5, -1.5),
    "Europe/Dublin": (53.3, -6.3),
    "Europe/Paris": (47.5, 2.4),
    "Europe/Berlin": (51.0, 10.5),
    "Europe/Madrid": (40.4, -3.7),
    "Europe/Rome": (42.0, 12.5),
    "Europe/Amsterdam": (52.3, 5.0),
    "Europe/Warsaw": (52.0, 20.0),
    "Europe/Athens": (38.0, 23.7),
    "Europe/Istanbul": (40.0, 31.0),
    "Europe/Moscow": (55.7, 37.6),
    "Europe/Stockholm": (59.3, 18.0),
    "Asia/Kolkata": (22.0, 79.0),
    "Asia/Calcutta": (22.0, 79.0),
    "Asia/Dubai": (25.2, 55.3),
    "Asia/Shanghai": (31.2, 117.0),
    "Asia/Tokyo": (35.7, 139.0),
    "Asia/Seoul": (37.0, 127.0),
    "Asia/Singapore": (1.3, 103.8),
    "Asia/Manila": (14.6, 121.0),
    "Asia/Jerusalem": (31.8, 35.0),
    "Australia/Sydney": (-33.9, 151.0),
    "Australia/Melbourne": (-37.8, 145.0),
    "Australia/Brisbane": (-27.5, 153.0),
    "Australia/Perth": (-32.0, 116.0),
    "Pacific/Auckland": (-37.0, 174.8),
    "Africa/Cairo": (30.0, 31.2),
    "Africa/Lagos": (6.5, 3.4),
    "Africa/Johannesburg": (-27.0, 28.0),
}


def zone_name() -> str:
    if sys.platform == "ios":
        try:
            from kioku_platform.webview import prop
            from rubicon.objc import ObjCClass

            return str(prop(prop(ObjCClass("NSTimeZone"), "localTimeZone"), "name"))
        except Exception:
            logger.info("the phone's time zone by name unavailable", exc_info=True)
    return os.environ.get("TZ", "")


def place() -> tuple[float, float]:
    known = ZONES.get(zone_name())
    if known is not None:
        return known
    offset = -time.timezone / 3600  # standard time's, east positive
    return 40.0, max(-180.0, min(180.0, offset * 15))


def sun_times(day: datetime, lat: float, lon: float) -> tuple[datetime, datetime] | None:
    """Sunrise and sunset (UTC) of the solar day around day's noon at that longitude; None where the sun doesn't rise
    or set that day. NOAA's short formula: within a minute or two."""
    noon = datetime(day.year, day.month, day.day, 12, tzinfo=UTC) - timedelta(hours=lon / 15)
    g = 2 * math.pi / 365 * (noon.timetuple().tm_yday - 1)
    eq = 229.18 * (
        0.000075
        + 0.001868 * math.cos(g)
        - 0.032077 * math.sin(g)
        - 0.014615 * math.cos(2 * g)
        - 0.040849 * math.sin(2 * g)
    )
    decl = (
        0.006918
        - 0.399912 * math.cos(g)
        + 0.070257 * math.sin(g)
        - 0.006758 * math.cos(2 * g)
        + 0.000907 * math.sin(2 * g)
        - 0.002697 * math.cos(3 * g)
        + 0.00148 * math.sin(3 * g)
    )
    la = math.radians(lat)
    cos_h = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)
    if not -1 < cos_h < 1:
        return None
    half = timedelta(minutes=4 * math.degrees(math.acos(cos_h)))
    middle = noon - timedelta(minutes=eq)
    return middle - half, middle + half


def events(now: datetime) -> list[tuple[datetime, bool]]:
    """(when, True for sunset) from yesterday to the day after tomorrow, in order."""
    lat, lon = place()
    local = now + timedelta(hours=lon / 15)
    out: list[tuple[datetime, bool]] = []
    for i in (-1, 0, 1, 2):
        got = sun_times(local + timedelta(days=i), lat, lon)
        if got is not None:
            out += [(got[0], False), (got[1], True)]
    return sorted(out)


def sun_level(now: datetime, darkest: int = 100) -> int:
    """0 by day, darkest at night, and in between for RAMP_MIN either side of a sunrise or sunset."""
    darkest = max(0, min(100, darkest))
    ramp = timedelta(minutes=RAMP_MIN)
    before = None
    for when, sunset in events(now):
        if abs(now - when) <= ramp:
            part = (now - when + ramp) / (2 * ramp)
            return int(round(darkest * (part if sunset else 1 - part)))
        if when < now:
            before = sunset
    return darkest if before else 0


def next_step_ms(now: datetime) -> int:
    """Until the shade changes next: a step during a sunrise or sunset, else its start."""
    ramp = timedelta(minutes=RAMP_MIN)
    for when, _sunset in events(now):
        if abs(now - when) < ramp:
            return STEP_MS
        if when - ramp > now:
            wait = int((when - ramp - now).total_seconds() * 1000) + 1000
            return max(1000, min(MAX_WAIT_MS, wait))
    return MAX_WAIT_MS


def today_text() -> str:
    """ "Sunrise 7:21 AM, sunset 4:38 PM" for the settings page."""
    lat, lon = place()
    now = datetime.now(UTC)
    got = sun_times(now + timedelta(hours=lon / 15), lat, lon)
    if got is None:
        return ""
    rise, sets = (t.astimezone().strftime("%I:%M %p").lstrip("0") for t in got)
    return f"Today, by your time zone: sunrise {rise}, sunset {sets}."
