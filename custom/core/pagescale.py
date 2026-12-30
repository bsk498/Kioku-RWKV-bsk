"""How many Qt px one CSS px of a page is.

Qt draws at Preferences' interface size and Kioku zooms the pages (the cards, the deck list, both bars) by the same, so
the two agree until Text Size (ui/textsize.py) zooms the pages on top of it. Then a bar's height, measured in its page,
has to be converted: Anki's own question for a bar's offsetHeight is asked in Qt px, and the kit's sizing of the bars
calls `to_qt` and `page_to_qt`. Text Size's setting; nothing changes while it is 100%.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from . import guard
from .patch import around

logger = logging.getLogger(__name__)

HEIGHT = "document.documentElement.offsetHeight"  # what Anki asks a bar's page, for setFixedHeight()
RATIO = [1.0]  # Qt px per page px; 1.0 while Qt and the pages share the scale


def ratio() -> float:
    return RATIO[0]


def to_qt(css_px: float) -> int:
    """A length measured in a bar's page, as Qt px for the bar's height."""
    return round(float(css_px) * RATIO[0])


def page_to_qt(css_px: float, inner_width: float, web: Any) -> int:
    """The same by the page's own scale (its view's width in Qt px over its innerWidth) where both are known."""
    try:
        width = float(web.width())
        if RATIO[0] != 1.0 and width > 0 and float(inner_width) > 0:
            return round(float(css_px) * width / float(inner_width))
    except (AttributeError, RuntimeError, TypeError, ValueError):  # (no such view any more, or no number from its page)
        pass
    return to_qt(css_px)


@guard.safe(0)
def _screen_width(web: Any) -> int:
    """Qt px across a bar's page; 0: not a bar.

    The bars span the window. Before it is laid out a web view is still Qt's default 100 px wide, which would scale the
    height to almost nothing: the screen's width then. Afterwards the bar's own, as page_to_qt has it: in a window
    narrower than an iPad's screen the two would disagree, and the bar go back and forth between their heights."""
    import aqt

    mw = aqt.mw
    if mw is None or web not in (getattr(mw, "toolbarWeb", None), getattr(mw, "bottomWeb", None)):
        return 0
    if 0 < web.width() == mw.width():
        return int(web.width())
    screen = web.screen() or mw.screen()
    return int(screen.geometry().width()) if screen is not None else 0


def height_js(web: Any) -> str:
    """HEIGHT in Qt px: by the page's real scale if it comes out sane, whatever zoom it ended up with, else by RATIO."""
    width = _screen_width(web)
    return (
        "(function(){var d=document.documentElement,h=d.offsetHeight,w=window.innerWidth||0,"
        f"f={RATIO[0]:f};if({width}>0&&w>0){{var g={width}/w;if(g>0.5&&g<1.5){{f=g;}}}}return Math.round(h*f);}})()"
    )


@guard.safe(None)
def _settle_ratio() -> None:
    from ..ui import textsize

    RATIO[0] = textsize.factor()
    if RATIO[0] != 1.0:
        logger.info("text size: Qt px per page px %.3f", RATIO[0])


def install() -> None:
    import aqt
    from aqt.webview import AnkiWebView

    if hasattr(aqt, "AnkiApp"):

        @around(aqt.AnkiApp, "__init__")
        def app_made(plain: Callable[..., None], *args: Any, **kwargs: Any) -> None:
            _settle_ratio()  # as Qt starts: the settings have been read by then
            plain(*args, **kwargs)

    @around(AnkiWebView, "evalWithCallback")
    def asked(plain: Callable[..., None], self: Any, js: Any, cb: Any) -> None:
        if RATIO[0] != 1.0 and isinstance(js, str) and js.strip() == HEIGHT:
            js = height_js(self)
        plain(self, js, cb)
