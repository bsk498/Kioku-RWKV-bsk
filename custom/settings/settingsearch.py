"""Search over Settings' list, as in iOS Settings.

Typing replaces the list with the settings whose names match. Every word typed has to be in the setting's name or in the
page and group it is on, so "bar height" finds Top Bar › Bar Height. A result opens its page, scrolls the row into view
and lights it up for a moment. Back returns to the results.

What is searched: the rows of the kit's pages, and the names on Anki's and Kioku's own (switches, fields, group titles).
Notes under the groups are not: a word in a note would bring up the whole group.

The index is made once per Preferences, the first time something is searched for, since every page has to be built for
it (warm.py: in steps). Where the web page draws Settings the field, the matching and the results are its own
(web/settings/blocks.js) and the pages are rows, which know their names. Where widgets do: searchwidgets.py.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable
from typing import Any

from . import onelist, rows, tabpages, unseen
from .forms import Form

logger = logging.getLogger(__name__)

LIMIT = 40  # results shown at most
TAGS = re.compile(r"<[^>]+>")
Go = Callable[[Any], Callable[[], None]]  # a row -> what opens its page and shows it


class Entry:
    __slots__ = ("title", "path", "go", "words")

    def __init__(self, title: str, path: list[str], go: Callable[[], None]) -> None:
        self.title = title
        # (a group named as its page, Top Bar › Top Bar, once)
        self.path = [p for i, p in enumerate(path) if p and (i == 0 or p != path[i - 1])]
        self.go = go
        self.words = (title + " " + " ".join(path)).lower()


def matches(entries: list[Entry], query: str) -> list[Entry]:
    """Entries with every word of query in their name, page or group, best first: the name starting with the query, then
    the name containing it, then the rest (page and group order kept)."""
    words = query.lower().split()
    if not words:
        return []
    found = [e for e in entries if all(w in e.words for w in words)]
    q = " ".join(words)

    def rank(e: Entry) -> int:
        t = e.title.lower()
        return 0 if t.startswith(q) else 1 if q in t else 2 if all(w in t for w in words) else 3

    return sorted(found, key=rank)[:LIMIT]


def clean(text: str) -> str:
    text = TAGS.sub("", text or "").replace("&", "").replace("\n", " ").strip()
    return re.sub(r"\s*[:：]\s*$", "", re.sub(r"\s+", " ", text))


def _named(text: str) -> bool:
    """A setting's name, not a sentence, a state ("Off.") or an explanation."""
    return (
        bool(text)
        and len(text) <= 40
        and re.search(r"[A-Za-z]{2}", text) is not None
        and not text.endswith(".")
        and text.lower() not in ("on", "off")
    )


