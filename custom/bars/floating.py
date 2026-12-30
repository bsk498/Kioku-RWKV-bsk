"""Pages run on behind the capsules (Phone › Appearance › Bars › Pages Behind the Capsules, `page_behind`).

The top bar, the page and the answer bar are three web views in one column. On iOS:

- The main page's own view (a WKWebView) stays in its Qt view but is made taller: up behind the top bar and the clock,
  down behind the answer bar. "Up" is counted from iOS's window (`rise`): the view the three are in starts below the
  clock.
- What the bars cover is told to WebKit (floatviews.room), so the page still lays out, measures and scrolls in the
  room between the bars: its script, its taps and what is fixed in it (the ⋯, Remaining Time) see no difference.
- The two bars' own views are put over it in the window's view, see-through but for the capsules.

Qt's layout isn't touched: each view is placed by the frame Qt gave its own, when an event filter says that one
changed. A bar closed to no height is hidden by Qt, which leaves iOS's view of it as it last was, so `_frame` goes by
Qt's size.

Whether it works is looked at (floatcheck.py), and the deck list passes behind the bars upright only while bartap.py
watches the taps on the top bar (`_upright_home`). Bar Style › Classic, the switch off or a fault puts everything back
as it was, and the log says so. What thins a card out behind the clock: clockfade.py.
"""

from __future__ import annotations

import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..config import on
from ..core import assets, guard, pages
from ..core.state import reviewing
from . import barpages, barstyle, clockfade, floatcheck
from .timers import later

logger = logging.getLogger(__name__)

CLOCK = 8  # points: from here on iOS's own area at the top counts as the clock's
CHECK_MS = 700
SETTLE_MS = 600  # (a keyboard's slide is over)


@dataclass
class _Floating:
    on: bool = False
    broken: str = ""  # why the pages stay between the bars in this run
    native: Any = None
    filter: Any = None
    # where everything is, and what was set for it
    key: tuple | None = None
    told: tuple | None = None  # what the pages know of it (_page_js)
    top: float = 0.0  # how far the page reaches up
    insets: tuple[float, float] = (0.0, 0.0)
    clock: tuple | None = None  # iOS's area over a page: (the view the page is in, top, width, height)
    opened: list[Any] | None = None  # views that clipped what is in them; None: not looked yet
    home: bool = False  # the top bar is in its own Qt view
    stay: bool = False  # ... because it took no taps elsewhere
    # looks still to come
    pending: bool = False
    settling: bool = False
    # is it right?
    noted: bool = False  # a file says that a try is under way
    good: bool = False  # the page has measured right
    tries: int = 0
    watch: bool = False  # bartap.py is on
    missed: int = 0  # taps on a bar that go elsewhere
    reached: bool = False
    waits: int = 0


_s = _Floating()


@dataclass
class _Places:
    """The three views as Qt has them now, in points. In the lists: the page, the top bar, the bottom bar."""

    views: tuple[Any, Any, Any]
    hosts: list[Any]  # iOS's views of the Qt widgets
    webs: list[Any]  # the WKWebViews
    window: Any  # the view all three are in
    size: tuple[float, float]
    frames: list[tuple[float, float, float, float]]
    clock: float
    home: bool

    def __post_init__(self) -> None:
        _x, y, _w, h = self.frames[0]
        self.shown = [w.isVisible() and f[3] >= 3 for w, f in zip(self.views[1:], self.frames[1:])]
        self.under = max(0.0, self.size[1] - y - h)  # how far down the page goes past its own view
        self.rise = max(0.0, _native().rise(self.window))
        self.lift = 0.0 if self.home else max(0.0, y + self.rise)  # ... and up
        self.key = (*self.size, *self.frames, *self.shown, self.lift, self.home)


def possible() -> bool:
    return sys.platform == "ios" or _s.native is not None


def wanted() -> bool:
    return possible() and not _s.broken and on("page_behind") and barstyle.capsule()


def active() -> bool:
    return _s.on


def top_home() -> bool:
    """Pages pass behind the answer bar, and end at the top bar."""
    return _s.on and _s.home


def _native() -> Any:
    if _s.native is None:
        from .floatviews import Native

        _s.native = Native()
    return _s.native


# --- the three views ------------------------------------------------------------------------------------


def _views() -> tuple[Any, Any, Any] | None:
    import aqt

    mw = aqt.mw
    got = tuple(getattr(mw, name, None) for name in ("web", "toolbarWeb", "bottomWeb"))
    return got if mw is not None and all(got) else None  # type: ignore[return-value]


def _web(widget: Any) -> Any:
    """Kioku's WebView behind a Qt web view."""
    return widget.page()._web


def _frame(n: Any, widget: Any) -> tuple[float, float, float, float]:
    """Where Qt has this view, in points. A closed one has no height, whatever iOS's view of it still says."""
    x, y, w, h = n.frame(n.host(widget))
    return x, y, w, h if min(widget.height(), widget.maximumHeight()) > 0 else 0.0


