"""-52: the deck list's RWKV pass started once the list is drawn (the fork's real
Reviewer.run_deck_count_refresh), and card sounds' end checked near the end (Kioku's real
AVFoundation player code with stand-ins for AVFoundation). Needs KIOKU_APP and KIOKU_REAL.

    python3 t52.py
"""
import logging
import os
import sys
import threading
import time
import types
from concurrent.futures import Future

import paths

paths.fakes(real_aqt=True)
import anki.lang  # noqa: E402

anki.lang.set_lang("en_US")
import aqt  # noqa: E402
from aqt.qt import QApplication, QTimer, Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

app = QApplication.instance() or QApplication(["t52"])
from kioku import custom  # noqa: E402
import kioku.custom.core.start  # noqa: E402
from kioku.custom.decks import deckcounts  # noqa: E402
from kioku.custom.system import soundend  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


class Db:
    def execute(self, *a):
        pass

    def commit(self):
        pass


pm = types.SimpleNamespace(meta={custom.config.KEY: {}}, db=Db(), _pickle=lambda m: b"")
web = types.SimpleNamespace(_domDone=True)
mw = types.SimpleNamespace(pm=pm, app=app, state="deckBrowser", deckBrowser=types.SimpleNamespace(web=web))
aqt.mw = mw
custom.core.start._backend_ready = True
custom.config._cache = None


def setting(**kw):
    custom.config.settings().update(kw)


logs = []


class Catch(logging.Handler):
    def emit(self, record):
        logs.append(record.getMessage())


for name in ("kioku.custom.decks.deckcounts", "kioku.custom.system.soundend"):
    logging.getLogger(name).addHandler(Catch())
    logging.getLogger(name).setLevel(logging.INFO)

check("defaults on", custom.config.DEFAULTS["late_deck_counts"] is True and custom.config.DEFAULTS["sound_end_check"] is True)
check("in the module list", {"decks.deckcounts", "system.soundend"} <= set(custom.core.start.FEATURES))

# ---- deck list counts ---------------------------------------------------------------------------
from aqt.reviewer import Reviewer  # noqa: E402

fork = Reviewer.run_deck_count_refresh
deckcounts._patch()
check("patched", Reviewer.run_deck_count_refresh is not fork)
deckcounts._patch()
check("idempotent", Reviewer.run_deck_count_refresh.__wrapped__ is fork)

active = {"yes": True}
deckcounts.in_front = lambda: active["yes"]


def reviewer():
    return types.SimpleNamespace(mw=mw)


ran = []


def refresh(tag):
    return lambda: ran.append((tag, time.monotonic()))


def ask(r, tag):
    t = time.monotonic()
    Reviewer.run_deck_count_refresh(r, refresh(tag))
    return t


def wait_for(cond, ms=2000):
    end = time.monotonic() + ms / 1000
    while not cond() and time.monotonic() < end:
        QTest.qWait(10)
    return cond()


# on, page loaded: starts after MIN_MS, not at once
r = reviewer()
t0 = ask(r, "a")
check("not at once", ran == [])
wait_for(lambda: ran)
delay = (ran[0][1] - t0) * 1000 if ran else -1
# (Qt's coarse timers may be 5 % early)
check("started after about 250 ms", ran and 237 <= delay <= 400, delay)
check("logged once", any("first pass started" in m for m in logs), logs)

# page still loading: waits for it, up to MAX_MS
ran.clear()
web._domDone = False
t0 = ask(r, "b")
QTest.qWait(400)
check("page loading: not yet", ran == [])
web._domDone = True
wait_for(lambda: ran)
delay = (ran[0][1] - t0) * 1000 if ran else -1
check("... starts once the page has loaded", ran and 390 <= delay <= 520, delay)
ran.clear()
web._domDone = False
t0 = ask(r, "c")
wait_for(lambda: ran, 2500)
delay = (ran[0][1] - t0) * 1000 if ran else -1
check("page never loads: starts by 1 s", ran and 990 <= delay <= 1150, delay)
web._domDone = True

