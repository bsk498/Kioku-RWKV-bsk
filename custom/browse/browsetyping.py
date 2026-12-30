"""Typing in Browse's editor (no setting): the editor has the room above the keyboard, and stays there.

Two of iOS's own answers to a keyboard can move the editor, and neither can be scrolled back:

- WebKit moves a page whose field the keyboard would cover, by a scroll of its own outside the page's (WKScrollView's
  offset).
- Qt moves its whole window (QIOSInputContext::scrollToCursor) until the text cursor of the widget it has the focus in
  is in sight. After a tap on a card that is the list, which is under the keyboard with the card on top, and Qt takes
  the chosen row for a cursor (any other widget without a text cursor: its whole height).

So, while the editor's page has the keyboard, it is laid out above it: the card's part of the splitter grows or shrinks
to that room (as it was once the keyboard goes, unless the bar between the two was moved meanwhile), and what is left
under the keyboard, as with the phone on its side, is a margin. WebKit's scroll is then put back, and a widget without a
text cursor tells Qt that it has none. What was there goes to the log, a few times.
"""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass
from typing import Any

from aqt.qt import (
    QAbstractItemView,
    QEvent,
    QGuiApplication,
    QObject,
    QPoint,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QWidget,
    sip,
)

from ..config import on
from ..core import guard, later, patch
from . import cardontop
from .observe import observe

logger = logging.getLogger(__name__)

LEAST = 120  # points: a card's part no lower than this
AGAIN_MS = (0, 350, 800)  # WebKit's own scroll comes with the keyboard's slide, or as it ends
LOGGED = 12  # times
CURSOR = Qt.InputMethodQuery.ImCursorRectangle


@dataclass
class _Keyboard:
    top: int | None = None  # where it begins on the screen (None: there is none)
    logged: int = 0


_keyboard = _Keyboard()


# --- the room above it ----------------------------------------------------------------------------------------------


def _open() -> Any:
    b = cardontop.open_window()
    return b if b is not None and b.isVisible() else None


def _view(b: Any) -> Any:
    return b.editor.web.page()._web.webview


def _typing(b: Any) -> bool:
    """The editor's page has the keyboard."""
    from ctypes import c_bool

    from kioku_platform import webview

    content = webview._content_view(_view(b))
    return content is not None and bool(webview.send_message(content, "isFirstResponder", restype=c_bool, argtypes=[]))


def _y(w: Any, y: int) -> int:
    """A height in the widget, on the screen."""
    return int(w.mapToGlobal(QPoint(0, y)).y())


def _margin(b: Any) -> None:
    """No part of the page under the keyboard."""
    area, top = b.form.fieldsArea, _keyboard.top
    over = 0 if top is None or getattr(b, "_kc_room", None) is None else max(0, _y(area, area.height()) - top)
    now = area.contentsMargins()
    if now.bottom() != over:
        area.setContentsMargins(now.left(), now.top(), now.right(), over)


@guard.safe(None)
def fit(top: int | None) -> None:
    """The keyboard reaches up to here (None: there is none)."""
    _keyboard.top = top
    b = _open()
    if b is None:
        return
    if top is None or not _typing(b):
        give_back(b)
        return
    split = b.form.splitter
    if getattr(b, "_kc_room", None) is None:
        b._kc_room = {"sizes": None}  # (the splitter's, once they had to change)
        if not getattr(b, "_kc_room_told", False):
            b._kc_room_told = True
            split.splitterMoved.connect(lambda *_a, b=b: _moved(b))
    if cardontop.on_top(b):
        sizes = split.sizes()
        room = max(LEAST, top - _y(split, 0))
        if sum(sizes) > room and abs(sizes[0] - room) > 1:
            if b._kc_room["sizes"] is None:
                b._kc_room["sizes"] = sizes
            split.setSizes([room, sum(sizes) - room])
    _margin(b)
    for ms in AGAIN_MS:
        QTimer.singleShot(ms, _still)


@guard.safe(None)
def _moved(b: Any) -> None:
    """The bar between the two was moved by hand: it stays where it was put."""
    if getattr(b, "_kc_room", None) is not None:
        b._kc_room["sizes"] = None
        _margin(b)