def _measure(views: tuple[Any, Any, Any]) -> _Places | None:
    n = _native()
    hosts = [n.host(w) for w in views]
    window = n.parent(hosts[0])
    webs = [_web(w).webview for w in views]
    if window is None or not all(n.same(n.parent(h), window) for h in hosts[1:]):
        if not _s.on:
            _give_up("the bars and the page are not in one view")
        return None
    size, frames, clock = n.size(window), [_frame(n, w) for w in views], _safe_top()
    if frames[0][2] < 100 or frames[0][3] < 60 or size[0] < 100:
        return None
    return _Places(views, hosts, webs, window, size, frames, clock, clock > CLOCK and _s.stay)


def sync() -> None:
    """Each view where Qt has its own now; nothing when that is where it is."""
    _s.pending = False
    try:
        _sync()
    except Exception:
        logger.exception("pages behind the bars")
        _give_up("a fault")
    clockfade.draw()


def _sync() -> None:
    if not wanted():
        if _s.on:
            stop()
        return
    if _upright_home():
        if _s.on:
            stop()
            if _s.noted and not _s.good:  # (no crash: the next review is a try of its own)
                _s.noted = False
                floatcheck.got_through()
        return
    views = _views()
    if views is None or not views[0].isVisible():
        return
    places = _measure(views)
    if places is None or places.key == _s.key:
        return
    if not _s.on:
        if not _begin(places):
            return
    elif places.home != _s.home:  # (turned: the top bar's page goes home, or over the page)
        _s.home, _s.told = places.home, None
        if places.home:
            _native().give_back(places.hosts[1], places.webs[1])
        _see_through(views[1])
    _s.key = places.key
    _lay(places)


def _begin(places: _Places) -> bool:
    if not _s.good and not _s.noted:
        if not floatcheck.tries_left():
            _s.broken = floatcheck.NEVER
            logger.warning("pages stay between the bars: %s", floatcheck.NEVER)
            return False
        _s.noted = True
    lacks = _native().able(places.webs[0])
    if lacks:
        _give_up(f"WebKit has no {lacks}")
        return False
    _s.on, _s.top, _s.home = True, 0.0, places.home
    _wrap(places.views)
    for bar in places.views[1:]:
        _see_through(bar)
    return True


def _lay(p: _Places) -> None:
    n = _native()
    _x, y, w, h = p.frames[0]
    if p.lift > y and _s.opened is None:
        _s.opened = n.open_up(p.window)
        logger.info("the bars' view starts %.0f points down (%d views clipped)", p.rise, len(_s.opened))
    n.place(p.webs[0], 0, -p.lift, w, p.lift + h + p.under)
    n.room(p.webs[0], p.lift, p.under, _s.top)
    _s.top = p.lift
    n.front(p.window, p.hosts[0])  # (over the bars' own Qt views, which are painted)
    for web, frame, shown in list(zip(p.webs[1:], p.frames[1:], p.shown))[1 if p.home else 0 :]:
        n.adopt(p.window, web)
        if frame[3] > 0:  # (a closed bar's page keeps its size: it may load there, for the next review)
            n.place(web, *frame)
        n.hide(web, not shown)
        n.front(p.window, web)
    _s.insets = (p.lift, p.under)
    _s.clock = (p.window, y - p.lift, p.size[0], p.clock) if p.lift and p.clock > CLOCK else None
    if not _s.settling:
        _s.settling = True
        later(SETTLE_MS, floatcheck.settle)
    _tell(p.lift, p.under, w)
    if not _s.good:
        later(CHECK_MS, floatcheck.check)


@guard.safe(None)
def stop() -> None:
    """Everything back in its own Qt view."""
    _s.on, _s.key, _s.told, _s.clock = False, None, None, None
    clockfade.draw()
    views = _views()
    if views is None:
        return
    n = _native()
    n.whole(_web(views[0]).webview, _s.top)
    _s.top = 0.0
    n.clip(_s.opened or [])
    _s.opened = None
    for widget in views:
        n.give_back(n.host(widget), _web(widget).webview)
    for widget in views[1:]:
        colour = getattr(_web(widget), "_kc_colour", None)
        if colour:
            _web(widget).set_background(*colour)
    _tell(0, 0, 1)


def _give_up(why: str) -> None:
    logger.warning("pages stay between the bars: %s", why)
    _s.broken = why
    floatcheck.got_through()
    if _s.on:
        stop()


def _wrap(views: Any) -> None:
    """Kioku puts a web view (back) into its Qt view as that one shows or gets a new window, and paints a bar's view
    with each page: both go on from here."""
    for i, widget in enumerate(views):
        web = _web(widget)
        if getattr(web, "_kc_floats", False):
            continue
        web._kc_floats = True
        web.attach = _attach_here(i, web.attach)
        if i:
            web.set_background = _paint_here(i, web, web.set_background)


