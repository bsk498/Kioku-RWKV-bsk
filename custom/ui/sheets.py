"""The Qt style sheets of the kit's windows, menus and title bars: web/ui/*.css with a theme's colours put in.

`page` styles the pages of grouped lists (a window's own sheet); `app` is what every window gets, added to Anki's sheet
for the application. Rules for a whole menu or bar are kept here rather than on each widget: Qt styles a widget again
for every sheet set on it.
"""

from __future__ import annotations

from aqt.qt import QWidget

from ..core import assets
from . import look
from .pictures import image

TITLE_BAR = "kiokuTitleBar"  # kioku.windows.BAR_PROPERTY


def _named(colours: dict[str, str], names: str) -> dict[str, str]:
    """These colours as a sheet's values: "fg sub" gives its __FG__ and __SUB__."""
    return {name.upper(): colours[name] for name in names.split()}


def page(night: bool) -> str:
    """Pages of grouped lists: Preferences, Phone, an add-on's settings, Anki's own windows."""
    return assets.load(
        "ui/page.css",
        **_named(
            look.palette(night),
            "bg card sep fg sub faint accent pressed field danger glass glass_rim divider fill flash",
        ),
        R=look.RADIUS - 1,  # (less than half a row: Qt drops a radius over half the height, and a card may be one row)
        INSET=look.INSET,
        TITLE_LEFT=look.INSET - 4,
        ROW_H=look.ROW_H,
        STEP_W=look.STEP_W,
        STEP_H=look.STEP_H,
        STEP_R=look.STEP_H // 2,
        SWITCH_W=look.SWITCH_W,
        SWITCH_H=look.SWITCH_H,
        SWITCH_ON=image("switch-on", night),
        SWITCH_OFF=image("switch-off", night),
        SWITCH_ON_DISABLED=image("switch-on-disabled", night),
        SWITCH_OFF_DISABLED=image("switch-off-disabled", night),
        UPDOWN=image("updown", night),
    )


def menus(night: bool) -> str:
    """Every menu, square or with the round panel (menupanel)."""
    rounded = look.menu_palette(night)
    return assets.load(
        "ui/menus.css",
        **_named(look.palette(night), "fg faint pressed"),
        PANEL="#2c2c2e" if night else "#ffffff",
        BAND="#1c1c1e" if night else "#ececf0",
        RIM="#3a3a3c" if night else "#d9d9de",
        CHECK=image("check-fg", night),
        ARROW=image("submenu", night),
        HELD=rounded["pressed"],
        LINE=rounded["sep"],
        SHADOW=look.SHADOW,
        PAD=look.SHADOW + 6,
        LEAST=look.LEAST,
        END=look.END,
        END_ICON=look.END_ICON,
        CHECKS=look.CHECKS,
        TICK=look.TICK,
        TICK_BACK=look.TICK + look.TICK_WIDE,
    )


def bar_buttons(night: bool) -> str:
    """The buttons of Kioku's title bars, whatever the bars' look."""
    touch = "rgba(255, 255, 255, 0.16)" if night else "rgba(60, 60, 67, 0.14)"
    return assets.load("ui/barbuttons.css", BAR=TITLE_BAR, TOUCH=touch)


def title_bar(night: bool) -> str:
    """The title bars' iOS 26 look (navbar), and message boxes. More specific than bar_buttons, and after it."""
    return assets.load(
        "ui/titlebars.css", BAR=TITLE_BAR, **_named(look.palette(night), "fg accent pressed field glass glass_rim")
    )


def app(night: bool) -> str:
    """What the kit adds to Anki's style sheet for the application."""
    return "\n".join((menus(night), bar_buttons(night), title_bar(night)))


def polish(w: QWidget) -> None:
    """w in the style sheet's rules for its properties now: Qt looks at them only once."""
    w.style().unpolish(w)
    w.style().polish(w)
