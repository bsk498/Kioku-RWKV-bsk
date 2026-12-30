"""-69 review screen clean-up: the ⋯ menu's Auto Advance is a switch whether on or off
(the menu stays open), a switch flip doesn't restyle the open menu three times, the
⋯ menu shows no keyboard hints (it was wider than the screen), a kept menu loses last
time's height cap (☰ cut short in portrait after a landscape list), menus inside the
safe area, the bar's settings worked out once. Needs KIOKU_APP and KIOKU_REAL (ui39).

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t69_review.py
"""
import os
import sys
import types

sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ui39  # noqa: E402
import old84  # noqa: E402

old84.look("card_audio")

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.review import awake as screen_on, bottombar, moremenu  # noqa: E402
from kioku.custom.review import barsettings
from kioku.custom.ui import look, menupanel, menuplace, menus  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.qt import QMenu, QPoint, QRect, Qt  # noqa: E402
from aqt.reviewer import Reviewer  # noqa: E402
from aqt.utils import qtMenuShortcutWorkaround, tr  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

menus._wrap_menus()  # (main_window_did_init on the phone)
W, H = ui39.W, ui39.H
host = env.mw
host.flags = types.SimpleNamespace(all=lambda: [types.SimpleNamespace(label=n, index=i) for i, n in
                                                enumerate(("Red", "Orange", "Green", "Blue"), 1)])
host.state = "review"


def setting(**kw):
    custom.config.settings().update(kw)


class FakeReviewer:
    def __init__(self, auto=False):
        self.mw = host
        self.card = types.SimpleNamespace(user_flag=lambda: 0)
        self.auto_advance_enabled = auto
        self.ran = []

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return lambda *a, **k: self.ran.append(name)

    def _contextMenu(self):
        return Reviewer._contextMenu(self)

    def toggle_auto_advance(self):
        self.auto_advance_enabled = not self.auto_advance_enabled


def open_menu(r, at=QPoint(200, 300)):
    """As Reviewer.showContextMenu does it: Anki's rows, the hooks, Anki's keyboard hints, popup."""
    m = QMenu(host)
    Reviewer._addMenuItems(r, m, Reviewer._contextMenu(r))
    gui_hooks.reviewer_will_show_context_menu(r, m)
    qtMenuShortcutWorkaround(m)
    m.popup(at)
    QTest.qWait(menupanel.FADE_MS + 120)
    return m


def row(m, text):
    return next(a for a in m.actions() if a.text().split("\t")[0] == text)


def tap(m, action):
    QTest.mouseClick(m, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, m.actionGeometry(action).center())
    QTest.qWait(30)


class Restyles:
    """Counts the menu's style unpolishes (a restyle of the open menu)."""

    def __init__(self, menu):
        self.n = 0
        self.cls = cls = type(menu.style())
        self.orig = orig = cls.__dict__["unpolish"]

        def unpolish(style, *args):
            if args and args[0] is menu:
                self.n += 1
            return orig.__get__(style, cls)(*args)

        cls.unpolish = unpolish

    def stop(self):
        self.cls.unpolish = self.orig


AUTO = tr.actions_auto_advance()
setting(keep_toggles=True, more_condense=True, zoom_menu=True, keep_awake=False, awake_review=True)

# ---- Auto Advance: a switch, off or on --------------------------------------------------------------
for round_ in (True, False):
    tag = "round" if round_ else "plain"
    setting(round_menus=round_)
    r = FakeReviewer(auto=False)
    m = open_menu(r)
    a = row(m, AUTO)
    check(f"{tag}: Auto Advance off is a switch (unticked)", a.isCheckable() and not a.isChecked(),
          (a.isCheckable(), a.isChecked()))
    tap(m, a)
    check(f"{tag}: ... a tap turns it on and the menu stays open",
          r.auto_advance_enabled and m.isVisible() and a.isChecked(), (r.auto_advance_enabled, m.isVisible()))
    tap(m, a)
    check(f"{tag}: ... and off again, still open", not r.auto_advance_enabled and m.isVisible() and not a.isChecked())
    m.hide()
    r = FakeReviewer(auto=True)
    m = open_menu(r)
    a = row(m, AUTO)
    check(f"{tag}: Auto Advance on: ticked", a.isCheckable() and a.isChecked())
    tap(m, a)
    check(f"{tag}: ... a tap turns it off, menu open", not r.auto_advance_enabled and m.isVisible())
    m.hide()
setting(round_menus=True)

# ---- a switch flip: ticks at once, no restyle passes -------------------------------------------------
r = FakeReviewer()
m = open_menu(r)
awake = row(m, "Keep Screen On")
before = awake.isChecked()
count = Restyles(m)
geometry = m.geometry()
tap(m, awake)
check("Keep Screen On flips at once, menu open", awake.isChecked() != before and m.isVisible(),
      (before, awake.isChecked(), m.isVisible()))
