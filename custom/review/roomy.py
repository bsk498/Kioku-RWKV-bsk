"""More room for the card: bars that step aside during a review (`bars_away`; Phone › Cards › Hide in Reviews).

Nothing, Top Bar or Both Bars. The top bar folds away as the first card shows and stays away from card to card; a tap at
the card's top edge, where a small handle is, brings it back until the next card. With Both Bars the answer bar is away
on the question side too, and comes with the answer (with Swipe to Grade on it stays away, and a tap at either edge
brings it back).

A bar is folded to one pixel in a single step: one layout of the card, no animation that would lay it out again on every
frame. While it is folded the heights its page and Anki ask for are kept for when it comes back. Anki's own Hide Top Bar
and Hide Bottom Bar are left as they are.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from ..config import on, settings
from ..core import assets, guard, pages, patch
from . import cardpage

logger = logging.getLogger(__name__)

MODES = {"off": "Nothing", "top": "Top Bar", "both": "Both Bars"}
ROOM = "kc-card-room"


@dataclass
class _Bars:
    away: dict[str, bool] = field(default_factory=lambda: {"top": False, "bottom": False})
    peek: bool = False  # brought back by a tap, until the next card
    told: tuple[bool, bool, str] | None = None  # what the card's page knows


_bars = _Bars()


def mode() -> str:
    s = settings()
    got = str(s.get("bars_away") or "off")
    return got if s.get("enabled") and got in MODES else "off"


def wanted() -> tuple[bool, bool]:
    """(top bar away, answer bar away) now."""
    import aqt

    from . import topcounts

    mw = aqt.mw
    chosen = mode()
    if chosen == "off" or mw is None or mw.state != "review" or _bars.peek:
        return False, False
    question = getattr(mw.reviewer, "state", None) == "question"
    # (a top bar with the counts in it stays)
    return not topcounts.in_top(), chosen == "both" and (question or on("swipe_grade"))


def strip_colour() -> tuple[int, int, int] | None:
    """The card's colour while the top bar is away, for the strip behind the status bar."""
    from . import cardedge

    return cardedge._s["set"] if _bars.away["top"] else None


def _views() -> dict[str, Any]:
    import aqt

    return {"top": getattr(aqt.mw, "toolbarWeb", None), "bottom": getattr(aqt.mw, "bottomWeb", None)}


def _turn(name: str, web: Any, away: bool) -> None:
    """One bar folded, or back at the height it had or was given since."""
    if away:
        web._kc_full = web.height()
        web.setFixedHeight(1)
        _bars.away[name] = True
    else:
        _bars.away[name] = False
        web.setFixedHeight(max(1, int(getattr(web, "_kc_full", 0) or web.height())))
        web.adjustHeightToFit()
    if name == "top":
        from ..bars import strip

        strip.refresh_window()
    else:
        web.hidden = away  # (Kioku's screenedges leaves the home indicator's room to the card's page)
        _edges()


@guard.safe(None)
def update(*_args: Any) -> None:
    top, bottom = wanted()
    views = _views()
    for name, away in (("top", top), ("bottom", bottom)):
        if views[name] is not None and _bars.away[name] != away:
            _turn(name, views[name], away)
    state = (top, bottom, mode())
    if _bars.told != state:
        _bars.told = state
        shown = assets.as_js({"top": top, "bottom": bottom, "mode": state[2]})
        cardpage.tell(f"window.kcBars && kcBars({shown});")


@guard.safe(None)
def _edges() -> None:
    """Kioku pads the page or the bar for the home indicator: again now."""
    import aqt
    from aqt.qt import QCoreApplication, QEvent

    QCoreApplication.postEvent(aqt.mw, QEvent(QEvent.Type.ShowToParent))
    aqt.mw.resize(aqt.mw.size())


def _question(*_args: Any) -> None:
    from ..bars import strip

    _bars.peek = False
    update()
    strip.check_strip()


def _state(new: str, _old: str) -> None:
    from ..core import uikit

    _bars.peek = False
    if new != "review":
        update()
    uikit.update_edges()


def _said(what: str, _context: Any) -> None:
    """The handle tapped: the bars back until the next card, or away again."""
    if what == "peek":
        _bars.peek = not _bars.peek
        update()


def _page_content(content: Any, _context: Any) -> None:
    if not on("enabled"):
        return
    from . import firstcard

    _bars.told = (False, False, "off")  # as the page is
    if mode() != "off" and firstcard.coming():
        firstcard.once_there(update)  # folded as the answer bar comes: one layout of the card
    content.head += f"<style id={ROOM}>{_room()}</style>{assets.style('review/roomy.css')}"
    content.body += assets.script("review/roomy.js")


def _room() -> str:
    from ..bars import barstyle

    return assets.load("review/cardroom.css") if barstyle.capsule() else ""


@guard.safe(None)
def push_room() -> None:
    """Bar Style changed with a card on screen."""
    cardpage.restyle(ROOM, _room())


def _patch() -> None:
    """A folded bar's page still measures itself, and so do the kit's own checks: what it is told then is for later."""
    from aqt.toolbar import BottomWebView, TopWebView

    def keeps(name: str, owner: type, how: str) -> None:
        @patch.around(owner, how)
        def told(plain: Any, self: Any, height: int) -> None:
            if not _bars.away[name]:
                plain(self, height)
            elif height > 1:
                self._kc_full = height

    keeps("top", TopWebView, "setFixedHeight")
    keeps("bottom", BottomWebView, "setFixedHeight")
    if hasattr(BottomWebView, "animate_height"):
        keeps("bottom", BottomWebView, "animate_height")


def install() -> None:
    from aqt import gui_hooks

    _patch()
    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-bars", _said)
    gui_hooks.reviewer_did_show_question.append(_question)
    gui_hooks.reviewer_did_show_answer.append(update)
    gui_hooks.state_did_change.append(_state)
