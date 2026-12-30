"""-130: Settings sends less, and doesn't lay itself out for its pictures (settings/pictures.py, webhost.py): a page opened
by a tap goes to the web page once; a graph that starts out of sight is drawn once the page has slid in; drawing one leaves
the web view its size. Needs KIOKU_APP, KIOKU_REAL and Playwright.
"""
import math
import os
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
import web94  # noqa: E402

web94.FakeWeb.motion = "reduce"
heights = []


class Web(web94.FakeWeb):
    def resizeEvent(self, e):  # noqa: N802
        heights.append(e.size().height())
        super().resizeEvent(e)


web94.FakeWeb = Web
b = web94.Bench()
import ui39  # noqa: E402

from kioku.custom.settings import rows  # noqa: E402
from kioku.custom.usage import monitor  # noqa: E402
from kioku.custom.usage.readings import Sample  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


m, now = monitor.monitor, time.time()
m.minutes.extend(Sample(now - 7200 + i * 60, 40 + 30 * math.sin(i / 5), 500 + i, 90 - i * 0.2, False, False, 1) for i in range(120))
m.fast.extend(Sample(now - 180 + i * 2, 40 + 30 * math.sin(i / 3), 600 + i % 7, 66, False, False, 1) for i in range(90))
ui39.native(b.host.web) if hasattr(ui39, "native") else None
prefs = b.open()
host, page = b.host, b.view
shows = []
plain = host.js
host.js = lambda name, *a: (shows.append(a[0]) if name == "show" else None, plain(name, *a))


def wait(seconds):
    end = time.time() + seconds
    while time.time() < end:
        b.pump(1)
        time.sleep(0.01)


def graphs():
    """(where it starts, whether it has its picture) of each on the page."""
    return page.evaluate("[...document.querySelectorAll('.pg:not(.off) img')].filter(i => i.offsetHeight > 40)"
                         ".map(i => [i.getBoundingClientRect().top, !!i.getAttribute('src')])")


high = page.evaluate("innerHeight")
shows.clear()
heights.clear()
b.row("Live Usage").tap()
b.pump()
at_once = graphs()
check("Live Usage: what is in sight is there at once", len(at_once) == 7 and all(has for top, has in at_once if top < high), at_once)
check("... what is out of sight isn't drawn before the page is sent", sum(not has for _t, has in at_once) >= 4, at_once)
sent = len(shows)
wait(0.7)
check("... and is there once the page has slid in", all(has for _t, has in graphs()), graphs())
check("... with one more message, not a third", sent == 1 and len(shows) == 2, sent, len(shows))
check("the web view kept its size while they were drawn", not heights, heights)
b.back()
wait(0.6)
for name in ("Appearance", "Decks"):
    shows.clear()
    heights.clear()
    b.row(name).tap()
    b.pump()
    wait(0.6)
    check(f"{name}: sent once", len(shows) == 1, len(shows))
    check(f"{name}: no resize", not heights, heights)
    if name == "Appearance":
        slider = next(r for c in prefs.kioku_nav.tabs.currentWidget().kc_page.blocks if isinstance(c, rows.Card) for r in c.rows
                      if isinstance(r, rows.Slider))
        for v in range(10, 60, 10):
            slider.act("slide", v)
            host.push()
            b.pump(1)
        check("... nor while Light to Dark is dragged, its preview drawn anew each time", not heights, heights)
    b.back()
    wait(0.3)

# a switch keeps what the finger did, whatever is sent meanwhile
b.tap("Decks")
shows.clear()
b.tap("Swipe a Deck")
check("a switch: as the finger left it", b.row("Swipe a Deck").locator(".sw.on").count() == 0 and host.seen > 0)
b.tap("Swipe a Deck")
check("... and back", b.row("Swipe a Deck").locator(".sw.on").count() == 1)
b.back()
b.row("Live Usage").tap()
b.pump(1)
sys.modules["kioku"].background = types.SimpleNamespace(refresh=lambda *_a: None)
prefs.reject()
b.pump()
check("Settings closed while a page slides in: nothing is drawn for it any more", not host.slide.isActive())
check("no error on the page", not host.web.errors, host.web.errors)
web94.stop()
print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
