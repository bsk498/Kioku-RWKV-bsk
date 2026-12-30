"""The review screen, what the review of -125 found: Card Audio switched with an answer showing keeps the card's look, flag,
mark and counts (quietaudio, recover.draw_side); Swipe to Grade's badge follows Button Colors (settings/apply); a hold opens no
menu for a card on its way out, nor for one nobody held (cardhold); the next cards' pictures are named as the cards name them,
off the main thread (ahead). In Anki's real pages. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t126_review.py
"""
import asyncio
import json
import os
import sys
import threading
import types
import unittest.mock as mock

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pageparts  # noqa: E402
import paths  # noqa: E402
import pages45  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={"keep_awake": False, "bar_style": "classic"})
import aqt.reviewer  # noqa: E402
from anki.cards import Card  # noqa: E402
from anki.scheduler.v3 import QueuedCards, SchedulingContext, SchedulingStates  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.reviewer import Reviewer, V3CardInfo  # noqa: E402
from kioku import custom, webscripts  # noqa: E402
from kioku.custom.review import ahead, cardhold, cardpage  # noqa: E402
from kioku.custom.settings import apply  # noqa: E402

mw = env.mw
col = mw.col
mw.baseHTML = lambda: ""
mw.onEditCurrent = lambda: None


class Page(pages45.Capture):
    """A web view without Qt behind it: its page, and the scripts sent to that page."""

    def __init__(self):
        self.html, self.sent = "", []

    def setHtml(self, html, context=None):  # noqa: N802
        self.html, self.sent = html, []

    def eval(self, js):
        self.sent.append(js)

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return lambda *a, **k: None


# --- a review with the answer up ----------------------------------------------------------------------------------------------
model = col.models.by_name("Basic")
model["css"] = ".card { color: rgb(1, 2, 3); }"
col.models.update_dict(model)
did = col.decks.id("Test")
col.decks.set_current(did)
PICTURES = ["heart 1.png", "Crohn's 1.png", 'a"b & c#d.png']
for i in range(4):
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"], note["Back"] = f"q{i}", f"a{i}"
    if i == 1:
        note["Front"] += "".join('<img src="%s">' % s.replace("&", "&amp;").replace('"', "&quot;") for s in PICTURES)
    if i == 0:
        note.tags = ["marked"]
    col.add_note(note, did)
cids = sorted(col.find_cards("deck:Test"))
col.set_user_flag_for_cards(3, [cids[0]])
web, bar = Page(), Page()


def review(state):
    card = Card(col, cids[0])
    queued = QueuedCards(new_count=12, learning_count=3, review_count=148)
    queued.cards.add().card.CopyFrom(card._to_backend_card())
    rev = Reviewer.__new__(Reviewer)
    rev.mw, rev.web, rev.bottom, rev.card, rev.state = mw, web, types.SimpleNamespace(web=bar), card, state
    rev._v3 = V3CardInfo(queued_cards=queued, states=SchedulingStates(), context=SchedulingContext())
    card.start_timer()
    rev._reps, rev._qa_update_id, rev._qa_transition_active, rev._review_card_generation = 5, 0, False, 1
    rev._state_mutation = rev._rwkv_remaining_count_override = rev._desired_retention_override = None
    rev._refresh_needed = None
    rev._run_state_mutation_hook = lambda: None
    rev._mungeQA = lambda text: text
    mw.web, mw.bottomWeb, mw.reviewer, mw.state = web, bar, rev, "review"
    web.setHtml(""), bar.setHtml("")
    return rev


def switch(state, on):
    """Card Audio switched in Settings, with this side showing; the pages then, and the sounds asked for."""
    rev = review(state)
    custom.config.save({"card_audio": on})
    with mock.patch.object(aqt.reviewer.av_player, "play_tags") as play:
        apply.apply_change({"card_audio"})
    return rev, [(p.html, list(p.sent)) for p in (web, bar)], play.call_count


SEEN = """() => { const g = id => document.getElementById(id), up = e => !!e && !e.hidden && getComputedStyle(e).display !== 'none';
  return [getComputedStyle(document.querySelector('.card') || g('qa')).color, up(g('_flag')), up(g('_mark')), g('qa').textContent.trim().slice(-2)]; }"""


async def shown(browser, pages):
    got = []
    for (html, scripts), ask in zip(pages, (SEEN, "() => document.getElementById('kc-counts').textContent.replace(/\\s/g, '')")):
        page = await browser.new_page()
        await page.set_content(webscripts.with_viewport(html).replace(
            "<head>", "<head><script>window.pycmd = window.bridgeCommand = function () { return false; };</script>", 1))
        for js in scripts:
            await page.evaluate("s => { (0, eval)(s); }", js)
        await page.wait_for_timeout(300)
        got.append(await page.evaluate(ask))
        await page.close()
    return got


