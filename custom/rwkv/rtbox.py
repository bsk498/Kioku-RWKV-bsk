"""Remaining Time's box on the card, drawn as the bars are (`rt_look`, `rt_tone`; Preferences › Remaining Time).

The add-on makes the box, on a computer too; here is only its look on the phone. Match Bars gives it the bars' own
colour (or an always light or always dark one), the card showing faintly through it; Card and None are the add-on's
own looks.

At the bottom of the screen in Bar Style › Capsule the box is part of the answer bar's capsule (`rt_join`): one line
across it, or the stacked box rising from its left or right end, in its own colour if that is another. The box stays the
add-on's, in the card's page. web/rwkv/rtbox.js tells which part of the capsule's top is under it, and the bar's page
squares that part off.

With the phone upright the line stands in columns, as even as their contents allow: four, over the four answers, where
its figures don't go on one line, or three or two where four are too narrow. Each has its name and its number on one
line, and stays where it is while the number changes, also to a dash and back: RWKV's can come with the answer only, and
the line is as high on the question. The names are as large as fits with the most the chosen figures usually say, so
their size stays the same from card to card. rtbox.js works all this out; rtbox-joined.css has the look."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from ..bars import barstyle
from ..config import on, save, settings, value
from ..core import assets, guard, pages
from . import rwkvprefs

LOOKS = {"bars": "Match Bars", "panel": "Card", "none": "None"}
TONES = {"auto": "Automatic", "light": "Always Light", "dark": "Always Dark"}
ENDS = ("line", "left", "right")  # where on the capsule the box can be
RADIUS = 22  # px: the joined box's upper corners
CURVE = 12  # px: where the stacked box rises from the capsule
FIGURES = 24  # as many can stand in columns (the add-on has 21)
READABLE = 4.6  # to 1: a name over the box's colour, at least (4.5 is what small text needs)
TAB_REACH = 48  # points above and below the middle of the tab the box leaves (bar.css: 56 px high)


class _Join:
    def __init__(self) -> None:
        self.end = ""  # of the capsule the box is on, "": none
        self.told = False  # by the box, since the card's page was made


_join = _Join()


def addon() -> Any:
    return rwkvprefs.remaining_time()


# --- its colours ------------------------------------------------------------------------------------


def tone() -> str:
    got = str(value("rt_tone") or "auto")
    return got if got in TONES else "auto"


def _bars_dark(night: bool) -> bool:
    return night or barstyle.coloured()


def dark(night: bool) -> bool:
    """The box is dark over a light or a dark card."""
    return {"light": False, "dark": True}.get(tone(), _bars_dark(night))


def fill(night: bool) -> str:
    """The box's colour, #rrggbb: the bars' own, unless it is always light or dark and they aren't."""
    if dark(night) == _bars_dark(night):
        return barstyle.fill(night)
    return barstyle.TINTS["gray"][2 if night else 1] if dark(night) else "#ffffff"


def _light(rgb: list[float]) -> float:
    """How bright a colour is to the eye, 0 to 1."""
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


@lru_cache(maxsize=16)
def names_ink(colour: str, is_dark: bool) -> str:
    """The names' colour over this one: the bars' grey, and only as strong as it takes to be read. The card shows
    through the box a little (rtbox-bars.css, --kc-join), so one that is white or black is reckoned with."""
    ink = (235, 235, 245) if is_dark else (60, 60, 67)
    page = 255 if is_dark else 0
    bar = [(int(colour[i : i + 2], 16) * 0.9 + page * 0.1) / 255 for i in (1, 3, 5)]
    for strength in range(70, 100, 2):
        name = [v / 255 * strength / 100 + b * (1 - strength / 100) for v, b in zip(ink, bar)]
        low, high = sorted((_light(name), _light(bar)))
        if (high + 0.05) / (low + 0.05) >= READABLE:
            break
    else:
        strength = 100
    return f"rgba({', '.join(map(str, ink))}, {strength / 100:g})"


def _card(is_dark: bool) -> str:
    """What is behind the box in Card, and about what is in None."""
    return "#2c2c2e" if is_dark else "#ffffff"


