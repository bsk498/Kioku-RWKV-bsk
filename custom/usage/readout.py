"""The usage readout in the top bar, beside ☰: up to three figures, by default in a quiet capsule that is tinted while
Kioku is busy or the phone hot (`usage_bar`, `usage_bar_2`, `usage_bar_3`, `usage_pill`). A tap opens the drop-down
(usagepop).

It is part of the toolbar's page as Anki makes it; after each of the monitor's readings its text is put in again if it
changed. What it can show, and how often that is read, is in choices.py; its looks are in web/usage/.
"""

from __future__ import annotations

import html
import re
from typing import Any

import aqt

from ..core import assets
from ..core.state import in_front, watch_front
from . import choices, figures
from .monitor import monitor
from .readings import HEAT, Sample

DOT = " \u00b7 "
CHARGING = "\u26a1\ufe0e"  # ⚡ drawn as text (not the emoji)
SHARES = {"cpu", "level", "correct"}  # a bare percentage: with two of these, CPU and % correct are marked
LINK = "kcusage"  # its tap, as the toolbar's links have it
MARKS = ("CPU", "\u2713")

_in_page: tuple[str, int] = ("", 0)  # the text and the tint there now
_drop_down: Any = None  # usagepop.py, once the readout has been tapped


# --- its text -----------------------------------------------------------------------------------


def bar_text() -> str:
    modes, last = choices.shown(), monitor.latest
    marked = len(SHARES.intersection(modes)) > 1
    parts: list[str] = []
    for mode in modes:
        part = _figure(mode, last, marked, alone=len(modes) == 1)
        if part != CHARGING or part not in parts:  # (its use and its time left: one bolt)
            parts.append(part)
    return DOT.join(parts)


def _figure(mode: str, last: Sample | None, marked: bool, alone: bool) -> str:
    from ..bars import todaypill

    if mode in todaypill.MODES:
        part = todaypill.text(mode, alone=alone)
        return "\u2713 " + part if marked and mode == "correct" else part
    if mode == "cpu":
        cpu = figures.cpu_now(monitor)
        if marked or not choices.pill():
            return "CPU –" if cpu is None else f"CPU {cpu:.0f}%"
        return "–%" if cpu is None else f"{cpu:.0f}%"
    if mode == "level":
        level = figures.level(last)
        return "–%" if level is None else f"{level:.0f}%"
    if mode == "mem":
        mem = monitor.newest("mem")
        return "– MB" if mem is None else f"{mem:.0f} MB"
    if mode == "heat":
        return HEAT.get(monitor.newest("thermal"), "–")
    if last is not None and last.charging:
        return CHARGING
    if mode == "left":
        return (figures.time_left(monitor) or "– h").removeprefix("about ")
    drain = monitor.drain_estimate()[0]
    return "–%/h" if drain is None else f"{drain:.0f}%/h"


def _load() -> int:
    """0 calm, 1 amber, 2 red (the heat: Serious amber, Critical red)."""
    if not choices.pill():
        return 0
    modes = choices.shown()
    hot = (monitor.newest("thermal") or 0) - 1 if "heat" in modes else 0
    return max(0, hot, figures.load(figures.cpu_now(monitor)) if "cpu" in modes else 0)


# --- its place in the page ----------------------------------------------------------------------


def _room(text: str) -> str:
    """The readout's text with two digits for each one-digit figure, and the figures that the dashes and the charging
    bolt stand for: the width the readout keeps. It stands right beside the links, which would move sideways under the
    finger, and draw together or apart, each time it gained or lost a digit."""
    shown = choices.shown()
    bolt = "88%/h" if "drain" in shown or "left" not in shown else "88 h"

    def one(part: str) -> str:
        part = part.replace("CPU –", "CPU 88%").replace("– MB", "888 MB").replace("–", "88").replace(CHARGING, bolt)
        return re.sub(r"\d+", lambda m: "8" * max(2, len(m[0])), part)

    return DOT.join(one(part) for part in text.split(DOT))


def bar_html(text: str | None = None) -> str:
    """bar_text() for the page, then its room, hidden under it. The second and the third figure are spans of their own,
    which a bar with no room for them leaves out, and so is the word "CPU", which a crowded one hides."""
    text = bar_text() if text is None else text
    if not text:
        return ""
    room = f"<span class=kc-u-room aria-hidden=true>{_spans(_room(text))}</span>"
    return f"<span class=kc-u-text>{_spans(text)}</span>{room}"


def _spans(text: str) -> str:
    out = []
    for n, words in enumerate(text.split(DOT), 1):
        mark, _, rest = words.partition(" ")
        shown = html.escape(words)
        if mark in MARKS:  # (a no-break space: a box's items lose a plain one at their ends)
            shown = f"<span class=kc-u-word>{mark}\u00a0</span>{html.escape(rest)}"
        out.append(shown if n == 1 else f"<span class=kc-u-{n}><span class=kc-u-dot>{DOT}</span>{shown}</span>")
    return "".join(out)


def _right_tray(content: list[str], toolbar: Any) -> None:
    global _in_page
    if not choices.shown():
        return
    if toolbar is not None:
        toolbar.link_handlers[LINK] = _tapped
    text, load = _in_page = bar_text(), _load()
    css = assets.load("usage/readout.css") + (assets.load("usage/pill.css") if choices.pill() else "")
    content.append(
        f"<style>{css}</style><a id=kc-usage href=# role=button data-load={load} "
        'aria-label="Kioku\'s usage: tap for graphs" '
        f"onclick=\"return pycmd('{LINK}')\">{bar_html(text)}</a>"
    )


def _tapped() -> None:
    global _drop_down
    if _drop_down is None:
        from . import usagepop

        _drop_down = usagepop
    _drop_down.show()


def push() -> None:
    """The readout as it is now, in the page if it changed."""
    global _in_page
    now = bar_text(), _load()
    if now == _in_page or aqt.mw is None:
        return
    _in_page = now
    aqt.mw.toolbarWeb.eval(assets.load("usage/readout.js", HTML=bar_html(now[0]), LOAD=now[1]))


# --- when ---------------------------------------------------------------------------------------


def apply() -> None:
    """After the settings changed (the caller has the top bar drawn again)."""
    from ..bars import todaypill

    monitor.listen(push, bool(choices.shown()))
    monitor.schedule()
    todaypill.read()


def _front_changed(_state: Any) -> None:
    from ..bars import todaypill

    if in_front():
        todaypill.soon()  # (it may be another day)


def _theme_changed() -> None:
    if _drop_down is not None:
        _drop_down.theme_changed()


def _start() -> None:
    watch_front(_front_changed)
    apply()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.top_toolbar_will_set_right_tray_content.append(_right_tray)
    gui_hooks.main_window_did_init.append(_start)
    gui_hooks.theme_did_change.append(_theme_changed)
