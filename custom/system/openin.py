"""Decks and add-ons opened from other apps (`open_in`, on; Phone › Start and Sync).

patch_ipa.add_file_types tells iOS that Kioku opens .apkg, .colpkg and .ankiaddon files, so the share sheet and Files
offer it. Such a file comes in by one of these, and all end in _deliver:

- Qt's FileOpen event (Anki listens for it on a Mac), or a file: link through QDesktopServices.
- With the window scene as that connects, if the file starts Kioku: Qt looks only at files that come later
  (_first_files).
- In Kioku's Inbox, where some apps copy it and neither iOS nor Qt says so: looked at as Kioku comes to the front
  (_inbox).

It is copied first: Qt reads it with the permission iOS gave for it, which Python's own open() hasn't got. It then goes
to Anki's own message for opened files: a deck to its import screen, an add-on to its "install this?" question, as an
add-on is a program from somebody else. Only this kit's own (OWN) are installed right away. A file that comes before
the collection is open, or while Anki is busy, waits.
"""

from __future__ import annotations

import contextlib
import glob
import json
import logging
import os
import shutil
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable
from ctypes import c_bool, c_void_p
from typing import Any

from ..config import on
from ..core import guard, objc, patch, safestart
from ..core.state import watch_front

logger = logging.getLogger(__name__)

TYPES = (".apkg", ".colpkg", ".ankiaddon")
OWN = ("rt_rwkv",)  # packages made in this repository
FRESH = 600  # s: an older file in the Inbox wasn't sent just now
TWICE = 2  # s: the same file by two ways
READY = ("deckBrowser", "overview", "review")
LOOK_MS = 700  # not ready for it: looks again this often
INBOX_MS = 1200  # after iOS and Qt had their say

_waiting: list[str] = []  # copied files
_last = ("", 0.0)  # the last one that came, and when
_timer: Any = None  # looks again
_links: Any = None  # what Qt gives file: links


def folder() -> str:
    path = os.path.join(tempfile.gettempdir(), "kioku-open")
    os.makedirs(path, exist_ok=True)
    return path


