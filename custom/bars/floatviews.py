"""UIKit and WebKit for the pages that run on behind the bars (floating.py says what and why, this is how).

Kioku's own web views are `WKWebView`s in the iOS views Qt makes for its widgets. What the bars cover is told to
WebKit as a browser tells it of its own bars: a content inset, the obscured insets and the size to lay the page out
for. The last two are WebKit's private calls, so `able` asks first whether this version has them.
"""

from __future__ import annotations

from typing import Any


class Native:
    """The Objective-C side, in points (the tests have their own)."""

    def __init__(self) -> None:
        from kioku_platform import webview
        from rubicon.objc import SEL, CGPoint, CGRect, CGSize, ObjCInstance
        from rubicon.objc.runtime import send_message
        from rubicon.objc.types import UIEdgeInsets

        self.prop, self.same = webview.prop, webview.same
        self.ObjC, self.SEL, self.send = ObjCInstance, SEL, send_message
        self.Point, self.Rect, self.Size, self.Insets = CGPoint, CGRect, CGSize, UIEdgeInsets

    def host(self, widget: Any) -> Any:
        from ctypes import c_void_p

        return self.ObjC(c_void_p(int(widget.winId())))

    def parent(self, view: Any) -> Any:
        return self.prop(view, "superview")

    def frame(self, view: Any) -> tuple[float, float, float, float]:
        f = self.prop(view, "frame")
        return (float(f.origin.x), float(f.origin.y), float(f.size.width), float(f.size.height))

    def size(self, view: Any) -> tuple[float, float]:
        b = self.prop(view, "bounds")
        return float(b.size.width), float(b.size.height)

    def rise(self, view: Any) -> float:
        """How far below the top of iOS's window this view starts."""
        return float(view.convertPoint_toView_(self.Point(0, 0), None).y)

    def open_up(self, view: Any) -> list:
        """What is in this view may reach out of it. Returns the views that clipped."""
        clipped, at = [], view
        while at is not None and self.parent(at) is not None:  # (up to iOS's window, which has none)
            if self.prop(at, "clipsToBounds"):
                at.setClipsToBounds_(False)
                clipped.append(at)
            at = self.parent(at)
        return clipped

    def clip(self, views: list) -> None:
        for view in views:
            view.setClipsToBounds_(True)

    def place(self, view: Any, x: float, y: float, w: float, h: float) -> None:
        view.setAutoresizingMask_(0)
        view.setFrame_(self.Rect(self.Point(x, y), self.Size(w, h)))

    def front(self, parent: Any, view: Any) -> None:
        parent.bringSubviewToFront_(view)

    def adopt(self, parent: Any, view: Any) -> None:
        if not self.same(self.parent(view), parent):
            view.removeFromSuperview()
            parent.addSubview_(view)

    def give_back(self, host: Any, view: Any) -> None:
        self.adopt(host, view)
        w, h = self.size(host)
        view.setFrame_(self.Rect(self.Point(0, 0), self.Size(w, h)))
        view.setAutoresizingMask_(2 | 16)  # (width and height with its view, as Kioku makes it)
        view.setHidden_(False)

    def hide(self, view: Any, yes: bool) -> None:
        view.setHidden_(yes)

    def touchable(self, view: Any) -> bool:
        return bool(self.prop(view, "isUserInteractionEnabled"))

    def touched(self, window: Any, web: Any, x: float, y: float) -> tuple[bool, str]:
        """Does a tap at x, y in the window go to this web view's page? And what takes it."""
        hit = window.hitTest_withEvent_(self.Point(x, y), None)
        if hit is None:
            return False, "nothing"
        names, at = [], hit
        for _ in range(24):
            if at is None:
                break
            names.append(str(at.objc_class.name))
            if self.same(at, web):  # (or a view in it, WebKit's plain UIViews too: the page's touches either way)
                return True, names[0]
            at = self.parent(at)
        return False, " in ".join(names[:6])  # (whose it is: the first name alone, "UIView", doesn't say)

    def _has(self, obj: Any, selector: str) -> bool:
        return bool(obj.respondsToSelector_(self.SEL(selector)))

    def able(self, view: Any) -> str:
        """ "" or what this version of WebKit lacks."""
        for name in ("_setObscuredInsets:", "_clearOverrideLayoutParameters", self._layout(view)):
            if not name or not self._has(view, name):
                return name or "a layout size of its own"
        return ""

    def _layout(self, view: Any) -> str:
        for name in (
            "_overrideLayoutParametersWithMinimumLayoutSize:minimumUnobscuredSizeOverride:maximumUnobscuredSizeOverride:",
            "_overrideLayoutParametersWithMinimumLayoutSize:maximumUnobscuredSizeOverride:",
        ):
            if self._has(view, name):
                return name
        return ""

    def room(self, view: Any, top: float, bottom: float, before: float) -> None:
        """The page's room: the view less what the bars cover at its top and bottom. `before`: the
        top it had (the page keeps its place)."""
        w, h = self.size(view)
        scroll = self.prop(view, "scrollView")
        at = self.prop(scroll, "contentOffset")
        x, y = float(at.x), float(at.y)
        insets, room = self.Insets(top, 0, bottom, 0), self.Size(w, h - top - bottom)
        name = self._layout(view)
        self.send(view, name, *[room] * name.count(":"), restype=None, argtypes=[self.Size] * name.count(":"))
        self.send(view, "_setObscuredInsets:", insets, restype=None, argtypes=[self.Insets])
        scroll.setContentInset_(insets)
        scroll.setVerticalScrollIndicatorInsets_(insets)
        scroll.setContentOffset_(self.Point(x, y + before - top))
        for edge in ("topEdgeEffect", "bottomEdgeEffect"):  # (iOS 26 blurs a page under its bars)
            if self._has(scroll, edge):
                effect = self.prop(scroll, edge)
                if effect is not None:
                    effect.setHidden_(True)

    def keep(self, view: Any, top: float, bottom: float) -> bool:
        """The inset as it was set (WebKit adds the keyboard's to it, which the bottom has already)."""
        scroll = self.prop(view, "scrollView")
        now = self.prop(scroll, "contentInset")
        if abs(float(now.top) - top) < 0.5 and abs(float(now.bottom) - bottom) < 0.5:
            return False
        scroll.setContentInset_(self.Insets(top, 0, bottom, 0))
        return True

    def whole(self, view: Any, before: float) -> None:
        """As Kioku made it: the page's room is the view."""
        scroll = self.prop(view, "scrollView")
        at = self.prop(scroll, "contentOffset")
        x, y = float(at.x), float(at.y)
        none = self.Insets(0, 0, 0, 0)
        self.send(view, "_clearOverrideLayoutParameters", restype=None, argtypes=[])
        self.send(view, "_setObscuredInsets:", none, restype=None, argtypes=[self.Insets])
        scroll.setContentInset_(none)
        scroll.setVerticalScrollIndicatorInsets_(none)
        scroll.setContentOffset_(self.Point(x, y + before))
