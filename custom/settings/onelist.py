"""One list of settings (`one_list`; General › Redesigned Parts › One Settings List).

Anki's pages and the kit's are one list, by subject: Anki's cards are on the kit's page of their subject, under the
kit's own. Its page is moved whole, as the widget it is: Anki finds, reads and saves its settings as before, and a
setting a new Kioku or RWKV build adds to it comes along. A page that isn't in JOINS (a new one, an add-on's) has its
own row in the list; one that can't be made a list is opened from a row on the page it would have been on.
"""

from __future__ import annotations

import logging
from typing import Any

from ..config import on

logger = logging.getLogger(__name__)

# Anki's page (tabpages.key) -> the kit's page it goes on, in this order
JOINS = {
    "appearance": "Appearance",
    "review": "Cards",
    "network": "Start and Sync",
    "backups": "Start and Sync",
    "advanced": "General",
}
TITLES = {"Cards": "Cards and Review", "Start and Sync": "Sync and Backups"}  # what they hold now
GROUPS = (
    ("Appearance", "Decks", "Cards", "=editing"),
    ("Top Bar", "Answer Bar", "Gestures"),
    ("Start and Sync", "Live Usage", "General"),
)


def wanted() -> bool:
    return on("one_list") and on("tidy_prefs")


def title(name: str) -> str:
    """A kit page's title in the one list."""
    return TITLES.get(name, name) if wanted() else name


def rows(nav: Any, root: Any) -> None:
    """The list itself (PrefsNav)."""
    from ..core import compat
    from ..ui import icons
    from . import tabpages
    from .pages import general

    if compat.problems:
        general.problems(root)
    tabs = nav.tabs
    theirs: dict[str, str] = {}
    for i in range(tabs.count()):
        text = tabpages.title(tabs, i)
        if text != tabpages.PHONE:
            key = tabpages.key(tabs.widget(i), text)
            theirs[key or "tab:" + text] = text
            if key in JOINS:
                nav.joined[text] = JOINS[key]
    placed = set(JOINS)
    for group in GROUPS:
        card = root.section()
        for name in group:
            if not name.startswith("="):
                card.nav(title(name), lambda n=name: nav.phone.go(n), icon=icons.PHONE.get(name))
            elif name[1:] in theirs:
                key = name[1:]
                placed.add(key)
                card.nav(theirs[key], lambda t=theirs[key]: nav.open_title(t), icon=key)
    rest = [(k, t) for k, t in theirs.items() if k not in placed]
    if rest:
        card = root.section()
        for key, text in rest:
            card.nav(text, lambda t=text: nav.open_title(t), icon=None if key.startswith("tab:") else key)


def join(nav: Any, page: Any, name: str, only: str = "") -> None:
    """Anki's cards of this subject here on the kit's page (page_for: those not placed yet, at its end)."""
    from . import tabpages, unseen
    from .forms import Form

    tabs = nav.tabs
    for text in [t for t, n in nav.joined.items() if n == name and t not in nav.placed]:
        index = next((i for i in range(1, tabs.count()) if tabpages.title(tabs, i) == text), -1)
        if index < 0 or (only and tabpages.key(tabs.widget(index), text) != only):
            continue
        nav.placed.add(text)
        if nav.data:  # (read where it is)
            form = Form.of(unseen.made(tabs.widget(index)))
            if form is not None:
                page.blocks.append(form)
            else:
                logger.info("%s stays a page of its own", text)
                page.section().nav(text, lambda t=text: nav.open_own(t))
            continue
        area = tabpages.wrapped(tabs, tabs.widget(index))
        tabpages.adopt(area)
        take = getattr(area, "takeWidget", None)
        body = area.widget() if callable(take) else None
        if body is None or not body.property("kcAdopted"):
            logger.info("%s stays a page of its own", text)
            page.section().nav(text, lambda t=text: nav.open_own(t))
            continue
        area.takeWidget()
        tabs.removeTab(tabs.indexOf(area))
        area.setParent(nav.prefs)  # (kept, unseen: Kioku may still know it)
        area.hide()
        layout = body.layout()
        layout.setContentsMargins(0, 0, 0, 0)
        page.widget(body)
        body.show()
