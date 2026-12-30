"""A page whose process ended is drawn again (`recover_pages`, on; no row).

Each page runs in a WebKit process of its own (windows' pages in the top bar's, webshare.py). iOS ends one when memory
runs short: often while Kioku waits in the background, at times in the middle of a review. Kioku answers by reloading
the page, but Anki draws in two steps, an empty page and then scripts that fill it, and a reload brings back only the
first: the card and the answer buttons are gone, and Anki sends the next scripts into the page while it is still
loading. RWKV then waits for a "card is on screen" that never comes, and Show Answer does nothing until the deck is
opened again.

Here the reload is left out, and Anki draws that part as it does by itself, with the scripts held until the page is
there:

- Review: both pages, and the side that was showing, with what the question had set on it. No sound a second time; the
  card's timer keeps its start.
- Deck list, a deck's page, top bar: from what Anki holds; nothing is counted or scored again.
- An open editor (Add, Edit, Browse's): what Anki sent the page when the window opened, then the note, with the field
  that was being written in. Only what was typed in the last 0.6 s is missing (the page tells Anki at each pause).

Nothing is drawn while Kioku isn't in front, as the new process would only be ended again. Kioku's check of Anki's web
server runs first: iOS takes its socket at the same times. Other pages, and one that can't be drawn, are reloaded as
before (webshare.again), and so is a page whose process ends more than REPEAT_LIMIT times in REPEAT_SECONDS: a card too
large for the phone's memory would do that each time. The log says how many cards a review's page had shown.
"""

from __future__ import annotations

import contextlib
import functools
import json
import logging
import sys
import time
import weakref
from collections.abc import Callable, Iterator
from ctypes import c_void_p
from typing import Any

from ..config import on
from ..core import guard, objc, pages, uikit
from ..core.state import in_front, watch_front
from . import webshare

logger = logging.getLogger(__name__)

DELEGATE = b"KiokuNavigationDelegate"
SELECTOR = b"webViewWebContentProcessDidTerminate:"
COALESCE_MS = 50  # the three pages' processes often end together
ROLES = (("top", "toolbarWeb"), ("main", "web"), ("bottom", "bottomWeb"))
REPEAT_LIMIT = 3  # times one page is drawn again...
REPEAT_SECONDS = 30.0  # ...within this long; then it is only reloaded

Lists = weakref.WeakKeyDictionary[Any, list[Any]]

_dead: set[str] = set()  # the parts to draw again, by role
_empty: list[Any] = []  # ... and the editors
_scheduled = False
_waiting = False  # until Kioku is in front again
_editors: Lists = weakref.WeakKeyDictionary()  # Anki's editors, with their page's first scripts: the kind, the buttons
_recent: Lists = weakref.WeakKeyDictionary()  # web views, with when their page's process ended lately
_cards_on_page = 0


# --- which page -----------------------------------------------------------------------------------------------------


def _is(web: Any, pointer: int) -> bool:
    try:
        native = uikit.native_view(web)
        return native is not None and native.ptr.value == pointer
    except Exception:  # (a window that is gone)
        return False


def _role(pointer: int) -> str | None:
    """top, main or bottom when the web view is one of the main window's."""
    import aqt

    return next((role for role, name in ROLES if _is(getattr(aqt.mw, name, None), pointer)), None)


def _editor(pointer: int) -> Any:
    """The open editor whose page the web view is."""
    return next((editor for editor in list(_editors) if _is(getattr(editor, "web", None), pointer)), None)


def _too_often(web: Any, role: str) -> bool:
    now = time.monotonic()
    recent = [t for t in _recent.get(web, ()) if now - t < REPEAT_SECONDS]
    _recent[web] = [*recent, now]
    if len(recent) == REPEAT_LIMIT:
        logger.warning(
            "page process ended (%s) %d times in %.0f s: reloaded only, not drawn again "
            "(what it shows may be too large for the phone's memory)",
            role,
            len(recent) + 1,
            now - recent[0],
        )
    return len(recent) >= REPEAT_LIMIT


