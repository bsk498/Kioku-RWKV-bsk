"""Settings, what its rework found: what a switch of a whole bar, All Changes, Reset All and VoiceOver Labels reach,
Animations on the page the web view draws, places kept from very old settings, Kioku's Advanced page after an update;
and that the table of what shows which setting leads somewhere. The page runs in Chromium (web94)."""
import importlib
import os
import pathlib
import re
import sys

import web94

import aqt
import aqt.utils

import kioku.custom as kc
from kioku.custom.bars import barpages, topbar
from kioku.custom.config import DEFAULTS, settings
from kioku.custom.decks import pagelook
from kioku.custom.review import bottombar
from kioku.custom.settings import apply, migrate, webpage

failed = []
count = 0


def check(name, ok, *more):
    global count
    count += 1
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


calls = []


def watch(module, name):
    plain, called = getattr(module, name), f"{module.__name__.rpartition('.')[2]}.{name}"
    setattr(module, name, lambda *a, **k: (calls.append(called), plain(*a, **k))[1])


for module, name in ((barpages, "redraw_bars"), (pagelook, "redraw"), (topbar, "redraw"), (bottombar, "rebuild_bar")):
    watch(module, name)
aqt.utils.askUser = lambda *a, **k: True
b = web94.Bench(settings={"bar_style": "capsule", "keep_prefs": False})

# --- pictures of a closed Settings' widgets
held = []
for _ in range(3):
    b.open()
    b.tap("Appearance")
    held.append(sorted(name.split(":")[0] for name in b.host.pics if name[0] == "p"))
    b.prefs.close()
    b.env.settle()
check("Settings opened again and again: the page has the last one's pictures only", len({len(names) for names in held}) == 1, held)
kc.config.save({"keep_prefs": True})
b.open()

# --- a part of the redesign off and on: whether the bars are capsules hangs on it, on the decks' page too
b.tap("General")
b.tap("Redesigned Parts")
for part in ("Top Bar", "Answer Bar"):
    for way in ("off", "on"):
        calls.clear()
        b.tap(part)
        check(f"{part} {way}: the bars and the decks' page are drawn as they are now", {"barpages.redraw_bars", "pagelook.redraw"} <= set(calls), calls)

# --- Animations off: no slide here either
page = b.host.web.view
moving = "() => document.getAnimations().length"
b.back()
b.back()
kc.config.save({"slide_pages": True})
b.row("Gestures").tap()
b.pump()
check("(a page slides in)", page.evaluate(moving) > 0)
b.settle(700)
b.back()
b.settle(700)
kc.config.save({"slide_pages": False})
b.row("Gestures").tap()
b.pump()
check("Animations off: a page is there at once", page.evaluate(moving) == 0 and b.row("Taps on the Card").count() == 1, page.evaluate(moving))
b.settle(700)
b.prefs.kioku_nav.back()
b.pump()
check("... and so is the one it came from", page.evaluate(moving) == 0 and b.row("Top Bar").count() == 1, page.evaluate(moving))
b.settle(700)

# --- the review's bar is made with these: anew as Settings closes
mw = aqt.mw
phone = b.prefs.kioku_nav.phone


def closes(name, change):
    phone.bar_dirty = False
    calls.clear()
    change()
    calls.clear()
    phone._closed()
    b.env.settle()
    check(f"{name}: the review's bar is made again as Settings closes", calls == ["bottombar.rebuild_bar"], calls)


closes("All Changes off", lambda: phone.changed("enabled", False))
closes("All Changes on", lambda: phone.changed("enabled", True))
closes("Reset All", phone.reset_all)
os.environ["KIOKU_VOICEOVER_TEST"] = "1"
closes("VoiceOver Labels", lambda: phone.changed("voiceover", not settings()["voiceover"]))
del os.environ["KIOKU_VOICEOVER_TEST"]
calls.clear()
phone.changed("voiceover", DEFAULTS["voiceover"])
check("VoiceOver Labels: the page of decks has them at once", "pagelook.redraw" in calls, calls)
calls.clear()
phone.changed("enabled", False)
phone.changed("enabled", True)
check("All Changes: the top bar is drawn once each time", calls.count("topbar.redraw") == 2, calls)
check("nothing failed", not b.host.web.errors, b.host.web.errors)
b.prefs.close()
b.env.settle()

# --- Kioku's Advanced page after an update that took one of its fields away
from kioku.custom.settings import prefskeep  # noqa: E402

import kioku.advanced as advanced  # noqa: E402

prefskeep.drop(now=True)
make = advanced.AdvancedTab.__init__


def moved(self, *args, **kwargs):
    make(self, *args, **kwargs)
    del self.server.storage


advanced.AdvancedTab.__init__ = moved
b.open()
b.tap("General")
rows = b.rows()
check("a field of Kioku's that an update moved: General opens, with its own rows and Kioku's",
      "Redesigned Parts" in rows and "Use Game Controllers" in rows, rows)
check("... and the server's rows still wait for its switch", "Run on This Device" in rows and "Port" not in rows, rows)
advanced.AdvancedTab.__init__ = make
b.prefs.close()
b.env.settle()
web94.stop()

# --- settings from long ago: an item that was switched off is hidden, not back
meta = aqt.mw.pm.meta
meta[kc.config.KEY] = {"strip_edit": False, "strip_timebox": False, "strip_more": True}
kc.config.save({})
meta[kc.config.KEY] = {"strip_edit": False, "strip_timebox": False, "strip_more": True}
migrate.run()
now = settings()
check("Edit and the timebox, switched off long ago: hidden still", now["pos_edit"] == now["pos_timebox"] == "hidden"
      and now["pos_more"] == DEFAULTS["pos_more"], now["pos_edit"], now["pos_timebox"], now["pos_more"])

# --- the table: every function is there, every setting too
for step in apply.STEPS:
    module, _, name = step.run.rpartition(".")
    there = callable(getattr(importlib.import_module(f"kioku.custom.{module}"), name, None))
    unknown = set(step.keys) - set(DEFAULTS)
    if not there or unknown or step.within and step.within not in {s.run for s in apply.STEPS}:
        check(f"{step.run}", False, there, unknown, step.within)
check("the table's functions and settings are all there", not any("." in name for name in failed), len(apply.STEPS))
check("each function once", len({s.run for s in apply.STEPS}) == len(apply.STEPS))
check("a step within another that runs is left out", [s.run for s in apply.wanted({"top_height"})] == ["bars.topbar.push_height"]
      and "bars.topbar.push_height" not in {s.run for s in apply.wanted({"enabled"})})
check("nothing changed, nothing runs", not apply.wanted(set()))

# --- a lambda on a signal of something Qt made itself (a scroll bar, a viewport) can end the app
OWN = re.compile(r"(?:ScrollBar|viewport|[hH]eader|lineEdit|tabBar)\(\)\.\w+(?:, *|\.connect\()lambda")
sources = {p.name: p.read_text(encoding="utf-8") for p in pathlib.Path(apply.__file__).parent.rglob("*.py")}
bad = [f"{name}: {m.group()}" for name, text in sources.items() for m in OWN.finditer(text)]
check("no lambda on a signal of something Qt made itself", not bad, bad)

# --- the page of Settings
html = webpage.html()
check("the page is whole: no value left to fill in", "__" not in html.replace("__out", ""), len(html))

print(f"{count - len(failed)}/{count}")
sys.stdout.flush()
os._exit(bool(failed))
