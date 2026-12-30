"""-72: a swipe to the right on a ☰ list goes back to the list before it (any menu
can be swiped back to the page before), and the deck list and the overview move up and
down only, never to the side.

With the fork's real aqt and PyQt6 (offscreen):  python3 t72.py
"""
import types

import paths

paths.fakes(real_aqt=True)
import anki.lang
anki.lang.set_lang("en_US")
import aqt
from aqt.qt import QApplication, QEvent, QMenu, QPoint, QPointF, QWidget, Qt
from aqt.qt import QMouseEvent
from PyQt6.QtTest import QTest

app = QApplication.instance() or QApplication([])
from kioku import custom
import kioku.custom.core.start  # noqa: E402
from kioku.custom.core import assets
from kioku.custom.ui import menus

aqt.mw = types.SimpleNamespace(pm=types.SimpleNamespace(meta={custom.config.KEY: {}}), state="deckBrowser", app=app, screen=lambda: None)
custom.core.start._backend_ready = True
FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
    print(("ok   " if ok else "FAIL ") + name + (f"  ({detail})" if detail and not ok else ""))


def settle():
    for _ in range(5):
        app.processEvents()
    QTest.qWait(menus.CLOSE_MS + 30)


menus._wrap_menus()
host = QWidget(); host.resize(393, 852); host.show()
ran = []


def make_menu(title, n):
    m = QMenu(title, host)
    for i in range(n):
        a = m.addAction(f"{title} {i}"); a.triggered.connect(lambda _=False, t=f"{title} {i}": ran.append(t))
    return m


file_, tools = make_menu("File", 4), make_menu("Tools", 30)
top = [("Phone Layout…", lambda: ran.append("layout")), None, file_.menuAction(), tools.menuAction()]
texts = lambda: [a.text() if not a.isSeparator() else "—" for a in menus._open[0].actions()]


def tap(text):
    a = next(a for a in menus._open[0].actions() if a.text() == text)
    menus._open[0].hide(); a.trigger(); settle()


def drag(dx, dy, x0=60, y0=60):
    m = menus._open[0]
    send = lambda kind, x, y, b: app.sendEvent(m, QMouseEvent(
        kind, QPointF(x, y), QPointF(m.mapToGlobal(QPoint(int(x), int(y)))),
        Qt.MouseButton.LeftButton, b, Qt.KeyboardModifier.NoModifier))
    held = Qt.MouseButton.LeftButton
    send(QEvent.Type.MouseButtonPress, x0, y0, held)
    for k in range(1, 9):
        send(QEvent.Type.MouseMove, x0 + dx * k / 8, y0 + dy * k / 8, held)
    send(QEvent.Type.MouseButtonRelease, x0 + dx, y0 + dy, Qt.MouseButton.NoButton)
    settle()


root = ["Phone Layout…", "—", "File\t›", "Tools\t›"]
menus.show(host, top, QPoint(6, 40)); settle()
check("☰ opens on its root list", texts() == root, texts())
ran.clear(); drag(90, 4)
menus.show(host, top, QPoint(6, 40)); settle()
check("a swipe on the root list does nothing (no list before it)", texts() == root and ran == [], (texts(), ran))

tap("File\t›")
check("File opens in place", texts()[0] == "File", texts())
ran.clear(); drag(90, 6)
check("a swipe right on File goes back to the root list", texts() == root and menus._open[0].isVisible(), texts())
check("the lift after the swipe picks no row", ran == [], ran)

tap("File\t›"); ran.clear(); drag(30, 2)
check("a short swipe (30 px) stays on File", texts()[0] == "File" and ran == [], (texts(), ran))
drag(10, 120)
check("a drag up and down stays on File", texts()[0] == "File", texts())
drag(-90, 0)
check("a swipe to the left stays on File", texts()[0] == "File", texts())

tap("File"); check("the File row (Back) still goes back", texts() == root, texts())
tap("Tools\t›"); ran.clear(); drag(100, 8)
check("a swipe right on a long list (Tools, 30 rows) goes back too", texts() == root and ran == [], (texts(), ran))

tap("File\t›"); tap("File 2")
check("a tap on a row still runs it", ran == ["File 2"], ran)

for name in ("decklist", "deckpage"):
    css = assets.load(f"decks/{name}.css")
    check(f"{name}: no sideways movement", "overflow-x: hidden" in css and "touch-action: pan-y" in css
          and "overscroll-behavior-x: none" in css)

print(f"t72: {N[0] - len(FAILS)} of {N[0]} checks pass")
if FAILS:
    raise SystemExit(1)
