"""Smaller gaps in cards (`tight_cards`; Phone › Cards › Smaller Gaps in Cards).

The space between a card's question and its answer is blank lines: in the notes themselves (the question, two line
breaks, the blank to fill in) and in the note types' templates (between the text and the extra). As a card is about to
be shown, each line break that only makes a blank line is put in a `span.kc-gap`, and a style makes that a third of a
line high. Notes and templates are not touched, so the computer shows them as ever; with the switch off the span does
nothing.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from . import cardpage

logger = logging.getLogger(__name__)

STYLE = "kc-card-gaps"
# Kept as they are: what isn't text on the page, and text whose line breaks are meant; an equation's own text (with a
# <span> inside \[...\] or \(...\) MathJax would leave it as it is). A "<" that begins no tag ("pH < 7.0" typed as HTML)
# is text
_TOKEN = re.compile(
    r"<!--.*?-->|<(script|style|pre|textarea|svg|title)\b.*?</\1\s*>|<br\b[^>]*>|</?[a-z!?][^>]*>|<"
    r"|\\\[.*?\\\]|\\\(.*?\\\)|(?:[^<\\]|\\(?![\[(]))+|\\",
    re.S | re.I,
)
_NAME = re.compile(r"</?\s*([a-zA-Z0-9]+)")
_BLOCKS = frozenset(
    "div p hr ul ol dl dt dd table tbody thead tr center section article header footer blockquote details summary "  # noqa: SIM905
    "h1 h2 h3 h4 h5 h6 form fieldset".split()
)
_SHOWN = frozenset("img audio video iframe input button object embed canvas select math anki-mathjax li td th".split())  # noqa: SIM905
_BLANK = re.compile(r"(?:\s|&nbsp;|\u00a0)*\Z")


def css() -> str:
    return assets.load("review/cardspace.css") if on("tight_cards") else ""


def tighten(html: str) -> str:
    """The card with each blank line's break marked."""
    if "<br" not in html.lower():
        return html
    out: list[str] = []
    fresh = True  # at the start of a line: a break here leaves the line blank
    for match in _TOKEN.finditer(html):
        token = match.group()
        if token[0] != "<" or token == "<":
            fresh = fresh and _BLANK.match(token) is not None
        elif token[:3].lower() == "<br":
            if fresh:
                if out and out[-1][0] != "<" and out[-1].strip(" \t\r\n"):
                    token = out.pop() + token  # (a line of nothing but &nbsp;)
                token = f"<span class=kc-gap>{token}</span>"
            fresh = True
        elif not match.group(1) and not token.startswith("<!"):
            got = _NAME.match(token)
            name = got.group(1).lower() if got else ""
            if name in _BLOCKS:
                fresh = True
            elif name in _SHOWN:
                fresh = False
        elif (match.group(1) or "").lower() in ("pre", "textarea", "svg"):
            fresh = False
        out.append(token)
    return "".join(out)


def _will_show(text: str, _card: Any, kind: str) -> str:
    if not kind.startswith("review") or not on("tight_cards"):
        return text
    try:
        return tighten(text)
    except Exception:
        logger.exception("gaps in a card")
        return text


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.head += f'<style id="{STYLE}">{css()}</style>'


@guard.safe(None)
def apply() -> None:
    """The switch flipped with a card on the screen (one shown while it was off is marked from its next side on)."""
    cardpage.restyle(STYLE, css())


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.card_will_show.append(_will_show)
    pages.dress(_page_content, "Reviewer")
