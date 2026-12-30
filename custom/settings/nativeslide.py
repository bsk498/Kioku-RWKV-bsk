"""The slide between two pages, moved by the iPhone itself (`slide_pages`).

slides.Slide draws the two pages' pictures in Python for every frame: at the phone's three pixels a point that is the
whole window, painted and sent to the screen some 15 times in a quarter of a second, on the thread that also answers
taps. Here the same two pictures are handed over once, as two Core Animation layers over the window, and iOS moves them:
Python does nothing until they are taken away, so a busy moment in it doesn't make the slide stutter.

Anything that goes wrong here means slides.Slide, for this slide and until Kioku starts again.
"""

from __future__ import annotations

import logging
import sys
from typing import Any

from ..core.uikit import without_animation

logger = logging.getLogger(__name__)

DRIFT = 0.3  # how far the page underneath moves, of the width
DIM = 26 / 255  # how dark it gets
EDGE = 12  # the shadow at the moving page's edge, points
MARGIN_MS = 30  # the layers stay this long after they arrived

_s: dict[str, Any] = {"native": None, "failed": False}  # the Native, made at the first slide; given up for this start


class Native:
    """Core Animation (the tests have their own)."""

    def __init__(self) -> None:
        import ctypes

        from kioku_platform import webview
        from rubicon.objc import CGRect, ObjCClass, ObjCInstance
        from rubicon.objc.runtime import load_library, objc_id, send_message
        from rubicon.objc.types import CGPoint, CGSize

        load_library("QuartzCore")
        self.prop, self.Class, self.Instance = webview.prop, ObjCClass, ObjCInstance
        self.id, self.send, self.ctypes = objc_id, send_message, ctypes
        self.rect = lambda x, y, w, h: CGRect(CGPoint(x, y), CGSize(w, h))
        cg, cf = load_library("CoreGraphics"), load_library("CoreFoundation")
        ptr, size = ctypes.c_void_p, ctypes.c_size_t
        for lib, name, back, args in (
            (cf, "CFDataCreate", ptr, [ptr, ptr, ctypes.c_long]),
            (cf, "CFRelease", None, [ptr]),
            (cg, "CGDataProviderCreateWithCFData", ptr, [ptr]),
            (cg, "CGColorSpaceCreateDeviceRGB", ptr, []),
            (
                cg,
                "CGImageCreate",
                ptr,
                [size, size, size, size, size, ptr, ctypes.c_uint32, ptr, ptr, ctypes.c_bool, ctypes.c_int],
            ),
        ):
            f = getattr(lib, name)
            f.restype, f.argtypes = back, args
        self.cg, self.cf = cg, cf

    def image(self, image: Any) -> Any:
        """A QImage as a CGImage (its pixels copied: Qt may let go of them)."""
        from aqt.qt import QImage

        if image.format() != QImage.Format.Format_ARGB32_Premultiplied:
            image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        cf, cg = self.cf, self.cg
        data = provider = space = None
        try:
            data = cf.CFDataCreate(None, int(image.constBits()), image.sizeInBytes())
            provider = cg.CGDataProviderCreateWithCFData(data) if data else None
            space = cg.CGColorSpaceCreateDeviceRGB()
            # 2 << 12 | 2: 32-bit little-endian words, premultiplied alpha first
            made = (
                cg.CGImageCreate(
                    image.width(), image.height(), 8, 32, image.bytesPerLine(), space, 0x2002, provider, None, False, 0
                )
                if provider
                else None
            )
        finally:
            for ref in (data, provider, space):
                if ref:
                    cf.CFRelease(ref)
        if not made:
            raise RuntimeError("no picture")
        return made

    def layer(self, parent: Any, rect: tuple, picture: Any = None, index: int = 0) -> Any:
        """A layer in parent, the index-th from the bottom: picture, or black."""
        layer = self.Class("CALayer").layer()
        layer.setFrame_(self.rect(*rect))
        if picture is None:
            black = self.prop(self.Class("UIColor"), "blackColor")
            layer.setBackgroundColor_(self.prop(black, "CGColor"))
        else:
            made = self.image(picture)
            try:
                self.send(layer, "setContents:", self.id(made), restype=None, argtypes=[self.id])
            finally:
                self.cf.CFRelease(made)
        parent.insertSublayer_atIndex_(layer, index)
        return layer

    def cover(self, window: Any, rect: tuple, width: float, bg: tuple, old: Any) -> Any:
        """A view over rect of a Qt window (width points wide to Qt) that shows old."""
        host = self.Instance(self.ctypes.c_void_p(int(window.winId())))
        k = self.prop(host, "bounds").size.width / width  # (1 unless Qt's points are not iOS's)
        x, y, w, h = (v * k for v in rect)

        def make() -> Any:
            view = self.Class("UIView").alloc().initWithFrame_(self.rect(x, y, w, h))
            view.setUserInteractionEnabled_(False)  # (a tap goes through to the page underneath)
            view.setClipsToBounds_(True)
            view.setBackgroundColor_(self.Class("UIColor").colorWithRed_green_blue_alpha_(*bg, 1.0))
            first = self.layer(self.prop(view, "layer"), (0, 0, w, h), old)
            host.addSubview_(view)
            return {"view": view, "old": first, "w": w, "h": h, "k": k}

        return without_animation(make)

    def _move(self, layer: Any, key: str, start: float, end: float, seconds: float) -> None:
        anim = self.Class("CABasicAnimation").animationWithKeyPath_(key)
        # (by key: Core Animation makes an animation's setters when first called, so Rubicon may not list them)
        for name, value in (
            ("fromValue", float(start)),
            ("toValue", float(end)),
            ("duration", float(seconds)),
            ("timingFunction", self.Class("CAMediaTimingFunction").functionWithName_("easeOut")),
            ("fillMode", "forwards"),  # (stays where it arrived until the view is taken away)
            ("removedOnCompletion", False),
        ):
            anim.setValue_forKey_(value, name)
        layer.addAnimation_forKey_(anim, key)

    def start(self, up: dict, new: Any, edge: Any, forward: bool, ms: int) -> None:
        def make() -> None:
            root, w, h = self.prop(up["view"], "layer"), up["w"], up["h"]
            fresh, old = self.layer(root, (0, 0, w, h), new, 1 if forward else 0), up["old"]
            dim = self.layer(root, (0, 0, w, h), None, 1)  # (between the two)
            under, over = (old, fresh) if forward else (fresh, old)
            wide = EDGE * up["k"]
            self.layer(over, (-wide, 0, wide, h), edge)
            seconds, x = ms / 1000, "transform.translation.x"
            far, away = (0.0, 1.0) if forward else (1.0, 0.0)  # how far on the slide is, from and to
            self._move(under, x, -DRIFT * w * far, -DRIFT * w * away, seconds)
            self._move(dim, "opacity", DIM * far, DIM * away, seconds)
            self._move(over, x, w * (1 - far), w * (1 - away), seconds)

        without_animation(make)

    def remove(self, up: dict) -> None:
        up["view"].removeFromSuperview()


