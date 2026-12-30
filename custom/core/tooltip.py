"""Anki's yellow tooltips keep clear of the notch in landscape.

A tooltip is a window of its own. iOS puts the notch's safe area inside it, which Qt adds as an empty yellow margin on
the left. Its label draws edge to edge instead, and the window is moved beside the notch, right after Kioku's own
fitting of it. The kit's capsule messages (ui/toast.py) place themselves. Only the kit's main switch.
"""

from __future__ import annotations

from typing import Any

from ..config import on
from . import guard, uikit
from .patch import around

EDGE = 8  # px kept free beside the screen's edge or the notch
NARROWEST = 120


@guard.safe(None)
def fit(label: Any) -> None:
    from aqt.qt import Qt

    if label is None or label.screen() is None:
        return
    label.setAttribute(Qt.WidgetAttribute.WA_ContentsMarginsRespectsSafeArea, False)
    label.setContentsMargins(0, 0, 0, 0)
    screen = label.screen().geometry()
    left, right = uikit._safe_margins()
    lo = screen.left() + EDGE + max(0, left)
    hi = screen.left() + screen.width() - EDGE - max(0, right)
    hint = label.sizeHint()
    width = min(hint.width(), max(NARROWEST, hi - lo))
    if width < hint.width():
        label.setWordWrap(True)
    wrapped = label.heightForWidth(width) if label.wordWrap() else 0
    label.resize(width, wrapped if wrapped > 0 else label.sizeHint().height())
    label.move(min(max(label.x(), lo), hi - width), label.y())


def install() -> None:
    import aqt.utils

    if not hasattr(aqt.utils, "_kioku_fit_tooltip"):
        return  # (compat.py says so: Anki's own tooltip, as it comes)

    @around(aqt.utils, "_kioku_fit_tooltip")
    def fitted(plain: Any, label: Any) -> None:
        if getattr(label, "kcToast", False):
            return
        plain(label)
        if on("enabled"):
            fit(label)
