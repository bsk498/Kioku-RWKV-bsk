"""The deck list and a deck's page: on screen at once, then kept up to date in place (`in_place`; Phone › General ›
Redesigned Parts › Fast Deck Pages).

Left to itself Anki makes a new page of these two screens at each drawing, and only when all of it is known. Back on
the deck list it first counts every deck (70 to 110 ms on the phone); into a deck, RWKV first scores the deck, then the
deck's queue is built, then every deck is counted again. Only then is a page loaded, with all that add-ons draw on it:
a tap or a swipe would show nothing for a quarter of a second or more, and folding a deck, a sync, an undo and RWKV's
counts coming in would each load the whole page again, a blink and the list back at its top.

Anki, and every add-on, still says what both pages hold, at the same moments. What happens to it is new:

1. In place (here, with pageparts.py). What Anki draws is compared with what is on the screen, part by part: the rows,
   the counts, what add-ons put under them, the capsules. Only parts that differ are put in; nothing differs, nothing
   is done. A page that differs anywhere else (a setting, the theme, a deck's name) is loaded. So is one where an
   add-on's script would run a second time (Review Heatmap's excepted: it draws the new calendar), and one an add-on
   works on after each drawing.
2. At once (listscreen.py, deckscreen.py). Back on the list or into a deck, the page is loaded at the tap from what is
   known (deckfacts.py): the list's last counts, less what was studied since, and for the deck just studied the counts
   the answer bar showed. Nothing is asked of the collection for it, which RWKV may be holding. Anki's own drawing
   follows and goes in place, as in 1. If it can't MISSES times in a row, that screen's pages wait for Anki again until
   Kioku is next started.
3. A deck's page asks the collection nothing on the main thread: what drawing it needs is read right after the counts,
   on the thread that got those, and handed to Anki's own code (deckread.py).

A review count that RWKV is working out anew keeps its last number until the new one is there; "…" is for a deck with no
number yet.

For the kit's other modules: `may_stay` and `when_loaded` are for what goes with a new page only, `bare` says that the
page being made leaves something out. RWKV's work is untouched: what is scored, and when, stays Anki's (and
deckcounts.py's).
"""

from __future__ import annotations

import contextlib
import logging
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from ..core import assets, guard, pages, patch
from .deckfacts import deck_name, enabled, facts  # noqa: F401  (deck_name: moved, api.py has it from here)
from .deckread import give_back, known
from .pageparts import DECK, LIST, Page, differ, take_apart, where_unlike

logger = logging.getLogger(__name__)

STATE = {"deckBrowser": LIST, "overview": DECK}
MISSES = 3
LOST_S = 2.0  # a page not there after this long won't come: the next drawing loads it again


@dataclass
class _View:
    """The main web view, as far as these two screens go."""

    shown: Page | None = None  # what it was last sent, when that is one of the two
    # the drawing that is going on
    content: Any = None  # Anki's object, which add-ons may still add to
    table: str = ""  # a deck's page: Anki's own table, before add-ons
    early: bool = False  # it is made from what is known
    bare: bool = False  # ...and leaves something out that comes later: no capsules yet, they are under it
    or_else: bool = False  # it must go in place, or not at all (Loads)
    # since Kioku started
    off: set[str] = field(default_factory=lambda: {LIST, DECK})  # not shown at once (none, once _patch_web is in)
    missed: dict[str, int] = field(default_factory=dict)  # kind -> early pages in a row that had to be loaded again
    lost: dict[str, int] = field(default_factory=dict)  # kind -> times a change could not be put in
    no_heat: int = 0  # times the heatmap's script didn't draw when run again


view = _View()
counted = {"early": 0, "patched": 0, "same": 0, "loaded": 0}
when_loaded: list[Callable[[], None]] = []  # called when a page of these two was loaded, not put in place


class Loads(Exception):
    """This drawing can't go in place."""


# --- the main web view --------------------------------------------------------------------------------------


