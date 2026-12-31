"""-138: Browse goes on answering while it looks for cards (browseopen.py): searches that are typed, tapped in the sidebar or
given by a sort, and Cards and Notes. What a newer search, a closed window or a wrong word does to one that runs, what asks
something of the list right after a search, add-ons' two hooks, the rows that are chosen meanwhile, and the line that says it
is still looking (looking.py). Anki's own Browse on its engine.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_browsesearch.py
"""
import os
import sys

os.environ["UI39_SCREEN"], os.environ["UI39_SAFE"] = "393x852", "59,34"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import browse138 as rig  # noqa: E402
from browse138 import SEARCHED, Beat, cards, check, col, custom, opened, settle, shut, slow, tap_row  # noqa: E402

import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.browser.sidebar.item import SidebarItemType  # noqa: E402

from kioku.custom.browse import browseopen, listsort  # noqa: E402

LONG, WAIT = 0.4, 600  # s a search takes, ms until it is surely done


def found(search, column="noteFld", back=False, notes=False):
    find = col.find_notes if notes else col.find_cards
    return list(find(search, col.get_browser_column(column), back))


def typed(b, text):
    b._line_edit().setText(text)
    b.onSearchActivated()


def ordered(b, search):
    """What Anki finds, in the order the list says it has."""
    st = b.table._state
    return found(search, st.sort_column or "noteCrt", st.sort_backwards, st.is_notes_mode())


def searches(b, name, do, want, notes=False):
    """do() looks in the background, the list being the old one until then."""
    old = cards(b)
    SEARCHED.clear()
    slow[0] = LONG
    with Beat() as beat:
        do()
        settle(100)
        meanwhile, waits = cards(b) == old, browseopen.waits(b)
        settle(WAIT)
    slow[0] = 0
    want = want()
    check(f"{name}: nothing stands still", beat.worst < 200 and not any(main for _s, main, _n in SEARCHED), (beat.worst, SEARCHED))
    check("...the old list stays until the cards are found", meanwhile and waits, (meanwhile, waits))
    check("...then they are there, in their order, after one search", cards(b) == want and len(SEARCHED) == 1 and not browseopen.waits(b)
          and b.table.is_notes_mode() == notes, (len(cards(b)), len(want), cards(b)[:3], want[:3], SEARCHED))


b = opened()
b.search_for("deck:Rivers")
settle(200)
listsort.sort_by(b, "cardDue")
settle(200)
listsort.sort_by(b, "noteFld")
settle(200)

# --- each kind of search ---------------------------------------------------------------------------------------------
searches(b, "typed", lambda: typed(b, "card*01*"), lambda: ordered(b, "card*01*"))
check("...and the title counts them", f"of {len(cards(b))}" in b.windowTitle(), b.windowTitle())
side = b.sidebar
side.refresh()
settle(500)


def item(kind, name):
    todo = [side.model().root] if hasattr(side.model(), "root") else [side.root]
    while todo:
        at = todo.pop()
        if at.item_type == kind and at.name == name:
            return at
        todo += at.children
    raise LookupError(name)


searches(b, "a deck tapped in the sidebar", lambda: side.update_search(item(SidebarItemType.DECK, "Mountains").search_node), lambda: ordered(b, "deck:Mountains"))
b.search_for("deck:Rivers")
settle(200)
searches(b, "sorted by another column", lambda: listsort.sort_by(b, "cardDue"), lambda: ordered(b, "deck:Rivers"))
view, head = b.form.tableView, b.form.tableView.horizontalHeader()
at = b.table._model.active_column_index("noteFld")
searches(b, "...by a tap on Anki's own header", lambda: b.table._on_sort_column_changed(at, rig.Qt.SortOrder.AscendingOrder), lambda: ordered(b, "deck:Rivers"))
searches(b, "Notes", b._switch.click, lambda: ordered(b, "deck:Rivers"), notes=True)
check("...which stay", col.get_config_bool(aqt.browser.table.table.Config.Bool.BROWSER_TABLE_SHOW_NOTES_MODE))
searches(b, "back to Cards", dict((r[0], r[1]) for r in listsort.modes(b))["Show Cards"], lambda: ordered(b, "deck:Rivers"))
check("each with its own columns in its rows", len(b.table._model.get_row(b.table._model.index(0, 0)).cells) == len(b.table._state.active_columns))

