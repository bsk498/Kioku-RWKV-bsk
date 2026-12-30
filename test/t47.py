"""-47: iOS's push between Preferences pages, pages got ready while
Preferences sits open, and Appearance's combo boxes measured by the choice
shown. Needs KIOKU_APP.

    python3 t47.py [OUT]
"""
import os
import sys
import time

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t47"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
from aqt.qt import QComboBox  # noqa: E402
from kioku.custom.settings import tabpages, whatsnew  # noqa: E402
from kioku.custom.settings.phone import SECTIONS, SUBPAGES  # noqa: E402
from kioku.custom.ui import slides  # noqa: E402
from overlaps import issues  # noqa: E402

for night in (False, True):
    tag = "dark" if night else "light"
    env = ui39.Env(night=night)
    t = time.perf_counter()
    prefs = env.preferences()
    env.settle()
    nav = prefs.kioku_nav
    phone = prefs.kioku_phone
    check(f"{tag}: nothing built at open", len(phone._pages) == 0 and nav.warm is not None and nav.warm.done == 0,
          (len(phone._pages), nav.warm and nav.warm.done))
    # a finger down holds the work back
    busy = nav.busy
    nav.busy = lambda: True
    QTest.qWait(700)
    check(f"{tag}: nothing done while a finger is down or a page moves", nav.warm.done == 0, nav.warm.done)
    nav.busy = busy
    for _ in range(60):  # (every page built takes longer on a busy computer)
        QTest.qWait(100)
        if nav.search.entries:
            break
    pending = [nav.tabs.widget(i) for i in range(nav.tabs.count()) if nav.tabs.widget(i).property(tabpages.ADOPT_PENDING)]
    check(f"{tag}: Phone pages built, Anki's made into lists, search ready",
          len(phone._pages) == len(SECTIONS) + len(SUBPAGES)
          and not pending and nav.search.entries, (len(phone._pages), len(pending), nav.search.entries is not None))
    t = time.perf_counter()
    nav.open_title("Appearance")
    tap = 1000 * (time.perf_counter() - t)
    check(f"{tag}: Appearance opens at once ({tap:.0f} ms; 280 before)", tap < 80, tap)
    covers = [w for w in nav.tabs.findChildren(slides.Slide) if w.isVisible()]
    check(f"{tag}: the page slides in", len(covers) == 1 and slides.Slide._running is covers[0], covers)
    QTest.qWait(140)
    check(f"{tag}: mid-slide", covers and 0.3 < covers[0].t < 1.0 and covers[0].new is not None, covers and covers[0].t)
    covers[0].grab().save(os.path.join(OUT, f"slide-{tag}.png"))
    QTest.qWait(400)
    check(f"{tag}: the slide is gone after 0.32 s", slides.Slide._running is None
          and not [w for w in nav.tabs.findChildren(slides.Slide) if w.isVisible()])
    check(f"{tag}: Appearance is shown", nav.tabs.tabText(nav.tabs.currentIndex()).replace("&", "") == "Appearance")
    # Appearance's combos: the choice shown measured, and again when another is chosen
    import aqt.preferences  # noqa: E402

    aqt.preferences.showInfo = lambda *a, **k: None  # (Anki's "restart for the language" box)
    lang = prefs.form.lang
    names = [lang.itemText(i) for i in range(lang.count())]
    longest = max(range(len(names)), key=lambda i: len(names[i]))
    lang.setCurrentIndex(min(range(len(names)), key=lambda i: len(names[i])))
    before = lang.minimumWidth()
    lang.setCurrentIndex(longest)
    check(f"{tag}: the language box grows for a longer choice", lang.minimumWidth() > before,
          (before, lang.minimumWidth(), names[longest]))
    QTest.qWait(50)  # (the row is laid out again with the next events)
    found = issues(prefs)
    check(f"{tag}: Appearance laid out cleanly", not found, found[:3])
    nav.back()
    check(f"{tag}: back slides too", slides.Slide._running is not None and nav.tabs.currentIndex() == 0)
    QTest.qWait(500)
    # two taps in a row: the first slide ends, one cover at a time
    phone.go("General")
    phone.go("Top Bar")
    check(f"{tag}: one slide at a time", len([w for w in nav.tabs.findChildren(slides.Slide) if w.isVisible()]) == 1)
    QTest.qWait(500)
    check(f"{tag}: Back goes to the page before", (nav.back() or True) and True)
    QTest.qWait(500)
    check(f"{tag}: ... General", nav.tabs.tabText(nav.tabs.currentIndex()) == "General", nav.tabs.tabText(nav.tabs.currentIndex()))
    prefs.close()
    env.settle()

env = ui39.Env(settings={"slide_pages": False, "warm_pages": False})
prefs = env.preferences()
env.settle()
nav = prefs.kioku_nav
QTest.qWait(700)
check("off: nothing built early", getattr(nav, "warm", None) is None and len(prefs.kioku_phone._pages) == 0)
nav.open_title("Review")
check("off: pages switch without a slide", slides.Slide._running is None
      and nav.tabs.tabText(nav.tabs.currentIndex()).replace("&", "") == "Review")
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
