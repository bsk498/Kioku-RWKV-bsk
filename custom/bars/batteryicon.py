"""The phone's status at the top bar's right: the time, Wi-Fi or the cellular network, and the battery, as iOS's
status bar shows them (Phone › Top Bar: `status_time`, `status_ampm`, `status_network`, `battery_icon`,
`battery_percent`, `battery_size`).

Shown only while iOS's own status bar is hidden (an iPhone on its side; an iPad: onebar.py). iOS hides and shows that
one with a rotation or a new screen, sometimes well after, so each of these brings three looks at it, on one timer; how
it was on either side is known for the next turn.

Work: one update a minute, as the clock's minute turns, only while the group shows and Kioku is in front; iOS's
battery notifications (charging, Low Power Mode, 5 % steps) bring one at once. While the group is hidden nothing is
read. The page is written only when what it shows changed, inside the group's element, which keeps the ink topfit.js
gives it.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from ..config import on, value
from ..core import assets, guard
from ..core.state import in_front, watch_front, watch_screen
from . import phone

logger = logging.getLogger(__name__)

NOTIFICATIONS = (
    "UIDeviceBatteryLevelDidChangeNotification",
    "UIDeviceBatteryStateDidChangeNotification",
    "NSProcessInfoPowerStateDidChangeNotification",
)
LOOKS_MS = (350, 900, 2000)  # after a rotation, a new screen or a return to the front


@dataclass
class _Group:
    there: bool = False  # the top bar's page has the group's element
    hidden: bool | None = None  # ... hidden
    shown: tuple[str, str] = ("", "")  # what stands in it, and its size
    ways: dict[bool, bool] = field(default_factory=dict)  # turned on its side or not: was it hidden there?
    minute: Any = None  # a timer
    looks: Any = None  # a timer
    look: int = 0  # the next of LOOKS_MS
    observers: list[Any] = field(default_factory=list)  # iOS's, each with its block


_s = _Group()


# --- drawing ----------------------------------------------------------------------------------------

# iOS's glyph: a quarter-circle fan in three bands
WIFI = (
    '<svg class=kc-wifi viewBox="0 0 17 12.6" aria-hidden="true"><g fill="currentColor">'
    '<path d="M8.5 11.9 L5.95 9.35 A3.6 3.6 0 0 1 11.05 9.35 Z" stroke="currentColor" stroke-width="1.2" '
    'stroke-linejoin="round"/>'
    '<g fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round">'
    '<path d="M3.97 7.37 A6.4 6.4 0 0 1 13.03 7.37"/><path d="M1.29 4.69 A10.2 10.2 0 0 1 15.71 4.69"/></g></g></svg>'
)
BOLT = (
    '<svg class=kc-bolt viewBox="0 0 8 12" aria-hidden="true">'
    '<path d="M5.2 0 0 6.9h3.1L2.4 12l5.4-7H4.6z" fill="currentColor"/></svg>'
)
CELL = (
    '<svg class=kc-cell viewBox="0 0 29 13" aria-hidden="true">'
    '<defs><clipPath id="kc-battery-body"><rect width="25" height="13" rx="4"/></clipPath></defs>'
    '<g clip-path="url(#kc-battery-body)">'
    '<rect width="25" height="13" fill="currentColor" fill-opacity=".38"/>'
    '<rect width="{width:.2f}" height="13" fill="{fill}"/></g>'
    '<path d="M26.3 4.4v4.2c.9-.3 1.5-1.1 1.5-2.1s-.6-1.8-1.5-2.1" '
    'fill="currentColor" fill-opacity=".4"/>'
    "</svg>"
)


def icon_html(level: float | None, state: int, low: bool, percent: bool) -> str:
    """The battery: a rounded body filled to the level, green while charging (with a bolt beside it), yellow in Low
    Power Mode, red at 20 % and below, else in the bar's ink. The percentage beside it: inside, the fill's edge would
    cross the digits at most levels."""
    if level is None:
        return ""
    pct, charging = round(level * 100), state in (phone.CHARGING, phone.FULL)
    fill = "#34c759" if charging else "#ffcc00" if low else "#ff3b30" if pct <= 20 else "currentColor"
    # (at least as wide as the body's rounded end, so a low level is a short bar in its colour, not a sliver)
    cell = CELL.format(width=max(25 * level, 4.0) if level > 0 else 0.0, fill=fill)
    digits = f"<span class=kc-pct>{pct}%</span>" if percent else ""
    label = f"Battery {pct}%" + (", charging" if charging else "") + (", Low Power Mode" if low else "")
    bolt = BOLT if charging else ""
    return f'<span id=kc-battery role=img aria-label="{label}" title="{label}">{digits}{cell}{bolt}</span>'


def net_html(net: str | None) -> str:
    """Wi-Fi when connected (iOS gives apps no bars: full), else the cellular type if it is known."""
    if net == "wifi":
        return f'<span id=kc-net role=img aria-label="Wi-Fi 3 of 3 bars">{WIFI}</span>'
    if net and net != "cell":
        return f'<span id=kc-net role=img aria-label="{net}"><span class=kc-rat>{net}</span></span>'
    return ""


def clock_html(text: str) -> str:
    time_text, space, half = text.partition("\u00a0")
    return f"<span id=kc-clock>{time_text}" + (f"<span class=kc-ampm>{space}{half}</span>" if half else "") + "</span>"


def group_html(inner: str) -> str:
    return f'<span id=kc-status{"" if inner else " hidden"} style="--kc-bat: {_scale()}">{inner}</span>'


def style() -> str:
    return assets.style("bars/phonestatus.css")


def _scale() -> str:
    return f"{max(0.5, min(2.5, int(value('battery_size') or 130) / 100)):.2f}"


def _wanted() -> bool:
    return on("topbar") and (on("battery_icon") or on("status_time") or on("status_network"))


def _reading() -> str:
    """What the group shows now."""
    # (the clock is Python's: the update runs just after the minute turns, when the status bar's own may not have
    # turned yet)
    return "".join(
        (
            clock_html(phone.clock()) if on("status_time") else "",
            net_html(phone.network()) if on("status_network") else "",
            icon_html(*phone.battery(), on("battery_percent")) if on("battery_icon") else "",
        )
    )


# --- in the page ---------------------------------------------------------------------------------------


def _right_tray(content: list[str], _toolbar: Any) -> None:
    _s.there, _s.hidden = _wanted(), _hidden_now()
    inner = _reading() if _s.there and not _s.hidden else ""
    _s.shown = (inner, _scale())
    if _s.there:
        content.append(style() + group_html(inner))
    _schedule()


def refresh() -> None:
    """The group as it is now, in place."""
    import aqt

    mw = aqt.mw
    if mw is None:
        return
    if _wanted() != _s.there:
        try:
            mw.toolbar.draw()
        except Exception:
            logger.exception("redrawing the top bar")
    elif _s.there and not _s.hidden:
        _write(_reading())


def _write(inner: str) -> None:
    import aqt

    now = (inner, _scale())
    if now != _s.shown:
        _s.shown = now
        aqt.mw.toolbarWeb.eval(
            "(function(h,s){var e=document.getElementById('kc-status');if(!e){return;}"
            f"e.innerHTML=h;e.hidden=!h;e.style.setProperty('--kc-bat',s);}})({json.dumps(inner)},'{now[1]}');"
        )


# --- shown or hidden --------------------------------------------------------------------------------------


def _hidden_now() -> bool:
    showing = phone.status_bar_showing()
    if showing is None:  # unknown: at least not on the deck list, which keeps the status bar
        import aqt

        return getattr(aqt.mw, "state", None) == "deckBrowser"
    return showing


def update_visibility(*_args: Any, hidden: bool | None = None) -> None:
    """The group shown or hidden, in place, with iOS's status bar. hidden: as it will be, before iOS says so."""
    import aqt

    if aqt.mw is None or not _s.there:
        return
    hidden = _hidden_now() if hidden is None else hidden
    if hidden == _s.hidden:
        return
    _s.hidden = hidden
    if hidden:
        _s.shown = ("", "")
        aqt.mw.toolbarWeb.eval("(function(){var e=document.getElementById('kc-status');if(e){e.hidden=true;}})();")
    else:
        _write(_reading())
    _schedule()


