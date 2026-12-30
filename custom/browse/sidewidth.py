"""Browse's sidebar opens as wide as it was pulled (no setting).

While Browse is open Qt keeps the width by itself; it goes at Kioku's sidebar button, which on a phone held upright
gives the sidebar four fifths of the screen each time it shows it. Anki's own saved layout has a width too, but only of
the whole window, and that button comes after it.

The width is taken when a finger lets go of the sidebar's edge, never when it is hidden, turned or closed (Qt moves it
then). One is kept for upright and one for on its side, in the profile beside the window's own layout: nothing that
syncs. With none kept, all is as Kioku has it.
"""

from __future__ import annotations

from typing import Any

from aqt.qt import QEvent, QMainWindow, QObject, Qt, QTimer

from ..config import on
from ..core import guard, later, patch
from .shape import PHONE, upright

KEPT = "kcBrowseSidebar"  # in the profile: {"up": points, "side": points}
SHARE = 0.8  # of the width, upright: Kioku's own
ACROSS = Qt.Orientation.Horizontal


def _kept() -> dict[str, int]:
    import aqt

    got = (aqt.mw.pm.profile or {}).get(KEPT)
    return got if isinstance(got, dict) else {}


def _way(browser: Any) -> str:
    return "up" if upright(browser) else "side"


def _wide(browser: Any) -> int:
    """As wide as it was left, 0 if it never was. (An iPad has one width for a whole screen and a narrow window: no more
    than Kioku's share of that.)"""
    way = _way(browser)
    got = _kept().get(way)
    if not isinstance(got, int) or got <= 0:
        return 0
    return min(got, int(browser.width() * SHARE)) if way == "side" and browser.width() < PHONE else got


def share(browser: Any) -> float:
    """How much of the window the sidebar will take when it opens. (On its side with none kept, Qt decides then: rather
    too much, as what is drawn too wide is cut off, and what is too narrow leaves a gap.)"""
    wide = _wide(browser)
    return min(1.0, wide / browser.width()) if wide else SHARE


class _Edge(QObject):
    """The sidebar's edge in one Browse window."""

    def __init__(self, browser: Any) -> None:
        super().__init__(browser)
        self.browser = browser
        self.was: int | None = None  # its width when a finger came down on its edge
        self.way = ""
        self.turned = False  # it was turned upright since it opened, and Qt has the other width
        self.soon = QTimer(self)
        self.soon.setSingleShot(True)
        self.soon.setInterval(0)
        self.soon.timeout.connect(self.fit)
        browser.installEventFilter(self)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.MouseButtonPress:
            b, dock = self.browser, self.browser.sidebarDockWidget
            left = evt.button() == Qt.MouseButton.LeftButton
            mine = left and not dock.isHidden() and b.isSeparator(evt.position().toPoint())
            self.was = dock.width() if mine else None
        elif kind == QEvent.Type.MouseButtonRelease and self.was is not None:
            was, self.was = self.was, None
            self._keep(was)
        elif kind in (QEvent.Type.Resize, QEvent.Type.ContentsRectChange):
            self.soon.start()  # (the window is laid out first)
        return False

    def _keep(self, was: int) -> None:
        import aqt

        wide = self.browser.sidebarDockWidget.width()
        if wide != was and aqt.mw.pm.profile is not None:
            aqt.mw.pm.profile[KEPT] = {**_kept(), _way(self.browser): wide}

    @guard.safe(None)
    def fit(self) -> None:
        b, dock = self.browser, self.browser.sidebarDockWidget
        way = _way(b)
        if way != self.way:
            self.turned, self.way = bool(self.way) and way == "up", way
        if b.width() < PHONE:  # (Kioku lets the cards make way for the sidebar only when Browse opens this narrow)
            b.form.centralwidget.setMinimumWidth(1)
        wide = _wide(b) or (int(b.width() * SHARE) if self.turned else 0)
        if wide and not dock.isHidden() and self.was is None and dock.width() != wide:
            QMainWindow.resizeDocks(b, [dock], [wide], ACROSS)


def _in_browser() -> None:
    from aqt.browser.browser import Browser

    @patch.around(Browser, "setupSidebar")
    def setup(plain: Any, browser: Any) -> None:
        plain(browser)
        if on("enabled"):
            browser._kc_edge = _Edge(browser)

    @patch.around(Browser, "showSidebar")
    def show_sidebar(plain: Any, browser: Any, show: bool = True) -> None:
        plain(browser, show)
        edge = getattr(browser, "_kc_edge", None)
        if show and edge is not None:
            edge.fit()

    @patch.around(Browser, "resizeDocks")
    def resize_docks(plain: Any, browser: Any, docks: Any, sizes: Any, way: Any) -> None:
        """Kioku's sidebar button, right after it shows it."""
        edge = getattr(browser, "_kc_edge", None)
        if edge is not None and way == ACROSS and list(docks) == [browser.sidebarDockWidget]:
            sizes = [_wide(browser) or sizes[0]]
        plain(browser, docks, sizes, way)


def install() -> None:
    later.when_imported("aqt.browser.browser", "Browse's sidebar as wide as it was", _in_browser)
