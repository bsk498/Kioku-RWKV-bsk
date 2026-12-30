"""-126: the bars and the shade. The strip behind the clock and the pages when the shade crosses the middle, two shades chosen in
quick succession, Follow Sunrise and Sunset off and on after Dark Mode by hand (tone, slate, settings/apply), and the cellular type
after it once couldn't be read (batteryicon). Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t126_bars.py
"""
import logging
import os
import re
import sys
import time
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
from aqt.qt import QWidget  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core.state import is_night  # noqa: E402
from kioku.custom.bars import darkmode, phone, tone  # noqa: E402
from kioku.custom.settings import apply  # noqa: E402

mw = env.mw


def wait(ms):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        env.settle(1)
        time.sleep(0.004)


# --- the shade across the middle ----------------------------------------------------------------------------------------
seen, themes = [], []  # (what, colour) in order


class Page(QWidget):
    """A page of the main screen: the scripts that set the shade are noted."""

    def on_theme_did_change(self):
        pass

    def eval(self, js):
        found = re.search(r"'--kc-veil','([^']*)'", js)
        if found:
            seen.append(("page", found[1]))


def set_theme(theme):  # as Anki's
    themes.append(theme)
    mw.pm.set_theme(theme)
    theme_manager.apply_style()


def set_palette(palette, _set=mw.setPalette):
    seen.append(("strip", palette.window().color().name()))
    _set(palette)


mw.web, mw.toolbarWeb, mw.bottomWeb = Page(mw), Page(mw), Page(mw)
mw.set_theme, mw.setPalette = set_theme, set_palette


def choose(level):
    kit.config.save({"tone_level": level})
    tone.apply()


def strip():
    return mw.palette().window().color().name()


for look, style, bar in (("Classic, Match Theme", "classic", "match"), ("Classic, Slate", "classic", "slate"), ("Capsule, Slate", "capsule", "slate")):
    kit.config.save({"tone_on": True, "tone_sun": False, "bar_style": style, "bar_tint": bar})
    for a, b in ((45, 60), (60, 45)):
        choose(a)
        wait(300)
        seen.clear(), themes.clear()
        choose(b)
        at_once = strip()
        waiting = bool(darkmode._pending) and not themes
        early = list(seen)
        wait(300)
        end = "rgba(%d,%d,%d,%s)" % tone.veil(b)
        check(f"{look}, {a} to {b}: the theme change comes after the pages have turned", waiting and len(themes) == 1, themes)
        check("... the strip has its last colour from the start, not the old theme's in between",
              {c for what, c in early if what == "strip"} == {strip()} and at_once == strip(), (early, strip()))
        veils = [c for what, c in seen if what == "page"]
        check("... and the pages the new shade, never none", veils and set(veils) == {end}, veils)

# --- three shades in quick succession -------------------------------------------------------------------------------------
kit.config.save({"bar_style": "classic"})
choose(45)
wait(300)
choose(60)
wait(30)
choose(40)
wait(400)
check("45, 60, then 40 at once: 40 stays, and light", (kit.config.settings()["tone_level"], is_night()) == (40, False),
      (kit.config.settings()["tone_level"], is_night()))
darkmode.set_dark(True)
wait(300)
check("Dark Mode by hand still takes the slider to its end", kit.config.settings()["tone_level"] == 100 and is_night(),
      kit.config.settings()["tone_level"])
choose(0)
wait(300)
darkmode.set_dark(True)
tone.apply()  # (a step of the sun, or Kioku coming to the front, before the theme change is done)
wait(300)
check("... also when the shade is asked for again at once", kit.config.settings()["tone_level"] == 100 and is_night(),
      kit.config.settings()["tone_level"])
choose(0)
wait(300)

# --- the sun's switch off and on ---------------------------------------------------------------------------------------------
real_sun, tone.sun_level = tone.sun_level, lambda *_a: 0  # (day)


def switch(on):
    kit.config.save({"tone_sun": on})
    apply.apply_change({"tone_sun"})
    wait(400)


switch(True)
check("by day the sun's shade is light", tone.level() == 0 and not is_night(), tone.level())
darkmode.set_dark(True)
wait(300)
check("Dark Mode by hand: the sun waits", tone.level() == 100 and is_night() and tone._s["held"] > time.time(), tone.level())
tone.apply()
wait(300)
check("... also when Kioku comes to the front", tone.level() == 100 and is_night(), tone.level())
switch(False)
check("Follow Sunrise and Sunset off: still dark", is_night())
switch(True)
check("... and on again: the sun's shade now", tone.level() == 0 and not is_night(), (tone.level(), is_night()))
tone.sun_level = real_sun
kit.config.save({"tone_sun": False, "tone_level": -1})
tone.apply()

# --- the cellular type once it couldn't be read ----------------------------------------------------------------------------------
logged = []
handler = logging.Handler()
handler.emit = lambda record: logged.append(record.getMessage())
phone.logger.addHandler(handler)
had = {k: sys.modules.get(k) for k in ("rubicon", "rubicon.objc", "kioku_platform.webview")}
objc = types.ModuleType("rubicon.objc")
objc.py_from_ns = lambda x: x
objc.ObjCClass = lambda name: None
web = types.ModuleType("kioku_platform.webview")
web.prop = getattr  # as Kioku's
sys.modules.update({"rubicon": types.ModuleType("rubicon"), "rubicon.objc": objc, "kioku_platform.webview": web})


class Phone:
    serviceCurrentRadioAccessTechnology = {"1": "CTRadioAccessTechnologyNR"}


real, phone._telephony = phone._telephony, lambda: Phone()
check("the cellular type is read", phone._radio() == "5G" and not logged, logged)
phone._telephony = object  # (nothing to read it from)
got = [phone._radio() for _ in range(4)]
check("once it can't be read, that is logged once, not at each minute", got == [None] * 4 and len(logged) == 1, (got, logged))
for k, v in had.items():
    if v is None:
        sys.modules.pop(k, None)
    else:
        sys.modules[k] = v
phone._telephony = real
phone._off.clear()

print(f"{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.stdout.flush()
os._exit(1 if FAILS else 0)
