"""The cards and the editor beside Browse's open sidebar (browsetree.py), and when a window's sidebar begins.

On a phone held upright the sidebar takes four fifths of the width. Squeezed into the 60 points that are left, the
editor's page was laid out twice for each look at the sidebar. Here both keep their size and move aside as one: what is
left shows a strip of them as they are.

Loaded with Anki's Browse, not before.
"""

from __future__ import annotations

from typing import Any

from aqt.browser.browser import Browser
from aqt.qt import QEvent, QObject, QRect, QWidget

from ..core import guard, patch
from .browsetree import side_of
from .shape import upright


class _Moves(QObject):
    """The cards and the editor have been moved, or have another size."""

    @guard.safe(False)
    def eventFilter(self, middle: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() in (QEvent.Type.Resize, QEvent.Type.Move):
            aside(middle.window())
        return False


@guard.safe(None)
def _hold(browser: Any) -> None:
    """Before the sidebar opens: what is in the middle stays as it is laid out."""
    lay = browser.form.centralwidget.layout()
    if lay is not None and browser.isVisible() and browser.sidebarDockWidget.isHidden() and upright(browser):
        lay.setEnabled(False)


def aside(browser: Any) -> None:
    """Upright with the sidebar open: laid out for the whole width. Else: as Anki has it."""
    middle = browser.form.centralwidget
    lay = middle.layout()
    if lay is None:
        return
    if upright(browser) and not browser.sidebarDockWidget.isHidden():
        lay.setEnabled(False)
        whole = QRect(0, 0, browser.contentsRect().width(), middle.height())
        if lay.geometry() != whole:
            lay.setGeometry(whole)
    elif not lay.isEnabled():
        lay.setEnabled(True)
        lay.invalidate()
        lay.activate()
    # Qt moves iOS's view of a widget that has one (the editor's page) only with the widget, not with what it is in
    for web in middle.findChildren(QWidget):
        window = web.windowHandle()
        if window is not None and web.isVisible():
            window.setGeometry(QRect(web.mapTo(web.nativeParentWidget(), web.rect().topLeft()), web.size()))


def patch_browser() -> None:
    @patch.around(Browser, "setupSidebar")
    def setup(plain: Any, browser: Any) -> None:
        plain(browser)
        side = side_of(browser.sidebar)
        if side is not None:
            browser._kc_moves = _Moves(browser)
            browser.form.centralwidget.installEventFilter(browser._kc_moves)
            side.begin()

    @patch.around(Browser, "showSidebar")
    def show_sidebar(plain: Any, browser: Any, show: bool = True) -> None:
        side = side_of(browser.sidebar)
        if show and side is not None:
            side.asked = True
            _hold(browser)
        plain(browser, show)

    @patch.around(Browser, "onSidebarVisibilityChange")
    def visibility(plain: Any, browser: Any, visible: bool) -> None:
        side = side_of(browser.sidebar)
        if side is None:
            plain(browser, visible)
            return
        side.opening = True
        try:
            plain(browser, visible)
        finally:
            side.opening = False
        if visible and upright(browser):  # (Anki takes their left margin away: they are to stay as they are)
            lay = browser.form.verticalLayout_3
            margins = lay.contentsMargins()
            margins.setLeft(margins.right())
            lay.setContentsMargins(margins)
        if side.page is not None:
            side.page.opened(visible)
