"""-76: the opening screen (opening.py), the deck page's smaller title, and the top bar's links
centred in portrait when the room allows. Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t76.py [shots-folder]
"""
import asyncio
import os
import sys
import time

OUT = sys.argv[1] if len(sys.argv) > 1 else ""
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
from aqt.qt import QApplication, QColor, QDialog, Qt  # noqa: E402

import kioku.custom as custom  # noqa: E402
from kioku.custom.bars import topbar  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.settings import migrate  # noqa: E402
from kioku.custom.system import opening, openingscreen  # noqa: E402


def wait(ms):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.01)


def show_with(meta):
    """The profiles' settings as Anki has read them by then (dark whatever they are since -130: t130_look.py)."""
    opening._meta = {**meta, custom.config.KEY: {"opening_dark": False, **meta.get(custom.config.KEY, {})}}
    return opening.show()


# --- the opening screen -----------------------------------------------------------------------
check("on by default, no row", custom.config.DEFAULTS["opening"] is True and "opening" in migrate.NO_ROW)
w = show_with({})
wait(150)
check("shows, a SplashScreen window (Kioku's window manager leaves it alone)",
      w.isVisible() and w.windowType() == Qt.WindowType.SplashScreen)
check("fills the screen", w.geometry() == QApplication.primaryScreen().geometry(), (w.geometry(), QApplication.primaryScreen().geometry()))
img = w.grab().toImage()
corner = img.pixelColor(5, 5)
check("light: the launch screen's white behind it", corner == QColor("#ffffff"), corner.name())
mark = w._mark_rect()
blue = img.pixelColor(int(mark.center().x() - mark.width() * 0.06), int(mark.center().y() + mark.height() * 0.2))
check("Kioku's mark drawn in the middle (the blue card)", blue.blue() > 180 and blue.red() < 120, blue.name())
if OUT:
    img.save(os.path.join(OUT, "opening-light.png"))
check("only one at a time", opening.show() is w)
phase = w.phase
wait(300)
check("the dots move while it shows", w.phase != phase)
import types  # noqa: E402

import aqt  # noqa: E402

saved_mw = aqt.mw
page = types.SimpleNamespace(_domDone=False)
aqt.mw = types.SimpleNamespace(web=page, toolbarWeb=types.SimpleNamespace(_domDone=True), isVisible=lambda: False)
custom_state = opening._state
custom_state("deckBrowser", "startup")
check("still there right after the first screen's state (its page draws first)", w.isVisible() and not w.closing)
wait(openingscreen.SETTLE_MS + 300)
check("-79: waits for the pages to say they're done", not w.closing, w.reason)
page._domDone = True
wait(openingscreen.SETTLE_MS - 100)
check("and then for the bars to fit", not w.closing, w.reason)
wait(max(0, openingscreen.MIN_MS - (time.monotonic() - w.born) * 1000) + openingscreen.CHECK_MS * 2 + 100)
check("fades out once the pages are done (-123: that ends it, not 2 s in any case)", w.closing and w.reason == "ready"
      and time.monotonic() - w.born >= openingscreen.MIN_MS / 1000, (w.closing, w.reason))
aqt.mw = saved_mw
wait(openingscreen.FADE_MS + 400)
check("gone after the fade, the dots stopped", opening._screen is None)

# a window that opens ends it at once
w = opening.show()
wait(100)
d = QDialog()
d.setWindowTitle("Profiles")
d.show()
wait(openingscreen.CHECK_MS * 2 + 50)
check("a dialog (a question, the profile chooser) ends it at once", w.closing and w.reason == "window", (w.closing, w.reason))
d.close()
wait(600)

# the limit
saved = openingscreen.LIMIT_MS
openingscreen.LIMIT_MS = 400
w = opening.show()
wait(700)
check("ends by itself at the limit", w.closing and w.reason == "limit", (w.closing, w.reason))
openingscreen.LIMIT_MS = saved
wait(600)

# dark
w = show_with({"theme": 2})
wait(120)
img = w.grab().toImage()
check("dark (Anki's theme): black behind it, as iOS's dark launch screen", img.pixelColor(5, 5) == QColor("#000000"),
      img.pixelColor(5, 5).name())
if OUT:
    img.save(os.path.join(OUT, "opening-dark.png"))
w.finish("ready")
wait(800)


# -77: the Home Screen's icon (the one that is chosen, here too)
saved_file = opening._bundle_file
opening._bundle_file = lambda name: os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "appicons", name)
w = show_with({custom.config.KEY: {"app_icon": "anki"}})
wait(120)
img = w.grab().toImage()
m = w._mark_rect()
star = img.pixelColor(int(m.center().x()), int(m.center().y()))
check("Anki's icon chosen: Anki's picture (its blue star), read from the profile before the main window",
      w.star is not None and star.blue() > 180 and star.red() < 150, star.name())
if OUT:
    img.save(os.path.join(OUT, "opening-anki.png"))
w.finish("ready")
wait(800)
w = show_with({custom.config.KEY: {"app_icon": "kioku"}})
wait(60)
check("Kioku's icon chosen: Kioku's cards", w.star is None)
w.finish("ready")
wait(800)
opening._bundle_file = saved_file

# --- the deck page's title ---------------------------------------------------------------------
css = assets.load("decks/deckpage.css")
check("the deck's name on its page: 28 px (iOS's Title 1), not 34",
      "center > h3 { margin: 6px 4px 16px; font-size: 28px" in css, css[:0])


# --- the top bar: links centred in portrait when they can be ------------------------------------
async def bar():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import paths
    import t69_topbar as T
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        out = {}
        for size in ("portrait", "portrait100"):
          for icons in (False, True):
            for usage in ("", "CPU 4%", "CPU 4% · 9%/h"):
                ctx, pg = await T.open_page(browser, T.page(T.EN, usage, False, "slate", icons=icons), size)
                out[(size, icons, usage)] = await pg.evaluate("""() => { const it = [...document.querySelectorAll('.toolbar .hitem')];
                  const a = it[0].getBoundingClientRect(), b = it[it.length - 1].getBoundingClientRect();
                  const t = document.querySelector('.toolbar').getBoundingClientRect();
                  return {mid: (a.left + b.right) / 2, w: innerWidth, right: b.right, tr: t.right}; }""")
                await ctx.close()
        return out


res = asyncio.run(bar())
# centred: icon links at 85 % and 100 %, English text links at 85 %. At 100 % the five words
# alone fill the room between ☰ and RWKV, and both figures are wider than RWKV by more than the
# links can give: there, inside the bar, as near the middle as it goes.
# (icons with both figures don't fit the bar at all, before -76 as now: t69 checks their taps)
for (size, icons, usage), r in res.items():
    name = f"{size}, {'icons' if icons else 'text'}, readout {usage or 'off'}"
    off = abs(r["mid"] - r["w"] / 2)
    if usage != "CPU 4% · 9%/h" and (icons or size == "portrait"):
        near = 8 if (icons and size == "portrait100" and usage) else 2.5
        check(f"{name}: the links centred on the screen (within {near} px)", off < near, (round(r["mid"], 1), r["w"] / 2))
    elif not icons:
        check(f"{name}: inside the bar", r["right"] <= r["tr"] + 0.5, (r["right"], r["tr"]))

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
