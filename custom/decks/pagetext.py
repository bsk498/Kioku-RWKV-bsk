"""Text sizes by screen (Appearance › Text Size): the deck list and a deck's page, the statistics, the editor.

A page has its size before it is first drawn, by WebKit's own text scaling (-webkit-text-size-adjust, what Safari's "aA"
sets): text and the lines it is in grow, pictures, bars and taps stay, and nothing is laid out twice. The cards have a
size of their own (cardtext: pictures grow too, and ⋯ steps it), and the whole app's is textsize.
"""

from __future__ import annotations

from typing import Any

from ..config import on, value
from ..core import assets, guard, pages

LOW, HIGH = 70, 160
SCREENS = {"decks_text": "Decks", "stats_text": "Statistics", "editor_text": "Editor"}
# a web view's title (aqt.webview.AnkiWebViewKind) -> its setting (the main one: by its page or Anki's state)
KINDS = {"deck stats": "stats_text", "legacy deck stats": "stats_text", "browser card info": "stats_text"}


def percent(key: str) -> int:
    if not on("enabled"):
        return 100
    try:
        return max(LOW, min(HIGH, int(value(key))))
    except (TypeError, ValueError):
        return 100


def _css(size: int) -> str:
    # (:root:root: Kioku's own style, added after this, sets html to 100%)
    return f":root:root {{ -webkit-text-size-adjust: {size}%; text-size-adjust: {size}%; }}"


def _page_content(content: Any, context: Any) -> None:
    size = percent("editor_text" if type(context).__name__ == "Editor" else "decks_text")
    if size != 100:
        content.head += f"<style id=kc-text>{_css(size)}</style>"


def _styled(web: Any) -> None:
    """A page loaded by its address (the statistics, a finished deck's)."""
    import aqt

    mw = aqt.mw
    key = KINDS.get(str(getattr(web, "title", "")))
    if key is None and mw is not None and web is getattr(mw, "web", None) and getattr(mw, "state", "") == "overview":
        key = "decks_text"
    if key is not None and percent(key) != 100:
        _set(web, percent(key))


def _set(web: Any, size: int) -> None:
    web.eval(assets.load("decks/pagetext.js", CSS=_css(size)))


@guard.safe(None)
def apply() -> None:
    """A size was changed: the deck list behind Preferences follows; the others as they open."""
    import aqt

    mw = aqt.mw
    if mw is not None and getattr(mw, "state", "") in ("deckBrowser", "overview"):
        _set(mw.web, percent("decks_text"))


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "DeckBrowser", "Overview", "Editor")
    styled = getattr(gui_hooks, "webview_did_inject_style_into_page", None)
    if styled is not None:
        styled.append(_styled)
