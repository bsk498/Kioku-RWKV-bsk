"""Grade by swiping the card (`swipe_grade`; Phone › Gestures).

With the answer showing: right for Good and farther for Easy, left for Again and farther for Hard. The card follows the
finger a little and a round badge names what letting go will do, in that button's colour; back towards the start, or up
and down, and nothing happens. One finger, starting off the left edge (swipe back) and not on something that scrolls
sideways or takes taps, nor on an add-on's panel over the card. A card that is zoomed in or wider than the screen moves
as usual, without grades.

The first swipe grades nothing: it asks whether swipes may (`swipe_grade_asked`), since the same swipe can also be set
to go back to the decks. The grade goes through the same call as the buttons, so Undo, haptics and add-ons work as
before. While this is on, a swipe to the right on the question shows the answer (gestures.swipe). A second one right
behind it doesn't grade what nobody has read: it counts once the answer has been on the screen for a moment, and no
swipe does that began before it was there.
"""

from __future__ import annotations

import json
from typing import Any

from ..config import on, save, settings, value
from ..core import assets, guard, pages
from . import cardpage

NAMES = ("again", "hard", "good", "easy")


def config() -> dict[str, Any]:
    s = settings()
    words = dict(zip(NAMES, ("Again", "Hard", "Good", "Easy")))
    try:
        from aqt.utils import tr

        words = {n: str(getattr(tr, f"studying_{n}")()) for n in NAMES}
    except Exception:
        pass
    return {
        "on": on("swipe_grade"),
        "words": words,
        "colours": {n: str(s.get(f"color_{n}") or "#3f78e6") for n in NAMES},
    }


@guard.safe(None)
def _grade(name: str, _context: Any) -> None:
    import aqt
    from aqt.qt import QApplication

    from ..input import gestures, haptics

    if name == "tick":
        haptics.impact(haptics.SOFT, "flip_tick")
    elif name in NAMES and on("swipe_grade") and aqt.mw.state == "review":
        if QApplication.activePopupWidget() is not None:  # a menu is open over the card
            return
        if not value("swipe_grade_asked"):
            _ask()
            return
        gestures._do(aqt.mw.reviewer, name)


def _ask() -> None:
    """The first swipe: may swipes grade?"""
    import aqt
    from aqt.utils import ask_user_dialog

    def chosen(button: int) -> None:
        from ..input import gestures

        save({"swipe_grade_asked": True, "swipe_grade": button == 0})
        apply()
        gestures.push_config()  # (Swipe Right goes by it)

    ask_user_dialog(
        "Grade cards by swiping?\n\nSwipe right for Good, further for Easy. Swipe left for Again, further "
        "for Hard. You can change this in Settings, under Gestures.",
        chosen,
        buttons=["Turn On", "Not Now"],
        default_button=0,
        parent=aqt.mw,
        title="Swipe to Grade",
    )


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.head += assets.style("review/swipegrade.css")
        content.body += assets.script("review/swipegrade.js", CONFIG=config())


@guard.safe(None)
def apply() -> None:
    cardpage.tell(f"window.kcGrade && kcGrade({json.dumps(config())});")


def install() -> None:
    pages.dress(_page_content, "Reviewer")
    pages.listen("kc-grade", _grade)
