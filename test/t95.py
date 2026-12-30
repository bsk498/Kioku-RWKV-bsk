"""-95: work nobody sees is left out. Settings builds a page when it is tapped, not all of them after it opens; the
search's list is made in steps, and again for another Preferences; the deck list doesn't load its closed bar's page
over the answer bar's. The page runs in Chromium (web94)."""
import sys
import time

import web94
from aqt.qt import QWidget

from kioku.custom.bars import deckbar
from kioku.custom.settings import warm, webprefs

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
warm.Warm.STILL_MS = 30  # (a second, on the phone)


def wait(b, until, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        b.pump(1)
        if until():
            return True
        time.sleep(0.01)
    return False


b = web94.Bench(settings={"warm_pages": True})
p = b.open()
nav = p.kioku_nav
wait(b, lambda: False, 1.0)
check("Settings open: no page built that nobody asked for", len(nav.phone._pages) == 0 and getattr(nav, "warm", None) is None,
      list(nav.phone._pages))
b.tap("Appearance")
check("a tap builds its page, and only that", "Text Size" in b.rows() and len(nav.phone._pages) == 1, list(nav.phone._pages))
b.back()


def search(text):
    b.top().locator("input").first.fill(text)
    return wait(b, lambda: b.top().locator(".row[data-id^=f]").count() > 0)


b.top().locator("input").first.focus()
b.pump()
check("a tap on the search field starts its list, in steps", nav.search.entries is None and nav.warm is not None and nav.warm.todo)
check("... and the results come by themselves", search("timebox"))
b.top().locator(".row[data-id^=f]").first.tap()
b.settle()
check("... and open their page", len(nav.stack) > 0 or nav.tabs.currentIndex() > 0)

# another Preferences (a sync, another theme): the old one's list isn't used for it
p.close()
b.pump()
webprefs.release(p)
q = b.open()
nav2 = q.kioku_nav
check("another Preferences", nav2 is not nav and nav2.web is b.host)
check("... has its own search", search("timebox") and b.host.entries is nav2.search.entries)
b.top().locator(".row[data-id^=f]").first.tap()
b.settle()
check("... whose results open its pages", len(nav2.stack) > 0 or nav2.tabs.currentIndex() > 0)
check("no script errors", not b.host.web.errors, b.host.web.errors)

# the closed bottom bar's page
from aqt.deckbrowser import DeckBrowserBottomBar  # noqa: E402
from aqt.toolbar import BottomBar  # noqa: E402

drawn, ran = [], []
real_held = deckbar.held_closed
before = BottomBar.draw
BottomBar.draw = lambda self, *a: drawn.append(1)
deckbar._hold_closed()


class Web(QWidget):
    def eval(self, js):
        ran.append(js)

    def set_bridge_command(self, fn, context):
        self.handler = fn


bar = BottomBar.__new__(BottomBar)
bar.web = Web()
context = DeckBrowserBottomBar.__new__(DeckBrowserBottomBar)
try:
    deckbar.held_closed = lambda web: True
    bar.draw("", context, print)
    check("the first page is loaded (it starts the view's process)", len(drawn) == 1)
    bar.draw("", context, print)
    check("after a review: not loaded over the answer bar's, which stops its clock",
          len(drawn) == 1 and any("kcRest" in js for js in ran) and bar.web.handler is print)
    deckbar.held_closed = lambda web: False
    bar.draw("", context, print)
    check("Anki's own look, where the bar shows: loaded as ever", len(drawn) == 2)
finally:
    deckbar.held_closed, BottomBar.draw = real_held, before
web94.stop()
print("FAILED" if failed else "all passed", failed)
sys.exit(bool(failed))