def joins() -> bool:
    """At the bottom of the screen the box is part of the answer bar's capsule."""
    return on("rt_join") and barstyle.capsule() and str(value("rt_look")) == "bars"


# --- its style in the card's page -------------------------------------------------------------------


# A page that doesn't run on behind the bars ends over the screen's round corner, at the answer bar or iOS's own strip:
# the box's arrow may go down to its end (bar-place.js). For a page that does, floating.js says how far it reaches.
PAGE_ENDS = "html:not(.kc-float) { --kc-out-b: 40px !important; }"  # (floating.js leaves its own on the page)


def css() -> str:
    if not on("enabled"):
        return ""
    return PAGE_ENDS + _look_css() + ("" if on("rt_button") else ".rt-bar .rt-btn { display: none !important; }")


def _look_css() -> str:
    look = str(value("rt_look"))
    if look != "bars" and tone() == "auto":
        return ""
    themes = _theme_css(False, look) + _theme_css(True, look)
    return themes + assets.load("rwkv/rtbox-shape.css") + _capsule_css() if look == "bars" else themes


def _theme_css(night: bool, look: str) -> str:
    root = "html.night-mode" if night else "html:not(.night-mode)"
    colour, is_dark = fill(night), dark(night)
    fg, label = "#f5f5f7" if is_dark else "#1c1c1e", names_ink(colour if look == "bars" else _card(is_dark), is_dark)
    out = [assets.load("rwkv/rtbox-colours.css", ROOT=root, FG=fg, LABEL=label, FILL=colour)]
    if look == "panel":
        out.append(f"{root} .rt-bar.rt-col.rt-panel .rt-row {{ background: {_card(is_dark)}e0 !important; }}")
    elif look == "bars":
        edge = "rgba(255, 255, 255, .1)" if is_dark else "rgba(0, 0, 0, .08)"
        out.append(assets.load("rwkv/rtbox-bars.css", ROOT=root, FILL=colour, EDGE=edge))
        if joins():
            # (the capsule's own colour: --kc-cap in the bars' page)
            out.append(f"{root} {{ --kc-join: color-mix(in srgb, {colour} 92%, var(--kc-edge, {colour})); }}")
            if is_dark != _bars_dark(night):  # (the curve into the capsule is for one shape in one colour)
                out.append(f"{root} .rt-bar.rt-col .rt-row::after {{ display: none; }}")
    return "".join(out)


def _capsule_css() -> str:
    if not barstyle.capsule():
        return ""
    line = assets.load("rwkv/rtbox-line.css", SIDE=barstyle.SIDE, WIDE_SIDE=barstyle.WIDE_SIDE)
    if not joins():
        return line
    # (where each figure starts in its column, and how wide it is kept: the add-on writes them anew with each number,
    # their places stay)
    at = "".join(
        f"html[data-kc-join=line] .rt-bar .rt-field:nth-child({n}) "
        f"{{ margin-left: var(--kc-x{n}, 0px); min-width: var(--kc-w{n}, auto); }}"
        for n in range(1, FIGURES + 1)
    )
    return line + assets.load("rwkv/rtbox-joined.css", RADIUS=RADIUS, CURVE=CURVE, INSIDE=CURVE - 0.5) + at


# --- on the capsule or not --------------------------------------------------------------------------


@guard.safe("")
def _coming() -> str:
    """Where the box will be on the capsule, by its settings, before it is drawn: the bar's page is made to match and
    opens at its final height."""
    import aqt

    rt = addon()
    read = getattr(getattr(rt, "config", None), "get", None)
    if read is None or not joins():
        return ""
    conf = read()
    if not conf["bar_enabled"] or rt.addon.bar.hidden or (conf.get("bar_tuck") and conf.get("bar_away")):
        return ""
    place = str(conf["bar_region"])
    if aqt.mw.width() > aqt.mw.height():
        place = str(conf.get("bar_region_landscape") or place)
    if place.startswith("bottom"):
        return "line"
    return _join.end if place == f"{_join.end}-column" else ""  # (a side's box, by its height: as it was)


def _may_js() -> str:
    return f"window.kcJoin&&kcJoin({assets.as_js(joins())});"


