"""-40: RWKV's saved state across installs (the fork's real aqt.rwkv_scheduler), the launch
bar check, the per-answer warning filter, Dark Mode off, the stall watchdog across a
suspension, and Preferences styled once. Needs KIOKU_APP and KIOKU_REAL."""
import hashlib
import logging
import os
import sys
import tempfile
import time
import types

import paths

paths.fakes(real_aqt=True)
import anki.lang

anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication, Qt

app = QApplication.instance() or QApplication(["t40"])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
custom.config.DEFAULTS["ios_pages"] = False  # (these are for the bars with buttons in them)
from kioku.custom.bars import barstyle, darkmode, deckbar
from kioku.custom.bars import barpages
from kioku.custom.rwkv import rwkvstate
from kioku.custom.system import logfile
from kioku.custom.usage import profilelog, stalls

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
aqt.mw = types.SimpleNamespace(pm=pm, app=app, state="review")
custom.core.start._backend_ready = True
custom.config._cache = None

# ---- RWKV saved state ---------------------------------------------------------------------
import aqt.rwkv_scheduler  # noqa: E402,F401

rs = rwkvstate._home()  # where the fork defines the key (aqt.rwkv.cache_metadata from fork build 126)

docs_a = tempfile.mkdtemp(prefix="ContainerA-")
docs_b = tempfile.mkdtemp(prefix="ContainerB-")
for d in (docs_a, docs_b):
    os.makedirs(os.path.join(d, "Anki2", "User 1"))
import kioku_platform as plat
where = {"docs": docs_a}
plat.documents_dir = lambda: where["docs"]


def reviewer(docs, crt=1700000000):
    col = types.SimpleNamespace(path=os.path.join(docs, "Anki2", "User 1", "collection.anki2"),
                                db=types.SimpleNamespace(scalar=lambda sql: crt))
    return types.SimpleNamespace(mw=types.SimpleNamespace(col=col))


original_key = rs._rwkv_collection_cache_key
r_a = reviewer(docs_a)
fork_a = original_key(r_a)
rwkvstate._patch()
check("patched once", rs._rwkv_collection_cache_key is not original_key)
rwkvstate._patch()
check("idempotent", getattr(rs._rwkv_collection_cache_key, "_kc_wrapped", False))
key_a = rs._rwkv_collection_cache_key(r_a)
where["docs"] = docs_b
r_b = reviewer(docs_b)
key_b = rs._rwkv_collection_cache_key(r_b)
check("same key from another install's folder", key_a == key_b, (key_a, key_b))
check("created kept", key_a["created"] == 1700000000)
check("path below Documents", key_a["path"] == hashlib.sha256(b"Documents/Anki2/User 1/collection.anki2").hexdigest())
check("the fork's own key differs between folders", original_key(r_a) != original_key(r_b))

seen = []
def fake_compatible(reviewer, metadata, **kw):
    seen.append(metadata.get("collection"))
    return metadata.get("collection") == rs._rwkv_collection_cache_key(reviewer)


# wrap a stand-in compatibility check the same way, to see what it is given
rs._rwkv_state_cache_metadata_compatible = fake_compatible
rs._rwkv_collection_cache_key = original_key
rwkvstate._patch()
old_install = {"collection": fork_a, "model": {}}  # saved by an earlier install, the fork's own key
check("an earlier install's state is used (same collection)",
      rs._rwkv_state_cache_metadata_compatible(r_b, dict(old_install)) is True)
check("…given this install's key", seen[-1] == rs._rwkv_collection_cache_key(r_b))
other = {"collection": {"created": 1600000000, "path": "x"}}
check("another collection's state is not", rs._rwkv_state_cache_metadata_compatible(r_b, other) is False)
check("... and noted as not used", rwkvstate._told[-1].startswith("not usable"), rwkvstate._told)
pm.meta[custom.config.KEY] = {"rwkv_keep_state": False}
custom.config._cache = None
check("off: the fork's own key", rs._rwkv_collection_cache_key(r_b) == original_key(r_b))
check("off: an earlier install's state refused", rs._rwkv_state_cache_metadata_compatible(r_b, dict(old_install)) is False)
pm.meta[custom.config.KEY] = {}
custom.config._cache = None

# ---- the launch bar check -------------------------------------------------------------
calls = {"redraw": 0, "eval": []}
deckbar._Look._draw_again = lambda _look: calls.__setitem__("redraw", calls["redraw"] + 1)
timers = []
import aqt.qt as qt

real_single = qt.QTimer.singleShot


class Web:
    _domDone = True

    def evalWithCallback(self, js, cb):
        calls["eval"].append(js)  # the page never answers

    def height(self):
        return 40