class Search:
    def __init__(self, nav: Any) -> None:
        self.nav = nav
        self.entries: list[Entry] | None = None

    def index(self) -> list[Entry]:
        if self.entries is None:
            found: list[Entry] = []
            for part in (self._list, self._kit, self._own):
                try:
                    found += part()
                except Exception:
                    logger.exception("search: %s", part.__name__)
            once: dict[tuple[str, str], Entry] = {}
            for e in found:
                if e.title:
                    once.setdefault((e.title.lower(), " ".join(e.path).lower()), e)
            self.entries = list(once.values())
            logger.info("settings search: %d settings", len(self.entries))
        return self.entries

    def _list(self) -> list[Entry]:
        """The rows of the list itself: a result does what a tap on it does. (Drawn by widgets it has no blocks.)"""
        cards = (b for b in getattr(self.nav.root_page, "blocks", ()) if isinstance(b, rows.Card))
        return [
            Entry(clean(r.title), [], r.tapped) for b in cards for r in b.rows if isinstance(r, rows.Tap) and r.shown
        ]

    # --- the kit's pages -----------------------------------------------------------------------------------

    def _kit(self) -> list[Entry]:
        from .phone import SECTIONS, SUBPAGES

        phone = self.nav.phone
        if phone is None:
            return []
        head = [] if onelist.wanted() else [tabpages.PHONE]
        pages = [(title, [*head, onelist.title(title)]) for title in SECTIONS]
        pages += [(title, [*head, onelist.title(parent), title]) for title, (parent, _build) in SUBPAGES.items()]
        out: list[Entry] = []
        for title, path in pages:
            out += self._kit_page(phone.page_for(title), path, self._opens(lambda t=title: phone.go(t)))
        return out

    def _opens(self, page: Callable[[], None]) -> Go:
        def at(row: Any) -> Callable[[], None]:
            def go() -> None:
                page()
                self._reveal(row)

            return go

        return at

    def _reveal(self, row: Any) -> None:
        from .searchwidgets import reveal

        web = self.nav.web
        web.reveal(row) if web is not None and web.shown else reveal(row)

    def _kit_page(self, page: Any, path: list[str], go: Go) -> list[Entry]:
        out: list[Entry] = []
        group = ""
        for b in page.blocks:
            if isinstance(b, dict):
                group = clean(b["t"]) if b["k"] == "h2" else group
            elif isinstance(b, rows.Card):  # (not the rows hidden now: RWKV's This Card, in a review only)
                out += [Entry(clean(r.title), [*path, group], go(r)) for r in b.rows if r.title and r.shown]
            elif isinstance(b, Form):
                out += _form(b, path[0], go)
        return out

    # --- Anki's and Kioku's --------------------------------------------------------------------------------

    def _own(self) -> list[Entry]:
        tabs = self.nav.tabs
        out: list[Entry] = []
        for i in range(tabs.count()):
            page, title = tabs.widget(i), tabpages.title(tabs, i)
            if (
                page is self.nav.root
                or title in (tabpages.PHONE, "", "Preferences")
                or page.property("kcChoicePage")
                or page.property("kcPhonePage")
            ):
                continue
            out += self._own_page(page, title, self._opens(lambda t=title: self.nav.open_title(t)))
        return out

    def _own_page(self, page: Any, title: str, go: Go) -> list[Entry]:
        if title in self.nav.placed:  # (on one of the kit's)
            return []
        model = getattr(page, "kc_page", None)  # (Remaining Time's, once opened)
        if model is not None:
            named = [(clean(r.title), r) for b in model.blocks if isinstance(b, rows.Card) for r in b.rows]
            return [Entry(name, [title], go(r)) for name, r in named if getattr(r, "k", "") != "act" and _named(name)]
        form = Form.of(unseen.made(page))
        return _form(form, title, go) if form is not None else scan(page, title, go)


def _form(form: Form, page: str, go: Go) -> list[Entry]:
    named = [(group, clean(text), row) for group, text, row in form.found()]
    return [Entry(text, [page, clean(group)], go(row)) for group, text, row in named if _named(text)]


def scan(page: Any, title: str, go: Go) -> list[Entry]:
    """The settings on one of Anki's pages, read off its widgets."""
    from aqt.qt import QCheckBox, QGroupBox, QLabel, QRadioButton

    out: list[Entry] = []
    for w in page.findChildren(QCheckBox) + page.findChildren(QRadioButton) + page.findChildren(QLabel):
        try:
            if (
                not w.isVisibleTo(page)
                or w.objectName() in ("kcNote", "kcValue", "kcSection")
                or w.property("kcExplain")
                or w.property("kcPageNote")
            ):
                continue
            text = clean(w.text())
        except RuntimeError:
            continue
        if not text or len(text) > 60 or not re.search(r"[A-Za-z]{2}", text):
            continue
        if isinstance(w, QLabel) and (text.endswith(".") or text.lower() in ("on", "off")):
            continue  # a sentence or a state ("Off."), not a setting's name
        if isinstance(w, QLabel) and w.wordWrap() and len(text) > 40:
            continue  # an explanation
        path = [title]
        node = w.parentWidget()
        while node is not None and node is not page:
            if isinstance(node, QGroupBox) and node.title():
                path.append(clean(node.title()))
                break
            node = node.parentWidget()
        out.append(Entry(text, path, go(w)))
    return out


def attach(nav: Any, root: Any) -> Search | None:
    """The search over nav's list."""
    try:
        if nav.data:
            root.blocks.insert(1, {"k": "find"})
            return Search(nav)
        from .searchwidgets import WidgetSearch

        return WidgetSearch(nav, root)
    except Exception:
        logger.exception("settings search")
        return None
