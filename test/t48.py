"""-48: sync when Kioku leaves the screen and comes back, Undo for a moment
after each answer, and the screen on while reviewing. Needs KIOKU_APP.

    python3 t48.py [OUT]
"""
import asyncio
import json
import os
import sys
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t48"
sys.argv = [sys.argv[0]]
sys._kc_autosync_test = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pageparts  # noqa: E402
import paths  # noqa: E402
import sync138  # noqa: E402
import ui39  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.core import assets, uikit  # noqa: E402
from kioku.custom.review import awake, undotoast  # noqa: E402
from kioku.custom.system import autosync  # noqa: E402
from aqt.qt import QGuiApplication, Qt  # noqa: E402
import aqt  # noqa: E402


def setting(**kw):
    custom.config.settings().update(kw)


# ---- Undo for a moment ---------------------------------------------------------------------------
class Reviewer:
    pass


class Overview:
    pass


wc = pageparts.part(Reviewer(), undotoast)
check("the review page gets the capsule's script", "kcUndoToast" in wc.head and "#kc-undo" in wc.head)
wc2 = pageparts.part(Overview(), undotoast)
check("other pages don't", wc2.head == wc2.body == "")
setting(undo_toast=False)
wc3 = pageparts.part(Reviewer(), undotoast)
check("off: the script is there still, for when it is turned on in a review (-92)", "kcUndoToast" in wc3.head)
setting(undo_toast=True)

evals, undone = [], []
rev = Reviewer()
rev.web = types.SimpleNamespace(eval=evals.append)
rev._v3 = types.SimpleNamespace(states="S")
rev.mw = types.SimpleNamespace(
    col=types.SimpleNamespace(sched=types.SimpleNamespace(describe_next_states=lambda s: ["<10m", "1d", "4d", "9d"])),
    undo_actions_info=lambda: types.SimpleNamespace(can_undo=True), undo=lambda: undone.append(1))
got = undotoast.info(rev, 3)
check("Good: its name, the interval it gave, its colour", got["name"] == "Good" and got["ivl"] == "4d"
      and got["color"] == custom.config.settings()["color_good"], got)
check("Again's interval without the <", undotoast.info(rev, 1)["ivl"] == "10m")
graded = types.SimpleNamespace(id=1)  # (-135: Edit on the capsule needs to know which card it was)
undotoast._answered(rev, graded, 1)
check("an answer shows the capsule", evals and evals[-1].startswith("window.kcUndoToast") and '"Again"' in evals[-1], evals)
check("Undo from the capsule: Anki's undo", pageparts.say("kc-undo", rev) == (True, None)
      and undone == [1])
check("other messages pass", pageparts.say("ans", rev) == (False, None) and undone == [1])
rev.mw.undo_actions_info = lambda: types.SimpleNamespace(can_undo=False)
pageparts.say("kc-undo", rev)
check("nothing to undo: nothing done", undone == [1])

# -97: Undo on the capsule is for the answer it names, not for what was done to the next card since
from aqt import gui_hooks  # noqa: E402
from aqt.utils import tr  # noqa: E402

main, aqt.mw = aqt.mw, rev.mw
rev.mw.state, rev.mw.reviewer = "review", rev


def since(what, tell=True):
    """An answer, then `what` can be undone and the capsule's Undo is tapped: is it put away, is Undo called?"""
    undotoast._answered(rev, graded, 3)
    evals.clear(), undone.clear()
    info = types.SimpleNamespace(can_undo=bool(what), undo_text=tr.undo_undo_action(val=what) if what else tr.undo_undo())
    rev.mw.undo_actions_info = lambda: info
    if tell:
        gui_hooks.undo_state_did_change(info)
    pageparts.say("kc-undo", rev)
    return sum("kcUndoHide" in js for js in evals), len(undone)


check("only the answer to undo: the capsule stays, and Undo takes it back", since(tr.actions_answer_card()) == (0, 1), (evals, undone))
for name in ("actions_set_flag", "actions_update_tag", "actions_update_note"):
    got = since(getattr(tr, name)())
    check(f"the next card changed since ({name}): the capsule goes, and a tap undoes nothing else", got == (1, 0), got)
check("... nor does a tap that was on its way already", since(tr.actions_set_flag(), tell=False) == (0, 0), undone)
check("nothing left to undo (a sync): the capsule goes", since("") == (1, 0), (evals, undone))
gui_hooks.undo_state_did_change(rev.mw.undo_actions_info())
check("... once", sum("kcUndoHide" in js for js in evals) == 1, evals)
known = undotoast.words()
known["answered"] = ""  # (Anki's words for it not found)
check("Anki's name for an answer unknown: Undo as up to -96", since(tr.actions_set_flag()) == (0, 1), (evals, undone))
undotoast._words.clear()
aqt.mw = main

PAGE = """<!doctype html><html><head><style>body{margin:0;font-family:sans-serif}</style>%s</head>
<body><div id=qa style="padding:20px;height:2000px">Card text</div>%s</body></html>"""
PANEL = '<div id="rt-panel" style="position:fixed;right:8px;bottom:6px;width:170px;height:48px;background:#ddd"></div>'