@guard.safe(None)
def give_back(b: Any) -> None:
    room, b._kc_room = getattr(b, "_kc_room", None), None
    if room is None:
        return
    if room["sizes"] is not None and cardontop.on_top(b):  # (not turned on its side meanwhile)
        b.form.splitter.setSizes(room["sizes"])
    _margin(b)


@guard.safe(None)
def _still() -> None:
    """The page where its view is: WebKit's scroll for the keyboard is put back."""
    b = _open()
    if b is None or _keyboard.top is None or getattr(b, "_kc_room", None) is None:
        return
    before = _put_back(_view(b))
    b.editor.web.eval("window.kcReveal && kcReveal()")
    if _keyboard.logged < LOGGED:
        _keyboard.logged += 1
        area = b.form.fieldsArea
        logger.info(
            "typing in Browse: the keyboard from %s, the editor %s to %s; WebKit had %s",
            _keyboard.top,
            _y(area, 0),
            _y(area, area.height()) - area.contentsMargins().bottom(),
            before,
        )


def _put_back(view: Any) -> str:
    from ..bars import floating

    n = floating._native()
    scroll = n.prop(view, "scrollView")
    at, inset = n.prop(scroll, "contentOffset"), n.prop(scroll, "contentInset")
    x, y, low, rise = float(at.x), float(at.y), float(inset.bottom), n.rise(view)
    if abs(low) > 0.5:
        scroll.setContentInset_(n.Insets(0, 0, 0, 0))
    if abs(x) > 0.5 or abs(y) > 0.5:
        scroll.setContentOffset_(n.Point(0, 0))
    return f"scrolled it {y:.0f}, inset {low:.0f}, its top at {rise:.0f} on the screen"


# --- what iOS and Qt say --------------------------------------------------------------------------------------------


def _top_of(y: float, height: float, screen: float) -> int | None:
    """Where a keyboard at the screen's foot begins (None: gone, or an iPad's floating one)."""
    return int(y) if height > 1 and y < screen - 1 and y + height >= screen - 1 else None


@guard.safe(None)
def _changed(note: Any) -> None:
    from kioku_platform.webview import prop
    from rubicon.objc import ObjCClass, ObjCInstance, at

    info = prop(ObjCInstance(getattr(note, "ptr", note)), "userInfo")
    frame = prop(info.objectForKey_(at("UIKeyboardFrameEndUserInfoKey")), "CGRectValue")
    screen = prop(prop(ObjCClass("UIScreen"), "mainScreen"), "bounds")
    top = _top_of(float(frame.origin.y), float(frame.size.height), float(screen.size.height))
    QTimer.singleShot(0, lambda: fit(top))  # (once the page is the one that has it)


class _NoCursor(QObject):
    """On the widget with Qt's focus: one without a text cursor says so. Qt's own answer is a line as high as the
    widget, or a list's chosen row."""

    at: Any = None

    def follow(self, obj: Any) -> None:
        if self.at is not None and not sip.isdeleted(self.at):
            self.at.removeEventFilter(self)
        self.at = obj if isinstance(obj, QWidget) else None
        if self.at is not None:
            self.at.installEventFilter(self)

    @guard.safe(False)
    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
        if event.type() != QEvent.Type.InputMethodQuery or event.queries() != CURSOR:
            return False
        whole = QRect(obj.width() // 2, 0, 1, obj.height())
        if not isinstance(obj, QAbstractItemView) and obj.inputMethodQuery(CURSOR) != whole:
            return False
        event.setValue(CURSOR, QRectF())
        event.accept()
        return True


def _no_cursor() -> _NoCursor:
    app = QGuiApplication.instance()
    got = _NoCursor(app)
    app.focusObjectChanged.connect(got.follow)
    got.follow(app.focusObject())
    return got


def _in_browser() -> None:
    from aqt.browser.browser import Browser

    @patch.around(Browser, "_closeWindow")
    def close(plain: Any, browser: Any) -> None:
        give_back(browser)  # (its heights are saved as they were)
        plain(browser)


@guard.safe(None)
def _start() -> None:
    if sys.platform == "ios" and on("enabled"):
        _no_cursor()
        observe("UIKeyboardWillChangeFrameNotification", _changed)


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.main_window_did_init.append(_start)
    later.when_imported("aqt.browser.browser", "typing in Browse", _in_browser)