def ended(pointer: int | None) -> bool:
    """A web view's process ended. True: its part of the screen is drawn again here, and Kioku's reload is left out."""
    import aqt

    if not on("recover_pages"):
        return False
    role = _role(pointer) if pointer else None
    editor = _editor(pointer) if pointer and role is None else None
    if role is None and editor is None:
        return webshare.again(pointer)
    web = editor.web if role is None else getattr(aqt.mw, dict(ROLES)[role])
    role = role or "editor"
    if _too_often(web, role):
        return False
    if editor is None:
        _dead.add(role)
    elif editor not in _empty:
        _empty.append(editor)
    after = f", after {_cards_on_page} cards on this page" if role == "main" and _cards_on_page else ""
    logger.warning("page process ended (%s%s); drawing it again", role, after)
    _schedule()
    return True


def _schedule() -> None:
    global _scheduled
    if _scheduled:
        return
    from aqt.qt import QTimer

    _scheduled = True
    QTimer.singleShot(COALESCE_MS, _recover)


# --- drawing again --------------------------------------------------------------------------------------------------


@contextlib.contextmanager
def _muted() -> Iterator[None]:
    """The card's sound was played when the side was first shown."""
    from aqt.sound import av_player

    own = av_player.__dict__.get("play_tags")
    av_player.play_tags = lambda *_args, **_kwargs: None
    try:
        yield
    finally:
        if own is None:
            del av_player.play_tags  # the class's method again
        else:
            av_player.play_tags = own


def _top(mw: Any) -> None:
    mw.toolbar.draw()
    mw.toolbar.redraw()  # the sync colour and spinner, which scripts set


def draw_side(reviewer: Any) -> None:
    """The side that was showing, on new pages (also for quietaudio.py)."""
    if reviewer.state != "answer":
        reviewer._showQuestion()
        return
    from aqt.theme import theme_manager

    # what showing the question had set on the page
    card = reviewer.card
    reviewer.web.eval(f"document.body.className = {json.dumps(theme_manager.body_classes_for_card_ord(card.ord))};")
    reviewer.web.eval(f"_drawFlag({card.user_flag()});")
    reviewer.web.eval(f"_drawMark({json.dumps(card.note().has_tag('marked'))});")
    # the question side of the bar first: it fills the counts the answer side shows
    reviewer._showAnswerButton()
    (getattr(reviewer, "_render_answer", None) or reviewer._showAnswer)()


def _review(mw: Any, main_dead: bool) -> None:
    reviewer = mw.reviewer
    if reviewer.card is None or reviewer.state not in ("question", "answer"):
        # between cards: Reviewer.nextCard makes both pages afresh
        reviewer._reps = None
        return
    if not main_dead:
        from ..review import bottombar

        bottombar.rebuild_bar()
        return
    reviewer._initWeb()  # both pages; scripts wait until each has loaded
    with _muted():
        draw_side(reviewer)


def _deck_list(mw: Any, main_dead: bool) -> None:
    from ..decks import inplace

    browser = mw.deckBrowser
    if not main_dead:
        browser._drawButtons()
        return
    inplace.forget()  # (nothing is there to change in place)
    render = getattr(browser, "_DeckBrowser__renderPage", None)
    if render is not None and getattr(browser, "_render_data", None) is not None:
        render(None)  # the page and its buttons, from the list Anki holds
    else:
        browser.refresh()


def _overview(mw: Any, main_dead: bool) -> None:
    from ..decks import inplace

    if not main_dead:
        mw.overview._renderBottom()
        return
    inplace.forget()
    mw.overview.refresh()  # (not its drawing alone: that asks the collection here and now, and no add-on is told)


def _edit(editor: Any) -> None:
    """Not Editor.setupWeb: add-ons would add their buttons and keys a second time."""
    from aqt.qt import QUrl

    web = editor.web
    if web._domDone:  # (else it was still loading, and what Anki sent is waiting for it as it should)
        web._domDone, web._pendingActions = False, list(_editors[editor])
        editor.loadNoteKeepingFocus()
    page = web.page()
    page.load(QUrl(page._last_load[0]))  # (not reload: WebKit has nothing to load again if this page never came up)