async def toast(extra, night=False):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await (await browser.new_context(viewport={"width": 462, "height": 760})).new_page()
        page.on("pageerror", lambda e: print("page error:", e))
        await page.set_content(PAGE % (assets.style("review/undotoast.css") + assets.script("review/undotoast.js"), extra))
        await page.evaluate("() => { window.sent = []; window.pycmd = (c) => window.sent.push(c); }")
        if night:
            await page.evaluate("document.documentElement.classList.add('night-mode')")
        info = dict(undotoast.info(rev, 3), ms=600)
        await page.evaluate(f"kcUndoToast({json.dumps(info)})")
        await page.wait_for_timeout(260)
        box = await page.evaluate("(() => { const r = document.getElementById('kc-undo').getBoundingClientRect();"
                                  " return [r.left, r.right, r.bottom, getComputedStyle(document.getElementById('kc-undo')).opacity,"
                                  " document.querySelector('#kc-undo .kc-name').textContent]; })()")
        await page.screenshot(path=os.path.join(OUT, f"toast-{'dark' if night else 'light'}{'-panel' if extra else ''}.png"))
        await page.wait_for_timeout(700)
        gone = await page.evaluate("getComputedStyle(document.getElementById('kc-undo')).opacity")
        await page.evaluate(f"kcUndoToast({json.dumps(info)})")
        await page.wait_for_timeout(200)
        await page.click("#kc-undo .kc-undo")  # (-135: Edit is before it)
        sent = await page.evaluate("window.sent")
        after = await page.evaluate("document.getElementById('kc-undo').classList.contains('kc-on')")
        await browser.close()
    return box, gone, sent, after


box, gone, sent, after = asyncio.run(toast(""))
check("the capsule at the bottom, centred", abs((box[0] + box[1]) / 2 - 231) < 2 and abs(box[2] - (760 - 14)) < 2
      and box[3] == "1" and box[4] == "Good", box)
check("it goes by itself", gone == "0", gone)
check("Undo sends kc-undo and hides it", [c for c in sent if not c.startswith("kc-undo-line:")] == ["kc-undo"]
      and after is False, (sent, after))  # (-53: the page also says where the capsule sits)
box2, *_ = asyncio.run(toast(PANEL))
check("above another add-on's panel at the bottom", box2[2] < 760 - 48 - 6, box2)
asyncio.run(toast("", night=True))

# ---- sync when leaving and coming back ---------------------------------------------------------------
calls = []


class FakeOp:
    def __init__(self, parent, op, success):
        self.op, self.success, self.fail = op, success, None

    def failure(self, fn):
        self.fail = fn
        return self

    def run_in_background(self):
        try:
            out = self.op(mw.col)
        except Exception as e:  # noqa: BLE001
            self.fail(e)
            return
        self.success(out)


import aqt.operations  # noqa: E402

aqt.operations.QueryOp = FakeOp


class Out:
    NO_CHANGES = 0

    def __init__(self, required=0, remote=False):
        self.required, self.remote_collection_changed, self.host_number, self.new_endpoint = required, remote, 3, ""


outs = []
changes = [True]
mw = types.SimpleNamespace(
    state="deckBrowser",
    col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: changes[0]),
                              sync_collection=lambda auth, media: calls.append(("quiet", auth, media)) or outs.pop(0)),
    pm=types.SimpleNamespace(sync_auth=lambda: "AUTH", set_host_number=lambda n: calls.append(("host", n)),
                             set_current_sync_url=lambda u: None),
    can_auto_sync=lambda: True, progress=types.SimpleNamespace(busy=lambda: False), _background_op_count=0,
    media_syncer=types.SimpleNamespace(is_syncing=lambda: False),
    _refresh_after_sync=lambda: None,
    _sync_collection_and_media=lambda after: calls.append(("anki",)))
aqt.mw = mw
new = [1]
sync138.answers(mw, lambda: new[0])  # (-138: it is asked first whether there is anything to sync)
held = []
autosync._hold = lambda on_: held.append(on_)
autosync.online = lambda: True
clock = [1000.0]
autosync.clock.now = lambda: clock[0]
autosync.LEAVE_MS = 0  # (-91: the wait before the quiet sync is t91's)


def leave():
    autosync._app_state(Qt.ApplicationState.ApplicationInactive)
    autosync._app_state(Qt.ApplicationState.ApplicationSuspended)
    QTest.qWait(30)


def come_back(after_s):
    clock[0] += after_s
    autosync._app_state(Qt.ApplicationState.ApplicationInactive)
    autosync._app_state(Qt.ApplicationState.ApplicationActive)
    QTest.qWait(autosync.SETTLE_MS + 150)


outs.append(Out())
leave()
check("leaving with changes: a quiet sync of the cards (no media)", calls[:1] == [("quiet", "AUTH", False)]
      and held == [True, False], (calls, held))
