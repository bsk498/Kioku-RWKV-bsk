"""Anki's message boxes, progress windows (the sync box) and text prompts as iOS 26 alerts (`ios_alerts`; Phone ›
General › Look › iOS 26 Alerts).

Each is made see-through just before it first shows (dress), as a window can be only before iOS knows it, and a filter
paints the panel under Qt's labels and buttons (alertpanel.py; what each kind adds is in messagebox.py, progressbox.py
and prompts.py). The screen dims behind one that blocks the app (dimming.py). Kioku keeps placing them, in the middle
and above the keyboard: its card size and message-box fit are given the alert's width, and its 1-pixel frame isn't
drawn. Windows made by Qt itself, or not by Anki's message functions, keep Kioku's card."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from aqt.qt import QApplication, QColor, QMessageBox, QPainter, QSize, Qt

from ..config import on
from ..core import compat, guard, patch
from ..core.state import is_night
from ..ui import look
from . import dimming
from .alertpanel import ALERT, SHADOW, Alert, panel_width
from .parts import DONE, ROUND_CARD

logger = logging.getLogger(__name__)


def active() -> bool:
    return on("ios_alerts")


def dress(w: Any, kind: type[Alert] = Alert) -> bool:
    """Make w an alert, if it hasn't been shown yet. A window that can't be (an update changed it) stays Anki's."""
    if w.property(ALERT) is not None:
        return bool(w.property(ALERT))
    w.setProperty(ALERT, False)
    if not active() or w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
        return False
    try:
        w._kc_alert = kind(w)
    except Exception:
        logger.exception("not made an alert: %s", type(w).__name__)
        return False
    w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    w.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
    w.setProperty(ALERT, True)
    w._kc_alert.dress()
    return True


def _dressed(cls: Any, module: str, kind: str) -> None:
    """cls's windows are dressed just before they first show: setVisible is what show(), open() and exec() come to.
    Their kind of alert is loaded with the first one."""

    @patch.around(cls, "setVisible")
    def set_visible(plain: Any, self: Any, visible: bool) -> None:
        if visible:
            dress(self, getattr(importlib.import_module(f"{__package__}.{module}"), kind))
        plain(self, visible)


def _place() -> None:
    """Kioku's own places and frame, for alerts."""
    import kioku.windows as windows

    @patch.around(windows, "_card_size")
    def card_size(plain: Any, w: Any, avail: Any) -> Any:
        if not w.property(ALERT):
            return plain(w, avail)
        width, layout = panel_width(avail.width()) + 2 * SHADOW, w.layout()
        height = layout.totalHeightForWidth(width) if layout is not None and layout.hasHeightForWidth() else 0
        if height <= 0:
            w.setMinimumSize(0, 0)
            height = w.sizeHint().height()
        return QSize(width, min(height, avail.height() - 2 * windows.CARD_MARGIN))

    @patch.around(windows.WindowManager, "_fit_message_box")
    def fit_message_box(plain: Any, box: Any, avail: Any) -> None:
        if not box.property(ALERT):
            return plain(box, avail)
        try:
            box._kc_alert.fit(avail)
        except Exception:
            logger.exception("a message box at the alert's width")
            plain(box, avail)

    @patch.around(windows.PopupBorder, "paintEvent")
    @guard.safe()
    def frame(plain: Any, self: Any, evt: Any) -> None:
        card = self.parentWidget()
        if card is not None and (card.property(ALERT) or card.property(ROUND_CARD) is True):
            return  # (it has its own edge)
        if card is None or not card.property(DONE):
            return plain(self, evt)
        p = QPainter(self)  # the kit's rows on Kioku's square card: Qt's grey would be a light square on black
        p.setPen(QColor(look.palette(is_night())["divider"]))
        p.drawRect(self.rect().adjusted(0, 0, -1, -1))
        p.end()


def _restyle() -> None:
    """The theme changed under an open alert, as at sunset during a sync: its sheet has the old one's colours."""
    for w in QApplication.topLevelWidgets():
        if w.property(ALERT) is True and w.isVisible():
            w._kc_alert.restyle()
    dimming.repaint()


def install() -> None:
    import aqt.errors as errors
    import aqt.utils as utils
    from aqt import gui_hooks
    from aqt.progress import ProgressDialog

    import kioku.windows as windows

    from .messagebox import Box

    missing = compat.missing(
        windows, "_card_size", "_center", "_available", "PopupBorder", "OWN_MARGINS", "CARD_MARGIN", "WindowManager"
    )
    missing += compat.missing(windows.WindowManager, "_fit_message_box")
    missing += compat.missing(utils, "MessageBox", "ButtonedDialog", "QMessageBox")
    if missing:
        raise RuntimeError("Kioku's or Anki's windows changed: " + ", ".join(missing))
    _place()
    _dressed(ProgressDialog, "progressbox", "ProgressAlert")
    for box in (utils.MessageBox, utils.ButtonedDialog, Box):
        _dressed(box, "messagebox", "BoxAlert")
    if hasattr(utils, "GetTextDialog"):
        _dressed(utils.GetTextDialog, "prompts", "PromptAlert")
    for module in (utils, errors):  # (Anki's error pop-up makes its box from Qt's class itself)
        if getattr(module, "QMessageBox", None) is QMessageBox:
            module.QMessageBox = Box
    gui_hooks.theme_did_change.append(_restyle)
