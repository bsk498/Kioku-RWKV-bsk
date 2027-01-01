"""Copy to Another Device, a page of General: these settings sent along with the next sync, and those of the other
device taken (settings/handover.py)."""

from __future__ import annotations

from typing import Any

from ...config import on
from ...system.backups import day
from .. import handover

TITLE = "Copy to Another Device"


def row(card: Any, phone: Any) -> None:
    card.nav(TITLE, lambda: _open(phone))


def _send() -> None:
    from aqt.utils import tooltip

    if handover.send():
        tooltip("Settings saved. Sync this device, then the other one.")


def _use(phone: Any) -> None:
    from aqt.utils import askUser, tooltip

    copy = handover.found()
    if copy is None:
        return
    here = handover.device()
    bars = "" if on("copy_bars") else " Its top bar and answer bar stay as they are."
    if askUser(
        f"Replace this {here}'s settings with the ones saved on your {copy.device}, {day(copy.at)}?{bars}",
        parent=phone.scroll.window(),
    ):
        handover.use(copy, phone)
        tooltip(f"Settings from your {copy.device} are in use")


def _open(phone: Any) -> None:
    if phone.nav is None:
        from aqt.qt import QCursor

        from ...ui import menus

        rows: list[Any] = [("Save This Device's Settings", _send)]
        if handover.found() is not None:
            rows.append(("Use Saved Settings…", lambda: _use(phone)))
            bars = on("copy_bars")
            rows.append(("Include Top Bar and Answer Bar", lambda: phone.changed("copy_bars", not bars), bars))
        menus.show(phone.scroll, rows, QCursor.pos())
        return

    def build(page: Any) -> None:
        here = handover.device()
        card = page.section()
        saved = card.info("Last Saved", "–")
        card.action(f"Save This {here}'s Settings", lambda: (_send(), fill()))
        take = card.action("Use Saved Settings…", lambda: _use(phone))
        phone.switch(card, "copy_bars", "Include Top Bar and Answer Bar")
        page.note(
            "Save on the device that is set up the way you like, and sync it. Then sync the other device, open this "
            "page there and use the saved settings."
        )
        page.note(
            f"This {here} keeps its own top bar and answer bar, unless Include Top Bar and Answer Bar is on when it "
            "takes the saved settings."
        )
        page.note(
            "Light and dark, the space under the bar, the Remaining Time box's place, RWKV's settings and Anki's own "
            "stay as they are on each device. Text Size changes the next time Kioku starts."
        )

        def fill() -> None:
            from .. import webprefs

            copy = handover.found()
            saved.setText(f"{copy.device}, {day(copy.at)}" if copy is not None else "None Yet")
            take.setEnabled(copy is not None)
            webprefs.again()

        fill()

    phone.open_fresh("devices", TITLE, build)