# drawn again (or a deck tapped) before it starts: only the newest runs
ran.clear()
ask(r, "old")
QTest.qWait(100)
ask(r, "new")
wait_for(lambda: ran)
QTest.qWait(400)
check("superseded pass never starts", [t for t, _ in ran] == ["new"], ran)

# Kioku in the background: waits until it is back, then 250 ms
ran.clear()
active["yes"] = False
ask(r, "bg")
QTest.qWait(500)
check("background: held", ran == [] and deckcounts._pass.held)
active["yes"] = True
t0 = time.monotonic()
deckcounts._app_state(Qt.ApplicationState.ApplicationActive)
wait_for(lambda: ran)
delay = (ran[0][1] - t0) * 1000 if ran else -1
check("... starts 250 ms after coming back", ran and 237 <= delay <= 400, delay)
deckcounts._app_state(Qt.ApplicationState.ApplicationActive)  # nothing pending: nothing happens
QTest.qWait(300)
check("... nothing more", len(ran) == 1)

# the fork's own check still applies: a review's re-score still running
ran.clear()
r2 = reviewer()
r2._rwkv_queue_refresh_in_flight = True
ask(r2, "inflight")
QTest.qWait(400)
check("re-score running: the fork keeps it for later", ran == [] and callable(getattr(r2, "_deferred_deck_count_refresh", None)))
r2._deferred_deck_count_refresh()
check("... and it is the same pass", [t for t, _ in ran] == ["inflight"])

# off, or not the deck list: at once
ran.clear()
setting(late_deck_counts=False)
ask(r, "off")
check("off: at once", [t for t, _ in ran] == ["off"])
setting(late_deck_counts=True)
ran.clear()
mw.state = "overview"
ask(r, "overview")
check("not on the deck list: at once (the fork decides)", [t for t, _ in ran] == ["overview"])
mw.state = "deckBrowser"

# an error in the fork's pass goes to the log, not Anki's error window
logs.clear()


def boom():
    raise ValueError("pass")


Reviewer.run_deck_count_refresh(r, boom)
QTest.qWait(400)
check("error logged", any("the fork's pass" in m for m in logs), logs)

# a stale pass the fork is handed bails at once (what a pass started late meets)
import aqt.rwkv_scheduler as rs  # noqa: E402

queued, done = [], []
fake_mw = types.SimpleNamespace(taskman=types.SimpleNamespace(run_in_background=lambda *a, **k: queued.append(a)),
                                progress=types.SimpleNamespace(single_shot=lambda *a, **k: None))
rs.prepare_deck_browser_rwkv_counts_incrementally(fake_mw, [1, 2, 3], should_continue=lambda: False,
                                                   on_update=lambda *a: None, on_done=done.append)
check("fork: a stale pass ends without work", queued == [] and done == [True], (queued, done))


# what it is for: a main-thread collection read just after the list asked doesn't wait
def lock_wait(late):
    setting(late_deck_counts=late)
    col = threading.Lock()
    waits = []

    def fork_pass():
        def work():
            with col:
                time.sleep(0.5)

        threading.Thread(target=work, daemon=True).start()
        time.sleep(0.01)

    def read():  # an add-on's config read on the main thread as the page loads
        t = time.monotonic()
        with col:
            pass
        waits.append((time.monotonic() - t) * 1000)

    Reviewer.run_deck_count_refresh(r, fork_pass)
    QTimer.singleShot(100, read)
    wait_for(lambda: waits, 3000)
    QTest.qWait(800)
    return waits[0] if waits else -1


before, after = lock_wait(False), lock_wait(True)
check("a read 100 ms after the list asked: waited before", before > 300, before)
check("... not now", after < 30, after)
setting(late_deck_counts=True)
print(f"main-thread read 100 ms after the deck list asked: waited {before:.0f} ms before, {after:.0f} ms now")

