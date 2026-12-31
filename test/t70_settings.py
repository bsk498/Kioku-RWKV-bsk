"""-70 settings review: a second cut of redundant switches (five rows gone,
their keys kept on, a stored off turned back on), notes under the right
cards and no page title repeated over its first group, the gesture choices
in Title Case, Diagnostics' reset in its own group, Anki's restart note
under the pages it is about; choices beside their label with the value at
the chevrons (the box keeps its width), the pinned answer bar preview as
wide as the cards in landscape, swipe back's recognizer left on by
landscape's edge pass and its classes made once; Anki's pages put in
Kioku's scroll area when first opened (Preferences opens faster), the
kit's pages never wrapped by a refit (rotation); nothing built twice; dead
code gone. Prints Preferences' open time with and without the lazy pages.
Needs KIOKU_APP (ui39).

    python3 t70_settings.py
"""
import os
import statistics
import sys
import time
import types
from pathlib import Path

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("tidy_prefs")  # (Anki's own rows and names; -84's: t84_more.py)
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


from aqt.qt import (  # noqa: E402
    QAbstractScrollArea, QCheckBox, QColor, QFrame, QImage, QLabel, QPushButton, QScrollArea, QScrollerProperties,
    Qt, QVBoxLayout, QWidget,
)

import kioku.custom as custom  # noqa: E402
import kioku.windows as windows  # noqa: E402
from kioku.custom.input import edgeback, landscape  # noqa: E402
from kioku.custom.settings import apply, migrate, phone as pages_of, tabpages, warm  # noqa: E402
from kioku.custom.ui import cards as ui_cards, controls, look, sheets  # noqa: E402

env = ui39.Env(night=False, settings={"warm_pages": False, "slide_pages": False})
HERE = os.path.dirname(os.path.abspath(__file__))
CUSTOM = os.path.join(os.path.dirname(HERE), "custom")


import paths  # noqa: E402

source = paths.kit_source


def notes(page):
    return [w.text() for w in page.scroll.widget().findChildren(QLabel, "kcNote")]


def order(page):
    """The page's widgets from the top: headers, cards and notes."""
    lay = page.layout
    return [lay.itemAt(i).widget() for i in range(lay.count()) if lay.itemAt(i).widget() is not None]


def row_texts(page):
    out = []
    for w in page.scroll.widget().findChildren(QWidget):
        if w.objectName() == "kcRow":
            labels = [lb.text() for lb in w.findChildren(QLabel) if lb.text() and lb.objectName() != "kcValue"]
            out += labels[:1]
        elif isinstance(w, controls.PickerRow):
            out.append(w.title)
        elif isinstance(w, QPushButton) and w.objectName() == "kcAction":
            out.append(w.text())
    return out


