"""-97: the deck list and a deck's page at once, then kept up to date in place (inplace.py): what Anki draws is put
into the page that is there, part by part, and the page comes out as one loaded afresh; a page is on its way at the
tap, with nothing asked of the collection. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright (WebKit, else Chromium).

    python3 t97.py
"""
import asyncio
import inspect
import json
import os
import re
import sys
import traceback
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import screens84 as scr  # noqa: E402
import pages45  # noqa: E402

import aqt  # noqa: E402
import aqt.deckbrowser  # noqa: E402
import aqt.main  # noqa: E402
import aqt.operations  # noqa: E402
import aqt.overview  # noqa: E402
import aqt.rwkv_scheduler  # noqa: E402
import aqt.webview  # noqa: E402
from anki._backend import RustBackend  # noqa: E402
from anki.cards import Card  # noqa: E402
from aqt import gui_hooks  # noqa: E402

from kioku import custom  # noqa: E402
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import deckfacts, deckscreen, inplace, listscreen, pagelook  # noqa: E402
from kioku.custom.decks.deckfacts import facts  # noqa: E402
from kioku.custom.decks.pageparts import pieces  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else str(detail)[:1500], flush=True)
    if not ok:
        FAILS.append(name)


# --- the engine: the fork's calls by name on the stock one; what is asked of it, and from where ---------------
def table(path):
    out, name = {}, None
    for line in open(path):
        m = re.match(r"\s+def (\w+)_raw\(", line)
        name = m[1] if m else name
        m = re.search(r"_run_command\((\d+), (\d+)", line)
        if m and name:
            out[name] = (int(m[1]), int(m[2]))
    return out


import anki._backend_generated  # noqa: E402

FORK = table(anki._backend_generated.__file__)
STOCK = table(os.path.join(paths.REAL, "wheel", "anki", "_backend_generated.py"))
NAMES, ASKED, BACK = {v: k for k, v in FORK.items()}, [], [False]
FREE = {"translate_string", "format_timespan"}  # (need no collection: they never wait for RWKV)
run_command = RustBackend._run_command


def by_name(self, service, method, data):
    name = NAMES.get((service, method))
    if not BACK[0] and name not in FREE:
        ASKED.append(name)
        if os.environ.get("WHO") == name:
            traceback.print_stack(limit=9)
    to = STOCK.get(name)
    return run_command(self, *to, data) if to else b""


# --- Anki's two screens over a web view that keeps what it is sent ------------------------------------------------
class Web(aqt.webview.AnkiWebView):
    title = "main webview"

    def __init__(self) -> None:  # noqa: D107 (no Qt widget)
        self.loads, self.did, self._domDone, self._pendingActions = [], [], True, []
        self.slow, self.waiting = False, []  # a page that takes its time; who waits for a script in it

    bundledCSS, bundledScript, standard_css = pages45.Capture.bundledCSS, pages45.Capture.bundledScript, pages45.Capture.standard_css

    def _queueAction(self, name, *args):  # noqa: N802
        if name == "setHtml":
            aqt.webview.AnkiWebView._setHtml(self, *args)
            self.loads.append(args[0])
            self.did.append(("load", args[0]))
            self._domDone = not self.slow
        elif name == "eval":
            self.did.append(("eval", args[0]))
            if len(args) > 1 and args[1]:
                self.waiting.append(args[1])

    def eval(self, js):  # noqa: A003
        self.did.append(("eval", js))

    def __getattribute__(self, name):
        if name in ("show", "setFocus", "set_bridge_command", "set_open_links_externally", "adjustHeightToFit", "setFixedHeight"):
            return lambda *a, **k: None
        return super().__getattribute__(name)


class Bottom:
    """The bottom bar's web view, shut on these screens: nothing is drawn in it."""

    _kc_drawn = _kc_closed_bar = True

    def height(self) -> int:
        return 0

    def __getattr__(self, name):
        return lambda *a, **k: None


OPS = []  # Anki's queries, done when told
WAITS = types.SimpleNamespace(scopes=(), busy=False)


def finish():
    while OPS:
        op = OPS.pop(0)
        BACK[0] = True
        try:
            got = op._op(aqt.mw.col)
        finally:
            BACK[0] = False
        op._success(got)


def setup(settings=None, night=False):
    env = scr.Screens(night, {"ios_pages": True, **(settings or {})}).env
    mw = env.mw
    RustBackend._run_command = by_name
    aqt.webview.QWebEngineView.load = lambda self, url: None
    aqt.operations.QueryOp.run_in_background = lambda self: OPS.append(self)
    sent = []
    mw.web, mw.bottomWeb, mw.baseHTML = Web(), Bottom(), lambda: ""
    mw.mediaServer = types.SimpleNamespace(set_page_html=lambda i, html, context: sent.append(html))
    mw.sent, mw.toolbar, mw.serverURL = sent, types.SimpleNamespace(redraw=lambda: None), lambda: "http://127.0.0.1/"
    mw.setStateShortcuts, mw.button = lambda *_a: None, aqt.main.AnkiQt.button.__get__(mw)
    mw.reviewer = types.SimpleNamespace(run_deck_count_refresh=lambda fn: mw.passes.append(fn), card=None, _v3=None)
    mw.passes = []
    mw._selectedDeck = aqt.main.AnkiQt._selectedDeck.__get__(mw)
    mw.progress.single_shot = lambda ms, fn, *a: None
    mw.deckBrowser, mw.overview = aqt.deckbrowser.DeckBrowser(mw), aqt.overview.Overview(mw)
    rwkv = aqt.rwkv_scheduler
    rwkv.clear_deck_browser_rwkv_count_scores = lambda _mw: None
    rwkv.deck_browser_rwkv_count_scope_ids = lambda _mw, _tree: tuple(WAITS.scopes)
    rwkv.prepare_current_deck_review_queue_scores = lambda _mw, reason="": not WAITS.busy
    rwkv.rwkv_state_cache_loading = lambda _mw: False
    rwkv.request_rwkv_state_cache_recovery = lambda *_a, **_k: None
    pagelook._phone = lambda: True
    inplace.view.off, inplace.view.lost, inplace.view.no_heat, deckscreen._Screen.pending = set(), {}, 0, -1
    facts.forget()
    inplace.forget()
    return mw