def _ours(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in TYPES


def copy_in(url: Any) -> str:
    """The file (a QUrl) in Kioku's own temporary folder; "" if it can't be read."""
    from aqt.qt import QFile

    path = url.toLocalFile() or url.path()
    out = os.path.join(folder(), os.path.basename(path.rstrip("/")) or "import.apkg")
    if os.path.exists(out):
        os.remove(out)
    if not any(file.exists() and file.copy(out) for file in (QFile(url.toString()), QFile(path))):
        try:
            shutil.copyfile(path, out)
        except OSError:
            logger.exception("a file from another app")
            return ""
    if os.path.basename(os.path.dirname(path)).endswith("Inbox"):  # (iOS's copy for Kioku: Kioku's to clear away)
        with contextlib.suppress(OSError):
            os.remove(path)
    return out


@guard.safe(False)
def take(url: Any) -> bool:
    """A file iOS handed over. False: not one of ours."""
    global _last
    path = url.toLocalFile() or url.path()
    if not on("open_in") or not _ours(path):
        return False
    now = time.monotonic()
    if _last[0] == path and now - _last[1] < TWICE:
        return True
    _last = path, now
    copied = copy_in(url)
    logger.info("opened from another app: %s", os.path.splitext(path)[1])
    if copied:
        _waiting.append(copied)
        _deliver()
    else:
        from aqt.utils import showWarning

        showWarning("Kioku couldn't read this file.")
    return True


@guard.safe(None)
def _deliver() -> None:
    """The first of the files that wait, to Anki. The collection isn't there before a profile opens, nor while another
    is being imported in its place."""
    import aqt

    mw = aqt.mw
    if not _waiting or mw is None:
        return
    if mw.col is not None and mw.state in READY and not mw.progress.busy():
        if mw.state == "review":
            mw.moveToState("deckBrowser")
        path = _waiting.pop(0)
        if not _install_own(path):
            mw.onAppMsg(path)
    if _waiting:
        _look_again(LOOK_MS)


def _look_again(ms: int) -> None:
    global _timer
    from aqt.qt import QTimer

    if _timer is None:
        _timer = QTimer()
        _timer.setSingleShot(True)
        _timer.timeout.connect(_deliver)
    _timer.start(ms)


def own_package(path: str) -> str:
    """The package of one of this kit's add-ons, or ""."""
    if os.path.splitext(path)[1].lower() != ".ankiaddon":
        return ""
    try:
        with zipfile.ZipFile(path) as z:
            package = json.loads(z.read("manifest.json")).get("package", "")
    except Exception:  # (Anki says what is wrong with it)
        return ""
    return package if package in OWN else ""


def _install_own(path: str) -> bool:
    package = own_package(path)
    if not package:
        return False
    import aqt
    from aqt.addons import InstallOk
    from aqt.utils import showInfo

    got = aqt.mw.addonManager.install(path, force_enable=True)
    if not isinstance(got, InstallOk):
        logger.warning("%s: not installed (%s)", package, getattr(got, "errmsg", ""))
        return False  # (Anki's own way, with its message)
    logger.info("%s: installed from an opened file", package)
    showInfo(
        f"{got.name} is installed. Close Kioku fully and open it again to use it.",
        parent=aqt.mw,
        title="Add-on Installed",
    )
    return True


# --- a file that starts Kioku ---------------------------------------------------------------------------------------

DELEGATE = b"QIOSWindowSceneDelegate"
CONNECT = b"scene:willConnectToSession:options:"


def _hand_over(options: int) -> None:
    """The files in a connecting scene's options, copied in while iOS lets Kioku read them."""
    global _last
    from rubicon.objc import ObjCInstance
    from rubicon.objc.runtime import objc_id, send_message

    contexts = send_message(objc_id(options), "URLContexts", restype=objc_id, argtypes=[]) if options else None
    if not contexts or not contexts.value:
        return
    for context in ObjCInstance(contexts).allObjects():
        url = send_message(context, "URL", restype=objc_id, argtypes=[])
        path = str(ObjCInstance(send_message(url, "path", restype=objc_id, argtypes=[])))
        if not on("open_in") or not _ours(path):
            continue
        scoped = send_message(url, "startAccessingSecurityScopedResource", restype=c_bool, argtypes=[])
        try:
            from aqt.qt import QUrl

            copied = copy_in(QUrl.fromLocalFile(path))
        finally:
            if scoped:
                send_message(url, "stopAccessingSecurityScopedResource", restype=None, argtypes=[])
        logger.info("Kioku was started by a file: %s%s", os.path.splitext(path)[1], "" if copied else " (not readable)")
        if copied:
            _last = path, time.monotonic()
            _waiting.append(copied)


def _connected(plain: Callable[[], None], _scene: int, _session: int, options: int) -> None:
    plain()
    _hand_over(options)


@guard.safe(None)
def _first_files() -> None:
    """Qt's own method runs first, then ours looks at what the scene came with."""
    if sys.platform == "ios":
        objc.override(DELEGATE, CONNECT, None, (c_void_p, c_void_p, c_void_p), _connected)


# --- the other ways in ----------------------------------------------------------------------------------------------


@guard.safe(None)
def _inbox() -> None:
    """Fresh files other apps copied over that nobody told Kioku about."""
    from aqt.qt import QUrl

    if not on("open_in"):
        return
    places = [
        os.path.join(safestart.documents_dir(), "Inbox"),
        *glob.glob(os.path.join(tempfile.gettempdir(), "*-Inbox")),
    ]
    for path in sorted(path for place in places for path in glob.glob(os.path.join(glob.escape(place), "*"))):
        if _ours(path) and os.path.isfile(path) and time.time() - os.stat(path).st_ctime < FRESH:
            logger.info("found in the Inbox: %s", os.path.splitext(path)[1])
            take(QUrl.fromLocalFile(path))


def _app_state(state: Any) -> None:
    from aqt.qt import Qt, QTimer

    if state == Qt.ApplicationState.ApplicationActive:
        QTimer.singleShot(INBOX_MS, _inbox)


def _patch_app() -> None:
    """Qt's FileOpen event."""
    import aqt
    from aqt.qt import QEvent

    opened = QEvent.Type.FileOpen

    @patch.around(aqt.AnkiApp, "event")
    def event(plain: Any, self: Any, evt: Any) -> bool:
        return bool(evt is not None and evt.type() == opened and take(evt.url())) or plain(self, evt)


def _take_links() -> None:
    """file: links that reach Qt as links (iOS's openURL)."""
    global _links
    from aqt.qt import QDesktopServices, QObject, QUrl, pyqtSlot

    class Links(QObject):
        @pyqtSlot(QUrl)
        def opened(self, url: Any) -> None:
            if take(url):
                return
            QDesktopServices.unsetUrlHandler("file")  # Kioku opens a file of its own: as without this
            try:
                QDesktopServices.openUrl(url)
            finally:
                QDesktopServices.setUrlHandler("file", self, "opened")

    _links = Links()
    QDesktopServices.setUrlHandler("file", _links, "opened")


@guard.safe(None)
def _started() -> None:
    from aqt.qt import QTimer

    if sys.platform == "ios":
        _take_links()
        watch_front(_app_state)
        QTimer.singleShot(INBOX_MS, _inbox)
    for name in os.listdir(folder()):  # files of earlier starts
        path = os.path.join(folder(), name)
        if path not in _waiting:
            with contextlib.suppress(OSError):
                os.remove(path)


def install() -> None:
    from aqt import gui_hooks

    _first_files()
    gui_hooks.main_window_did_init.append(_started)
    gui_hooks.profile_did_open.append(lambda: _look_again(900))
    _patch_app()  # (last: the other ways in do without it)