# --- one after another ------------------------------------------------------------------------------------------------
slow[0] = LONG
SEARCHED.clear()
typed(b, "deck:Mountains")
settle(100)
typed(b, "card*02*")
settle(2 * WAIT)
check("a newer search drops the older", cards(b) == found("card*02*") and b._line_edit().text() == "card*02*", (len(cards(b)), SEARCHED))
resets = []
b.table._model.modelReset.connect(lambda: resets.append(len(cards(b))))
SEARCHED.clear()
for text in ("deck:Mountains", "card*03*", "card*04*"):
    b.search_for(text)  # (typed at once, all three would be the last one: Anki reads the field 10 ms later)
settle(2 * WAIT)
check("...before its turn it isn't run at all", [s[0] for s in SEARCHED] == ["card*04*"] and resets == [len(found("card*04*"))], (SEARCHED, resets))
b.search_for("deck:Rivers")
settle(WAIT)
listsort.sort_by(b, "cardDue")
back = b.table._state.sort_backwards
settle(50)
listsort.sort_by(b, "cardDue")
settle(2 * WAIT)
check("turned round while it is sorted: the last order", b.table._state.sort_backwards != back and cards(b) == found("deck:Rivers", "cardDue", not back),
      (back, cards(b)[:3], found("deck:Rivers", "cardDue", not back)[:3]))
listsort.sort_by(b, "noteFld")
settle(WAIT)
b._switch.click()
settle(50)
typed(b, "deck:Mountains")
settle(2 * WAIT)
check("a search while Notes are looked for: its notes", b.table.is_notes_mode() and cards(b) == ordered(b, "deck:Mountains"),
      (b.table.is_notes_mode(), len(cards(b))))
b._switch.click()
settle(50)
rows = listsort.modes(b)
b._switch.click()
settle(2 * WAIT)
check("Cards, and Notes again at once: Notes", rows[0][2] and b.table.is_notes_mode() and b._switch.isChecked() and len(cards(b)) == 20, (rows, b.table.is_notes_mode()))
b._switch.click()
typed(b, "deck:Rivers")
settle(2 * WAIT)
check("...and Cards with a search right after", not b.table.is_notes_mode() and cards(b) == found("deck:Rivers"), (b.table.is_notes_mode(), len(cards(b))))

# --- wrong ones -------------------------------------------------------------------------------------------------------
ids = found("deck:Rivers")
b.table.select_single_card(ids[7])
settle(50)
rig.warned.clear()
typed(b, "deck:(")
settle(100)
check("a search that is no search, typed: Anki's message, and nothing is looked for", len(rig.warned) == 1 and not browseopen.waits(b), rig.warned)
rig.warned.clear()
b.search_for("deck:(")
settle(WAIT)
check("...given by something else: Anki's message too, once", len(rig.warned) == 1 and not browseopen.waits(b), rig.warned)
check("...and the list and its card stay", cards(b) == ids and b.table.get_single_selected_card().id == ids[7], (len(cards(b)), rig.chosen(b)))
rig.warned.clear()
b.search_for("deck:(")
settle(50)
b.search_for("deck:Rivers")
settle(2 * WAIT)
check("...none for one that a newer search has dropped", not rig.warned and cards(b) == ids and not browseopen.waits(b), rig.warned)
b.search_for("deck:(")
settle(WAIT)
b._switch.click()
settle(WAIT)
check("...Notes with it: Anki's error, and Cards again", len(rig.failed) == 1 and not b.table.is_notes_mode() and not b._switch.isChecked(),
      (rig.failed, b.table.is_notes_mode(), b._switch.isChecked()))
b.search_for("deck:Rivers")
settle(WAIT)

# --- what is asked of the list right after a search ---------------------------------------------------------------------
reads = []
read = browseopen.Behind.read
browseopen.Behind.read = lambda self, name, *a, **k: (reads.append(name), read(self, name, *a, **k))[1]
b.search_for("deck:Rivers")
b.table.select_single_card(ids[333])
settle(WAIT)
check("a card to be chosen right after a search: it is, in sight, and nothing stood still", b.card is not None and b.card.id == ids[333] and rig.chosen(b) == [333]
      and view.visualRect(view.currentIndex()).y() >= 0 and not reads and b.editor.note.id == b.card.nid, (rig.chosen(b), reads))