def _reload(web: Any, what: str) -> None:
    """As Kioku does for every page."""
    try:
        native = uikit.native_view(web)
        if native is not None:
            native.reload()
    except Exception:
        logger.exception("reloading the %s page", what)


def _draw(what: str, step: Callable[[], Any], webs: tuple[Any, ...], drawn: list[str]) -> None:
    """step(), or its web views reloaded if that fails."""
    try:
        step()
    except Exception:
        logger.exception("drawing %s again", what)
        for web in webs:
            _reload(web, what)
        what += " (reloaded)"
    drawn.append(what)


def redraw(mw: Any, dead: set[str]) -> list[str]:
    """Draw the parts whose process ended; what was done, for the log."""
    drawn: list[str] = []
    editors = [editor for editor in _empty if editor.web is not None]  # (None: its window has closed)
    _empty.clear()
    for editor in editors:  # (first: its window lies over the rest)
        _draw("an editor", functools.partial(_edit, editor), (editor.web,), drawn)
    if "top" in dead:
        _draw("top bar", functools.partial(_top, mw), (mw.toolbarWeb,), drawn)
    if roles := sorted(dead & {"main", "bottom"}):
        steps = {"review": _review, "deckBrowser": _deck_list, "overview": _overview}
        what = f"{mw.state} ({' and '.join(roles)})"
        webs = tuple(getattr(mw, dict(ROLES)[role], None) for role in roles)
        if mw.state in steps and mw.col is not None:
            _draw(what, functools.partial(steps[mw.state], mw, "main" in roles), webs, drawn)
        else:
            for web in webs:
                _reload(web, what)
            drawn.append(f"{what} (reloaded)")
    return drawn


@guard.safe(None)
def _check_server() -> None:
    """The pages come from it."""
    from kioku import mediaserver

    mediaserver.ensure_running()


def _recover() -> None:
    global _scheduled, _waiting
    import aqt

    _scheduled = False
    if not (_dead or _empty) or aqt.mw is None:
        return
    _waiting = not in_front()
    if _waiting:
        return
    dead = set(_dead)
    _dead.clear()
    _check_server()
    logger.info("drawn again: %s", ", ".join(redraw(aqt.mw, dead)) or "nothing")


def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if _waiting and state == Qt.ApplicationState.ApplicationActive:
        _schedule()


# --- cards on the review page ---------------------------------------------------------------------------------------


def _new_page(_content: Any, _reviewer: Any) -> None:
    global _cards_on_page
    _cards_on_page = 0


def _card_shown(*_args: Any) -> None:
    global _cards_on_page
    _cards_on_page += 1


@guard.safe(None)
def _editor_made(editor: Any) -> None:
    first = getattr(editor.web, "_pendingActions", None)  # (its page is loading: they wait for it)
    if first and hasattr(editor, "loadNoteKeepingFocus"):
        _editors[editor] = list(first)


# --- Kioku's answer to WebKit ---------------------------------------------------------------------------------------


def _process_ended(plain: Callable[[], None], webview: int) -> None:
    if not ended(webview):
        plain()


def _listen() -> bool:
    """Our function before Kioku's -[KiokuNavigationDelegate webViewWebContentProcessDidTerminate:], which runs for
    every page that isn't drawn again here. Only when Kioku has the class: its module defines it as it is imported."""
    from kioku_platform import webview

    if sys.platform != "ios" or not hasattr(webview, DELEGATE.decode()):
        return False
    return objc.override(DELEGATE, SELECTOR, None, (c_void_p,), _process_ended)


def _start() -> None:
    from aqt import gui_hooks

    gui_hooks.editor_did_init.append(_editor_made)  # (now, after the add-ons' own: what they send is in it)
    watch_front(_app_state)
    if _listen():
        logger.info("pages whose process ends are drawn again")


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_new_page, "Reviewer")
    gui_hooks.main_window_did_init.append(_start)
    gui_hooks.reviewer_did_show_question.append(_card_shown)
