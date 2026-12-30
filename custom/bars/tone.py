"""Shades between light and dark (Phone › Appearance: `tone_on`).

One number, 0 (light) to 100 (dark). Text has to be dark on a light page and light on a dark one, so there is one step
in the middle, where Anki's theme turns; on each side of it the whole app comes towards the other: up to 49 the light
theme gets gradually dimmer and a little warmer, from 50 the dark theme starts from a soft grey and deepens to Anki's
dark.

- A page gets one see-through layer over everything (tone.css): no taps, no filter, the phone's compositor blends it,
  and nothing is laid out or painted again as it changes. Kioku's own windows blend the same colour into theirs
  (`blend`, `tint`). At the two ends there is no layer.
- `tone_level`: the slider; -1 until it is first moved (whatever theme is showing).
- `tone_sun`: the shade follows the sun (sun.py): light by day, and from 45 minutes before sunset to 45 after it
  deepens step by step to `tone_night`; the same backwards at sunrise.

The timer: one shot at the next step, every 4 minutes during those 90, otherwise at the start of the next (looked at
again when Kioku comes to the front). The step where the theme turns waits for the next card during a review.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

from ..config import on, settings
from ..core import assets, guard, pages
from ..core.state import is_night, reviewing, watch_front
from . import barpages, barstyle, darkmode
from .sun import RAMP_MIN, events, next_step_ms, sun_level

logger = logging.getLogger(__name__)

TURN = 50  # from here Anki's theme is dark
DIM = 0.36  # the light theme's dimmest, just before the turn
SOFT = 0.17  # the dark theme's lightest, at the turn
WARM = (32, 22, 8)
PALE = (255, 250, 242)

Veil = tuple[int, int, int, float]  # a see-through colour

_s: dict[str, Any] = {
    "timer": None,
    "held": 0.0,  # turned by hand: the sun waits until then (time.time())
    "sun": (None, -1),  # the sun's shade, kept for half a minute: rows ask while they are painted
    "waiting": False,  # the sun has turned the theme, which waits for the next card
    "again": 0.0,  # what "held" is as the sun is followed again (Undo: what it was)
    "own": False,  # the theme change under way is this module's
    "turned": [],  # that change, while Qt's part of it waits (darkmode._pending)
    "shown": None,  # the pages' layer; "?" while they don't all have the same
}


def active() -> bool:
    return on("tone_on")


# --- the shade as a colour --------------------------------------------------------------------


def veil(level: float) -> Veil | None:
    """The layer's colour for a shade; None at both ends."""
    level = max(0.0, min(100.0, float(level)))
    if level < TURN:
        return (*WARM, round(min(DIM * level / (TURN - 1), DIM), 3)) if level >= 1 else None
    return (*PALE, round(SOFT * (100 - level) / (100 - TURN), 3)) if level <= 99 else None


def level() -> int:
    """The shade now: the sun's, the slider's, or -1 for the theme's own."""
    if not active():
        return -1
    s = settings()
    if s.get("tone_sun") and time.time() >= _s["held"]:
        return _suns()
    try:
        return max(-1, min(100, int(s.get("tone_level", -1))))
    except (TypeError, ValueError):
        return -1


