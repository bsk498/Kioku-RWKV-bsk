"""Text Size: the app's text at 85% (`text_size`) with everything else at full size.

Kioku's own interface size makes Qt draw at a fractional scale (85% on a 3x iPhone is 2.55 screen pixels a point), which
leaves stray one-pixel lines (input.scrolling). With the interface size at 100% Qt draws at whole pixels, and this makes
the text smaller on its own:

- the pages (cards, deck list, overview, both bars) are zoomed by the interface size times Text Size: Kioku zooms a page
  by its viewport's initial scale (webengine.UI_SCALE), which WebKit draws at whole pixels. core/pagescale.py's ratio
  (page px to Qt px) follows, so the bars' heights and the kit's own measures convert; Kioku's safe-area insets, given
  to the pages in Qt px, are converted here.
- Qt's own windows (Preferences, menus, alerts, Anki's forms): the font sizes in style sheets, the application's font
  and the kit's painted text (px()). Their rows, margins and taps stay at iOS's sizes.

With `dynamic_type` the iPhone's own text size (Settings › Display & Brightness, or Larger Text) comes on top, in iOS's
steps for body text. Takes effect at the next start: Qt and the pages read their scale once.
"""

from __future__ import annotations

import logging
import re
import sys
from functools import lru_cache
from typing import Any

from ..core import patch

logger = logging.getLogger(__name__)

CHOICES = {"100": "100%", "92": "92%", "85": "85%", "80": "80%"}
FACTOR = [1.0]  # this start's: text sizes in Qt, and the pages' zoom on top of Kioku's
SHEET = "_kcSheetAsGiven"  # a widget's sheet as it was set, before its font sizes were scaled
_FONT_SIZE = re.compile(r"(font-size\s*:\s*)([0-9]+(?:\.[0-9]+)?)(px|pt)", re.IGNORECASE)

# UIContentSizeCategory: iOS's body text in points
SYSTEM_SIZES = {
    "XS": 14,
    "S": 15,
    "M": 16,
    "L": 17,
    "XL": 19,
    "XXL": 21,
    "XXXL": 23,
    "AccessibilityM": 28,
    "AccessibilityL": 33,
    "AccessibilityXL": 40,
    "AccessibilityXXL": 47,
    "AccessibilityXXXL": 53,
}
USUAL = 17
LARGEST = 1.6  # past this the bars' links and counts no longer fit a phone's width


# --- how much -----------------------------------------------------------------------------------


def factor() -> float:
    return FACTOR[0]


def px(size: float) -> int:
    """A painted font's pixel size at this start's Text Size."""
    return max(1, int(round(float(size) * FACTOR[0])))


def system_factor() -> float:
    """The iPhone's Text Size; 1.0 at its usual setting, or when iOS doesn't say."""
    if sys.platform != "ios":
        return 1.0
    try:
        from kioku_platform.webview import prop
        from rubicon.objc import ObjCClass

        app = prop(ObjCClass("UIApplication"), "sharedApplication")
        name = str(prop(app, "preferredContentSizeCategory")).replace("UICTContentSizeCategory", "")
        return SYSTEM_SIZES.get(name, USUAL) / USUAL
    except Exception:
        logger.exception("the iPhone's text size")
        return 1.0


def _wanted(meta: Any) -> float:
    """The factor asked for, from the profiles' meta: config can't be read this early in a start."""
    from ..config import DEFAULTS, KEY

    stored = meta.get(KEY) if isinstance(meta, dict) else None
    s = {**DEFAULTS, **(stored if isinstance(stored, dict) else {})}
    if not s.get("enabled"):
        return 1.0
    try:
        value = float(s.get("text_size") or 100) / 100
    except (TypeError, ValueError):
        return 1.0
    if not 0.7 <= value <= 1.0:
        value = 1.0
    if s.get("dynamic_type"):
        value = max(0.7, min(LARGEST, value * system_factor()))
    return value


# --- Qt's windows -------------------------------------------------------------------------------


def scale_sheet(sheet: Any) -> Any:
    """A Qt style sheet with its font sizes at Text Size."""
    if FACTOR[0] == 1.0 or not isinstance(sheet, str):
        return sheet
    return _scaled(sheet, FACTOR[0])


@lru_cache(maxsize=64)  # (a list's rows and a page's widgets are given the same few texts over and over)
def _scaled(sheet: str, by: float) -> str:
    def one(m: re.Match) -> str:
        value = float(m[2]) * by
        # (whole px: Qt takes no fraction of one)
        return f"{m[1]}{max(1, int(round(value)))}px" if m[3].lower() == "px" else f"{m[1]}{value:.2f}pt"

    return _FONT_SIZE.sub(one, sheet)


