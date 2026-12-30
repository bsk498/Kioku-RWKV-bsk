"""-127, the kit's core and the app itself (core/, system/): what was wrong there, each checked by what the user or the rest
of the kit gets. Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t127_system.py
"""

import gc
import os
import sys
import tempfile
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, *more):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else more, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env()
mw, col = env.mw, env.mw.col
import aqt  # noqa: E402
import kioku_platform  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.main import AnkiQt  # noqa: E402
from aqt.qt import QTimer, QUrl  # noqa: E402
from PyQt6 import sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.ankiwebsync  # noqa: E402
import kioku.custom as kit  # noqa: E402
from kioku.custom.core import patch  # noqa: E402
from kioku.custom.system import openin, speed  # noqa: E402

mw.progress.single_shot = lambda _ms, step, *_more: QTimer.singleShot(0, step)

# --- patch: two features after one function ---------------------------------------------------------------------------


class Anki:
    def draws(self):
        return "drawn"

    @classmethod
    def made(cls, *parts):
        return (cls.__name__, *parts)


told = []
patch.after(Anki, "draws", lambda: told.append("one"))
patch.after(Anki, "draws", lambda: told.append("two"))
Anki().draws()
check("two features that follow one function of Anki's are both told", sorted(told) == ["one", "two"], told)


@patch.around(Anki, "made")
def made(plain, *parts):
    return plain(*parts)


check(
    "a class's method keeps its class and its arguments, called on an object too",
    Anki.made(1) == Anki().made(1) == ("Anki", 1),
    Anki.made(1),
    Anki().made(1),
)

# --- a file opened from another app while the collection is away for a moment -----------------------------------------
got = []
mw.onAppMsg = got.append
mw.progress.busy = lambda: False
mw.state = "deckBrowser"
mw.col = None  # (another collection is being imported in its place: no profile opens after it)
with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "Anatomy.apkg")
    open(path, "wb").write(b"x")
    openin.take(QUrl.fromLocalFile(path))
QTest.qWait(50)
check("a deck opened while the collection is replaced waits", got == [], got)
mw.col = col
QTest.qWait(900)
check("... and is imported once that is over", [os.path.basename(path) for path in got] == ["Anatomy.apkg"], got)

# --- App Speed switched off and on again ------------------------------------------------------------------------------
kit.config.save({"speed": True})
gui_hooks.profile_did_open()
QTest.qWait(50)
check("what stays for good is set aside from Python's clean-up", gc.get_freeze_count() > 10_000, gc.get_freeze_count())
kit.config.save({"speed": False})
speed.apply()
check("... App Speed off: as Python has it", gc.get_freeze_count() == 0)
kit.config.save({"speed": True})
speed.apply()
QTest.qWait(50)
check("... on again: at once, not from the next start", gc.get_freeze_count() > 10_000, gc.get_freeze_count())

# --- the hours between backups are the profile's own ------------------------------------------------------------------
asked = []
window = types.SimpleNamespace(state="deckBrowser", _create_backup_with_progress=lambda **_how: asked.append(1))
os.makedirs(os.path.join(env.tmp, "backups"), exist_ok=True)
note = col.new_note(col.models.by_name("Basic"))
note["Front"] = "backed up"
col.add_note(note, 1)
check(
    "a backup is made",
    col.create_backup(backup_folder=os.path.join(env.tmp, "backups"), force=True, wait_for_completion=True),
)
AnkiQt.on_periodic_backup_timer(window)
check("... and the next one waits for its hours", asked == [])
gui_hooks.profile_did_open()
AnkiQt.on_periodic_backup_timer(window)
check("... but another profile opened since has had none", asked == [1], asked)

# --- what must hold when something fails ------------------------------------------------------------------------------
from kioku.custom.system import autosync, opening, openingscreen, pagescripts  # noqa: E402


class Still(openingscreen.QPropertyAnimation):
    """A fade that never ends."""

    def start(self, *_policy):
        pass


gone = []
openingscreen.QPropertyAnimation, own = Still, openingscreen.QPropertyAnimation
screen = openingscreen.Screen(False, "", lambda: True, lambda: gone.append(1))
screen.start()
screen.finish("ready")
QTest.qWait(openingscreen.FADE_MS + openingscreen.FADE_LATE_MS + 150)
check("the opening screen goes even if its fade never ends", gone == [1] and sip.isdeleted(screen), gone)
openingscreen.QPropertyAnimation = own
gone.clear()
screen = openingscreen.Screen(False, "", lambda: True, lambda: gone.append(1))
screen.start()
screen.finish("ready")
QTest.qWait(openingscreen.FADE_MS + openingscreen.FADE_LATE_MS + 150)
check("... and once, when it does", gone == [1], gone)


def broken(*_args):
    raise RuntimeError("not now")


screens, openingscreen.QGuiApplication = openingscreen.QGuiApplication, types.SimpleNamespace(primaryScreen=broken)
opening._screen = None
try:
    screen = opening.show()
    check(
        "an opening screen that can't be measured still goes by itself",
        screen.limit.isActive() and screen.check.isActive(),
    )