mw = setup()
col = mw.col
DECKS = ["Anatomy", "Medicine", "Medicine::Cardiology", "Medicine::Renal", "Surgery", "Zebra"]
IDS = {}


def cards(name, n):
    did = IDS[name] = col.decks.id(name)
    for i in range(n):
        note = col.new_note(col.models.by_name("Basic"))
        note["Front"], note["Back"] = f"{name} {i}", "x"
        col.add_note(note, did)


for i, name in enumerate(DECKS):
    cards(name, 3 + i)
col.decks.set_current(IDS["Medicine::Cardiology"])


def unfold(tree):
    for node in tree.children:
        node.collapsed = False
        unfold(node)


for name in DECKS:
    deck = col.decks.get(IDS[name])
    deck["collapsed"] = deck["browserCollapsed"] = False
    col.decks.save(deck)


def setting(**values):
    aqt.mw.pm.meta[custom.config.KEY] = {**aqt.mw.pm.meta[custom.config.KEY], **values}


def go(state, old=None):
    """moveToState, as far as these screens go."""
    old = old or mw.state
    if old == "review" != state:
        deckfacts._review_left()
        mw.reviewer.card = None
    mw.state = state
    deckfacts._state(state, old)
    listscreen._left(state, old)
    pagelook_way(state, old)
    if state == "review":
        mw.web.setHtml("<html><body>a card</body></html>")
    elif state == "deckBrowser":
        mw.deckBrowser.show()
    elif state == "overview" and mw._selectedDeck():
        mw.overview.show()


from kioku.custom.bars import pagemoves, tabbar  # noqa: E402

pagelook_way = pagemoves._state_will_change


def counts(web_page):
    rows = re.findall(r"id=\"deck-(\d+)-(new|learn|review)-count\" class=\"[^\"]*\"(?: title=\"[^\"]*\")?>([^<]*)<", web_page)
    out = {}
    for did, _kind, n in rows:
        out.setdefault(int(did), []).append(n)
    return out


def table_of(page):
    return [re.sub(r"<[^>]*>|\s", "", c) for c in re.findall(r"<span class=(?:new|learn|review)-count>([^<]*)<", page)]


# --- pieces -----------------------------------------------------------------------------------------------------------
check("a stretch of HTML in its outermost elements", pieces('\n<br>\n<div a="1">x<b>y</b><br></div>\n<p>z</p><img src="a>b"> ')
      == ("<br>", '<div a="1">x<b>y</b><br></div>', "<p>z</p>", '<img src="a>b">'))
check("... a script in one keeps its < and >", pieces("<script>if (a<b && c>d) { e('</div'); }</script><i>1</i>")
      == ("<script>if (a<b && c>d) { e('</div'); }</script>", "<i>1</i>"), pieces("<script>if (a<b && c>d) { e('</div'); }</script><i>1</i>"))
check("... loose words, or an element left open: no pieces", pieces("<b>a</b> and <i>b</i>") is None
      and pieces("<div><b>a</b>") is None and pieces("&nbsp;<b>a</b>") is None and pieces("") == ())

# --- the list ------------------------------------------------------------------------------------------------------------
PAGES = []  # (name, first document, scripts sent since, the document it should match)


def live():
    """What the main web view was sent: its last document and the scripts after it."""
    at = max(i for i, (kind, _d) in enumerate(mw.web.did) if kind == "load")
    return mw.web.did[at][1], [d for _k, d in mw.web.did[at + 1:]]


def compare(name):
    PAGES.append((name, *live(), mw.sent[-1]))


go("deckBrowser", "startup")
check("the first list waits for Anki's counts: nothing is known yet", not mw.web.loads and len(OPS) == 1)
finish()
first = mw.web.loads[-1]
check("... then it is loaded", len(mw.web.loads) == 1 and counts(first)[IDS["Zebra"]] == ["8", "0", "0"], counts(first))
check("its capsules are in the page", '<div class="kc-actions kc-small"><a href="#" data-kc="create">' in first)
mw.deckBrowser.refresh()
finish()
check("drawn again with nothing changed: nothing is loaded or changed", len(mw.web.loads) == 1
      and [js.split("})(")[-1] for js in live()[1]] == ['{"page": %d});' % inplace.view.shown.number] and 'removeProperty("opacity")' in live()[1][0], live()[1])


def answer(name, n=1):
    was = col.decks.get_current_id()
    col.decks.set_current(IDS[name])
    for _ in range(n):
        queued = col.sched.get_queued_cards()
        card = Card(col, backend_card=queued.cards[0].card)
        card.start_timer()
        col.sched.answerCard(card, 4)
    col.decks.set_current(was)


def redrawn(name, what, loads=False):
    n = len(mw.web.loads)
    what()
    mw.deckBrowser.refresh()
    finish()
    check(name + (": loaded" if loads else ": in place"), (len(mw.web.loads) > n) == loads, (len(mw.web.loads), n))
    compare(name)


redrawn("two counts changed", lambda: answer("Zebra", 2))
put = json.loads(live()[1][-1].rsplit(")(", 1)[1].rstrip(";\n )"))
check("... and only those are sent, with the line on today", [c[0].split("-", 2)[2] for c in put["counts"]] == ["new-count"] and "swap" not in put and "cut" not in put
      and [n for n, _x in put["under"]["set"]] == [0] and "studiedToday" in put["under"]["set"][0][1], put)
