"""What is known of the decks without asking the collection, which RWKV may be holding: what the deck list and a deck's
page are shown from at the tap (listscreen.py, deckscreen.py).

The list's last counts are Anki's own (DeckBrowser._render_data). Kept here is what has happened since they were made:
each card answered, an answer taken back, a deck folded, the counts a review was left with; and whether anything else
has changed the decks, which only Anki's next drawing can tell.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from ..config import on


@dataclass
class Facts:
    """Of the collection that is open."""

    # since the list was last counted
    col: Any = None  # the collection it is of
    under: str = ""  # what was under the rows
    tops: list[tuple[int, str]] | None = None  # the outermost decks; None: one may have been added, renamed or removed
    same: bool = False  # nothing was studied or changed
    settled: float = 0.0  # when RWKV's counts were in (time.time()); 0: more than studying has happened since
    answers: dict[int, list[int]] = field(default_factory=dict)  # deck id -> [new, learning, due] cards answered
    finished: set[int] = field(default_factory=set)  # decks whose finished page was shown, whatever their row says
    given: list[tuple[int, int]] = field(default_factory=list)  # one by one, (deck id, which of the three): for Undo
    undone: float = 0.0  # when it took one back: what Anki reports of that operation next says no more
    folds: dict[int, bool] = field(default_factory=dict)  # deck id -> folded: tapped since Anki last began to count
    # the study screen
    studying: int = 0  # its deck
    left: tuple[int, int, int] | None = None  # the counts it was left with
    done: bool = False  # it was left with no card up
    # a deck's page
    deck: Any = None  # the current deck, as last looked up for a screen
    picked: tuple[Any, float] | None = (
        None  # the one just tapped in the list, read as it was made the current one; when
    )
    html: dict[str, str] = field(default_factory=dict)  # descriptions in Markdown -> as HTML
    buried: set[int] = field(default_factory=set)  # decks that had buried cards, as last read: with an Unbury button

    def forget(self) -> None:
        vars(self).update(vars(Facts()))

    def counted(self, col: Any, tops: list[tuple[int, str]] | None) -> None:
        """Anki has just counted every deck."""
        self.col, self.tops, self.same = col, tops, True
        self.answers, self.given, self.left, self.finished = {}, [], None, set()


facts = Facts()


def enabled() -> bool:
    return on("in_place") and on("ios_pages")


def deck_name() -> str:
    """The current deck's, on its page; "": ask the collection."""
    import aqt

    return str(facts.deck["name"]) if facts.deck and aqt.mw.state == "overview" and enabled() else ""


def _data(browser: Any) -> Any:
    data = getattr(browser, "_render_data", None)
    if data is None or data.sched_upgrade_required or facts.col is None or facts.col is not browser.mw.col:
        return None
    return None if facts.tops is None else data  # (other decks, perhaps: Anki's own drawing will say)


def nodes(node: Any) -> Iterator[Any]:
    """A deck in Anki's tree, and all under it."""
    yield node
    for child in node.children:
        yield from nodes(child)


def last_counts(browser: Any) -> Any:
    """The list's data as of now, as far as known; None: there is none to go by."""
    data = _data(browser)
    if data is None:
        return None
    did, left, facts.left = facts.studying, facts.left, None
    if facts.answers or left:
        take_off(data.tree, facts.answers, did, left)
        facts.answers, facts.given = {}, []
    if left:
        browser._rwkv_pending_deck_ids.discard(did)
    return data


def look_at_counts(browser: Any) -> tuple[Any, dict[int, list[int]]] | None:
    """The list's tree and every deck's counts as of now, [new, learning, due] by id, with nothing written into the
    tree and no kept answer used up. A finished deck has none."""
    data = _data(browser)
    if data is None:
        return None
    return data.tree, counts_after(data.tree, facts.answers, dict.fromkeys(facts.finished, (0, 0, 0)))


def take_off(tree: Any, answers: dict[int, list[int]], did: int, left: Any) -> None:
    """`counts_after` written into the tree. Those of the deck studied are known (`left`)."""
    now = counts_after(tree, answers, {did: left} if left else {})

    def write(node: Any) -> None:
        node.new_count, node.learn_count, node.review_count = now[node.deck_id]
        for child in node.children:
            write(child)

    for child in tree.children:
        write(child)


def counts_after(tree: Any, answers: dict[int, list[int]], known: dict[int, Any]) -> dict[int, list[int]]:
    """The tree's counts less the cards answered since, by deck id. Where they are `known`, what the deck lost by that
    the decks it is in lost too."""
    out: dict[int, list[int]] = {}

    def look(node: Any) -> list[int]:
        gone = list(answers.get(node.deck_id, (0, 0, 0)))
        for child in node.children:
            gone = [a + b for a, b in zip(gone, look(child))]
        had = (node.new_count, node.learn_count, node.review_count)
        now = known.get(node.deck_id) or [max(0, h - g) for h, g in zip(had, gone)]
        out[node.deck_id] = list(now)
        return [h - n for h, n in zip(had, now)]

    for child in tree.children:
        look(child)
    return out


# --- what has changed since: Anki's hooks ---------------------------------------------------------------


def _state(new: str, old: str) -> None:
    if new == "review" != old:
        import aqt

        deck = facts.deck if old == "overview" else None
        facts.studying = int(deck["id"] if deck else aqt.mw.col.decks.get_current_id())
        facts.left, facts.done = None, False


def _answered(reviewer: Any, _card: Any, _ease: int) -> None:
    facts.same = False
    kind = reviewer._v3.counts()[0] if reviewer._v3 is not None else None
    if kind is not None:
        # the deck it was in when it came up: answered, a card has left its filtered deck
        did = int(reviewer._v3.top_card().card.deck_id)
        facts.answers.setdefault(did, [0, 0, 0])[int(kind)] += 1
        facts.given.append((did, int(kind)))


def _review_left(*_args: Any) -> None:
    import aqt

    reviewer = aqt.mw.reviewer
    queued = getattr(getattr(reviewer, "_v3", None), "queued_cards", None)
    facts.left, facts.done = None, reviewer.card is None
    if reviewer.card is not None and queued is not None:
        facts.left = (queued.new_count, queued.learning_count, queued.review_count)


def _changed(changes: Any, handler: Any) -> None:
    import aqt

    undone, facts.undone = time.monotonic() - facts.undone < 1, 0.0
    if handler is aqt.mw.reviewer or handler is aqt.mw.deckBrowser:
        return
    if changes.study_queues or changes.deck:
        facts.same = False
        facts.settled = facts.settled if undone else 0.0
    if changes.deck and not undone:
        facts.tops = facts.deck = None


def _anything(*_args: Any) -> None:
    facts.same, facts.tops, facts.deck, facts.settled = False, None, None, 0.0


def _undone(out: Any) -> None:
    from aqt.utils import tr

    if out.operation != tr.actions_answer_card() or not facts.given:
        return _anything()
    did, kind = facts.given.pop()  # in the review it was given in: that card counts again, the decks are as they were
    facts.answers[did][kind] -= 1
    facts.same, facts.left, facts.undone = False, None, time.monotonic()


def _collection(*_args: Any) -> None:
    facts.forget()


def install() -> None:
    from aqt import gui_hooks

    gui_hooks.state_will_change.append(_state)
    gui_hooks.reviewer_did_answer_card.append(_answered)
    gui_hooks.reviewer_will_end.append(_review_left)
    gui_hooks.operation_did_execute.append(_changed)
    gui_hooks.state_did_undo.append(_undone)
    gui_hooks.sync_did_finish.append(_anything)
    gui_hooks.collection_did_load.append(_collection)
