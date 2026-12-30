"""A flicked list moves once with each frame of the screen (iOS only; part of `scrolling`).

Drawing a step of a list takes 1 to 3 ms, but Qt moves one that coasts by a timer of its own, every 16 ms (62.5 times a
second) and never in step with the screen: every so often a frame shows two steps or none, which the eye takes for a
stutter. iOS's lists move with the screen's frames, each to where it should be when that frame shows.

So once the finger has let go, Qt's scroller is stopped and the list is moved from here by a CADisplayLink, with
UIScrollView's own slowing down (0.998 a millisecond). A touch stops it, and is nothing else. Without a display link, or
on a fault, Qt goes on as before. To Qt a list moved from here stands still, so it counts as moving with flicks.py (no
double taps) until it does stop. kioku.log has how the first few went: frames, late ones, the longest.
"""

from __future__ import annotations

import logging
import math
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from typing import Any

from aqt.qt import QEvent, QObject, QScroller, QTimer

from ..config import on
from ..core import guard

logger = logging.getLogger(__name__)

RATE = -math.log(0.998) * 1000  # 1/s
SLOWEST = 12.0  # points a second: here it stands still
AGAIN = 1.5  # a flick after a flick goes on from this many times what was left
AGAIN_S = 0.35
LOGGED = 6
MOUSE = frozenset(
    {
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.MouseButtonRelease,
        QEvent.Type.MouseButtonDblClick,
    }
)


# --- the screen's frames --------------------------------------------------------------------------------------------


def _value(obj: Any, name: str) -> float:
    """A property that rubicon may hand over as a method."""
    got = getattr(obj, name)
    return float(got() if callable(got) else got)


class Link:
    """iOS's frames: call(when the next one shows) for each, while it runs."""

    calls: dict[int, Callable[[float], None]] = {}

    def __init__(self, call: Callable[[float], None]) -> None:
        from rubicon.objc import SEL, ObjCClass

        self.target = _target_class().alloc().init()
        Link.calls[int(self.target.ptr.value)] = call
        self.link = ObjCClass("CADisplayLink").displayLinkWithTarget_selector_(self.target, SEL("frame:"))
        self.link.setPaused_(True)
        # as many as the screen has; 60 where Info.plist doesn't ask for more
        self.link.setPreferredFramesPerSecond_(120)
        loop = ObjCClass("NSRunLoop")
        main = loop.mainRunLoop() if callable(loop.mainRunLoop) else loop.mainRunLoop
        self.link.addToRunLoop_forMode_(main, "kCFRunLoopCommonModes")

    def run(self, yes: bool) -> None:
        self.link.setPaused_(not yes)

    def now(self) -> float:
        from ctypes import c_double

        from rubicon.objc.runtime import load_library

        media = load_library("QuartzCore").CACurrentMediaTime
        media.restype, media.argtypes = c_double, []
        return float(media())


@cache
def _target_class() -> Any:
    """(made once: rubicon refuses a second class of the same name)"""
    from rubicon.objc import NSObject, objc_method

    class KCFrames(NSObject):
        @objc_method
        def frame_(self, link) -> None:  # type: ignore[no-untyped-def]
            try:
                Link.calls[int(self.ptr.value)](_value(link, "targetTimestamp"))
            except Exception:
                _broke()
                link.setPaused_(True)

    return KCFrames


@dataclass
class _State:
    frames: Any = None  # in Link's place (the tests' screen)
    mover: Any = None
    said: int = 0
    broken: bool = False  # a fault: Qt's own way from here on


_state = _State()


def _broke() -> None:
    logger.exception("a list in step with the screen")
    _state.broken = True


class Mover:
    """The one list that coasts (a finger has only one)."""

    def __init__(self) -> None:
        self.link = (_state.frames or Link)(self.step)
        self.glide: Glide | None = None

    def start(self, glide: Glide) -> None:
        if self.glide is not None and self.glide is not glide:
            self.glide.halt()
        self.glide = glide
        self.link.run(True)

    def end(self) -> None:
        self.glide = None
        self.link.run(False)

    def step(self, at: float) -> None:
        if self.glide is None:
            self.link.run(False)
        else:
            self.glide.step(at)


def _mover() -> Mover:
    if _state.mover is None:
        _state.mover = Mover()
    return _state.mover


# --- one list -------------------------------------------------------------------------------------------------------