redrawn("a deck added", lambda: cards("Biology", 2))
redrawn("a deck renamed, to another place", lambda: col.decks.rename(col.decks.get(IDS["Biology"]), "Neurology"))
redrawn("a deck removed", lambda: col.decks.remove([IDS["Biology"]]))
redrawn("another deck current", lambda: col.decks.set_current(IDS["Surgery"]))
mw.deckBrowser._collapse = mw.deckBrowser._collapse
folded = len(mw.web.loads)
aqt.deckbrowser.set_deck_collapsed = lambda **k: types.SimpleNamespace(run_in_background=lambda initiator=None: None)
mw.deckBrowser._collapse(IDS["Medicine"])
check("a deck folded: its subdecks go, nothing is asked of the page or loaded", len(mw.web.loads) == folded and not OPS
      and IDS["Medicine::Renal"] not in counts(mw.sent[-1]))
compare("a deck folded")
mw.deckBrowser.refresh()  # (Anki counts again; the fold isn't saved here, as when the count began before it was)
mw.deckBrowser._collapse(IDS["Medicine"])
mw.deckBrowser._collapse(IDS["Medicine"])
finish()
check("folded while Anki counts: it stays folded", IDS["Medicine::Renal"] not in counts(mw.sent[-1]))
mw.deckBrowser.refresh()
finish()
compare("a deck unfolded")


# add-ons' parts under the rows
CAL = """<script src="data:text/javascript,window.calFile=(window.calFile||0)%%2B1"></script>
<div class="rh-container"><div id="cal-heatmap"></div><div class=streak>Streak %d days</div></div>
<script>(function(){var s=document.createElementNS("http://www.w3.org/2000/svg","svg");s.setAttribute("data-n",%d);
document.querySelector(".rh-container #cal-heatmap").appendChild(s);window.calRuns=(window.calRuns||0)+1;})();</script>"""
UNDER = {"cal": 0, "slot": "", "plain": ""}


def heatmap(_screen, content):
    where = "stats" if hasattr(content, "stats") else "table"
    text = UNDER["plain"] + (CAL % (UNDER["cal"], UNDER["cal"]) if UNDER["cal"] else "") + UNDER["slot"]
    setattr(content, where, getattr(content, where) + text)


gui_hooks.deck_browser_will_render_content.append(heatmap)
gui_hooks.overview_will_render_content.append(heatmap)
redrawn("a heatmap comes", lambda: UNDER.update(cal=3))
redrawn("the heatmap's figures change", lambda: UNDER.update(cal=4))
redrawn("an add-on's box after it", lambda: UNDER.update(slot='<div id="slot"><b>Start</b></div>'))
redrawn("the box changes, the heatmap stays", lambda: UNDER.update(slot='<div id="slot"><b>Stop</b></div>'))
redrawn("another add-on's part with a script, beside the heatmap that has run", lambda: UNDER.update(
    plain="<div><script>window.other=(window.other||0)+1;</script></div>"), loads=True)
redrawn("... gone again", lambda: UNDER.update(plain=""))
redrawn("no add-on's part", lambda: UNDER.update(plain="", cal=0, slot=""))
redrawn("a script on a page that had none", lambda: UNDER.update(plain="<div><script>window.other=(window.other||0)+1;</script></div>"))
redrawn("no add-on's part once more", lambda: UNDER.update(plain=""))
redrawn("... one that waits for the page to open", lambda: UNDER.update(
    plain="<div><script>document.addEventListener('DOMContentLoaded',function(){window.late=1;});</script></div>"), loads=True)
redrawn("the heatmap again", lambda: UNDER.update(plain="", cal=4, slot='<div id="slot"><b>Stop</b></div>'), loads=True)
redrawn("a deck never studied: the heatmap has figures and no calendar", lambda: UNDER.update(
    cal=0, slot="", plain='<div class="rh-container"><div class=streak>No activity data to show</div></div>'))
redrawn("a calendar that isn't drawn when its script runs again", lambda: UNDER.update(
    plain='<div class="rh-container"><div id="cal-heatmap"></div></div><script>window.nothing=1;</script>'))
PAGES[-1] = (*PAGES[-1][:3], "says heatmap")
redrawn("the heatmap once more", lambda: UNDER.update(plain="", cal=4), loads=True)
for figure, times in ((5, 1), (6, 2)):
    pages._hear((False, None), f"kcplace:heatmap:{inplace.view.shown.number}", mw.deckBrowser)
    redrawn(f"it wasn't drawn, said {times} times: its next one", lambda: UNDER.update(cal=figure), loads=times > 1)
inplace.view.no_heat = 0
# the calendar needs its file: changed again before that has come (Undo right after a return)
FILE_CAL = CAL.replace("data:text/javascript,window.calFile=(window.calFile||0)%%2B1", "http://kc.test/cal.js").replace(
    "(function(){", "(function(){calFileIsHere();")
redrawn("no calendar", lambda: UNDER.update(cal=0))
mw.deckBrowser._DeckBrowser__renderPage(None)
inplace.forget()
redrawn("... the page loaded", lambda: None, loads=True)
for figure in (1, 2):
    UNDER.update(plain=FILE_CAL % (figure, figure))
    mw.deckBrowser.refresh()
    finish()
check("the calendar changed twice in a row: in place", len(live()[1]) == 2 and "calFileIsHere" in live()[1][1], [len(js) for js in live()[1]])
compare("the calendar changed twice before its file had come")
redrawn("the heatmap once more", lambda: UNDER.update(plain="", cal=4, slot='<div id="slot"><b>Stop</b></div>'), loads=True)
redrawn("a setting that changes the page's look", lambda: setting(today_card=False), loads=True)


setting(today_card=True)
mw.deckBrowser.refresh()
finish()

