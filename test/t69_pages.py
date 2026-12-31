"""-69, the deck list, overview, energy and start-up pass: Today's Due waits
for RWKV's counts (no other decks' sum first), the Today card laid out again
only when its figures change,
the heat map as wide as the overview's card, the overview's capsules still
last; the sync when back waits for a busy Anki instead of being dropped, and
pulling the list down starts no second one; Anki's 10-minute refresh held
while Kioku is away, one when back; Profiling's heartbeat paused while away;
the area's files clean under pyflakes. Needs KIOKU_APP and KIOKU_REAL (ui39);
Playwright (WebKit, else Chromium).

    python3 t69_pages.py
"""
import asyncio
import os
import subprocess
import sys
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pages45  # noqa: E402
import paths  # noqa: E402
import sync138  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import aqt  # noqa: E402
from aqt.deckbrowser import DeckBrowser  # noqa: E402
from aqt.overview import Overview  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.core import compat  # noqa: E402
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import capsules, heatdata, heatmap, pagelook  # noqa: E402
from kioku.custom.system import autosync, battery  # noqa: E402

HEATMAP = heatmap.card(heatdata.Heat(20000, {-i: 240 for i in range(1000)}, {}))  # (the deck list draws its own)
ESTIMATE = '<div id="rt-estimate" style="margin:0.9em auto 0">About <b>42m</b> to finish today\'s cards</div>'


def pending_deck_list(env):
    """The deck list as the fork draws it while RWKV still works out every deck's reviews ("…")."""
    render = DeckBrowser._renderDeckTree

    def with_pending(self, top):  # noqa: ANN001
        ids = set()

        def walk(node):  # noqa: ANN001
            for child in node.children:
                ids.add(child.deck_id)
                walk(child)

        walk(top)
        self._rwkv_pending_deck_ids = ids
        return render(self, top)

    DeckBrowser._renderDeckTree = with_pending
    try:
        return pages45.deck_list_page(env)
    finally:
        DeckBrowser._renderDeckTree = render


def overview_with_addons(env):
    body = Overview._body
    Overview._body = body.replace("%(table)s", "%(table)s" + (ESTIMATE + HEATMAP).replace("%", "%%"))
    try:
        return pages45.overview_page(env)
    finally:
        Overview._body = body


# the fork's own update when a scope's count is in (deckbrowser._render_rwkv_deck_counts, shortened)
FILL = """() => { for (const e of document.querySelectorAll("[id$='-review-count']")) {
  const n = {"Animal Biology Lectures": 185, "Worked Examples": 5, "Pharmacology": 0, "Skills": 61}[
    e.closest("tr").querySelector("a.deck").textContent] ?? 7;
  e.textContent = n; e.className = n ? "review-count" : "zero-count"; } }"""
TILES = "() => [...document.querySelectorAll('#kc-today .kc-tile b')].map(b => b.textContent)"
BOX = """(s) => { const e = document.querySelector(s); if (!e) return null;
  const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.right), Math.round(r.top)]; }"""


async def run_pages(pages):
    from playwright.async_api import async_playwright

    got = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        for name, html, steps in pages:
            ctx = await browser.new_context(viewport={"width": pages45.W, "height": 900}, device_scale_factor=2)
            page = await ctx.new_page()
            await page.set_content(html.replace("<head>", "<head><script>window.pycmd = function () {};</script>", 1))
            await page.wait_for_timeout(250)
            for key, script, arg, pause in steps:
                got[(name, key)] = await (page.evaluate(script, arg) if arg is not None else page.evaluate(script))
                await page.wait_for_timeout(pause)
            await page.screenshot(path=os.path.join(OUT, f"{name}.png"), full_page=True)
            await ctx.close()
        await browser.close()
    return got


OUT = os.path.join(HERE, "..", "scratch", "t69_pages")
os.makedirs(OUT, exist_ok=True)

env = ui39.Env(night=False, settings={"ios_pages": True, "today_card": True})
check("the iOS look for the deck list and overview is on (a usual setup)", pagelook.active())
decks = pending_deck_list(env)
overview = overview_with_addons(env)

got = asyncio.run(run_pages([
    ("decks", decks, [
        ("tiles0", TILES, None, 0),
        ("keep", "() => { window.kcDue = document.querySelector('#kc-today .kc-due'); }", None, 0),
        ("fill", FILL, None, 350),
        ("tiles1", TILES, None, 0),
        ("same1", "() => document.querySelector('#kc-today .kc-due') === window.kcDue", None, 0),
        ("keep2", "() => { window.kcDue = document.querySelector('#kc-today .kc-due'); }", None, 0),
        # a change that leaves the figures as they are (the fork's limit label, a class)
        ("nochange", "() => { document.querySelector('.review-limit').textContent = ' (+3)'; }", None, 350),
        ("same2", "() => document.querySelector('#kc-today .kc-due') === window.kcDue", None, 0),
        ("heat", BOX, "#kc-heat", 0),
        ("table", BOX, "table:has(.decktd)", 0),
        ("last", "() => document.body.lastElementChild.className", None, 0),
    ]),
    ("overview", overview, [
        ("heat", BOX, "#kc-heat", 0),
        ("study", BOX, "#study", 0),
        ("estimate", BOX, "#rt-estimate", 0),
        ("caps", BOX, ".kc-actions", 0),
        ("labels", "() => [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent)", None, 0),
        ("last", "() => document.body.lastElementChild.className", None, 0),
        ("audit", open(pages45.DOM_AUDIT).read(), None, 0),
    ]),
]))

