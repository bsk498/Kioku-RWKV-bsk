"""-99: the pictures over Settings' pages fold up to their handle, Remaining Time comes with the app (builtin.py,
kit.add_addon), the top bar's names use the room there is, no stray lines, the heatmap in a card.
Settings' page runs in Chromium (web94)."""
import json
import os
import re
import shutil
import sys
import tempfile
import types

import web94
from aqt.addons import AddonManager

import kioku.custom as kc
from kioku.custom.bars import barpages, barstyle, pagecolour
from kioku.custom.core import assets
from kioku.custom.rwkv import rwkvprefs
from kioku.custom.settings import prefskeep
from kioku.custom.system import builtin, heatmap
from kioku.custom.ui import cards, controls

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
from tools.ipa import kit as ipa_kit  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
b = web94.Bench()
mw = b.env.mw

# --- the pictures over Settings' pages ---------------------------------------------------------------------------
PIN = """(p) => { const w = p.querySelector('.win'), g = p.querySelector('.grab'), r = p.getBoundingClientRect(), q = g.getBoundingClientRect();
  return {tall: w.offsetHeight, pin: Math.round(r.height), shut: p.classList.contains('shut'), says: g.getAttribute('aria-label'),
          open: g.getAttribute('aria-expanded'), imgs: p.querySelectorAll('img').length, x: r.left + r.width / 2, y: q.top + q.height / 2}; }"""


def pin():
    b.view.wait_for_timeout(420)
    b.pump()
    return b.top().locator(".pin").evaluate(PIN)


def room():
    return b.top().locator(".room").evaluate("(r) => Math.round(r.getBoundingClientRect().height)")


def touch(kind, x, y):
    cdp = touch.cdp = getattr(touch, "cdp", None) or b.host.web.context.new_cdp_session(b.view)
    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})


def drag(x, y, by, steps=8, hold=0):
    touch("touchStart", x, y)
    for i in range(1, steps + 1):
        touch("touchMove", x, y + by * i / steps)
        b.view.wait_for_timeout(16)
        b.pump(1)
    b.view.wait_for_timeout(hold)
    touch("touchEnd", x, y + by)
    b.pump()


b.open()
b.tap("Appearance")
p0, r0 = pin(), room()
check("a picture over the page, and its handle under it", p0["tall"] > 100 and not p0["shut"] and p0["says"] == "Hide preview"
      and p0["open"] == "true" and "Live Preview" not in b.rows(), p0)
b.top().locator(".sc").evaluate("(s) => { s.scrollTop = 200; }")
b.view.touchscreen.tap(p0["x"], p0["y"])
p1, r1 = pin(), room()
check("a tap folds it up, wherever the page is scrolled to", p1["shut"] and p1["tall"] == 0 and p1["pin"] <= 50 and r1 - r0 == p0["pin"] - p1["pin"]
      and p1["says"] == "Show preview" and b.top().locator(".sc").evaluate("(s) => s.scrollTop") == 200, p1, r0, r1)
check("... which is kept", kc.config.settings()["previews_folded"] is True)
drawn = []
real = type(b.host.nav.tabs.currentWidget().kc_page.pinned.rows[0]).tell
type(b.host.nav.tabs.currentWidget().kc_page.pinned.rows[0]).tell = lambda self, read: drawn.append(self) or real(self, read)
b.row("Style").locator("select").select_option(index=1)
b.pump()
check("... and no picture is drawn meanwhile", not any("LookPreview" in type(r.w).__name__ for r in drawn), drawn)
b.back()
b.tap("Answer Bar")
p2 = pin()
check("another page's comes folded", p2["shut"] and p2["tall"] == 0 and p2["imgs"] == 0, p2)
b.view.touchscreen.tap(p2["x"], p2["y"])
p3 = pin()
check("a tap on what is left brings it down, drawn as it is now", not p3["shut"] and p3["tall"] > 40 and p3["imgs"] == 1
      and kc.config.settings()["previews_folded"] is False, p3)