# RWKV's counts
WAITS.scopes = (IDS["Medicine"], IDS["Zebra"])
mw.deckBrowser.refresh()
finish()
check("RWKV counts two decks: \"…\" in what Anki draws", counts(mw.sent[-1])[IDS["Zebra"]][2] == "…")
PAGES.append(("RWKV works the counts out: the numbers stay meanwhile", *live(), "kept"))
tree = mw.deckBrowser._render_data.tree
mw.deckBrowser._update_rwkv_deck_counts(IDS["Zebra"], tree)
check("its first count goes through Anki's own script", "unavailableTitles" in live()[1][-1])
mw.deckBrowser._finish_rwkv_count_refresh(mw.deckBrowser._rwkv_count_generation, clear_pending=True)
WAITS.scopes = ()
mw.deckBrowser.refresh()
finish()
compare("RWKV's counts are in, then Anki draws the list again")
check("... all counts are sent once more: Anki's script has written into the page since",
      len(json.loads(live()[1][-1].rsplit(")(", 1)[1].rstrip(";\n )")).get("counts", [])) >= 4 * 4)

# --- into a deck, and back -----------------------------------------------------------------------------------------------
zebra = IDS["Zebra"]
col.decks.set_current(zebra)
n = len(mw.web.loads)
ASKED.clear()
go("overview")
asked = [a for a in ASKED if a not in ("get_deck_legacy", "get_deck_names", "get_config_json", "get_current_deck")]
page = mw.web.loads[-1]
check("a deck tapped: its page is on its way before Anki has counted", len(mw.web.loads) == n + 1 and len(OPS) == 1, len(mw.web.loads) - n)
check("... with the counts of its row", table_of(page)[:3] == ["6", "0", "0"], table_of(page))
check("... Study Now, and no capsules yet", 'id="study"' in page and '<div class="kc-actions kc-small"></div>' in page)
check("... neither the queue nor the decks' counts are asked for", not [a for a in ASKED if "queue" in a or "tree" in a or "congrats" in a], ASKED)
ASKED.clear()
finish()
check("Anki's own drawing goes in place", len(mw.web.loads) == n + 1 and "kc-actions" in mw.sent[-1] and 'data-kc="opts"' in mw.sent[-1])
check("... and asks the collection nothing on the main thread", not ASKED, ASKED)
compare("a deck's page, Anki's drawing after the first")
answer("Zebra", 1)
mw.overview.refresh()
finish()
compare("a deck's page after a card was studied")
check("... in place", len(mw.web.loads) == n + 1)
WAITS.busy = True
mw.overview.refresh()
finish()
check("RWKV scores the deck: \"…\" in what Anki draws, the number stays on the page",
      table_of(mw.sent[-1])[2] == "…" and "\\u2026" in live()[1][-1], table_of(mw.sent[-1]))
WAITS.busy = False
mw.overview.refresh()
finish()
compare("a deck's page once RWKV is done")

n = len(mw.web.loads)
ASKED.clear()
go("deckBrowser")
page = mw.web.loads[-1]
check("back to the list: on its way at once, and nothing asked of the collection", len(mw.web.loads) == n + 1 and len(OPS) == 1 and not ASKED, ASKED)
HEAT = '<div class="rh-container">'  # (the kit's own styles name the class too)
check("... with all that was under the rows, the heatmap too: nothing was studied", facts.same and HEAT in page
      and 'id="slot"' in page and 'kc-small"><a ' in page, (facts.same, HEAT in page, 'id="slot"' in page, 'kc-small"><a ' in page))
finish()
compare("the list, Anki's drawing after the first")
check("... in place", len(mw.web.loads) == n + 1)


# a page that takes its time: Anki's drawing is there before it has been fetched
mw.web.slow = True
go("overview")
page = mw.web.loads[-1]
finish()
check("Anki's drawing ready before the page has come: the server keeps the page the change is for", mw.sent[-1] == page
      and len(mw.web.waiting) == 1 and mw.web.did[-1][0] == "eval", (mw.sent[-1] == page, len(mw.web.waiting)))
mw.web._domDone = True
mw.web.waiting.pop()(None)
check("... and has the finished one once the change is in", mw.sent[-1] != page and 'data-kc="opts"' in mw.sent[-1])
compare("a deck's page, the change waiting for it")
mw.web.slow = False
go("deckBrowser")
finish()
mw.web.slow = True
go("overview")
finish()
go("deckBrowser")  # (left before its page had come)
page = mw.sent[-1]
mw.web.waiting.pop(0)(None)
check("... one left before that: the next screen's page stays on the server", mw.sent[-1] == page and "decktd" in page)
mw.web.slow, mw.web._domDone = False, True
finish()
mw.web.waiting.clear()


# a review: what it did to the counts is known
class V3(types.SimpleNamespace):
    def counts(self):
        return self.kind, [self.queued_cards.new_count, self.queued_cards.learning_count, self.queued_cards.review_count]

    def top_card(self):
        return types.SimpleNamespace(card=types.SimpleNamespace(deck_id=self.deck))


def queue(new, learn, due, kind=0, deck=None):
    return V3(kind=kind, deck=deck or card_, queued_cards=types.SimpleNamespace(new_count=new, learning_count=learn, review_count=due))


def answer(did):
    """A card of that deck answered."""
    mw.reviewer._v3.deck = did
    deckfacts._answered(mw.reviewer, mw.reviewer.card, 3)


med, card_ = IDS["Medicine"], IDS["Medicine::Cardiology"]
was = {k: [int(x) for x in v[:3]] for k, v in counts(mw.sent[-1]).items()}
col.decks.set_current(card_)
go("overview")
finish()
go("review")
mw.reviewer._v3, mw.reviewer.card = queue(*was[card_]), types.SimpleNamespace(did=card_, odid=0)
answer(card_)
mw.reviewer._v3 = queue(was[card_][0] - 1, 1, 7)
n = len(mw.web.loads)
ASKED.clear()
go("deckBrowser")
now = counts(mw.web.loads[-1])
check("after a review the list has its deck as the answer bar had it", now[card_][:3] == [str(was[card_][0] - 1), "1", "7"], (was[card_], now[card_]))
check("... and the deck it is in lost and gained the same", [int(x) for x in now[med][:3]] == [was[med][0] - 1, was[med][1] + 1, was[med][2] + 7],
      (was[med], now[med]))
