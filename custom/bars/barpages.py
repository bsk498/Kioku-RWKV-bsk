"""The web pages of the top bar and the bottom bar, in the bars' style and colour (barstyle.py).

A bar with a colour of its own is a dark page whatever Anki's theme: it is made in night mode, with Anki's colours for
a bar replaced by shades of its own (web/bars/barpages.css). The style is in every bar's page, and what holds now
comes as classes and variables on the page's root (`look_js`), so a change of colour, style or theme is one script,
not a new page.

In `ToolbarWebView.stdHtml`, which draws each bar: what topbar.py and deckbar.py add to theirs, then that style. A
page is told of a theme only when it hasn't that theme yet. Settings: `bar_style`, `bar_tint`, `slate_color`.
"""

from __future__ import annotations

import contextlib
import functools
import logging
import weakref
from collections.abc import Iterator
from typing import Any

from ..config import on
from ..core import assets, patch
from . import barstyle

logger = logging.getLogger(__name__)

# (no pinch or double-tap zoom: with it WebKit also waits to see whether a tap is the first of two)
VIEWPORT = '<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">'


# --- the look -------------------------------------------------------------------------------

_app_night: list[bool] = []  # Anki's theme, while a bar draws itself in night mode


def app_night() -> bool:
    """Whether Anki is dark, also while a bar with a colour is being drawn."""
    from aqt.theme import theme_manager

    return _app_night[-1] if _app_night else bool(theme_manager.night_mode)


@contextlib.contextmanager
def forced_night() -> Iterator[None]:
    """Anki's theme manager says night mode while a bar with a colour of its own is drawn."""
    from aqt.theme import theme_manager

    if not barstyle.coloured():
        yield
        return
    before = theme_manager.night_mode
    _app_night.append(app_night())
    theme_manager.night_mode = True
    try:
        yield
    finally:
        theme_manager.night_mode = before
        _app_night.pop()


def colour() -> str:
    """The bars' colour now, #rrggbb."""
    return barstyle.fill(app_night())


def around() -> str:
    """What is around the bars' parts, #rrggbb: the page's colour (Capsule) or the bars' own (Classic)."""
    from . import pagecolour

    return pagecolour.as_hex() if barstyle.capsule() else colour()


def classes(top: bool = False) -> dict[str, bool]:
    """The classes on a bar page's root. top: the top bar's page (floating.py can leave it alone in its own view)."""
    from . import floating

    caps, coloured = barstyle.capsule(), barstyle.coloured()
    return {
        "kc-caps": caps,
        "kc-float": floating.active() and not (top and floating.top_home()),
        "kc-plain": caps and not coloured,
        "kc-slate": coloured,
    }


def look_js(top: bool = False) -> str:
    """The script that gives a bar's page the bars' style and colour as they are now."""
    from . import pagecolour

    c = colour()
    props = {
        "--kc-slate": c,
        "--kc-slate-0": barstyle.shade(c, -0.05),
        "--kc-slate-2": barstyle.shade(c, 0.05),
        "--kc-slate-3": barstyle.shade(c, 0.09),
        "--kc-cap-base": c,
    }
    if page := pagecolour.page.colour:
        props["--kc-corner-page"] = page
    sets = [f"r.style.setProperty('{name}','{value}');" for name, value in props.items()]
    sets += [f"r.classList.toggle('{name}',{'true' if on_ else 'false'});" for name, on_ in classes(top).items()]
    return "(function(){var r=document.documentElement;" + "".join(sets) + "})();"


# --- the pages ------------------------------------------------------------------------------


@functools.cache
def head() -> str:
    """In every bar's page."""
    return VIEWPORT + assets.style("bars/barhead.css")


@functools.cache
def style() -> str:
    return assets.style(
        "bars/barpages.css", SIDE=barstyle.SIDE, WIDE_SIDE=barstyle.WIDE_SIDE, TOP_WIDE=barstyle.TOP_WIDE
    )


def _is_top(web: Any) -> bool:
    from aqt.toolbar import TopWebView

    return isinstance(web, TopWebView)