def _bar_js(end: str) -> str:
    """In the answer bar's page: its capsule as the box needs it."""
    classes = {"kc-join": bool(end), **{f"kc-join-{e}": e == end for e in ENDS}}
    toggles = "".join(f"c.toggle('{name}',{assets.as_js(is_on)});" for name, is_on in classes.items())
    return f"(function(c){{{toggles}}})(document.documentElement.classList);"


@guard.safe(None)
def _joined(end: str) -> None:
    """The box came to an end of the capsule, or left it: the bar's page follows, and is measured again."""
    import aqt

    if end == _join.end or end not in ("", *ENDS):
        return
    _join.end = end
    web = getattr(aqt.mw, "bottomWeb", None)
    if web is not None and aqt.mw.state == "review":
        web.eval(_bar_js(end))
        web.adjustHeightToFit()


def _told(end: str, _context: Any) -> None:
    """rtbox.js, from the card's page."""
    _join.told = True
    _joined(end)


def _answer(*_args: Any) -> None:
    if _join.end and not _join.told:
        _joined("")  # (the box never came)


# --- the pages --------------------------------------------------------------------------------------


def _card_page(content: Any, _context: Any) -> None:
    _join.end, _join.told = _coming(), False
    if addon() is None:
        return
    content.head += f"<style id=kc-rt>{css()}</style>"
    content.body += f"<script>{assets.load('rwkv/rtbox.js')}{_may_js()}</script>"


def _bar_page(content: Any, _context: Any) -> None:
    """As the box will be: right from the start, or put right with its first message."""
    if on("enabled"):
        content.head += f"<style id=kc-join-style>{assets.load('rwkv/rtbox-answerbar.css')}</style>"
        content.body += f"<script>{_bar_js(_join.end)}</script>"


@guard.safe(None)
def refresh() -> None:
    """The settings changed with a card on screen."""
    import aqt

    if aqt.mw is not None and aqt.mw.state == "review":
        put = f"var s=document.getElementById('kc-rt');if(s)s.textContent={assets.as_js(css())};"
        aqt.mw.reviewer.web.eval(f"(function(){{{put}{_may_js()}}})()")


# --- its place --------------------------------------------------------------------------------------


@guard.safe(False)
def pulled_in(x: float, y: float) -> bool:
    """A swipe from the screen's left edge that began on the tab the box leaves there when it is put away (x, y: the
    main window's points) brings the box back. iOS takes such a touch from the page, and it would have left the
    review."""
    import aqt
    from aqt.qt import QPointF

    from ..input import touch

    mw, rt = aqt.mw, addon()
    if rt is None or mw.state != "review" or touch._front_window() not in (None, mw):
        return False
    conf = rt.config.get()
    if not conf["bar_enabled"] or rt.addon.bar.hidden or not conf.get("bar_tuck") or conf.get("bar_away") != "left":
        return False
    here = mw.web.mapFromGlobal(mw.mapToGlobal(QPointF(x, y)))
    # (where the tab is drawn: with the phone turned it keeps clear of the island)
    at = getattr(rt.addon, "tab_y", None)
    if x < 0 or abs(here.y() - mw.web.height() * (conf["bar_away_y"] if at is None else at) / 100) > TAB_REACH:
        return False
    mw.web.eval("window.rtBar && rtBar.calledBack && rtBar.calledBack();")
    rt.addon._away("")
    return True


@guard.safe(None)
def first_place() -> None:
    """Once: in landscape the box starts as one line along the bottom, over the answer bar."""
    rt = addon()
    if rt is None or settings().get("rt_placed"):
        return
    conf = rt.config.get()
    conf["bar_region_landscape"] = "bottom-center"
    rt.config.save(conf)
    save({"rt_placed": True})


def install() -> None:
    from aqt import gui_hooks

    pages.dress(_card_page, "Reviewer")
    pages.dress(_bar_page, "ReviewerBottomBar")
    pages.listen("kc-join", _told)
    gui_hooks.reviewer_did_show_answer.append(_answer)
    gui_hooks.profile_did_open.append(first_place)
