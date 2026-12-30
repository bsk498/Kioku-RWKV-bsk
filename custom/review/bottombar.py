"""The review screen's bottom bar, laid out like AnkiMobile (`bottombar`; Phone › Answer Bar).

Anki's desktop bar puts small buttons in a wide row with the interval floating above each one, and on a screen narrower
than 583 px its CSS hides Edit, More and the card timer. Here Again / Hard / Good / Easy fill the width as four coloured
buttons, the interval above the label, and on the question side one Show Answer button, as tall, takes their place. A
thin strip above them has a corner at each end (Edit, More) and a centre (the timebox's text, the due counts, the card's
timer); where each goes is a setting (barlayout.py), and so is every size (barsettings.py).

Anki's own page is kept, with another body (`bottom_html`, in place of Reviewer._bottomHTML) and a script around
reviewer-bottom.js's functions (web/review/bottombar.js). The element ids that Anki, the RWKV fork and that file use
(#middle, #time, #timebox-progress, #timebox-summary, #ansbut and its count spans) are there, so their calls work
unchanged. A changed setting is sent to the page at once (`push_live`); one that didn't get there goes before the next
side is drawn.

Battery: reviewer-bottom.js ticks once a second for the whole session, timer shown or not, and rewrites the timer each
time. Here a tick runs only while something on the screen counts and the app is in front, and the page changes only when
a text does.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from .. import config
from ..config import on
from ..core import assets, patch
from . import barheight, topcounts
from .askonce import read_once
from .barsettings import live_settings

logger = logging.getLogger(__name__)


def _seconds(reviewer: Any) -> int:
    """The card's time limit."""
    try:
        return max(0, int(reviewer.card.time_limit() // 1000))
    except Exception:
        return 60


def _apply_js(live: dict[str, Any]) -> str:
    return f"if (window.kcApply) {{ kcApply({json.dumps(live)}); }}"


def bottom_html(reviewer: Any) -> str:
    """The body of the bar's page, with the question's side in it when the card is about to be shown (firstcard.py)."""
    from aqt.utils import tr

    from . import firstcard

    card = reviewer.card
    timebox = reviewer.mw.col.conf["timeLim"]
    live = live_settings()
    reviewer._kc_limit = _seconds(reviewer) if card is not None else None
    reviewer._kc_revision, reviewer._kc_sent = config.revision, _apply_js(live)
    body = assets.load(
        "review/bottombar.html",
        EDIT=tr.studying_edit(),
        EDITKEY=tr.actions_shortcut_key(val="E"),
        MORE=tr.studying_more(),
        MOREKEY=tr.actions_shortcut_key(val="M"),
        TIME=card.time_taken() // 1000 if card is not None else 0,
        TIMEBOX=timebox,
        TIMEBOX_HIDDEN="" if timebox else " hidden",
        ALWAYS=json.dumps(live["always"]),
        LIMIT=60 if reviewer._kc_limit is None else reviewer._kc_limit,
        PEAK=topcounts.most_left(),
        PLACE=json.dumps(live["place"]),
    )
    script = assets.load("review/bottombar.js") + barheight.script()
    then = f"kcApply({json.dumps(live)});{firstcard.question_js(reviewer)}"
    return f"{assets.style('review/bottombar.css')}{body}<script>{script}</script><script>{then}</script>"


# --- a setting changed ----------------------------------------------------------------------------------------------


def _send(reviewer: Any) -> bool:
    """The bar's settings to its page, unless the page has them already: every save of a setting counts as a change,
    also of those the bar doesn't show. That is 1.2 KB of script, and the bar measured again."""
    js = _apply_js(live_settings())
    if getattr(reviewer, "_kc_sent", None) == js:
        return False
    reviewer._kc_sent = js
    reviewer.bottom.web.eval(js)
    return True


def push_live() -> None:
    """After a setting changed or the phone turned: restyle the review bar in place."""
    import aqt

    mw = aqt.mw
    reviewer = getattr(mw, "reviewer", None)
    if reviewer is None or mw.state != "review" or not on("bottombar"):
        return
    reviewer._kc_revision = config.revision
    if _send(reviewer):
        mw.progress.single_shot(50, mw.bottomWeb.adjustHeightToFit, False)


def _catch_up(reviewer: Any) -> None:
    """Before each question and answer: settings changed since the bar last took them (a live update that didn't land, a
    change made elsewhere) go first. Scripts run in order, so the side shown next is drawn with them."""
    if getattr(reviewer, "_kc_revision", None) != config.revision:
        reviewer._kc_revision = config.revision
        _send(reviewer)


def rebuild_bar() -> None:
    """The review bar drawn afresh, with the side that is up (All Phone Changes switched, the page's process ended)."""
    import aqt
    from aqt.reviewer import ReviewerBottomBar

    mw = aqt.mw
    reviewer = getattr(mw, "reviewer", None)
    if mw is None or mw.state != "review" or reviewer is None or reviewer.card is None:
        return
    reviewer.bottom.web.stdHtml(
        reviewer._bottomHTML(),
        css=["css/toolbar-bottom.css", "css/reviewer-bottom.css"],
        js=["js/vendor/jquery.min.js", "js/reviewer-bottom.js"],
        context=ReviewerBottomBar(reviewer),
    )
    reviewer._kc_revision = config.revision
    # the question side first (it fills the counts the answer side shows)
    reviewer._showAnswerButton()
    if reviewer.state == "answer":
        reviewer._showEaseButtons()


# --- Anki's bar -----------------------------------------------------------------------------------------------------


def install() -> None:
    from aqt.reviewer import Reviewer

    barheight.install()

    @patch.around(Reviewer, "_bottomHTML")
    def html(plain: Any, self: Any) -> str:
        if on("bottombar"):
            try:
                return bottom_html(self)
            except Exception:
                logger.exception("bottom bar")
        return plain(self)

    @patch.around(Reviewer, "_showAnswerButton")
    def question(plain: Any, self: Any) -> None:
        if not on("bottombar"):
            return plain(self)
        _catch_up(self)
        if self.card is None:
            return plain(self)
        with read_once(getattr(self.mw, "col", None)):
            # the time limit can differ between the decks of one session
            limit = _seconds(self)
            if getattr(self, "_kc_limit", None) != limit:
                self._kc_limit = limit
                self.bottom.web.eval(f"if (typeof kcLimit !== 'undefined') {{ kcLimit = {limit}; }}")
            plain(self)

    @patch.around(Reviewer, "_showEaseButtons")
    def answer(plain: Any, self: Any) -> None:
        if not on("bottombar"):
            return plain(self)
        _catch_up(self)
        with read_once(getattr(self.mw, "col", None)):
            plain(self)
