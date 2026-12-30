"""The deck list's table has a name, `kc-decks`.

Anki gives it none, so a rule for it had to say "the table with a .decktd in it" (`:has`), which WebKit asks of the
whole table, and for Kioku's own phone style (webscripts.PHONE_CSS) of the page and its body too, again at every
change: at each of the counts that RWKV sends one by one. Here the table is named as the page is made, and Kioku's
rules are written with that name, as strong as they were. Words that a later Kioku writes differently stay as they are.
"""

from __future__ import annotations

import logging
import re
from functools import lru_cache
from typing import Any

from ..core import patch

logger = logging.getLogger(__name__)

NAMED = "<table class=kc-decks"
_TABLE = re.compile(r"<table\b(?![^>]*\bclass=)(?=(?:(?!<table\b).)*?\bdecktd\b)", re.S)
_RULES = (
    (":not(:has(.decktd))", ":not(.kc-decks)"),
    ("table:has(.decktd)", "table.kc-decks"),
    ("html:has(.decktd)", "html:root"),
    ("body:has(.decktd)", ":root body"),
)


def give(content: Any) -> bool:
    """The name put on the table that holds the decks; False: there is none (another Anki's page)."""
    content.body, found = _TABLE.subn(NAMED, content.body, count=1)
    return bool(found)


def without(css: str) -> str:
    """The kit's own rules for a page whose table has no name."""
    return css.replace("table.kc-decks", "table:has(.decktd)")


@lru_cache(maxsize=2)
def _by_name(css: str) -> str:
    for old, new in _RULES:
        css = css.replace(old, new)
    return css


def install() -> None:
    try:
        from kioku import webscripts

        @patch.around(webscripts, "with_viewport")  # (puts Kioku's style into each page Anki makes)
        def with_viewport(plain: Any, page: str, *args: Any, **kwargs: Any) -> str:
            page = plain(page, *args, **kwargs)
            css = getattr(webscripts, "PHONE_CSS", "")
            return page.replace(css, _by_name(css), 1) if css and NAMED in page else page

    except Exception:
        logger.info("Kioku's page style isn't where it was: the deck list keeps it as it is", exc_info=True)
