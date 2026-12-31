"""Card text size, as AnkiMobile's Aa: the card (text and pictures) drawn larger or smaller in reviews, the same for
every deck (`card_zoom`, percent).

The review's ⋯ menus start with Larger Text, Smaller Text and the size (a tap resets it; `zoom_menu` takes the rows
out). They are ordinary menu rows, the kind every tap reaches, and the menu stays open and still while they are tapped,
so the size can be stepped tap after tap. Phone › Cards sets it with a stepper, a controller's D-pad with `step`
(input/padzoom.py): held down that is ten steps a second, so the size is written down once it rests.

The size is #qa's zoom, from a CSS variable: in the page from its first paint, and #qa stays from card to card. A new
size keeps the line in the middle of the screen where it is (web/review/cardtext.js).
"""

from __future__ import annotations

from typing import Any

from .. import config
from ..config import on, value
from ..core import assets, pages
from ..core.state import watch_front
from . import cardpage

STEP = 10
LOW, HIGH = 50, 250
NAME = "Text Size"
REST_MS = 600  # after a controller's last step, the size is written down
SAID_MS = 1500  # its message stays so long after that step

_rest: Any = None  # the timer; it runs while a size isn't written down


def size() -> int:
    try:
        return max(LOW, min(HIGH, int(value("card_zoom"))))
    except (TypeError, ValueError):
        return 100


def _page_content(content: Any, _context: Any) -> None:
    if on("enabled"):
        content.head += (
            f"<style id=kc-zoom>:root {{ --kc-zoom: {size() / 100}; }} #qa {{ zoom: var(--kc-zoom, 1); }}</style>"
        )


def apply() -> None:
    """The size now, in the page on the screen."""
    cardpage.tell(assets.load("review/cardtext.js", ZOOM=size() / 100 if on("enabled") else 1))


def set_size(percent: int) -> None:
    from ..settings import undo

    undo.change({"card_zoom": max(LOW, min(HIGH, int(percent)))}, NAME)


def bigger() -> None:
    set_size(size() + STEP)


def smaller() -> None:
    set_size(size() - STEP)


def reset() -> None:
    set_size(100)


# --- a step from the controller -------------------------------------------------------------------------------------


def step(by: int) -> None:
    """This much larger or smaller, and a word on the screen that says the size. The steps of a held button are one
    change for Undo, as taps in quick succession are."""
    from ..settings import undo
    from ..ui import toast

    was = size()
    now = max(LOW, min(HIGH, was + by))
    if now != was:
        undo.remember({"card_zoom"}, NAME)
        config.put({"card_zoom": now})
        apply()
        _timer().start(REST_MS)
    end = "  ·  Largest" if now == HIGH else "  ·  Smallest" if now == LOW else ""
    toast.say(f"{NAME} {now}%{end}", SAID_MS)


def _timer() -> Any:
    global _rest
    if _rest is None:
        from aqt.qt import QTimer

        _rest = QTimer()
        _rest.setSingleShot(True)
        _rest.timeout.connect(write)
    return _rest


def write() -> None:
    """The size a step left is written down."""
    config.save({})


def _app_state(_state: Any) -> None:
    """Kioku may be ended behind another app: what isn't written down yet is now."""
    if _rest is not None and _rest.isActive():
        _rest.stop()
        write()


# --- the ⋯ menus' rows ----------------------------------------------------------------------------------------------


def size_label(percent: int) -> str:
    """In the round menus the row's symbol says what a tap does, an arrow round; menus without symbols say it in
    words."""
    from ..ui import menupanel

    return f"Text Size {percent}%" + ("  ·  Reset" if percent != 100 and not menupanel.active() else "")


def keep_open(menu: Any, steps: dict[Any, Any], relabel: Any, size_row: Any) -> None:
    """A tap on one of `steps`' rows runs it and leaves the menu open, still and in place: the tap's release never
    reaches QMenu, which would close the menu, and the menu is sized for the size row's longest text, so a new size
    doesn't change its width."""
    from PyQt6 import sip

    from ..ui import menutouch

    def take(action: Any) -> bool:
        step = steps.get(action)
        if step is None:
            return False
        step()
        relabel()
        return True

    def fit() -> None:
        """At aboutToShow, before Qt sizes the menu."""
        if sip.isdeleted(size_row):  # (☰ › Edit › More is one menu, filled again at each opening)
            menu.aboutToShow.disconnect(fit)
            return
        real = size_row.text()
        menu.setMinimumWidth(0)
        size_row.setText(size_label(HIGH))
        width = menu.sizeHint().width()
        size_row.setText(real)
        menu.setMinimumWidth(width)

    menutouch.stay_open(menu, take)
    menu.aboutToShow.connect(fit)


def _menu(_reviewer: Any, menu: Any) -> None:
    """The three rows, above what is in the menu."""
    if not on("enabled") or not value("zoom_menu"):
        return
    from aqt.qt import QAction

    from ..ui import menupanel

    # the round menus end every row in its symbol; plain ones have A+ and A− in front of the text
    symbols = menupanel.active()
    larger = QAction("Larger Text" if symbols else "A+  Larger Text", menu)
    less = QAction("Smaller Text" if symbols else "A−  Smaller Text", menu)
    current = QAction(menu)
    if symbols:
        larger.setProperty("kcSymbol", "text.larger")
        less.setProperty("kcSymbol", "text.smaller")

    def label() -> None:
        now = size()
        larger.setEnabled(now < HIGH)
        less.setEnabled(now > LOW)
        current.setText(size_label(now))
        current.setEnabled(now != 100)
        if symbols:
            current.setProperty("kcSymbol", "textformat" if now == 100 else "reset")

    label()
    steps = {larger: bigger, less: smaller, current: reset}
    first = next(iter(menu.actions()), None)
    for row, step in steps.items():
        row.triggered.connect(lambda _=False, step=step: step())  # a keyboard's Enter (the menu closes then)
        menu.insertAction(first, row)
    if first is not None:
        menu.insertSeparator(first)
    keep_open(menu, steps, label, current)


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "Reviewer")
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
    gui_hooks.reviewer_will_show_context_menu.append(_menu)