def _suns() -> int:
    key = (int(time.time() // 30), int(settings().get("tone_night", 100)))
    if _s["sun"][0] != key:
        _s["sun"] = (key, sun_level(datetime.now(UTC), key[1]))
    return int(_s["sun"][1])


def held() -> float:
    return float(_s["held"])


def hold(until: float) -> None:
    """The sun waits until then (0.0: no longer)."""
    _s["held"], _s["sun"] = until, (None, -1)


def shown_level() -> int:
    """Where the slider stands: the shade now, or the theme's own end before it was ever moved."""
    lv = level()
    return lv if lv >= 0 else 100 if is_night() else 0


def current(night: bool | None = None) -> Veil | None:
    """The layer for what is showing (night: the theme being drawn). A shade of the other theme's half (a theme change
    on its way) draws nothing."""
    lv = level()
    if lv < 0:
        return None
    night = is_night() if night is None else night
    if _s["waiting"] and (lv >= TURN) != bool(night):  # this theme's end, until the next card
        lv = TURN if night else TURN - 1
    return veil(lv) if (lv >= TURN) == bool(night) else None


def blend(colour: str, night: bool | None = None) -> str:
    """#rrggbb with the shade over it, for Kioku's own windows."""
    return _over(colour, current(night))


def tint(colours: dict[str, str], night: bool) -> dict[str, str]:
    """A window's colours with the shade over them (pages, menus, alerts)."""
    layer = current(night)
    return colours if layer is None else {k: _over(v, layer) for k, v in colours.items()}


def _over(colour: str, layer: Veil | None) -> str:
    if layer is None or not (isinstance(colour, str) and len(colour) == 7 and colour[0] == "#"):
        return colour
    try:
        rgb = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
    except ValueError:
        return colour
    part = layer[3]
    return barstyle.hex_rgb(*(round(c * (1 - part) + over * part) for c, over in zip(rgb, layer, strict=False)))


# --- on the pages ---------------------------------------------------------------------------------


def _js(layer: Veil | None) -> str:
    """The layer on the page shown now (its style too, for a page made without it)."""
    colour = f"rgba({','.join(map(str, layer))})" if layer else ""
    return (
        "(function(){var r=document.documentElement;if(!r)return;"
        "if(!document.getElementById('kc-tone')&&document.head){var s=document.createElement('style');"
        f"s.id='kc-tone';s.textContent={json.dumps(assets.load('bars/tone.css'))};document.head.appendChild(s);}}"
        f"r.style.setProperty('--kc-veil','{colour}');"
        f"r.classList.toggle('kc-toned',{'true' if layer else 'false'});}})();"
    )


def _app_layer() -> Veil | None:
    # (the app's theme, not a page's: bars with a colour are drawn as dark pages, under a light app's shade)
    return current(barpages.app_night()) if active() else None


def _page_content(content: Any, _context: Any) -> None:
    if not active():
        return
    layer = _app_layer()
    if layer != _s["shown"]:
        _s["shown"] = "?"  # (the next push tells all three)
    if layer is not None:
        content.head += f"<script>{_js(layer)}</script>"


@guard.safe(None)
def _styled(web: Any) -> None:
    layer = _app_layer()
    if layer is not None:
        web.eval(_js(layer))


@guard.safe(None)
def push(night: bool | None = None) -> None:
    """The shade now, on the main screen's three pages and the strip behind the status bar; Kioku's other windows take
    it as they open. night: the theme they were just turned to."""
    import aqt

    from . import strip

    layer = current(barpages.app_night() if night is None else night)
    if layer == _s["shown"]:
        return
    _s["shown"] = layer
    for name in ("web", "toolbarWeb", "bottomWeb"):
        web = getattr(aqt.mw, name, None)
        if web is not None:
            try:
                web.eval(_js(layer))
            except Exception:
                logger.exception("the shade on a page")
    if not darkmode._pending:  # (else show_first has painted it, and the theme change to come does)
        strip.refresh_window()


# --- turning the theme, and the timer ------------------------------------------------------------------


@guard.safe(None)
def apply() -> None:
    """The shade the settings (and the sun) ask for: the theme turned if it is on the other side, the layer, and the
    timer for the next step."""
    if darkmode._pending:  # a change still on its way: finished first, as this module's own or as Dark Mode by hand
        before, _s["own"] = _s["own"], darkmode._pending == _s["turned"]
        darkmode.finish_pending()
        _s["own"] = before
    _s["waiting"], _s["sun"] = False, (None, -1)
    lv = level()
    if lv >= 0 and (lv >= TURN) != is_night():
        if reviewing() and _s["own"]:
            _s["waiting"] = True  # the sun's own step: with the next card, not under this one
        else:
            _turn(lv >= TURN)
    push(lv >= TURN if darkmode._pending else None)
    _schedule()


@contextmanager
def going_back(was: darkmode.Look) -> Iterator[None]:
    """Undo puts the shade's settings back meanwhile: the sun waits or leads as it did, and the theme goes back too,
    which the shade had turned, unless the sun has gone on since."""
    hold(was.held)
    _s["again"] = was.held
    try:
        yield
    finally:
        _s["again"] = 0.0
    lv = level()
    if lv < 0 or (lv >= TURN) == was.night:
        darkmode.put_back(was)


def sun_moved_on(was: darkmode.Look) -> bool:
    """Whether the sun would turn this theme over at once: it led then, or would by now, and is on the other side. (Not
    while its own turn waits for the next card: until then the theme stays.)"""
    leads = not _s["waiting"] and active() and settings().get("tone_sun") and time.time() >= was.held
    return bool(leads and (_suns() >= TURN) != was.night)


def sun_again() -> None:
    """Follow Sunrise and Sunset was switched: the light is the sun's from now, without the pause that a shade picked by
    hand had asked for."""
    hold(_s["again"])


@contextmanager
def own_turn() -> Iterator[None]:
    """A change of the theme meanwhile isn't one by hand."""
    before, _s["own"] = _s["own"], True
    try:
        yield
    finally:
        _s["own"] = before


def _turn(dark: bool) -> None:
    with own_turn():
        darkmode.set_dark(dark, by_hand=False)
        _s["turned"] = darkmode._pending[:]


def _schedule() -> None:
    from aqt.qt import QTimer

    timer = _s["timer"]
    if not (active() and settings().get("tone_sun")):
        if timer is not None:
            timer.stop()
        return
    if timer is None:
        timer = _s["timer"] = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(_sun_step)
    timer.start(next_step_ms(datetime.now(UTC)))


@guard.safe(None)
def _sun_step() -> None:
    with own_turn():
        apply()


@guard.safe(None)
def _question(*_args: Any) -> None:
    if _s["waiting"]:
        apply()


@guard.safe(None)
def _left(state: str, _before: str) -> None:
    """The review was left with the sun's turn still waiting for its next card."""
    if _s["waiting"] and state != "review":
        apply()


@guard.safe(None)
def _theme_changed() -> None:
    """Dark Mode turned by hand (⋯, Appearance, iOS): the slider goes with it, to that end, and the sun waits for its
    next turn."""
    if not active() or _s["own"]:
        return
    from ..config import save

    dark, lv = is_night(), level()
    if lv >= 0 and (lv >= TURN) != dark and not _s["waiting"]:
        if settings().get("tone_sun"):
            now = datetime.now(UTC)
            later = next((when for when, _sunset in events(now) if when > now), None)
            _s["held"] = (later + timedelta(minutes=RAMP_MIN)).timestamp() if later else 0.0
        save({"tone_level": 100 if dark else 0})
    push()


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state == Qt.ApplicationState.ApplicationActive and active() and settings().get("tone_sun"):
        _sun_step()


@guard.safe(None)
def _start() -> None:
    watch_front(_app_state)
    if active():
        apply()


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content)
    styled = getattr(gui_hooks, "webview_did_inject_style_into_page", None)
    if styled is not None:
        styled.append(_styled)
    gui_hooks.theme_did_change.append(_theme_changed)
    gui_hooks.reviewer_did_show_question.append(_question)
    gui_hooks.state_did_change.append(_left)
    gui_hooks.main_window_did_init.append(_start)