def _main(web: Any) -> bool:
    import aqt

    return aqt.mw is not None and web is getattr(aqt.mw, "web", None)


def forget() -> None:
    """The main web view shows something else, or nothing (its process ended): the next drawing is a page."""
    view.shown = None


def on_screen(kind: str) -> bool:
    return view.shown is not None and view.shown.kind == kind


def may_stay(kind: str) -> bool:
    """What is being drawn may go in place of the page on the screen; `when_loaded` tells when it didn't."""
    return on_screen(kind) and enabled()


def bare() -> bool:
    """capsules.py asks: they come with what is above them."""
    return view.bare


def _missed(kind: str, why: str) -> None:
    """An early page wasn't the one Anki drew. That can be, once; several in a row have a reason that stays."""
    n = view.missed[kind] = view.missed.get(kind, 0) + 1
    if n >= MISSES:
        view.off.add(kind)
    waits = "; it waits for its counts from now on" if n >= MISSES else ""
    logger.info("%s: not right when shown at once, %d in a row (%s)%s", kind, n, why, waits)


def _numbered(html: str, page: Page) -> str:
    """The page says which it is: a change meant for the one before it is left out. (One copy of a page of 250 KB:
    joining it from two parts took twenty times as long.)"""
    out = html.replace("<head>", f"<head><script>kcPage={page.number};</script>", 1)
    if out is html:
        page.number = 0
    return out


def _worked_on(kind: str) -> bool:
    """An add-on does something to this page each time it is drawn: on one that stays it would do it twice."""
    from aqt import gui_hooks

    hook = gui_hooks.deck_browser_did_render if kind == LIST else gui_hooks.overview_did_refresh
    return any(not _ours(fn) for fn in hook._hooks)


def _ours(fn: Any) -> bool:
    return str(getattr(getattr(fn, "fn", fn), "__module__", "") or "").startswith(("kioku", "aqt", "anki."))


def change_js(change: dict[str, Any], page: int) -> str:
    """What puts a change (differ's) into the page with this number; none: that page is bright again, and stays."""
    return assets.load("decks/inplace.js", CHANGE=change | {"page": page})


def _put(web: Any, new: Page, html: str, context: Any) -> bool:
    """The page on the screen made into the new one without a load, if it can be."""
    import aqt

    old = view.shown
    if old is None or old.kind != new.kind or view.lost.get(new.kind, 0) > 1:
        return False
    if not getattr(web, "_domDone", True) and time.monotonic() - old.sent > LOST_S:
        return False
    change = None if not old.early and _worked_on(new.kind) else differ(old, new, view.no_heat < 2)
    if change is None:
        if old.early and not new.early and new.deck in (0, old.deck):  # (else: another was tapped before Anki was done)
            _missed(new.kind, where_unlike(old, new))
        return False
    if old.early:
        view.missed[new.kind] = 0
    counted["patched" if change else "same"] += 1
    new.sent, new.number = old.sent, old.number
    html = _numbered(html, new)
    view.shown = new
    js = change_js(change, new.number)

    def serve(_answer: Any = None) -> None:
        """What a reload of the page would get."""
        if view.shown is new:
            aqt.mw.mediaServer.set_page_html(id(web), html, context)

    if getattr(web, "_domDone", True):
        serve()
        web.eval(js)
    else:  # still on its way: it might be sent this one already, and have the change put in on top
        web.evalWithCallback(js, serve)
    return True


