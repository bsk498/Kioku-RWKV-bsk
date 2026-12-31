"""The heat map: a card with a square for every day, stronger the more was reviewed, and the days ahead by the cards due
then (`heat_list` under the deck list, `heat_deck` on a deck's page with that deck's reviews; Phone › Decks › Heat Map).

After the add-on Review Heatmap by Glutanimate, whose place it takes (heataddon.py): the same days, figures and places,
in the pages' own look and read in the background.

What the card shows is read with the decks' counts (deckread.py) by heatdata.py. The piece put into the page has the
days as numbers and the figures; web/decks/heatmap.js draws it, goes from year to year and shows the day tapped, without
asking here. It holds no script, so the pages take a new one in place (inplace.py), and a page shown at once has the
last known one.
"""

from __future__ import annotations

from typing import Any

from ..bars import accent
from ..config import on, value
from ..core import assets, guard, pages
from . import deckread, inplace
from .deckfacts import nodes
from .heatdata import Decks, Figures, Heat, figures, less, store

SPANS = {"year": "Full Year", "half": "Six Months"}
START, END = '<section id="kc-heat"', "</section>"

_left_out: list[Decks] = [()]  # the decks of `heat_left_out` and those under them, as last looked up


# --- what it shows --------------------------------------------------------------------------------------------------


def _without(col: Any) -> Decks:
    """(read in the background)"""
    ids: set[int] = set()
    for did in value("heat_left_out") or []:
        if col.decks.have(did):
            ids.update(int(i) for i in col.decks.deck_and_child_ids(did))
    _left_out[0] = tuple(sorted(ids))
    return _left_out[0]


@guard.safe(None)
def of_all(col: Any) -> Heat | None:
    if not on("heat_list"):
        return None
    without = _without(col)
    return less(store.read(col), store.read(col, without)) if without else store.read(col)


def _decks(node: Any) -> Decks:
    return tuple(sorted(int(n.deck_id) for n in nodes(node)))


@guard.safe(None)
def of_deck(col: Any, node: Any) -> Heat | None:
    return store.read(col, _decks(node)) if on("heat_deck") and node is not None else None


# --- the card ---------------------------------------------------------------------------------------------------------


def _days(count: int) -> str:
    return f"{count:,} day" + ("" if count == 1 else "s")


def _figures(f: Figures | None) -> str:
    rows = (
        ("Streak", f and _days(f.current)),
        ("Longest Streak", f and _days(f.longest)),
        ("Daily Average", f and f"{f.average:,}"),
        ("Days Learned", f and f"{f.learned}%"),
    )
    return f"<dl>{''.join(f'<div><dt>{name}</dt><dd>{text or "–"}</dd></div>' for name, text in rows)}</dl>"


def card(heat: Heat | None) -> str:
    """None: nothing is known yet, and it holds the place."""
    done, due, today = (heat.done, heat.due, heat.today) if heat else ({}, {}, store.today())
    known = figures(done) if heat else None
    if not on("heat_due"):
        due = {}
    return (
        f'{START} aria-label="Heat map" data-today="{today}"'
        f' data-done="{_line(done, min(done, default=0), 0)}" data-due="{_line(due, 0, max(due, default=-1))}"'
        f' data-average="{known.average if known else 0}">'
        f'<div class="kc-heat-map"></div>{_figures(known) if on("heat_figures") else ""}{END}'
    )


def _line(days: dict[int, int], first: int, last: int) -> str:
    return ",".join(str(days.get(day) or "") for day in range(first, last + 1))


def _last_of_all() -> Heat | None:
    """As last read: a deck folded doesn't change it, and it isn't worth a read on the main thread."""
    everything, part = store.known(), store.known(_left_out[0]) if _left_out[0] else None
    return less(everything, part) if everything and part else everything


@guard.safe(None)
def put_under_list(browser: Any, content: Any) -> None:
    if on("heat_list"):
        heat = deckread.known("heat") or _last_of_all()
        content.stats += card(heat or of_all(browser.mw.col))


@guard.safe(None)
def put_on_deck(overview: Any, content: Any) -> None:
    if not on("heat_deck"):
        return
    heat, node = deckread.known("heat"), deckread.known("node")
    if heat is None and inplace.view.early:
        heat = store.known(_decks(node))
    elif heat is None:
        col = overview.mw.col
        heat = of_deck(col, node or col.sched.deck_due_tree(col.decks.get_current_id()))
    content.table += card(heat)


def _dress(content: Any, screen: Any) -> None:
    if not on("heat_list" if type(screen).__name__ == "DeckBrowser" else "heat_deck"):
        return
    name = value("heat_color")
    light, dark = (accent.colour(night) if name == "accent" else _colour(name, night) for night in (False, True))
    words = {"FILL": accent.fill(False), "NFILL": accent.colour(True)}
    content.head += assets.style("decks/heatmap.css", COLOR=light, NCOLOR=dark, **words)
    content.head += assets.script(
        "decks/heatmap.js", SPAN=value("heat_span"), FIRST=_first_weekday(), DUE=on("heat_due")
    )
    content.body += "<script>kcHeat()</script>"  # (now: what follows in the page goes by its height)


def _colour(name: Any, night: bool) -> str:
    return str(accent.COLOURS.get(name, accent.COLOURS["green"])[2 if night else 1])


def _first_weekday() -> int:
    """The day a week starts on where the phone is, 0 a Sunday."""
    from aqt.qt import QLocale

    return int(QLocale.system().firstDayOfWeek().value) % 7


# --- a day's cards --------------------------------------------------------------------------------------------------


def _show(what: str, screen: Any) -> None:
    """ "rated:-3" or "due:5": the day picked, in Browse."""
    import aqt

    kind, _, day = what.partition(":")
    if kind not in ("rated", "due"):
        return
    terms = [f"prop:{kind}={int(day)}"]
    if type(screen).__name__ == "Overview":
        terms.append("deck:current")
    elif _left_out[0]:
        terms.append(f"-did:{','.join(map(str, _left_out[0]))}")
    aqt.dialogs.open("Browser", aqt.mw, search=tuple(terms))


@guard.safe(None)
def _app_state(state: Any) -> None:
    from aqt.qt import Qt

    if state != Qt.ApplicationState.ApplicationActive:
        store.save()


def install() -> None:
    from aqt import gui_hooks

    from ..core.state import watch_front

    gui_hooks.deck_browser_will_render_content.append(put_under_list)
    gui_hooks.overview_will_render_content.append(put_on_deck)
    pages.dress(_dress, "DeckBrowser", "Overview")
    pages.listen("kcheat", _show, "DeckBrowser", "Overview")
    gui_hooks.main_window_did_init.append(lambda: watch_front(_app_state))
    gui_hooks.profile_will_close.append(store.close)