check("... the others as they were", all(now[k] == [str(x) for x in was[k]] for k in was if k not in (med, card_)))
check("... nothing asked of the collection", not ASKED, ASKED)
check("... the heatmap comes with Anki's own drawing, the capsules after it", HEAT not in mw.web.loads[-1]
      and '<div class="kc-actions kc-small"></div>' in mw.web.loads[-1])
finish()
compare("the list after a review, Anki's drawing after the first")
go("overview")
finish()
go("review")
mw.reviewer._v3, mw.reviewer.card = queue(2, 1, 9), types.SimpleNamespace(did=card_, odid=0)
go("overview")
check("a review left for its deck's page: the counts it was left with", table_of(mw.web.loads[-1])[:3] == ["2", "1", "9"], table_of(mw.web.loads[-1]))
finish()
go("review")
mw.reviewer._v3 = None
n = len(mw.web.loads)
go("overview")
check("a review that ran out of cards: no page before Anki's (it may be the one for a finished deck)", len(mw.web.loads) == n)
finish()

# what has changed while a review went on
from aqt.utils import tr  # noqa: E402


def back_after(what):
    """A review with one card answered and `what` besides; then back to the list: pages loaded before Anki's own."""
    go("deckBrowser")
    finish()
    go("overview")
    finish()
    go("review")
    mw.reviewer._v3, mw.reviewer.card = queue(2, 1, 9), types.SimpleNamespace(did=card_, odid=0)
    what()
    n = len(mw.web.loads)
    go("deckBrowser")
    early = len(mw.web.loads) - n
    finish()
    return early


def undone_again(did=card_):
    """A card answered and undone, as Anki tells it: the undo, then what it changed."""
    answer(did)
    deckfacts._undone(types.SimpleNamespace(operation=tr.actions_answer_card()))
    deckfacts._changed(types.SimpleNamespace(study_queues=True, deck=True), None)


check("an answer undone: the list at once all the same", back_after(undone_again) == 1)
renal, seen = IDS["Medicine::Renal"], []
own_studied, deckfacts.take_off = deckfacts.take_off, lambda tree, answers, *a: (seen.append(dict(answers)), own_studied(tree, answers, *a))[1]
back_after(lambda: (undone_again(renal), answer(renal)))
check("... and the card taken back isn't counted as studied", seen and seen[0].get(renal) == [1, 0, 0], seen)
seen.clear()
back_after(lambda: (setattr(mw.reviewer.card, "did", renal), answer(zebra)))  # (Anki has read the card again by then)
check("a card of a filtered deck, back in its own once answered: counted where it was", seen and seen[0] == {zebra: [1, 0, 0]}, seen)
deckfacts.take_off = own_studied
check("an answer from before the list was last counted undone: Anki's own list",
      back_after(lambda: deckfacts._undone(types.SimpleNamespace(operation=tr.actions_answer_card()))) == 0)
check("a deck changed right after an undo that isn't one of a card: Anki's own list", back_after(lambda: (
    deckfacts._undone(types.SimpleNamespace(operation="Rename Deck")),
    deckfacts._changed(types.SimpleNamespace(study_queues=False, deck=True), None))) == 0)
check("something else undone, a deck renamed perhaps: Anki's own list, once it is there",
      back_after(lambda: deckfacts._undone(types.SimpleNamespace(operation="Rename Deck"))) == 0)
check("... after a sync too", back_after(deckfacts._anything) == 0)
check("... and at once again from then on", back_after(lambda: None) == 1)

# a deck tapped: it is read as it is made the current one
set_op = aqt.deckbrowser.set_current_deck(parent=None, deck_id=zebra)
set_op._op(col)
ASKED.clear()
check("a deck tapped: read already when its page is made", mw._selectedDeck()["name"] == "Zebra" and not ASKED, ASKED)
col.decks.set_current(card_)
check("... that once", mw._selectedDeck()["name"] == "Medicine::Cardiology")
ASKED.clear()
check("the same deck again, back from its review: only asked whether it is", mw._selectedDeck()["name"] == "Medicine::Cardiology"
      and ASKED == ["get_current_deck"], ASKED)
col.decks.rename(col.decks.get(card_), "Medicine::Heart")
deckfacts._changed(types.SimpleNamespace(study_queues=False, deck=True), None)
check("... read anew once a deck was changed", mw._selectedDeck()["name"] == "Medicine::Heart")
col.decks.rename(col.decks.get(card_), "Medicine::Cardiology")
deckfacts._anything()
mw._selectedDeck()
set_op._op(col)
facts.picked = (facts.picked[0], facts.picked[1] - 5)
col.decks.set_current(card_)
check("... not one tapped long ago", mw._selectedDeck()["name"] == "Medicine::Cardiology")
aqt.deckbrowser.set_current_deck(parent=None, deck_id=12345)._op
facts.picked = (col.decks.get(12345, default=False), 1e12)
check("... nor another for one that is gone", mw._selectedDeck()["name"] == "Medicine::Cardiology")


# what may change between a page shown at once and Anki's drawing
from kioku.custom.bars import floating, toplinks  # noqa: E402
from kioku.custom.decks import deckmenu  # noqa: E402


def tapped(name, between=lambda: None):
    """A deck tapped in the list, and what happens before Anki has counted: pages loaded at once, pages loaded
    by Anki's drawing, times in a row that it couldn't go in place."""
    go("deckBrowser")
    finish()
    col.decks.set_current(IDS[name])
    n = len(mw.web.loads)
    go("overview")
    early = len(mw.web.loads) - n
    between()
    finish()
    return early, len(mw.web.loads) - n - early, inplace.view.missed.get(inplace.DECK, 0)


