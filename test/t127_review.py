"""Glitches of the review screen, one check or more for each. In Anki's real Reviewer and pages, by what is seen and sent only,
so that it also runs against an older kit. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t127_review.py [part …]
"""
import asyncio
import os
import sys
import types
import unittest.mock as mock

ASKED = sys.argv[1:]
sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import pages45  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env(settings={"keep_awake": False})
from anki.cards import Card  # noqa: E402
from anki.scheduler.v3 import QueuedCards, SchedulingContext, SchedulingStates  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.reviewer import Reviewer, V3CardInfo  # noqa: E402
from kioku import custom, webscripts  # noqa: E402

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


did = col.decks.id("Test")
col.decks.set_current(did)
for i in range(4):
    note = col.new_note(col.models.by_name("Basic"))
    note["Front"], note["Back"] = f"q{i}", f"a{i}"
    col.add_note(note, did)
cids = sorted(col.find_cards("deck:Test"))
col.sched.describe_next_states = lambda states: ["<10m", "1d", "3d", "8d"]
web, bar, top = Page(), Page(), Page()


def counts(new, learning, review_):
    return QueuedCards(new_count=new, learning_count=learning, review_count=review_)


def card_up(rev, state, left):
    """The next card on the screen, with these counts."""
    card = Card(col, cids[0])
    queued = counts(*left)
    queued.cards.add().card.CopyFrom(card._to_backend_card())
    rev.card, rev.state = card, state
    rev._v3 = V3CardInfo(queued_cards=queued, states=SchedulingStates(), context=SchedulingContext())
    card.start_timer()
    rev._review_card_generation += 1


def review(state="question", left=(12, 3, 148), **settings):
    """A review begins."""
    custom.config.save({**custom.config.DEFAULTS, "keep_awake": False, **settings})
    rev = Reviewer.__new__(Reviewer)
    rev.mw, rev.web, rev.bottom = mw, web, types.SimpleNamespace(web=bar)
    rev._reps, rev._qa_update_id, rev._qa_transition_active, rev._review_card_generation = 5, 0, False, 1
    rev._state_mutation = rev._rwkv_remaining_count_override = rev._desired_retention_override = None
    rev._refresh_needed, rev._scheduling_states_pending, rev.auto_advance_enabled = None, False, False
    rev._show_answer_timer = rev._show_question_timer = None
    rev._answeredIds = []
    rev._ensure_scheduling_states_ready = lambda reason: True
    rev._scheduling_states_are_populated = lambda: True
    rev._run_state_mutation_hook = lambda: None
    rev._mungeQA = lambda text: text
    for page in (web, bar, top):
        page.setHtml("")
    gui_hooks.state_did_change("overview", "review")
    mw.web, mw.bottomWeb, mw.toolbarWeb, mw.reviewer, mw.state = web, bar, top, rev, "review"
    card_up(rev, state, left)
    return rev


async def drawn(browser, view, ask, width=462):
    """What `ask` finds in a view's page once its scripts have run."""
    page = await browser.new_page(viewport={"width": width, "height": 120})
    html = webscripts.with_viewport(view.html)
    await page.set_content(html.replace("<head>", "<head><script>window.pycmd = window.bridgeCommand = () => false;</script>", 1))
    for js in view.sent:
        await page.evaluate("s => { (0, eval)(s); }", js)
    await page.wait_for_timeout(300)
    got = await page.evaluate(ask)
    await page.close()
    return got