def _wrap_qt() -> None:
    """Style sheets set with their font sizes at Text Size. styleSheet() still gives back what was set: code that adds
    to a sheet (w.styleSheet() + more) or compares it would scale it twice, or never find it the same.

    By hand, not patch.around: it runs for every sheet and has nothing to report, and core.guard knows these two by this
    module's name when it says whose work on a closed window failed."""
    from aqt.qt import QApplication, QWidget

    for cls in (QWidget, QApplication):
        set_sheet, get_sheet = cls.setStyleSheet, cls.styleSheet
        if getattr(set_sheet, "_kc_text", False):
            continue

        def set_scaled(self: Any, sheet: Any, _set: Any = set_sheet) -> None:
            scaled = scale_sheet(sheet)
            if scaled != sheet:
                self.setProperty(SHEET, sheet)
            elif self.property(SHEET) is not None:
                self.setProperty(SHEET, None)
            _set(self, scaled)

        def get_unscaled(self: Any, _get: Any = get_sheet) -> str:
            shown = _get(self)
            given = self.property(SHEET)
            return given if isinstance(given, str) and scale_sheet(given) == shown else shown

        set_scaled._kc_text = True  # type: ignore[attr-defined]
        cls.setStyleSheet = set_scaled  # type: ignore[method-assign]
        cls.styleSheet = get_unscaled  # type: ignore[method-assign]


def _app_font(app: Any) -> None:
    font = app.font()
    if font.pointSizeF() > 0:
        font.setPointSizeF(font.pointSizeF() * FACTOR[0])
    elif font.pixelSize() > 0:
        font.setPixelSize(px(font.pixelSize()))
    app.setFont(font)


# --- the pages ----------------------------------------------------------------------------------


def scale_margins(m: Any) -> Any:
    """Kioku's safe-area margins (Qt px) as the pages' px."""
    from ..core import pagescale

    r = pagescale.ratio()
    if r == 1.0:
        return m
    from aqt.qt import QMargins

    return QMargins(*(int(round(v / r)) for v in (m.left(), m.top(), m.right(), m.bottom())))


def scale_insets(insets: Any) -> Any:
    from ..core import pagescale

    r = pagescale.ratio()
    if r == 1.0 or not isinstance(insets, dict):
        return insets
    return {k: (int(round(v / r)) if isinstance(v, (int, float)) else v) for k, v in insets.items()}


# Kioku gives the pages --kioku-safe-* in Qt px, the pages' px only while both share the scale: converted where it makes
# the script. Two places make one. (Not in Kioku's app: nothing knows of a safe area.)


def _wrap_safe_area() -> None:
    try:
        from kioku import windows
    except ImportError:
        return

    @patch.around(windows, "_safe_area_js")
    def safe_area_js(plain: Any, margins: Any) -> str:
        return plain(scale_margins(margins))


def _wrap_edges() -> None:
    try:
        from kioku import screenedges
    except ImportError:
        return

    @patch.around(screenedges, "padding_css")
    def padding_css(plain: Any, insets: Any) -> str:
        return plain(scale_insets(insets))

    @patch.around(screenedges, "_update_js")
    def update_js(plain: Any, insets: Any) -> str:
        return plain(scale_insets(insets))


# --- the start ----------------------------------------------------------------------------------


def _wrap_start() -> None:
    """The factor as soon as the profiles' meta is read, and the application's font once there is one."""
    import aqt
    from aqt.profiles import ProfileManager

    @patch.around(ProfileManager, "setupMeta")
    def setup_meta(plain: Any, profiles: Any) -> Any:
        result = plain(profiles)
        try:
            by = _wanted(profiles.meta)
            if by != 1.0:
                from kioku import webengine

                webengine.UI_SCALE = float(webengine.UI_SCALE) * by
                FACTOR[0] = by
                logger.info("text size: %.0f%% (pages at %.0f%%)", by * 100, webengine.UI_SCALE * 100)
        except Exception:
            logger.exception("text size")
        return result

    @patch.around(aqt.AnkiApp, "__init__")
    def app_init(plain: Any, app: Any, *args: Any, **kwargs: Any) -> None:
        plain(app, *args, **kwargs)
        if FACTOR[0] != 1.0:
            try:
                _app_font(app)
            except Exception:
                logger.exception("text size: font")


def install() -> None:
    """Each part does without the others: one that an update breaks is logged, and named in Diagnostics."""
    from ..core import start

    parts = (
        ("start", _wrap_start),
        ("style sheets", _wrap_qt),
        ("safe area", _wrap_safe_area),
        ("screen edges", _wrap_edges),
    )
    for name, part in parts:
        start.run(f"text size ({name})", part)
