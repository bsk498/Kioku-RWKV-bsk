"""What drawing the deck list and a deck's page takes from the collection, read ahead of it.

Anki counts on a thread of its own, but its drawing then asks the collection again, on the main thread, and waits
there while RWKV holds it. Here Anki's query for the counts also reads what its drawing will ask (`alongside`), and
Anki's own code, which asks everything of `overview.mw`, finds the answers there for as long as it draws (`served`).
What isn't among them goes to the collection as before. `known` has them for the kit's and add-ons' own part in the
page.
"""

from __future__ import annotations

import contextlib
import logging
from collections.abc import Callable, Iterator
from typing import Any

from .deckfacts import enabled, facts

logger = logging.getLogger(__name__)

_now: list[dict[str, Any] | None] = [None]  # what the drawing going on needs, already read
_lent: list[tuple[Any, Any] | None] = [None]  # (Overview, its own mw) while Anki's code draws from that


def known(what: str) -> Any:
    """What the drawing going on has read already ("deck": the current deck, "queued": its counts, "day": today's
    number and when it ends); None: ask the collection."""
    return (_now[0] or {}).get(what)


def outermost() -> list[tuple[int, str]]:
    """The outermost decks, (id, name)."""
    import aqt

    return known("tops") or (facts.tops if facts.col is aqt.mw.col else None) or tops(aqt.mw.col)


def tops(col: Any) -> list[tuple[int, str]]:
    return [(int(d.id), d.name) for d in col.decks.all_names_and_ids() if "::" not in d.name]


# --- a description in Markdown --------------------------------------------------------------------------


def markdown(deck: Any) -> str:
    """The deck's description, when it is in Markdown."""
    return str(deck.get("desc") or "") if deck and deck.get("md") and not deck.get("dyn") else ""


def describe(col: Any, deck: Any) -> None:
    """(in the background) That description as HTML."""
    text = markdown(deck)
    if text and text not in facts.html:
        facts.html = {**dict(list(facts.html.items())[-20:]), text: col.render_markdown(text)}


# --- read on the thread that counts --------------------------------------------------------------------------


def read_deck(col: Any) -> dict[str, Any] | None:
    """What drawing the current deck's page takes."""
    if not col.v3_scheduler():
        return None
    sched, did = col.sched, col.decks.get_current_id()
    info, day, deck = sched.congratulations_info(), sched._timing_today(), col.decks.current()
    describe(col, deck)
    return {
        "did": did,
        "deck": deck,
        "finished": sched._is_finished(),
        "day": (day.days_elapsed, day.next_day_at),
        "queued": sched.get_queued_cards_without_states(fetch_limit=0),
        "node": sched.deck_due_tree(did),
        "limit": col.conf["dueCounts"],
        "buried": info.have_sched_buried or info.have_user_buried,
        "tops": tops(col),
    }


@contextlib.contextmanager
def reads(read: dict[str, Any] | None) -> Iterator[None]:
    """For what is drawn inside, this is read."""
    own, _now[0] = _now[0], read
    try:
        yield
    finally:
        _now[0] = own


def alongside(
    module: Any,
    name: str,
    read: Callable[[Any], Any],
    wanted: Callable[[Any], bool],
    before: Callable[[Any], None],
    after: Callable[[Any, Any], None],
    least: Callable[[Any], Any],
) -> None:
    """The query `name` of one of Anki's modules also reads what its drawing will ask for. `before` sees the result
    ahead of Anki's code, `after` the result and what was read once it has drawn. With the pages drawn Anki's way only
    `least` is read, for what the kit adds to them."""
    plain = module.QueryOp  # (a class: patch.around is for functions)

    def QueryOp(*, op: Callable[[Any], Any], success: Callable[[Any], Any], **more: Any) -> Any:  # noqa: N802
        if getattr(op, "__name__", "") != name:
            return plain(op=op, success=success, **more)
        got: list[Any] = [None]
        whole = enabled()

        def both(col: Any) -> Any:
            result = op(col)
            try:
                if wanted(result):
                    got[0] = read(col) if whole else least(col)
            except Exception:
                logger.exception("reading ahead for the %s", name)
            return result

        def done(result: Any) -> None:
            if whole:
                before(result)
            with reads(got[0]):
                success(result)
            if whole:
                after(result, got[0])

        return plain(op=both, success=done, **more)

    module.QueryOp = QueryOp


# --- given to Anki's code ----------------------------------------------------------------------------------------


class _Via:
    """One of Anki's objects, with some of its answers here already."""

    def __init__(self, real: Any, known: dict[str, Any]) -> None:
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "_known", known)

    def __getattr__(self, name: str) -> Any:
        known = object.__getattribute__(self, "_known")
        return known[name] if name in known else getattr(object.__getattribute__(self, "_real"), name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(object.__getattribute__(self, "_real"), name, value)

    def __getitem__(self, key: str) -> Any:
        known = object.__getattribute__(self, "_known")
        return known[key] if key in known else object.__getattribute__(self, "_real")[key]


def _answers(mw: Any, read: dict[str, Any]) -> _Via:
    """Anki's main window, its collection answering from `read`."""
    col, sched, queued = mw.col, mw.col.sched, read["queued"]

    def render_markdown(text: str, *args: Any, **kwargs: Any) -> Any:
        got = None if args or kwargs else facts.html.get(text)
        return col.render_markdown(text, *args, **kwargs) if got is None else got

    def cards(**kwargs: Any) -> Any:
        return queued if kwargs == {"fetch_limit": 0} else sched.get_queued_cards_without_states(**kwargs)

    def tree(did: Any = None) -> Any:
        return read["node"] if did == read["did"] else sched.deck_due_tree(did)

    its_sched = {
        "_is_finished": lambda: read["finished"],
        "have_buried": lambda: read["buried"],
        "get_queued_cards_without_states": cards,
        "deck_due_tree": tree,
        "counts": lambda *_a: (queued.new_count, queued.learning_count, queued.review_count),
    }
    its_col = {
        "v3_scheduler": lambda: True,
        "render_markdown": render_markdown,
        "conf": _Via(col.conf, {"dueCounts": read["limit"]}),
        "decks": _Via(col.decks, {"current": lambda: read["deck"], "get_current_id": lambda: read["did"]}),
        "sched": _Via(sched, its_sched),
    }
    return _Via(mw, {"col": _Via(col, its_col)})


@contextlib.contextmanager
def served(overview: Any) -> Iterator[None]:
    """Anki's drawing code asks `overview.mw`: for this moment that one knows the answers."""
    read = _now[0]
    if read is None or "queued" not in read or _lent[0] is not None:
        yield
        return
    _lent[0] = (overview, overview.mw)
    overview.mw = _answers(overview.mw, read)
    try:
        yield
    finally:
        give_back()


def give_back() -> None:
    """Before add-ons are asked, and at the end: they get the window itself."""
    lent, _lent[0] = _lent[0], None
    if lent is not None:
        lent[0].mw = lent[1]