# --- the answer bar's page made afresh in the middle of a review ----------------------------------------------------------------------
async def bar_afresh(browser):
    from kioku.custom.review import bottombar

    done = "() => { const m = /-([\\d.]+)%/.exec(document.querySelector('#kc-prog i').style.transform || ''); return m && 100 - m[1]; }"
    rev = review(left=(20, 0, 80))
    rev._showAnswerButton()
    card_up(rev, "question", (5, 0, 20))
    bottombar.rebuild_bar()  # (Preferences closed after a change of the answer bar)
    got = await drawn(browser, bar, done)
    check("75 of 100 cards done, the bar drawn afresh: the progress line is where it was", got is not None and abs(got - 75) < 1, got)
    gui_hooks.state_did_change("overview", "review")
    rev = review(left=(5, 0, 20))
    bottombar.rebuild_bar()
    got = await drawn(browser, bar, done)
    check("... and another review begins at nothing done", got == 0, got)
    clock = "() => document.getElementById('time').textContent"
    for state in ("question", "answer"):
        rev = review(state)
        with mock.patch.object(Card, "time_taken", lambda self, capped=True: 42_000):
            bottombar.rebuild_bar()
        got = await drawn(browser, bar, clock)
        check(f"the {state} up for 42 s, the bar drawn afresh: the timer goes on from there", got in ("0:42", "0:43"), got)
        card_up(rev, "question", (12, 3, 147))
        rev._showAnswerButton()
        got = await drawn(browser, bar, clock)
        check("... and the next card's begins at nothing", got in ("0:00", "0:01"), got)


async def rwkv_counts(browser):
    """RWKV's own counts come after the card ("…" until then)."""
    from kioku.custom.review import barlayout

    rev = review()
    rev._rwkv_remaining_count_override = (rev._review_card_generation, None)
    rev._showAnswerButton()
    rev._finish_rwkv_remaining_count_refresh(card_id=rev.card.id, generation=rev._review_card_generation, counts=counts(11, 3, 140))
    top.sent.clear()
    custom.config.save({"counts_at": "top"})
    barlayout.refresh()
    check("the due counts moved to the top bar: the counts, not the … from before they were known",
          len(top.sent) >= 1 and "140" in top.sent[-1] and "…" not in top.sent[-1] and "\\u2026" not in top.sent[-1], top.sent)


async def half_moved(_browser):
    """An update moved one of the names that the bar's early drawing needs."""
    import aqt.reviewer
    from kioku.custom.review import together

    names = ("_showQuestion", "_render_answer", "_on_question_rendered", "_on_answer_rendered", "_showAnswerButton",
             "_showEaseButtons", "_scheduling_states_are_populated")
    for gone in names:
        parts = {name: lambda self: None for name in names if name != gone}
        moved = type("Reviewer", (), dict(parts))
        said = None
        with mock.patch.object(aqt.reviewer, "Reviewer", moved), mock.patch.dict(together._mine):
            try:
                together._patch()
            except (AttributeError, RuntimeError) as e:
                said = str(e)
        left = [name for name in parts if getattr(moved, name) is not parts[name]]
        check(f"Reviewer.{gone} moved by an update: the bar comes after the card as Anki has it, no half of the kit's way",
              said and gone in said and not left, (said, left))


# --- the card's page ------------------------------------------------------------------------------------------------------------------
def card_page(rev, body="<div id=qa class=card>q0</div>"):
    """The page as the kit's parts make it, around a card."""
    content = types.SimpleNamespace(head="", body="", css=[], js=[])
    gui_hooks.webview_will_set_content(content, rev)
    return (f"<!doctype html><html><head><script>window.msgs = []; window.pycmd = window.bridgeCommand = m => msgs.push(m);"
            f"function _showQuestion() {{}} function _showAnswer() {{}}</script>{content.head}</head><body class=card>{body}{content.body}</body></html>")


TOUCH = """([id, type]) => { const el = document.getElementById(id), t = [new Touch({identifier: 1, target: el, clientX: 90, clientY: 190})];
  el.dispatchEvent(new TouchEvent(type, {bubbles: true, touches: type === 'touchend' ? [] : t, changedTouches: t})); }"""


async def hold_panel(browser):
    """Another add-on's panel over the card, placed absolutely beside it in the page."""
    panel = "<div id=qa class=card style='height:300px'>q0</div><div id=panel style='position:absolute;top:150px;left:50px'>its own</div>"
    ctx = await browser.new_context(has_touch=True)
    page = await ctx.new_page()
    await page.set_content(card_page(review(card_hold=True), panel))
    for on, want in (("qa", ["kc-hold:menu"]), ("panel", [])):
        await page.evaluate("msgs.length = 0")
        await page.evaluate(TOUCH, [on, "touchstart"])
        await page.wait_for_timeout(700)
        await page.evaluate(TOUCH, [on, "touchend"])
        got = [m for m in await page.evaluate("msgs") if "hold" in m]
        check(f"a finger held on {'the card: its menu' if want else 'a panel over the card: none of ours'}", got == want, got)
    await ctx.close()


