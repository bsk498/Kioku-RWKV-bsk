"""A name is typed in the iPhone's own alert (`native_prompts`).

Anki asks for a deck's name, a new deck, a due date and the like in one window, GetTextDialog: a Qt line edit in a Qt
window. Qt types into it through a text responder of its own beside the web views, without most of what an iPhone's
field has. Here the same question is a UIAlertController with a UITextField: the real keyboard with its corrections and
dictation, the cursor under the finger, Paste, a clear button.

How: the window's exec() is answered, so whatever asks through Anki (add-ons too) gets it: the text goes into the
window's own line edit, and exec() returns as if OK had been tapped. A window with a field of another kind (tags with
their list) stays Qt's, and so does every prompt when the alert can't be shown: the Qt window then opens as it always
did.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aqt.qt import QDialog, QEventLoop, QLineEdit, QTextDocument, QTimer

from ..config import on
from ..core import patch
from ..core.start import after_backend
from ..core.state import anki_text, is_night

logger = logging.getLogger(__name__)

WATCH_MS = 400
SHOWN_BY = 5  # looks, before the alert counts as one iOS didn't show
TRIES = 2  # failures, before the Qt window is used at once


@dataclass
class _State:
    native: Any = None  # the alert's maker (a Native; the tests have their own)
    failed: int = 0
    up: bool = False
    shown: Any = None  # the last alert and its blocks, alive until the next


state = _State()


class Native:
    """The iPhone's alert with a text field."""

    def __init__(self) -> None:
        from kioku_platform import files, webview
        from rubicon.objc import Block, ObjCClass, at
        from rubicon.objc.runtime import objc_id

        self.top, self.prop = files._top_view_controller, webview.prop
        self.Block, self.Class, self.at, self.id = Block, ObjCClass, at, objc_id

    def show(
        self,
        title: str,
        message: str,
        text: str,
        secret: bool,
        night: bool,
        words: tuple[str, str],
        done: Callable[[str | None], Any],
    ) -> Any:
        """The alert, up, with words on its buttons. done(text, or None for Cancel) once it is answered."""
        at = self.at
        alert = self.Class("UIAlertController").alertControllerWithTitle_message_preferredStyle_(
            at(title), at(message) if message else None, 1
        )
        alert.setOverrideUserInterfaceStyle_(2 if night else 1)
        alert.addTextFieldWithConfigurationHandler_(None)
        field = self.prop(self.prop(alert, "textFields"), "firstObject")
        field.setText_(at(text))
        field.setClearButtonMode_(1)  # (while editing)
        field.setReturnKeyType_(9)  # (Done)
        field.setSecureTextEntry_(secret)

        def answered(ok: bool) -> Any:
            def tapped(_action: Any) -> None:
                try:
                    done(str(self.prop(field, "text") or "") if ok else None)
                except Exception:
                    logger.exception("the iPhone's text prompt: its answer")
                    done(None)

            return self.Block(tapped, None, self.id)

        blocks = [answered(True), answered(False)]
        make = self.Class("UIAlertAction").actionWithTitle_style_handler_
        ok, cancel = make(at(words[0]), 0, blocks[0]), make(at(words[1]), 1, blocks[1])
        alert.addAction_(cancel)
        alert.addAction_(ok)
        alert.setPreferredAction_(ok)
        self.top().presentViewController_animated_completion_(alert, True, None)
        return (alert, field, blocks)

    def up(self, shown: Any) -> bool:
        return self.prop(shown[0], "presentingViewController") is not None

    def away(self, shown: Any) -> None:
        shown[0].dismissViewControllerAnimated_completion_(False, None)


def up() -> bool:
    """The iPhone's alert is on screen. Qt doesn't know: its windows behind it look free to use."""
    return state.up


def _possible() -> bool:
    return sys.platform == "ios" or state.native is not None


def texts(window: str, question: str) -> tuple[str, str]:
    """An alert's title and message from the window's title and question: without the desktop's colon, and never the
    same thing twice."""
    asked = question.strip()
    if "<" in asked:
        doc = QTextDocument()
        doc.setHtml(asked)
        asked = doc.toPlainText().strip()
    if "\n" not in asked:
        asked = asked.rstrip(":").rstrip()
    title = window.strip().rstrip(":")
    if title in ("", "Anki", asked):
        return (asked, "") if len(asked) <= 60 and "\n" not in asked else ("", asked)
    return title, asked


class _Question:
    """One alert, from its showing to its answer, while exec()'s caller waits in an event loop."""

    def __init__(self, title: str, message: str, text: str, secret: bool) -> None:
        self.answer: tuple[str, bool] | None = None
        self.seen = False
        self.looks = 0
        self.loop = QEventLoop()
        words = ("OK", anki_text("actions_cancel", "Cancel"))
        self.shown = state.shown = state.native.show(title, message, text, secret, is_night(), words, self.done)

    def done(self, text: str | None) -> None:
        if self.answer is None:
            self.answer = (text or "", text is not None)
        # (out of the alert's own call first: Anki may open its next window at once)
        QTimer.singleShot(0, self.loop.quit)

    def look(self) -> None:
        """Is it up? Taken away by something else, it counts as Cancel; never shown, Anki's own window has to do."""
        if self.answer is not None:
            return
        self.looks += 1
        try:
            up = state.native.up(self.shown)
        except Exception:
            logger.exception("the iPhone's text prompt: is it up")
            up = self.seen
        if up:
            self.seen = True
        elif self.seen:
            self.done(None)
        elif self.looks >= SHOWN_BY:
            self.loop.quit()

    def wait(self) -> tuple[str, bool] | None:
        timer = QTimer()
        timer.timeout.connect(self.look)
        timer.start(WATCH_MS)
        state.up = True
        try:
            self.loop.exec()
        finally:
            state.up = False
            timer.stop()
        if self.answer is None:
            state.native.away(self.shown)
        return self.answer


def ask(title: str, message: str, text: str, secret: bool = False) -> tuple[str, bool] | None:
    """(the text, OK?), or None when iOS didn't show the alert."""
    if state.native is None:
        state.native = Native()
    return _Question(title, message, text, secret).wait()


def _plain_field(window: Any) -> Any:
    """The window's line edit, when it is an ordinary one."""
    edit = getattr(window, "l", None)
    if type(edit) is not QLineEdit or edit.validator() is not None or edit.completer() is not None or edit.inputMask():
        return None
    return edit


def _answered(window: Any) -> int | None:
    """What exec() returns for the alert's answer; None for Anki's own window."""
    if not on("native_prompts") or state.failed >= TRIES or not _possible():
        return None
    edit = _plain_field(window)
    if edit is None:
        return None
    title, message = texts(window.windowTitle() or "", str(getattr(window, "question", "") or ""))
    got = ask(title, message, edit.text(), edit.echoMode() != QLineEdit.EchoMode.Normal)
    if got is None:
        raise RuntimeError("iOS didn't show the alert")
    text, ok = got
    logger.info("a name typed in the iPhone's own alert: %s", "OK" if ok else "cancelled")
    if ok:
        edit.setText(text)
    return int((QDialog.DialogCode.Accepted if ok else QDialog.DialogCode.Rejected).value)


def _patch() -> None:
    from aqt.utils import GetTextDialog

    @patch.around(GetTextDialog, "exec")
    def exec_(plain: Any, window: Any) -> int:
        try:
            result = _answered(window)
        except Exception:
            state.failed += 1
            logger.exception("the iPhone's text prompt: Anki's own instead")
            result = None
        return plain(window) if result is None else result


def install() -> None:
    after_backend("text prompts", _patch)
