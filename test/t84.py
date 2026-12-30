"""-84: the redesign. New bars (tabbar.py), deck covers, density and light (deckskin.py), accent
(accent.py), shades and the sun (tone.py), card font and tilt (cardstyle.py), quiet audio
(quietaudio.py), VoiceOver names (a11y.py), comment stripping (slim.py), the Design page and its
slider (settings/pages/looks.py, controls.Slider), the alternate icons (patch_ipa.py, appicon.py).
Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the pages.

    python3 t84.py
"""
import asyncio
import json
import os
import plistlib
import sys
import tempfile
import time
import types
from datetime import datetime, timedelta, timezone

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
os.environ["TZ"] = "America/New_York"
time.tzset()
import paths  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


import screens84  # noqa: E402

scr = screens84.Screens(night=False)
env = scr.env
import aqt  # noqa: E402
import aqt.sound  # noqa: E402
from aqt.qt import QApplication, QPoint, Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import assets
from kioku.custom.bars import accent, sun, tone, toplinks
from kioku.custom.settings import apply
from kioku.custom.settings.phone import SECTIONS, SUBPAGES
from kioku.custom.system import appicon, quietaudio
from kioku.custom.ui import a11y, look, menupanel

# --- every new setting has a row, and flipping any of them raises nothing ----------------------
NEW = {"review_progress": False, "accent": "teal", "deck_covers": False,
       "density": "roomy", "tone_level": 40, "tone_sun": True,
       "card_anim": "flip", "card_font": "serif", "card_tilt": True, "flip_tick": False, "grade_tick": False,
       "dynamic_type": True, "voiceover": False, "card_audio": True, "bars_away": "both",
       "edge_first": False, "swipe_grade": False, "card_hold": False, "resume_deck": "cards", "open_in": False,
       "side_by_side": False, "card_drag": False, "page_moves": False, "deck_swipe": False,
       "deck_hold": False, "deck_drag": False, "native_prompts": False, "tight_cards": False, "deck_sheet": False, "usage_pill": False, "usage_every": "30",
       "browse_list": False, "tidy_prefs": False,
       # -85
       "bar_style": "classic", "bar_tint": "slate", "cap_button_height": 48, "left_handed": True, "page_tint": "plain",
       "cover_style": "match", "rwkv_drop": False}
check("each new setting has a default", all(k in kit.config.DEFAULTS for k in NEW))
prefs = env.preferences()
env.settle()
tab = prefs.kioku_phone
for title in (*SECTIONS, *SUBPAGES):
    tab.page_for(title)
rows = {k for name in tab.widgets for k in (tab.joined[name][1] if name in tab.joined else {name})}
check("each new setting has its own row in Settings (iPad's two on an iPad)", set(NEW) - rows <= {"side_by_side", "card_drag"}, set(NEW) - rows)

import logging  # noqa: E402

errors = []


class Grab(logging.Handler):
    def emit(self, record):
        if record.levelno >= logging.ERROR:
            errors.append(record.getMessage() + " " + str(record.exc_info and record.exc_info[1]))


logging.getLogger("kioku.custom").addHandler(Grab())
stand_in = {"redraw", "adjustHeightToFit"}  # (the test's main window has no web views to redraw)
for key, v in NEW.items():
    was = kit.config.settings()[key]
    for value_ in (v, was):
        tab.changed(key, value_)
real = [e for e in errors if not any(w in e for w in stand_in) and "FakeMW" not in e]
check("every switch and choice applies without an error", not real, real[:4])
tab.refresh(set(kit.config.DEFAULTS))
kit.config.save({k: kit.config.DEFAULTS[k] for k in NEW})
apply.apply_change(set(NEW))

# --- shades ---------------------------------------------------------------------------------------
check("shade: nothing at either end", tone.veil(0) is None and tone.veil(100) is None)