b.back()
b.tap("Appearance")
p4 = pin()
check("... the other page's too", not p4["shut"] and abs(p4["tall"] - p0["tall"]) < 2, p4)
b.view.touchscreen.tap(p4["x"], p4["y"] - 90)
check("a tap on the picture itself does nothing", not pin()["shut"])
drag(p4["x"], p4["y"] - 60, -150)
check("a finger draws it up", pin()["shut"] and kc.config.settings()["previews_folded"])
p5 = pin()
drag(p5["x"], p5["y"], 40, hold=200)
check("... a little down and held: it goes back up", pin()["shut"] and kc.config.settings()["previews_folded"])
drag(p5["x"], p5["y"], 170)
p6 = pin()
check("... and down again", not p6["shut"] and abs(p6["tall"] - p0["tall"]) < 2 and not kc.config.settings()["previews_folded"], p6)
drag(p6["x"], p6["y"], -30, hold=200)
check("... a little up and held: it stays", not pin()["shut"])
b.back()
# a page opened folded whose picture a finger asks for
kc.config.save({"previews_folded": True})
b.tap("Answer Bar")
p7 = pin()
drag(p7["x"], p7["y"], 160)
p8 = pin()
check("drawn down on a page that had no picture yet", p7["imgs"] == 0 and not p8["shut"] and p8["imgs"] == 1 and p8["tall"] > 40, p7, p8)
b.back()
check("no error in the page", not b.host.web.errors, b.host.web.errors)

# by its widgets (Fast Settings off)
from aqt.qt import QEvent, QPointF, Qt, QMouseEvent, QWidget  # noqa: E402

kc.config.save({"previews_folded": False})
page, picture = cards.Page(), QWidget()
picture.setFixedHeight(100)
page.pin_picture(picture)
page.outer.resize(400, 600)
page.outer.show()
web94.app.processEvents()
fold = page.outer.findChild(controls.Fold)


def press():
    at = QPointF(fold.width() / 2, 10)
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        web94.app.sendEvent(fold, QMouseEvent(kind, at, fold.mapToGlobal(at), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                                              Qt.KeyboardModifier.NoModifier))
    web94.app.processEvents()


seen = [picture.isVisible()]
press()
seen += [picture.isVisible(), kc.config.settings()["previews_folded"]]
press()
check("the widgets' pages fold too", seen == [True, False, True] and picture.isVisible() and not kc.config.settings()["previews_folded"], seen)
page.outer.deleteLater()

# --- Remaining Time comes with the app -------------------------------------------------------------------------------
root = tempfile.mkdtemp()
src = os.path.join(root, "src")
shutil.copytree(os.path.join(KIT, "addons", "rt_rwkv"), src, ignore=shutil.ignore_patterns("__pycache__"))
os.makedirs(os.path.join(src, "user_files"))
for name in ("meta.json", "user_files/sessions.json"):
    open(os.path.join(src, name), "w").write("{}")
kit = os.path.join(root, "kit")
os.makedirs(kit)
said = ipa_kit.add_addon(kit, src)
here = os.path.join(kit, "addons", "rt_rwkv")
info = json.load(open(os.path.join(here, "manifest.json")))
check("the build puts it beside the kit, without a computer's own files", said == f"Remaining Time {info['mod']}"
      and os.path.exists(os.path.join(here, "web", "bar.js")) and not os.path.exists(os.path.join(here, "meta.json"))
      and not os.path.exists(os.path.join(here, "user_files")), said)
ipa_kit.add_addon(kit, "")
check("... the same again from an app that has it", json.load(open(os.path.join(here, "manifest.json"))) == info)
check("... and says when there is none", "no Remaining Time" in ipa_kit.add_addon(tempfile.mkdtemp(dir=root), ""))
os.makedirs(os.path.join(here, "__pycache__"))
open(os.path.join(here, "__pycache__", "bar.cpython-313.pyc"), "w").write("compiled")