# ---- Today: Due waits for RWKV's counts --------------------------------------------------------
t0, t1 = got[("decks", "tiles0")], got[("decks", "tiles1")]
check("Today while RWKV works: Due '…', not the other decks' sum", t0[:1] == ["\u2026"], t0)
check("... Learning and New shown at once", t0[1:] == ["6", "36"], t0)
check("... and Due once the counts are in", t1 == ["251", "6", "36"] or (t1[0].isdigit() and t1[1:] == ["6", "36"]),
      t1)
check("the card drawn again when a figure changed", not got[("decks", "same1")])
check("... not when the figures stay the same (no layout per RWKV update)", got[("decks", "same2")])
# ---- the heat map lined up with the deck card, on both screens ------------------------------
heat, table = got[("decks", "heat")], got[("decks", "table")]
check("deck list: the heat map 16 px in, as the deck card", heat and table and heat[:2] == table[:2]
      and heat[0] == 16, (heat, table))
oh, study = got[("overview", "heat")], got[("overview", "study")]
check("overview: the heat map as wide as Study Now", oh and study and oh[:2] == study[:2]
      and oh[0] == 16, (oh, study))
check("the capsules (deck list) still last on the page", "kc-small" in got[("decks", "last")], got[("decks", "last")])
est, caps = got[("overview", "estimate")], got[("overview", "caps")]
check("overview: Options, Custom Study, Description", got[("overview", "labels")] == ["Options", "Custom Study",
                                                                                       "Description"],
      got[("overview", "labels")])
check("... under Remaining Time's estimate and the heat map, at the end (-63)", est and caps and caps[2] > est[2]
      and caps[2] > oh[2] and "kc-small" in got[("overview", "last")], (est, caps))
check("overview laid out cleanly", not got[("overview", "audit")], got[("overview", "audit")])
check("the one capsule path left (-69: the card under Study Now's code gone)",
      capsules.late.__code__.co_argcount == 1 and "after-study" not in capsules.late([("x", "X")]))

# ---- pull to sync while a sync runs -------------------------------------------------------------------
pulls, busy_pull = [], [True]
real_mw = aqt.mw
aqt.mw = types.SimpleNamespace(on_sync_button_clicked=lambda: pulls.append("sync"),
                               progress=types.SimpleNamespace(busy=lambda: busy_pull[0]),
                               media_syncer=types.SimpleNamespace(is_syncing=lambda: False))
browser = DeckBrowser.__new__(DeckBrowser)
check("pulled down while a sync runs (Kioku's own on return): no second sync",
      pages._hear((False, None), "kcsync", browser) == (True, None) and pulls == [], pulls)
busy_pull[0] = False
aqt.mw.media_syncer.is_syncing = lambda: True
pages._hear((False, None), "kcsync", browser)
check("... nor the media log while pictures sync", pulls == [], pulls)
aqt.mw.media_syncer.is_syncing = lambda: False
pages._hear((False, None), "kcsync", browser)
check("... and Sync when nothing runs", pulls == ["sync"], pulls)
aqt.mw = real_mw

# ---- the sync when back waits for a busy Anki ------------------------------------------------------
calls, busy_now = [], [True]
real_wanted, real_online, real_busy, real_mw = autosync.wanted, autosync.online, autosync.busy, aqt.mw
autosync.wanted = lambda mw=None: True
autosync.online = lambda: True
autosync.busy = lambda mw: busy_now[0]
aqt.mw = types.SimpleNamespace(state="deckBrowser", _refresh_after_sync=None,
                               _sync_collection_and_media=lambda after: calls.append("sync"),
                               media_syncer=types.SimpleNamespace(is_syncing=lambda: False),
                               pm=types.SimpleNamespace(sync_auth=lambda: "AUTH"),
                               col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: 0)))
sync138.answers(aqt.mw)  # (-138: it is asked first whether there is anything to sync; there is)
autosync.BUSY_MS = 60
autosync._sync_now("test")
QTest.qWait(150)
check("busy Anki: no sync yet", calls == [], calls)
busy_now[0] = False
QTest.qWait(150)
check("... then the sync, once (it was dropped up to -68)", calls == ["sync"], calls)
QTest.qWait(200)
check("... and no second one from an older retry", calls == ["sync"], calls)
calls.clear()
busy_now[0] = True
autosync._sync_now("first return")
QTest.qWait(30)
autosync._state.attempt += 1  # (Kioku left and came back: back() starts its own)
busy_now[0] = False
QTest.qWait(200)
check("a newer return stops the older retries", calls == [], calls)
busy_now[0] = True
autosync.BUSY_TRIES, autosync._state.attention = 2, False
autosync._sync_now("stays busy")
QTest.qWait(400)
check("still busy after its tries: left for the next return", calls == [] and autosync._state.attention,
      (calls, autosync._state))