def sample(value: int) -> tuple[str, str, str, str]:
    """(page, card, text, second text) at a shade, the stock colors under tone's veil."""
    dark = value >= tone.TURN
    v = tone.veil(value)
    out = []
    for colour in (("#2c2c2c", "#363636", "#fcfcfc", "#a0a0a5") if dark else ("#f5f5f5", "#ffffff", "#020202", "#6c6c70")):
        rgb = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
        if v is not None:
            rgb = [int(round(c * (1 - v[3]) + v[i] * v[3])) for i, c in enumerate(rgb)]
        out.append("#%02x%02x%02x" % tuple(rgb))
    return tuple(out)  # type: ignore[return-value]


def lum(hex_):
    return sum(int(hex_[i:i + 2], 16) for i in (1, 3, 5)) / 3


light_side = [lum(sample(v)[0]) for v in range(0, tone.TURN)]
dark_side = [lum(sample(v)[0]) for v in range(tone.TURN, 101)]
check("shade: the page only ever darkens from light to dark",
      all(a >= b for a, b in zip(light_side, light_side[1:])) and all(a >= b for a, b in zip(dark_side, dark_side[1:]))
      and light_side[-1] > dark_side[0], (light_side[-1], dark_side[0]))


def contrast(a, b):
    def rel(c):
        out = []
        for i in (1, 3, 5):
            x = int(c[i:i + 2], 16) / 255
            out.append(x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4)
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]
    hi, lo = sorted((rel(a), rel(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


worst = min((contrast(sample(v)[1], sample(v)[2]), v) for v in range(101))
check(f"shade: text stays easy to read at every step (worst {worst[0]:.1f}:1 at {worst[1]})", worst[0] >= 7)
rise, sets = sun.sun_times(datetime(2026, 12, 22, 17, tzinfo=timezone.utc), 40.71, -74.01)
off = [abs((a - b).total_seconds()) / 60 for a, b in ((rise, datetime(2026, 12, 22, 12, 17, tzinfo=timezone.utc)),
                                                     (sets, datetime(2026, 12, 22, 21, 32, tzinfo=timezone.utc)))]
check("sun: New York on 22 December within 3 minutes of the almanac (7:17, 4:32)", max(off) < 3, off)
summer = sun.sun_times(datetime(2026, 6, 21, 17, tzinfo=timezone.utc), 40.71, -74.01)
off = [abs((a - b).total_seconds()) / 60 for a, b in ((summer[0], datetime(2026, 6, 21, 9, 25, tzinfo=timezone.utc)),
                                                     (summer[1], datetime(2026, 6, 22, 0, 31, tzinfo=timezone.utc)))]
check("sun: and on 21 June (5:25, 8:31)", max(off) < 3, off)
check("sun: no sunrise in the Arctic winter: no error", sun.sun_times(datetime(2026, 12, 22, tzinfo=timezone.utc), 78, 15) is None)
noon, night = datetime(2026, 12, 22, 17, tzinfo=timezone.utc), datetime(2026, 12, 23, 4, tzinfo=timezone.utc)
check("sun: light at noon, the night's shade at 11 PM", tone.sun_level(noon, 90) == 0 and tone.sun_level(night, 90) == 90,
      (tone.sun_level(noon, 90), tone.sun_level(night, 90)))
lat, lon = sun.place()
_r, dusk = sun.sun_times(noon, lat, lon)
steps = [tone.sun_level(dusk + timedelta(minutes=m), 100) for m in range(-50, 51, 5)]
check("sun: sunset goes up step by step, half way at the sunset itself", steps == sorted(steps) and steps[0] == 0
      and steps[-1] == 100 and abs(steps[10] - 50) <= 1, steps)
steps_day = [tone.sun_level(noon + timedelta(minutes=10 * i), 100) for i in range(144)]
check("sun: no jump anywhere in a day", max(abs(a - b) for a, b in zip(steps_day, steps_day[1:])) <= 12)
waits, t = [], noon
while t < noon + timedelta(days=1):
    ms = sun.next_step_ms(t)
    waits.append(ms)
    t += timedelta(milliseconds=ms)
check(f"sun: few timer wake-ups in a day ({len(waits)})", len(waits) < 65 and min(waits) >= 1000, len(waits))
kit.config.save({"tone_level": 30})
check("shade: Kioku's windows take it", look.palette(False)["bg"] != look.accented(False)["bg"]
      and look.menu_palette(False) != look._MENU_LIGHT)
check("shade: the other theme's windows don't", look.palette(True)["bg"] == look.accented(True)["bg"])
kit.config.save({"tone_on": False})
check("shade off: exactly iOS's colours", look.palette(False) == look.accented(False))
kit.config.save({"tone_on": True, "tone_level": -1})
check("shade never moved: exactly iOS's colours", look.palette(False) == look.accented(False))

# --- accent -----------------------------------------------------------------------------------------
check("accent: blue changes nothing", accent.paint("a{color:#0088ff}") == "a{color:#0088ff}")
kit.config.save({"accent": "pink"})
check("accent: written blue and its see-through form both follow",
      accent.paint("#0088ff #0091ff rgba(0, 136, 255, .15)") == "#ff2d55 #ff375f rgba(255, 45, 85, .15)",
      accent.paint("#0088ff #0091ff rgba(0, 136, 255, .15)"))
for key, (_label, light_c, dark_c) in accent.COLOURS.items():
    if contrast(light_c, "#ffffff") < 2.9:
        check(f"accent {key}: readable under white text", False, contrast(light_c, "#ffffff"))
kit.config.save({"accent": "blue"})

# --- audio -------------------------------------------------------------------------------------------
player = aqt.sound.av_player
made = []
aqt.sound.setup_audio = lambda *a: made.append(a)
quietaudio._patch()
kit.config.save({"card_audio": False})
aqt.sound.setup_audio("tm", "base", "media")
check("audio off: no player made at the start", made == [])
from anki.sound import SoundOrVideoTag  # noqa: E402

player._enqueued = [SoundOrVideoTag("x.mp3")]
player.play_tags([SoundOrVideoTag("a.mp3")])
player.append_tags([SoundOrVideoTag("a.mp3")])
player.insert_file("a.mp3")
check("audio off: nothing plays or waits to", player._enqueued == [] and player.current_player is None)
check("audio off: no play buttons on the card", "play" not in aqt.sound.av_refs_to_play_icons("Hi [anki:play:q:0] there"),
      aqt.sound.av_refs_to_play_icons("Hi [anki:play:q:0] there"))
kit.config.save({"card_audio": True})
quietaudio.apply()
check("audio on again: the players are made without a restart, once", len(made) == 1)
quietaudio.apply()
check("  (not twice)", len(made) == 1)
check("audio on: the play buttons are back", "play" in aqt.sound.av_refs_to_play_icons("Hi [anki:play:q:0] there"))
kit.config.save({"enabled": False, "card_audio": False})
check("All Phone Changes off: Kioku's audio as it was", not quietaudio.off())
kit.config.save({"enabled": True})
src = open(os.path.join(os.environ["KIOKU_APP"], "app", "kioku_platform", "audio.py"), encoding="utf-8").read()
check("audio: Kioku still takes the audio session through _activate_session", "def _activate_session" in src
      and src.count("setActive") <= 2)
fake = types.ModuleType("kioku_platform.audio")
calls = []
fake._activate_session = lambda: calls.append("taken")
import kioku_platform  # noqa: E402

sys.modules["kioku_platform.audio"], old = fake, sys.modules.get("kioku_platform.audio")
was_attr = getattr(kioku_platform, "audio", None)
kioku_platform.audio = fake
plat, sys.platform = sys.platform, "ios"
try:
    quietaudio._patch_session()
finally:
    sys.platform = plat
fake._activate_session()
check("audio: making the player no longer takes the phone's audio", calls == [])
if old is not None:
    sys.modules["kioku_platform.audio"] = old
kioku_platform.audio = was_attr

# --- the pages: comments out, nothing broken --------------------------------------------------------
check("slim: a comment goes, a URL and a string stay",
      "note" not in assets.js("// note\nvar a = 1;\n  // note\nvar u = 'http://x/y'; var r = /\\/\\*/;")
      and "http://x/y" in assets.js("var u = 'http://x/y'; // z\n"))

# --- icons --------------------------------------------------------------------------------------------
from tools.ipa import infoplist  # noqa: E402

check("icons: the kit's names and the patcher's agree", set(appicon.NAMES.values()) == set(infoplist.ICONS)
      and {appicon.NAMES[k]: v for k, v in appicon.FILES.items()} == infoplist.ICONS)
with tempfile.TemporaryDirectory() as app:
    with open(os.path.join(app, "Info.plist"), "wb") as f:
        plistlib.dump({"CFBundleIcons": {"CFBundlePrimaryIcon": {"CFBundleIconFiles": ["AppIcon60x60"]}}}, f)
    said = infoplist.add_icons(app, [os.path.join(os.path.dirname(HERE), "appicons")])
    info = plistlib.load(open(os.path.join(app, "Info.plist"), "rb"))
    alt = info["CFBundleIcons"]["CFBundleAlternateIcons"]
    check("icons: five to choose from, each with only its own pictures", len(alt) == 5 and all(
        v["CFBundleIconFiles"] and all(n.startswith(infoplist.ICONS[k]) for n in v["CFBundleIconFiles"]) for k, v in alt.items()), said)
    check("icons: every picture named is in the app", all(
        os.path.isfile(os.path.join(app, n + "@2x.png")) for v in alt.values() for n in v["CFBundleIconFiles"]))
    check("icons: the opening screen has each one's picture", all(
        os.path.isfile(os.path.join(app, appicon.picture(k))) for k in appicon.NAMES) and appicon.picture("kioku") == "")

# --- the slider in Settings, inside a page that scrolls ----------------------------------------------
tab.go("Appearance")
env.settle()
page = tab.page_for("Appearance")
slider = tab.widgets["tone_level"]
page.scroll.ensureWidgetVisible(slider, 0, 200)
env.settle()
view = page.scroll.viewport()


def drag(widget, start, end, steps_=8):
    a, b = (view.mapFromGlobal(widget.mapToGlobal(QPoint(*p))) for p in (start, end))
    target = QApplication.widgetAt(view.mapToGlobal(a)) or widget
    QTest.mousePress(target, Qt.MouseButton.LeftButton, pos=target.mapFromGlobal(view.mapToGlobal(a)))
    for i in range(1, steps_ + 1):
        p = a + (b - a) * i / steps_
        QTest.mouseMove(target, target.mapFromGlobal(view.mapToGlobal(p)))
        QTest.qWait(16)
    QTest.mouseRelease(target, Qt.MouseButton.LeftButton, pos=target.mapFromGlobal(view.mapToGlobal(b)))
    QTest.qWait(300)


before = page.scroll.verticalScrollBar().value()
y = slider.height() // 2
drag(slider, (20, y), (int(slider.width() * 0.35), y))
got = kit.config.settings()["tone_level"]
check("slider: a sideways drag moves it and saves the shade where it stops", 20 <= got <= 45 and slider.value() == got, got)
check("slider: the page didn't scroll meanwhile", page.scroll.verticalScrollBar().value() == before)
check("slider: Settings itself is in that shade", look.palette(False)["bg"].lower() in prefs.styleSheet().lower(), look.palette(False)["bg"])
tab.changed("tone_sun", True)
slider.released.emit(12)
check("slider: a shade picked by hand turns the sun's switch off", kit.config.settings()["tone_sun"] is False
      and not tab.widgets["tone_sun"].isChecked())
kit.config.save({"tone_level": -1, "tone_sun": False})
tone.apply()

# --- in the browser -----------------------------------------------------------------------------------


async def pages():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)

        async def opened(top, body, act):
            errs = []
            ctx, pg = await screens84.open_frame(browser, scr.frame(top, body), 1)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await act(pg, screens84.frame_of(pg, "page"), screens84.frame_of(pg, "top"))
            await ctx.close()
            return errs

        async def sent(pg, start):
            return [m for _w, m in await pg.evaluate("window.__sent") if str(m).startswith(start)]

        async def deck_list(pg, f, top):
            tabs = await f.evaluate("[...document.querySelectorAll('#kc-tabs a')].map(a => a.dataset.tab)")
            check("tab bar: Anki's five links", tabs == ["decks", "add", "browse", "stats", "sync"], tabs)
            check("top bar: its links gave way", await top.evaluate(
                "getComputedStyle(document.querySelector('.header > .toolbar')).display") == "none")
            r = await top.evaluate("(() => { const m = document.querySelector('#kc-menu').getBoundingClientRect(),"
                                   " t = document.querySelector('.right-tray').getBoundingClientRect(); return [m.left, innerWidth - t.right]; })()")
            check("top bar: ☰ at the left edge, RWKV at the right one", r[0] < 24 and 0 <= r[1] < 24, r)
            sizes = await f.evaluate("[...document.querySelectorAll('#kc-tabs a')].map(a => a.getBoundingClientRect()).map(r => [r.width, r.height])")
            check("tab bar: each link at least 44 px each way", min(min(s) for s in sizes) >= 44, sizes)
            # -124: no tab is highlighted by itself, the current one neither; one is while it is pressed
            LOOK = "[...document.querySelectorAll('#kc-tabs a')].map(a => getComputedStyle(a)).map(s => s.backgroundColor + ' ' + s.color)"
            rest = await f.evaluate(LOOK)
            check("tab bar: Decks looks like the other tabs on the deck list, and is still said to be the current one", len(set(rest)) == 1
                  and rest[0].startswith("rgba(0, 0, 0, 0)")
                  and await f.evaluate("[...document.querySelectorAll('#kc-tabs [aria-current]')].map(a => a.dataset.tab).join()") == "decks", rest)
            at = await (await f.query_selector("[data-tab=decks]")).bounding_box()
            await pg.mouse.move(at["x"] + at["width"] / 2, at["y"] + at["height"] / 2)
            await pg.mouse.down()
            held = await f.evaluate(LOOK)
            check("  pressed: its pill is there at once, the others as they were", held[0] != rest[0] and not held[0].startswith("rgba(0, 0, 0, 0)")
                  and held[1:] == rest[1:], held)
            await pg.mouse.move(5, 300)  # (let go elsewhere: no tap)
            await pg.mouse.up()
            await pg.wait_for_timeout(450)
            check("  let go: gone again", await f.evaluate(LOOK) == rest)
            # -125: nor is the current deck's row; the shade is there while a row is pressed
            SHADE = "[...document.querySelectorAll('tr.deck')].map(r => [...new Set([...r.cells].map(c => getComputedStyle(c).backgroundColor))].join())"
            rest = await f.evaluate(SHADE)
            now = await f.evaluate("[...document.querySelectorAll('tr.deck')].findIndex(r => r.classList.contains('current'))")
            check("deck list: the current deck's row looks like the others, and is still marked for the controller", now >= 0
                  and set(rest) == {"rgba(0, 0, 0, 0)"}, (now, rest))
            LINES = "[...document.querySelectorAll('tr.deck')].map(r => [...r.cells].map(c => getComputedStyle(c)).map(s => s.backgroundImage + s.backgroundSize + s.backgroundPosition).join())"
            lines = await f.evaluate(LINES)
            for i in (now, 0 if now else 1):
                at = await (await f.query_selector_all("tr.deck a.deck"))[i].bounding_box()
                await pg.mouse.move(at["x"] + at["width"] / 2, at["y"] + at["height"] / 2)
                check(f"  row {i} under a pointer (iOS after a tap): its line stays, and no shade", await f.evaluate(LINES) == lines
                      and "gradient" in lines[now or 1] and await f.evaluate(SHADE) == rest)
                await pg.mouse.down()
                held = await f.evaluate(SHADE)
                check(f"  row {i} pressed: all of it is shaded, no other row", held[i] == "rgba(120, 120, 128, 0.16)"
                      and held[:i] + held[i + 1:] == rest[1:], held)
                await pg.mouse.move(5, 300)
                await pg.mouse.up()
                check("  let go: gone again", await f.evaluate(SHADE) == rest)
            await f.evaluate("document.querySelector('[data-tab=stats]').click()")
            check("tab bar: a tap runs the link", await sent(pg, "kcnb:tab") == ["kcnb:tab:stats"])
            check("large title: the page's name first", await f.evaluate("document.querySelector('#kc-large').textContent") == "Decks")
            await f.evaluate("document.body.style.minHeight = '1600px'")
            for y_ in (30, 80, 200):
                await f.evaluate(f"window.scrollTo(0, {y_})")
                await pg.wait_for_timeout(50)
            await pg.wait_for_timeout(400)
            check("scrolling down: the tab bar shrinks", await f.evaluate("document.documentElement.classList.contains('kc-mini')"))
            check("  and says the title has gone, once", await sent(pg, "kcnb:title") == ["kcnb:title:1"], await sent(pg, "kcnb:title"))
            await f.evaluate("document.querySelector('[data-tab=decks]').click()")
            await pg.wait_for_timeout(700)
            check("a tap on Decks goes back to the top", await f.evaluate("document.scrollingElement.scrollTop") < 1)
            check("  where the bar is full size and the title is back", not await f.evaluate(
                "document.documentElement.classList.contains('kc-mini')") and (await sent(pg, "kcnb:title"))[-1] == "kcnb:title:0")
            check("  (that tap was no link)", await sent(pg, "kcnb:tab") == ["kcnb:tab:stats"])
            await f.evaluate("kcTabs({sync: 2, spin: false})")
            check("tab bar: a dot when something waits to sync", await f.evaluate(
                "getComputedStyle(document.querySelector('[data-tab=sync]'), '::after').backgroundColor") == "rgb(255, 56, 60)")
            await top.evaluate("kcBar(true, 'Decks', true)")
            await pg.wait_for_timeout(260)
            n = await top.evaluate("(() => { const r = document.querySelector('#kc-name').getBoundingClientRect(); return [(r.left + r.right) / 2 - innerWidth / 2,"
                                   " getComputedStyle(document.querySelector('#kc-name')).opacity]; })()")
            check("the small title: in the middle of the top bar", abs(n[0]) < 1.5 and float(n[1]) > 0.95, n)
            WHO = """(() => { const e = document.querySelector('#kc-who'), r = e.firstChild.getBoundingClientRect(), n = document.querySelector('#kc-name');
              const h = document.querySelector('.header').getBoundingClientRect(), s = getComputedStyle(e);
              return [e.textContent, (r.left + r.right) / 2 - innerWidth / 2, (r.top + r.bottom) / 2 - (h.top + h.bottom) / 2, +s.opacity,
                      parseFloat(s.fontSize), parseFloat(getComputedStyle(n).fontSize), +getComputedStyle(n).opacity, r.width]; })()"""
            await top.evaluate("kcBar(true, 'Decks', false, 'Profile')")
            await pg.wait_for_timeout(300)
            w = await top.evaluate(WHO)
            check("-98: the profile's name, small, in the middle of the top bar", w[0] == "Profile" and abs(w[1]) < 1.5 and abs(w[2]) < 1
                  and w[3] > 0.5 and w[4] < w[5] and w[6] == 0, w)
            await top.evaluate("kcBar(true, 'Decks', false, 'A profile whose name is far too long for the middle of the bar')")
            await pg.wait_for_timeout(50)
            free = await top.evaluate("""(() => { const l = document.querySelector('.left-tray').getBoundingClientRect(), t = document.querySelector('.right-tray'),
              r = t.getBoundingClientRect(), n = document.querySelector('#kc-who').getBoundingClientRect(); return [n.left - l.right, r.left - n.right]; })()""")
            check("... a long one between ☰ and RWKV", min(free) >= 0, free)
            await top.evaluate("kcBar(true, 'Decks', true, 'Profile')")
            await pg.wait_for_timeout(300)
            w = await top.evaluate(WHO)
            check("... and out of the way of the page's title", w[3] == 0 and w[6] > 0.95, w)
            covers = await f.evaluate("document.querySelectorAll('.kc-cover').length")
            rows = await f.evaluate("[...document.querySelectorAll('tr.deck')].map(r => r.getBoundingClientRect().height)")
            check("covers: one for each top-level deck, and no row grows for it", covers == 4 and max(rows) <= 51, (covers, rows))
            over = await f.evaluate("document.documentElement.scrollWidth - innerWidth")
            check("nothing wider than the screen", over <= 0, over)

        errs = await opened(scr.top("deckBrowser"), scr.decks(), deck_list)
        check("deck list: no script error", not errs, errs)

        async def study(pg, f, top):
            check("overview: the tab bar, and the deck's cover", await f.evaluate(
                "!!document.querySelector('#kc-tabs') && getComputedStyle(document.querySelector('center > h3'), '::before').content.length === 3"))
        errs = await opened(scr.top("overview"), scr.overview(), study)
        check("overview: no script error", not errs, errs)

        async def review(pg, f, top):
            check("review: the top bar keeps its links", await top.evaluate(
                "getComputedStyle(document.querySelector('.header > .toolbar')).display") != "none")
            check("review: no tab bar over the card", not await f.evaluate("!!document.querySelector('#kc-tabs')"))
        page_html = scr.card()
        errs = await opened(scr.top("review"), page_html, review)
        check("review: no script error", not errs, errs)
        kit.config.save({"bar_style": "classic", "deck_covers": False, "page_tint": "plain", "page_depth": "soft"})

        async def as_before(pg, f, top):
            check("all off: the links in the top bar, no tab bar, title, covers or light", await top.evaluate(
                "getComputedStyle(document.querySelector('.header > .toolbar')).display") != "none" and await f.evaluate(
                "!document.querySelector('#kc-tabs, #kc-large, .kc-cover') && getComputedStyle(document.body, '::before').content === 'none'"))
        await opened(scr.top("deckBrowser"), scr.decks(), as_before)
        kit.config.save({"bar_style": "capsule", "deck_covers": True, "page_tint": "accent", "page_depth": "medium"})

        # the answer bar: the group, the line, the grades' own colours
        s = scr
        body, bar = s.card(), s.answer_bar()
        ctx, pg = await screens84.open_frame(browser, s.frame(s.top("review"), body, bar, 90), 1)
        b = screens84.frame_of(pg, "bottom")
        import pages45

        await b.evaluate(f"showQuestion({json.dumps(pages45.QUESTION)}, 60)")
        await b.evaluate(f"showAnswer({json.dumps(pages45.answer_buttons())})")
        await pg.wait_for_timeout(300)
        r = await b.evaluate("(() => { const b = [...document.querySelectorAll('button[data-ease]')].map(e => e.getBoundingClientRect());"
                             " return [b[0].left, innerWidth - b[b.length - 1].right, b.length]; })()")
        check("answer buttons: one group, off both edges by the same", r[2] == 4 and 8 <= r[0] <= 60 and abs(r[0] - r[1]) < 1.5, r)
        await ctx.close()
        await browser.close()


asyncio.run(pages())

# the links read from the toolbar, an add-on's with them
got = toplinks.read_links("<a class=hitem aria-label=\"Decks\" href=# onclick=\"return pycmd('decks')\">Decks</a>"
                         "<a class=hitem href=# onclick=\"return pycmd('amboss')\"><img src=x>AMBOSS &amp; co</a>"
                         "<a href=# onclick=\"return pycmd('rwkv')\">RWKV</a>")
check("tab bar: an add-on's link comes along, RWKV stays on top", got == [("decks", "Decks"), ("amboss", "AMBOSS & co")], got)

# --- VoiceOver: not in the page unless it's on ----------------------------------------------------------
page_ = scr.decks()
check("VoiceOver off: none of its script in the page", "Options for" not in page_)
reading, a11y.reading = a11y.reading, lambda: True
check("VoiceOver on: there", "Options for" in scr.decks())
a11y.reading = reading

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed" + (": FAILED " + "; ".join(FAILS) if FAILS else ""))
sys.exit(1 if FAILS else 0)