except RuntimeError as e:
    check("an opening screen that can't be measured still goes by itself", False, e)
openingscreen.QGuiApplication = screens
opening._screen, opening._waiting = None, types.SimpleNamespace()  # (Anki's progress, with other names after an update)
try:
    opening._gone()
    check("... and Anki's sync box is only left out if an update changed it", opening._waiting is None)
except AttributeError as e:
    check("... and Anki's sync box is only left out if an update changed it", False, e)
opening._waiting = types.SimpleNamespace(_levels=1, _win=object(), _shown=0, _showWin=broken)
try:
    opening._gone()
    stopped = None
except RuntimeError as e:
    stopped = e
check(
    "the sync's box can't be shown as the opening screen goes: no error window at the start", stopped is None, stopped
)

mods = {name: sys.modules.get(name) for name in ("kioku_platform.webview", "rubicon", "rubicon.objc")}
sys.modules |= {
    "kioku_platform.webview": types.SimpleNamespace(WebView=type("WebView", (), {})),  # (an update moved evaluate)
    "rubicon": types.SimpleNamespace(),
    "rubicon.objc": types.SimpleNamespace(at=str),
}
steps, real_after = [], pagescripts.after_backend
pagescripts.after_backend = lambda _feature, step: steps.append(step)
try:
    pagescripts.install()
except AttributeError:
    pass
pagescripts.after_backend = real_after
for name, mod in mods.items():
    if mod is None:
        del sys.modules[name]
    else:
        sys.modules[name] = mod
check(
    "Kioku's evaluate moved: still nothing drawn under the pages, and Show Answer asks no page",
    steps == [pagescripts._patch_hidden_drawing, pagescripts._patch_typed_answer],
    steps,
)


held = []
kiokus = types.ModuleType("kioku.ankiwebsync")  # (without hold: an update moved it)
sys.modules["kioku.ankiwebsync"] = kioku.ankiwebsync = kiokus
kioku_platform.ankiweb_sync_running = held.append
autosync._hold(True)
autosync._hold(False)
check("the background time is asked of iOS's task itself if Kioku's hold is gone", held == [True, False], held)
held.clear()
autosync._hold = held.append
autosync.wanted = autosync.online = lambda *_mw: True
autosync.busy = lambda _mw: False
autosync.local_changes = broken
autosync._state.front = False
autosync._quiet_sync()
check("a sync on leaving that can't look at the collection gives the background time back", held == [False], held)
out = types.SimpleNamespace(host_number=1, new_endpoint="", required=1, NO_CHANGES=0)
autosync._state.attention = False
autosync._quiet_done(types.SimpleNamespace(pm=types.SimpleNamespace(set_host_number=broken)), 0.0, 0, out)
check("... and a full sync AnkiWeb asks for is remembered, whatever else fails", autosync._state.attention)

# --- a name that an update moved takes its own part along, no more ----------------------------------------------------
from kioku.custom.system import battery, quietaudio, soundend  # noqa: E402


def attempt(step, *args):
    try:
        step(*args)
    except AttributeError:
        pass  # (start.run logs it and names it in Diagnostics)


class Moved:
    """AnkiQt without fade_out_webview."""

    def onRefreshTimer(self):  # noqa: N802
        pass

    def on_periodic_backup_timer(self):
        pass


aqt.main.AnkiQt = Moved
hooks = [len(gui_hooks.main_window_did_init._hooks), len(gui_hooks.sync_will_start._hooks)]
attempt(battery.install)
aqt.main.AnkiQt = AnkiQt
now = [len(gui_hooks.main_window_did_init._hooks), len(gui_hooks.sync_will_start._hooks)]
check(
    "no dimming to leave out: a refresh held while away is still made up for", now == [n + 1 for n in hooks], hooks, now
)

app = aqt.AnkiApp
del aqt.AnkiApp
hooks = len(gui_hooks.main_window_did_init._hooks)
attempt(openin.install)
aqt.AnkiApp = app
check(
    "no app event to listen to: files still come in the other ways",
    len(gui_hooks.main_window_did_init._hooks) == hooks + 1,
)


class Player:
    """Kioku's sound player without _poll."""

    def play(self, _tag, _done):
        pass

    toggle_pause = seek_relative = play


plain = Player.play
attempt(soundend.patch_class, Player, None)
check("no end check to change: Kioku's player stays as it is, all of it", Player.play is plain)

sound, setup = aqt.sound, lambda *_args: None
aqt.sound = types.SimpleNamespace(
    setup_audio=setup,
    cleanup_audio=setup,
    av_refs_to_play_icons=setup,
    AVPlayer=type("AVPlayer", (), {"play_tags": setup}),
)
attempt(quietaudio._patch)
check("... and so does Anki's, if its queue has changed", aqt.sound.setup_audio is setup)
aqt.sound = sound

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)  # (no Qt teardown: the web engine can crash on the way out)
