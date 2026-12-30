"""Kioku's title bar, in every window but the main one, as iOS 26 has it (`navbar`).

Kioku draws "‹ Back" in bold text at the left, the window's title in the middle, sometimes a text button at the right
and a grey rule under a bar of 44 px. Here Back is a chevron alone in the accent, other buttons are glass capsules,
there is no rule, the title is 17 px semibold and the bar 52 px high (54 points on an iPhone, with Kioku's interface
size on top). A title too long for the space between the buttons ends in "…".

What Back does, where the bar stands (under the status bar, clear of the notch) and what the right button does stay
Kioku's. How: Kioku's class TitleBar has its functions wrapped, and each open bar is styled again when the setting or
the theme changes. The colours and sizes are in web/ui/titlebars.css.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from aqt.qt import (
    QApplication,
    QEvent,
    QFontMetrics,
    QHBoxLayout,
    QLabel,
    QObject,
    QPushButton,
    Qt,
    QWidget,
)

from ..config import on
from ..core import compat, guard, patch
from .barbuttons import CAPSULE, GLASS, capsule, glass_back, text_back, text_button
from .sheets import TITLE_BAR, polish  # noqa: F401  (TITLE_BAR: moved)

logger = logging.getLogger(__name__)

BAR = 52
KIOKU_BAR = 44
EDGE = 12  # with the chevron's own room, buttons are 16 points from the screen's edges, as iOS has them
LEAST_SIDE = 42  # the right side is about as wide as Back, so that the title is in the middle


def _active() -> bool:
    return on("navbar")


# --- one bar ------------------------------------------------------------------------------------


def _back_button(bar: QWidget) -> QPushButton | None:
    return bar.findChild(QPushButton, options=Qt.FindChildOption.FindDirectChildrenOnly)


def style(bar: Any) -> None:
    """One of Kioku's title bars in the iOS 26 look."""
    from ..input import backtap

    back = _back_button(bar)
    if back is None:
        return
    if not getattr(bar, "_kc_back_text", None):
        bar._kc_back_text = back.text()
    glass_back(back)
    backtap.attach(bar, back)
    _style_title(bar, True)
    right = getattr(bar, "_right", None)
    if right is not None:
        for button in right.findChildren(QPushButton):
            if not button.property(GLASS):  # (a round glass button keeps its shape: Browse's ⋯)
                capsule(button)
        fit_right(right)


def unstyle(bar: Any) -> None:
    """Back to Kioku's own look (the setting turned off)."""
    back = _back_button(bar)
    if back is None:
        return
    text_back(back, getattr(bar, "_kc_back_text", "") or "‹ Back")
    _style_title(bar, False)
    right = getattr(bar, "_right", None)
    if right is not None:
        for button in right.findChildren(QPushButton):
            if button.property(CAPSULE):
                text_button(button)
        fit_right(right, back.sizeHint().width())


def _style_title(bar: QWidget, ours: bool) -> None:
    title = bar.findChild(QLabel, options=Qt.FindChildOption.FindDirectChildrenOnly)
    if title is not None:
        title.setProperty("kcBarTitle", ours)
        polish(title)


def to_left(bar: Any, button: QPushButton) -> None:
    """This button of the bar beside Back: Browse's Sidebar, as the sidebar comes out on that side. The title stays in
    the middle (fit_right)."""
    if getattr(bar, "_kc_left", None) is None:
        bar._kc_left = QWidget(bar)
        row = QHBoxLayout(bar._kc_left)
        row.setContentsMargins(0, 0, 0, 0)
        bar.layout().insertWidget(1, bar._kc_left)
        bar._right.layout().insertStretch(0)  # (what is there stays at the screen's edge)
        bar._kc_left.show()
    bar._kc_left.layout().addWidget(button)
    fit_right(bar._right)


def fit_right(right: QWidget, least: int = LEAST_SIDE) -> None:
    """The bar's right side as wide as its buttons (Kioku sizes it for one), and at least as wide as the left one with a
    button beside Back."""
    bar = right.parentWidget()
    left = getattr(bar, "_kc_left", None)
    beside = 0 if left is None else _back_button(bar).sizeHint().width() + bar.layout().spacing() + _buttons_width(left)
    right.setFixedWidth(max(least, _buttons_width(right), beside))


def _buttons_width(side: QWidget) -> int:
    """The buttons of this side of the bar beside each other."""
    # (a button just added isn't shown yet: only one hidden on purpose doesn't count)
    buttons = [
        b
        for b in side.findChildren(QPushButton)
        if not (b.isHidden() and b.testAttribute(Qt.WidgetAttribute.WA_WState_ExplicitShowHide))
    ]
    for b in buttons:
        b.ensurePolished()  # (its size with the style sheet's font and padding)
    layout = side.layout()
    spacing = max(0, layout.spacing()) if layout is not None else 0
    return sum(b.sizeHint().width() for b in buttons) + spacing * max(0, len(buttons) - 1)


# --- the title ----------------------------------------------------------------------------------


class _Elide(QObject):
    """The title cut again when its label's width changes."""

    @guard.safe(False)
    def eventFilter(self, label: Any, evt: Any) -> bool:  # noqa: N802
        if evt.type() == QEvent.Type.Resize:
            _fit_title(label)
        return False


