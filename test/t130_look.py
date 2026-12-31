"""-130: deeper colours behind the decks (`page_depth`), the opening screen in dark (`opening_dark`) with iOS's own launch
screen black before it (tools/ipa/launchscreen.py), and no full screen (nofullscreen.py).

    [OUT130=folder] python3 t130_look.py
"""
import os
import re
import shutil
import struct
import sys
import tempfile
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import ui39  # noqa: E402

fullscreen = ui39._load_kioku("fullscreen")
env = ui39.Env(night=False)
import aqt  # noqa: E402
import aqt.main  # noqa: E402
from _aqt.forms.main_qt6 import Ui_MainWindow  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QColor, QMainWindow, QMenu, QPainter, QPixmap, Qt  # noqa: E402

from kioku.custom import config  # noqa: E402
from kioku.custom.bars import accent, pagecolour, tabbar  # noqa: E402
from kioku.custom.core import uikit  # noqa: E402
from kioku.custom.decks import congrats, deckskin, pagelook  # noqa: E402
from kioku.custom.settings import apply, lookpreview, painting, styles  # noqa: E402
from kioku.custom.system import nofullscreen, opening  # noqa: E402
from tools.ipa import infoplist, launchscreen  # noqa: E402

OUT = os.environ.get("OUT130")
failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- the colours behind the decks -------------------------------------------------------------------------------------
def light(c):
    f = [v / 255 / 12.92 if v / 255 <= 0.03928 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * f[0] + 0.7152 * f[1] + 0.0722 * f[2]


def contrast(a, b):
    a, b = sorted((light(a), light(b)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def over(top, alpha, under):
    return tuple(u + (t - u) * alpha for t, u in zip(top, under))


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


check("deeper than before unless chosen otherwise", config.DEFAULTS["page_depth"] == "medium" and set(deckskin.DEPTHS) == {"soft", "medium", "deep"})
seen = {}
for depth in deckskin.DEPTHS:
    config.save({"page_depth": depth})
    for night in (False, True):
        seen[depth, night] = light(deckskin.base_rgb(deckskin.tint_rgb("accent", night=night), night))
check("each strength is darker than the one before, light and dark", all(
    seen["soft", n] > seen["medium", n] * 1.3 and seen["medium", n] > seen["deep", n] * 1.3 for n in (False, True)), seen)
config.save({"page_depth": "soft"})
check("Soft is what it was", (deckskin.base_rgb((0, 136, 255), False), deckskin.base_rgb((0, 145, 255), True)) == ((228, 238, 249), (34, 49, 62))
      and "rgba(255, 255, 255, 0.80)" in deckskin.glow_css() and "--state-new" not in deckskin.glow_css())

# what is written on the cards, over the strongest place of the two lights (Plain: on its grey)
PLAIN = {False: {"fg": "#000000"}, True: {"fg": "#ffffff", "new": "#5aaeff", "learn": "#ff6961", "review": "#3ddc6c"}}
low = []
for depth in ("medium", "deep"):
    for night in (False, True):
        s = deckskin.SHADES[depth, night]
        inks = {**PLAIN[night], **{name.split("-")[1]: ink for name, ink in s.inks.items()}}
        assert {"new", "learn", "review", "subtle", "faint"} <= set(inks), inks
        if s.links:  # (the default accent, as it is in a link)
            c = accent.colour(night)
            inks["link"] = "#%02x%02x%02x" % tuple(round(v * s.links / 100) for v in rgb(c))
        config.save({"page_depth": depth})
        for tint in (*deckskin.TINTS, "accent", "day", "plain"):
            base = deckskin.ground(night, tint)
            colour = deckskin.tint_rgb(tint, night=night) or base
            for glow in (0, *s.glow):
                card = over(s.card[:3], s.card[3], over(colour, glow, base))
                for name, ink in inks.items():
                    if contrast(rgb(ink), card) < (2.3 if name == "faint" else 4.5):
                        low.append((depth, night, tint, glow, name, round(contrast(rgb(ink), card), 2)))
            for glow in s.glow:  # the page's title, and a description's links, right on the page
                for name in {"fg", "link"} & set(inks):
                    if contrast(rgb(inks[name]), over(colour, glow, base)) < 4.5:
                        low.append((depth, night, tint, glow, name, round(contrast(rgb(inks[name]), over(colour, glow, base)), 2)))
check("names, counts and small text can be read on every background", not low, low[:8], len(low))
s, low = deckskin.SHADES["soft", True], []
config.save({"page_depth": "soft"})
for tint in (*deckskin.TINTS, "accent", "day"):
    base, colour = deckskin.ground(True, tint), deckskin.tint_rgb(tint, night=True)
    low += [(tint, got) for glow in (0, *s.glow) if (got := contrast(rgb(s.inks["fg-subtle"]), over(s.card[:3], s.card[3], over(colour, glow, base)))) < 4.5]
check("... small text on Soft's dark cards too", not low, low[:8])
low = []
for name in accent.COLOURS:
    config.save({"accent": name})
    low += [(name, night, got) for night in (False, True) if (got := contrast((255, 255, 255), rgb(accent.fill(night)))) < 4.5]
check("Due Only while it is on: its white letters can be read on every accent, light and dark", not low, low)
config.save({"accent": "blue"})
# the finished deck's page has no cards: its text and links stand on the page itself
sheet = open(os.path.join(ROOT, "custom", "web", "decks", "congrats.css"), encoding="utf-8").read()
text_part = int(re.search(r"\.congrats p \{[^}]*color-mix\(in srgb, var\(--fg\) (\d+)%, transparent\)", sheet).group(1)) / 100
link_part = int(re.search(r"\.congrats a \{ color: var\(--kc-act, color-mix\(in srgb, var\(--kc-accent\) (\d+)%, var\(--fg\)\)\)", sheet).group(1)) / 100
low, least = [], {}
for depth in deckskin.DEPTHS:
    config.save({"page_depth": depth})
    for night in (False, True):
        s, fg, act = deckskin.SHADES[depth, night], rgb(PLAIN[night]["fg"]), rgb(accent.colour(night))
        link = tuple(v * s.links / 100 for v in act) if s.links else over(act, link_part, fg)
        for tint in (*deckskin.TINTS, "accent", "day", "plain"):
            base = deckskin.ground(night, tint) or ((44, 44, 44) if night else (245, 245, 245))
            colour = deckskin.tint_rgb(tint, night=night) or base
            for glow in (0, *s.glow):
                page = over(colour, glow, base)
                for name, ink in (("text", over(fg, text_part, page)), ("link", link)):
                    got = round(contrast(ink, page), 2)
                    least[name] = min(least.get(name, 99), got)
                    if got < 4.5:
                        low.append((depth, night, tint, glow, name, got))
check("a finished deck's page: its small text and links can be read on every background", not low, low[:8], len(low), least)
config.save({"page_depth": "medium"})
css = deckskin.glow_css("accent")
check("the light page's inks stay out of the dark one", ":root:root:not(.night-mode)" in css and css.index("--state-new: #0050c8") < css.index(":root:root.night-mode"))
check("a description's links go with them", "--fg-link: var(--kc-act)" in css)

# the rows' ⋯ and chevron are pictures: painted in what reads on those cards
shown = {}
for depth in deckskin.DEPTHS:
    config.save({"page_depth": depth})
    shown[depth] = pagelook._icons(*pagelook._greys())
check("⋯ and the chevrons are drawn in the strength's own greys", "%237b7d86" in shown["medium"] and "%234c4d54" in shown["medium"]
      and "%2363656e" in shown["deep"] and "%2363656e" not in shown["soft"] and "%23737373" in shown["soft"], shown["soft"][:200])

# Plain has strengths too: its grey
config.save({"page_tint": "plain"})
greys = {}
for depth in deckskin.DEPTHS:
    config.save({"page_depth": depth})
    greys[depth] = (deckskin.ground(False), deckskin.ground(True), deckskin.page_colour(), bool(deckskin.glow_css()))
check("Plain at Soft is Anki's page", greys["soft"] == (None, None, pagecolour._canvas(), False), greys)
config.save({"page_depth": "soft"})
check("... with Anki's greys, its rows' pictures too", deckskin.inks(False) == deckskin.inks(True) == {}, deckskin.inks(True))
check("... deeper it is a deeper grey, light and dark", all(len(set(c)) == 1 for d in ("medium", "deep") for c in greys[d][:2])
      and 245 > greys["medium"][0][0] > greys["deep"][0][0] and 44 > greys["medium"][1][0] > greys["deep"][1][0]
      and greys["deep"][2] == "rgb({}, {}, {})".format(*greys["deep"][0]), greys)
config.save({"page_tint": "accent", "page_depth": "medium"})

# the page of a finished deck
look = congrats.look(None)
check("the finished deck's page has the deck pages' background", "--canvas: rgb(" in look and "--state-new" in look and "var(--kc-act, color-mix(" in look)
barstyle_capsule, pagecolour.barstyle.capsule = pagecolour.barstyle.capsule, lambda: True
pagecolour.page.colour = ""
tabbar.active, tabbar_active = lambda: True, tabbar.active
tabbar.congrats_js()
check("... and the bars have it with it", pagecolour.page.colour == deckskin.page_colour(), pagecolour.page)
pagecolour.barstyle.capsule, tabbar.active = barstyle_capsule, tabbar_active
config.save({"page_depth": "a new one"})
check("a strength this version doesn't know: Medium", deckskin.shade(False) == deckskin.SHADES["medium", False])
config.save({"page_depth": "medium"})
check("the bars have the page's new colour with it", pagecolour.hex_of(deckskin.page_colour()) == "#%02x%02x%02x" % deckskin.base_rgb(deckskin.tint_rgb(), False)
      and {"decks.pagelook.redraw", "bars.pagecolour.theme_turned"} <= {s.run for s in apply.wanted({"page_depth"})})
check("Capsule and Classic each keep theirs", "page_depth" in styles.KEPT)
prefs = env.preferences()
phone = prefs._kioku_custom_nav.phone if hasattr(prefs, "_kioku_custom_nav") else None
if phone is None:
    from kioku.custom.settings import phone as phone_mod
    phone = next(o for o in __import__("gc").get_objects() if isinstance(o, phone_mod.PhoneTab))
phone.page_for("Appearance")
check("Settings › Appearance has it, and the opening screen's", {"page_depth", "opening_dark"} <= set(phone.widgets), sorted(phone.widgets))
picture = lookpreview.LookPreview()
picture.resize(400, 212)
got, ok = {}, {}
for depth in deckskin.DEPTHS:
    config.save({"page_depth": depth})
    image = picture.grab().toImage()
    got[depth] = image.pixelColor(40, 206).lightness()
    c = painting.colours()
    drawn = []
    text, lookpreview.text = lookpreview.text, lambda p, r, words, colour, *a, **k: drawn.append((words, colour))
    paper = QPixmap(400, 700)
    p = QPainter(paper)
    lookpreview.draw_decks(p, 400, 700, c)
    p.end()
    lookpreview.text = text
    wants = deckskin.inks(False)
    counts = dict(drawn)
    ok[depth] = counts["185"] == wants.get("state-review", c["review"]) and counts["32"] == wants.get("state-new", c["new"]) and counts["0"] == wants.get("fg-faint", c["sub"])
check("its picture goes with it", got["soft"] > got["medium"] > got["deep"], got)
check("... its counts too", all(ok.values()), ok)
config.save({"page_depth": "deep"})
ours = painting.colours()
config.save({"ios_pages": False})
check("the kit's look for the decks off: Anki's page, on the bars and in the picture too", deckskin.ground(False) is None and deckskin.ground(True, "sky") is None
      and deckskin.page_colour() == pagecolour._canvas() and painting.colours()["page"] == painting.colours()["card"] != ours["page"]
      and painting.colours()["row"] == "#ffffff", painting.colours(), ours)
paper = QPixmap(400, 700)
p = QPainter(paper)
lookpreview.draw_decks(p, 400, 700, painting.colours())
p.end()
drawn = paper.toImage()
row = [drawn.pixelColor(x, y) for x in range(20, 60) for y in range(100, 330)]
check("... nor a light of the color on it, nor covers", all(drawn.pixelColor(*at).name() == painting.colours()["page"] for at in ((6, 200), (6, 350), (390, 480)))
      and all(max(c.red(), c.green(), c.blue()) - min(c.red(), c.green(), c.blue()) < 12 for c in row), [drawn.pixelColor(6, y).name() for y in (200, 350, 480)])
config.save({"ios_pages": True, "page_depth": "medium"})

# --- the opening screen -----------------------------------------------------------------------------------------------
asked = []
uikit_update, uikit.update_status_bar = uikit.update_status_bar, lambda: asked.append(uikit._opening)


def opened(meta):
    opening._meta = meta
    w = opening.show()
    env.settle()
    image, dark = w.grab().toImage(), w.dark
    style = uikit._status_style(lambda: 0)
    if OUT:
        image.save(os.path.join(OUT, f"opening-{'dark' if dark else 'light'}.png"))
    w._gone()
    return image.pixelColor(5, 5).name(), dark, style


LIGHT_APP = {"theme": 1}
check("the opening screen is dark in a light app too, with a white clock over it", opened(LIGHT_APP) == ("#000000", True, 1))
check("... once it has gone the clock goes by the app again", uikit._opening is None and asked == [True, None]
      and uikit._status_style(lambda: 0) == 3, asked, uikit._opening)
check("switched off: as the app, light", opened({**LIGHT_APP, config.KEY: {"opening_dark": False}}) == ("#ffffff", False, 3))
check("... and dark", opened({"theme": 2, config.KEY: {"opening_dark": False}}) == ("#000000", True, 1))
opening._meta = {config.KEY: {"enabled": False}}
check("All Changes off, as this start finds it: none", opening._kept("enabled") is False)
opening._meta = {config.KEY: "not settings"}
check("settings that are no settings: the kit's own", opening._kept("opening") is True and opened(opening._meta)[1] is True)
opening._meta = {}
uikit.update_status_bar = uikit_update

# iOS's own launch screen, in the app's files
real = os.path.join(os.environ["KIOKU_APP"], "LaunchScreen.storyboardc")
with tempfile.TemporaryDirectory() as tmp:
    app = os.path.join(tmp, "Kioku.app")
    os.makedirs(app)
    shutil.copy2(os.path.join(os.environ["KIOKU_APP"], "Info.plist"), app)
    shutil.copytree(real, os.path.join(app, "LaunchScreen.storyboardc"))
    view = next(os.path.join(app, "LaunchScreen.storyboardc", n) for n in os.listdir(real) if "-view-" in n)
    before = open(view, "rb").read()
    if launchscreen.UNUSED not in before:  # (else KIOKU_APP is one patched already)
        check("iOS's launch screen is made black", launchscreen.make_dark(app) == "launch screen black")
        after = open(view, "rb").read()
        found = launchscreen._values(after)
        kind, at, size = found[b"UIWhite"][0]
        check("... its colour a plain black, everything else in its place", len(after) == len(before) and struct.unpack_from("<f", after, at)[0] == 0.0
              and launchscreen.SYSTEM not in found and [len(v) for v in found.values()] == [len(v) for v in launchscreen._values(before).values()]
              and sum(a != b for a, b in zip(after, before)) <= 6)
        check("... done twice, the same", launchscreen.make_dark(app) == "launch screen black" and open(view, "rb").read() == after)
        with infoplist._info(app) as info:
            check("... with a white clock over it", info["UIStatusBarStyle"] == "UIStatusBarStyleLightContent")
        for name, odd in (("cut short", before[:900]), ("another format", b"bplist00" + before[8:]), ("two colours", before.replace(b"UIAlpha", b"UIWhite"))):
            with open(view, "wb") as f:
                f.write(odd)
            check(f"a file that is {name} stays as it is", "own" in launchscreen.make_dark(app) and open(view, "rb").read() == odd)
    os.remove(view)
    check("no such file: said, and no error", "own" in launchscreen.make_dark(app))

# --- no full screen ---------------------------------------------------------------------------------------------------
window = QMainWindow()
form = Ui_MainWindow()
form.setupUi(window)
form.actionFullScreen.setShortcut("F11")
window.form, window.fullscreen = form, False
window.show_menubar = lambda: shown.append(True)
shown = []
gui_hooks.webview_will_set_content.append(fullscreen._add_swipe)  # (as Kioku's own patches do)


def page():
    content = types.SimpleNamespace(head="", body="", css=[], js=[])
    fullscreen._add_swipe(content, None)
    return content.head


saved, aqt.mw = aqt.mw, window
window.pm = saved.pm
try:
    check("(before: Kioku has the row, and its swipe on every page)", form.actionFullScreen.isVisible() and "swipe-right" in page())
    window.setWindowState(Qt.WindowState.WindowFullScreen)
    window.fullscreen = True
    nofullscreen.apply()
    rows = [a for a in form.menuqt_accel_view.actions() if a.isVisible() and not a.isSeparator()]
    check("☰ › View has no Full Screen any more, and keeps the rest", form.actionFullScreen not in rows and len(rows) == 3, [a.text() for a in rows])
    view = form.menuqt_accel_view
    view.ensurePolished(), view.sizeHint()
    check("... with no line left at its top", all(view.actionGeometry(x).height() <= 0 for x in view.actions() if x.isSeparator()),
          [(x.text(), view.actionGeometry(x)) for x in view.actions()])
    check("... its key does nothing", not form.actionFullScreen.isEnabled())
    check("... and no page carries the script for leaving it", page() == "")
    check("a window left in full screen comes out of it", not window.fullscreen and not window.windowState() & Qt.WindowState.WindowFullScreen and shown == [True], shown)
    nofullscreen.apply()
    check("... once", shown == [True])
    config.save({"enabled": False})
    nofullscreen.apply()
    check("All Changes off: Kioku's own is back", form.actionFullScreen.isVisible() and form.actionFullScreen.isEnabled() and "swipe-right" in page())
    config.save({"enabled": True})
    check("... with the switch, at once", "system.nofullscreen.apply" in {s.run for s in apply.wanted({"enabled"})})
    fullscreen.SWIPE, nofullscreen._swipe[:] = False, []  # (an iPad: Kioku itself leaves it off)
    nofullscreen.apply()
    config.save({"enabled": False})
    nofullscreen.apply()
    check("an iPad's swipe stays off", fullscreen.SWIPE is False)
    config.save({"enabled": True})
finally:
    aqt.mw = saved

print("all passed" if not failed else f"{len(failed)} FAILED: {failed}")
sys.stdout.flush()
os._exit(1 if failed else 0)
