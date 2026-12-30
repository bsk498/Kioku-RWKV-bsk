"""How the page with the sidebar's rows looks (sidepage.py): its colours and sizes, the icons, its document."""

from __future__ import annotations

from html import escape
from typing import Any
from urllib.parse import quote

from aqt.qt import QFile, QIODevice, QPalette, QSize
from aqt.theme import theme_manager

from ..core import assets
from ..core.state import is_night
from ..ui import look as look_mod
from ..ui import textsize

HAS, OPEN, TOP, SEARCHES = 1, 2, 4, 8  # what a row is: it has rows, is open, is one of the outermost, a tap searches
ICON = 63  # px of the picture of an icon that is no drawing (three to a point)

_LIST = '<div class="{}" id="{}" role="tree"><div class="in"><div class="all"></div>{}</div></div>'
BODY = _LIST.format("sc", "every", "") + _LIST.format("sc off", "found", '<div class="note"></div>')
VIEWPORT = "width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no"
CHEVRON = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12"><path d="M4 1.8 8.2 6 4 10.2" fill="none" stroke="{}"'
    ' stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def html(look: dict[str, str], icons: str) -> str:
    style = escape("".join(f"--{name}:{value};" for name, value in look.items()), quote=True)
    script = assets.script("browse/sidepage.js", HAS=HAS, OPEN=OPEN, TOP=TOP, SEARCHES=SEARCHES)
    return (
        f"<!doctype html><html style='{style}'><head><meta charset='utf-8'><meta name='viewport' content='{VIEWPORT}'>"
        f"{assets.style('browse/sidepage.css')}<style id='icons'>{icons}</style></head>"
        f"<body>{BODY}{script}</body></html>"
    )


def look() -> dict[str, str]:
    night = is_night()
    colours = look_mod.palette(night)
    out = {name: colours[name] for name in ("fg", "sub", "accent", "pressed")}
    out["bg"] = QPalette().window().color().name()  # (the window's, as Anki has it for its list)
    r, g, b = (int(colours["accent"][i : i + 2], 16) for i in (1, 3, 5))
    out["chosen"] = f"rgba({r},{g},{b},{0.18 if night else 0.12})"  # (as in the list of cards: browselist.py)
    out["m-chev"] = _svg(CHEVRON.format(colours["sub"]))
    for size in (14, 16):
        out[f"t{size}"] = f"{textsize.px(size)}px"
    out["row"] = f"{2 * textsize.px(16)}px"  # (a row under a heading; the text's own line is 1.25)
    return out


def _svg(text: str) -> str:
    return 'url("data:image/svg+xml,' + quote(text, safe="/:=,. ") + '")'


def drawing(icon: Any, night: bool, plain: str) -> str:
    """An icon as the page's style takes it. Anki's are one shape each, in the theme's text colour (here `plain`) or one
    of their own."""
    path = icon if isinstance(icon, str) else icon.path
    if path.startswith("icons:") and path.endswith(".svg"):
        file = QFile(path)
        if file.open(QIODevice.OpenModeFlag.ReadOnly):
            text = bytes(file.readAll()).decode("utf-8")
            file.close()
            if " fill=" not in text and "<svg " in text:
                colour = plain if isinstance(icon, str) else icon.current_color(night) or plain
                return _svg(text.replace("<svg ", f'<svg fill="{colour}" ', 1))
    from ..settings import pictures

    image = theme_manager.icon_from_resources(icon).pixmap(QSize(ICON, ICON)).toImage()
    return f'url("{pictures.png(image)}")'
