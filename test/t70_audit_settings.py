"""-70 independent review, settings: Preferences deleted a few seconds after it
closes (Anki only hid it: every visit stayed, about 20 MB offscreen, with
Kioku's Background timer asking iOS every second and every later Dark Mode
switch restyling it, about 3 s after five visits); the Phone pages Warm built
and nobody opened are Preferences' own (hidden), so a theme change reaches
them and they go with the window; Back on Preferences' list keeps Kioku's
text once iOS 26 Title Bars is turned off; a change of the space under the
answer bar sends the review bar once; Anki's pages put in their scroll area
after the window came to the front get the repaint after a scroll (Qt at a
fractional scale); Sharp Settings and Menus has no row (it never took
effect); the more_condense default names Note ›; Diagnostics' note says what
the page shows. Prints the memory and widgets per visit and Dark Mode's time
before and after five visits. Needs KIOKU_APP (ui39).

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_audit_settings.py
"""
import os
import sys
import time
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
from PyQt6 import sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


from aqt.qt import QAbstractScrollArea, QApplication, QLabel, QTimer, QWidget  # noqa: E402

import kioku.custom as custom  # noqa: E402
import kioku.windows as windows  # noqa: E402
from kioku.custom.review import bottombar  # noqa: E402
from kioku.custom.settings import apply, prefswindow, tabpages  # noqa: E402
from kioku.custom.settings.pages import general as general_pages  # noqa: E402
from kioku.custom.ui import cards, controls, pictures  # noqa: E402

# (the harness's Preferences says "kioku.background" is missing as it closes: not ours)
CAUGHT = []
sys.excepthook = lambda kind, value, tb: (print("raised", repr(value), tb and f"line {tb.tb_lineno}"), CAUGHT.append(repr(value)))  # (no traceback kept: it holds frames)

env = ui39.Env(night=False, settings={"slide_pages": False, "warm_pages": False})
HERE = os.path.dirname(os.path.abspath(__file__))
CUSTOM = os.path.join(os.path.dirname(HERE), "custom")


import paths  # noqa: E402

source = paths.kit_source


def rss_mb():
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith("VmRSS"):
                    return int(line.split()[1]) / 1024
    except OSError:
        pass
    return 0.0


def open_prefs():
    from aqt.preferences import Preferences

    return [w for w in QApplication.topLevelWidgets() if isinstance(w, Preferences)]


def ink(pm):
    """The first solid pixel's colour of a glyph."""
    img = pm.toImage()
    for y in range(img.height()):
        for x in range(img.width()):
            c = img.pixelColor(x, y)
            if c.alpha() > 200:
                return c.name()
    return None


def dark_glyph(pm, name):
    return ink(pm) == ink(pictures.pixmap(name, True))


# =============================================================================================
# 1. Preferences deleted once it has closed
import aqt  # noqa: E402
from aqt.theme import Theme, theme_manager  # noqa: E402


def dark_mode_ms(dark):
    """Dark Mode from ⋯: the theme saved, then Anki's apply_style (quick_theme's set_theme)."""
    env.mw.pm.set_theme(Theme.DARK if dark else Theme.LIGHT)
    t = time.perf_counter()
    theme_manager.apply_style()  # (palette, Qt's style sheet over every widget, theme_did_change)
    QApplication.processEvents()
    return 1000 * (time.perf_counter() - t)


# -74: Preferences is kept for the next opening (prefskeep, t74.py has its own checks with Dark Mode);
# this file checks the way a closed one goes when it isn't kept
custom.config.save({"keep_prefs": False})
dark_mode_ms(True)
dark_mode_ms(False)  # (the first switch also sets the style)
switch_before = max(dark_mode_ms(True), dark_mode_ms(False))
custom.config.save({"warm_pages": True})
widgets0 = len(QApplication.allWidgets())
rss = [rss_mb()]
prefs = env.preferences()
QTest.qWait(2500)  # Warm builds every page while it sits open
phone = prefs.kioku_phone
built = len(phone._pages)
check("(Warm built the Phone pages while Preferences sat open)", built >= 8, built)
timers = [t for t in prefs.findChildren(QTimer) if t.isActive() and not t.isSingleShot()]
check("(Kioku's Advanced page runs a repeating timer while Preferences is open)", len(timers) >= 1, timers)
prefs.close()
env.settle()
check("closed: still there at first (its save and what it started still find it)",
      not sip.isdeleted(prefs) and not prefs.isVisible())