def _look_soon(*_args: Any) -> None:
    """Looks at LOOKS_MS from now, from the first again with each new cause. (A plain timer: Anki's progress.single_shot
    waits while a progress window is up, a sync's.)"""
    from aqt.qt import QTimer

    if _s.looks is None:
        _s.looks = QTimer()
        _s.looks.setSingleShot(True)
        _s.looks.timeout.connect(_look)
    _s.look = 0
    _s.looks.start(LOOKS_MS[0])


@guard.safe(None)
def _look() -> None:
    import aqt

    this, _s.look = _s.look, _s.look + 1
    last = _s.look == len(LOOKS_MS)
    if not last:
        _s.looks.start(LOOKS_MS[_s.look] - LOOKS_MS[this])
    update_visibility()
    if last and _s.hidden is not None and aqt.mw is not None:
        _s.ways[aqt.mw.width() > aqt.mw.height()] = _s.hidden


@guard.safe(None)
def _turned(rect: Any) -> None:
    """With the turn, not a look later: as it was that way round. (An iPhone on its side has no status bar.)"""
    wide, iphone = rect.width() > rect.height(), min(rect.width(), rect.height()) < 600
    if wide in _s.ways or iphone:
        update_visibility(hidden=_s.ways.get(wide, not wide))
    _look_soon()


