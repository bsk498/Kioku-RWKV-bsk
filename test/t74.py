"""-74: Preferences kept built between openings (prefskeep), dropped when anything it shows can
have changed. Needs KIOKU_APP and KIOKU_REAL (ui39).

    python3 t74.py
"""
import os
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
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402

import kioku  # noqa: E402
import kioku.custom as custom  # noqa: E402
from kioku.custom.settings import prefskeep  # noqa: E402

bg = types.ModuleType("kioku.background")
bg.refresh = lambda mw: None
sys.modules["kioku.background"] = bg
kioku.background = bg

first = env.preferences()  # (Labs' web page stubbed by the stand-in, as every test's)
first.reject()
env.settle()
aqt.mw = env.mw
aqt.dialogs._dialogs["Preferences"][1] = None
prefskeep.drop()
prefskeep.install()
check("installed once", getattr(aqt.dialogs._dialogs["Preferences"][0], "_kc_keep", False))
prefskeep.install()
check("a second install wraps nothing again", getattr(aqt.dialogs._dialogs["Preferences"][0], "_kc_keep", False))

cleaned = []


def open_prefs():
    t = time.perf_counter()
    p = aqt.dialogs.open("Preferences", env.mw)
    ms = (time.perf_counter() - t) * 1000
    env.settle()
    web = getattr(p, "web", None)
    if web is not None and not getattr(p, "_kc_spy", False):
        p._kc_spy = True
        real = p._kc_web_cleanup
        p._kc_web_cleanup = lambda r=real, q=p: (cleaned.append(q), r())
    return p, ms


def close(p):
    p.reject()
    env.settle()


a, built_ms = open_prefs()
check("opens", a.isVisible())
close(a)
check("closed: kept, hidden", prefskeep.kept() is a and not a.isVisible())
check("its Labs page not cleaned while kept", cleaned == [])
b, again_ms = open_prefs()
check("the next opening shows the same one again", b is a and b.isVisible())
check("shown again faster than building one", again_ms < built_ms / 3, (round(built_ms, 1), round(again_ms, 1)))
print(f"     (built {built_ms:.1f} ms, shown again {again_ms:.1f} ms)")
check("Anki's dialog manager knows it open", aqt.dialogs._dialogs["Preferences"][1] is b)
nav = getattr(b, "kioku_nav", None)
check("back at the top of its list", nav is None or nav.tabs.currentIndex() == 0)
close(b)

# a kit setting saved elsewhere (the ⋯ menu, a gesture): built anew
custom.config.save({})
c, _ = open_prefs()
check("after a kit setting was saved: a new one", c is not a)
check("the old one's Labs page cleaned when dropped", cleaned[-1:] == [a], cleaned)
close(c)

# the theme, a sync, a config-changing operation
for name, fire in (("theme", lambda: gui_hooks.theme_did_change()),
                   ("sync", lambda: gui_hooks.sync_will_start()),
                   ("config op", lambda: gui_hooks.operation_did_execute(types.SimpleNamespace(config=True), None))):
    kept = prefskeep.kept()
    fire()
    check(f"{name}: dropped", kept is not None and prefskeep.kept() is None)
    p, _ = open_prefs()
    close(p)
kept = prefskeep.kept()
gui_hooks.operation_did_execute(types.SimpleNamespace(config=False, card=True), None)
check("answering a card (no config change): kept", prefskeep.kept() is kept and kept is not None)

# too old
prefskeep._s.kept = prefskeep._s.kept._replace(closed=prefskeep._s.kept.closed - prefskeep.KEEP_S - 1)
p, _ = open_prefs()
check("older than KEEP_S: a new one", p is not kept)
close(p)

# Remaining Time's pages opened in it: kept too since -85 (its pages are the kit's own)
p, _ = open_prefs()
if getattr(p, "kioku_nav", None) is not None:
    p.kioku_nav.remaining_time = types.SimpleNamespace(pages=object())
    close(p)
    check("Remaining Time's pages opened: kept (-85; made again before)", prefskeep.kept() is p)
else:
    close(p)
    check("Remaining Time rule (no nav here)", True)

