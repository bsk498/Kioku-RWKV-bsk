"""Review Heatmap (the add-on) on a phone's screen: its look, in web/system/heatmap.css. history.py keeps what it reads.

Only the kit's main switch.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from ..core import assets, pages


def look() -> str:
    return assets.style("system/heatmap.css")


def _dress(web_content: Any, _screen: Any) -> None:
    if on("enabled"):
        web_content.head += look()


def install() -> None:
    pages.dress(_dress, "DeckBrowser", "Overview")
