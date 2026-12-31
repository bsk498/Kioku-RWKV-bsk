"""What is under Study Now on a deck's page, from the top: the time to finish that Remaining Time puts there, the small
buttons (capsules.py), what other add-ons put there, and the heat map, which is as high as all of the others together.
So everything to tap is in view without scrolling, on an upright phone.

Each of them adds itself to the end of Anki's counts, in the order Anki asks them; `arrange` puts them into this one
once all have (pagelook.py). They are still parts of what inplace.py takes note of, and go into the open page alike.

The time to finish isn't on the page that is shown at the tap (deckscreen.py): the add-on asks the collection for it,
and what RWKV expects you to recall is there later still. Its room is there from the first frame on, so that nothing
under it moves: a sentence like it, unseen, which takes as many lines as it will at this width and Text Size.
"""

from __future__ import annotations

from typing import Any

from ..core import guard
from . import deckread, heatmap, inplace
from .pageparts import pieces

TIME = '<div id="rt-rwkv-finish">'  # the add-on's (addons/rt_rwkv/bar.py)
SECONDS = 10  # a card, about: "42m" and "1h 42m" can differ by a line


def arrange(content: Any, buttons: str) -> bool:
    """`content`: the page as Anki is about to send it; `buttons`: the row of them, "" for none. False: the page isn't
    as Anki's own code makes it, and is left as it is."""
    drawn, counts = inplace.view.content, inplace.view.table
    table = str(getattr(drawn, "table", ""))
    if not counts or not table.startswith(counts) or table not in content.body:
        return False
    time, heat, others = _apart(table[len(counts) :])
    drawn.table = counts + _finish(time) + buttons + others + heat
    content.body = content.body.replace(table, drawn.table, 1)
    return True


def _apart(under: str) -> tuple[str, str, str]:
    """(the time to finish, the heat map, all the rest)"""
    heat = time = ""
    at = under.find(heatmap.START)
    if at >= 0:
        end = under.index(heatmap.END, at) + len(heatmap.END)
        heat, under = under[at:end], under[:at] + under[end:]
    for piece in pieces(under) or ():  # (none where an add-on has put loose text there: that stays together)
        if piece.startswith(TIME):
            time, under = piece, under.replace(piece, "", 1)
    return time, heat, under


# --- the time to finish -------------------------------------------------------------------------------------


def _finish(time: str) -> str:
    """The sentence, and under it the unseen one, where more is to come."""
    if not time and not inplace.view.early:
        return ""
    unseen = _to_come(time)
    room = f'<div class="kc-room" aria-hidden="true">{unseen}</div>' if unseen else ""
    return f'<div class="kc-finish">{room}{time}</div>' if room or time else ""


@guard.safe("")
def _to_come(time: str) -> str:
    """The sentence as it will be: this one with what RWKV expects, or before there is one (""), one for so many cards.
    "": it is all there, or won't be: the add-on is off, or doesn't show it."""
    from ..rwkv.rwkvprefs import remaining_time

    addon, queued = remaining_time(), deckread.known("queued")
    conf = addon.config.get() if addon is not None else {}
    if queued is None or not conf.get("overview_estimate"):
        return ""
    cards = queued.new_count + queued.learning_count + queued.review_count
    reviews = queued.review_count or getattr(queued, "rwkv_waiting_review_count", 0)
    short, full = (addon.bar.overview_html(SECONDS * cards, r, conf["clock_24h"]) for r in (None, 0.88))
    if not time:
        return full if reviews else short
    if not reviews or time.count("<span") >= full.count("<span"):
        return ""
    end = "</div>"
    more = full[len(short) - len(end) : -len(end)]
    return time[len(TIME) : -len(end)].removesuffix(end) + more + end
