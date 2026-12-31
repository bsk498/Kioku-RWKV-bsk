"""The Backups group of Start and Sync, the list its last row opens, and a backup's own page. What the rows do is in
system/backups.py.

Nothing is read as Settings opens or is searched: the group is filled while its page is on the screen, and looked at
again each second, as a backup is written on another thread and by itself.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import Any

from aqt.qt import QCursor, QEvent, QObject, QTimer

from ...core import guard
from ...system import backups
from ...system.backups import Backup, day, size
from ..rows import RED

LOOK_MS = 1000


class _Look(QObject):
    """Fills the group as its page comes on the screen, and each second until it goes."""

    def __init__(self, scroll: Any, fill: Callable[[], None]) -> None:
        super().__init__(scroll)
        self.fill = fill
        self.timer = QTimer(self)
        self.timer.setInterval(LOOK_MS)
        self.timer.timeout.connect(self.look)
        scroll.installEventFilter(self)

    @guard.safe(None)
    def look(self) -> None:
        self.fill()

    def shown(self, on: bool) -> None:
        """(settings/webhost too, whose web page stands for the widgets)"""
        if on == self.timer.isActive():
            return
        if on:
            self.look()
            self.timer.start()
        else:
            self.timer.stop()

    @guard.safe(False)
    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        if event.type() in (QEvent.Type.Show, QEvent.Type.Hide):
            self.shown(event.type() == QEvent.Type.Show)
        return False


def group(page: Any, phone: Any) -> None:
    card = page.section("Backups")
    last = card.info("Last Backup", "–")
    card.action("Back Up Now", backups.make)
    phone.stepper(card, "backup_hours", "Back Up Every", 1, 24, " h")
    every = card.nav("Restore or Share", lambda: _choose(phone), detail="–")
    trouble = page.note("")
    trouble.setStyleSheet(f"color: {RED};")
    trouble.setVisible(False)
    page.note(
        "Backups are kept in Kioku's own folder and are deleted with the app. "
        "Now and then, share one to another folder in Files or to a computer."
    )
    was: list[Any] = [None]

    def fill() -> None:
        from .. import webprefs

        newest, count = backups.found()
        now = (
            f"{day(newest.made)}, {size(newest.size)}" if newest is not None else "None Yet",
            backups.warning(newest),
            str(count) if count else "",
        )
        if now == was[0]:
            return
        was[0] = now
        last.setText(now[0])
        last.setStyleSheet(f"color: {RED};" if now[1] else "")
        trouble.setText(now[1])
        trouble.setVisible(bool(now[1]))
        every.kc_detail(now[2])
        every.setEnabled(count > 0)
        webprefs.again()

    look = _Look(page.scroll, fill)
    if phone.nav is not None:  # (else Live Usage's, on the same page: no web page asks for either)
        page.scroll.kc_live = look


def _choose(phone: Any) -> None:
    """The backups, newest first; one of them, and what to do with it."""
    if phone.nav is None:
        from ...ui import menus

        rows = [(f"{day(b.made)}, {size(b.size)}", _doings(b)) for b in backups.backups()]
        menus.show(phone.scroll, rows, QCursor.pos())
        return

    def build(page: Any) -> None:
        card = page.section()
        for backup in backups.backups():
            card.nav(day(backup.made), partial(_open, phone, backup), detail=size(backup.size))

    phone.open_fresh("backups", "Backups", build)


def _doings(backup: Backup) -> list[Any]:
    return [("Share", partial(backups.share, backup)), ("Restore…", partial(backups.restore_soon, backup))]


def _open(phone: Any, backup: Backup) -> None:
    def build(page: Any) -> None:
        card = page.section()
        card.info("Size", size(backup.size))
        share, restore = _doings(backup)
        card.action(*share)
        card = page.section()
        card.action(*restore, danger=True)
        page.note(
            "Replaces your collection with this backup. Any changes you have made on this device since then will be "
            "lost. Pictures and audio stay as they are. The next sync asks which side to keep."
        )

    phone.open_fresh("backup", day(backup.made), build)
