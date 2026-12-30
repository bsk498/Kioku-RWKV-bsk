"""-70 audit of the Remaining Time add-on's settings pages and dashboard (addons/rt_rwkv: settings,
dashboard), after the area pass (theme followed while open, first groups as Preferences' own, the
dashboard on a phone):

- their window closed: the panel goes with it, what was waiting saved, and no change of theme restyles it;
  opened again, its pages follow light to dark and back, a page built after the change and a page not on
  screen when it came included
- groups as far apart as in Preferences' own pages (the kit's cards): 20 px from a group or the large
  title to an untitled group (22 before), a heading's text still 22
- Distance from Edge (column_edge_offset) gone from the Timer page
- the dashboard: the Session tab and New session with the collection closed show the failure in the tab
  (raised into Qt before); a retrain finishing after the window closed builds nothing; the Days tab's
  goal read on the main thread, its build in the background touching no Qt; a tap near a line chart's
  dot shows its value (Chromium)
- a computer without the kit (own process): the dashboard's Settings tab on its first visit: Undo
  Changes greyed, a place and size given to the bar on the card meanwhile kept by the first change;
  light to dark and back, a page built while dark; the window closed: nothing left to restyle

Needs KIOKU_APP (ui39) and KIOKU_REAL (the own process); the add-on from ../addons (RT_ADDONS: another
copy), copied to a temporary folder so nothing is written there.

    python3 t70_audit_rt_settings.py
"""
import asyncio
import gc
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402

MODE = sys.argv[1] if len(sys.argv) > 1 else ""
SRC = os.environ.get("RT_ADDONS") or os.path.join(HERE, "..", "addons")


def copy_addon() -> str:
    tmp = tempfile.mkdtemp(prefix="t70audrt-")
    shutil.copytree(os.path.join(SRC, "rt_rwkv"), os.path.join(tmp, "rt_rwkv"),
                    ignore=shutil.ignore_patterns("__pycache__", "user_files"))
    return tmp


class AM:
    """The add-on manager, as far as the add-on's settings go."""

    def __init__(self):
        self.store = {}

    def getConfig(self, name):
        return self.store.get(name.split(".")[0])

    def writeConfig(self, name, conf):
        self.store[name.split(".")[0]] = conf

    def addonFromModule(self, name):
        return name.split(".")[0]

    def addonMeta(self, d):
        return {"config": self.store.get(d)}

    def setWebExports(self, *a):
        pass

    def setConfigAction(self, *a):
        pass