aqt.dialogs.open("Browser", rig.mw, card=col.get_card(ids[2]))
settle(WAIT)
check("Browse opened again for a card", b.card is not None and b.card.id == ids[2], b.card and b.card.id)
b.search_for("deck:Mountains")
b.table.select_all()
settle(WAIT)
check("all to be chosen right after a search: all that are found", len(rig.chosen(b)) == 40 == b.table.len_selection(), (len(rig.chosen(b)), b.table.len_selection()))
b.search_for("deck:Mountains")
b.table.invert_selection()
settle(WAIT)
check("...or none", not rig.chosen(b), len(rig.chosen(b)))
b.table.select_single_card(found("deck:Mountains")[4])
settle(50)
b.selectNotes()
settle(WAIT)
check("Anki's Select Notes: both cards of the note, both chosen", len(cards(b)) == 2 and len(rig.chosen(b)) == 2, (len(cards(b)), rig.chosen(b)))
told = []
b.editor.web.setFocus = lambda: told.append(b.editor.note and b.editor.note.fields[0])
b.search_for('"front:card 0077"')
b.onNote()
settle(WAIT)
check("Find Duplicates: into the note that was looked for", told == ["card 0077"], told)
check("...none of these stood still for it", not reads, reads)
SEARCHED.clear()
b.search_for("deck:Mountains")
n, picked = b.table.len(), b.table.get_current_card()
check("the number of cards right after a search: the new one, as Anki has it", n == 40 and picked is not None and len(SEARCHED) == 1 and reads == ["len"]
      and not browseopen.waits(b), (n, SEARCHED, reads))
settle(WAIT)
check("...and nothing is looked for again", len(SEARCHED) == 1, SEARCHED)
b.search_for("deck:nowhere")
check("...none for none", b.table.len() == 0)
settle(WAIT)
check("nothing found: an empty list, and the title says so", b.table.len() == 0 and "0 of 0" in b.windowTitle() and b._kc_parts.said.text() == "No Results", b.windowTitle())
reads.clear()
for do in (lambda: typed(b, "deck:Rivers"), lambda: listsort.sort_by(b, "cardDue"), lambda: listsort.sort_by(b, "noteFld"), b._switch.click, b._switch.click,
           lambda: side.update_search(item(SidebarItemType.DECK, "Mountains").search_node), lambda: b.search_for("deck:Rivers")):
    do()
    settle(WAIT)
check("nothing of Anki's or the kit's own asks so", not reads, reads)

# --- add-ons ----------------------------------------------------------------------------------------------------------
heard = []


def will(context):
    heard.append(("will", context.search, context.browser.table._model._state.is_notes_mode()))
    context.addon_metadata["mine"] = 5
    if context.search == "odd ones":
        context.search = "deck:Rivers card*1"
    if context.search == "mine":
        context.ids = ids[10:15]
    if context.search == "broken":
        raise ValueError("an add-on's own")


def did(context):
    heard.append(("did", context.search, context.addon_metadata, len(context.ids)))
    if context.search == "deck:Mountains":
        context.ids = list(context.ids)[:6]


def changed(_browser):
    heard.append(("row",))


gui_hooks.browser_will_search.append(will)
gui_hooks.browser_did_search.append(did)
gui_hooks.browser_did_change_row.append(changed)
b.search_for("odd ones")
settle(WAIT)
want = found("deck:Rivers card*1")
check("an add-on that changes the search: the cards of its own, one call of each hook, the row last", cards(b) == want and len(want) < 600
      and [h[0] for h in heard if h[0] != "row"] == ["will", "did"] and heard[1] == ("did", "deck:Rivers card*1", {"mine": 5}, len(want)) and heard[-1] == ("row",), heard)
heard.clear()
SEARCHED.clear()
b.search_for("mine")
check("...that brings the cards: there at once, nothing is looked for", cards(b) == ids[10:15] and not SEARCHED and [h[0] for h in heard][:2] == ["will", "did"], (cards(b), heard))
settle(WAIT)
heard.clear()
b.search_for("deck:Mountains")
settle(WAIT)
check("...that takes some away once they are found: without them", len(cards(b)) == 6, len(cards(b)))
rig.warned.clear()
b.search_for("broken")
check("...that fails: Anki says so, and the list stays", rig.warned == ["an add-on's own"] and len(cards(b)) == 6 and not browseopen.waits(b), rig.warned)
gui_hooks.browser_will_search.append(will)  # (Anki takes one out that raised)
b.search_for("deck:Rivers")
settle(WAIT)
heard.clear()
b._switch.click()
settle(WAIT)
check("Cards and Notes: both hooks once, for the notes", [h[0] for h in heard if h[0] != "row"] == ["will", "did"] and heard[0][2] is True, heard)
b._switch.click()
settle(WAIT)
hook = gui_hooks.browser_will_search
check("Anki's hook is in its place again", type(hook).__name__ == "_BrowserWillSearchHook", hook)
for h, f in ((gui_hooks.browser_will_search, will), (gui_hooks.browser_did_search, did), (gui_hooks.browser_did_change_row, changed)):
    h.remove(f)

