"""-103: the strip behind the clock is a view of iOS's own in the card's colour (strip.py), whatever the window's
palette or Qt's painting still has."""
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QColor, QMainWindow, QPalette  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import uikit  # noqa: E402
from kioku.custom.bars import barstyle, pagecolour, strip  # noqa: E402
from kioku.custom.review import cardedge  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


class Fake:
    def __init__(self):
        self.shown = []

    def show(self, window, height, rgb):
        self.shown.append((height, rgb))


DECKS, CARD, DARK = (234, 236, 241), (208, 207, 205), (30, 32, 36)
win = QMainWindow()
win.resize(393, 852)
win.setContentsMargins(0, 59, 0, 0)
win.state, win.progress, win.pm, win.col = "deckBrowser", env.mw.progress, env.mw.pm, env.mw.col
win.web = types.SimpleNamespace(page=lambda: types.SimpleNamespace(setBackgroundColor=lambda c: None), eval=lambda js: None)
win.reviewer = types.SimpleNamespace(web=win.web)
aqt.mw = win
win.show()
barstyle.capsule = lambda: True
light = []
uikit.set_light_status_bar = lambda on: (light.append(on), setattr(uikit, "_light_status_bar", on))
fake = strip._s.native = Fake()


def window(rgb):
    """What slate gives the window, as it does."""
    pagecolour.page.colour = "rgb(%d, %d, %d)" % rgb
    strip.refresh_window()


strip.install()
strip._start()
window(DECKS)
check("the deck list: the window's colour, as high as the clock", fake.shown[-1] == (59, DECKS), fake.shown)
n = len(fake.shown)
strip.check_strip()
strip.refresh_window()
strip.draw()
check("nothing is sent while nothing changes", len(fake.shown) == n, fake.shown[n:])

# a screenshot: a card is on screen and the window still has the deck list's colour
win.state = "review"
cardedge._s["set"] = None
cardedge.set_view(win.web, CARD)
check("the card says its colour: the strip has it at once", fake.shown[-1] == (59, CARD), fake.shown[-1])
check("... though the window's palette is still the deck list's", win.palette().color(QPalette.ColorRole.Window).getRgb()[:3] == DECKS)
strip.refresh_window()
check("... and drawing the window again doesn't bring the old one back", fake.shown[-1] == (59, CARD), fake.shown[-1])
cardedge.set_view(win.web, DARK)
check("a dark card: the clock's text turns light", fake.shown[-1][1] == DARK and light[-1] is True, light)
cardedge.set_view(win.web, CARD)
check("a light one: dark again", light[-1] is False, light)

# turned on its side and back
win.setContentsMargins(0, 0, 0, 0)
win.resize(852, 393)
env.settle()
check("on its side: no strip", fake.shown[-1][0] == 0, fake.shown[-1])
win.setContentsMargins(0, 59, 0, 0)
win.resize(393, 852)
env.settle()
check("upright again: the strip, in the card's colour", fake.shown[-1] == (59, CARD), fake.shown[-1])

window(CARD)
strip.dim(.26)
check("under a sheet: darkened with the page", fake.shown[-1][1] == tuple(int(v * .74) for v in CARD), fake.shown[-1])
strip.dim(0)
check("... and back", fake.shown[-1][1] == CARD, fake.shown[-1])
barstyle.capsule = lambda: False
barstyle.coloured = lambda: False
strip.refresh_window()
own = win.palette().color(QPalette.ColorRole.Window).getRgb()[:3]
check("Classic: the window's own colour, as its bars", fake.shown[-1][1] == own, fake.shown[-1], own)
barstyle.capsule = lambda: True

win.state = "deckBrowser"
cardedge._s["set"] = None
window(DECKS)
check("the review left: the deck list's", fake.shown[-1][1] == DECKS, fake.shown[-1])
kit.config.save({"enabled": False})
strip.draw()
check("the kit switched off: no strip", fake.shown[-1][0] == 0, fake.shown[-1])
kit.config.save({"enabled": True})


class Broken:
    def show(self, *a):
        raise RuntimeError("no such view")


strip._s.native, strip._s.key = Broken(), None
strip.refresh_window()
check("a fault in it stops nothing", win.palette().color(QPalette.ColorRole.Window) == QColor(*DECKS))

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
