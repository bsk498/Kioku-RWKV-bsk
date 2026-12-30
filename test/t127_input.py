"""-127, fingers (custom/input): what was mended there. Needs KIOKU_APP and KIOKU_REAL (ui39).

python3 t127_input.py
"""

import gc
import os
import pathlib
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, *more):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else more, flush=True)
    if not ok:
        FAILS.append(name)


env = ui39.Env()
from aqt.qt import QGuiApplication, QRect  # noqa: E402

import kioku.custom  # noqa: E402
from kioku.custom.core import state  # noqa: E402
from kioku.custom.input import landscape  # noqa: E402

KIT = pathlib.Path(kioku.custom.__file__).parent

# --- the phone turned, after Python's garbage collection has had a wrapper of the screen -----------------------------
widths = []
landscape._rotated = widths.append


def _lost():
    """What a logged error leaves behind: the screen in a ring of objects nothing else holds."""
    ring = [QGuiApplication.primaryScreen()]
    ring.append(ring)


landscape._start()
_lost()
gc.collect()
QGuiApplication.primaryScreen().geometryChanged.emit(QRect(0, 0, 852, 393))
check("a turn of the phone is still heard after a garbage collection", 852 in widths, widths)


def _fails(_rect):
    raise RuntimeError("not this one")


state._turned.insert(0, _fails)
QGuiApplication.primaryScreen().geometryChanged.emit(QRect(0, 0, 853, 393))
check("... by the others too when one of them fails", 853 in widths, widths)
listeners = [
    str(f.relative_to(KIT)) for f in sorted(KIT.rglob("*.py")) if "geometryChanged.connect" in f.read_text("utf-8")
]
check("... and by all of the kit in that one place", listeners == ["core/state.py"], listeners)

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)  # (no Qt teardown: the web engine can crash on the way out)
