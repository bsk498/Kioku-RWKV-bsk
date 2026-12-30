"""Preferences' pages, which are the tabs of its tab widget: Anki's, Kioku's Advanced and the kit's.

Laid out as a list (prefsnav.py) the tabs themselves are hidden, and each of Anki's pages gets its scroll area and its
iOS look the first time it is wanted, not all eight as the window shows. Both are most of the time Preferences took to
open: putting a page in a scroll area has Qt style it twice.

Kioku fits the tab pages of every window to the screen as it shows and again at each rotation. `install` goes around the
two functions that do (kioku.windows), for Preferences laid out as a list only.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from ..core import patch
from ..core.state import unmarked

logger = logging.getLogger(__name__)

PHONE = "Phone"  # the tab of the kit's own pages

# Qt properties on the tab widget and on a page
IS_LIST = "kcNav"  # this tab widget's pages are opened from a list
LAZY_PAGES = "kcLazyPages"  # ... and Anki's get their scroll area when they are opened
ADOPT_PENDING = "kcAdoptPending"  # one of Anki's pages that isn't an iOS list yet
KEPT_BOTTOM = "kcBottom"  # on a page's body: the space it leaves at its end by itself

_kioku_scroll_pages: list[Callable[[Any], None]] = []  # Kioku's own, once it is patched


def title(tabs: Any, index: int) -> str:
    return unmarked(tabs.tabText(index))


def key(page: Any, text: str) -> str | None:
    """Which of Anki's and Kioku's pages this is, as its icon's name. None: one the kit doesn't know."""
    from aqt.qt import QScrollArea

    from ..ui import icons

    for _ in range(3):  # (Kioku may already have put the page in a scroll area)
        if page is None:
            break
        if name := icons.TABS.get(page.objectName()):
            return name
        page = page.widget() if isinstance(page, QScrollArea) else None
    return {PHONE: "phone", "Advanced": "advanced"}.get(text)


def hide_strips(tabs: Any) -> None:
    """The list replaces the tabs: Qt's tab bar and the strip Kioku adds for it, as the window shows, stay hidden."""
    from aqt.qt import QAbstractScrollArea, Qt

    tabs.tabBar().setVisible(False)
    try:
        import kioku.windows as windows

        parent = tabs.parentWidget()
        if parent is not None:
            direct = Qt.FindChildOption.FindDirectChildrenOnly
            for strip in parent.findChildren(windows.TabStrip, windows.TAB_STRIP, direct):
                strip.setVisible(False)
    except Exception:
        pass  # (a Kioku without a strip)
    # Kioku's scroll areas keep room for a scroll bar (none is drawn)
    for i in range(tabs.count()):
        page = tabs.widget(i)
        if isinstance(page, QAbstractScrollArea):
            page.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


# --- one of Anki's pages, the first time it is wanted ---------------------------------------------------------


def adopt(page: Any) -> None:
    """Its iOS look."""
    if page is None or not page.property(ADOPT_PENDING):
        return
    page.setProperty(ADOPT_PENDING, False)
    from ..ui import adopt

    try:
        adopt.adopt_page(page)
    except Exception:
        logger.exception("page %s", page.objectName())


def wrapped(tabs: Any, page: Any) -> Any:
    """The page in Kioku's scroll area, which takes its place among the tabs. Returns the tab's page."""
    from aqt.qt import QAbstractScrollArea

    if (
        page is None
        or isinstance(page, QAbstractScrollArea)
        or not tabs.property(LAZY_PAGES)
        or not page.property(ADOPT_PENDING)
        or not _kioku_scroll_pages
        or (index := tabs.indexOf(page)) < 0
    ):
        return page
    _scroll_only(tabs, page)
    wrapper = tabs.widget(index)
    if wrapper is not page:
        page.setProperty(ADOPT_PENDING, False)
        wrapper.setProperty(ADOPT_PENDING, True)
        # scrolling.py looks for scroll areas as a window comes to the front, before this one was there. At a fractional
        # scale (the interface size at 85%) nothing else clears what a scroll leaves on the screen.
        try:
            from ..input import flicks, scrollpaint

            flicks.coast(wrapper)
            scrollpaint.repaint_when_still(wrapper)
        except Exception:
            logger.exception("repaint after a scroll")
    return wrapper


def wrap_later(tabs: Any) -> None:
    """The pages of this new tab widget get their scroll areas one by one, as they are opened."""
    if _kioku_scroll_pages:
        tabs.setProperty(LAZY_PAGES, True)


