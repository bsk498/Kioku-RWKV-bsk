"""-59: settings lists come back where they were left, the number pad stays
down until a number is tapped, the plain back chevron, Dark Mode from the
⋯ menu closes it first, the heatmap inset. Needs KIOKU_APP (ui39).

    python3 t59.py
"""
import os
import sys

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


from aqt.qt import QApplication, QMenu, QPushButton, QSpinBox, QWidget, QVBoxLayout  # noqa: E402
from kioku.custom.input import nopad  # noqa: E402
from kioku.custom.review import moremenu  # noqa: E402
from kioku.custom.system import heatmap  # noqa: E402
from kioku.custom.ui import barbuttons  # noqa: E402

env = ui39.Env(night=False)
prefs = env.preferences()
env.settle()
QTest.qWait(1500)
nav = prefs.kioku_nav
root = nav.root
bar = root.verticalScrollBar()
bar.setValue(min(60, bar.maximum()))
kept = bar.value()
check("root list scrolls (test is meaningful)", kept > 0, kept)
for title in ("Appearance", "Review", "Phone") * 2:
    nav.open_title(title)
    env.settle()
    bar.setValue(max(0, kept - 25))  # the drift a tap's drag left behind
    nav.back()
    env.settle()
    QTest.qWait(50)
check("root list back where it was left after 6 round trips", bar.value() == kept, (bar.value(), kept))

ph = prefs.kioku_phone
nav.open_title("Phone")
env.settle()
pb = ph.scroll.verticalScrollBar()
ph.go("Appearance")
env.settle()
nav.back()
env.settle()
check("Phone list back where it was left", pb.value() == 0, pb.value())

# number pad
host = QWidget()
lay = QVBoxLayout(host)
box = QSpinBox()
lay.addWidget(box)
host.show()
host.activateWindow()
QApplication.setActiveWindow(host) if hasattr(QApplication, "setActiveWindow") else None
env.settle()
nopad.install()
QApplication.instance().focusChanged.connect(nopad._focus_changed)
seen = []
QApplication.instance().focusChanged.connect(lambda o, n: seen.append(n))
box.setFocus()
env.settle()
if not seen:  # offscreen: the window isn't the active one, so no signal
    nopad._focus_changed(None, box)
    env.settle()
check("a number box given focus on its own lets it go (no pad)", not box.hasFocus() and not box.lineEdit().hasFocus(),
      (nopad.on("no_auto_pad"), QApplication.focusWidget()))

# chevron
b = QPushButton()
barbuttons.glass_back(b, False)
check("back is a plain chevron", b.property("kcChevronBack") is True and not b.property("kcGlass"))

# Dark Mode closes the menu
menu = QMenu()
awake = menu.addAction("Keep Screen On")
awake.setCheckable(True)
dark = menu.addAction("Dark Mode")
dark.setCheckable(True)
moremenu._keep_open(menu, awake, dark)
check("Dark Mode row marked to close the menu", getattr(dark, "_kc_closes", False) is True)
check("Keep Screen On still keeps it open", not getattr(awake, "_kc_closes", False))

check("heatmap inset like the deck card", ".rh-container" in heatmap.look() and "100% - 32px" in heatmap.look())

print(f"{N[0] - len(FAILS)}/{N[0]}")
sys.exit(1 if FAILS else 0)