def _elide(bar: Any) -> None:
    """The window's title in the bar, as much of it as fits: Kioku's label cuts a long one off at both ends."""
    label = getattr(bar, "_title", None)
    if not isinstance(label, QLabel):
        return
    window = getattr(bar, "_window", None)
    full = window.windowTitle() if window is not None else label.text()
    label.setProperty("kcFullTitle", full)
    label.setToolTip(full)
    if getattr(label, "_kc_elide", None) is None:
        label._kc_elide = _Elide(label)
        label.installEventFilter(label._kc_elide)
    _fit_title(label)


def _fit_title(label: QLabel) -> None:
    full = label.property("kcFullTitle")
    if full is None or not _active():
        return
    width = label.width()
    text = _short_title(str(full), QFontMetrics(label.font()), width) if width > 20 else str(full)
    if label.text() != text:
        label.setText(text)


def _short_title(full: str, metrics: QFontMetrics, width: int) -> str:
    """full, or as much of it as says the most in width: "Browse (1 of 30 cards selected)" is "Browse (1 of 30)", then
    "Browse", before it is cut with "…". The window's title stays Anki's, and the label's tooltip has it whole."""

    def fits(text: str) -> bool:
        return metrics.horizontalAdvance(text) <= width

    if fits(full):
        return full
    m = re.fullmatch(r"(.+?) \((.+)\)", full)
    if m:
        name, words = m[1], m[2].split()
        while words and not any(ch.isdigit() for ch in words[-1]):
            words.pop()
        if words and fits(short := f"{name} ({' '.join(words)})"):
            return short
        if fits(name):
            return name
    return metrics.elidedText(full, Qt.TextElideMode.ElideRight, width)


# --- every open bar -----------------------------------------------------------------------------


@guard.safe()
def restyle_all() -> None:
    """After a theme change, or the setting changed."""
    import kioku.windows as windows

    look = style if _active() else unstyle
    for window in QApplication.topLevelWidgets():
        bar = window.findChild(windows.TitleBar, windows.BAR_PROPERTY, Qt.FindChildOption.FindDirectChildrenOnly)
        if bar is None:
            continue
        try:
            look(bar)
            bar.update_title()  # (whole when off, cut to fit when on)
            bar.update()
        except Exception:
            logger.exception("title bar")


@guard.safe()
def _height_follows_setting() -> None:
    """Kioku reads the bar's height each time it lays a window out."""
    import kioku.windows as windows

    windows.BAR_HEIGHT = BAR if _active() else KIOKU_BAR


@guard.safe()
def apply_setting() -> None:
    """The setting changed: the height, the look and every open window's layout."""
    import kioku.windows as windows

    _height_follows_setting()
    restyle_all()
    manager = getattr(windows, "_manager", None)
    if manager is not None:
        manager._relayout_windows()


def _ours(bar: Any, work: Any, *args: Any) -> None:
    """work, when the setting is on: Kioku's own look stays if it fails."""
    if _active():
        try:
            work(bar, *args)
        except Exception:
            logger.exception("title bar: %s", work.__name__)


def install() -> None:
    from aqt import gui_hooks

    import kioku.windows as windows

    missing = compat.missing(windows, "TitleBar", "BAR_HEIGHT", "BAR_PROPERTY") or compat.missing(
        windows.TitleBar, "add_action", "place", "paintEvent", "update_title"
    )
    if missing:  # (said before anything is changed: half of this look would be worse than none)
        raise RuntimeError("Kioku's title bar changed: " + ", ".join(missing))
    bar_class = windows.TitleBar

    @patch.around(bar_class, "__init__")
    def init(plain: Any, bar: Any, *args: Any, **kwargs: Any) -> None:
        plain(bar, *args, **kwargs)
        _ours(bar, style)

    @patch.around(bar_class, "add_action")
    def add_action(plain: Any, bar: Any, *args: Any, **kwargs: Any) -> Any:
        button = plain(bar, *args, **kwargs)
        _ours(bar, _added, button)
        return button

    @patch.around(bar_class, "place")
    def place(plain: Any, bar: Any, safe: Any) -> None:
        plain(bar, safe)
        if _active():
            bar.layout().setContentsMargins(EDGE + safe.left(), 0, EDGE + safe.right(), 0)

    @patch.around(bar_class, "update_title")
    def update_title(plain: Any, bar: Any) -> None:
        plain(bar)
        _ours(bar, _elide)

    @patch.around(bar_class, "paintEvent")
    @guard.safe()
    def paint(plain: Any, bar: Any, evt: Any) -> None:
        if _active():
            QWidget.paintEvent(bar, evt)  # the background only: no rule under the bar
        else:
            plain(bar, evt)

    # settings aren't readable before a profile is open: the default (on) until the main window exists, then the setting
    windows.BAR_HEIGHT = BAR
    gui_hooks.main_window_did_init.append(_height_follows_setting)
    gui_hooks.theme_did_change.append(restyle_all)


def _added(bar: Any, button: QPushButton) -> None:
    capsule(button)
    if getattr(bar, "_right", None) is not None:
        fit_right(bar._right)