async def switched_on(browser):
    """All Phone Changes switched on with a card on the screen."""
    from kioku.custom.review import roomy

    rev = review(bar_style="capsule", enabled=False)
    html = card_page(rev)
    custom.config.save({"enabled": True})
    web.sent.clear()
    roomy.push_room()
    page = await browser.new_page()
    await page.set_content(html)
    for js in web.sent:
        await page.evaluate("s => { (0, eval)(s); }", js)
    got = await page.evaluate("getComputedStyle(document.body).marginBottom")
    check("the kit switched on in a review: the card has its place under the capsules at once", got == "10px", (got, web.sent))
    await page.close()


async def undo_line(_browser):
    """Remaining Time's panel, whose top edge is between two pixels at Kioku's 85 %, and the Undo capsule over it."""
    from kioku.custom.review import undotoast

    rev = review()
    gui_hooks.webview_did_receive_js_message((False, None), "kc-undo-line:52.40625", rev)
    check("the Undo capsule lifted over a panel by part of a pixel: capsule messages follow it", undotoast.line() == 52, undotoast.line())
    gui_hooks.webview_did_receive_js_message((False, None), "kc-undo-line:14", rev)


# --- the screen kept on ------------------------------------------------------------------------------------------------------------------
async def screen(_browser):
    """Keep Screen On and While Reviewing, one switched during a review the other has kept the screen on for."""
    from kioku.custom import review as package
    from kioku.custom.core import uikit
    from kioku.custom.review import moremenu
    from kioku.custom.review import awake

    async def wait(ms):
        end = asyncio.get_running_loop().time() + ms / 1000
        while asyncio.get_running_loop().time() < end:
            env.settle()
            await asyncio.sleep(0.02)

    told = []
    idle = (package.awake, "IDLE_MS") if hasattr(package, "awake") else (moremenu, "REVIEW_IDLE_MS")
    with mock.patch.object(uikit, "keep_screen_on", lambda keep: told.append(keep) or True), mock.patch.object(*idle, 300):
        def switch(on):
            custom.config.save({"keep_awake": on})
            awake.apply(force=True)

        rev = review(awake_review=True)
        gui_hooks.reviewer_did_show_question(rev.card)
        await wait(900)
        check("While Reviewing: no card for a while, the phone may lock", told[-1:] == [False], told)
        switch(True)
        gui_hooks.reviewer_did_show_question(rev.card)
        switch(False)
        check("Keep Screen On, a card, and off again: While Reviewing keeps it on", told[-1:] == [True], told)
        await wait(900)
        check("... and lets it lock when no other card comes", told[-1:] == [False], told)
        gui_hooks.state_did_change("overview", "review")
        mw.state = "overview"
        awake.apply(force=True)


# --- a graded card is saved ---------------------------------------------------------------------------------------------------------------
def save_moved():
    """An update moved one of the names that saving without a progress window needs: a card graded then has Anki's window, whole."""
    import aqt.progress
    from kioku.custom.review import quickgrade

    names = ("start", "_closeWin", "finish")
    for gone in names:
        moved = type("ProgressManager", (), {name: lambda self: None for name in names if name != gone})
        before, said = dict(vars(moved)), None
        with mock.patch.object(aqt.progress, "ProgressManager", moved):
            try:
                quickgrade._patch()
            except AttributeError as e:
                said = str(e)
        left = [name for name in names if vars(moved).get(name) is not before.get(name)]
        check(f"ProgressManager.{gone} moved by an update: the progress window is Anki's own", said and gone in said and not left, (said, left))


if not ASKED or "save_moved" in ASKED:
    save_moved()


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for part in (bar_afresh, rwkv_counts, half_moved, hold_panel, switched_on, undo_line, screen):
            if not ASKED or part.__name__ in ASKED:
                await part(browser)
        await browser.close()


asyncio.run(main())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
