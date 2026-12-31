"""Anki's small windows as rounded cards over the dimmed screen: the AnkiWeb and AnkiHub sign-ins, Reposition, Reset.

A window is see-through, so rounded, only if made so before it first shows, and Anki makes and shows these itself. So
the modules that make them get a subclass of QDialog that is dressed just before it shows. Only a dialog Kioku will
show as a card (its own test) is; one that fills the screen after all is painted plain. Every other card of the kit's
rows keeps Kioku's square corners; both kinds stay in the middle as they grow (watch)."""

from __future__ import annotations

import importlib
import logging
from typing import Any

from aqt.qt import QColor, QDialog, QEvent, QObject, QPainter, QPen, QRectF, Qt

from ..core import guard
from ..core.state import is_night
from ..ui import look
from . import alertpanel, alerts, dimming, parts
from .ownnames import callable_names
from .parts import DONE, ROUND_CARD

logger = logging.getLogger(__name__)

# where Anki makes these windows from Qt's QDialog
MODULES = ("aqt.sync", "aqt.operations.scheduling", "aqt.ankihub")


class Dialog(QDialog):
    """Qt's QDialog for MODULES."""

    _kc_anki_dialog = True  # (Anki's window: ankiwindows.is_anki)

    def setVisible(self, visible: bool) -> None:  # noqa: N802 (show(), open() and exec() all come to it)
        if visible:
            dress(self)
        super().setVisible(visible)


def dress(w: Any) -> None:
    """w as a rounded card, if Kioku will show it as one and it isn't on the screen yet."""
    if w.property(ROUND_CARD) is not None:
        return
    w.setProperty(ROUND_CARD, False)
    if not parts.active() or w.testAttribute(Qt.WidgetAttribute.WA_WState_Created):
        return
    try:
        import kioku.windows as windows

        if w.property(windows.OWN_MARGINS) is not None or any(w.property(name) for name in windows.OPTIONS):
            return
        w.ensurePolished()
        if not windows._is_small_dialog(w, windows._available()):
            return
    except Exception:
        logger.exception("whether Kioku shows this as a card")
        return
    w.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    w.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint, True)
    w.setStyleSheet(w.styleSheet() + sheet(is_night()))
    w.setProperty(ROUND_CARD, True)
    watch(w)


def sheet(night: bool) -> str:
    """After a card's other rules: no background of its own, and the alerts' buttons."""
    c, h = alertpanel.colours(night), alertpanel.BUTTON_H
    states = [f"QDialogButtonBox QPushButton{state}" for state in ("", ":focus", ":hover", ":default")]
    held = "QDialogButtonBox QPushButton:pressed"

    def of_kind(selectors: list[str], kind: str) -> str:
        return ", ".join(s.replace("QPushButton", f'QPushButton[{kind}="true"]') for s in selectors)

    rules = "\nQDialog { background: transparent; }\n"
    rules += (
        f"{', '.join(states)} {{ min-height: {h}px; max-height: {h}px; border-radius: {h // 2}px; margin: 0px; }}\n"
    )
    if night:  # (the alerts' grey, which shows on their panel; blue and plain buttons after it, as it weighs as much)
        rules += (
            f"{', '.join(states)} {{ background: {c['button']}; }}\n"
            f"{held} {{ background: {c['pressed']}; }}\n"
            f"{of_kind(states, 'kcProminent')} {{ background: {c['accent']}; }}\n"
            f"{of_kind([*states, held], 'kcPlain')} {{ background: transparent; }}\n"
        )
    return rules


def restyle(w: Any) -> None:
    """The theme changed under a card left in Anki's look, whose own rules are not the kit's to write anew."""
    night = is_night()
    w.setStyleSheet(w.styleSheet().replace(sheet(not night), sheet(night)))


def panel(night: bool) -> str:
    """The colour of a card with the kit's rows: in light the grouped background, its rows white on it; in dark the
    alerts' panel, as the page's black on the screen dimmed to black would be a card seen only by its rim."""
    return look.menu_palette(True)["panel"] if night else look.palette(False)["bg"]


def watch(w: Any) -> None:
    """Keep w in the middle as it grows; a rounded one is also painted, and comes and goes as an alert does."""
    if getattr(w, "_kc_card", None) is None:
        w._kc_card = _Card(w)
        w.installEventFilter(w._kc_card)


class _Card(QObject):
    def __init__(self, w: Any) -> None:
        super().__init__(w)
        self.w = w

    @guard.safe(False)
    def eventFilter(self, w: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.Resize:
            self.centre()
        elif w.property(ROUND_CARD) is not True:
            pass
        elif kind == QEvent.Type.Paint:
            self.paint()
        elif kind == QEvent.Type.Show:
            alertpanel.clear(w)
            if alerts.active():
                dimming.come(w)
        elif kind == QEvent.Type.Hide:
            dimming.go(w)
        return False

    def centre(self) -> None:
        """Its height and place for what it holds now. Kioku and the kit size it while the rows just made are still
        hidden (Qt shows a widget added to a window on the screen a moment later): it grows downwards from there."""
        import kioku.windows as windows

        w = self.w
        with callable_names([w]):
            if w.isVisible() and alertpanel.is_card(w):
                alertpanel.even_buttons(w)
                avail = windows._available()
                windows._center(w, windows._card_size(w, avail).expandedTo(w.minimumSize()), avail)

    def paint(self) -> None:
        w, night = self.w, is_night()
        p = QPainter(w)
        try:
            if w.property(DONE):
                ground, face = QColor(look.palette(night)["bg"]), QColor(panel(night))
            else:  # (Anki's own look: nothing the kit makes rows of)
                ground = face = w.palette().color(w.backgroundRole())
            if not alertpanel.is_card(w):
                p.fillRect(w.rect(), ground)  # (Kioku filled the screen with it after all)
                return
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(look.menu_palette(night)["rim"]), 1.0))
            p.setBrush(face)
            radius = alertpanel.RADIUS
            p.drawRoundedRect(QRectF(w.rect()).adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
        finally:
            p.end()


def install() -> None:
    for name in MODULES:
        try:
            module = importlib.import_module(name)
        except ImportError:
            continue  # (not in this Anki)
        if getattr(module, "QDialog", None) is QDialog:
            module.QDialog = Dialog
