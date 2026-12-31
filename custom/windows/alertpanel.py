"""What the kit's alerts have in common: their measures and colours, and the filter that paints the panel under Qt's
labels and buttons.

iOS 26 draws an alert as a rounded panel with a soft shadow, 310 points wide, in the middle of the dimmed screen: no
icon, a short text in 17 semibold and centred, a longer one in 15, 48-point capsules for buttons. Measures are in
points as Kioku's windows are, and scale with its interface size."""

from __future__ import annotations

from typing import Any

from aqt.qt import (
    QColor,
    QDialogButtonBox,
    QEvent,
    QFont,
    QFontMetrics,
    QObject,
    QPainter,
    QPushButton,
    Qt,
)

from ..core import guard
from ..core.state import is_night, unmarked
from ..ui import look, menupanel, textsize
from . import dimming

ALERT = "kcAlert"  # the window is dressed as an alert
TITLED = "kcAlertTitle"  # a label in title type
BESIDE = "kcBeside"  # on a card's button box: how much of the card's width isn't its buttons'
CLEAR = "kcClearLayer"  # iOS's view of the window made see-through

SHADOW = 20  # see-through margin round the panel, for its shadow (menupanel's)
RADIUS = 32  # iOS 26's alert corners
WIDTH = 310  # the panel (fits a 375-point iPhone with 8 + 20 a side)
PAD = 19  # the panel's edge to its text and buttons: left, right and bottom
TOP = 23  # the panel's top to its first line
BUTTON_H = 48
BUTTON_GAP = 10
BUTTON_TEXT, SMALLEST_TEXT = 17, 12
BUTTON_ENDS = 16  # left and right of a button's name, at the least
FITTED = "kcFitted"  # on a button whose name was too long: it has a style sheet of its own
DANGER = "kcDanger"  # a button that takes something away: red, and all of it once a keyboard or a controller is on it
QUIET = "kcQuiet"  # Cancel beside one: what Return does, and no colour asks for it
SHORT = 60  # characters: a text up to this (one line) is the alert's title


def colours(night: bool) -> dict[str, str]:
    from ..bars import accent, tone

    c, hue = _system(night), accent.colour(night)
    if hue != c["accent"]:
        # (pressed: the accent a fifth darker)
        darker = (int(int(hue[i : i + 2], 16) * 0.8) for i in (1, 3, 5))
        c.update(accent=hue, default_pressed="#" + "".join(f"{v:02x}" for v in darker))
    return tone.tint(c, night)


def _system(night: bool) -> dict[str, str]:
    if night:
        return {
            "fg": "#ffffff",
            "accent": "#0091ff",
            "button": "#48484c",
            "pressed": "#5a5a5e",
            "track": "#48484c",
            "default_pressed": "#0a6fd0",
            "dim": "#8e8e93",
            "field": "#1c1c1e",
        }
    return {
        "fg": "#000000",
        "accent": "#0088ff",
        "button": "#e9e9eb",
        "pressed": "#d6d6db",
        "track": "#e3e3e8",
        "default_pressed": "#006fd6",
        "dim": "#8a8a8e",
        "field": "#eeeeef",
    }


def style_sheet(night: bool) -> str:
    """On each alert: a window's own sheet wins over the app's, whatever its rules' weight."""
    c, red = colours(night), look.palette(night)["danger"]
    danger, quiet = (f'QPushButton[{kind}="true"]' for kind in (DANGER, QUIET))
    r = BUTTON_H // 2
    return f"""
QDialog, QMessageBox {{ background: transparent; }}
QLabel {{ background: transparent; color: {c["fg"]}; font-size: 15px; }}
QLabel[{TITLED}="true"] {{ font-size: 17px; font-weight: 600; }}
QLabel#label {{ color: {c["fg"]}; font-size: 15px; }}
QLabel#label[{TITLED}="true"] {{ font-size: 17px; font-weight: 600; }}
QPushButton, QPushButton:hover, QPushButton:focus, QPushButton:flat {{
    background: {c["button"]}; color: {c["fg"]}; border: none; border-radius: {r}px;
    min-height: {BUTTON_H}px; max-height: {BUTTON_H}px; padding: 0 18px; margin: 0px;
    font-size: {BUTTON_TEXT}px; font-weight: 500; outline: none; }}
QPushButton:pressed {{ background: {c["pressed"]}; border: none; border-radius: {r}px; }}
QPushButton:disabled {{ color: {c["dim"]}; }}
QPushButton:default, QPushButton:default:hover, QPushButton:default:focus {{
    background: {c["accent"]}; color: #ffffff; font-weight: 600; border: none; border-radius: {r}px; }}
QPushButton:default:pressed {{ background: {c["default_pressed"]}; }}
{danger} {{ color: {red}; font-weight: 600; }}
{danger}:default, {danger}:default:pressed {{ background: {red}; color: #ffffff; }}
{quiet}:default {{ background: {c["button"]}; color: {c["fg"]}; font-weight: 500; }}
{quiet}:default:pressed {{ background: {c["pressed"]}; }}
QProgressBar {{ background: {c["track"]}; border: none; border-radius: 3px;
    min-height: 6px; max-height: 6px; margin: 4px 0px; }}
QProgressBar::chunk {{ background: {c["accent"]}; border-radius: 3px; }}
QPlainTextEdit {{ background: {c["track"]}; color: {c["fg"]}; border: none; border-radius: 10px;
    font-size: 12px; padding: 4px; }}
QLineEdit {{ background: {c["field"]}; color: {c["fg"]}; border: none; border-radius: 12px;
    min-height: 40px; max-height: 40px; padding: 0 12px; font-size: 17px;
    selection-background-color: {c["accent"]}; selection-color: #ffffff; }}
"""


