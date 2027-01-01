"""-70, the top bar, its usage readout and graphs, the landscape time and
battery: what they cost and how they look.

- the readout's readings: the CPU and the memory each 5 s (heat and the
  threads only for Live Usage, which shows them; the battery only when
  something on screen shows it; -70 audit: the memory, for Live Usage's
  graph of the last 3 minutes); a return to the front has a figure at once;
  the timers' work never raises into Anki; a page that went stops the 2 s
  samples;
- the readout keeps the width of two digits a figure after its text (no
  figure space inside it), so the links stay put; a push that keeps the
  width fits nothing, a wider one fits once, in the frame it appears in,
  and the fit's own result asks for no second fit;
- Sync's spinner takes the word's place while it spins: no link moves;
- the bar's height and midline are the same with the readout on or off,
  spinning or not (the -66 incident: the bar's height must stay robust);
- the graphs: drawn again only when what they show changed, the line under
  the scale's value, no middle line or scale while empty, iOS's dark colours
  in dark mode, the drop-down on its panel's colours; Where the CPU Goes as
  rows; the battery at a low level still shows its colour;
- the landscape time and battery: three looks after a rotation, a screen
  change and a return together, on one timer that doesn't poll while a
  progress window is up; no minute update when the bar has no group.

Needs KIOKU_APP; Playwright (WebKit, else Chromium) for the page checks.

    python3 t70_topbar.py
"""
import asyncio
import json
import os
import re
import sys
import time
import types

import paths


