"""Tap RWKV in the top bar: a small drop-down of what it knows now (`rwkv_drop`; Phone › Top Bar).

How RWKV is and its model, how likely the card on the screen is remembered, how today went, and the last reviews as a
graph; its last row opens RWKV's page. All of it is known as it opens or comes a moment later (rwkvlog.py), and how RWKV
is and this card's figure follow while it is open. With the setting off, a tap opens the page."""

from __future__ import annotations

import html
from typing import Any

from ..bars import accent
from ..config import on
from ..core import guard
from ..core.state import is_night
from . import rwkvlog, rwkvnow

LINK = "rwkv"
STATE_COLOURS = {"ready": "#34c759", "loading": "#ff9f0a", "error": "#ff453a"}
CHART_H = 34

_menu: list[Any] = [None]  # (dropdown.drop empties it)


def figures() -> list[tuple[str, str, int]]:
    """(name, value, 0 plain / 1 amber / 2 red), as usagepage.figures."""
    percent = rwkvnow.percent
    rows, answers = rwkvlog.cards(), rwkvlog.today()
    # (without predictions for them: of every review)
    right = rwkvlog.remembered(rows or [(ok, 0.0) for _at, _card, review, ok, _p in answers if review])
    return [
        ("This Card", percent(rwkvnow.this_card()), 0),
        ("Recall Today", percent(right), 0),
        ("Answered Today", f"{len(answers):,}" if rwkvlog.known() else "–", 0),
        ("Predicted Today", percent(rwkvlog.expected(rows)), 0),
    ]


def _status(ink: dict[str, str]) -> str:
    """How it is, with the state's dot, and its model."""
    kind, said = rwkvnow.state()
    model = "" if kind == "error" else rwkvnow.model()

    def words(colour: str, text: str) -> str:
        return f"<span style='font-size:13px;color:{colour}'>{text}</span>"

    dot = words(STATE_COLOURS.get(kind, ink["sub"]), "●")
    return (
        f"{dot}&nbsp; {words(ink['fg'], html.escape(said))}"
        f"{words(ink['sub'], ' · ' + html.escape(model)) if model else ''}"
    )


def _open_page() -> None:
    from . import rwkvlive

    rwkvlive.open_page()


def _build(parent: Any) -> Any:
    from aqt.qt import QActionEvent, QApplication, QEvent, QLabel, QMenu, QTimer, QVBoxLayout, QWidgetAction

    from ..ui import dropdown, look, menupanel
    from .rwkvgraphs import Cards

    menu = QMenu(parent)
    menupanel.dress(menu)
    holder = dropdown.Holder()
    box = QVBoxLayout(holder)
    box.setContentsMargins(0, 6, 0, 2)
    box.setSpacing(0)
    status = QLabel()
    status.setObjectName("kcPopFigures")
    status.setWordWrap(True)
    status.setContentsMargins(18, 4, 12, 2)
    box.addWidget(status)
    tiles = dropdown.tiles(box)
    graph = Cards(CHART_H)
    graph.setObjectName("kcPopChart")
    graph.inset, graph.panel = 18, True
    box.addWidget(graph)
    act = QWidgetAction(menu)
    act.setDefaultWidget(holder)
    menu.addAction(act)
    menu.addSeparator()
    menu.addAction("RWKV Details…", _open_page)
    was: list[Any] = [None]  # what could have changed by itself since

    def fill() -> None:
        was[0] = rwkvnow.changing()
        text = _status(look.palette(is_night()))
        if status.text() != text:
            status.setText(text)
            # the menu keeps the height it had: with a second line here, the figures below were cut
            QApplication.sendEvent(menu, QActionEvent(QEvent.Type.ActionChanged, act))
        tiles(figures())
        graph.update()

    def tick() -> None:
        if rwkvnow.changing() != was[0]:
            fill()

    def shown() -> None:
        rwkvlog.read(fill)
        timer.start()

    timer = QTimer(menu)
    timer.setInterval(1000)
    timer.timeout.connect(tick)
    menu.aboutToShow.connect(shown)
    menu.aboutToHide.connect(timer.stop)
    menu._kc_look, menu._kc_fill = accent.name(), fill  # type: ignore[attr-defined]
    return menu


def _ready() -> Any:
    """The drop-down as things are now; built again in another accent colour."""
    import aqt

    if _menu[0] is not None and _menu[0]._kc_look != accent.name():
        theme_changed()
    if _menu[0] is None:
        _menu[0] = _build(aqt.mw)
    _menu[0]._kc_fill()  # (its size is known before it is placed)
    return _menu[0]


@guard.safe(None)
def show() -> Any:
    import aqt

    from ..ui import dropdown

    if aqt.mw is None:
        return False
    if not on("rwkv_drop"):
        return _open_page()
    dropdown.under(LINK, _ready)
    return False


@guard.safe(None)
def theme_changed(*_args: Any) -> None:
    from ..ui import dropdown

    dropdown.drop(_menu)


@guard.safe(None)
def _links(_all: Any, toolbar: Any) -> None:
    """The link stays Anki's (its status dot too); only what a tap does is the kit's."""
    if on("enabled") and LINK in toolbar.link_handlers:
        toolbar.link_handlers[LINK] = show


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.top_toolbar_did_init_links.append(_links)
    gui_hooks.theme_did_change.append(theme_changed)