# ---- sounds -------------------------------------------------------------------------------------
check("next_ms: long sound, 1 s ahead", soundend.next_ms(4.0, 0.0, 1.0) == 1000)
check("next_ms: near the end", soundend.next_ms(4.0, 3.5, 1.0) == 510)
check("next_ms: at least 20 ms", soundend.next_ms(4.0, 4.0, 1.0) == 20 and soundend.next_ms(4.0, 5.0, 1.0) == 20)
check("next_ms: speed", soundend.next_ms(4.0, 3.5, 2.0) == 260)
check("next_ms: no speed reported", soundend.next_ms(4.0, 3.5, 0.0) == 510)

# Kioku's real player code (kioku_platform/audio.py) with AVFoundation stood in
DUR = {"s": 0.6}


class Native:
    def __init__(self):
        self.duration, self.rate, self._at, self._t0, self._playing = DUR["s"], 1.0, 0.0, 0.0, False

    @property
    def currentTime(self):
        if self._playing:
            return min(self.duration, self._at + (time.monotonic() - self._t0) * self.rate)
        return self._at

    @property
    def isPlaying(self):
        return self._playing and self.currentTime < self.duration

    def prepareToPlay(self):
        return True

    def play(self):
        self._t0, self._playing = time.monotonic(), True
        NATIVE["started"] = self._t0

    def pause(self):
        self._at, self._playing = self.currentTime, False

    def stop(self):
        self._playing = False

    def setCurrentTime_(self, t):
        self._at, self._t0 = t, time.monotonic()


NATIVE = {}


class Stub:
    def __getattr__(self, name):
        return lambda *a, **k: self


class AVAudioPlayer:
    @staticmethod
    def alloc():
        return types.SimpleNamespace(initWithContentsOfURL_error_=lambda url, err: Native())


classes = {"AVAudioPlayer": AVAudioPlayer, "AVAudioSession": Stub(), "NSURL": Stub()}
objc = types.ModuleType("kc_objc")
objc.CGPoint = objc.CGRect = objc.CGSize = object
objc.ObjCClass = lambda name: classes[name]
objc.at = lambda s: s
runtime = types.ModuleType("kc_objc_runtime")
runtime.load_library = lambda name: None
fakeweb = types.ModuleType("kc_fake_webview")
fakeweb.AT_DOCUMENT_START = 0
fakeweb.WebView = type("WebView", (), {"BRIDGE": ""})


def fake_prop(obj, name):  # rubicon's prop: a plain getter comes back as a method
    value = getattr(obj, name)
    return value() if callable(value) else value


fakeweb.prop = fake_prop
sys.modules.update({"kc_objc": objc, "kc_objc_runtime": runtime, "kc_fake_webview": fakeweb})
source = open(os.path.join(os.environ["KIOKU_APP"], "app", "kioku_platform", "audio.py"), encoding="utf-8").read()
for old, new in (("from rubicon.objc.runtime import", "from kc_objc_runtime import"),
                 ("from rubicon.objc import", "from kc_objc import"),
                 ("from .webview import", "from kc_fake_webview import")):
    check(f"Kioku's audio.py still has: {old}", old in source)
    source = source.replace(old, new)
audio = types.ModuleType("kc_audio_real")
exec(compile(source, "audio.py", "exec"), audio.__dict__)
LOOKS = [0]
own_poll = audio.AVFoundationPlayer._poll


def counted(self):
    LOOKS[0] += 1
    own_poll(self)


audio.AVFoundationPlayer._poll = counted
soundend.patch_class(audio.AVFoundationPlayer, audio.prop)
check("player patched", audio.AVFoundationPlayer._poll.__wrapped__ is counted)
wrapped = audio.AVFoundationPlayer._poll
soundend.patch_class(audio.AVFoundationPlayer, audio.prop)
check("idempotent", audio.AVFoundationPlayer._poll is wrapped)

from anki.sound import SoundOrVideoTag  # noqa: E402