# --- rows meanwhile ---------------------------------------------------------------------------------------------------
b.search_for("deck:Rivers")
settle(WAIT)
b.table.select_single_card(ids[41])
settle(50)
b.search_for("card*2*")
settle(WAIT)
now = found("card*2*")
check("a card chosen before stays chosen if it is found again", ids[41] in now and b.card.id == ids[41] and rig.chosen(b) == [now.index(ids[41])], (b.card and b.card.id, rig.chosen(b)))
b.search_for("deck:Rivers")
settle(WAIT)
b.search_for("card*2*")
settle(80)
asked, get_card = [], col.get_card
col.get_card = lambda card: (asked.append(browseopen.waits(b)), get_card(card))[1]
with Beat() as beat:
    tap_row(b, 240)
early = rig.chosen(b), browseopen.waits(b)
settle(WAIT)
del col.get_card
check("a row of the old list tapped meanwhile: marked at once, with nothing standing still", early == ([240], True) and beat.worst < 200, (early, beat.worst))
check("...the engine, busy with the search, isn't asked for its card until then", asked and not any(asked), asked)
check("...and it is that card that opens", ids[240] in now and b.card.id == ids[240] and b.editor.note.id == b.card.nid, (b.card.id, ids[240]))
b.search_for("deck:Rivers")
settle(WAIT)
b.search_for("deck:(")
settle(80)
tap_row(b, 3)
settle(WAIT)
check("...with a search that fails: that card too", b.card.id == ids[3] and b.editor.note.id == b.card.nid, (b.card.id, ids[3]))
b.search_for("deck:Rivers")
settle(80)
b.onReset()
settle(WAIT)
check("the list made anew meanwhile (an undo, a sync): the search still ends", cards(b) == ids and not browseopen.waits(b), len(cards(b)))
b.search_for("card*2*")
settle(50)
col.remove_notes([col.get_card(now[0]).nid])
gone = col.undo()
settle(WAIT)
check("...and after something else that needed the engine", len(cards(b)) in (len(now), len(now) - 2), (len(cards(b)), len(now), gone.operation))

# --- a search that needs RWKV's values --------------------------------------------------------------------------------------
from aqt import rwkv_scheduler  # noqa: E402


class Ready:
    READY = "ready"


prepared = []


def prepare(_mw, search):
    rig.time.sleep(0.2)
    prepared.append((search, len(SEARCHED)))
    return Ready.READY


keep = {name: getattr(rwkv_scheduler, name) for name in ("search_needs_rwkv_scores", "prepare_browser_retrievability_scores", "RwkvStatsPreparationStatus")}
rwkv_scheduler.search_needs_rwkv_scores = lambda _mw, search: "Mountains" in search
rwkv_scheduler.prepare_browser_retrievability_scores, rwkv_scheduler.RwkvStatsPreparationStatus = prepare, Ready
b.search_for("deck:Rivers")
settle(WAIT)
SEARCHED.clear()
b.search_for("deck:Mountains")
settle(2 * WAIT)
check("they are prepared first, as ever, then it looks in the background", prepared == [("deck:Mountains", 0)] and SEARCHED == [("deck:Mountains", False, 40)]
      and len(cards(b)) == 40, (prepared, SEARCHED, len(cards(b))))
SEARCHED.clear()
b.search_for("deck:Rivers")
settle(50)
b.search_for("deck:Mountains")
settle(500)
between = len(cards(b))
settle(2 * WAIT)
check("asked for while another search runs: that one is dropped", between == 40 and len(cards(b)) == 40 and prepared[-1][0] == "deck:Mountains",
      (between, len(cards(b)), SEARCHED))
for name, plain in keep.items():
    setattr(rwkv_scheduler, name, plain)