check("AnkiWeb's host kept", ("host", 3) in calls)
calls.clear()
come_back(60)
check("back after a minute: no sync", calls == [], calls)
leave()
calls.clear()
changes[0] = False
come_back(6 * 60)
check("back after 6 minutes: Anki's own sync", calls == [("anki",)], calls)
calls.clear()
new[0] = 0
leave()
come_back(6 * 60)
check("-138: ... and none when nothing is new", calls == [], calls)
new[0] = 1
leave()
check("leaving without changes: nothing", calls == [], calls)
come_back(30)
# AnkiWeb wants a full sync: never done quietly, asked when back
changes[0] = True
outs.append(Out(required=1))
calls.clear()
leave()
check("full sync needed: the quiet one stops there", calls[:1] == [("quiet", "AUTH", False)] and autosync._state.attention)
calls.clear()
come_back(20)
check("... and Anki's own sync (which asks) when back, even soon", calls == [("anki",)], calls)
# the other devices' changes came down: refresh when back
outs.append(Out(remote=True))
leave()
calls.clear()
come_back(20)
check("remote changes: Anki's sync when back (screens and RWKV refreshed)", calls == [("anki",)], calls)
# a failed quiet sync: try again when back
mw.col.sync_collection = lambda a, m: (_ for _ in ()).throw(RuntimeError("network"))
held.clear()
leave()
check("a failed quiet sync lets go of the background time", held == [True, False], held)
calls.clear()
come_back(10)
check("... and syncs when back", calls == [("anki",)], calls)
mw.col.sync_collection = lambda auth, media: calls.append(("quiet", auth, media)) or Out()
# during a review: waits for its end
leave()
calls.clear()
mw.state = "review"
come_back(10 * 60)
check("back during a review: no sync yet", calls == [] and autosync._state.waiting, calls)
mw.state = "overview"
autosync._state_changed("overview", "review")
QTest.qWait(autosync.SETTLE_MS + 150)
check("... the review ends: sync", calls == [("anki",)], calls)
mw.state = "deckBrowser"
# conditions
calls.clear()
mw.can_auto_sync = lambda: False
leave()
come_back(10 * 60)
check("Anki's auto sync off: nothing", calls == [], calls)
mw.can_auto_sync = lambda: True
setting(auto_sync=False)
leave()
come_back(10 * 60)
check("setting off: nothing", calls == [], calls)
setting(auto_sync=True)
mw.progress.busy = lambda: True
leave()
come_back(10 * 60)
check("busy: nothing yet", calls == [], calls)
mw.progress.busy = lambda: False
# -69: up to -68 a busy Anki (a media sync, a backup started by an overdue timer) dropped it
QTest.qWait(autosync.BUSY_MS + 150)
check("... once Anki's other work is done: the sync", calls == [("anki",)], calls)
calls.clear()
autosync.online = lambda: False
leave()
come_back(10 * 60)
check("offline: nothing", calls == [], calls)
autosync.online = lambda: True
autosync._state.left = None
autosync._app_state(Qt.ApplicationState.ApplicationActive)
QTest.qWait(autosync.SETTLE_MS + 150)
check("first start (never left): nothing", calls == [], calls)

# ---- the screen while reviewing ------------------------------------------------------------------------
screen = []
uikit.keep_screen_on = lambda keep: screen.append(keep) or True
awake._now = awake._Awake()
awake.IDLE_MS = 300
setting(keep_awake=False, awake_review=True)
mw.state = "review"
awake._state_changed("review", "overview")
check("reviewing: the screen stays on", screen == [True], screen)
awake._card()
awake._card()
check("each card: no new call to iOS", screen == [True], screen)
QTest.qWait(450)
check("3 minutes without a card: it locks as usual", screen == [True, False], screen)
awake._card()
check("the next card: on again", screen == [True, False, True], screen)
mw.state = "overview"
awake._state_changed("overview", "review")
check("leaving the review: off", screen[-1] is False, screen)
setting(keep_awake=True)
awake.apply()
check("Keep Screen On: on outside reviews too", screen[-1] is True)
setting(keep_awake=False, awake_review=False)
mw.state = "review"
awake._state_changed("review", "overview")
check("While Reviewing off: off", screen[-1] is False, screen)
mw.state = "deckBrowser"

# ---- the settings pages ------------------------------------------------------------------------------
setting(awake_review=True)
from overlaps import issues  # noqa: E402
from kioku.custom.settings import whatsnew  # noqa: E402

prefs = env.preferences()
env.settle()
phone = prefs.kioku_phone
for title, row in (("Answer Bar", "Undo and Edit After Answering"),
                   ("Start and Sync", "Sync When You Leave and Return"),
                   ("General", "Keep Screen On")):
    phone.go(title)
    env.settle()
    page = phone._pages[title]
    from aqt.qt import QLabel  # noqa: E402

    found = [lb for lb in page.scroll.widget().findChildren(QLabel) if lb.text() == row]
    check(f"{title}: {row}", len(found) == 1)
    bad = issues(prefs)
    check(f"{title}: laid out cleanly", not bad, bad[:3])
    env.shot(prefs, f"page-{title.replace(' ', '-')}", OUT)
    prefs.kioku_nav.back()
    env.settle()
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