def _over_page(i: int) -> bool:
    """This one of the views is out of its Qt view, over the page."""
    return _s.on and i > 0 and not (i == 1 and _s.home)


def _attach_here(i: int, attach: Callable[[Any], None]) -> Callable[[Any], None]:
    def attach_here(host: Any) -> None:
        if not (_s.on and wanted()):
            attach(host)
            return
        if not _over_page(i):
            attach(host)
        _s.key = None
        sync()

    return attach_here


def _paint_here(i: int, web: Any, paint: Callable[..., None]) -> Callable[..., None]:
    def set_background(r: float, g: float, b: float, a: float) -> None:
        web._kc_colour = (r, g, b, a)
        paint(r, g, b, 0.0 if _over_page(i) else a)

    return set_background


def _see_through(bar: Any) -> None:
    barpages.paint_view(bar)  # (its colour, kept for the way back)
    web = _web(bar)
    web.set_background(*(getattr(web, "_kc_colour", None) or (0.0, 0.0, 0.0, 1.0)))


# --- the pages -----------------------------------------------------------------------------------------


def _js(yes: bool) -> str:
    return "true" if yes else "false"


def _page_js(told: tuple) -> str:
    """told: (floating, above, below, width, the top bar at home) in points; a page's px by its own scale."""
    is_on, above, below, width, home = told
    return assets.load(
        "bars/floating.js",
        ON=is_on,
        HOME=is_on and home,
        ABOVE=round(above, 1),
        BELOW=round(below, 1),
        WIDTH=max(1.0, round(width, 1)),
    )


def _tell(above: float, below: float, width: float) -> None:
    told = (_s.on, above, below, width, _s.home)
    if told == _s.told:
        return
    turned = _s.told is None or _s.told[0] != told[0]
    _s.told = told if _s.on else None
    views = _views()
    if views is None:
        return
    views[0].eval(_page_js(told))
    if turned:
        for i in (1, 2):
            views[i].eval(f"document.documentElement.classList.toggle('kc-float',{_js(_over_page(i))});")


def _page_content(web_content: Any, _context: Any) -> None:
    if possible():
        web_content.head += f'<style id="kc-floating">{assets.load("bars/floating.css")}</style>'
        if _s.on and _s.told:
            web_content.head += f'<script id="kc-now-out">{_page_js(_s.told)}</script>'


# --- when -----------------------------------------------------------------------------------------------


def _decks_upright() -> bool:
    """The decks or a deck's page under iOS's clock."""
    return not reviewing() and _safe_top() > CLOCK


def _upright_home() -> bool:
    """There the pages stay between the bars, unless bartap.py watches the top bar's taps."""
    return _decks_upright() and not _s.watch


def _safe_top() -> float:
    """The clock's strip in points."""
    import aqt

    try:
        return float(aqt.mw.windowHandle().safeAreaMargins().top()) * _scale()
    except Exception:
        return 0.0


def _scale() -> float:
    """Points to a Qt px."""
    import aqt

    try:
        return _native().size(_native().host(aqt.mw))[0] / max(1, aqt.mw.width())
    except Exception:
        return 1.0


def _state_changed(*_args: Any) -> None:
    if wanted():
        sync()  # (into a review: the card behind the bars; out of one, upright: each page in its own view)
        _soon()  # (and when the new screen's bars have their place)


def _soon() -> None:
    if not _s.pending:
        _s.pending = True
        later(0, sync)


def soon() -> None:
    """Now (Qt has moved its view by the time it says so), and once more when all three are placed."""
    _soon()
    if _s.on:
        try:
            _sync()
        except Exception:  # (in the middle of a change of Qt's: the look to come tries again, and gives up if it must)
            logger.exception("pages behind the bars")
            _s.key = None
        clockfade.draw()


def _make_filter() -> Any:
    from aqt.qt import QEvent, QObject

    kinds = frozenset((QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide))

    class Places(QObject):
        def eventFilter(self, _obj: Any, evt: Any) -> bool:  # noqa: N802
            if evt.type() in kinds:
                soon()
            return False

    return Places


@guard.safe(None)
def refresh() -> None:
    """A switch or the bars' style changed."""
    if not on("page_behind"):
        _s.broken, _s.noted = "", False  # (switched on again: another try)
        floatcheck.got_through()
    _s.key, _s.stay, _s.missed = None, False, 0
    sync()


@guard.safe(None)
def _start() -> None:
    import aqt

    mw = aqt.mw
    if not possible():
        return
    _s.filter = _make_filter()(mw)
    for widget in (mw, *(_views() or ())):
        widget.installEventFilter(_s.filter)
    soon()


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_page_content, "DeckBrowser", "Overview", "Reviewer")
    gui_hooks.main_window_did_init.append(_start)
    gui_hooks.state_did_change.append(_state_changed)