# --- the sign ---------------------------------------------------------------------------------------------------------
sign = b._kc_behind.sign
slow[0] = 0.7
b.search_for("deck:Mountains")
settle(100)
early = sign.isVisible()
settle(350)
seen = sign.isVisible(), sign.geometry(), sign.moves.state() == sign.moves.State.Running
settle(600)
check("a long search: after a moment a thin line over the list, which moves", not early and seen[0] and seen[1].height() == 2 and seen[1].width() == view.viewport().width()
      and seen[2], (early, seen))
check("...and goes with the search's end", not sign.isVisible() and not browseopen.waits(b) and sign.moves.state() == sign.moves.State.Stopped)
came = []
come = sign.come
sign.timer.timeout.disconnect()
sign.timer.timeout.connect(lambda: came.append(1))
slow[0] = 0.05
b.search_for("deck:Rivers")
settle(500)
check("a quick one: none", not came and not sign.timer.isActive())
sys.modules["kioku.custom.browse.looking"]._still = lambda: True
come()
check("with Reduce Motion it stands still", sign.at is None and sign.moves.state() == sign.moves.State.Stopped and sign.isVisible())
sign.gone()

# --- closed, off --------------------------------------------------------------------------------------------------------
slow[0] = LONG
b.search_for("deck:Mountains")
settle(80)
shut(b)
settle(WAIT)
check("closed meanwhile: nothing more happens", not [x for x in rig.ui39.LOG.getvalue().splitlines() if x.startswith("ERROR") and "toast" not in x])
b = opened(0, search=("deck:Mountains",))
settle(80)
check("opened with a search: there at once, with no empty fields", b.isVisible() and browseopen.waits(b) and not b.form.fieldsArea.isVisible(), browseopen.waits(b))
settle(WAIT)
check("...then its cards", len(cards(b)) == 40 and b.form.fieldsArea.isVisible(), len(cards(b)))
shut(b)

# --- each way into Browse ------------------------------------------------------------------------------------------------
from kioku.custom.decks import heatmap  # noqa: E402

asks = []
reads_too = browseopen.Behind.read
browseopen.Behind.read = lambda self, name, *a, **k: (asks.append(name), reads_too(self, name, *a, **k))[1]


def statistics():
    """As aqt/stats.py does it: opened, and then its own search."""
    aqt.dialogs.open("Browser", rig.mw).search_for("prop:due=0 deck:current")


third = col.get_card(ids[333])
for name, way, want in (
    ("the heat map's Show Cards", lambda: heatmap._show("due:0", type("Overview", (), {})()), "prop:due=0 deck:current"),
    ("Remaining Time", lambda: aqt.dialogs.open("Browser", rig.mw, search=(f"cid:{third.id}",)), f"cid:{third.id}"),
    ("Statistics", statistics, "prop:due=0 deck:current"),
    ("Edit's Browse, for a card", lambda: aqt.dialogs.open("Browser", rig.mw, card=third), "deck:current"),
    ("the tab", lambda: aqt.dialogs.open("Browser", rig.mw), "deck:current"),
):
    SEARCHED.clear()
    asks.clear()
    aqt.dialogs._dialogs["Browser"][1] = None
    slow[0] = LONG
    with Beat() as beat:
        way()
        b = aqt.dialogs._dialogs["Browser"][1]
        rig.anki_browse.current_window = aqt.utils.current_window = lambda b=b: b
        settle(2 * WAIT)
    slow[0] = 0
    want = found(want)
    head = b._kc_line.text.text()
    check(f"Browse from {name}: nothing stands still", beat.worst < 300 and SEARCHED and not any(main for _s, main, _n in SEARCHED) and not asks, (beat.worst, SEARCHED, asks))
    check("...and the head counts them", cards(b) == want and head.startswith(f"{len(want)} card") and (name[:4] != "Edit" or b.card.id == third.id), (head, len(want), len(cards(b))))
    shut(b)
browseopen.Behind.read = reads_too
custom.config.save({"browse_behind": False})
b = opened(WAIT)
SEARCHED.clear()
b.search_for("deck:Mountains")
check("turned off: Anki's own search", len(cards(b)) == 40 and SEARCHED == [("deck:Mountains", True, 40)] and getattr(b, "_kc_behind", None) is None, SEARCHED)
shut(b)
custom.config.save({"browse_behind": True})
rig.end()