def qt_checks():
    """The graphs (usagepage, usagepop), the timers and batteryicon's re-checks with the real Qt
    and Anki (ui39), in a process of their own (python3 t70_topbar.py --qt)."""
    sys.argv = [sys.argv[0]]
    import ui39

    env = ui39.Env(night=False)
    import aqt
    from aqt.qt import QApplication, QColor, QEvent, QImage, QLabel, QObject, QPainter, QRectF, Qt
    from PyQt6.QtTest import QTest

    from kioku.custom.bars import batteryicon
    from kioku.custom.bars import phone
    from kioku.custom.ui import look
    from kioku.custom.ui import graph
    from kioku.custom.usage import charts as ui_charts, choices, figures, monitor as mon, readings, readout, usagepage, usagepop

    fails, n = [], [0]

    def check(name, ok, detail=""):
        n[0] += 1
        print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
        if not ok:
            fails.append(name)

    S = readings.Sample
    now = time.time()

    # --- the graphs: drawn again only when what they show changed -------------------------
    m = mon.Monitor()
    m.schedule = lambda: None
    for i in range(30):
        m.minutes.append(S(now - (30 - i) * 60, 3.0, None, 0.8 - i * 0.002, False, False, 0))
    m.fast.append(S(now, 4.0, None, 0.74, False, False, None))
    hour = ui_charts.Chart("CPU", "accent", lambda: ui_charts.series(list(m.minutes), "cpu"), figures.pct,
                           20, 2 * 3600, version=lambda: ui_charts._minutes(m))
    live = ui_charts.Chart("CPU", "accent", lambda: ui_charts.series(list(m.fast), "cpu"), figures.pct, 50, 180)
    for chart in (hour, live):
        chart.resize(360, graph.CHART_H + 34)
        chart.updates = 0
        chart.update = (lambda c: lambda: setattr(c, "updates", c.updates + 1))(chart)
    for _ in range(3):
        hour.refresh()
        live.refresh()
    check("graphs: a two-hour graph drawn once for three 2 s samples with no new minute reading "
          "(-69: every graph every 2 s)", hour.updates == 1, hour.updates)
    check("graphs: the 3-minute graphs drawn after each sample", live.updates == 3, live.updates)
    m.minutes.append(S(now, 5.0, None, 0.74, False, False, 0))
    hour.refresh()
    check("graphs: ... and again for a new minute reading", hour.updates == 2, hour.updates)
    hour._drawn = (*hour._drawn[:2], hour._drawn[2] - 1)  # the time moved the line a pixel
    hour.refresh()
    check("graphs: ... and as the time moves the line by a pixel", hour.updates == 3, hour.updates)
    battery = ui_charts._battery(m)
    m.fast.append(S(now, 4.0, None, 0.73, False, False, None))
    check("graphs: the battery's graphs follow the latest level", ui_charts._battery(m) != battery)

    # --- the scale: the line under the value at the top right ----------------------------
    check("scale: the highest reading at most 83 % up (9 %/h on a 10 %/h scale: 15)",
          ui_charts.scale_top(10, [9]) == 15 and ui_charts.scale_top(10, [8]) == 10
          and ui_charts.scale_top(50, [45]) == 60 and ui_charts.scale_top(50, [65]) == 80, None)

    def render(chart, background="#ffffff"):
        img = QImage(chart.size(), QImage.Format.Format_ARGB32)
        img.fill(QColor(background))
        painter = QPainter(img)
        chart.render(painter)
        painter.end()
        return img

    area = QRectF(16, 32, 360 - 32, graph.CHART_H - 6)
    flat = [(now - 7200 + i * 60, 9.0) for i in range(121)]
    use = ui_charts.Chart("Battery Use", "green", lambda: flat, figures.rate, 10, 2 * 3600)
    use.resize(360, graph.CHART_H + 34)
    img = render(use)
    label = [(x, y) for x in range(int(area.right()) - 40, int(area.right()))
             for y in range(int(area.top()), int(area.top()) + 13)
             if (lambda c: c.green() > 150 and c.red() < 140 and c.blue() < 140)(img.pixelColor(x, y))]
    check("graphs: battery use at 9 %/h passes under the scale's value, not through it (-69: through "
          "\"10%/h\")", not label, label[:4])

    # --- empty: no middle line through the words, no scale -------------------------------
    empty = ui_charts.Chart("CPU", "accent", lambda: [], figures.pct, 50, 180)
    empty.resize(360, graph.CHART_H + 34)
    img = render(empty)
    mid = int(area.top() + area.height() / 2)
    from aqt.theme import theme_manager

    pal = look.palette(theme_manager.night_mode)
    grid = QColor(pal["sep"])

    def inked(x, y):
        c = img.pixelColor(x, y)
        return abs(c.red() - 255) + abs(c.green() - 255) + abs(c.blue() - 255) > 30

    middle = [x for x in range(int(area.left()), int(area.left()) + 60) if inked(x, mid)]
    scale = [(x, y) for x in range(int(area.right()) - 40, int(area.right()))
             for y in range(int(area.top()) + 2, int(area.top()) + 13) if inked(x, y)]
    check("graphs, empty: no middle line through \"Collecting…\"", not middle, middle[:5])
    check("graphs, empty: no scale value with nothing drawn", not scale, scale[:5])
    full = ui_charts.Chart("CPU", "accent", lambda: [(now - 100 + i * 2, 4.0) for i in range(50)], figures.pct, 50, 180)
    full.resize(360, graph.CHART_H + 34)
    img = render(full)
    check("graphs, drawn: the middle line and the scale's value there", any(inked(x, mid) for x in range(20, 80))
          and any(inked(x, y) for x in range(int(area.right()) - 40, int(area.right()))
                  for y in range(int(area.top()) + 2, int(area.top()) + 13)), grid.name())

    # --- colours, light and dark ---------------------------------------------------------
    seen = {}
    for night in (False, True):
        theme_manager.night_mode = night
        seen[night] = [ui_charts.Chart("x", c, lambda: [], figures.pct, 1, 1)._line_colour(look.palette(theme_manager.night_mode)).name()
                       for c in ("green", "purple", "orange", "accent")]
        pop = ui_charts.Chart("x", "green", lambda: [], figures.pct, 1, 1)
        pop.panel = True
        _, surface, line = graph.surface(pop.panel)
        panel = look.menu_palette(night)
        check(f"graphs, {'dark' if night else 'light'}: the drop-down's on its panel's colours",
              (surface, line) == (panel["panel"], panel["sep"]), (surface, line, panel["panel"], panel["sep"]))
    theme_manager.night_mode = False
    check("graphs: iOS's own colours, light and dark (-69: the light ones on the dark page)",
          seen[False][:3] == ["#34c759", "#af52de", "#ff9500"] and seen[True][:3] == ["#30d158", "#bf5af2", "#ff9f0a"]
          and seen[False][3] != seen[True][3], seen)

    # --- batteryicon: three looks after a rotation, on one timer, no polling ----------------
    from aqt.progress import ProgressManager

    class Count(QObject):
        n = 0
        fired: list = []

        def eventFilter(self, obj, event):  # noqa: N802
            if event.type() == QEvent.Type.Timer:
                Count.n += 1
                Count.fired.append(f"{type(obj).__name__}:{obj.objectName()}")
            return False

    QTest.qWait(1300)  # (-87: the strip behind the clock is drawn twice more after the theme changes above)
    counter = Count()
    looks = []
    real_vis = batteryicon.update_visibility
    batteryicon.update_visibility = lambda *a: looks.append(time.monotonic())
    aqt.mw = env.mw
    env.mw.progress = ProgressManager(env.mw)
    env.mw.progress._levels = 1  # a progress window up (a sync's)
    QApplication.instance().installEventFilter(counter)
    try:
        start = time.monotonic()
        batteryicon._look_soon()  # the screen's geometry changed
        batteryicon._look_soon()  # a new screen (state_did_change)
        QTest.qWait(150)
        batteryicon._look_soon()  # back in front
        QTest.qWait(2600)
    finally:
        QApplication.instance().removeEventFilter(counter)
        batteryicon.update_visibility = real_vis
        env.mw.progress._levels = 0
    at = [round(x - start - 0.15, 2) for x in looks]
    check("status: three looks for a rotation, a screen change and a return together (-69: three each, nine)",
          len(looks) == 3, at)
    check("status: at 0.35, 0.9 and 2 s after the last cause (±0.15 s: Qt's coarse timers)",
          len(at) == 3 and all(abs(a - b) <= 0.15 for a, b in zip(at, (0.35, 0.9, 2.0))), at)
    check("status: no polling while a progress window is up (-69: every 100 ms until it closed)",
          Count.n <= 6, (Count.n, Count.fired))

    # --- the drop-down ---------------------------------------------------------------------
    aqt.mw = env.mw
    real, usagepop.monitor = usagepop.monitor, m
    watched = []
    m.watch = lambda listener, details=False: watched.append(details)
    m.unwatch = lambda listener: None
    try:
        menu = usagepop.DropDown(env.mw)
        menu.aboutToShow.emit()
        menu.aboutToHide.emit()
    finally:
        usagepop.monitor = real
    charts = menu.findChildren(ui_charts.Chart)
    check("drop-down: \"Battery Use\" as the setting and Live Usage name it",
          [c.title for c in charts] == ["CPU, 3 min", "Battery Use, 2 h"], [c.title for c in charts])
    check("drop-down: on the panel; the battery graph drawn again only when its readings change",
          all(c.panel for c in charts) and charts[0].version is None and charts[1].version is not None)
    check("drop-down: watches without the details (no memory, heat or threads for it)", watched == [False], watched)
    menu.deleteLater()

    # --- Live Usage: Where the CPU Goes as rows, the battery's rows ------------------------
    lm = mon.monitor
    saved = lm.watch, lm.unwatch, list(lm.fast), list(lm.minutes), lm.threads
    lm.watch = lambda listener, details=False: None
    lm.unwatch = lambda listener: None
    lm.fast.clear()
    lm.minutes.clear()
    try:
        prefs = env.preferences()
        nav, ph = prefs.kioku_nav, prefs.kioku_phone
        nav.open_title("Phone")
        env.settle()
        ph.go("Live Usage")
        env.settle()
        page = nav.tabs.currentWidget()
        livers = page.findChildren(usagepage._Live)
        redraw = livers[0].redraw if livers else (lambda: None)

        def rows():
            texts = [lb.text() for lb in page.findChildren(QLabel) if lb.isVisibleTo(page) and lb.text()]
            at = texts.index("Where the CPU Goes") if "Where the CPU Goes" in texts else -1
            stop = texts.index("Last 2 Hours (each minute)") if "Last 2 Hours (each minute)" in texts else len(texts)
            return texts[at + 1:stop] if at >= 0 else texts

        redraw()
        check("Live Usage: Where the CPU Goes says it's collecting at first", rows() == ["Collecting…"], rows())
        lm.threads = [("Main (taps, Python, drawing)", 3.2), ("Anki engine and RWKV", 1.1), ("Qt", 0.4)]
        redraw()
        first = rows()
        check("Live Usage: Where the CPU Goes, a row a kind, the share at the right (-69: a paragraph)",
              first == ["Main (taps, Python, drawing)", "3%", "Anki engine and RWKV", "1%", "Qt", "0%"], first)
        lm.threads = [("Anki engine and RWKV", 5.0)]
        redraw()
        check("Live Usage: kinds keep their rows when idle, busiest first (the page doesn't shrink under the finger)",
              rows() == ["Anki engine and RWKV", "5%", "Main (taps, Python, drawing)", "0%", "Qt", "0%"], rows())
        values = {lb.text() for lb in page.findChildren(QLabel) if lb.isVisibleTo(page)}
        check("Live Usage: Battery Use says \"Not enough data yet\" (-69: \"needs 10 min and 2%\")",
              "Not enough data yet" in values and "needs 10 min and 2%" not in values)
        lm.fast.append(S(now, 4.0, 300.0, None, False, False, 0))
        redraw()
        texts = [lb.text() for lb in page.findChildren(QLabel) if lb.isVisibleTo(page)]
        at = texts.index("Low Power Mode")
        check("Live Usage: Low Power Mode \"–\" while the battery is unknown (-69: \"Off\")", texts[at + 1] == "–",
              texts[at:at + 2])
        nav.back()
        env.settle()
        prefs.hide()
    finally:
        lm.watch, lm.unwatch = saved[0], saved[1]
        lm.fast.clear()
        lm.fast.extend(saved[2])
        lm.minutes.clear()
        lm.minutes.extend(saved[3])
        lm.threads = saved[4]

    # --- the timers: off, 5 s for the readout, 2 s for a page --------------------------------
    mon.in_front = lambda: True  # offscreen Qt never reports the app as active
    t = mon.Monitor()
    real_mode = choices.shown
    try:
        choices.shown = lambda: ()
        t.schedule()
        fast = t._timers.get("fast")
        check("timers: nothing every few seconds with the readout off and no graph on screen",
              fast is None or not fast.isActive())
        choices.shown = lambda: ("cpu",)
        t.schedule()
        check("timers: every 5 s with the readout on", t._timers["fast"].isActive() and t._timers["fast"].interval() == 5000)
        listener = lambda: None  # noqa: E731
        t.watch(listener)
        check("timers: every 2 s while a graph is on screen", t._timers["fast"].interval() == 2000)
        t.unwatch(listener)
        check("timers: back to 5 s when it goes", t._timers["fast"].interval() == 5000)

        def gone():
            raise RuntimeError("wrapped C/C++ object has been deleted")

        t.watch(gone)
        t._fast_tick()
        check("timers: a page that went (its redraw raises) is no longer on screen: back to 5 s "
              "(-69: 2 s for good)", t.watchers == 0 and t._timers["fast"].interval() == 5000,
              (t.watchers, t._timers["fast"].interval()))
        t.sample = lambda stream: 1 / 0
        try:
            t._fast_tick()
            t._minute_tick()
            raised = None
        except Exception as e:  # noqa: BLE001
            raised = e
        check("timers: their work logged if it fails, not raised into Anki every 5 s", raised is None, raised)
    finally:
        choices.shown = real_mode
        for timer in t._timers.values():
            timer.stop()

    # --- batteryicon: the minute's update ---------------------------------------------------
    saved = {k: getattr(batteryicon, k) for k in ("_wanted", "in_front", "_hidden_now", "refresh", "_schedule")}
    s = batteryicon._s
    try:
        batteryicon._wanted = lambda: True
        batteryicon.in_front = lambda: True
        batteryicon._hidden_now = lambda: False
        s.there, s.hidden = True, False
        batteryicon._schedule()
        running = s.minute is not None and s.minute.isActive()
        check("status: the minute's update on a precise timer (a coarse one fired up to 3 s early: two wake-ups)",
              s.minute.timerType() == Qt.TimerType.PreciseTimer, s.minute.timerType())
        batteryicon._wanted = lambda: False
        batteryicon._right_tray([], None)
        check("status: the bar drawn without the group stops the minute's update (-69: it ran on)",
              running and not s.minute.isActive(), running)
        batteryicon.refresh = lambda *a, **k: 1 / 0
        scheduled = []
        batteryicon._schedule = lambda: scheduled.append(1)
        try:
            batteryicon._minute()
            raised = None
        except Exception as e:  # noqa: BLE001
            raised = e
        check("status: a failed update logged, and the next one still set", raised is None and scheduled == [1],
              (raised, scheduled))
    finally:
        for k, v in saved.items():
            setattr(batteryicon, k, v)
        if s.minute is not None:
            s.minute.stop()
    env.settle()
    print(f"{n[0] - len(fails)}/{n[0]}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__" and sys.argv[1:2] == ["--qt"]:
    qt_checks()

paths.fakes()
WEB = os.path.join(paths.need_app(), "app_packages", "_aqt", "data", "web")
import aqt  # noqa: E402
from kioku import webscripts  # noqa: E402
from kioku.custom.bars import barpages, batteryicon, topbar  # noqa: E402
from kioku.custom.bars import phone
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.input import touch  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.usage import choices, monitor as mon, readings, readout, threads  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


# --- the readings ----------------------------------------------------------------------


def monitor_checks():
    reads: dict[str, int] = {}

    def counted(key, result):
        def read(*_a, **_k):
            reads[key] = reads.get(key, 0) + 1
            return result
        return read

    saved = [(owner, k, getattr(owner, k)) for owner, k in (
        (readings, "sys"), (readings, "memory_mb"), (readings, "thermal"), (choices, "shown"), (mon, "time"), (readings, "time"),
        (phone, "battery"), (threads, "times"))]
    clock = [time.monotonic()]
    mon.time = readings.time = types.SimpleNamespace(monotonic=lambda: clock[0], time=time.time)  # samples 5 s apart, as the timers take them

    def tick(stream="fast"):
        clock[0] += 5
        return m.sample(stream)

    readings.sys = types.SimpleNamespace(platform="ios")  # the battery and the heat as on the phone
    readings.memory_mb = counted("memory", 300.0)
    readings.thermal = counted("heat", 0)
    phone.battery = counted("battery", (0.62, 1, False))
    threads.times = counted("threads", {})
    try:
        m = mon.Monitor()
        m.schedule = lambda: None
        readings.forget_battery()
        choices.shown = lambda: ("cpu",)
        for _ in range(12):  # a minute of the CPU readout
            tick()
        tick("minute")
        minute = dict(reads)
        check("readout (CPU): a minute's readings are 13 of the CPU, 13 of the memory (-73: the minute's too), 1 of the battery and the "
              "heat (-69: 13 memory, 13 heat, 2 or 3 battery)", minute == {"memory": 13, "battery": 1, "heat": 1},
              minute)
        check("readout (CPU): its samples carry the CPU", all(s.cpu is not None for s in list(m.fast)[1:]))
        reads.clear()
        readings.forget_battery()
        choices.shown = lambda: ("cpu", "drain")
        tick()
        tick()
        check("readout (battery use): the battery read, at most every 30 s (the memory each time)",
              reads == {"battery": 1, "memory": 2}, reads)
        reads.clear()
        choices.shown = lambda: ()
        listener = lambda: None  # noqa: E731
        m.fast[-1].t -= 2  # (the readout's last sample, 2 s ago)
        m.watch(listener, details=True)  # Live Usage
        check("Live Usage: a full sample at once (the readout's had no heat)",
              m.fast[-1].mem == 300.0 and reads.get("memory") == 1, reads)
        reads.clear()
        tick()
        check("Live Usage: memory, heat and threads each sample", reads.get("memory") == 1 and reads.get("heat") == 1
              and reads.get("threads") == 1, reads)
        m.unwatch(listener)
        reads.clear()
        m.watch(listener)  # the drop-down
        tick()
        check("the drop-down: the CPU, the memory (Live Usage's graph), the battery and the heat; no threads",
              set(reads) <= {"battery", "memory", "heat"}, reads)
        m.unwatch(listener)
        check("the drop-down gone: no thread share kept", m._thread_last is None and m.watchers == 0)
        choices.shown = lambda: ("cpu",)
        tick()  # a readout reading, just taken
        kept, reads_before = len(m.fast), dict(reads)
        m.watch(listener, details=True)  # Live Usage, opened at once
        added = {k: v - reads_before.get(k, 0) for k, v in reads.items() if v != reads_before.get(k, 0)}
        check("Live Usage opened just after a readout reading: that reading's heat added (its memory was read), "
              "no second CPU reading over a moment", len(m.fast) == kept and m.fast[-1].mem == 300.0
              and m.fast[-1].thermal == 0 and added == {"heat": 1, "threads": 1}, (len(m.fast) - kept, added))
        m.unwatch(listener)
        m.restart(True)  # back in front
        first = tick()
        check("back in front: the first reading has a figure (-69: \"CPU –\" for 5 s after every return)",
              first.cpu is not None, first.cpu)
        m.restart(False)
        check("in the background: no average across the time away", not m._last)
    finally:
        for owner, k, v in saved:
            setattr(owner, k, v)
        readings.forget_battery()


def readout_checks():
    import old84

    old84.look("usage_pill")  # (-84's pill has its own checks: t84.py)

    def text(cpu, drain, charging=False, modes=("cpu", "drain")):
        real = mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown, list(mon.monitor.fast)
        mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown = (lambda s: cpu), (lambda: (drain, True)), (lambda: modes)
        mon.monitor.fast.clear()
        mon.monitor.fast.append(readings.Sample(time.time(), cpu, None, 0.5, charging, False, None))
        try:
            return readout.bar_text()
        finally:
            mon.monitor.cpu_average, mon.monitor.drain_estimate, choices.shown = real[:3]
            mon.monitor.fast.clear()
            mon.monitor.fast.extend(real[3])

    check("readout: \"CPU 4%\" as written, no figure space (-69: \"CPU \\u20074%\")",
          text(4.2, 9.0) == "CPU 4% · 9%/h", text(4.2, 9.0))
    rooms = {t: readout._room(t) for t in ("CPU 4% · 9%/h", "CPU – · –%/h", "CPU 7% · " + readout.CHARGING, "CPU 112% · 19%/h", "9%/h")}
    check("readout: the room kept is two digits a figure, also for the dashes and the bolt",
          list(rooms.values()) == ["CPU 88% · 88%/h"] * 3 + ["CPU 888% · 88%/h", "88%/h"], rooms)
    html = readout.bar_html("CPU 4% · 9%/h")
    check("readout: the text, then its room hidden from VoiceOver",
          html.startswith("<span class=kc-u-text><span class=kc-u-word>CPU\u00a0</span>4%<span class=kc-u-2><span class=kc-u-dot> · </span>9%/h</span></span>")
          and "<span class=kc-u-room aria-hidden=true>" in html, html)
    check("readout: nothing for no text", readout.bar_html("") == "")
    sent = []
    aqt.mw = types.SimpleNamespace(toolbarWeb=types.SimpleNamespace(eval=sent.append))
    real_text, before = readout.bar_text, readout._in_page
    try:
        readout._in_page = ("", 0)
        for t in ("CPU 4% · 9%/h", "CPU 4% · 9%/h", "CPU 7% · 9%/h"):
            readout.bar_text = lambda t=t: t
            readout.push()
    finally:
        readout.bar_text, readout._in_page = real_text, before
        aqt.mw = None
    check("readout: written once per change, the fit asked only if the room it needs changed",
          len(sent) == 2 and all("room() !== was && window.kcFitTop" in s for s in sent), sent)
    return sent


# --- the page ----------------------------------------------------------------------------

TOOLBAR_CSS = open(os.path.join(WEB, "css", "toolbar.css"), encoding="utf-8").read()
EN = ["Decks", "Add", "Browse", "Stats", "Sync"]
SLATE = {"--kc-slate": "#2b313b", "--kc-slate-0": "#21252d", "--kc-slate-2": "#353c48", "--kc-slate-3": "#3d4552"}
SPINNER = "<img id=sync-spinner src='data:image/gif;base64,R0lGODlhAQABAAAAACw='>"


def page(usage="CPU 4% · 9%/h", status=False, theme="slate"):
    """The top bar's page as Anki and the kit build it (as t69_topbar)."""
    links = [f'<a class=hitem tabindex="-1" aria-label="{name}" id="{cmd}" href=# onclick="return false">{name}'
             f'{SPINNER if cmd == "sync" else ""}</a>' for cmd, name in zip(["decks", "add", "browse", "stats", "sync"], EN)]
    links.append('<a class=hitem tabindex="-1" aria-label="RWKV" id="rwkv" data-state=ready href=# onclick="return false">RWKV</a>')
    right = []
    if usage:
        right.append(f"<style>{assets.load('usage/readout.css')}</style><a id=kc-usage href=# role=button onclick=\"return false\">"
                     f"{readout.bar_html(usage)}</a>")
    if status:
        right.append(batteryicon.style() + batteryicon.group_html(batteryicon.clock_html("10:53") + batteryicon.net_html("wifi")
                                                                      + batteryicon.icon_html(0.30, 1, False, True)))
    tray = lambda items: "\n".join(f'<div class="tray-item">{i}</div>' for i in items)  # noqa: E731
    slate_js = ""
    if theme == "slate":
        sets = "".join(f"r.style.setProperty('{k}','{v}');" for k, v in SLATE.items())
        slate_js = f"<script>(function(){{var r=document.documentElement;{sets}r.classList.add('kc-slate');}})();</script>"
    return f"""<!doctype html><html class="{'night-mode' if theme == 'dark' else ''}"><head>
<style>{TOOLBAR_CSS}</style><style id="{webscripts.PHONE_CSS_ID}">{webscripts.PHONE_CSS}</style>
<style>html, body {{ font-family: -apple-system, system-ui, sans-serif; }}</style>
{barpages.head()}<style>:root {{ --kc-top-h: 36px; --kc-top-text: 14px; }}{topbar.css()}</style>
{assets.script("bars/topfit.js")}{assets.script("bars/synclink.js")}{barpages.style()}{slate_js}{touch.PAGE_CSS}{touch.BAR_CSS}</head>
<body class="isMac fancy"><div class="header">
  <div class="left-tray">{tray([topbar.MENU_BUTTON])}</div>
  <div class="toolbar">{chr(10).join(links)}</div>
  <div class="right-tray">{tray(right)}</div>
</div></body></html>"""


# At 85 % (the phone's interface size) the page is laid out 1/0.85 as wide as the view in points;
# in landscape Kioku pads each page by the safe area's sides (as t69_topbar)
SIZES = {"portrait": (462, 0.85), "landscape": (1002, 0.85)}
EDGES = '<style id="kioku-edges">html { padding-left: var(--kioku-safe-left, 59px); padding-right: var(--kioku-safe-right, 59px); }</style>'
COUNT_FITS = ("<script>(function(){window.kcFits=0;var raf=window.requestAnimationFrame.bind(window);"
              "window.requestAnimationFrame=function(cb){return raf(function(t){if(cb.name==='fit'){window.kcFits++;}cb(t);});};})();</script>")
BOXES = """() => {
  const r = (e) => { const b = e.getBoundingClientRect(); return [+b.left.toFixed(2), +b.width.toFixed(2)]; };
  const u = document.getElementById('kc-usage'), t = u && u.querySelector('.kc-u-text');
  return {usage: u ? r(u) : null, text: t ? r(t) : null, links: [...document.querySelectorAll('.toolbar .hitem')].map(r),
          bar: document.querySelector('.header').getBoundingClientRect().height};
}"""
MID = """() => {
  const txt = (e) => { const rg = document.createRange(); rg.selectNodeContents(e); const rs = [...rg.getClientRects()].filter(r => r.width);
    return (Math.min(...rs.map(r => r.top)) + Math.max(...rs.map(r => r.bottom))) / 2; };
  const hb = document.querySelector('.header').getBoundingClientRect(), mid = (hb.top + hb.bottom) / 2, out = {};
  const svg = document.querySelector('#kc-menu svg').getBoundingClientRect(); out.menu = (svg.top + svg.bottom) / 2 - mid;
  const u = document.querySelector('#kc-usage .kc-u-text'); if (u) { out.usage = +(txt(u) - mid).toFixed(2); }
  for (const id of ['rwkv', 'decks', 'kc-status']) { const e = document.getElementById(id); if (e) { out[id] = +(txt(e) - mid).toFixed(2); } }
  return out;
}"""


# Kioku's own, which writes the count (kioku/ankiwebsync.py), as the kit leaves it (topbar._count_alone)
with open(os.path.join(paths.APP, "app", "kioku", "ankiwebsync.py"), encoding="utf8") as f:
    BADGE_JS = re.search(r'_BADGE_JS = """(.*?)"""', f.read(), re.S).group(1)
_theirs = types.SimpleNamespace(_BADGE_JS=BADGE_JS)
sys.modules["kioku"].ankiwebsync = _theirs
topbar._count_alone()
del sys.modules["kioku"].ankiwebsync
check("Kioku's count without its arrow", _theirs._BADGE_JS != BADGE_JS and _theirs._BADGE_JS.count("replace('↓', '')") == 1)
BADGE_JS = _theirs._BADGE_JS
COUNTED = """() => { const s = document.getElementById('sync'), c = document.getElementById('kioku-media-count'), b = c.getBoundingClientRect(),
  l = s.getBoundingClientRect(), before = getComputedStyle(c, '::before'), spin = document.getElementById('sync-spinner');
  // what is drawn of a link: its word (a hidden Sync's too: its place)
  const ink = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); };
  const links = [...document.querySelectorAll('.toolbar .hitem')].filter(e => e.offsetWidth), i = links.indexOf(s), at = document.elementFromPoint((b.left + b.right) / 2, (b.top + b.bottom) / 2);
  return {text: c.textContent, symbol: [parseFloat(before.width), parseFloat(before.height)], turns: before.animationName,
    mask: (before.maskImage || before.webkitMaskImage || '').startsWith('url('), middle: (b.left + b.right) / 2 - (l.left + l.right) / 2,
    high: (b.top + b.bottom) / 2 - (l.top + l.bottom) / 2, old: getComputedStyle(spin).visibility, word: getComputedStyle(s).visibility,
    seen: getComputedStyle(c).visibility, gaps: [b.left - ink(links[i - 1]).right, links[i + 1] ? ink(links[i + 1]).left - b.right : 99],
    taps: at === s || s.contains(at)}; }"""


async def open_page(browser, html, size):
    width, zoom = SIZES[size]
    html = html.replace("<head>", f"<head><script>window.__kiokuZoom = {zoom};</script>", 1)
    if size == "landscape":
        html = html.replace("</head>", EDGES + "</head>", 1)
    ctx = await browser.new_context(viewport={"width": width, "height": 44}, screen={"width": 393, "height": 852},
                                    device_scale_factor=3 * zoom, has_touch=True)
    pg = await ctx.new_page()
    await pg.set_content(html)
    await pg.wait_for_timeout(300)
    return ctx, pg


async def pages(pushes):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        for size in ("portrait", "landscape"):
            wide = size == "landscape"
            # the readout's width and where its text starts, for each kind of figure
            boxes = []
            for usage in ("CPU 4% · 9%/h", "CPU 14% · 19%/h", "CPU 99% · 99%/h", "CPU – · –%/h", "CPU 7% · " + readout.CHARGING):
                ctx, pg = await open_page(browser, page(usage, wide), size)
                boxes.append(await pg.evaluate(BOXES))
                await ctx.close()
            widths = [b["usage"][1] for b in boxes]
            links = [b["links"][0][0] for b in boxes]
            starts = [b["text"][0] - b["usage"][0] for b in boxes]
            check(f"{size}: the readout as wide with one digit, two, a dash or the bolt; the links stay put",
                  max(widths) - min(widths) < 0.6 and max(links) - min(links) < 0.6, (widths, links))
            check(f"{size}: its text starts at its left edge (no room before it)", max(starts) - min(starts) < 0.6, starts)

            ctx, pg = await open_page(browser, page("CPU 4% · 9%/h", wide), size)
            gap = await pg.evaluate("""() => { const u = document.getElementById('kc-usage').querySelector('.kc-u-text'), w = u.querySelector('.kc-u-word');
              const rg = document.createRange(); rg.setStart(w.firstChild, 0); rg.setEnd(w.firstChild, 3); const word = rg.getBoundingClientRect();
              const rest = w.nextSibling; rg.setStart(rest, 0); rg.setEnd(rest, 1); const digit = rg.getBoundingClientRect();
              return [getComputedStyle(w).display, digit.left - word.right]; }""")
            room = await pg.evaluate("getComputedStyle(document.querySelector('#kc-usage .kc-u-room')).visibility")
            mids = await pg.evaluate(MID)
            await ctx.close()
            if gap[0] != "none":
                check(f"{size}: \"CPU 4%\" a space apart, not a space and a figure's width (-69)", 2 < gap[1] < 6, gap)
            check(f"{size}: the room under the text not drawn", room == "hidden", room)
            check(f"{size}: ☰, RWKV, the readout's text and the links on the bar's midline (±1 px)",
                  all(abs(v) <= 1 for v in mids.values()) and "usage" in mids, mids)

            # pushes: the script readout.push sends
            ctx, pg = await open_page(browser, page("CPU 4% · 9%/h", wide).replace("<head>", "<head>" + COUNT_FITS, 1), size)
            await pg.wait_for_timeout(600)
            n0 = await pg.evaluate("window.kcFits")
            for _ in range(5):
                for js in pushes:  # 4 % → 7 % and back: the same width
                    await pg.evaluate(js)
                    await pg.wait_for_timeout(40)
            await pg.wait_for_timeout(400)
            n1 = await pg.evaluate("window.kcFits")
            check(f"{size}: a push that keeps the readout's width fits nothing (-69: a fit, about ten layouts, each)",
                  n1 == n0, (n0, n1))
            wider = pushes[1].replace(assets.as_js(readout.bar_html("CPU 7% · 9%/h")), assets.as_js(readout.bar_html("CPU 112% · 19%/h")))
            assert wider != pushes[1]
            frames = await pg.evaluate("""(js) => new Promise(res => { const l = document.querySelector('.left-tray'), t = document.querySelector('.toolbar');
              const snap = () => [l.getBoundingClientRect().right, t.getBoundingClientRect().left];
              eval(js); const out = []; requestAnimationFrame(() => { out.push(snap()); requestAnimationFrame(() => { out.push(snap());
              requestAnimationFrame(() => { out.push(snap()); res(out); }); }); }); })""",
                                       wider)
            await pg.wait_for_timeout(500)
            n2 = await pg.evaluate("window.kcFits")
            check(f"{size}: a wider readout fitted once (-69: twice, the second for the fit's own result)",
                  n2 - n1 == 1, n2 - n1)
            check(f"{size}: ... in the script that writes it, before the frame is drawn", frames[0] == frames[-1], frames)
            await pg.set_viewport_size({"width": SIZES[size][0] - 24, "height": 44})
            await pg.wait_for_timeout(500)
            n3 = await pg.evaluate("window.kcFits")
            check(f"{size}: a resize fitted once (-69: twice)", n3 - n2 == 1, n3 - n2)
            await ctx.close()

            # Sync's spinner in the word's place
            for theme in ("light", "slate"):
                ctx, pg = await open_page(browser, page("CPU 4% · 9%/h" if theme == "slate" else "", wide, theme), size)
                before = await pg.evaluate(BOXES)
                colour = await pg.evaluate("getComputedStyle(document.getElementById('sync')).color")
                idle = await pg.evaluate("getComputedStyle(document.getElementById('sync-spinner')).position")
                check(f"{size}-{theme}: idle, the spinner stays in Sync's line (-71: out of it, an icon add-on's Sync sat low)",
                      idle == "static", idle)
                await pg.evaluate("document.getElementById('sync-spinner').classList.add('spin')")
                await pg.wait_for_timeout(450)  # (toolbar.css's width transition, 180 ms)
                during = await pg.evaluate(BOXES)
                spin = await pg.evaluate("""() => { const s = document.getElementById('sync-spinner').getBoundingClientRect(),
                  l = document.getElementById('sync').getBoundingClientRect(), c = getComputedStyle(document.getElementById('sync'));
                  return [s.left + s.width / 2 - (l.left + l.width / 2), s.top + s.height / 2 - (l.top + l.height / 2), s.width, c.visibility,
                          getComputedStyle(document.getElementById('sync-spinner')).visibility]; }""")
                # -98: Kioku's count of the media files, beside the symbol (up to -97 it covered it)
                counted = []
                for text in ("↓72", "↓1234"):
                    await pg.evaluate(BADGE_JS % json.dumps(text))
                    await pg.wait_for_timeout(120)
                    counted.append((await pg.evaluate(COUNTED), await pg.evaluate(BOXES)))
                await pg.evaluate(BADGE_JS % json.dumps(None))
                await pg.evaluate("document.getElementById('sync-spinner').classList.remove('spin')")
                await pg.wait_for_timeout(450)
                after = await pg.evaluate("getComputedStyle(document.getElementById('sync')).color")
                await ctx.close()
                moved = [(a, b) for a, b in zip(before["links"], during["links"]) if abs(a[0] - b[0]) > 0.3 or abs(a[1] - b[1]) > 0.3]
                check(f"{size}-{theme}: while Sync spins no link moves or widens (-69: every link moved 8 px)",
                      not moved and before["bar"] == during["bar"], (moved, before["bar"], during["bar"]))
                check(f"{size}-{theme}: the spinner in the word's place, centred, the word hidden",
                      abs(spin[0]) <= 1 and abs(spin[1]) <= 1.5 and spin[2] >= 15 and spin[3] == "hidden"
                      and spin[4] == "visible", spin)
                check(f"{size}-{theme}: the media count beside the turning symbol, together in the word's place, off its neighbours",
                      [c["text"] for c, _b in counted] == ["72", "1234"] and all(
                          c["symbol"][0] == 14 and c["turns"] == "spin" and c["mask"] and abs(c["middle"]) <= 1 and abs(c["high"]) <= 1.5
                          and c["old"] == "hidden" and c["word"] == "hidden" and c["seen"] == "visible" and c["gaps"][0] >= 0 and c["gaps"][1] >= 0
                          and c["taps"] for c, _b in counted), [c for c, _b in counted])
                check(f"{size}-{theme}: ... and no link moves for it",
                      all(b["links"] == before["links"] and b["bar"] == before["bar"] for _c, b in counted), (before, [b for _c, b in counted]))
                check(f"{size}-{theme}: the word back when it stops", after == colour, (after, colour))

            # -141: a theme's icons in the links' place, Sync's own gone while the symbol turns (the empty link sat 8 px low)
            ICON = '<svg class=icon width=15 height=15 style="vertical-align:-2px"><rect width=15 height=15 /></svg>'
            theirs = re.sub(r'(<a class=hitem[^>]*id="(?:decks|add|browse|stats|sync)"[^>]*>)\w+', r"\1" + ICON, page("", wide))
            theirs = theirs.replace("</head>", "<style>#sync:has(> .spin) > .icon { display: none; } #sync:has(> .spin) { top: 8px; }</style></head>", 1)
            ctx, pg = await open_page(browser, theirs, size)
            before = await pg.evaluate(BOXES)
            await pg.evaluate("window.kcSyncTurns && kcSyncTurns(true); document.getElementById('sync-spinner').classList.add('spin')")
            await pg.wait_for_timeout(450)
            during = await pg.evaluate(BOXES)
            off = await pg.evaluate("""() => { const mid = (e, a, b) => { const r = e.getBoundingClientRect(); return (r[a] + r[b]) / 2; },
              s = document.getElementById('sync-spinner'), i = document.querySelector('#stats .icon'), l = document.getElementById('sync');
              return [mid(s, 'top', 'bottom') - mid(i, 'top', 'bottom'), mid(s, 'left', 'right') - mid(l, 'left', 'right')]; }""")
            await pg.evaluate("window.kcSyncTurns && kcSyncTurns(false); document.getElementById('sync-spinner').classList.remove('spin')")
            await pg.wait_for_timeout(450)
            after = await pg.evaluate(BOXES)
            await ctx.close()
            check(f"{size}: with an add-on's icons the turning symbol is level with them, in the middle of its link",
                  abs(off[0]) <= 1.5 and abs(off[1]) <= 1, off)
            check(f"{size}: ... and no link moves, before, during or after", before == during == after, (before, during, after))

            # the bar's height: the same with the readout on or off and the time and battery
            heights = []
            for usage, status in (("", False), ("CPU 4% · 9%/h", False), ("CPU 4% · 9%/h", wide), ("", wide)):
                ctx, pg = await open_page(browser, page(usage, status), size)
                heights.append((await pg.evaluate(BOXES))["bar"])
                await ctx.close()
            check(f"{size}: the bar's height the same with the readout and the time and battery on or off",
                  len(set(heights)) == 1 and heights[0] >= 30, heights)
        await browser.close()


def battery_checks():
    import re

    def width(level):
        found = re.findall(r'<rect width="([0-9.]+)" height="13" fill="(?!currentColor" fill-opacity)', batteryicon.icon_html(level, 1, False, True))
        return float(found[-1]) if found else None

    widths = {level: width(level) for level in (0.0, 0.01, 0.05, 0.10, 0.20, 0.5, 1.0)}
    check("status: a low battery still shows a short bar in its colour (-69: a sliver under 15 %)",
          widths[0.0] == 0 and widths[0.01] == 4 and widths[0.05] == 4 and widths[0.10] == 4
          and widths[0.20] == 5 and widths[0.5] == 12.5 and widths[1.0] == 25, widths)


if __name__ == "__main__":
    monitor_checks()
    pushes = readout_checks()
    battery_checks()
    import subprocess

    ran = subprocess.run([sys.executable, os.path.abspath(__file__), "--qt"], capture_output=True, text=True, timeout=300)
    lines = [ln for ln in ran.stdout.splitlines() if ln.startswith(("ok   ", "FAIL "))]
    for ln in lines:
        print(ln)
        N[0] += 1
        if ln.startswith("FAIL"):
            FAILS.append(ln)
    check("the Qt checks ran", len(lines) >= 25, ran.stdout[-600:] + ran.stderr[-1500:])
    asyncio.run(pages(pushes))
    print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
    sys.exit(1 if FAILS else 0)
