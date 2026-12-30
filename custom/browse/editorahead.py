"""An editor's page that is ready before it is asked for (`editor_ahead`, no row).

Add, Edit and the lower half of Browse each open with a page of their own: Anki's editor, 6.6 MB of script that WebKit
reads, compiles and runs again for every window, which then fetches its texts, builds its toolbar and makes the note
type's fields. That was nearly all of the wait between the tap and the note. Now one such page is loaded ahead, goes
through all that without a note, and waits; the next editor that asks for this very page is given it, and what is left
is its note's own text (editorpage.py: how, and why that is safe). Here: which one, and when.

At rest there is none. Only an editor that has closed leads to one, so there are never more pages loaded ahead than
editors opened: the kind opened most of late on that screen (Edit in a review, Add or Browse on the deck list), and only
once nothing has gone on for PAUSE_MS: while it loads (0.3 s on a computer), the next card can be some 10 ms late, and a
tap on the top bar, whose process it shares (webshare.py), can wait 0.1 s. It is kept for KEEP_S after the last editor
closed; it costs some 50 MB in WebKit's process. Before that it goes when iOS warns that memory is short or ends its
process, when Kioku leaves the screen (and isn't made again when it comes back), the theme changes or the collection
closes.
"""

from __future__ import annotations

import copy
import logging
import sys
import time
import weakref
from dataclasses import dataclass, field
from typing import Any

from ..config import on
from ..core import guard, patch, state
from .editorpage import KIND, Ahead, give, instead, luck, useless
from .observe import observe

logger = logging.getLogger(__name__)

OPENED = 5  # so many of the last ones on a screen say which kind is next
PAUSE_MS = 3000  # no editor closed, no card shown or answered, no other screen for so long
KEEP_S = 600.0
SLOW_S = 10.0  # a page not ready by then won't be
SHORT_S = 900.0  # none for so long after iOS warned of memory or ended a page's process


@dataclass
class _Plan:
    ahead: Ahead | None = None  # the one that waits
    making: bool = False
    want: Any = None  # the text of the last editor's page, and what it is for (mediasrv.LegacyPage)
    open: int = 0  # editors
    closed: float | None = None  # when the last one was
    short: float | None = None  # when memory was
    timer: Any = None
    opened: dict[str, list[tuple[str, int]]] = field(
        default_factory=dict
    )  # by screen: the last few's kind and note type
    counted: Any = None  # the editor counted last (weakly: it leads to its whole window, closed or not)


_plan = _Plan()


# --- what the next one will be --------------------------------------------------------------------------------------


def _note_loaded(editor: Any) -> None:
    """On this screen an editor of this kind was opened, with a note of this type."""
    import aqt

    note = getattr(editor, "note", None)
    if note is None:
        return  # (Anki's new editor, in Browse, has only the note's id; what is made ahead here is for the other one)
    this = (aqt.mw.pm.editor_key(editor.editorMode), note.mid)
    last = _plan.opened.setdefault(aqt.mw.state, [])
    if _plan.counted is not None and _plan.counted() is editor and last:
        last[-1] = this  # (its next note)
    else:
        _plan.counted = weakref.ref(editor)
        last.append(this)
        del last[:-OPENED]


def _next() -> tuple[str, int] | None:
    """The kind opened most often of the last few on this screen, and its last note's type."""
    import aqt

    last = _plan.opened.get(aqt.mw.state, [])
    modes = [mode for mode, _mid in last]
    return max(reversed(last), key=lambda x: modes.count(x[0])) if last else None


def _fields(mid: int) -> dict[str, Any] | None:
    """What the empty fields are made from, as loadNote reads it; None: no fields (a type that's gone, image
    occlusion)."""
    import aqt
    from anki.models import StockNotetype
    from aqt import gui_hooks

    nt = aqt.mw.col.models.get(mid)
    if nt is None or nt.get("originalStockKind") == StockNotetype.OriginalStockKind.ORIGINAL_STOCK_KIND_IMAGE_OCCLUSION:
        return None
    flds, cloze = nt["flds"], aqt.mw.col.models.cloze_fields(mid)
    return {
        "names": [f["name"] for f in flds],
        "collapsed": [f["collapsed"] for f in flds],
        "cloze": [i in cloze for i in range(len(flds))],
        "plain": [f.get("plainText", False) for f in flds],
        "hints": [f.get("description", "") for f in flds],
        "fonts": [(gui_hooks.editor_will_use_font_for_field(f["font"]), f["size"], f["rtl"]) for f in flds],
    }


