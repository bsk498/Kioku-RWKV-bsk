"""iOS's share sheet, for a file (UIActivityViewController): save it to Files, send it to a computer, an app, a person.

It comes up over what is on the screen, Qt's windows too, and iOS does the rest. On an iPad it is a popover, which needs
a place to come from: without one iOS ends the app.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..core.state import is_night

logger = logging.getLogger(__name__)

# native: what shows the sheet (a Native; the tests have their own). shown: the last sheet and what it was given, alive
# until the next
_s: dict[str, Any] = {"native": None, "shown": None}


class Native:
    def __init__(self) -> None:
        from kioku_platform import files, webview
        from rubicon.objc import CGPoint, CGRect, CGSize, ObjCClass, at

        self.top, self.prop, self.at, self.Class = files._top_view_controller, webview.prop, at, ObjCClass
        self.Point, self.Rect, self.Size = CGPoint, CGRect, CGSize

    def show(self, path: str, night: bool) -> Any:
        url = self.Class("NSURL").fileURLWithPath_(self.at(path))
        items = self.Class("NSArray").arrayWithObject_(url)
        sheet = self.Class("UIActivityViewController").alloc().initWithActivityItems_applicationActivities_(items, None)
        sheet.setOverrideUserInterfaceStyle_(2 if night else 1)
        top = self.top()
        popover = self.prop(sheet, "popoverPresentationController")
        if popover is not None:  # (an iPad: in the middle, without an arrow)
            view = self.prop(top, "view")
            whole = self.prop(view, "bounds").size
            popover.setSourceView_(view)
            popover.setSourceRect_(self.Rect(self.Point(whole.width / 2, whole.height / 2), self.Size(0, 0)))
            popover.setPermittedArrowDirections_(0)
        top.presentViewController_animated_completion_(sheet, True, None)
        return sheet, items, url


def show(path: str) -> bool:
    """The sheet with this file, up. False: it couldn't be shown."""
    try:
        if _s["native"] is None:
            if sys.platform != "ios":
                return False
            _s["native"] = Native()
        _s["shown"] = _s["native"].show(path, is_night())
        return True
    except Exception:
        logger.exception("iOS's share sheet")
        return False