autosync.wanted, autosync.online, autosync.busy, aqt.mw = real_wanted, real_online, real_busy, real_mw
autosync._state.attention = False

# ---- the 10-minute refresh held while Kioku is away -------------------------------------------------
from aqt.main import AnkiQt  # noqa: E402

check("Anki's 10-minute refresh is the kit's (battery)", ".battery." in getattr(AnkiQt.onRefreshTimer, "_kc_by", ""))
refreshed = []
fake = types.SimpleNamespace(state="deckBrowser", col=object(), pm=env.mw.pm,
                             deckBrowser=types.SimpleNamespace(refresh=lambda: refreshed.append("decks")),
                             overview=types.SimpleNamespace(refresh=lambda: refreshed.append("overview")),
                             progress=env.mw.progress)
fake.onRefreshTimer = lambda: AnkiQt.onRefreshTimer(fake)
aqt.mw = fake
front = [True]
real_front = battery.in_front
battery.in_front = lambda: front[0]
battery.CATCH_UP_MS = 50
AnkiQt.onRefreshTimer(fake)
check("in front: the deck list refreshed as before", refreshed == ["decks"], refreshed)
refreshed.clear()
front[0] = False
for _ in range(3):
    AnkiQt.onRefreshTimer(fake)
check("away: nothing refreshed (with Keep Running in the Background, 6 an hour)", refreshed == [], refreshed)
front[0] = True
battery._catch_up()
QTest.qWait(150)
check("back: one refresh for the three held", refreshed == ["decks"], refreshed)
battery._catch_up()
QTest.qWait(120)
check("... once", refreshed == ["decks"], refreshed)
refreshed.clear()
front[0] = False
AnkiQt.onRefreshTimer(fake)
front[0] = True
battery._catch_up()
battery._sync_started()  # (autosync's sync on return, whose refresh draws the screen)
QTest.qWait(150)
check("back with a sync starting: no second refresh", refreshed == [], refreshed)
custom.config.save({"battery": False})
front[0] = False
AnkiQt.onRefreshTimer(fake)
check("Less Work off: refreshed away too, as stock", refreshed == ["decks"], refreshed)
custom.config.save({"battery": True})
battery.in_front = real_front
aqt.mw = real_mw

# ---- Profiling's heartbeat only while in front --------------------------------------------------------
from aqt.qt import Qt, QTimer  # noqa: E402

from kioku.custom.usage import stalls  # noqa: E402

heart = QTimer()
heart.setInterval(stalls.HEART_MS)
heart.start()
real_heart, stalls._heart = stalls._heart, heart
stalls._watchdog = dog = stalls.Watchdog()  # (not started)
stalls._front_changed(Qt.ApplicationState.ApplicationSuspended)
check("Profiling: no heartbeat while Kioku is away (4 wake-ups a second there)", not heart.isActive())
check("... the watchdog looks once a second there, not ten times",
      not dog.front and stalls.AWAY_WATCH_S >= 1.0 > stalls.WATCH_S)
stalls._front_changed(Qt.ApplicationState.ApplicationActive)
check("... and beats again when back", heart.isActive() and dog.front)
heart.stop()
stalls._heart, stalls._watchdog = real_heart, None

# ---- start-up safety: compat knows the new patch points; files clean ----------------------------
found = compat.check()
check("compat: the 10-minute refresh and sync_will_start found", not any("onRefreshTimer" in p or "sync_will_start"
                                                                         in p for p in found), found)
mine = ["decks/pagelook", "system/dbreads", "decks/heatmap", "decks/heatdata", "decks/heataddon", "windows/ownnames", "decks/deckcounts", "system/speed", "system/battery", "system/logfile", "system/webserver", "system/gcquiet", "core/fastpb", "system/recover", "rwkv/rwkvcores",
        "rwkv/rwkvstate", "system/autosync", "usage/profiling", "core/guard", "core/compat", "core/safestart", "system/appicon", "input/padinput"]
kit = os.path.join(HERE, "..", "custom")
flakes = subprocess.run([sys.executable, "-m", "pyflakes"] + [os.path.join(kit, f"{m}.py") for m in mine],
                        capture_output=True, text=True).stdout.splitlines()
# rwkvstate imports aqt.rwkv_scheduler for its side effect (the fork's modules load)
flakes = [f for f in flakes if "'aqt.rwkv_scheduler' imported but unused" not in f]
check("pyflakes: the deck list, energy and start-up files are clean", not flakes, flakes)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