# --- made and dropped -----------------------------------------------------------------------------------------------


def _wait(ms: float) -> None:
    from aqt.qt import QTimer

    if _plan.timer is None:
        _plan.timer = QTimer()
        _plan.timer.setSingleShot(True)
        _plan.timer.timeout.connect(_due)
    _plan.timer.start(int(ms))


@guard.safe(None)
def _due() -> None:
    """The moment has come to make one, or to let it go."""
    left = 0.0 if _plan.closed is None else _plan.closed + KEEP_S - time.monotonic()
    if left <= 0:
        drop()
        return
    if _plan.ahead is None and not _plan.open:
        _make()
    if _plan.ahead is not None:
        _wait(left * 1000 + 1)


@guard.safe(None)
def _busy(*_args: Any) -> None:
    """A question, an answer or another screen comes up: not now."""
    if _plan.ahead is None and _plan.closed is not None and _plan.timer.isActive():
        _wait(PAUSE_MS)


def _may() -> bool:
    import aqt

    if not on("editor_ahead") or luck.off or aqt.mw is None or aqt.mw.col is None:
        return False
    return state.in_front() and (_plan.short is None or time.monotonic() - _plan.short >= SHORT_S)


def _make() -> None:
    found = _next() if _may() else None
    if found is None or _plan.want is None:
        return
    mode, note_type = found
    _plan.making = True
    try:
        _plan.ahead = Ahead(_plan.want, mode, _fields(note_type), _short)
    finally:
        _plan.making = False


@guard.safe(None)
def drop(*_args: Any) -> None:
    ahead, _plan.ahead = _plan.ahead, None
    if ahead is not None:
        ahead.forget()
        ahead.page.deleteLater()


@guard.safe(None)
def _theme(*_args: Any) -> None:
    """The colours are in the page's text: another one, known once an editor has been opened again."""
    drop()
    _plan.want = None


@guard.safe(None)
def _app_state(now: Any) -> None:
    from aqt.qt import Qt

    if now == Qt.ApplicationState.ApplicationSuspended:
        _plan.closed = None
        drop()


@guard.safe(None)
def _short(*_args: Any) -> None:
    """Memory is short: iOS says so, or has ended the page's process."""
    _plan.short = time.monotonic()
    drop()


@guard.safe(None)
def _closed(*_args: Any) -> None:
    _plan.open -= 1
    if on("editor_ahead"):
        _plan.closed = time.monotonic()
        _wait(PAUSE_MS)


# --- an editor asks for its page ------------------------------------------------------------------------------------


def _patch() -> None:
    from aqt.mediasrv import MediaServer
    from aqt.webview import AnkiWebPage

    @patch.around(AnkiWebPage, "__init__")
    def make(plain: Any, page: Any, *args: Any, **kwargs: Any) -> None:
        kind = kwargs.get("kind", args[1] if len(args) > 1 else None)
        if getattr(kind, "name", "") != KIND or _plan.making:
            plain(page, *args, **kwargs)
            return
        ahead = _plan.ahead
        if ahead is not None and ahead.usable and on("editor_ahead"):
            _plan.ahead = None
            with instead(ahead):
                plain(page, *args, **kwargs)
            give(ahead, page)
        else:
            if ahead is not None and not ahead.ready and time.monotonic() - ahead.made > SLOW_S:
                useless("it isn't ready in time")
            drop()
            plain(page, *args, **kwargs)
        _plan.open += 1
        page.destroyed.connect(_closed)

    @patch.around(MediaServer, "set_page_html")
    def set_page_html(plain: Any, server: Any, id: int, html: str, *args: Any, **kwargs: Any) -> None:  # noqa: A002
        plain(server, id, html, *args, **kwargs)
        page = server.get_page(id)
        if getattr(page.context, "name", "") == KIND:
            _plan.want = copy.copy(page)  # (core/loads.py names each load in the server's)


def _listen() -> None:
    state.watch_front(_app_state)
    if sys.platform == "ios":
        observe("UIApplicationDidReceiveMemoryWarningNotification", _short)


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    after_backend("editor ahead", _patch)
    gui_hooks.main_window_did_init.append(_listen)
    gui_hooks.editor_did_load_note.append(_note_loaded)
    for hook in (gui_hooks.state_will_change, gui_hooks.reviewer_did_show_question, gui_hooks.reviewer_did_show_answer):
        hook.append(_busy)
    gui_hooks.theme_did_change.append(_theme)
    gui_hooks.profile_will_close.append(drop)