folder = os.path.join(root, "addons21")
os.makedirs(folder)


class Manager(AddonManager):
    def __init__(self):
        self.mw = types.SimpleNamespace(pm=types.SimpleNamespace(addonFolder=lambda: folder))


m, there = Manager(), os.path.join(folder, "rt_rwkv")


def number():
    try:
        return json.load(open(os.path.join(there, "manifest.json")))["mod"]
    except OSError:
        return None


def names(top):
    return sorted(os.path.relpath(os.path.join(d, n), top) for d, _s, ns in os.walk(top) for n in ns)


was = builtin.HERE
builtin.HERE = os.path.join(root, "nothing")
builtin.ensure(m)
check("an app without it: nothing happens", not os.path.exists(there) and not builtin.here())
builtin.HERE = here
kc.config.save({"enabled": False})
builtin.ensure(m)
check("nor with the phone layout off", not os.path.exists(there))
kc.config.save({"enabled": True})
builtin.ensure(m)
meta = m.addonMeta("rt_rwkv")
check("the first start puts it among the add-ons, on", number() == info["mod"] and names(there) == sorted([*names(here), "meta.json"])
      and meta["name"] == "Remaining Time (RWKV)" and meta["mod"] == info["mod"] and m.isEnabled("rt_rwkv") and m.allAddons() == ["rt_rwkv"], meta, names(there))
stamp = os.stat(os.path.join(there, "bar.py")).st_mtime_ns
builtin.ensure(m)
check("the next one leaves it", os.stat(os.path.join(there, "bar.py")).st_mtime_ns == stamp)

# what it has recorded, its settings and its switch stay through a newer one; what that no longer has goes
os.makedirs(os.path.join(there, "user_files"))
open(os.path.join(there, "user_files", "sessions.json"), "w").write("[1]")
open(os.path.join(there, "old.py"), "w").write("")
m.writeAddonMeta("rt_rwkv", {**meta, "config": {"bar_font_size": 14}, "disabled": True})


def older(**to):
    path = os.path.join(there, "manifest.json")
    json.dump({**json.load(open(path)), **to}, open(path, "w"))
    open(os.path.join(there, "bar.py"), "w").write("old")


older(mod=5)
builtin.ensure(m)
meta = m.addonMeta("rt_rwkv")
check("an older one is updated, its settings, records and switch kept", number() == info["mod"] and open(os.path.join(there, "bar.py")).read() != "old"
      and not os.path.exists(os.path.join(there, "old.py")) and open(os.path.join(there, "user_files", "sessions.json")).read() == "[1]"
      and meta["config"] == {"bar_font_size": 14} and meta["disabled"] and meta["mod"] == info["mod"], meta)
older(build="other")
builtin.ensure(m)
check("... also one with the same number and other files", open(os.path.join(there, "bar.py")).read() != "old")
older(mod=info["mod"] + 1)
builtin.ensure(m)
check("a newer one, installed by hand, stays", open(os.path.join(there, "bar.py")).read() == "old" and number() == info["mod"] + 1)

# no storage left, or Kioku closed in the middle
older(mod=5)
copy, done = shutil.copyfile, []


def full(a, z):
    if len(done) == 4:
        raise OSError(28, "No space left on device")
    done.append(z)
    return copy(a, z)


builtin.shutil = types.SimpleNamespace(copyfile=full)
builtin.ensure(m)
builtin.shutil = shutil
check("with no storage left the old one stays whole", open(os.path.join(there, "bar.py")).read() == "old" and number() == 5
      and not any(n.endswith(builtin.NEW) for n in names(there)), names(there))
swap, done = os.replace, []


def stopped(a, z):
    if len(done) == 3:
        raise KeyboardInterrupt
    done.append(z)
    swap(a, z)


builtin.os.replace = stopped
try:
    builtin.ensure(m)
except KeyboardInterrupt:
    pass