check("... the tick is what's true now", awake.isChecked() == screen_on.wanted())
QTest.qWait(1300)
count.stop()
check("... the open menu isn't restyled afterwards (was 3 unpolish/polish passes)", count.n == 0, count.n)
check("... nor moved or resized", m.geometry() == geometry, (geometry, m.geometry()))
m.hide()
setting(keep_awake=False, awake_review=True)

# ---- no keyboard hints in the ⋯ menu ----------------------------------------------------------------
r = FakeReviewer()
m = open_menu(r, QPoint(W - 19, H - 60))  # the bar's ⋯ at the bottom right
a = row(m, AUTO)
check("⋯ rows show no keyboard hints", not any(x.isShortcutVisibleInContextMenu() for x in m.actions()),
      [x.text() for x in m.actions() if x.isShortcutVisibleInContextMenu()])
check("... the shortcut itself is kept (a keyboard still works)", not a.shortcut().isEmpty())
panel = m.geometry().adjusted(look.SHADOW, look.SHADOW, -look.SHADOW, -look.SHADOW)
check("... the panel clear of both screen edges", panel.left() >= 8 and panel.right() <= W - 9, panel)
m.hide()
other = QMenu(host)
x = other.addAction("Find")
x.setShortcut("Ctrl+F")
x.setShortcutVisibleInContextMenu(True)
other.popup(QPoint(40, 200))
QTest.qWait(50)
check("other menus keep theirs", x.isShortcutVisibleInContextMenu())
other.hide()

# ---- the Card list: still a list, Back to the menu ----------------------------------------------------
r = FakeReviewer()
m = open_menu(r)
check("Card ›, Note ›, Audio › folded", all(any(t == a.text() for a in m.actions())
                                             for t in ("Card\t›", "Note\t›", "Audio\t›")))
tap(m, row(m, "Card"))
QTest.qWait(120)
card = menus._open[0]
check("Card › opens as a list", card.isVisible() and not m.isVisible() and card.actions()[0].text() == "Card")
card.hide()
QTest.qWait(30)

# ---- a kept menu: no height cap from last time -------------------------------------------------------
real_safe = menuplace.safe_rect
menuplace.safe_rect = lambda: QRect(59, 0, W - 59 - 59, 300)  # short, like landscape
rows = [(f"Row {i}", lambda: None) for i in range(12)]
menus.show(host, rows, QPoint(80, 40))
QTest.qWait(100)
kept = menus._open[0]
capped = kept.maximumHeight()
check("a list taller than the safe area is capped to it", kept.height() <= 300 + 2 * look.SHADOW, kept.height())
kept.hide()
QTest.qWait(30)
menuplace.safe_rect = lambda: QRect(0, 59, W, H - 59 - 34)
menus.show(host, rows[:10], QPoint(20, 100))
QTest.qWait(100)
again = menus._open[0]
check("... the next list in that kept menu is its full height", again is kept
      and again.height() >= again.sizeHint().height(), (capped, again.height(), again.sizeHint().height()))
again.hide()

# ---- menus inside the safe area (-59) ----------------------------------------------------------------
safe = QRect(0, 59, W, H - 59 - 34)
menuplace.safe_rect = lambda: safe
r = FakeReviewer()
for where in (QPoint(W - 19, H - 50), QPoint(30, 20)):
    m = open_menu(r, where)
    QTest.qWait(30)
    panel = m.geometry().adjusted(look.SHADOW, look.SHADOW, -look.SHADOW, -look.SHADOW)
    check(f"⋯ menu opened at {where.x()},{where.y()}: panel inside the safe area", safe.contains(panel),
          (panel, safe))
    m.hide()
menuplace.safe_rect = real_safe

# ---- the Tools button's menu after the answer bar's ⋯ -------------------------------------------------
from aqt.qt import QApplication  # noqa: E402
from kioku.custom.input import gestures  # noqa: E402

host.undo = lambda: None
r = FakeReviewer()
gestures._tools_menu(r)
QTest.qWait(menupanel.FADE_MS + 60)
check("Tools button: its menu opens", QApplication.activePopupWidget() is not None)
QApplication.activePopupWidget().hide()
m = open_menu(r)  # the answer bar's ⋯ in between: frees the last ⋯ menu (the Tools one)
m.hide()
QTest.qWait(50)
try:
    gestures._tools_menu(r)
    QTest.qWait(menupanel.FADE_MS + 60)
    opened = QApplication.activePopupWidget() is not None
except RuntimeError as e:  # (up to -68: the freed menu, deleted again)
    opened = repr(e)
check("... and again after the answer bar's ⋯ was opened", opened is True, opened)
if opened is True:
    QApplication.activePopupWidget().hide()

# ---- the bar's page: its settings worked out once -----------------------------------------------------
calls = []
real_live = bottombar.live_settings


def counted():
    calls.append(1)
    return real_live()


bottombar.live_settings = counted
mw = types.SimpleNamespace(col=types.SimpleNamespace(conf={"timeLim": 0}))
rv = types.SimpleNamespace(mw=mw, card=None)
html = bottombar.bottom_html(rv)
bottombar.live_settings = real_live
check("bottom bar page: settings worked out once", len(calls) == 1 and "kcApply(" in html, len(calls))

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
