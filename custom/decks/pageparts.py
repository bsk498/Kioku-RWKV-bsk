"""A deck list or a deck's page taken apart, and what has to change in one for it to become another.

inplace.py compares each page Anki makes with the one on the screen. What is fixed is the frame: the head, Anki's markup
around the rows, whatever follows. The parts that may change are the rows (a deck's page: its counts), what add-ons put
under them, and the capsules. `differ` says what to put in, for web/decks/inplace.js, or that only a load will do.

A script or style that holds a value of the moment (the sync's state, the bars' measures) isn't compared: its id is
"kc-now-…", and whoever put it there tells the page on the screen of a change itself.
"""

from __future__ import annotations

import itertools
import re
import time
from dataclasses import dataclass, field
from functools import lru_cache
from html.parser import HTMLParser
from typing import Any

LIST, DECK = "deck list", "deck page"

# What isn't compared: motion.py's (only on arriving), and values of the moment. Kioku's padding for the notch's side
# is one (it tells the page of a change itself, and the first page of all is made without it)
MOMENT = re.compile(
    r'<style id="kc-move">.*?</style><script>.*?</script>|'
    r'<(script|style) id="(?:kc-now-[a-z]+|kioku-edges)">.*?</\1>',
    re.S,
)
_ACTS = re.compile(r'(<div class="kc-actions kc-small">)(.*?)(</div>)', re.S)
_COUNTS = re.compile(r"(.*?<table cellspacing=5>\n)(.*?)(\n</table>.*)", re.S)
_ROW = "<tr class='deck"
_ROW_START = re.compile(r"<tr class='deck( current)?' id='(\d+)'")
_SPAN = re.compile(r'<span id="(deck-\d+-[a-z-]+)" class="([^"]*)"(?: title="([^"]*)")?>([^<]*)</span>')
_number = itertools.count(1)


@dataclass(slots=True, eq=False)
class Page:
    """A deck list or a deck's page as it was sent: the frame, and the parts that may change."""

    kind: str
    frame: tuple[str, ...]
    rows: str
    under: str
    acts: str
    early: bool = False  # made from what was known, ahead of Anki's own drawing
    deck: int = 0  # a deck's page: whose
    stale: bool = False  # Anki's own script has written RWKV's counts into it since
    sent: float = field(default_factory=time.monotonic)
    number: int = field(default_factory=lambda: next(_number))  # in the page too: a change is for one page only


def take_apart(html: str, content: Any, table: str) -> Page | None:
    """The document's parts; None when it isn't put together the way Anki does it. `content` is what Anki's hook gave,
    `table` a deck's page's own table, before add-ons."""
    if hasattr(content, "tree"):
        kind, body, under = LIST, content.tree, content.stats
        first = body.find(_ROW)
        if first < 0:
            return None
        before, rows, after = body[:first], body[first:], ""
    else:
        kind, body = DECK, table
        cut = _COUNTS.fullmatch(body) if body and content.table.startswith(body) else None
        if cut is None:
            return None
        before, rows, after = cut.groups()
        under = content.table[len(body) :]
    start = html.find(body)
    middle = start + len(body)
    end = html.find(under, middle)
    if start < 0 or end < 0:
        return None
    top, between, rest = html[:start], html[middle:end], MOMENT.sub("", html[end + len(under) :])
    acts = _ACTS.search(rest)
    frame = (MOMENT.sub("", top), before, after, between, _ACTS.sub(r"\1\3", rest, count=1))
    return Page(kind, frame, rows, under, acts[2] if acts else "")


# --- the outermost elements of a stretch of HTML -----------------------------------------------------

_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Pieces(HTMLParser):
    """Where each of them starts and ends."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=False)
        self.lines = [0]
        for line in text.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(line))
        self.text, self.open, self.cuts, self.loose = text, [], [], False
        self.start = 0
        self.feed(text)
        self.close()

    def _here(self) -> int:
        line, column = self.getpos()
        return self.lines[line - 1] + column

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if not self.open:
            self.start = self._here()
        if tag not in _VOID:
            self.open.append(tag)
        elif not self.open:
            self.cuts.append((self.start, self.start + len(self.get_starttag_text() or "")))

    def handle_startendtag(self, tag: str, attrs: Any) -> None:
        self.handle_starttag(tag, attrs)  # (HTML: <div/> opens a div)

    def handle_endtag(self, tag: str) -> None:
        if tag not in self.open:
            return
        while self.open.pop() != tag:
            pass
        if not self.open:
            self.cuts.append((self.start, self.text.index(">", self._here()) + 1))

    def handle_data(self, data: str) -> None:
        self.loose = self.loose or bool(not self.open and data.strip())

    def handle_entityref(self, _name: str) -> None:
        self.loose = self.loose or not self.open

    handle_charref = handle_entityref


@lru_cache(maxsize=8)
def pieces(text: str) -> tuple[str, ...] | None:
    """The outermost elements; None when there is text between them or one isn't closed."""
    got = _Pieces(text)
    if got.open or got.loose:
        return None
    return tuple(text[a:b] for a, b in got.cuts)