sheet = prefs.styleSheet()
env.theme(True)
prefswindow.restyle_open()  # (theme_did_change in those seconds)
check("... a theme change then passes it by (closed)", prefs.styleSheet() == sheet)
env.theme(False)
prefswindow.restyle_open()
QTest.qWait(prefswindow.FREE_MS + 300)
env.settle()
check(f"closed: deleted {prefswindow.FREE_MS / 1000:.0f} s later, with its pages and timers (-69: hidden for good)",
      sip.isdeleted(prefs) and not open_prefs(), open_prefs())
del prefs, phone
rss.append(rss_mb())
counts = [len(QApplication.allWidgets())]
import types  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(HERE), "addons"))
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = env.mw
rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: None)
rt_opened = 0
for n in range(4):
    p = env.preferences()
    QTest.qWait(2500)
    pages = getattr(p.kioku_nav, "remaining_time", None)
    if n % 2 == 0 and pages is not None:  # Remaining Time's list and a page of it, as -69 had them
        pages.open()
        env.settle()
        pages.pages.open_fields()
        env.settle()
        rt_opened += 1
    p.close()
    env.settle()
    QTest.qWait(prefswindow.FREE_MS + 300)
    env.settle()
    del p, pages
    rss.append(rss_mb())
    counts.append(len(QApplication.allWidgets()))
check("(Remaining Time's pages opened in two of the visits)", rt_opened == 2, rt_opened)
left = open_prefs()
running = sum(1 for w in left for t in w.findChildren(QTimer) if t.isActive() and not t.isSingleShot())
print(f"     five visits: memory {' '.join(f'{m - rss[0]:+.0f}' for m in rss[1:])} MB after each (the first "
      f"loads what Preferences needs once), widgets {counts} (-69: about +20 MB and +1,275 widgets more "
      "with each visit, offscreen)")
check("five visits: no Preferences left, nor a repeating timer in one", not left and not running,
      (len(left), running))
check("five visits: no widget left from them", counts[-1] <= widgets0 + 2, (widgets0, counts))
switch_after = max(dark_mode_ms(True), dark_mode_ms(False))
print(f"     Dark Mode from ⋯: {switch_before:.0f} ms before the visits, {switch_after:.0f} ms after five "
      "(-69: about 3 s after five, offscreen)")
check("five visits: Dark Mode from ⋯ as quick as before them", switch_after < switch_before + 50,
      (switch_before, switch_after))

# a Preferences that Anki still holds as open is kept (it would hand over a deleted window)
kept = env.preferences()
slot = aqt.dialogs._dialogs["Preferences"]
slot[1] = kept
kept.done(0)  # (finished, not through Anki's close: still registered)
QTest.qWait(prefswindow.FREE_MS + 300)
env.settle()
check("finished while Anki still lists it as open: kept, and opened again", not sip.isdeleted(kept)
      and aqt.dialogs.open("Preferences", env.mw) is kept)
aqt.dialogs.markClosed("Preferences")
kept.show()  # (shown again, then closed as Anki closes it)
env.settle()
kept.close()
env.settle()
QTest.qWait(prefswindow.FREE_MS + 300)
env.settle()
check("... shown again and closed as Anki closes it: deleted then", sip.isdeleted(kept))
del kept

custom.config.save({"enabled": False})
plain = env.preferences()
plain.close()
env.settle()
QTest.qWait(prefswindow.FREE_MS + 300)
env.settle()
check("All Phone Changes off: Preferences as stock Kioku has it (hidden, not deleted)",
      not sip.isdeleted(plain), sip.isdeleted(plain))
custom.config.save({"enabled": True})

# =============================================================================================
# 2. a page built and not opened: Preferences' own, hidden
custom.config.save({"warm_pages": False})
prefs = env.preferences()
nav, phone = prefs.kioku_nav, prefs.kioku_phone
tabs = nav.tabs
page = phone.page_for("Text Size")  # (as Warm builds it)
top = getattr(page, "outer", None) or page.scroll  # (outer: a page with a pinned preview)
check("a page built and not opened: Preferences' own, hidden, not a tab",
      top.parent() is prefs and top.isHidden() and tabs.indexOf(top) < 0,
      (type(top.parent()).__name__ if top.parent() else None, top.isHidden(), tabs.indexOf(top)))
