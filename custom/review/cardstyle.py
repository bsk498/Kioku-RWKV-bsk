"""The card itself (Phone › Cards).

- `card_font`: the card's own font, or one of iOS's: San Francisco, New York (a book face, easy on long text), Rounded,
  or Mono. They are on the phone already: nothing is loaded. Code, maths and symbols keep theirs.
- `card_tilt` (off to start): the card moves a few points against the phone's tilt, as Home Screen wallpapers do. It is
  UIKit's own motion effect on the page's layer: the kit does nothing while it runs, iOS turns it off with Reduce
  Motion, and it is on only while a card shows. It does keep the motion sensor on, which is why it starts off.
"""

from __future__ import annotations

import sys
from typing import Any

from ..config import on, value
from ..core import guard, pages, uikit
from . import cardpage

STYLE = "kc-card-font"
FONTS = {"own": "Card's Own", "system": "San Francisco", "serif": "New York", "rounded": "Rounded", "mono": "Mono"}
STACKS = {
    "system": "-apple-system, system-ui, sans-serif",
    "serif": "ui-serif, 'New York', Georgia, serif",
    "rounded": "ui-rounded, 'SF Pro Rounded', -apple-system, sans-serif",
    "mono": "ui-monospace, 'SF Mono', Menlo, monospace",
}
SHIFT = 7.0  # points each way


def font_css() -> str:
    stack = STACKS.get(str(value("card_font"))) if on("enabled") else None
    if stack is None:
        return ""
    return (
        "body.card, body.card #qa, #qa [style*='font-family']:not(code):not(pre), #qa font[face], #typeans "
        f"{{ font-family: {stack} !important; }}"
    )


def _page_content(content: Any, _context: Any) -> None:
    css = font_css()
    if css:
        content.head += f'<style id="{STYLE}">{css}</style>'


@guard.safe(None)
def apply_font() -> None:
    """The font chosen: the card on the screen at once."""
    cardpage.restyle(STYLE, font_css())


# --- the tilt -------------------------------------------------------------------------------------------------------

_tilting: tuple[Any, Any] | None = None  # the view that moves, and its effect


def _content_view() -> Any:
    """WebKit's own view of the page, inside its scroll view: moving it shows the scroll view's colour at the edges,
    which is the card's (cardedge.py)."""
    import aqt
    from kioku_platform.webview import _content_view as found

    native = uikit.native_view(getattr(aqt.mw, "web", None))
    return found(native) if native is not None else None


def _effect() -> Any:
    from rubicon.objc import NSArray, ObjCClass, at

    both = []
    for path, kind in (("center.x", 0), ("center.y", 1)):
        effect = ObjCClass("UIInterpolatingMotionEffect").alloc().initWithKeyPath_type_(at(path), kind)
        effect.setMinimumRelativeValue_(at(-SHIFT))
        effect.setMaximumRelativeValue_(at(SHIFT))
        both.append(effect)
    group = ObjCClass("UIMotionEffectGroup").alloc().init()
    group.setMotionEffects_(NSArray.arrayWithArray_(at(both)))
    return group


@guard.safe(None)
def apply_tilt(*_args: Any) -> None:
    """On while a card shows and the switch is on; else off."""
    global _tilting
    if sys.platform != "ios":
        return
    import aqt

    want = on("card_tilt") and getattr(aqt.mw, "state", "") == "review"
    if want == (_tilting is not None):
        return
    if _tilting is not None:
        (view, effect), _tilting = _tilting, None
        view.removeMotionEffect_(effect)
        return
    view = _content_view()
    if view is not None:
        effect = _effect()
        view.addMotionEffect_(effect)
        _tilting = view, effect


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "Reviewer")
    gui_hooks.state_did_change.append(apply_tilt)