check("a deck tapped: one page", tapped("Zebra") == (1, 0, 0) and 'id="kc-now-sync">kcNow={"sync": 0, "spin": false}' in mw.web.loads[-1])
got = tapped("Surgery", lambda: vars(toplinks._s).update(waits=1))
check("Sync has something to send since the tap (the deck chosen is saved): still one", got == (1, 0, 0), got)
got = tapped("Zebra", lambda: vars(toplinks._s).update(waits=0, spins=True))
check("... a sync began, or ended", got == (1, 0, 0), got)
toplinks._s.spins = False
real_possible, floating.possible = floating.possible, lambda: True
vars(floating._s).update(on=True, told=(True, 100.0, 80.0, 393.0, False))
got = tapped("Surgery", lambda: vars(floating._s).update(told=(True, 100.0, 0.0, 393.0, True)))
check("... the bars' measures as they leave a review", got == (1, 0, 0) and 'id="kc-now-out"' in mw.web.loads[-1], got)
vars(floating._s).update(on=False, told=None)
floating.possible = real_possible
real_space, tabbar._space = tabbar._space, lambda: 16
got = tapped("Zebra", lambda: setattr(tabbar, "_space", lambda: 6))
check("... the phone turned: the space under the tabs (push_space tells the page)", got == (1, 0, 0)
      and 'id="kc-now-space">:root { --kc-tab-b: 6px; }' in mw.sent[-1], got)
tabbar._space = real_space


def edges(px):
    """Kioku's padding for the notch's side, as its screenedges.py adds it to each page made after it came up."""
    mw.web.stdHtml = lambda body, head="", **kw: Web.stdHtml(mw.web, body, head=head + (
        f'<style id="kioku-edges">html {{ padding-left: var(--kioku-safe-left, {px}px); }}</style>'), **kw)


go("deckBrowser")
finish()
n = len(mw.web.loads)
for px in (0, 59):
    edges(px)
    go("deckBrowser")
    finish()
check("Kioku's padding, which the first page of all is made without and which changes as the phone is turned: nothing loaded",
      len(mw.web.loads) == n and "--kioku-safe-left, 59px" in mw.sent[-1], len(mw.web.loads) - n)
del mw.web.stdHtml


def renamed(name, to):
    deck = col.decks.get(IDS[name])
    deck["name"] = to
    col.decks.save(deck)


got = tapped("Zebra", lambda: renamed("Zebra", "Zoo"))
check("a page that wasn't right after all is loaded again", got == (1, 1, 1), got)
got = tapped("Zebra")
check("... and the next one is at once as ever", got == (1, 0, 0), got)
got = [tapped("Zebra", lambda to=to: renamed("Zebra", to)) for to in ("Zone", "Zoo", "Zebra")]
check("... three times in a row it isn't by chance: from then on it waits", got == [(1, 1, 1), (1, 1, 2), (1, 1, 3)]
      and tapped("Zebra")[:2] == (0, 1) and inplace.DECK in inplace.view.off, got)
inplace.view.off, inplace.view.missed = set(), {}

go("deckBrowser")
finish()
go("overview")
finish()
go("deckBrowser")
go("overview")  # (by a key: a tap on a deck stops the list's drawing itself)
n = len(mw.web.loads)
finish()
check("the deck list left before its counts came isn't drawn over the next screen", len(mw.web.loads) == n
      and inplace.view.shown.kind == inplace.DECK, (len(mw.web.loads) - n, inplace.view.shown.kind))
go("deckBrowser")
finish()
n = len(mw.web.loads)
col.decks.set_current(IDS["Surgery"])
go("overview")
col.decks.set_current(zebra)
go("overview")  # (a tablet's sidebar: before Anki has counted the first one)
finish()
check("another deck tapped before the first one's counts: a page each, and nothing held against it",
      len(mw.web.loads) == n + 2 and not inplace.view.missed.get(inplace.DECK), (len(mw.web.loads) - n, inplace.view.missed))


def changed(n):
    """What the main page was sent since that did more than ask whether it is the one meant."""
    return [d for k, d in mw.web.did[n:] if k == "load" or "kcplace" in d and not re.search(r'\}\)\(\{"page": \d+\}\);$', d)]


n = len(mw.web.did)
go("overview")
check("the deck whose page is there tapped again: nothing is taken from it", not changed(n))
finish()
check("... Anki's drawing is all there is", not changed(n))

surgery = col.decks.get(IDS["Surgery"])
surgery["desc"], surgery["md"] = "**bold** words", True
col.decks.save(surgery)
facts.deck = None
check("a description in Markdown that isn't HTML yet: no page before Anki's", tapped("Surgery")[:2] == (0, 1) and "<strong>bold</strong>" in mw.web.loads[-1])
facts.html = {}
go("deckBrowser")
finish()
BACK[0] = True
aqt.deckbrowser.set_current_deck(parent=None, deck_id=IDS["Surgery"])._op(col)
BACK[0] = False
n = len(mw.web.loads)
ASKED.clear()
go("overview")
check("... a tap has it made in the background, with the deck", len(mw.web.loads) == n + 1 and "<strong>bold</strong>" in mw.web.loads[-1]
      and "render_markdown" not in ASKED, ASKED)
finish()
check("... and it is asked for on the main thread no more", len(mw.web.loads) == n + 1 and "render_markdown" not in ASKED, ASKED)
surgery["desc"], surgery["md"] = "", False
col.decks.save(surgery)

for fn in (aqt.overview.QueryOp, aqt.deckbrowser.QueryOp):
    check("a later Anki's further words are passed on", any(p.kind is p.VAR_KEYWORD for p in inspect.signature(fn).parameters.values()), fn)
try:
    said = aqt.deckbrowser.set_current_deck(parent=None, deck_id=1, later=2)
except TypeError as e:
    said = str(e)
check("... to Anki's own function too, for a deck that is tapped", "unexpected keyword argument 'later'" in str(said), said)

