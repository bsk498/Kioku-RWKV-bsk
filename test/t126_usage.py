"""-126: the usage drop-down's Heat, the readout and the graphs where they are read each 30 s, Where the CPU Goes after a return.
Needs KIOKU_APP (ui39).

    python3 t126_usage.py
"""
import os
import sys
import time
import types

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False)
import aqt  # noqa: E402
from aqt.qt import QLabel, QPoint  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.ui import dropdown  # noqa: E402
from kioku.custom.usage import charts, choices, figures, monitor as mon, readings as ui_readings, readout, threads, usagepop  # noqa: E402

m = mon.monitor


def readings(ages, **k):
    m.fast.clear()
    for age in ages:
        m.fast.append(ui_readings.Sample(time.time() - age, 20.0, 300.0, 0.8, False, False, k.get("thermal")))


def heat():
    return next(f for f in figures.figures(m) if f[0] == "Heat")


# --- the drop-down's Heat, with a readout that shows none -------------------------------------------------------
kit.config.save({"usage_bar": "cpu", "usage_bar_2": "", "usage_bar_3": ""})
real, ui_readings.thermal = ui_readings.thermal, lambda: 2
for name, age in (("just taken", 0), ("3 s old", 3)):
    readings([age])
    menu = usagepop.DropDown(aqt.mw)
    menu.popup(QPoint(20, 80))
    env.settle()
    check(f"the drop-down opens with the heat (the readout's reading {name})", heat() == ("Heat", "Serious", 1), heat())
    m._fast_tick()
    check("... and keeps it at the next reading", heat() == ("Heat", "Serious", 1) and "Heat Serious" in figures.summary(m),
          (heat(), figures.summary(m)))
    menu.hide()
    env.settle()
# (without the pill the figures are two lines of words: the drop-down has the height for the ones it opens with)
kit.config.save({"usage_pill": False})
under, dropdown.under = dropdown.under, lambda _anchor, menu, _opened: menu().popup(QPoint(20, 80))
for name in ("first", "again"):
    readings([0])
    usagepop.show()
    env.settle()
    menu = usagepop._menu[0]
    words = menu.findChild(QLabel, "kcPopFigures")
    check(f"no pill, opened {name}: the words have their height", "Heat Serious" in words.text()
          and words.heightForWidth(words.width()) <= words.height(), (words.text(), words.heightForWidth(words.width()), words.height()))
    menu.hide()
    env.settle()
dropdown.drop(usagepop._menu)
dropdown.under = under
m._fast_tick()
check("closed: the readout's readings leave the heat alone", m.fast[-1].thermal is None, m.fast[-1])
ui_readings.thermal = real

# --- read less often: the readout has a figure up to its next reading ------------------------------------------
for pill in (True, False):
    for every in choices.EVERY:
        kit.config.save({"usage_pill": pill, "usage_every": every})
        gap, got = int(every), []
        for age in (0.1, gap * 0.6, gap + 0.5 if gap >= 5 else gap):  # (a timer may be a little late)
            readings([age + gap * i for i in range(5, -1, -1)])
            got.append(readout.bar_text())
        check(f"readout each {every} s, {'a pill' if pill else 'no pill'}: always a figure", all("20%" in t for t in got), got)
kit.config.save({"usage_pill": False, "usage_every": "30"})
readings([600])
check("no figure from long ago", figures.cpu_now(m) is None, figures.cpu_now(m))

# --- the 3-minute graphs with a reading each 30 s ---------------------------------------------------------------
readings(range(180, -1, -30))
for key in ("pop_cpu", "pop_mem"):
    chart = charts.pop_chart(key, m)
    chart.resize(300, chart.height())
    runs = [len(r) for r in chart.segments(chart.read(), chart.area(), 400, time.time())]
    check(f"{key}: one line through them", len(runs) == 1 and runs[0] >= 6, runs)
readings([170, 140, 60, 30, 0])
runs = [len(r) for r in chart.segments(chart.read(), chart.area(), 400, time.time())]
check("a pause still breaks the line", runs == [2, 3], runs)
kit.config.save({k: kit.config.DEFAULTS[k] for k in ("usage_pill", "usage_every", "usage_bar", "usage_bar_2", "usage_bar_3")})

# --- Where the CPU Goes: not over the time away -----------------------------------------------------------------
clock, cpu = [1000.0], [10.0]
kept = mon.time, ui_readings.cpu_seconds, threads.groups, threads.times
mon.time = types.SimpleNamespace(monotonic=lambda: clock[0], time=time.time)
ui_readings.cpu_seconds = lambda: cpu[0]
threads.times = lambda: cpu[0]
threads.groups = lambda before, now, seconds: [("Main", (now - before) / seconds * 100)]
page = lambda: None  # noqa: E731
m.watch(page, details=True)
m.restart(False)
clock[0] += 600
m.restart(True)
clock[0] += 2
cpu[0] += 1.8
s = m.sample("fast")
check("back in front with Live Usage open: the threads' share is the CPU's", round(s.cpu) == 90 and m.threads
      and round(m.threads[0][1]) == 90, (s.cpu, m.threads))
m.unwatch(page)
mon.time, ui_readings.cpu_seconds, threads.groups, threads.times = kept

print(f"{N[0] - len(FAILS)}/{N[0]}")
sys.stdout.flush()
os._exit(bool(FAILS))