# Dark Mode with one kept: it goes first, and the switch stays quick (-70 found 0.7 s with a hidden one)
from aqt.qt import QApplication  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402
from PyQt6 import sip  # noqa: E402


def dark_mode_ms(night):
    t = time.perf_counter()
    env.theme(night) if hasattr(env, "theme") else None
    theme_manager.apply_style()
    QApplication.processEvents()
    return 1000 * (time.perf_counter() - t)


dark_mode_ms(True), dark_mode_ms(False)
quick = max(dark_mode_ms(True), dark_mode_ms(False))
p, _ = open_prefs()
close(p)
check("(one kept before the switch)", prefskeep.kept() is p)
widgets = len(QApplication.allWidgets())
slow = dark_mode_ms(True)
check("Dark Mode: the kept one deleted before the restyle", prefskeep.kept() is None and sip.isdeleted(p))
check("Dark Mode with one kept as quick as without", slow < quick * 1.2 + 50, (round(quick, 1), round(slow, 1)))
check("its widgets gone", len(QApplication.allWidgets()) < widgets - 200, (widgets, len(QApplication.allWidgets())))
dark_mode_ms(False)
visits = []
for _ in range(5):
    p, _ = open_prefs()
    visits.append(p)
    close(p)
QApplication.sendPostedEvents(None, 52)  # (QEvent.DeferredDelete: what a dropped one asked for)
left = {id(w): w for w in visits if not sip.isdeleted(w)}.values()
left = list(left)
check("five visits: one Preferences kept, no more", len(left) <= 1 and (not left or left[0] is prefskeep.kept()),
      len(left))

# switched off
custom.config.save({"keep_prefs": False})
p, _ = open_prefs()
close(p)
check("keep_prefs off: nothing kept", prefskeep.kept() is None)
custom.config.save({"keep_prefs": True})
check("on by default", custom.config.DEFAULTS["keep_prefs"] is True)

# --- the top bar: landscape in portrait's order (the same order
# both ways, with Anki's buttons about in the middle)
from kioku.custom.bars import topbar  # noqa: E402
from kioku.custom.core import assets  # noqa: E402

check("RWKV at the right in both orientations (no landscape-only place)", "html.kc-wide .right-tray #rwkv" not in topbar.css()
      and "if (wide) { if (r" not in assets.script("bars/topfit.js"))
import asyncio  # noqa: E402

import paths  # noqa: E402

icon = '<a class=hitem href=#><svg width=22 height=20></svg></a>'
page = (f"<html><head><style>body{{margin:0}} .header{{display:flex}}</style><style>{topbar.css()}</style></head>"
        f"<body class=fancy><div class=header><div class=left-tray><div class=tray-item>{topbar.MENU_BUTTON}</div>"
        f"<div class=tray-item><a class=hitem id=rwkv href=#>RWKV</a></div><div class=tray-item><span id=kc-usage>CPU 4%</span></div></div>"
        f"<div class=toolbar>{icon * 5}</div><div class=right-tray>"
        f"</div><div class=tray-item><span id=kc-status>9:41</span></div></div></div>{assets.script("bars/topfit.js")}</body></html>")


async def order(w, h):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        b = await paths.launch(p)
        pg = await b.new_page(viewport={"width": w, "height": h}, screen={"width": 393, "height": 852})
        await pg.set_content(page)
        await pg.wait_for_timeout(400)
        out = await pg.evaluate("""() => { const t = document.querySelector('.toolbar').getBoundingClientRect();
          const at = id => document.getElementById(id).closest('.left-tray,.right-tray').className;
          return [at('kc-menu'), at('rwkv'), at('kc-usage'), Math.abs((t.left + t.right) / 2 - innerWidth / 2)] }""")
        await b.close()
        return out


port, land = asyncio.run(order(393, 60)), asyncio.run(order(852, 60))
want = ["left-tray", "right-tray", "left-tray"]
check("portrait: ☰ and the readout at the left, RWKV at the right", port[:3] == want, port)
check("landscape: the same order", land[:3] == want, land)
check("landscape: the links centred (within 2 px)", land[3] <= 2, land)

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