# what goes with a new page only
go("deckBrowser")
finish()
tabbar._s.gone, deckmenu._s["dim"] = True, 1
n = len(mw.web.loads)
mw.deckBrowser.refresh()
finish()
check("the list drawn again in place, scrolled down and a sheet over it: its name stays in the bar, the bar stays dim",
      len(mw.web.loads) == n and tabbar._s.gone and deckmenu._s["dim"] == 1, (tabbar._s.gone, deckmenu._s["dim"]))
setting(today_card=False)
mw.deckBrowser.refresh()
finish()
check("... loaded, both are over", len(mw.web.loads) == n + 1 and not tabbar._s.gone and not deckmenu._s["dim"], (tabbar._s.gone, deckmenu._s["dim"]))
setting(today_card=True)
mw.deckBrowser.refresh()
finish()

# an add-on that builds the deck's page its own way
plain_table = aqt.overview.Overview._table
aqt.overview.Overview._table = lambda self: "<table><tr><td>mine</td></tr></table>"
go("deckBrowser")
finish()
n = len(mw.web.loads)
go("overview")
check("an add-on with a table of its own: nothing is loaded before Anki's drawing", len(mw.web.loads) == n)
finish()
check("... which is", len(mw.web.loads) == n + 1 and "mine" in mw.web.loads[-1])
aqt.overview.Overview._table = plain_table
inplace.view.off, inplace.view.missed = set(), {}

# how long a screen takes, in the profiling log
from kioku.custom.usage import profilelog, screentimes  # noqa: E402

wrote, plain_write, profilelog.write = [], profilelog.write, lambda line: wrote.append(line)
setting(profiling=False)
screentimes._asked("overview", "deckBrowser")
screentimes._message((False, None), "kcshown", None)
check("Profiling off: nothing is timed", not wrote and not screentimes.taken)
setting(profiling=True)
content = types.SimpleNamespace(body="", head="")
screentimes._dress(content, mw.overview)
check("Profiling on: the page says when it is drawn", "kcshown" in content.body)
check("... a tap's message goes on to Anki", screentimes._message((False, None), "open:1", None) == (False, None))
screentimes._asked("overview", "deckBrowser")
check("... and the page's own ends there", screentimes._message((False, None), "kcshown", None) == (True, None)
      and len(wrote) == 1 and re.fullmatch(r"deck's page on screen after \d+ ms", wrote[0]), wrote)
screentimes._message((False, None), "kcshown", None)
screentimes._asked("review", "overview")
screentimes._message((False, None), "kcshown", None)
check("... once; a card says so itself", len(wrote) == 1)
screentimes._message((False, None), "qaPresented:question:1:2", None)
check("... when its question is there", len(wrote) == 2 and wrote[1].startswith("first card on screen"), wrote)
setting(profiling=False)
profilelog.write = plain_write

# --- what is left to Anki ----------------------------------------------------------------------------------------------------
drawn = []


def add_on(_overview):
    drawn.append(1)


add_on.__module__ = "1322529746.main"
gui_hooks.overview_did_refresh.append(add_on)
go("deckBrowser")
finish()
n = len(mw.web.loads)
go("overview")
finish()
check("an add-on that works on the drawn page: at once, then in place, and told once", len(mw.web.loads) == n + 1 and len(drawn) == 1, (len(mw.web.loads) - n, drawn))
mw.overview.refresh()
finish()
check("... drawn again, the page is loaded, so it finds a new one", len(mw.web.loads) == n + 2 and len(drawn) == 2)

n, page = len(mw.web.loads), inplace.view.shown
got = pages._hear((False, None), f"kcplace:table:{page.number - 1}", mw.overview)
check("a change that came too late, for the page before: nothing", got == (True, None) and len(mw.web.loads) == n and inplace.view.shown is page)
ASKED.clear()
got = pages._hear((False, None), f"kcplace:late:{page.number}", mw.overview)
check("... nor is anything asked of the collection on the main thread for the new page", len(mw.web.loads) == n and len(OPS) == 1 and not ASKED, ASKED)
finish()
check("... too early, for one that isn't there yet: the page is loaded, and nothing held against it",
      got == (True, None) and len(mw.web.loads) == n + 1 and not inplace.view.lost and f"kcPage={page.number + 1};" in mw.web.loads[-1],
      (got, len(mw.web.loads) - n, inplace.view.lost))
check("... and the add-on finds that one too", len(drawn) == 3, len(drawn))
gui_hooks.overview_did_refresh.remove(add_on)
n = len(mw.web.loads)
got = pages._hear((False, None), "kcplace:under", mw.overview)
finish()
check("a page that isn't what it was sent says so, and is loaded", got == (True, None) and len(mw.web.loads) == n + 1, len(mw.web.loads) - n)
pages._hear((False, None), "kcplace:under", mw.overview)
finish()
n = len(mw.web.loads)
mw.overview.refresh()
finish()
check("... twice, and that screen is loaded every time", len(mw.web.loads) == n + 1 and inplace.view.lost == {inplace.DECK: 2})
check("... Anki's page alone, with none before it", tapped("Zebra")[:2] == (0, 1), len(mw.web.loads) - n)
check("another message is left alone", pages._hear((False, None), "study", mw.overview) == (False, None))
inplace.view.off, inplace.view.lost, inplace.view.missed = set(), {}, {}

from kioku.custom.system import recover  # noqa: E402