aqt.mw = types.SimpleNamespace(pm=pm, app=app, state="deckBrowser", bottomWeb=Web())
qt.QTimer.singleShot = staticmethod(lambda ms, fn: timers.append((ms, fn)))


def run_check(empty, loading):
    calls["redraw"] = 0
    timers.clear()
    pm.meta[custom.config.KEY] = {"empty_bars": ["deck list"] if empty else []}
    custom.config._cache = None
    aqt.mw.bottomWeb._domDone = not loading
    deckbar._s.entry += 1
    entry = deckbar._s.entry
    deckbar._check_bottom(entry, False)
    no_answer = [fn for ms, fn in timers if ms == deckbar.ANSWER_MS][0]
    timers.clear()
    no_answer()
    return calls["redraw"], list(timers)


redraws, later = run_check(empty=True, loading=False)
check("closed bar: no redraw when its page doesn't answer", redraws == 0 and not later)
redraws, later = run_check(empty=False, loading=True)
check("page still loading: no redraw, asked again", redraws == 0 and len(later) == 1)
redraws, later = run_check(empty=False, loading=False)
check("open bar, loaded page: drawn again", redraws == 1)
qt.QTimer.singleShot = real_single

# ---- the per-answer warning -------------------------------------------------------------
pm.meta[custom.config.KEY] = {"profiling": True, "battery": True}
custom.config._cache = None
logfile.apply_log_levels()
rec = logging.LogRecord("aqt.reviewer", logging.WARNING, "", 0,
                        "reviewer_will_update_scheduling_states changed current state for card %s: %s -> %s",
                        (1, "a", "b"), None)
check("per-answer warning dropped with Profiling on", not logging.getLogger("aqt.reviewer").filter(rec))
other_rec = logging.LogRecord("aqt.reviewer", logging.WARNING, "", 0, "something else", (), None)
check("other warnings kept", bool(logging.getLogger("aqt.reviewer").filter(other_rec)))
pm.meta[custom.config.KEY] = {"enabled": False}
custom.config._cache = None
logfile.apply_log_levels()
check("kit off: not filtered", bool(logging.getLogger("aqt.reviewer").filter(rec)))
pm.meta[custom.config.KEY] = {}
custom.config._cache = None

# ---- Dark Mode off forgets what it restored -----------------------------------------------
from aqt.theme import Theme, theme_manager

st = {"theme": Theme.LIGHT}


def set_theme(t):
    st["theme"] = t
    theme_manager.night_mode = t == Theme.DARK


aqt.mw = types.SimpleNamespace(pm=pm, app=app, state="review", set_theme=set_theme)
pm.theme = lambda: st["theme"]
barpages.redraw_bars = lambda: None
pm.meta[custom.config.KEY] = {"bar_tint": "slate"}
custom.config._cache = None
darkmode.set_dark(True)
check("dark on remembers", custom.config.settings()["light_before"] == {"theme": Theme.LIGHT.value})
darkmode.set_dark(False)
darkmode.finish_pending()
check("dark off: Slate kept throughout (-85: a bar colour)", barstyle.coloured() and st["theme"] == Theme.LIGHT)
check("dark off: nothing left remembered", custom.config.settings()["light_before"] is None)

# ---- the stall watchdog across a suspension ----------------------------------------------
lines = []
profilelog.write = lambda line: lines.append(line)
stalls.main_stack = lambda: "here"
dog = stalls.Watchdog()
stalls._watchdog = dog  # _front_changed wakes it when back in front (-70)
dog.start()
# -70: the watchdog looks when the last beat would be late (0.5 s), so a stall is no beat
# for a while, as on the phone (it no longer looks every 100 ms for a beat gone back in time)
time.sleep(0.8)  # held up: no beat
dog.beat = time.monotonic()  # and running again
time.sleep(0.15)
check("a real stall is logged", any(line.startswith("stall") for line in lines), lines)
lines.clear()
stalls._front_changed(Qt.ApplicationState.ApplicationSuspended)
time.sleep(0.3)  # the heartbeat stops while the app is away
stalls._front_changed(Qt.ApplicationState.ApplicationActive)
time.sleep(0.15)
check("time away is not a stall", not lines, lines)
time.sleep(0.6)  # held up again, noticed at 0.5 s
stalls._front_changed(Qt.ApplicationState.ApplicationInactive)
stalls._front_changed(Qt.ApplicationState.ApplicationActive)
time.sleep(0.15)
check("a stall that spans leaving the front is not logged", not lines, lines)
dog.stop.set()
dog.back.set()
stalls._watchdog = None

print(f"{N[0] - len(FAILS)} of {N[0]} checks")
print("t40:", "ok" if not FAILS else "FAILED")
sys.exit(1 if FAILS else 0)