builtin.os.replace = swap
half = number()
builtin.ensure(m)
check("closed in the middle: the next start does it again", half == 5 and number() == info["mod"] and open(os.path.join(there, "bar.py")).read() != "old"
      and not any(n.endswith(builtin.NEW) for n in names(there)), half, names(there))

shutil.rmtree(there)
builtin.ensure(m)
check("deleted in Add-ons, it stays away", not os.path.exists(there))
json.dump({**info, "mod": info["mod"] + 9}, open(os.path.join(here, "manifest.json"), "w"))
builtin.ensure(m)
check("... with later builds too", not os.path.exists(there) and kc.config.settings()["rt_built_in"] == info["mod"] + 9)

# back by Settings
real, mw.addonManager = getattr(mw, "addonManager", None), m
from aqt import utils  # noqa: E402

told, tooltip = [], utils.tooltip
utils.tooltip = lambda text, *_a, **_k: told.append(text)
running, rwkvprefs.remaining_time = rwkvprefs.remaining_time, lambda: None
b.prefs.close()
prefskeep.changed()
b.open()
check("Settings › Remaining Time, while it isn't running", b.row("Remaining Time").locator(".v").inner_text() == "Off", b.rows())
b.tap("Remaining Time")
check("... has a row to turn it on", b.rows() == ["Turn On"] and "comes with Kioku" in b.top().inner_text(), b.rows())
b.tap("Turn On")
rwkvprefs.remaining_time = running
check("... puts it back, on, from the next start", number() == info["mod"] + 9 and m.isEnabled("rt_rwkv") and len(told) == 1, told)
m.toggleEnabled("rt_rwkv", False)
builtin.turn_on()
check("... or switches it on", m.isEnabled("rt_rwkv"))
utils.tooltip, mw.addonManager = tooltip, real

order = []
load = AddonManager.loadAddons
AddonManager.loadAddons = lambda self: order.append("loaded")
ensure, builtin.ensure = builtin.ensure, lambda _m: order.append("put")
builtin._patch()
builtin._patch()
m.loadAddons()
AddonManager.loadAddons, builtin.ensure = load, ensure
check("before the add-ons load, once", order == ["put", "loaded"], order)
builtin.HERE = was
shutil.rmtree(root)

# --- the lines, the top bar's view, the heatmap ------------------------------------------------------------------------
css = assets.load("decks/today.css") + assets.load("decks/landscape.css")
check("the dividers are borders (an inset shadow drew a hair along the top)", "inset 1px 0" not in css and css.count("border-left: 1px solid var(--kc-sep)") == 2)
painted, paint = [], barpages.paint_view
barpages.paint_view = lambda bar: painted.append(bar)
top, low = (types.SimpleNamespace(eval=lambda _js: None) for _ in range(2))
keep = {n: getattr(mw, n, None) for n in ("toolbarWeb", "bottomWeb", "state")}
mw.toolbarWeb, mw.bottomWeb, mw.state = top, low, "review"
seen, wanted = pagecolour.page.colour, barstyle.capsule
barstyle.capsule = lambda: True
for page in ("#202020", ""):
    pagecolour.set_page(page)
    painted.append(page)
pagecolour.page.colour = seen
barstyle.capsule, barpages.paint_view = wanted, paint
for n, w in keep.items():
    setattr(mw, n, w)
check("what is behind the bars' pages takes the page's color with them", painted == [top, low, "#202020", ""], painted)
heat = heatmap.look()
check("the heatmap in a rounded card of its own", re.search(r"\.rh-container \{[^}]*border-radius: 26px; background: var\(--canvas-elevated\)", heat) is not None)
check("... days ahead for a dark card, ten steps", heat.count("html.night-mode .rh-container .cal-heatmap-container .q") == 10 and "__" not in heat)

web94.stop()
if failed:
    print(web94.ui39.LOG.getvalue()[-3000:])
print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.exit(1 if failed else 0)