go("deckBrowser")
finish()
n = len(mw.web.loads)
recover._deck_list(mw, True)
check("a page whose process ended is loaded, not changed in place", len(mw.web.loads) == n + 1)
go("overview")
finish()
n, told = len(mw.web.loads), []
gui_hooks.overview_did_refresh.append(told.append)
ASKED.clear()
recover._overview(mw, True)
check("... a deck's: the collection is asked in the background", len(mw.web.loads) == n and len(OPS) == 1 and not ASKED, ASKED)
finish()
check("... then it is loaded, and add-ons are told", len(mw.web.loads) == n + 1 and told == [mw.overview], (len(mw.web.loads) - n, told))
gui_hooks.overview_did_refresh.remove(told.append)
setting(in_place=False)
n = len(mw.web.loads)
mw.deckBrowser.refresh()
finish()
go("overview")
check("Fast Deck Pages off: as it was, each drawing a load, and none before Anki's", len(mw.web.loads) == n + 1)
finish()
check("... and the capsules are in the page all the same", 'data-kc="opts"' in mw.web.loads[-1] and len(mw.web.loads) == n + 2,
      (len(mw.web.loads) - n, mw.web.loads[-1][-900:]))
setting(in_place=True)

# --- in a browser: a page changed in place is the page loaded afresh ----------------------------------------------------------
DOM = """() => { const c = document.body.cloneNode(true);
  c.querySelectorAll("script, style, #kc-scroll-shadow, #kc-pull").forEach(e => e.remove());
  c.querySelectorAll('[title=""]').forEach(e => e.removeAttribute("title"));
  c.querySelectorAll('[style=""]').forEach(e => e.removeAttribute("style"));
  return c.innerHTML.replace(/>\\s+/g, ">").replace(/\\s+</g, "<").replace(/></g, ">\\n<"); }"""
SHIM = "window.__sent = []; window.pycmd = window.bridgeCommand = m => { window.__sent.push(m); return false; };"


def phone(html):
    from kioku import webscripts

    return webscripts.with_viewport(html).replace("<head>", f"<head><script>{SHIM}</script>", 1)


SWIPE = """() => { const row = document.querySelectorAll("tr.deck")[2], y = row.getBoundingClientRect().top + 9;
  const t = x => new Touch({identifier: 1, target: row, clientX: x, clientY: y});
  const send = (k, x) => row.dispatchEvent(new TouchEvent(k, {bubbles: true, touches: k === "touchend" ? [] : [t(x)], changedTouches: [t(x)]}));
  send("touchstart", 300); [280, 240, 180, 120].forEach(x => send("touchmove", x)); send("touchend", 120);
  return !!document.getElementById("kd-swipe"); }"""


async def same_page(page):
    """Nothing differs: said to the page meant, and only to that one."""
    for number, late in ((7, True), (9, False), (0, False)):
        await page.set_content(phone("<head><script>kcPage=9;</script></head><body style='opacity: .3'></body>"))
        await page.evaluate(inplace.change_js({}, number))
        said = [m for m in await page.evaluate("window.__sent") if m.startswith("kcplace")]
        bright = await page.evaluate("document.body.style.opacity") == ""
        check(f"nothing to change in page {number}, with 9 there", (said, bright) == (["kcplace:late:7"] if late else [], not late), (said, bright))


async def swiped(page):
    """A deck's row slid aside, its buttons over the list, when a deck comes into it."""
    _name, start, scripts, _fresh = next(p for p in PAGES if p[0] == "a deck added")
    await page.set_content(phone(start))
    await page.evaluate(deckmenu.load_js())
    out = await page.evaluate(SWIPE)
    for js in scripts:
        await page.evaluate(js)
    left = await page.evaluate("""() => [!!document.getElementById("kd-swipe"), document.querySelector("table.kc-decks").style.clipPath,
      [...document.querySelectorAll("tr.deck td")].filter(e => e.style.transform).length, document.querySelectorAll("tr.deck").length]""")
    check("a row slid aside goes back when the rows change under its buttons", out and left == [False, "", 0, 7], (out, left))


async def other_page(page):
    """A change that reaches another page than the one it was made for."""
    _name, start, scripts, _fresh = next(p for p in PAGES if p[0] == "a deck added")
    await page.set_content(phone(re.sub(r"kcPage=\d+;", "kcPage=7;", start)))
    was = await page.evaluate(DOM)
    await page.evaluate(scripts[-1])
    said = [m for m in await page.evaluate("window.__sent") if m.startswith("kcplace")]
    check("a change made for another page leaves this one alone, and says so", was == await page.evaluate(DOM) and len(said) == 1
          and re.fullmatch(r"kcplace:late:\d+", said[0]), said)


async def slow_file(route):
    await asyncio.sleep(.15)
    await route.fulfill(content_type="text/javascript", body="window.calFileIsHere = function () {};")


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": 393, "height": 700}, reduced_motion="reduce")
        await ctx.route("http://kc.test/cal.js", slow_file)
        one, two = await ctx.new_page(), await ctx.new_page()
        for page in (one, two):
            page.on("pageerror", lambda e: check("no script fails in a page", False, e))
        await swiped(one)
        await other_page(one)
        await same_page(one)
        for name, start, scripts, fresh in PAGES:
            await one.set_content(phone(start))
            for js in scripts:
                await one.evaluate(js)
            await one.wait_for_timeout(650 if "kc.test" in fresh else 520 if "rh-container" in start or "rh-container" in fresh else 230)
            said = [m for m in await one.evaluate("window.__sent") if m.startswith("kcplace")]
            if fresh.startswith("says "):
                check(f"{name}: the page says so", [m.split(":")[1] for m in said] == fresh.split()[1:], said)
                continue
            if fresh == "kept":
                shown = await one.evaluate("""() => [...document.querySelectorAll("[id$='-review-count']")].map(e => [e.textContent, e.className])""")
                check(name, not said and all(re.fullmatch(r"\d+", t) and (c == "zero-count") == (t == "0") for t, c in shown), (said, shown))
                continue
            await two.set_content(phone(fresh))
            await two.wait_for_timeout(230)
            a, b = await one.evaluate(DOM), await two.evaluate(DOM)
            same = [x for x in zip(a.split("\n"), b.split("\n")) if x[0] != x[1]][:4]
            check(f"{name}: the page is as one loaded afresh", a == b and not said, (said, len(a), len(b), same))
        await browser.close()


asyncio.run(pages())
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