def panel_width(screen_width: int) -> int:
    import kioku.windows as windows

    return max(200, min(WIDTH, screen_width - 2 * windows.CARD_MARGIN - 2 * SHADOW))


def lay_buttons(box: Any, inner: int) -> None:
    """Two short buttons side by side, each half of inner; one alone, three, or names too long for half: one under
    another, all of it."""
    shown = [b for b in box.buttons() if isinstance(b, QPushButton) and not b.isHidden()]
    if not shown:
        return
    for b in shown:  # (Anki's "&Yes" would have its Y underlined)
        name = unmarked(b.text()).replace("&", "&&")
        if name != b.text():
            b.setText(name)
    half = (inner - BUTTON_GAP) // 2
    beside = len(shown) == 2 and all(_name_width(b) + 40 <= half for b in shown)
    box.setOrientation(Qt.Orientation.Horizontal if beside else Qt.Orientation.Vertical)
    box.setCenterButtons(True)
    for b in shown:
        if not beside:
            _fit_name(b, inner - 2 * BUTTON_ENDS)  # (first: a style sheet takes the least width away)
        b.setMinimumWidth(half if beside else inner)
        b.setMaximumWidth(half if beside else inner)
    if box.layout() is not None:
        box.layout().setSpacing(BUTTON_GAP)
    for of in (box, box.window()):  # (else the panel is measured with the widths from before)
        if of.layout() is not None:
            of.layout().invalidate()
    box.updateGeometry()


def _name_width(button: Any) -> int:
    """At the size the window's style sheet gives it."""
    if button.property(FITTED):
        button.setProperty(FITTED, None)
        button.setStyleSheet("")
    button.ensurePolished()
    font = QFont(button.font())
    if button.isDefault():
        font.setWeight(QFont.Weight.DemiBold)  # (the sheet's, which the button's own font doesn't have)
    return QFontMetrics(font).horizontalAdvance(button.text().replace("&&", "&"))


def _fit_name(button: Any, room: int) -> None:
    """A name too long for its button is written smaller, as iOS does; Qt would cut it off at both ends ("Build State +
    Calibration Data", which RWKV asks about)."""
    wide, size = _name_width(button), button.font().pixelSize()
    if wide > room - 2 * BUTTON_ENDS:  # (a style sheet's own ends can take more room than BUTTON_ENDS)
        size = min(size, max(SMALLEST_TEXT, size * room // wide))
        button.setProperty(FITTED, True)
        # (Text Size is on top of a sheet's sizes, and in this one already)
        button.setStyleSheet(f"font-size: {size / textsize.factor():g}px; padding: 0 {BUTTON_ENDS}px;")


def even_buttons(w: Any) -> None:
    """A card's two buttons as equal halves of the width it has now: when it turns, and after its style sheet is set,
    whose rule for the buttons' least width (kcAlertButtons) takes theirs away."""
    for box in w.findChildren(QDialogButtonBox):
        beside = box.property(BESIDE)
        if beside is not None:
            lay_buttons(box, max(160, w.width() - beside))


def is_card(w: Any) -> bool:
    """Kioku shows it in the middle, not filling the screen (as it does one with a list or a text box)."""
    import kioku.windows as windows

    return w.property(windows.OWN_MARGINS) is None


def clear(w: Any) -> None:
    """The window's view and layer see-through on iOS, once: its corners and shadow could show black without it."""
    if not w.property(CLEAR):
        w.setProperty(CLEAR, True)
        menupanel.clear_layer(w)


class Alert(QObject):
    """On each alert: paints its panel, dims the screen behind it while it shows and fades it in. Kinds of alert add
    their own (progressbox.py, messagebox.py, prompts.py)."""

    def __init__(self, w: Any) -> None:
        super().__init__(w)
        self.w = w
        self.sheet = ""

    def rules(self, night: bool) -> str:
        """Its style sheet."""
        return style_sheet(night)

    def dress(self) -> None:
        self.sheet = self.rules(is_night())
        self.w.setStyleSheet(self.sheet)
        self.w.installEventFilter(self)

    def restyle(self) -> None:
        """The theme changed. (A sheet that isn't the one put here is another's, and stays.)"""
        if self.w.styleSheet() == self.sheet:
            self.sheet = self.rules(is_night())
            self.w.setStyleSheet(self.sheet)

    @guard.safe(False)
    def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
        kind = evt.type()
        if kind == QEvent.Type.Paint:
            self.paint(evt.rect())
        elif kind == QEvent.Type.Show:
            clear(self.w)
            self.shown()
            dimming.come(self.w)
        elif kind == QEvent.Type.Hide:
            self.gone()
            dimming.go(self.w)
        elif kind == QEvent.Type.LayoutRequest:
            return self.relayout()
        return False

    def shown(self) -> None:
        """Before it fades in."""

    def gone(self) -> None:
        """It has left the screen."""

    def relayout(self) -> bool:
        """A part of it changed its size, and Qt has laid the window out again. True: the window isn't told."""
        return False

    def paint(self, dirty: Any) -> None:
        w, night = self.w, is_night()
        p = QPainter(w)
        try:
            if is_card(w):
                panel = menupanel.panel_pixmap(w.width(), w.height(), night, w.devicePixelRatioF(), RADIUS)
                p.drawPixmap(0, 0, panel)
                self.paint_more(p, night, dirty)
            else:  # (the page's plain background)
                p.fillRect(w.rect(), QColor(look.palette(night)["bg"]))
        finally:
            p.end()

    def paint_more(self, p: Any, night: bool, dirty: Any) -> None:
        """On the panel."""