def extra_head(web: Any, context: Any) -> str:
    """What a bar's page gets besides Anki's own; nothing with the kit switched off."""
    from aqt.toolbar import BottomWebView

    from . import deckbar, topbar

    if not on("enabled"):
        return ""
    own = topbar.head() if _is_top(web) else deckbar.head(web, context) if isinstance(web, BottomWebView) else ""
    look = f"<script>{look_js(_is_top(web))}</script>" if barstyle.styled() else ""
    return head() + own + style() + look


def paint_view(web: Any) -> None:
    """The view behind a bar's page, which shows where the page ends a fraction of a point short of it."""
    from aqt.qt import QColor

    try:
        web.page().setBackgroundColor(QColor(around()))
    except Exception:  # (its page is gone)
        pass


def _once(plain: Any, web: Any) -> None:
    """A page takes a theme with one script, and only one that it hasn't yet: Dark Mode turns the pages first and Qt's
    part follows (darkmode.py), when Anki tells every page again, and each would be laid out twice. A closed bar's
    page isn't shown again: the next one is drawn with the theme."""
    from ..review.askonce import instead
    from . import deckbar

    if not on("enabled"):
        plain(web)
        return
    theme, own = _theme_of(web), web.__dict__
    if own.get("_kc_theme") == theme and getattr(web, "_domDone", False):
        return
    parts: list[str] = []
    with instead(web, "eval", parts.append):
        plain(web)
    if deckbar.held_closed(web):
        return  # (the view has its colour, for the next page)
    if parts:
        web.eval(";\n".join(parts))
    if "_kc_theme" not in own:
        web.loadStarted.connect(functools.partial(_new_page, weakref.ref(web)))
    own["_kc_theme"] = theme


def _theme_of(web: Any) -> Any:
    """All that a page's theme is made of."""
    from aqt.toolbar import ToolbarWebView

    night = app_night()
    return (night, barstyle.coloured(), look_js(_is_top(web))) if isinstance(web, ToolbarWebView) else night


def _new_page(ref: Any) -> None:
    web = ref()
    if web is not None:
        web.__dict__["_kc_theme"] = None


def redraw_bars() -> None:
    """After a change of the bars' colour or style: recoloured in place."""
    import aqt

    from . import strip

    mw = aqt.mw
    if mw is None:
        return
    strip.refresh_window()
    for web in (mw.toolbarWeb, mw.bottomWeb):
        try:
            web.on_theme_did_change()
        except Exception:
            logger.exception("recolouring a bar")


def install() -> None:
    from aqt.toolbar import ToolbarWebView, TopWebView
    from aqt.webview import AnkiWebView

    @patch.around(ToolbarWebView, "stdHtml")
    def std_html(plain, self, body, css=None, js=None, head="", context=None, default_css=True):  # type: ignore[no-untyped-def]
        extra = extra_head(self, context)
        with forced_night():
            plain(self, body, css, js, head + extra, context, default_css)
        if barstyle.styled():
            paint_view(self)

    @patch.around(ToolbarWebView, "on_theme_did_change")
    def bar_turned(plain: Any, self: Any) -> None:
        def turn(web: Any) -> None:
            with forced_night():
                plain(web)
            web.eval(look_js(_is_top(web)))
            if barstyle.styled():
                paint_view(web)

        _once(turn, self)

    for cls in (AnkiWebView, TopWebView):
        patch.around(cls, "on_theme_did_change")(_once)

    # In a review the top bar copies the card's background, and at each change of its size Anki asks the card's page
    # how tall it is to line that up (two scripts, and a layout of the bar's page). A bar with a look of its own has
    # none of it
    @patch.around(TopWebView, "update_background_image")
    def update_background_image(plain: Any, self: Any) -> None:
        if not barstyle.styled():
            plain(self)

    @patch.around(TopWebView, "resizeEvent")
    def resized(plain: Any, self: Any, event: Any) -> None:
        if barstyle.styled():
            super(TopWebView, self).resizeEvent(event)
        else:
            plain(self, event)
