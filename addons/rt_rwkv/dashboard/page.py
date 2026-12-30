"""The dashboard's page: the tabs' buttons, the tabs (one of them open) and the style and script around them.

On a phone the buttons are the sections in a row and a gear for Settings; on a computer one segmented control.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ..device import TOUCH
from ..files import web_text
from ..formats import esc
from .parts import empty

LOADING = empty("Loading…")


@dataclass(frozen=True)
class Tab:
    """html is called with what given returns. given runs on the main thread; html too, unless background."""

    key: str
    name: str
    html: Callable[..., str]
    given: Callable[..., tuple]
    background: bool = False
    reads_collection: bool = True
    short: str = ""  # its name on a phone, where all of them must be in sight at once


def styles() -> str:
    return web_text("dashboard.css") + web_text("dashboard-touch.css" if TOUCH else "dashboard-desktop.css")


def script() -> str:
    return web_text("dashboard.js")


def document(tabs: list[Tab], open_key: str, inside: dict[str, str], settings_elsewhere: bool) -> tuple[str, str]:
    """(body, head). inside: what is known of the tabs already. settings_elsewhere: Settings opens another settings
    screen instead of the tab here."""

    def button(tab: Tab, label: str, extra: str = "") -> str:
        """extra: a class it has besides."""
        cls = " ".join(filter(None, (extra, "on" if tab.key == open_key else "")))
        moved = tab.key == "settings" and settings_elsewhere
        action = "pycmd('rt:opensettings')" if moved else f"rtTab('{tab.key}')"
        name = f' aria-label="{esc(tab.name)}"' if extra else ""
        return f'<button data-tab="{tab.key}" class="{cls}"{name} onclick="{action}">{label}</button>'

    if TOUCH:
        *sections, settings = tabs
        row = "".join(button(t, esc(t.short or t.name)) for t in sections)
        nav = f'<nav class="touch"><div class="row">{row}</div>{button(settings, web_text("gear.svg"), "gear")}</nav>'
    else:
        row = "".join(button(t, esc(t.name)) for t in tabs)
        brand = f'<span class="brand">{web_text("logo.svg")}<span class="bt">Remaining Time</span></span>'
        nav = f'<nav>{brand}<div class="tabs">{row}</div></nav>'
    main = "".join(
        f'<div class="tab{" on" if t.key == open_key else ""}" id="tab-{t.key}">{inside.get(t.key, LOADING)}</div>'
        for t in tabs
    )
    return f"{nav}<main>{main}</main><script>{script()}</script>", f"<style>{styles()}</style>"
