"""The buttons on the deck list (setting home_buttons and the three after it): the dashboard, a new session and more,
styled like the two on the card's bar. They sit in a slot of their own, so a change of settings redraws just them.
"""

from __future__ import annotations

import json
from functools import cache

from . import config
from .files import web_text
from .tasks import log

KEYS = ("home_buttons", "home_button_items", "home_button_style", "home_button_position")  # the settings
SLOT = "rt-rwkv-home-slot"

_SVG = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round">{}</svg>'
)
ICONS = {
    "dashboard": '<path d="M4 20V10"/><path d="M10 20V4"/><path d="M16 20v-7"/><path d="M22 20H2"/>',
    "newsession": '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>',
    "days": (
        '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4"/><path d="M8 3v4"/><path d="M3 11h18"/>'
    ),
    "accuracy": '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
    "settings": (
        '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 '
        "2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 "
        "0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 "
        "1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 "
        "2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 "
        "1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 "
        '1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>'
    ),
}


@cache
def _css() -> str:
    return web_text("home.css")


def html(conf: dict) -> str:
    if not conf["home_buttons"] or not conf["home_button_items"]:
        return ""
    labels = conf["home_button_style"] == "labels"
    buttons = ""
    for key in conf["home_button_items"]:
        name = config.HOME_BUTTONS[key]
        text = f"<span>{name}</span>" if labels else ""
        buttons += (
            f'<span class="rt-home-btn" role="button" title="{name}" '
            f"onclick=\"pycmd('rt_rwkv:{key}');return false;\">{_SVG.format(ICONS[key])}{text}</span>"
        )
    kinds = f"rt-home-{conf['home_button_position']}" + (" rt-home-labels" if labels else "")
    return f'<style>{_css()}</style><div class="rt-rwkv-home {kinds}">{buttons}</div>'


def add(deck_browser, content) -> None:
    """The hook deck_browser_will_render_content."""
    try:
        content.stats += f'<div id="{SLOT}">{html(config.get())}</div>'
    except Exception as e:
        log("the deck list's buttons failed:", e)


def redraw(mw) -> None:
    """In place. The whole deck list is only drawn again (which also recounts it) if the page has no slot yet, as
    right after an update."""
    try:
        js = (
            f"(function(){{var s=document.getElementById('{SLOT}');"
            f"if(!s){{return false;}}s.innerHTML={json.dumps(html(config.get()))};return true;}})()"
        )
        mw.deckBrowser.web.evalWithCallback(js, lambda ok: None if ok else mw.deckBrowser.refresh())
    except Exception as e:
        log("redrawing the deck list's buttons failed:", e)
        mw.deckBrowser.refresh()
