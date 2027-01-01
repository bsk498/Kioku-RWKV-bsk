"""-145: what RWKV's own window does in build 128, as the kit shows it: a preference that its Setup page sets while Settings is
open, and the file that its Workload page keeps beside RWKV's state. (Both builds: the operation and the file are made here.)
"""
import os
import sys
import tempfile
import time
import types
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from undo130 import b, check, col, done, ended, gui_hooks, mw  # noqa: E402

from aqt.qt import QWidget  # noqa: E402

from kioku.custom.rwkv import rwkvnow  # noqa: E402

# --- a preference set elsewhere, with Settings open --------------------------------------------------------------------
prefs = b.open()
form = prefs.form
b.tap("Cards and Review")
ahead = b.row("Learn Ahead Limit").locator("input")
was, shown, box = form.lrnCutoff.value(), form.showEstimates.isChecked(), form.timeLimit.value()
form.timeLimit.setValue(box + 3)  # (changed here by hand, not saved yet)

theirs = col.get_preferences()
theirs.scheduling.learn_ahead_secs = (was + 7) * 60
theirs.reviewing.show_intervals_on_buttons = not shown
ended(col.set_preferences(theirs), QWidget())
b.settle()
check("set elsewhere, its row has it", form.lrnCutoff.value() == was + 7 and form.showEstimates.isChecked() is not shown,
      (was, form.lrnCutoff.value()), (shown, form.showEstimates.isChecked()))
check("... on the page too", str(was + 7) in ahead.input_value(), ahead.input_value())
check("... and one changed here keeps what it was given", form.timeLimit.value() == box + 3, form.timeLimit.value())

prefs.update_collection(lambda: None)  # (what closing does first)
b.settle()
now = col.get_preferences()
check("Settings closed: it is as it was set there", now.scheduling.learn_ahead_secs == (was + 7) * 60
      and now.reviewing.show_intervals_on_buttons is not shown, now.scheduling.learn_ahead_secs, now.reviewing.show_intervals_on_buttons)
check("... and what was changed here is saved", now.reviewing.time_limit_secs == (box + 3) * 60, now.reviewing.time_limit_secs)

# --- Last Saved --------------------------------------------------------------------------------------------------------
folder = Path(tempfile.mkdtemp())
hours = time.time() - 5 * 3600
for name in ("state-a.bin", "state-b.bin"):
    (folder / name).write_bytes(bytes(3_000_000))
    os.utime(folder / name, (hours, hours))
mw.rwkv_dashboard = types.SimpleNamespace(monitor=types.SimpleNamespace(folder=folder))
state = rwkvnow.saved()
check("RWKV's state: when it was saved, and its size", state == "5 h ago, 6 MB", state)
(folder / "forecast-replay-v1.bin").write_bytes(bytes(9_000_000))
check("a forecast that it keeps there isn't its state", rwkvnow.saved() == state, rwkvnow.saved())
done()