def _patch_web() -> None:
    from aqt.mediasrv import PageContext
    from aqt.webview import AnkiWebView

    @patch.around(AnkiWebView, "setHtml")
    def set_html(plain: Any, self: Any, html: str, *args: Any, **more: Any) -> None:
        content = view.content if _main(self) else None
        if content is None:
            return plain(self, html, *args, **more)
        view.content = None
        new, context = None, args[0] if args else more.get("context")
        try:
            new = take_apart(html, content, view.table) if enabled() else None
            if new is not None:
                new.early, new.deck = view.early, int(known("did") or 0) if new.kind == DECK else 0
                if new.kind == LIST and not new.early:
                    facts.under = new.under
                if _put(self, new, html, PageContext.UNKNOWN if context is None else context):
                    return None
        except Exception:
            logger.exception("drawing in place")
        if view.or_else:
            raise Loads
        if view.early and new is None:  # (another add-on builds this page its own way)
            _missed(LIST if hasattr(content, "tree") else DECK, "not as Anki builds it")
            return None
        plain(self, html if new is None else _numbered(html, new), *args, **more)
        view.shown = new
        if new is not None and not new.early:
            counted["loaded"] += 1
        for fn in when_loaded:
            fn()
        return None

    @patch.around(AnkiWebView, "load_url")
    def load_url(plain: Any, self: Any, *args: Any, **more: Any) -> None:
        if view.shown is not None and _main(self):
            forget()
        plain(self, *args, **more)

    view.off.clear()


def _not_put(why_and_page: str, _context: Any) -> None:
    """The page says that a change could not be put in ("table:12"): it is drawn again."""
    import aqt

    page, mw = view.shown, aqt.mw
    why, _, number = why_and_page.partition(":")
    if page is None or number and int(number) != page.number:
        return
    forget()
    logger.warning("%s: not put in place (%s); drawn again", page.kind, why)
    if why == "heatmap":
        view.no_heat += 1
    elif why != "late":  # (something else changes this page: twice, and Anki's own is loaded each time, alone)
        lost = view.lost[page.kind] = view.lost.get(page.kind, 0) + 1
        _missed(page.kind, why)
        if lost > 1:
            view.off.add(page.kind)
    if STATE.get(mw.state) == page.kind:
        if page.kind == LIST:
            mw.deckBrowser._DeckBrowser__renderPage(None)
        else:  # (not its drawing alone: add-ons work on the page after it)
            mw.overview.refresh()


# --- a drawing: Anki's, or one at once ----------------------------------------------------------------------


@guard.safe(None)
def told(_screen: Any, content: Any) -> None:
    """What is being drawn, before add-ons add to it."""
    view.content = content
    if hasattr(content, "table"):
        view.table = content.table
        give_back()


def starts() -> None:
    """Anki begins to draw one of the two: what an earlier drawing left unfinished isn't this one's."""
    view.content = None


@contextlib.contextmanager
def only(hook: Any, *calls: Callable[..., None]) -> Iterator[None]:
    """One of Anki's hooks with just these callbacks."""
    own = hook._hooks
    hook._hooks = list(calls)
    try:
        yield
    finally:
        hook._hooks = own


def at_once(kind: str, draw: Callable[[], None], bare: bool) -> None:
    """The page as `draw` makes it from what is known; `bare`: something is left out, which Anki's own brings."""
    view.early, view.bare = True, bare
    try:
        draw()
        if on_screen(kind):
            counted["early"] += 1
    finally:
        view.early, view.bare, view.content = False, False, None


def stays(draw: Callable[[], None]) -> bool:
    """Whether what `draw` draws could go in place; if not, nothing was sent."""
    view.or_else = True
    try:
        draw()
        return True
    except Loads:
        return False
    finally:
        view.or_else = False


def status() -> str:
    if not enabled():
        return "Off: the deck list and a deck's page are loaded each time."
    text = (
        f"Since Kioku started: {counted['early']} shown at once, {counted['patched']} changed in place,"
        f" {counted['same']} unchanged, {counted['loaded']} loaded"
    )
    if view.off:
        text += "; waits for its counts: " + ", ".join(sorted(view.off))
    return text + "."


def install() -> None:
    from aqt import gui_hooks

    from ..core.start import after_backend

    gui_hooks.deck_browser_will_render_content.append(told)
    gui_hooks.overview_will_render_content.append(told)
    gui_hooks.collection_did_load.append(lambda *_a: forget())
    pages.listen("kcplace", _not_put)
    after_backend("the deck list and deck pages in place", _patch_web)
