"""-60: live usage (monitor.py, Phone › Live Usage), the top-bar usage
readout, the two-tone battery number. Needs KIOKU_APP (ui39).

    python3 t60.py
"""
import os
import re
import sys
import time

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("usage_pill")
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
from kioku.custom.bars import batteryicon  # noqa: E402
from kioku.custom.settings import whatsnew  # noqa: E402
from kioku.custom.usage import choices, monitor as mon, readings, readout  # noqa: E402
import kioku.custom as custom  # noqa: E402

m = mon.monitor
mon.in_front = lambda: True  # offscreen Qt never reports the app as active
s = m.sample("fast")
time.sleep(0.3)
sum(i * i for i in range(300000))  # some CPU
s = m.sample("fast")
check("CPU share read", s.cpu is not None and s.cpu > 0, s.cpu)
# (-70: a sample takes the memory only for Live Usage, which shows it: t70_topbar)
check("memory read", (readings.memory_mb() or 0) > 10, readings.memory_mb())

# drain: 80 % → 75 % over 30 minutes on battery = 10 %/h
m.minutes.clear()
m.fast.clear()
now = time.time()
for i in range(31):
    m.minutes.append(readings.Sample(now - (30 - i) * 60, 5, 200, 0.80 - i * (0.05 / 30), False, False, 0))
d = m.drain_per_hour()
check("battery use per hour from the levels", d is not None and abs(d - 10) < 0.5, d)
m.minutes.append(readings.Sample(now, 5, 200, 0.75, True, False, 0))
check("no drain figure while charging", m.drain_per_hour() is None)
m.minutes.clear()
m.minutes.append(readings.Sample(now - 120, 5, 200, 0.80, False, False, 0))
m.minutes.append(readings.Sample(now, 5, 200, 0.79, False, False, 0))
check("no drain figure from too little (2 min, 1 %)", m.drain_per_hour() is None)

# the top-bar readout
check("readout off by default", choices.shown() == () and readout.bar_text() == "")
custom.config.save({"usage_bar": "both"})
m.fast.append(readings.Sample(time.time(), 12.4, 200, 0.7, False, False, 0))
text = readout.bar_text()
check("readout shows CPU and battery use", text.startswith("CPU 12%") and "%/h" in text, text)
tray = []
readout._right_tray(tray, None)
# (-69: the "CPU" word is a span of its own, with a no-break space, so a crowded bar can drop it)
shown = re.sub("<[^>]+>", "", tray[0]).replace("\u00a0", " ") if tray else ""
check("readout in the top bar's right tray", tray and "id=kc-usage" in tray[0] and "CPU 12%" in shown, tray)
readout.apply()
check("readout samples every 5 s while on", m._timers.get("fast") is not None and m._timers["fast"].isActive()
      and m._timers["fast"].interval() == 5000)
custom.config.save({"usage_bar": ""})
readout.apply()
check("no sampling when off and no page open", not m._timers["fast"].isActive())

# the page samples only while shown
prefs = env.preferences()
env.settle()
nav = prefs.kioku_nav
ph = prefs.kioku_phone
nav.open_title("Phone")
env.settle()
ph.go("Live Usage")
env.settle()
QTest.qWait(100)
check("Live Usage page samples every 2 s while open", m.watchers == 1 and m._timers["fast"].isActive()
      and m._timers["fast"].interval() == mon.FAST_MS, (m.watchers,))
from kioku.custom.usage.charts import Chart  # noqa: E402

charts = nav.tabs.currentWidget().findChildren(Chart)
check("seven graphs (-69: battery use per hour; -73: memory, two hours), drawn full height", len(charts) == 7 and all(c.height() >= 120 for c in charts),
      [c.height() for c in charts])
nav.back()
env.settle()
check("sampling stops when the page goes", m.watchers == 0 and not m._timers["fast"].isActive())
check("Change Notes begins with this build", whatsnew.WHATS_NEW[0][0].split(" ")[0] == "-" + custom.VERSION.rsplit("-", 1)[1],
      whatsnew.WHATS_NEW[0][0])

# battery percentage beside the icon (-61; two-tone inside the icon in -60)
html = batteryicon.icon_html(0.3, 1, False, True)
check("battery percentage beside the icon, not inside", "<span class=kc-pct>30%</span><svg" in html
      and "<text" not in html, html)

print(f"{N[0] - len(FAILS)}/{N[0]}")
sys.exit(1 if FAILS else 0)
