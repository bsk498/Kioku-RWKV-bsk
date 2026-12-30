"""The panel's colours: on a phone iOS 26's grouped lists, as Kioku's settings screens; on a computer Anki's theme, so
that the panel matches the window around it. The controls use the system's colours on both: green switches, blue
for what acts, red for what removes."""

from __future__ import annotations

from aqt.qt import QColor

from ..device import TOUCH

# (light, dark)
PHONE = {
    "bg": ("#f2f2f7", "#000000"),
    "card": ("#ffffff", "#1c1c1e"),
    "fg": ("#000000", "#ffffff"),
    "sub": ("#8a8a8e", "#98989f"),
    "line": ("#ffffff", "#1c1c1e"),
    "sep": ("#e6e6e8", "#323235"),
    "pressed": ("#e3e3e8", "#3a3a3c"),
    "field": ("#eeeeef", "#2c2c2f"),
    "off": ("#e9e9ea", "#39393d"),
}
DESKTOP = {  # with the name in aqt.colors, whose colour is taken when it is there
    "bg": ("#f5f5f5", "#2c2c2c", "CANVAS"),
    "card": ("#ffffff", "#363636", "CANVAS_ELEVATED"),
    "fg": ("#020202", "#fcfcfc", "FG"),
    "sub": ("#6d6d72", "#8e8e93", "FG_SUBTLE"),
    "line": ("#e4e4e4", "#252525", "BORDER_SUBTLE"),
}
SYSTEM = {
    "raised": ("#ffffff", "#636366"),  # a segmented control's chosen part
    "on": ("#34c759", "#30d158"),
    "accent": ("#0088ff", "#0091ff"),
    "danger": ("#ff383c", "#ff4245"),
    "glass": ("#ffffff", "#2c2c2e"),  # the round back button
    "glass_rim": ("#e2e2e6", "#3d3d40"),
}


def mix(a: QColor, b: QColor, t: float) -> QColor:
    """Colour a laid over colour b at strength t."""
    return QColor(
        round(b.red() + (a.red() - b.red()) * t),
        round(b.green() + (a.green() - b.green()) * t),
        round(b.blue() + (a.blue() - b.blue()) * t),
    )


def faded(c: QColor, alpha: float) -> QColor:
    out = QColor(c)
    out.setAlphaF(c.alphaF() * alpha)
    return out


def own(c: QColor | str) -> QColor:
    """A control's colour: one of the palette's itself, which follows a change of theme, or a new one."""
    return c if isinstance(c, QColor) else QColor(c)


def _night() -> bool:
    try:
        from aqt.theme import theme_manager

        return bool(theme_manager.night_mode)
    except Exception:
        return False


def _anki_colour(name: str) -> QColor | None:
    try:
        from aqt import colors
        from aqt.theme import theme_manager

        c = theme_manager.qcolor(getattr(colors, name))
        return c if c.isValid() else None
    except Exception:
        return None


class Palette:
    bg: QColor
    card: QColor
    fg: QColor
    sub: QColor
    line: QColor  # round a group, on a computer
    sep: QColor  # the hairline between rows
    pressed: QColor
    field: QColor  # behind steppers, key boxes and segmented controls
    off: QColor  # a switch's track when off
    raised: QColor
    on: QColor
    accent: QColor
    danger: QColor
    glass: QColor
    glass_rim: QColor
    sel: QColor  # the chosen page in the list
    hover: QColor
    lift: QColor  # the row being dragged
    divider: QColor  # between a stepper's halves
    chevron: QColor  # of a row that opens a page

    def __init__(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        """Reads the theme. The colours are changed in place, so the controls that hold one (an icon's, a link's, a
        swatch's) follow with the rest."""
        self.night = _night()
        for name, value in self._read().items():
            held = self.__dict__.get(name)
            if held is None:
                setattr(self, name, value)
            else:
                held.setRgba(value.rgba())

    def _read(self) -> dict[str, QColor]:
        night = self.night
        c = {name: QColor(pair[night]) for name, pair in SYSTEM.items()}
        if TOUCH:
            c |= {name: QColor(pair[night]) for name, pair in PHONE.items()}
        else:
            c |= {
                name: _anki_colour(anki) or QColor((light, dark)[night])
                for name, (light, dark, anki) in DESKTOP.items()
            }
            for name, strength in (("sep", 0.11), ("pressed", 0.07), ("field", 0.07), ("off", 0.17)):
                c[name] = mix(c["fg"], c["card"], strength)
        c["sel"] = mix(c["accent"], c["bg"], 0.24 if night else 0.14)
        c["hover"] = mix(c["fg"], c["bg"], 0.06)
        c["lift"] = mix(c["accent"], c["card"], 0.12)
        c["divider"] = faded(c["fg"], 0.16)
        c["chevron"] = faded(c["sub"], 0.7)
        return c