def _on_state(*_args: Any) -> None:
    update_visibility()
    _look_soon()


# --- the minute ---------------------------------------------------------------------------------------------


def _schedule() -> None:
    """The next update as the next minute begins, while the group shows and Kioku is in front."""
    from aqt.qt import Qt, QTimer

    if not _s.there or _s.hidden or not in_front():
        if _s.minute is not None:
            _s.minute.stop()
        return
    if _s.minute is None:
        _s.minute = QTimer()
        _s.minute.setSingleShot(True)
        # (Qt's usual timer is up to 5 % early or late, 3 s of a minute: early, the update finds the old minute)
        _s.minute.setTimerType(Qt.TimerType.PreciseTimer)
        _s.minute.timeout.connect(_minute)
    _s.minute.start(int((60 - time.time() % 60) * 1000) + 250)


@guard.safe(None)
def _minute() -> None:
    try:
        refresh()
    finally:
        _schedule()


def _on_app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive:
        phone.twenty_four.cache_clear()
        refresh()
        _look_soon()
    _schedule()


# --- battery notifications ------------------------------------------------------------------------------------


def _watch(enable: bool) -> None:
    import sys

    if sys.platform != "ios" or enable == bool(_s.observers):
        return
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import Block, ObjCClass, at
        from rubicon.objc.runtime import objc_id

        center = prop(ObjCClass("NSNotificationCenter"), "defaultCenter")
        prop(ObjCClass("UIDevice"), "currentDevice").setBatteryMonitoringEnabled_(enable)
        if enable:
            queue = prop(ObjCClass("NSOperationQueue"), "mainQueue")
            for name in NOTIFICATIONS:
                block = Block(lambda _note: refresh(), None, objc_id)
                _s.observers.append(
                    (center.addObserverForName_object_queue_usingBlock_(at(name), None, queue, block), block)
                )
        else:
            for observer, _block in _s.observers:
                center.removeObserver_(observer)
            _s.observers.clear()
    except Exception:
        logger.exception("battery notifications")


def apply() -> None:
    """After the settings changed."""
    _watch(on("topbar") and on("battery_icon"))
    refresh()
    _schedule()


def _start() -> None:
    from aqt.qt import QApplication

    _watch(on("topbar") and on("battery_icon"))
    watch_screen(_turned)
    app = QApplication.instance()
    if app is not None:
        app.focusWindowChanged.connect(update_visibility)
    watch_front(_on_app_state)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.top_toolbar_will_set_right_tray_content.append(_right_tray)
    gui_hooks.state_did_change.append(_on_state)
    gui_hooks.main_window_did_init.append(_start)