async def audio(browser):
    want = [["rgb(1, 2, 3)", True, True], "12+3+148"]
    for side, on in (("question", True), ("answer", True), ("answer", False)):
        _rev, pages, plays = switch(side, on)
        got = await shown(browser, pages)
        name = f"Card Audio {'on' if on else 'off'} with the {side} up"
        check(f"{name}: the card has its style, flag and mark", got[0][:3] == want[0], got[0])
        check("... and is the side that was up", got[0][3] == ("a0" if side == "answer" else "q0"), got[0])
        if side == "answer":  # (a question's bar comes once its page says that the card is up)
            check("... the bar has its counts", got[1] == want[1], got[1])
        check("... and the card's sound is played as ever", plays == 1, plays)
    rev, pages, _plays = switch("transition", True)
    check("Card Audio switched between two cards: the pages stay until the next card makes them afresh",
          pages == [("", []), ("", [])] and rev._reps is None, (rev._reps, [p[0][:60] for p in pages]))


# --- Swipe to Grade's badge ------------------------------------------------------------------------------------------------------
async def badge(browser):
    review("answer")
    custom.config.save({"swipe_grade": True, "color_good": "#112233"})
    apply.apply_change({"color_good"})
    sent = [s for s in web.sent if "kcGrade(" in s]
    check("Button Colors changed in a review: the swipe's badge gets them", len(sent) == 1 and '"good": "#112233"' in sent[0], sent)


# --- a hold on the card -------------------------------------------------------------------------------------------------------------
TOUCH = """type => { const el = document.getElementById('qa'), t = [new Touch({identifier: 1, target: el, clientX: 90, clientY: 90})];
  el.dispatchEvent(new TouchEvent(type, {bubbles: true, touches: type === 'touchend' ? [] : t, changedTouches: t})); }"""


async def hold(browser):
    menus = []
    with mock.patch("kioku.custom.ui.menus.show", lambda *a, **k: menus.append(a)):
        for state in ("question", "answer", "transition"):
            review(state)
            menus.clear()
            gui_hooks.webview_did_receive_js_message((False, None), "kc-hold:menu", mw.reviewer)
            check(f"a hold, the review at \"{state}\": {'no menu' if state == 'transition' else 'the menu'}",
                  len(menus) == (state != "transition"), len(menus))
    content = pageparts.part("Reviewer", cardpage, cardhold)
    ctx = await browser.new_context(has_touch=True)
    page = await ctx.new_page()
    await page.set_content("<!doctype html><body><script>window.msgs = []; window.pycmd = m => msgs.push(m); function _showQuestion() {}</script>"
                           f"<div id=qa style='height: 300px'>q</div>{content.body}</body>")
    for next_card in (False, True):
        await page.evaluate("msgs.length = 0")
        await page.evaluate(TOUCH, "touchstart")
        if next_card:
            await page.evaluate("_showQuestion()")
        await page.wait_for_timeout(700)
        await page.evaluate(TOUCH, "touchend")
        got = await page.evaluate("msgs")
        check("a finger still down as the next card comes: no menu for that one" if next_card else "a finger held on the card: the menu",
              got == ([] if next_card else ["kc-hold:menu"]), got)
    await ctx.close()


# --- the next cards' pictures ----------------------------------------------------------------------------------------------------------
async def pictures(browser):
    rev = review("answer")
    calls, main = [], threading.get_ident()
    real = col.media.escape_media_filenames

    def escape(text, *a, **k):
        calls.append(threading.get_ident() == main)
        return real(text, *a, **k)

    def background(task, done=None, **k):
        """(as Anki's: the task on another thread, `done` on this one)"""
        out = types.SimpleNamespace()
        t = threading.Thread(target=lambda: setattr(out, "value", task()))
        t.start(), t.join()
        done(types.SimpleNamespace(result=lambda: out.value))

    class Queue:
        def get_queued_cards_without_states(self, fetch_limit):
            return types.SimpleNamespace(cards=[types.SimpleNamespace(card=col.get_card(c)._to_backend_card()) for c in cids[:fetch_limit]])

        def rebuild_queued_cards_preserving_current_card(self, cid):
            pass

    ahead._now = ahead._Ahead(shown=cids[0])
    with mock.patch.object(col, "sched", Queue()), mock.patch.object(col.media, "escape_media_filenames", escape), \
            mock.patch.object(mw.taskman, "run_in_background", background):
        ahead._start(cids[0])
        sent = [s for s in web.sent if "kcAhead" in s]
        ahead._start(cids[0])
        again = [s for s in web.sent if "kcAhead" in s][1:]
    check("the next cards' pictures: sent once", len(sent) == 1 and not again, (sent, again))
    got = json.loads(sent[0][sent[0].rindex("})(") + 3:-2]) if sent else []
    page = await browser.new_page()
    asked = await page.evaluate("h => { const d = document.createElement('div'); d.innerHTML = h; return [...d.querySelectorAll('img')].map(i => i.getAttribute('src')); }",
                                col.media.escape_media_filenames(col.get_card(cids[1]).question()))
    check("... under the names the card itself asks for, an apostrophe, quotes, & and # among them", got == asked and len(got) == 3, (got, asked))
    check("... which the engine gives off the main thread, in one call for all", calls == [False] * len(calls) and len(calls) == 2, calls)


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for part in (audio, badge, hold, pictures):
            await part(browser)
        await browser.close()


asyncio.run(main())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