env.theme(True)
prefswindow.restyle_open()  # (theme_did_change)
env.settle()
phone.go("Text Size")
env.settle()
check("... then opened: it is the shown page", tabs.currentWidget() is top, type(tabs.currentWidget()).__name__)
glyphs = {s.minus.icon().pixmap(14, 14).toImage().pixelColor(7, 7).name()
          for s in top.findChildren(controls.StepButtons) if s.minus.isEnabled()}
check("... a theme change before it opened: its − glyphs white on the dark steppers (-69: black)",
      glyphs == {"#ffffff"}, glyphs)
chevrons = [dark_glyph(c.pixmap(), "chevron") for c in top.findChildren(QLabel, "kcChevron")]
marks = [dark_glyph(r.mark.pixmap(), "updown" if r.menu_mode else "chevron") for r in top.findChildren(controls.PickerRow)]
check("... and its chevrons and choice marks dark", all(chevrons) and marks and all(marks),
      (chevrons, marks))
env.theme(False)
prefswindow.restyle_open()
nav.back()
env.settle()
nav.back()
env.settle()

# built while the window was hidden: not shown over it when it shows again
prefs.hide()
env.settle()
hidden_built = phone.page_for("Top Bar")
prefs.show()
env.settle()
check("a page built while Preferences was hidden doesn't show over it when it shows",
      not hidden_built.scroll.isVisible(), hidden_built.scroll.geometry())

# a rotation with pages built and not opened: they stay where they are
for title in ("General", "Cards", "Gestures", "Start and Sync", "Decks"):
    phone.page_for(title)
before = tabs.currentIndex()
t = time.perf_counter()
windows._manager._refit_all()
ms = 1000 * (time.perf_counter() - t)
env.settle()
tops = {title: getattr(p, "outer", None) or p.scroll for title, p in phone._pages.items()}
stray = [title for title, w in tops.items() if w.isVisible() and tabs.currentWidget() is not w]
print(f"     a refit (rotation) of Preferences with {len(phone._pages)} Phone pages built: {ms:.1f} ms offscreen")
check("a refit (rotation): the built pages stay hidden, the list stays the page shown",
      not stray and tabs.currentIndex() == before, (stray, before, tabs.currentIndex()))

# =============================================================================================
# (navbar's switch is one with Windows' others since -84)
def navbar_row():
    return next(w for k, w in phone.widgets.items() if "navbar" in k.split("+"))


# 3. Back on Preferences' list after iOS 26 Title Bars is turned off
check("(iOS 26 Title Bars on: the bar's Back shows the chevron alone)",
      nav.bar.widget is not None and nav.bar.back.text() == "", nav.bar.back.text() if nav.bar.back else None)
check("Back's own text kept as it was before the glass look (-69: the empty text)",
      nav.bar.back_text == "‹ Back", nav.bar.back_text)
nav.open(phone.scroll)
env.settle()
phone.go("Redesigned Parts")
env.settle()
navbar_row().setChecked(False)
env.settle()
nav.back()
env.settle()
nav.back()
env.settle()
check("turned off on General, then Back to the list: Back reads ‹ Back (-69: blank, no icon)",
      nav.bar.back.text() == "‹ Back", (nav.bar.back.text(), nav.bar.back.icon().isNull()))
nav.open(phone.scroll)
env.settle()
phone.go("Redesigned Parts")
env.settle()
navbar_row().setChecked(True)
env.settle()
nav.back()
env.settle()
nav.back()
env.settle()
check("... on again: the chevron alone once more", nav.bar.back.text() == "" and not nav.bar.back.icon().isNull(),
      (nav.bar.back.text(), nav.bar.back.icon().isNull()))

# =============================================================================================
# 4. the review bar sent once for a change of the space under it
pushes = []
real_push = bottombar.push_live


def counted_push():
    pushes.append(1)
    real_push()


sent = []
web = types.SimpleNamespace(eval=lambda js: sent.append(js), adjustHeightToFit=lambda: None)
mw = env.mw
mw.bottomWeb, mw.reviewer, mw.state = web, types.SimpleNamespace(), "review"
bottombar.push_live = counted_push
try:
    for keys in ({"bottom_padding"}, {"bottom_padding_portrait"}, {"timer_size"}):
        pushes.clear()
        apply.apply_change(keys)
        check(f"review: {sorted(keys)[0]} changed: the bar pushed once (-69: twice for the space under it)",
              len(pushes) == 1, len(pushes))
    mw.state = "overview"
    # -97: with the iOS deck list on, the bar there is closed and its page is not shown again (it is
    # drawn anew, with the space of that moment, before it opens): nothing to tell
    for shown in (False, True):
        custom.config.save({"ios_pages": not shown})
        pushes.clear()
        sent.clear()
        apply.apply_change({"bottom_padding"})
        told = [js[:60] for js in sent if "--kc-pad" in js]
        check("overview: the space under its bar set as before while the bar shows" if shown else
              "overview: the closed bar is not told the space under it (-97)", len(told) == shown, told)
