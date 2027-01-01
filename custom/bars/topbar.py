"""One compact row at the top (Phone › Top Bar, `topbar`).

On a phone Anki shows two rows at the top: Qt's menu row (File, Edit, View, Tools, Help) and Anki's toolbar (Decks,
Add, Browse, Stats, Sync). Here the menu row goes (Kioku's own property for that: no height, its shortcuts still work)
and a ☰ at the left of the toolbar opens the same menus.

The toolbar's page is one grid row, `top_height` high with `top_text` for its text: ☰ and the usage readout at the
left, the links in the middle, RWKV, the time and the battery at the right (web/bars/topbar.css), drawn closer
together where they don't fit (topfit.js). With capsules the view takes the height its page says the capsule needs
(topsize.js, `_sized`).
"""

from __future__ import annotations

import functools
import logging
from typing import Any
from urllib.parse import quote

from ..config import on, value
from ..core import assets, guard, pages, pagescale, patch, uikit
from . import barstyle

logger = logging.getLogger(__name__)

HIDE_MENU_ROW = "kioku_hide_menu_row"  # kioku.patches
MENU_LINK = "kcmenu"
MENU_BUTTON = (
    f'<a class=hitem id=kc-menu tabindex="-1" aria-label="Menu" title="Menu" href=# '
    f"onclick=\"return pycmd('{MENU_LINK}')\">"
    '<svg viewBox="0 0 20 14" preserveAspectRatio="none" aria-hidden="true">'
    '<path d="M1 1.25H19M1 7H19M1 12.75H19" stroke="currentColor" stroke-width="2" '
    'stroke-linecap="round" vector-effect="non-scaling-stroke" fill="none"/></svg></a>'
)


# --- the page ------------------------------------------------------------------------------------


def _drawn(symbol: str) -> str:
    """One of the tab bar's symbols as a mask, so it takes the ink of what it stands in."""
    from .tabbar import SYMBOLS

    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{SYMBOLS[symbol]}</svg>'
    return f'url("data:image/svg+xml,{quote(svg)}")'


@functools.cache
def css() -> str:
    return assets.load("bars/topbar.css", SYNC=_drawn("sync"))


@functools.cache
def scripts() -> str:
    return assets.script("bars/topfit.js") + assets.script("bars/synclink.js") + assets.script("bars/topsize.js")


def head() -> str:
    """Added to the top bar's page (barpages.extra_head)."""
    if not on("topbar"):
        return ""
    sizes = f":root {{ --kc-top-h: {int(value('top_height'))}px; --kc-top-text: {int(value('top_text'))}px; }}"
    return f"<style>{sizes}{css()}</style>{scripts()}"


@guard.safe(None)
def _count_alone() -> None:
    """Kioku's count of the media files downloaded is "↓72": beside the turning symbol the number says it, and without
    the arrow a count of four digits still fits in Sync's place (topbar.css)."""
    from kioku import ankiwebsync

    ankiwebsync._BADGE_JS = ankiwebsync._BADGE_JS.replace(
        "b.textContent = text;", "b.textContent = text.replace('↓', '');"
    )


def _sized(told: str, _context: Any) -> None:
    """The top capsule's page has said how much room it takes, "height:width" in its own px."""
    import aqt

    from ..review import barheight

    web = aqt.mw.toolbarWeb
    css_px, _, inner = told.partition(":")
    width = float(inner or 0)
    height = pagescale.page_to_qt(int(float(css_px)), width, web)
    if barstyle.capsule() and 20 < height < 120 and barheight.told(web, width, height) and web.height() != height:
        web._onHeight(height)  # (Anki's own way: it keeps the number too)


def push_height() -> None:
    """After a size changed: no redraw, two variables and a refit."""
    import aqt

    mw = aqt.mw
    if mw is None or not on("topbar"):
        return
    mw.toolbarWeb.eval(
        f"(function(s){{s.setProperty('--kc-top-h', '{int(value('top_height'))}px');"
        f"s.setProperty('--kc-top-text', '{int(value('top_text'))}px');}})(document.documentElement.style);"
    )
    mw.progress.single_shot(50, mw.toolbarWeb.adjustHeightToFit, False)


def redraw() -> None:
    import aqt

    apply_menu_row()
    uikit.update_edges()
    try:
        aqt.mw.toolbar.draw()
    except Exception:
        logger.exception("redrawing the top bar")


# --- ☰ ---------------------------------------------------------------------------------------------


def show_menus() -> None:
    """Settings, the review's menu, then Anki's menus: under the bar at its left end, under the three lines and not
    under the finger, where the first row would take a stray lift. One list at a time (menus.py)."""
    import aqt
    from aqt.qt import QPoint

    from ..review import reviewmenu
    from ..settings import settings_ui
    from ..ui import menus

    mw = aqt.mw
    web = mw.toolbarWeb
    try:
        left = uikit._safe_margins()[0]
    except Exception:
        left = 0
    pos = web.mapToGlobal(QPoint(int(left) + 8, int(web.height()) + 4))
    items: list[Any] = [
        ("Settings…", settings_ui.open_preferences),
        (reviewmenu.LABEL, lambda: reviewmenu.show(pos)),
        None,
    ]
    items += [a for a in mw.form.menubar.actions() if a.isVisible() and a.menu() is not None]
    menus.show(mw, items, pos)


def _left_tray(content: list[str], toolbar: Any) -> None:
    if on("topbar"):
        toolbar.link_handlers[MENU_LINK] = show_menus
        content.insert(0, MENU_BUTTON)


def apply_menu_row() -> None:
    import aqt

    mw = aqt.mw
    if mw is not None and bool(mw.property(HIDE_MENU_ROW)) != on("topbar"):
        mw.setProperty(HIDE_MENU_ROW, on("topbar"))


def install() -> None:
    from aqt import gui_hooks
    from aqt.toolbar import ToolbarWebView, TopWebView

    @patch.around(TopWebView, "show")
    def show(plain: Any, self: Any) -> None:
        """Anki takes a class off the bar's page each time; only its own hiding of the bar puts it there."""
        if self.hidden or not on("enabled"):
            plain(self)
        else:
            ToolbarWebView.show(self)

    gui_hooks.top_toolbar_will_set_left_tray_content.append(_left_tray)
    gui_hooks.main_window_did_init.append(apply_menu_row)
    pages.listen("kctoph", _sized)
    _count_alone()