def _native() -> Any:
    if _s["native"] is None:
        _s["native"] = Native()
    return _s["native"]


def edge_picture() -> Any:
    """The shadow beside the moving page: a strip one pixel tall, stretched."""
    from aqt.qt import QColor, QImage

    strip = QImage(EDGE, 1, QImage.Format.Format_ARGB32_Premultiplied)
    for x in range(EDGE):
        strip.setPixelColor(x, 0, QColor(0, 0, 0, round(30 * (x + 0.5) / EDGE)))
    return strip


class Cover:
    """One slide: the old page's picture over host at once, and with start() the push."""

    def __init__(self, host: Any, old: Any, forward: bool, bg: Any, ms: int, gone: Any = None) -> None:
        from aqt.qt import QPoint

        self.forward, self.ms, self.gone, self.native, self.timer = forward, ms, gone, _native(), None
        window = host.window()
        at = host.mapTo(window, QPoint(0, 0))
        self.up: Any = self.native.cover(
            window,
            (at.x(), at.y(), host.width(), host.height()),
            window.width(),
            (bg.redF(), bg.greenF(), bg.blueF()),
            old.toImage(),
        )

    def isVisible(self) -> bool:  # noqa: N802 (asked as slides.Slide is)
        return self.up is not None

    def start(self, new: Any) -> None:
        from aqt.qt import QTimer

        if self.up is None:
            return
        try:
            self.native.start(self.up, new.toImage(), edge_picture(), self.forward, self.ms)
        except Exception:
            _failed()
            self.finish()
            return
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.finish)
        self.timer.start(self.ms + MARGIN_MS)

    def finish(self) -> None:
        up, self.up = self.up, None
        if self.timer is not None:
            self.timer.stop()
        if up is not None:
            try:
                self.native.remove(up)
            except Exception:
                _failed()
        if self.gone is not None:
            self.gone(self)


def _failed() -> None:
    _s["failed"] = True
    logger.exception("the iPhone's own slide: drawn by the kit from now on")


def cover(host: Any, old: Any, forward: bool, bg: Any, ms: int, gone: Any = None) -> Cover | None:
    """The old page's picture over host, or None where the slide has to be drawn (not on iOS, or it failed)."""
    if _s["failed"] or (sys.platform != "ios" and _s["native"] is None):
        return None
    try:
        return Cover(host, old, forward, bg, ms, gone)
    except Exception:
        _failed()
        return None


def settle(host: Any) -> None:
    """The page just shown at its final size before its picture is taken: rows with text on two lines get their height
    a turn later, and the page would slide in too short and then grow."""
    from aqt.qt import QApplication, QEvent

    for _ in range(3):
        QApplication.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)