def wrap_all(tabs: Any) -> None:
    """Every page in its scroll area at once, as Kioku does it (the list could not be made)."""
    if tabs.property(LAZY_PAGES) and _kioku_scroll_pages:
        tabs.setProperty(LAZY_PAGES, False)
        _kioku_scroll_pages[0](tabs)


def _scroll_only(tabs: Any, page: Any) -> None:
    """Kioku's _scroll_pages for page alone (None: for none of the plain pages). It skips a page with its own scroll
    area's name, so the others have that name for the call; the rest of what it does stays (pages that scroll by
    themselves, the relayout on a change of tab)."""
    from aqt.qt import QAbstractScrollArea

    import kioku.windows as windows

    left: list[tuple[Any, str]] = []
    for i in range(tabs.count()):
        w = tabs.widget(i)
        if w is None or w is page or isinstance(w, QAbstractScrollArea):
            continue
        left.append((w, w.objectName()))
        w.setObjectName(windows.SCROLL_PAGE)
    try:
        _kioku_scroll_pages[0](tabs)
    finally:
        for w, name in left:
            w.setObjectName(name)


# --- where a page is scrolled to, and its end -----------------------------------------------------------------


def scroll_area(page: Any) -> Any:
    """What scrolls on the page: itself, or a part of it (under a picture that stays)."""
    from aqt.qt import QAbstractScrollArea

    return page if isinstance(page, QAbstractScrollArea) else page.findChild(QAbstractScrollArea)


def scroll_value(page: Any) -> int | None:
    area = scroll_area(page)
    return None if area is None else area.verticalScrollBar().value()


def restore_scroll(page: Any, value: int | None) -> None:
    """The page back at value and at rest: the few pixels a tap drags it would carry on, and move it up a little with
    each visit to another page."""
    from aqt.qt import QScroller

    area = scroll_area(page)
    if area is None or value is None:
        return
    if QScroller.hasScroller(area.viewport()):
        QScroller.scroller(area.viewport()).stop()
    area.verticalScrollBar().setValue(value)


def end_room(page: Any, low: int) -> None:
    """low px more at the end of page (or under it, when it doesn't scroll): the band of the home indicator."""
    from aqt.qt import QAbstractScrollArea, QScrollArea, Qt

    if page is None:
        return
    area = page
    if not isinstance(page, QAbstractScrollArea):  # (a picture that stays, above the part that scrolls)
        area = page.findChild(QScrollArea, options=Qt.FindChildOption.FindDirectChildrenOnly)
    body = area.widget() if isinstance(area, QScrollArea) else None
    holder = body if body is not None and body.layout() is not None else page
    target = holder.layout() if holder is body else page
    m = target.contentsMargins()
    kept = holder.property(KEPT_BOTTOM)
    if kept is None:
        kept = m.bottom()
        holder.setProperty(KEPT_BOTTOM, kept)
    if m.bottom() != kept + low:
        target.setContentsMargins(m.left(), m.top(), m.right(), kept + low)


# --- Kioku's own fitting --------------------------------------------------------------------------------------


def _patch_fit_tabs() -> None:
    import kioku.windows as windows

    @patch.around(windows, "_fit_tabs")
    def fit_tabs(plain: Any, tabs: Any, narrow: Any) -> None:
        plain(tabs, narrow)  # (it shows its strip again each time)
        if tabs.property(IS_LIST):
            hide_strips(tabs)


def _patch_scroll_pages() -> None:
    """The kit's pages are not for it either: the answer bar's, whose picture stays above the part that scrolls, was put
    in a scroll area whole, and its tab lost to Back and to the list."""
    import kioku.windows as windows

    from ..core import compat

    if missing := compat.missing(windows, "_scroll_pages", "SCROLL_PAGE"):
        raise RuntimeError("Kioku's tab pages changed: " + ", ".join(missing))

    @patch.around(windows, "_scroll_pages")
    def scroll_pages(plain: Any, tabs: Any) -> None:
        if tabs.property(LAZY_PAGES):
            _scroll_only(tabs, None)
        else:
            plain(tabs)

    _kioku_scroll_pages[:] = [windows._scroll_pages.__wrapped__]


def install() -> None:
    for step in (_patch_fit_tabs, _patch_scroll_pages):
        try:
            step()
        except Exception:
            logger.exception("Preferences' pages: %s", step.__name__)