_HEAT = re.compile(r"rh-container|review-?heatmap", re.I)
# What a script can't do in a page that has long opened. (Words, each looked for by itself: one pattern of them all, in
# either case, takes 0.9 ms for a year's heatmap, these 0.05)
_OPENING = ("document.write", "domcontentloaded", '"load"', "'load'", "readystate")
_ONLOAD = re.compile(r"onload\b")


def is_heat(piece: str) -> bool:
    """Review Heatmap's: its script draws a new calendar when it runs again."""
    return bool(_HEAT.search(piece))


def is_scripted(piece: str) -> bool:
    return "<script" in piece.lower()


def _may_go_in(piece: str, ran: bool, heat: bool) -> bool:
    """Whether this can be put into an open page: a script runs as it goes in. On a page that had none yet (`ran`),
    that is once, as when the page opens. On one that had, only the heatmap's is known to be fine a second time
    (`heat`)."""
    if not is_scripted(piece):
        return True
    if is_heat(piece):
        return heat
    if ran:
        return False
    text = piece.lower()
    return not any(word in text for word in _OPENING) and not ("onload" in text and _ONLOAD.search(text))


# --- what differs -----------------------------------------------------------------------------------------


def _rows(text: str) -> list[tuple[str, bool, str]]:
    """The deck rows: (id, current, the row)."""
    rows = [_ROW + rest for rest in text.split(_ROW)[1:]]
    return [(start[2], bool(start[1]), row) for row in rows if (start := _ROW_START.match(row))]


def _bare(row: str) -> str:
    """All of a row but its counts, and whether it is the current one's."""
    return _SPAN.sub("", _ROW_START.sub("", row, count=1))


def _ends(a: list, b: list) -> tuple[int, int]:
    """How many entries a and b have in common at their start and at their end."""
    n = min(len(a), len(b))
    at = next((i for i in range(n) if a[i] != b[i]), n)
    end = next((i for i in range(n - at) if a[-1 - i] != b[-1 - i]), n - at)
    return at, end


def rows_differ(old: Page, new: Page) -> dict[str, Any]:
    if old.rows == new.rows and not old.stale:
        return {}
    a, b = _rows(old.rows), _rows(new.rows)
    at, end = _ends([r[0] for r in a], [r[0] for r in b])
    p: dict[str, Any] = {}
    if at + end < max(len(a), len(b)):
        p["cut"] = [at, len(a) - at - end, "".join(r[2] for r in b[at : len(b) - end])]
    swap, counts = [], []
    for i, j in [(i, i) for i in range(at)] + [(len(a) - k, len(b) - k) for k in range(end, 0, -1)]:
        was, row = a[i][2], b[j][2]
        if was != row and _bare(was) != _bare(row):
            swap.append([i, row])
        elif was != row or old.stale:  # (most rows are as they were: only the others are taken apart)
            had = [] if old.stale else _SPAN.findall(was)
            counts += [c for c in _SPAN.findall(row) if c not in had]
    if swap:
        p["swap"] = swap
    if counts:
        p["counts"] = counts
    now = next((r[0] for r in b if r[1]), "")
    if now != next((r[0] for r in a if r[1]), ""):
        p["current"] = now
    return p


def _under_differs(old: Page, new: Page, heat: bool) -> dict[str, Any] | None:
    """What is under the rows; None: only a new page will do."""
    if old.under == new.under:
        return {}
    a, b = pieces(old.under), pieces(new.under)
    if a is None or b is None:
        return None
    if len(a) == len(b):
        put = [[i, piece] for i, piece in enumerate(b) if piece != a[i]]
        fresh = [piece for _i, piece in put]
        p: dict[str, Any] = {"n": len(a), "set": put}
    else:
        at, end = _ends(list(a), list(b))
        fresh = list(b[at : len(b) - end])
        p = {"n": len(a), "cut": [at, len(a) - at - end, "".join(fresh)]}
    ran = any(map(is_scripted, a))
    if not all(_may_go_in(piece, ran, heat) for piece in fresh):
        return None
    return {"under": p} if fresh or p.get("cut") else {}


def differ(old: Page, new: Page, heat: bool) -> dict[str, Any] | None:
    """What to put in to turn the old page into the new one ({}: nothing); None: it has to be loaded. `heat`: the
    heatmap's script draws when it is run in an open page."""
    if old.kind != new.kind or old.frame != new.frame:
        return None
    under = _under_differs(old, new, heat)
    if under is None:
        return None
    p = under
    if new.kind == LIST:
        p |= rows_differ(old, new)
    elif old.rows != new.rows:
        p["rows"] = new.rows
    if old.acts != new.acts:
        p["acts"] = new.acts
    if p:
        p["list"] = new.kind == LIST
        p["n"] = len(_ROW_START.findall(old.rows))
        p["late"] = old.early
    return p


def where_unlike(old: Page, new: Page) -> str:
    """Where two pages that should have been one differ (for the log)."""
    for i, (a, b) in enumerate(zip(old.frame, new.frame)):
        if a != b:
            at = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            near = slice(max(0, at - 40), at + 40)
            return f"part {i}: {a[near]!r}, then {b[near]!r}"
    return "what add-ons put under it"
