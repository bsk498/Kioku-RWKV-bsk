"""-126: the deck list and the sync on leaving. The background time asked for as Kioku leaves is given back without ending
the time of a sync that is still running (autosync, with Kioku's own ankiwebsync), and Text Size > Decks is on the page of a
finished deck too (pagetext). Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright.

    python3 t126_decks.py
"""
import asyncio
import importlib.util
import os
import sys
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku  # noqa: E402
import kioku.custom as kit  # noqa: E402
from kioku.custom.system import autosync  # noqa: E402

real_mw = aqt.mw

# --- the background time, with Kioku's own ankiwebsync over a platform that writes down what it is told -------
State = Qt.ApplicationState
told = []
sys.modules["kioku_platform"].ankiweb_sync_running = lambda running, title="": told.append(running)
spec = importlib.util.spec_from_file_location("kioku.ankiwebsync", os.path.join(paths.need_app(), "app", "kioku", "ankiwebsync.py"))
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)
sync.STOP_DELAY_MS = 20
sys.modules["kioku.ankiwebsync"] = kioku.ankiwebsync = sync

busy = [True]
aqt.mw = types.SimpleNamespace(
    state="deckBrowser", can_auto_sync=lambda: True, progress=types.SimpleNamespace(busy=lambda: busy[0]),
    _background_op_count=0, media_syncer=types.SimpleNamespace(is_syncing=lambda: False),
    col=types.SimpleNamespace(db=types.SimpleNamespace(scalar=lambda q: False)),
    pm=types.SimpleNamespace(sync_auth=lambda: "AUTH", meta=real_mw.pm.meta))
autosync.online = lambda: True
autosync.LEAVE_MS = 100

sync._on_collection(True)  # (sync_will_start: Sync was tapped)
autosync._app_state(State.ApplicationSuspended)
QTest.qWait(250)
check("left during a sync: the wait is over, the sync keeps its background time", autosync._state.soon is None
      and told and told[-1] is True, told)
autosync._app_state(State.ApplicationActive)
autosync._app_state(State.ApplicationSuspended)
autosync._app_state(State.ApplicationActive)
QTest.qWait(80)
check("back within the wait: the sync keeps it too", told[-1] is True, told)
sync._on_collection(False)  # (sync_did_finish)
QTest.qWait(80)
check("... and it ends with the sync", told[-1] is False, told)

told.clear()
autosync._app_state(State.ApplicationSuspended)
check("no sync, Anki busy: the time is asked for", told == [True], told)
QTest.qWait(250)
check("... and given back when there is nothing to send", told == [True, False], told)
autosync._state.left = None
aqt.mw = real_mw

# --- a finished deck's page: loaded by its address, only the style hook runs for it ---------------------------
from aqt.overview import Overview  # noqa: E402
from aqt.webview import AnkiWebViewKind  # noqa: E402


class Main:
    """The main web view: a page by its address, then Anki's word that its style is in."""

    title = AnkiWebViewKind.MAIN.value

    def __init__(self):
        self.js = []

    def load_sveltekit_page(self, _path):
        self.js.clear()
        gui_hooks.webview_did_inject_style_into_page(self)

    def eval(self, js):
        self.js.append(js)

    def text_size(self):
        return [js for js in self.js if "kc-text" in js]


web = aqt.mw.web = Main()
view = Overview.__new__(Overview)
view.mw, view.web = aqt.mw, web
aqt.mw.state = "overview"
kit.config.save({"decks_text": 100})
view._show_finished_screen()
check("100%: a finished deck's page is left alone", web.text_size() == [], web.js)
kit.config.save({"decks_text": 150})
view._show_finished_screen()
sized = web.text_size()
check("150%: a finished deck's page has the size", len(sized) == 1 and "150%" in sized[0], web.js)
aqt.mw.state = "review"
web.load_sveltekit_page("congrats")
check("... no other page of the main window", web.text_size() == [], web.js)
aqt.mw.state = "overview"
other = Main()
other.load_sveltekit_page("congrats")
check("... nor another web view", other.text_size() == [], other.js)



async def drawn():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await browser.new_page()
        await page.set_content("<p>Congratulations! You have finished this deck for now.</p>")
        for js in sized:
            await page.evaluate(js)
        got = await page.evaluate("getComputedStyle(document.documentElement).webkitTextSizeAdjust")
        check("... and the page takes it", got == "150%", got)


asyncio.run(drawn())
print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