def play_once(seconds, on=True):
    setting(sound_end_check=on)
    DUR["s"] = seconds
    player = audio.AVFoundationPlayer(None, "/tmp")
    ended = []
    checks = LOOKS[0]
    player.play(SoundOrVideoTag(filename="a.mp3"), lambda: ended.append(time.monotonic()))
    wait_for(lambda: ended, int(seconds * 1000) + 1500)
    late = (ended[0] - NATIVE["started"] - seconds) * 1000 if ended else -1
    return LOOKS[0] - checks, late, player


n_off, late_off, _ = play_once(0.6, on=False)
n_on, late_on, p = play_once(0.6)
check("off: Kioku's 100 ms checks", n_off >= 5, n_off)
check("on: one or two checks for 0.6 s", 1 <= n_on <= 2, n_on)
check("on: end noticed within 40 ms", 0 <= late_on <= 40, late_on)
check("on: precise timer", p._timer.timerType() == Qt.TimerType.PreciseTimer)
n_long, late_long, _ = play_once(2.5)
check("2.5 s sound: 3–4 checks", 3 <= n_long <= 4, n_long)
check("... end noticed within 40 ms", 0 <= late_long <= 40, late_long)
print(f"0.6 s sound: {n_off} checks, end noticed {late_off:.0f} ms late before; {n_on} checks, {late_on:.0f} ms now; "
      f"2.5 s: {n_long} checks, {late_long:.0f} ms")

# pause, resume, seek forward: still ends right
setting(sound_end_check=True)
DUR["s"] = 2.0
player = audio.AVFoundationPlayer(None, "/tmp")
ended = []
player.play(SoundOrVideoTag(filename="a.mp3"), lambda: ended.append(time.monotonic()))
QTest.qWait(100)
player.toggle_pause()
check("paused: no checks", not player._timer.isActive())
QTest.qWait(300)
check("paused: not ended", ended == [])
player.toggle_pause()
check("resumed: checking again", player._timer.isActive() and player._timer.interval() == 1000)
player.seek_relative(1.6)  # 1.7 s of 2.0: about 0.3 s left
check("seek: next check worked out again", 280 <= player._timer.interval() <= 330, player._timer.interval())
t = time.monotonic()
wait_for(lambda: ended, 1500)
check("... ends about 0.3 s later", ended and 0.27 <= ended[0] - t <= 0.4, ended and ended[0] - t)

# stop mid-sound: Kioku's stop, no stray checks
player.play(SoundOrVideoTag(filename="a.mp3"), lambda: None)
player.stop()
check("stopped: no checks", not player._timer.isActive())

# off mid-way: back to 100 ms at the next check
player = audio.AVFoundationPlayer(None, "/tmp")
DUR["s"] = 3.0
player.play(SoundOrVideoTag(filename="a.mp3"), lambda: None)
check("on: first check 1 s ahead", player._timer.interval() == 1000)
setting(sound_end_check=False)
player.seek_relative(0)
check("off: Kioku's 100 ms", player._timer.interval() == 100)
player.stop()
setting(sound_end_check=True)

# not on iOS (no rubicon, no Kioku player): nothing installed, no error
soundend._patch()
check("offscreen: no player, no error", True)

# ---- settings page and What's New --------------------------------------------------------------
from kioku.custom.settings import whatsnew  # noqa: E402

src = paths.settings_source()
check("late deck counts and sound end check always on, no rows (-57)",
      '"Counts After the List Shows"' not in src and '"Check Near the End"' not in src)
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)  # -52 itself dropped from it in -55
check("version: -52 or later", int(custom.VERSION.rsplit("-", 1)[1]) >= 52)
from kioku.custom.core import compat  # noqa: E402

found = compat.check()
check("compat: deck list counts point found", not [p for p in found if "deck list counts" in p], found)
check("compat: no sound complaint offscreen", not [p for p in found if "sound end" in p], found)
patch_src = open(os.path.join(paths.HERE, "..", "tools", "ipa", "points.py"), encoding="utf-8").read()
check("patch_ipa checks the new points", "deck list counts after drawing" in patch_src and "sound end check" in patch_src)

print(f"{N[0] - len(FAILS)}/{N[0]} checks passed")
sys.exit(1 if FAILS else 0)
