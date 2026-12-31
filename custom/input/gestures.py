"""Review gestures, after AnkiMobile's Taps, Swipes and Tools Overlay (Preferences › Phone › Gestures).

- Taps: a quick tap on the card (not on a link, button, field or other part of it that does something, and not while
  text is selected) does an action: on the question side Show Answer by default; on the answer side one action each for
  the left, centre and right thirds (none by default, so a stray tap never answers).
- Swipes: a quick sideways swipe on the card does an action, one each way (left does nothing by default). One in a part
  of the card that scrolls sideways (a wide table) is left alone.
- Swipe Right as long as nobody has chosen for it: back to the deck list, but Show Answer while Swipe to Grade is on.
  The same swipe on the answer is Good then, and one made a moment late, on the next question, left the review. Not one
  that begins at the left edge, which is iOS's way back (edgeback.py): it still goes back, on both sides of the card.
- On a deck's page a swipe set to go back returns to the deck list, and so does the one to the right with Show Answer.
- Tools Overlay: a small round button in the card's corner (left or right) with Undo and the review menu.
- What a tap or a swipe can do to the card or its note is what Anki's shortcuts do: the same functions of the reviewer.

The review page's own script does all of it (web/input/gestures.js): its touch listeners are passive, so they never
delay scrolling, nothing runs between touches, and Python hears of a touch only when it does something.
"""

from __future__ import annotations

from typing import Any

from ..config import on, settings
from ..core import assets, pages
from ..review import cardpage

ACTIONS = {
    "none": "Nothing",
    "show": "Show Answer",
    "again": "Again",
    "hard": "Hard",
    "good": "Good",
    "easy": "Easy",
    "undo": "Undo",
    "flag": "Red Flag",
    "mark": "Mark Note",
    "edit": "Edit Note",
    "bury": "Bury Card",
    "replay": "Replay Audio",
    "info": "Card Info",
    "tools": "Tools menu",
    "overview": "Back to the deck overview",
    "decks": "Back to the deck list",
}
BACK = {"overview", "decks"}
EASE = {"again": 1, "hard": 2, "good": 3, "easy": 4}
RED = 1  # Anki's first flag

TOOLS_ICON = (
    '<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="5" cy="12" r="2.1"/>'
    '<circle cx="12" cy="12" r="2.1"/><circle cx="19" cy="12" r="2.1"/></svg>'
)


def swipe(way: str) -> str:
    """What a swipe to this side does on the question."""
    s = settings()
    return s.get(f"swipe_{way}") or ("show" if s.get("swipe_grade") else "decks")


def _goes_back(way: str) -> bool:
    """On a deck's page."""
    return swipe(way) in (BACK | {"show"} if way == "right" else BACK)


def config() -> dict[str, Any]:
    """What the card's page has to know: what does nothing isn't sent."""
    s = settings()
    return {
        "taps": on("taps"),
        "swipes": on("swipes"),
        "tools": on("tools_overlay"),
        "position": s.get("tools_position", "right"),
        "zones": {
            "question": s.get("tap_question", "show"),
            "left": s.get("tap_left", "none"),
            "center": s.get("tap_center", "none"),
            "right": s.get("tap_right", "none"),
        },
        "swipe": {"left": swipe("left"), "right": swipe("right")},
        # a swipe from the left edge goes back, whatever one to the right does (Swipe From the Edge to Go Back)
        "edge": on("edge_back") and not s.get("swipe_right"),
    }


def _page_content(content: Any, _context: Any) -> None:
    """Also with every gesture off: one switched on later works without reopening the deck."""
    if on("enabled"):
        content.head += assets.style("input/gestures.css")
        content.body += assets.script("input/gestures.js", CONFIG=config(), ICON=TOOLS_ICON)


def _deck_page(content: Any, _context: Any) -> None:
    """Only if a swipe goes back: a deck's page has nothing else to swipe to."""
    if on("enabled") and on("swipes") and (_goes_back("left") or _goes_back("right")):
        content.body += assets.script("input/overviewback.js")


def push_config() -> None:
    """After a setting changed."""
    cardpage.tell(f"if (window.kcGestures) {{ kcGestures({assets.as_js(config())}); }}")


def _tools_menu(reviewer: Any) -> None:
    """Anki's ⋯ menu with Undo on top (moremenu.py frees the last one, as after the answer bar's ⋯)."""
    from aqt import gui_hooks
    from aqt.qt import QCursor, QMenu
    from aqt.utils import qtMenuShortcutWorkaround

    mw = reviewer.mw
    menu = QMenu(mw)
    menu.addAction("Undo", mw.undo)
    menu.addSeparator()
    reviewer._addMenuItems(menu, reviewer._contextMenu())
    gui_hooks.reviewer_will_show_context_menu(reviewer, menu)
    qtMenuShortcutWorkaround(menu)
    menu.popup(QCursor.pos())


def _do(reviewer: Any, action: str) -> None:
    """Through the reviewer's own link commands, as its buttons do."""
    if action == "show":
        if reviewer.state == "question":
            reviewer._linkHandler("ans")
    elif action == "undo":
        reviewer.mw.undo()
    elif action == "tools":
        _tools_menu(reviewer)
    elif action == "overview":
        reviewer.mw.moveToState("overview")
    elif action == "decks":
        reviewer.mw.moveToState("deckBrowser")
    elif action in EASE and reviewer.state == "answer":  # (answering needs the answer shown first)
        ease = EASE[action]
        if ease > len(reviewer._answerButtonList()):
            ease = reviewer._defaultEase()
        reviewer._linkHandler(f"ease{ease}")
    elif reviewer.card is not None and reviewer.state in ("question", "answer"):  # (else the next one is on its way)
        _to_card(reviewer, action)


def _to_card(reviewer: Any, action: str) -> None:
    from aqt.utils import tooltip

    from ..system import quietaudio

    if action == "flag":
        reviewer.set_flag_on_current_card(RED)  # (off again if it has it)
    elif action == "mark":
        reviewer.toggle_mark_on_current_note()
    elif action == "edit":
        reviewer.mw.onEditCurrent()
    elif action == "bury":
        reviewer.bury_current_card()
    elif action == "info":
        reviewer.on_card_info()
    elif action == "replay":
        if quietaudio.off():
            tooltip("Card Audio is off in Settings")
        else:
            reviewer.replayAudio()


def _made(gesture: str, context: Any) -> None:
    """tools, tap-<zone> or swipe-<way>, from a card's page or a deck's. swipe-edge: one from the left edge."""
    kind, _, where = gesture.partition("-")
    screen = type(context).__name__
    if screen == "Overview":
        if kind == "swipe" and on("swipes") and _goes_back(where):
            context.mw.moveToState("deckBrowser")
    elif screen == "Reviewer":
        if kind == "tools" and on("tools_overlay"):
            _tools_menu(context)
        elif kind == "tap" and on("taps"):
            _do(context, settings().get(f"tap_{where}", "none"))
        elif kind == "swipe" and on("swipes"):
            _do(context, "decks" if where == "edge" else swipe(where))


def install() -> None:
    pages.dress(_page_content, "Reviewer")
    pages.dress(_deck_page, "Overview")
    pages.listen("kc-gesture", _made)