# ===================================================================== a computer without the kit (own process)
def desktop() -> None:
    os.environ.pop("RT_RWKV_TOUCH", None)
    paths.fakes(real_aqt=True)
    tmp = copy_addon()
    sys.path.insert(0, tmp)
    from aqt.qt import QApplication, QDialog, QEvent, QPoint, Qt, QVBoxLayout

    app = QApplication.instance() or QApplication([])
    import aqt
    from aqt import gui_hooks
    from aqt.theme import theme_manager

    aqt.mw = None
    import rt_rwkv  # noqa: F401
    from rt_rwkv import config, dashboard, device
    from rt_rwkv.settings import SettingsPanel, theme

    aqt.mw = types.SimpleNamespace(addonManager=AM(), col=None)
    out = {"touch": device.TOUCH}
    theme_manager.night_mode = False

    def flush():
        for _ in range(3):
            app.processEvents()
            QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
        gc.collect()

    # the dashboard's window open on another tab, its Settings tab tapped for the first time (rt:tab:settings;
    # the page itself stands in)
    dash = dashboard.Dashboard(aqt.mw, None, None, lambda changed=None: None)
    d = QDialog(None)
    d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    QVBoxLayout(d)
    d.resize(1000, 740)
    d.finished.connect(dash._on_close)
    d.show()
    app.processEvents()
    dash.dialog = d
    dash.web = types.SimpleNamespace(eval=lambda js: None, zoomFactor=lambda: 1.0, setFixedHeight=lambda h: None,
                                     setMinimumHeight=lambda h: None, setMaximumHeight=lambda h: None)
    dash._on_bridge("rt:tab:settings")
    app.processEvents()
    panel = dash.panel
    out["undo_lit"] = [panel.sidebar.undo_link.isEnabled(), panel.list.undo_row.isEnabled()]
    # the bar dragged and pinched on the card meanwhile (rt_rwkv:place, rt_rwkv:size), then a change here
    c = config.get()
    c.update(bar_region="left-column", column_vertical=30, bar_font_size=20)
    config.save(c)
    panel.page(0).rows["clock_24h"].switch.click()
    panel._commit()
    after = config.get()
    out["after_change"] = {k: after[k] for k in ("bar_region", "column_vertical", "bar_font_size", "clock_24h")}
    out["clock_before"] = c["clock_24h"]

    # light to dark and back: the colours in place, the style sheet, what is drawn; a page built while dark
    def pixel(w):
        img = d.grab().toImage()
        p = w.mapTo(d, QPoint(w.width() // 2, 2))
        return img.pixelColor(p.x(), p.y()).name()

    card = panel.pal.card
    out["light"] = card.name()
    sheet = panel.styleSheet()
    out["home_built_before"] = panel.pages[3] is not None
    theme_manager.night_mode = True
    gui_hooks.theme_did_change()
    app.processEvents()
    out["dark"] = card.name()
    out["same_colour_object"] = panel.pal.card is card
    out["sheet_changed"] = panel.styleSheet() != sheet
    panel.open_page(3)  # Home: built now, while dark
    app.processEvents()
    row = panel.pages[3].first.group.shown()[0]
    out["built_dark_pixel"] = pixel(row)
    theme_manager.night_mode = False
    gui_hooks.theme_did_change()
    app.processEvents()
    out["light_again"] = [card.name(), pixel(row)]

    # the window closed (WA_DeleteOnClose, as Dashboard.show makes it): nothing left to restyle
    calls = []
    real = SettingsPanel.restyle
    SettingsPanel.restyle = lambda self: calls.append(1) or real(self)
    del panel, row
    d.close()
    flush()
    try:
        theme_manager.night_mode = True
        gui_hooks.theme_did_change()
        out["theme_after_close"] = True
    except Exception as e:
        out["theme_after_close"] = repr(e)
    flush()
    out["panels_left"] = len(theme._panels)
    out["restyled_after_close"] = len(calls)
    out["hooked"] = sum(1 for h in getattr(gui_hooks.theme_did_change, "_hooks", []) if h is theme._theme_changed)
    print("RESULT " + json.dumps(out))


if MODE == "desktop":
    desktop()
    sys.exit(0)


# ===================================================================== the test
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def run_mode(mode, extra_env=None, timeout=300):
    env = dict(os.environ, **(extra_env or {}))
    try:
        p = subprocess.run([sys.executable, os.path.abspath(__file__), mode], capture_output=True, text=True,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return None, "timed out"
    for line in p.stdout.splitlines():
        if line.startswith("RESULT "):
            return json.loads(line[7:]), ""
    return None, (p.stdout[-1500:] + p.stderr[-1500:])


# ---------------------------------------------------------------- a computer without the kit
got, err = run_mode("desktop")
check("without the kit: the run finished (a computer's look)", got is not None and not got["touch"], err or got)
if got:
    check("dashboard's Settings tab, first visit: Undo Changes greyed, nothing to undo (lit before: the panel "
          "was loaded only from the second visit)", got["undo_lit"] == [False, False], got["undo_lit"])
    a = got["after_change"]
    check("first visit: a change here keeps the place and size given to the bar on the card meanwhile (put "
          "back to the panel's before)", (a["bar_region"], a["column_vertical"], a["bar_font_size"]) ==
          ("left-column", 30, 20) and a["clock_24h"] == (not got["clock_before"]), a)
    check("without the kit: light to dark, the colours in place and the sheet",
          got["light"] != got["dark"] and got["same_colour_object"] and got["sheet_changed"], got)
    check("without the kit: a page built while dark is drawn dark",
          not got["home_built_before"] and got["built_dark_pixel"] == got["dark"], got)
    check("without the kit: and back to light, drawn light", got["light_again"] == [got["light"]] * 2, got)
    check("without the kit: the window closed, a change of theme fails nowhere and leaves nothing to restyle",
          got["theme_after_close"] is True and got["panels_left"] == 0, got)
    check("one theme hook for every panel made", got["hooked"] == 1, got["hooked"])

# ---------------------------------------------------------------- the phone's Preferences (ui39)
os.environ["RT_RWKV_TOUCH"] = "1"
import ui39  # noqa: E402

env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QApplication, QEvent, QLabel, QPoint, QWidget  # noqa: E402

am = AM()
env.mw.addonManager = am
ADDONS = copy_addon()
sys.path.insert(0, ADDONS)
mw = aqt.mw
aqt.mw = None
import rt_rwkv  # noqa: E402

aqt.mw = mw
from rt_rwkv import config as rtconfig, dashboard as D, tracker as tracking  # noqa: E402
from rt_rwkv.settings import SettingsPanel, theme as rttheme  # noqa: E402
from rt_rwkv.settings.pages import PAGES, HomePage  # noqa: E402
from rt_rwkv.settings.rows import Section  # noqa: E402
from rt_rwkv.dashboard import charts, page as dash_page, parts, revstats  # noqa: E402

rt_rwkv.addon = types.SimpleNamespace(on_settings_saved=lambda changed=None: None)
env.mw.rwkv_dashboard = types.SimpleNamespace(open=lambda: None)
from kioku.custom.settings import prefswindow  # noqa: E402
from kioku.custom.ui import cards  # noqa: E402


def pump(seconds=0.2):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


def flush():
    """What Qt's event loop does when control comes back to it: the deleteLater()s."""
    for _ in range(3):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    gc.collect()
    pump(0.05)


def theme(night):
    env.theme(night)
    gui_hooks.theme_did_change()
    pump()


def panels_left():
    """The add-on's panels still there, in a window or loose."""
    return sum(1 for w in QApplication.allWidgets() if w.objectName() == "rtSettings")


restyles = []
real_restyle = SettingsPanel.restyle
SettingsPanel.restyle = lambda self: restyles.append(1) or real_restyle(self)


def pixel_at(top, w, x, y):
    img = top.grab().toImage()
    p = w.mapTo(top, QPoint(x, y))
    return img.pixelColor(p.x(), p.y()).name()


# -- Distance from Edge: no row, not among the panel's values
check("Distance from Edge: not among the settings", "column_edge_offset" not in rtconfig.DEFAULTS)

# -- groups as far apart as in Preferences' own pages (the kit's cards)
kp = cards.Page("Kit", large=True)
ka = kp.section()
ka.action("One", lambda: None)
kb = kp.section()
kb.action("Two", lambda: None)
kc = kp.section("Heading")
kc.action("Three", lambda: None)
kp.finish()
kp.scroll.setStyleSheet(prefswindow.prefs_sheet(False))
kp.scroll.resize(393, 700)
kp.scroll.show()
pump(0.05)


def y(w, root):
    return w.mapTo(root, QPoint(0, 0)).y()


kbody = kp.scroll.widget()
kit = {"title to group": y(ka.frame, kbody) - (y(kp.large, kbody) + kp.large.height()),
       "group to untitled group": y(kb.frame, kbody) - (y(ka.frame, kbody) + ka.frame.height()),
       "group to heading's text": y(kc.header, kbody) + kc.header.contentsMargins().top()
       - (y(kb.frame, kbody) + kb.frame.height())}
kp.scroll.hide()
sp = SettingsPanel(lambda changed=None: None)
sp.resize(393, 760)
sp.show()
pump(0.05)
root = sp.list
rbody = root.widget()
s1, s2 = root.findChildren(Section)[:2]
timer = sp.page(0)
timer.set_wide(False)
timer.resize(393, 760)
timer.show()
pump(0.05)
tbody = timer.widget()
lay = timer.place
ours = {"title to group": y(s1.group, rbody) - (y(root.title, rbody) + root.title.height()),
        "group to untitled group": y(s2.group, rbody) - (y(s1.group, rbody) + s1.group.height()),
        "group to heading's text": y(lay.header, tbody) + lay.header.contentsMargins().top()
        - (y(timer.first.group, tbody) + timer.first.group.height())}
check("groups as far apart as in Preferences' own pages (20 px to an untitled group, 22 before; a heading's "
      "text 22)", ours == kit and kit["group to untitled group"] == 20, {"kit": kit, "add-on": ours})
rttheme._panels.discard(sp)  # (a panel of this check's own, gone with it)
sp.deleteLater()
kp.scroll.deleteLater()
del sp, timer, root, s1, s2, lay
flush()
check("(no panel alive before the window opens)", len(rttheme._panels) == 0 and panels_left() == 0,
      (len(rttheme._panels), panels_left()))

# -- the window, its pages all opened, a change made and the window closed at once
import rtaddon  # noqa: E402

window, panel = rtaddon.settings_window()
pump()
for i in range(len(panel.pages)):
    panel.open_page(i)
    pump(0.05)
    if i == 0:
        names = [w.text() for w in panel.page(0).findChildren(QLabel)]
        check("Distance from Edge: no row on the Timer page (a side's box N% in from the even 8 px border)",
              "Distance from Edge" not in names and "Height in Portrait" in names, names)
        check("Distance from Edge: not among the values saved", "column_edge_offset" not in panel.values())
    panel.header.back.emit()
    pump(0.05)
before = rtconfig.get()["clock_24h"]
panel.page(0).rows["clock_24h"].switch.click()  # saved 0.25 s later
window.close()
check("the window closed at once after a change: the change saved", rtconfig.get()["clock_24h"] == (not before),
      rtconfig.get()["clock_24h"])
del window, panel, names
flush()
check("the window closed: its panel goes with it and no longer follows the theme",
      len(rttheme._panels) == 0 and panels_left() == 0, (len(rttheme._panels), panels_left()))
restyles.clear()
try:
    theme(True)
    theme(False)
    ok = True
except Exception as e:
    ok = repr(e)
check("a change of theme after it closed: nothing of it restyled, nothing fails", ok is True and not restyles,
      (ok, len(restyles)))

# -- closed while on one of its pages
window, panel = rtaddon.settings_window()
panel.open_page(2)
pump()
try:
    window.close()
    del window, panel
    flush()
    ok = True
except Exception as e:
    ok = repr(e)
check("closed on one of its pages: closes, nothing left of it", ok is True and panels_left() == 0
      and len(rttheme._panels) == 0, (ok, panels_left(), len(rttheme._panels)))

# -- opened again: a page not on screen, a page built after the change, back to light
window, panel = rtaddon.settings_window()
panel.open_page(0)
panel.header.back.emit()  # the Timer page built, not on screen
panel._idle.stop()  # (no other is built in a quiet moment)
theme(True)
dark = panel.pal.card.name()
panel.open_page(0)
pump(0.5)  # (slid in)
row0 = panel.page(0).first.group.shown()[0]
seen0 = pixel_at(window, row0, row0.width() // 2, 2)
panel.header.back.emit()
home = PAGES.index(HomePage)
home_built = panel.pages[home] is not None
panel.open_page(home)  # built now, while dark
pump(0.5)
row3 = panel.page(home).first.group.shown()[0]
seen3 = pixel_at(window, row3, row3.width() // 2, 2)
check("opened again, to dark: a page built before the change and one built after it, both drawn dark",
      not home_built and dark == "#1c1c1e" and seen0 == dark and seen3 == dark, (home_built, dark, seen0, seen3))
theme(False)
back = (panel.pal.card.name(), pixel_at(window, row3, row3.width() // 2, 2))
check("and back to light while on the page", back == ("#ffffff", "#ffffff"), back)
window.close()
del row0, row3, window, panel
flush()
check("closed again: nothing left alive or following the theme", panels_left() == 0 and len(rttheme._panels) == 0,
      (panels_left(), len(rttheme._panels)))

# ---------------------------------------------------------------- the dashboard
tracker = tracking.Tracker(idle_minutes_fn=lambda: 0, current_p_fn=lambda c: None)
sent = []


def fake_web():
    return types.SimpleNamespace(eval=lambda js: sent.append(js), setMinimumHeight=lambda h: None,
                                 setMaximumHeight=lambda h: None, zoomFactor=lambda: 1.0, setFixedHeight=lambda h: None,
                                 stdHtml=lambda *a, **k: None)


# -- the collection closed (a profile switched with the dashboard open): the session is still shown, without today's
# figures. A tab that can't be built says so in its place. Neither raises into Qt (Anki's error box)
def read_at_once(work, done, uses_collection=True):
    from concurrent.futures import Future

    fut = Future()
    try:
        fut.set_result(work())
    except Exception as e:  # noqa: BLE001
        fut.set_exception(e)
    done(fut)


closed = types.SimpleNamespace(col=None, taskman=types.SimpleNamespace(run_in_background=read_at_once))
dash = D.Dashboard(closed, tracker, types.SimpleNamespace(snapshot=lambda **k: None), lambda changed=None: None)
dash.web = fake_web()
for shown, session_ in (("Elapsed", tracker.session), ("Could not build this tab", None)):
    for cmd in ("rt:tab:session", "rt:reset"):
        sent.clear()
        dash.tracker = types.SimpleNamespace(session=session_, reset=dash.session_changed)
        try:
            dash._on_bridge(cmd)
            res = shown in (sent[-1] if sent else "")
        except Exception as e:
            res = f"raised {type(e).__name__}: {e}"
        check(f"collection closed, {cmd}: {'the session' if session_ else 'the failure'} shown in the tab", res is True, res)
dash.tracker = tracker

# -- a retrain that finishes after the window closed builds nothing
dones = []
est = types.SimpleNamespace(model=None, trainer=types.SimpleNamespace(
    busy=False, retrain=lambda force=False, on_done=None: dones.append(on_done)))
dash = D.Dashboard(types.SimpleNamespace(col=None), tracker, est, lambda changed=None: None)
dash.web = fake_web()
builds = []
real_build = dash._build
dash._build = lambda tab, **k: builds.append(tab.key) or real_build(tab, **k)
dash._on_bridge("rt:retrain")
n0 = len(builds)
dash._on_close()  # the window closed (no dialog here)
for cb in dones:
    cb(None)
check("a retrain finishing after the window closed builds no Accuracy tab (it did: a replay of the review log)",
      dones and n0 == 1 and len(builds) == 1, (len(dones), n0, len(builds)))
dash.web = fake_web()
dones.clear()
dash._on_bridge("rt:retrain")
n0 = len(builds)
for cb in dones:
    cb(None)
check("and one finishing with the window open builds it again", len(builds) == n0 + 1, (n0, len(builds)))

# -- the Days tab: built in the background, its goal read on the main thread
c = rtconfig.get()
c["daily_goal_minutes"] = 30
rtconfig.save(c)
main = threading.main_thread()
where, worker = [], []
real_get = rtconfig.get


def spy_get():
    where.append(threading.current_thread() is main)
    return real_get()


def run_in_background(fn, done):
    from concurrent.futures import Future

    fut = Future()

    def work():
        worker.append(threading.current_thread() is not main)
        try:
            fut.set_result(fn())
        except Exception as e:  # noqa: BLE001
            fut.set_exception(e)

    th = threading.Thread(target=work)
    th.start()
    th.join()
    done(fut)


days = 30
fake_daily = revstats.Daily(labels=[f"D{i}" for i in range(days)], total_minutes=[40.0] * days, total_cards=[100] * days,
                            minutes={"new": [5.0] * days, "lrn": [5.0] * days, "rev": [30.0] * days},
                            sec_per_card=[24.0] * days, retention=[0.9] * days, review_retention=0.9)
real_daily = revstats.daily
revstats.daily = lambda col, n: fake_daily
rtconfig.get = spy_get
try:
    dash = D.Dashboard(types.SimpleNamespace(col=object(), taskman=types.SimpleNamespace(
        run_in_background=run_in_background)), tracker, est, lambda changed=None: None)
    dash.web = fake_web()
    sent.clear()
    dash._fill("days")
finally:
    rtconfig.get = real_get
    revstats.daily = real_daily
page = sent[-1] if sent else ""
check("Days tab: built in the background, its settings read on the main thread (config.get() there could keep "
      "the settings from before a save)", worker == [True] and where and all(where), (worker, where))
check("Days tab: the goal still shown", "Goal 30m" in page and "Goal Met" in page, page[:300])

# ---------------------------------------------------------------- a line chart's dots (Chromium)
ANKI = open(os.path.join(paths.APP, "app_packages", "_aqt", "data", "web", "css", "webview.css"), encoding="utf-8").read()

async def web():
    from playwright.async_api import async_playwright

    labels = [f"Dec {i + 1}" for i in range(30)]
    vals = [8 + i % 5 for i in range(30)]
    charts.fit(462 - 64, False)
    wide = charts.line_chart(labels, [("Seconds", "accent", vals)], charts.SECONDS)
    half = charts.line_chart(labels, [("Seconds", "accent", vals)], charts.SECONDS, wide=False)
    body = (f"<main><div class='tab on'>{parts.card('Wide', wide)}{parts.card('Half', half)}</div></main>"
            f"<script>window.pycmd=function(){{}};{dash_page.script()}</script>")
    async with async_playwright() as p:
        browser = await paths.launch(p)
        pg = await browser.new_page(viewport={"width": 462, "height": 900}, has_touch=True)
        await pg.set_content(f"<html><head><style>{ANKI}{dash_page.styles()}</style></head><body>{body}</body></html>")
        dots = await pg.evaluate("""(()=>{const out=[];document.querySelectorAll('svg.chart').forEach(s=>{
            const c=s.querySelectorAll('circle')[10], r=c.getBoundingClientRect(), b=s.getBoundingClientRect();
            const all=[...s.querySelectorAll('circle')].map(d=>{const q=d.getBoundingClientRect();
              return [q.left+q.width/2, q.top+q.height/2];});
            let far=null;
            for (let y=b.top+4; y<b.bottom-4 && !far; y+=4) for (let x=b.left+30; x<b.right-4 && !far; x+=4)
              if (all.every(([u,v])=>(u-x)*(u-x)+(v-y)*(v-y)>40*40)) far=[x,y];
            out.push({d:r.width, x:r.left+r.width/2, y:r.top+r.height/2, far:far,
                      title:c.querySelector('title').textContent});});
            return out;})()""")
        tip = "(()=>{const t=document.querySelector('.rt-tip');return t?t.textContent:null})()"
        res = []
        for r in dots:
            await pg.mouse.click(r["x"] + 8, r["y"] - 6)  # 10 px from the dot's middle
            near = await pg.evaluate(tip)
            await pg.mouse.click(r["x"], r["y"])
            on = await pg.evaluate(tip)
            away = None
            if r["far"]:
                await pg.mouse.click(*r["far"])
                away = await pg.evaluate(tip)
            res.append({"across": round(r["d"], 1), "title": r["title"], "near": near, "on": on, "far": r["far"],
                        "away": away})
        await browser.close()
    return res


try:
    res = asyncio.run(web())
except Exception as e:  # noqa: BLE001
    res = None
    check("Chromium ran", False, repr(e))
if res:
    print("     line chart dots on a phone, CSS px across:", [r["across"] for r in res])
    check("a line chart's dot: a tap 10 px from it shows its value (only a tap on the dot itself did, a dot 3 "
          "to 5 px across)", all(r["near"] == r["title"] for r in res), res)
    check("a tap on the dot still shows it", all(r["on"] == r["title"] for r in res), res)
    check("a tap far from every dot shows nothing", all(r["far"] and r["away"] is None for r in res), res)

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
