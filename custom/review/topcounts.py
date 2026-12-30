"""The due counts as Anki last made them for the answer bar: put into the top bar when their place is there.

Reviewer._remaining makes them for each question, and once more when RWKV's own come a moment after the card. They are
read there, so a card costs no further question to the engine, and the top bar's page is only written when a count
changed. Where they go is barlayout.py's. The most that was left is kept for the answer bar's progress line, whose page
may be made afresh in the middle of a review.
"""

from __future__ import annotations

import html
import json
import logging
import re
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import assets, guard, patch
from . import barlayout

logger = logging.getLogger(__name__)

_COUNT = re.compile(r"<span class=(new|learn|review)-count>(.*?)</span>", re.S)
_TAG = re.compile(r"<[^>]+>")
_WORDS = {"new": "new", "learn": "learning", "review": "to review"}


@dataclass
class _Counts:
    text: str = ""  # Anki's three counts for the card that is up ("" outside a review)
    most: int = 0  # the most that was left in this review
    shown: str = ""  # what the top bar has


_now = _Counts()


def in_top() -> bool:
    """The counts are the top bar's now."""
    return (
        on("bottombar")
        and on("topbar")
        and on("strip_counts")
        and barlayout.where("counts", barlayout.is_wide()) == "top"
    )


def most_left() -> int:
    """The most cards that were left in this review: what the answer bar's progress line starts from."""
    return _now.most


def counts_html(text: str) -> str:
    """Anki's three counts for the top bar: the figures alone, today's queue underlined."""
    out, words = [], []
    for kind, inner in _COUNT.findall(text or ""):
        figure = html.escape(html.unescape(_TAG.sub("", inner)).strip())
        words.append(f"{figure} {_WORDS[kind]}")
        if "<u>" in inner:
            figure = f"<u>{figure}</u>"
        out.append(f"<span class={kind}-count>{figure}</span>")
    if len(out) != 3:
        return ""
    return f'<span role=img aria-label="{", ".join(words)}">{"".join(out)}</span>'


def _left(text: str) -> int:
    """How many cards these counts are, 0 when one isn't known yet ("…", while RWKV counts)."""
    figures = [_TAG.sub("", inner).strip() for _kind, inner in _COUNT.findall(text)]
    return sum(map(int, figures)) if all(figure.isdecimal() for figure in figures) else 0


def _wanted() -> str:
    import aqt

    review = aqt.mw is not None and aqt.mw.state == "review"
    return counts_html(_now.text) if review and _now.text and in_top() else ""


def put(counts: str) -> str:
    """The script that puts them into the top bar's page."""
    return assets.load("review/topcounts.js", COUNTS=counts)


@guard.safe(None)
def update() -> None:
    """The top bar's counts as they should be now."""
    want = _wanted()
    if want != _now.shown:
        import aqt

        _now.shown = want
        aqt.mw.toolbarWeb.eval(put(want))


@guard.safe(None)
def refresh() -> None:
    """After a setting changed or the phone turned: asked afresh, since RWKV's own counts, which come after the card,
    are read here only while the counts are the top bar's."""
    import aqt

    reviewer = getattr(aqt.mw, "reviewer", None)
    if _now.text and in_top() and getattr(reviewer, "card", None) and getattr(reviewer, "_v3", None):
        reviewer._remaining()
    update()


def _left_tray(content: list[str], _toolbar: Any) -> None:
    """The bar drawn again: with the counts, when they are in it."""
    _now.shown = _wanted()
    if _now.shown:
        content.append(f"<span id=kc-tcounts>{_now.shown}</span>")


def _state(new: str, _old: str) -> None:
    if new != "review":
        _now.text, _now.most = "", 0
    update()


def install() -> None:
    from aqt import gui_hooks
    from aqt.reviewer import Reviewer

    @patch.around(Reviewer, "_remaining")
    def remaining(plain: Any, self: Any) -> str:
        text = plain(self)
        try:
            _now.text = text
            _now.most = max(_now.most, _left(text))
            update()
        except Exception:
            logger.exception("the counts in the top bar")
        return text

    if hasattr(Reviewer, "_finish_rwkv_remaining_count_refresh"):  # (Kioku's Anki: RWKV's counts, after the card)

        @patch.around(Reviewer, "_finish_rwkv_remaining_count_refresh")
        def finish(plain: Any, self: Any, *args: Any, **kwargs: Any) -> None:
            plain(self, *args, **kwargs)
            now = getattr(self, "_review_card_generation", 0)
            answer = self.state == "answer" and kwargs.get("generation", now) == now
            if not (answer or in_top()) or self.card is None or getattr(self, "_v3", None) is None:
                return
            try:
                text = self._remaining()
                if answer:  # (Anki tells its question side only; the kit's strip is on both, and "…" would stay in it)
                    self.bottom.web.eval(f"window.kcCounts && kcCounts({json.dumps(text)});")
            except Exception:
                logger.exception("RWKV's counts in the bars")

    gui_hooks.top_toolbar_will_set_left_tray_content.append(_left_tray)
    gui_hooks.state_did_change.append(_state)