def ink_runs(widget):
    """Runs of columns with ink (alpha over 60), left to right."""
    img = QImage(widget.size(), QImage.Format.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    widget.render(img)
    cols = [x for x in range(img.width()) if any(img.pixelColor(x, y).alpha() > 60 for y in range(img.height()))]
    runs = []
    for x in cols:
        if runs and x - runs[-1][1] <= 3:
            runs[-1][1] = x
        else:
            runs.append([x, x])
    return runs


# --- the second cut of redundant switches ------------------------------------------------------
GONE = {"settings_search": "Search Field", "no_auto_pad": "Number Pad Only When Tapped",
        "scrolling": "Drag to Scroll in Lists", "scroll_to_top": "Status Bar Tap Scrolls to Top",
        "battery": "Battery Savers"}
check("the five keys are in NO_ROW, on by default",
      all(k in migrate.NO_ROW and custom.config.DEFAULTS[k] is True for k in GONE),
      [k for k in GONE if k not in migrate.NO_ROW])

prefs = env.preferences()
nav = prefs.kioku_nav
phone = prefs.kioku_phone
pages = {t: phone.page_for(t) for t in (*pages_of.SECTIONS, *pages_of.SUBPAGES)}
all_rows = [r for p in pages.values() for r in row_texts(p)]
check("no row of a removed switch on any Phone page",
      not [t for t in GONE.values() if t in all_rows], [t for t in GONE.values() if t in all_rows])
stale = ("Search Field", "Number pad:", "Drag to Scroll", "Status bar tap", "Battery Savers", "(-57)",
         "Diagnostics shows what", "read from not read yet")
said = [(title, s) for title, p in pages.items() for n in notes(p) for s in stale if s in n]
check("no note names a removed switch or a stale place", not said, said)
check("the search field is always there", nav.search is not None and nav.search.field.isVisibleTo(prefs))
check("LIVE_TOP no longer lists landscape_taps (no row since -57)", "landscape_taps" not in apply.LIVE_TOP)

# a stored off comes back on at the next start, and what was read earlier in that start follows
custom.config.save({k: False for k in GONE} | {"profiling": False})
QScrollerProperties.unsetDefaultScrollerProperties()
migrate.run()
stored = custom.config.stored_settings()
check("_migrate: each stored off is on again", all(stored.get(k) is True for k in GONE),
      {k: stored.get(k) for k in GONE})
check("_migrate: one's own settings untouched (Backups every 4 h)",
      stored.get("backup_hours") == 4 and stored.get("bar_style") == "capsule", stored.get("backup_hours"))
import logging  # noqa: E402

check("_migrate: the log levels follow at once (quiet: battery savers on, profiling off)",
      logging.getLogger("aqt").level == logging.WARNING, logging.getLogger("aqt").level)
delay = QScrollerProperties().scrollMetric(QScrollerProperties.ScrollMetric.MousePressEventDelay)
check("_migrate: the scrollers' feel follows at once (0.12 s press delay)", abs(delay - 0.12) < 1e-6, delay)
custom.config.save({"profiling": True})

# apply_change: a rowless key moves only with "everything"
from kioku.custom.input import scrolling  # noqa: E402

calls = []
real_defaults = scrolling.set_defaults
scrolling.set_defaults = lambda: calls.append(1)
try:
    apply.apply_change({"scrolling"})
    alone = len(calls)
    apply.apply_change({"enabled"})
    every = len(calls) - alone
finally:
    scrolling.set_defaults = real_defaults
check("apply_change: Drag to Scroll's key alone does nothing; All Phone Changes re-applies",
      alone == 0 and every == 1, (alone, every))

# --- notes, headers and labels ---------------------------------------------------------------
general = pages["General"]
check("General: every note short (-84: under 260 characters; 1,214 in -69), no Sharp (no row)",
      notes(general) and all(len(n) < 260 and "Sharp" not in n for n in notes(general)), [len(n) for n in notes(general)])
heads = [w.text() for w in general.scroll.widget().findChildren(QLabel, "kcSection")]
check("General: no Preferences group (its only row was Search Field)", "Preferences" not in heads, heads)
cards_page = pages["Cards"]
check("Cards: Hold a Card for Its Menu", "Hold a Card for Its Menu" in row_texts(cards_page), row_texts(cards_page))
repeated = []
for title, page in pages.items():
    first = next((w for w in order(page) if isinstance(w, QLabel) and w.objectName() == "kcSection"
                  or isinstance(w, QFrame) and w.objectName() == "kcCard"), None)
    if isinstance(first, QLabel) and first.text() == title:
        repeated.append(title)
check("no Phone page repeats its title over its first group (Top Bar, Diagnostics)", not repeated, repeated)
diag = order(pages["General"])
cards = [w for w in diag if isinstance(w, QFrame) and w.objectName() == "kcCard"]
last_rows = [b.text() for b in cards[-1].findChildren(QPushButton, "kcAction")] if cards else []
others = [b.text() for c in cards[:-1] for b in c.findChildren(QPushButton, "kcAction")]
check("Diagnostics: Reset All to Defaults… alone in the last group",
      last_rows == ["Reset All to Defaults…"] and "Reset All to Defaults…" not in others, (last_rows, others))
battery = pages["General"]
b_rows = row_texts(battery)
b_order = order(battery)
first_card = next(i for i, w in enumerate(b_order) if isinstance(w, QFrame) and w.objectName() == "kcCard")
after = b_order[first_card + 1]
check("General: the first card's note right under it; backups' row is with the backups in Start and Sync (-135)",
      "Back Up Every" not in b_rows and "Back Up Every" in row_texts(pages["Start and Sync"]) and isinstance(after, QLabel) and after.text().startswith("While Reviewing"),
      (b_rows, isinstance(after, QLabel) and after.text()[:40]))
cores = {t: sum(1 for n in notes(pages[t]) if "cores" in n or "always on;" in n) for t in ("General", "RWKV")}
check("RWKV's page: Processor Cores, with one note under it (-98; in General up to -97)",
      cores == {"General": 0, "RWKV": 1} and "Processor Cores" in row_texts(pages["RWKV"]) and "Processor Cores" not in b_rows, cores)
root = order(nav.root_page)
restart = next((i for i, w in enumerate(root) if isinstance(w, QLabel) and "restart" in w.text().lower()), None)
before = root[restart - 1] if restart else None
pages_card = isinstance(before, QFrame) and any(
    "Appearance" in (lb.text(), lb.property("kcFull")) for lb in before.findChildren(QLabel))
check("Preferences: Anki's restart note right under the pages' card (not the tools')",
      restart is not None and pages_card, restart)
gestures = pages["Gestures"]
pickers = {r.title: r for r in gestures.scroll.widget().findChildren(controls.PickerRow)}
swipe = list(pickers["Swipe Left"].options.values()) if "Swipe Left" in pickers else []
pickers.update({r.title: r for r in pages["Taps on the Card"].scroll.widget().findChildren(controls.PickerRow)})
question = list(pickers["Tap"].options.values()) if "Tap" in pickers else []
check("Gestures: the actions in Title Case (Deck Overview, Deck List, Tools Menu)",
      {"Deck Overview", "Deck List", "Tools Menu"} <= set(swipe) and "Tools Menu" in question
      and not [o for o in swipe + question if o.startswith("Back to the") or o == "Tools menu"], (swipe, question))
check("Gestures: Navigation keeps Swipe Back", "Swipe From the Edge to Go Back" in row_texts(gestures))

# --- Anki's pages: put in their scroll area when first opened --------------------------------
tabs = nav.tabs
anki = {tabs.tabText(i).replace("&", ""): tabs.widget(i) for i in range(1, tabs.count())
        if tabs.widget(i).property(tabpages.ADOPT_PENDING)}
plain = [t for t, w in anki.items() if not isinstance(w, QAbstractScrollArea)]
check("at open, Anki's pages are not wrapped yet (Kioku's Advanced scrolls by itself)",
      len(plain) >= 6 and "Appearance" in plain, sorted(anki))
nav.open_title("Appearance")
env.settle()
page = tabs.currentWidget()
check("opened: Appearance in Kioku's scroll area, made a list",
      isinstance(page, QScrollArea) and page.objectName() == windows.SCROLL_PAGE
      and page.widget() is not None and page.widget().property("kcAdopted"), type(page).__name__)

# choices beside their label: the value at the chevrons; the box keeps its width
body = page.widget()
style = prefs.form.styleComboBox
gap = None
runs = ink_runs(style)
if len(runs) >= 2:
    gap = runs[-1][0] - runs[-2][1]
check("Appearance › Style: its value 10 px before the chevrons (120 in -69), as a Phone page's",
      style.property("kcHug") and gap is not None and gap <= 14, (style.property("kcHug"), gap, runs))
check("Style keeps its width (a tap anywhere on it opens the menu)", style.width() >= 100, style.width())
lang = prefs.form.lang
check("Language, measured by the choice shown, fits beside its label", lang.property("kcHug") and not lang.property("kcStacked"))
track_right = max(c.mapTo(body, c.rect().topLeft()).x() + look.SWITCH_W for c in body.findChildren(QCheckBox)
                  if c.isVisible())
end = style.mapTo(body, style.rect().topLeft()).x() + runs[-1][1] if runs else None
check("Style's chevrons still end in line with the switches", end is not None and abs(end - track_right) <= 3,
      (end, track_right))
nav.back()
env.settle()
check("Back from Appearance to the list", tabs.currentIndex() == 0, tabs.currentIndex())

# a rotation refits the window: the kit's pages stay as they are
nav.open(phone.scroll)
env.settle()
phone.go("Appearance")
env.settle()
outer = phone._pages["Appearance"].outer
windows._manager._refit_all()
env.settle()
check("a refit (rotation) leaves the page its own tab, its preview pinned",
      tabs.indexOf(outer) >= 0 and tabs.currentWidget() is outer, (tabs.indexOf(outer), type(tabs.currentWidget()).__name__))
wrapped_now = [t for t, w in anki.items()
               if t != "Appearance" and not isinstance(w, QAbstractScrollArea) and tabs.indexOf(w) < 0]
check("a refit wraps none of Anki's unopened pages", not wrapped_now, wrapped_now)
nav.back()
env.settle()
nav.back()
env.settle()

# the pinned preview: as wide as the cards, centred with them
host = QWidget()
host.setWindowFlags(Qt.WindowType.Tool)  # (not a window Kioku fits to the screen)
host.setStyleSheet(sheets.page(False))
lay = QVBoxLayout(host)
lay.setContentsMargins(0, 0, 0, 0)
demo = ui_cards.Page("Answer Bar")
preview = QFrame()
preview.setMinimumHeight(60)
pinned = demo.pin(preview)
demo.section("Answer Bar").switch("AnkiMobile-Style Answer Bar", True, lambda _v: None)
demo.finish()
lay.addWidget(pinned)
host.show()
widths = {}
for width in (852, 393):
    host.resize(width, 393)
    env.settle()
    card = demo.scroll.widget().findChildren(QFrame, "kcCard")[0]
    widths[width] = (preview.mapTo(host, preview.rect().topLeft()).x(), preview.width(),
                     card.mapTo(host, card.rect().topLeft()).x(), card.width())
check("pinned preview in line with the cards in landscape (852) and portrait (393)",
      all(p[0] == p[2] and p[1] == p[3] for p in widths.values()) and widths[852][1] == 852 - 32,  # (-85: the full width with the phone on its side)
      widths)
host.close()

# Warm: every page made ready, each once
built = {}
phone._pages.clear()
original_builders = dict(pages_of.BUILDS)


def counting(title, build):
    def run(page, its_phone):
        built[title] = built.get(title, 0) + 1
        build(page, its_phone)
    return run


pages_of.BUILDS.update({t: counting(t, original_builders[t]) for t in pages_of.SECTIONS})
nav.warm = warm.Warm(nav)
for _ in range(100):  # (3 s on a free machine)
    if nav.warm.whole:
        break
    QTest.qWait(100)
QTest.qWait(300)
pending = [tabs.tabText(i) for i in range(tabs.count()) if tabs.widget(i).property(tabpages.ADOPT_PENDING)]
unwrapped = [t for t, w in anki.items() if tabs.indexOf(w) >= 0 and not isinstance(w, QAbstractScrollArea)]
check("Warm: Anki's pages wrapped and made lists, none left", not pending and not unwrapped, (pending, unwrapped))
for title in pages_of.SECTIONS:
    phone.go(title)
    env.settle()
    nav.back()
    env.settle()
check("nothing built twice: each Phone page built once by Warm, then only shown",
      built and all(n == 1 for n in built.values()) and len(built) == len(pages_of.SECTIONS), built)
first = nav.search.index()
check("the search's index made once (the same list the second time)", nav.search.index() is first and len(first) > 100,
      len(first))
nav.search.field.setText("video driver")
nav.search.show()
env.settle()
hits = [e for e in nav.search.shown if e.title.lower() == "video driver"]
check("search finds Anki's Video driver after the lazy wrap", hits, [e.title for e in nav.search.shown][:5])
if hits:
    nav.search._go(hits[0])
    env.settle()
    QTest.qWait(250)
    shown = tabs.currentWidget()
    check("its result opens Appearance (its scroll area)", isinstance(shown, QScrollArea)
          and tabs.tabText(tabs.currentIndex()).replace("&", "") == "Appearance", tabs.tabText(tabs.currentIndex()))
    nav.back()
    env.settle()
nav.search.field.setText("")
nav.search.show()
prefs.close()
env.settle()

# --- swipe back: the recognizer and its classes ---------------------------------------------
made, calls, tries = [], [], [0]


class FakeObjCClass:
    """rubicon's ObjCClass stand-in: a class statement on one makes a class; a name made twice raises."""
    registry: dict = {}

    def __init__(self, name):
        self.name = name

    def __mro_entries__(self, bases):
        return (FakeBase,)


class FakeBase:
    def __init_subclass__(cls, **kw):
        if cls.__name__ in FakeObjCClass.registry:
            raise RuntimeError(f"An Objective-C class named {cls.__name__!r} already exists")
        FakeObjCClass.registry[cls.__name__] = cls
        made.append(cls.__name__)

    @classmethod
    def alloc(cls):
        return cls()

    def init(self):
        return self

    def initWithTarget_action_(self, target, action):
        return self

    def setEdges_(self, e):
        calls.append(("edges", e))

    def setDelaysTouchesEnded_(self, v):
        calls.append(("delaysTouchesEnded", v))

    def setEnabled_(self, v):
        calls.append(("enabled", v))


class Window:
    def addGestureRecognizer_(self, r):
        calls.append(("added", type(r).__name__))


def objc_instance(_ptr):
    # -78: `window` a method, as rubicon hands it over on the phone (a log: -70's fake had it
    # as the window itself, and the phone's ObjCBoundMethod had no addGestureRecognizer_)
    tries[0] += 1
    win = None if tries[0] < 3 else Window()
    return types.SimpleNamespace(window=lambda: win)


saved = {k: sys.modules.get(k) for k in ("rubicon", "rubicon.objc")}
rub, objc = types.ModuleType("rubicon"), types.ModuleType("rubicon.objc")
objc.NSObject, objc.ObjCClass, objc.ObjCInstance = FakeObjCClass("NSObject"), FakeObjCClass, objc_instance
objc.SEL, objc.objc_method = (lambda s: s), (lambda f: f)
rub.objc = objc
sys.modules["rubicon"], sys.modules["rubicon.objc"] = rub, objc
real_sys = edgeback.sys
edgeback.sys = types.SimpleNamespace(platform="ios")
try:
    edgeback._start()
    QTest.qWait(1300)
    edgeback._start()  # (attached: nothing more)
finally:
    edgeback.sys = real_sys
    for k, v in saved.items():
        if v is None:
            sys.modules.pop(k, None)
        else:
            sys.modules[k] = v
check("swipe back: attached once Kioku's window is there (two retries, no RuntimeError)",
      tries[0] == 3 and ("added", "KCBackSwipe") in calls and len(edgeback._kept) == 2, (tries[0], calls))
check("swipe back: its Objective-C classes made once", made == ["KCEdgeBackTarget", "KCBackSwipe"], made)
check("swipe back: landscape's edge pass leaves it on (no 'ScreenEdgePan' in its name)",
      not any(part in "KCBackSwipe" for part in landscape.SYSTEM_NAMES)
      and any(part in "UIScreenEdgePanGestureRecognizer" for part in landscape.SYSTEM_NAMES))
check("swipe back: touch ends not held back for it", ("delaysTouchesEnded", False) in calls, calls)
check("swipe back: attached switched on (its switch is on)", ("enabled", True) in calls, calls)
# -70: off means the recognizer itself is off: left on and ignored, it still took every touch that
# starts at the left edge from the card (UIKit cancels the touch underneath when an edge pan begins)
del calls[:]
custom.config.save({"edge_back": False})
apply.apply_change({"edge_back"})
off_calls = list(calls)
custom.config.save({"edge_back": True})
apply.apply_change({"edge_back"})
check("swipe back: its switch turns the recognizer itself off and on again (apply_change)",
      off_calls == [("enabled", False)] and calls[-1] == ("enabled", True), (off_calls, calls))
del calls[:]
apply.apply_change({"card_zoom"})
check("swipe back: other switches leave the recognizer alone", ("enabled", True) not in calls
      and ("enabled", False) not in calls, calls)

# --- dead code and leftovers ----------------------------------------------------------------
KIT_UI = [f for part in ("ui", "web/ui") for f in (Path(custom.__file__).parent / part).iterdir() if f.is_file()]
ui_src = "".join(f.read_text(encoding="utf-8") for f in KIT_UI)
gone = [n for n in ("_lift", "is_page", "WRAPPED", "updown-accent", "kcSpinRow") if n in ui_src]
check("ui: _lift, is_page, WRAPPED, updown-accent and kcSpinRow gone", len(KIT_UI) > 20 and not gone,
      (len(KIT_UI), gone))
check("edgeback: status() and its counter gone (nothing read them)", not hasattr(edgeback, "status")
      and not hasattr(edgeback, "_done"))
check("settingsearch, nopad: no switch named that has no row",
      "Number Pad Only When Tapped\n(`no_auto_pad`, on)" not in source("nopad.py")
      and "Nothing runs until something is typed" not in source("settingsearch.py")
      and "_ = iosui" not in source("settingsearch.py"))

# --- CPU: Preferences' open, with and without the lazy pages --------------------------------
from aqt.preferences import Preferences  # noqa: E402


def open_ms():
    t = time.perf_counter()
    p = Preferences(env.mw)
    ms = 1000 * (time.perf_counter() - t)
    env.settle()
    p.close()
    env.settle()
    return ms


open_ms()  # (fonts, images and imports: as the phone after the first time)
lazy = [open_ms() for _ in range(5)]
kept = tabpages._kioku_scroll_pages[:]
windows._scroll_pages, patched = kept[0], windows._scroll_pages
tabpages._kioku_scroll_pages.clear()
try:
    eager = [open_ms() for _ in range(5)]
finally:
    tabpages._kioku_scroll_pages[:] = kept
    windows._scroll_pages = patched
print(f"     Preferences opens: {statistics.median(lazy):.0f} ms with Anki's pages wrapped when opened, "
      f"{statistics.median(eager):.0f} ms with all eight wrapped as it shows (median of 5, offscreen)")
check("Preferences opens faster with Anki's pages wrapped when opened",
      statistics.median(lazy) < statistics.median(eager), (lazy, eager))
check("Preferences opens within 250 ms offscreen", statistics.median(lazy) < 250, lazy)

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
os._exit(1 if FAILS else 0)