finally:
    custom.config.save({"ios_pages": True})
    bottombar.push_live = real_push
    mw.state = "deckBrowser"
    del mw.bottomWeb, mw.reviewer

# =============================================================================================
# 5. Anki's pages wrapped after the window came to the front: the repaint after a scroll
from kioku.custom.input import scrolling  # noqa: E402
from kioku.custom.input import scrollpaint

was = os.environ.get("QT_SCALE_FACTOR")
os.environ["QT_SCALE_FACTOR"] = "0.85"  # (the phone's: Anki's start sets it from the interface size)
try:
    check("(a fractional scale: partial repaints can leave lines)", scrollpaint.fractional())
    fresh = env.preferences()
    scrolling.scan(fresh)  # (the window came to the front)
    ftabs = fresh.kioku_nav.tabs
    plain = [i for i in range(1, ftabs.count()) if not isinstance(ftabs.widget(i), QAbstractScrollArea)]
    check("(Anki's pages not wrapped yet as the window comes to the front)", len(plain) >= 5, plain)
    fresh.kioku_nav.open(ftabs.widget(plain[0]))
    env.settle()
    wrapper = ftabs.widget(plain[0])
    wrapped = isinstance(wrapper, QAbstractScrollArea)
    check("an Anki page opened later: in its scroll area, repainted when a scroll ends (-69's pages had it)",
          wrapped and wrapper.viewport().property("kcRepaint") is True,
          (type(wrapper).__name__, wrapper.viewport().property("kcRepaint") if wrapped else None))
    for i in plain[1:]:
        tabpages.wrapped(ftabs, ftabs.widget(i))  # (Warm's way)
    late = [ftabs.tabText(i) for i in plain[1:] if not ftabs.widget(i).viewport().property("kcRepaint")]
    check("... and the ones Warm wraps", not late, late)
    fresh.close()
    env.settle()
finally:
    if was is None:
        os.environ.pop("QT_SCALE_FACTOR", None)
    else:
        os.environ["QT_SCALE_FACTOR"] = was
check("(the scale back: whole)", not scrollpaint.fractional())

# =============================================================================================
# 6. Sharp Settings and Menus: no row (it never took effect: Anki's start sets Qt's scale after it)
general = phone.page_for("General")
labels = [w.text() for w in general.scroll.widget().findChildren(QLabel)]
check("General › Look: no Sharp Settings and Menus row, its note says nothing of 100%",
      "Sharp Settings and Menus" not in labels and not [t for t in labels if "Sharp" in t or "100%" in t],
      [t for t in labels if "Sharp" in t or "100%" in t])
src = paths.settings_source()
check("... and no setting (-92)", "sharp_qt" not in custom.config.DEFAULTS and '"sharp_qt"' not in src)

# =============================================================================================
# 7. words
line = [x for x in source("config").splitlines() if x.strip().startswith('"more_condense"')]
check("more_condense's default says the note rows fold too (Note ›)", line and "Note ›" in line[0], line)
diag = cards.Page("Diagnostics")
general_pages.general(diag, phone)
text = " ".join(w.text() for w in diag.scroll.widget().findChildren(QLabel, "kcNote"))
check("Diagnostics' note says what the page shows: where the logs are, the errors caught",
      "Logs are in" in text and "errors" in text.lower(), text[:200])
speed_page = cards.Page("Start and Sync")
general_pages.start(speed_page, phone)
words = " ".join(w.text() for w in speed_page.scroll.widget().findChildren(QLabel))
check("no note sends you to Diagnostics for what each fix is doing", "Diagnostics shows" not in words
      and "Diagnostics shows" not in text, words[:120])

prefs.close()
env.settle()
odd = [c for c in CAUGHT if "background" not in c]
check("nothing raised (but the harness's missing kioku.background)", not odd, odd)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
os._exit(1 if FAILS else 0)