class Glide:
    """One list's coasting. The pairs are across and down, in px; a speed is px a second, right and down positive."""

    def __init__(self, area: Any, scroller: Any) -> None:
        self.area, self.scroller = area, scroller
        self.bars = (area.horizontalScrollBar(), area.verticalScrollBar())
        self.going = False
        self.caught = False  # the touch that stopped it is still down
        self.pulled = (0.0, 0.0)  # the finger's speed while it drags
        self.speed = [0.0, 0.0]  # what it began with, when, and from where
        self.begun, self.at = 0.0, [0.0, 0.0]
        self.put: list[int | None] = [None, None]  # where the last frame put it
        self.left, self.stopped = [0.0, 0.0], 0.0  # the speed it still had as it was stopped, and when
        self.frames: list[float] = []

    @guard.safe(None)
    def changed(self, state: Any) -> None:
        """Qt's scroller: a finger down, dragging, let go."""
        states = QScroller.State
        if state == states.Pressed:
            self.caught = self.going  # a touch that stops the list is no tap
            self.halt()
        elif state == states.Dragging:
            self.halt()
        elif state == states.Scrolling and not _state.broken and on("scrolling"):
            speed = self._thrown()
            if max(map(abs, speed)) < SLOWEST:
                return
            try:
                self._go(speed)
            except Exception:
                _broke()
                self.going = False
                return
            QTimer.singleShot(0, self._qt_stops)

    def follow(self, _value: int = 0) -> None:
        """While the finger drags: how fast."""
        try:
            if not self.going and self.scroller.state() == QScroller.State.Dragging:
                v, dots = self.scroller.velocity(), self.scroller.pixelPerMeter()
                self.pulled = (v.x() * dots.x(), v.y() * dots.y())
        except RuntimeError:  # closed
            pass

    def _qt_stops(self) -> None:
        try:
            if self.going and self.scroller.state() == QScroller.State.Scrolling:
                self.scroller.stop()
        except RuntimeError:  # closed
            self.going = False

    def _thrown(self) -> list[float]:
        """The speed the finger left it with. Qt's way to a stop is iOS's (flicks.coast), so the speed is in its
        length."""
        end = self.scroller.finalPosition()
        speed = []
        for bar, to, pulled, left in zip(self.bars, (end.x(), end.y()), self.pulled, self.left):
            v = (to - bar.value()) * RATE
            if to <= bar.minimum() or to >= bar.maximum():  # cut short by the list's end
                v = pulled if abs(pulled) > abs(v) and pulled * v >= 0 else v
            if time.monotonic() - self.stopped < AGAIN_S and left * v > 0:
                v = math.copysign(max(abs(v), min(abs(v) + abs(left), AGAIN * abs(left))), v)
            speed.append(v)
        return speed

    def _go(self, speed: list[float]) -> None:
        from . import flicks

        mover = _mover()
        self.speed, self.begun, self.frames = speed, mover.link.now(), []
        self.at, self.put = [float(bar.value()) for bar in self.bars], [None, None]
        self.going = True
        mover.start(self)
        flicks.moves(id(self), lambda: self.going)

    def step(self, at: float) -> None:
        """One frame of the screen, shown at this time."""
        slowed = math.exp(-RATE * max(0.0, at - self.begun))
        self.frames.append(at)
        still = True
        try:
            for i, (bar, start, v) in enumerate(zip(self.bars, self.at, self.speed)):
                if not v:
                    continue
                if self.put[i] not in (None, bar.value()):  # (a search, a row shown: the list went elsewhere)
                    self.halt()
                    return
                to = start + v / RATE * (1 - slowed)
                bar.setValue(round(to))
                self.put[i] = bar.value()
                if abs(v) * slowed > SLOWEST and bar.minimum() < to < bar.maximum():
                    still = False
        except RuntimeError:  # closed
            self.going = False
            _mover().end()
            return
        if still:
            self.halt()
            self._settled()

    def halt(self) -> None:
        if not self.going:
            return
        from . import flicks

        mover = _mover()
        self.going = False
        slowed = math.exp(-RATE * max(0.0, mover.link.now() - self.begun))
        self.left, self.stopped = [v * slowed for v in self.speed], time.monotonic()
        if mover.glide is self:
            mover.end()
        flicks.stands(id(self))
        self._say()

    def _settled(self) -> None:
        """(as scrollpaint.repaint_when_still, which hears of Qt's scrollers only)"""
        from . import scrollpaint

        if scrollpaint.fractional():
            self.area.window().update()

    def _say(self) -> None:
        gaps = sorted(b - a for a, b in zip(self.frames, self.frames[1:]))
        if _state.said >= LOGGED or len(gaps) < 20:
            return
        _state.said += 1
        usual = gaps[len(gaps) // 4]
        logger.info(
            "%s coasted %d frames at %.0f a second, %d late, the longest %.0f ms",
            type(self.area).__name__,
            len(gaps),
            1 / max(usual, 1e-3),
            sum(g > 1.5 * usual for g in gaps),
            gaps[-1] * 1000,
        )


class _Caught(QObject):
    """Nothing of a touch that stopped the list reaches its rows."""

    def __init__(self, viewport: Any, glide: Glide) -> None:
        super().__init__(viewport)
        self.glide = glide

    def eventFilter(self, _obj: Any, event: Any) -> bool:  # noqa: N802
        if not self.glide.caught or event.type() not in MOUSE:
            return False
        if event.type() == QEvent.Type.MouseButtonRelease:
            self.glide.caught = False  # with it that touch is over
        return True


@guard.safe(None)
def attach(area: Any) -> None:
    """A list whose flicks run out as iOS's (flicks.coast): from here on it moves with the screen, where there is
    one."""
    viewport = area.viewport()
    if (sys.platform != "ios" and _state.frames is None) or _state.broken or viewport.property("kcGlide"):
        return
    viewport.setProperty("kcGlide", True)
    scroller = QScroller.scroller(viewport)
    area._kc_glide = glide = Glide(area, scroller)
    glide.filter = _Caught(viewport, glide)  # type: ignore[attr-defined]
    viewport.installEventFilter(glide.filter)  # type: ignore[attr-defined]
    scroller.stateChanged.connect(glide.changed)
    for bar in glide.bars:
        bar.valueChanged.connect(glide.follow)
