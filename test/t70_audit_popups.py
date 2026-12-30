"""-70 audit, pop-ups (alerts.py, ankiwindows.py, addonsui.py, menupanel.py, menus.py):
askUser's box freed once answered; a list opened from a menu's row (☰'s, Browse's ⋯), and
Back, in that menu's place; every prompt without the desktop's colon; an add-on
config with a deck's id gets its form, and the id typed into the JSON no longer reaches
Anki's error window; the symbol table's two dead rows gone; panels kept within a size;
an alert open during a theme change takes the new theme's text; windows left in Anki's
look (Check Database's text, Deck Options: Anki's web views, drawn here by Qt's) keep it
through a theme change, Statistics and Card Info (-124, t124.py) follow it; a card's buttons follow the card's width
after the phone turns. Needs KIOKU_APP and KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_audit_popups.py

It runs itself once more in landscape (852 x 393): tall menus inside the safe area, with
the offscreen screen's stand-in window frame off (iOS has none; with it a menu moved to
the top was pushed 2 px down, the "2 px into the home indicator" of -70's review).
"""
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import types

LAND = os.environ.get("T70A_LAND") == "1"
if LAND:
    _dump = json.dump

    def _no_frame(obj, f, *a, **k):  # (ui39 writes the offscreen screen's settings with json.dump)
        if isinstance(obj, dict) and "screens" in obj:
            obj = dict(obj, windowFrameMargins=False)
        return _dump(obj, f, *a, **k)

    json.dump = _no_frame
sys.argv = [sys.argv[0], os.environ.get("T70A_OUT") or tempfile.mkdtemp(prefix="t70a-"), "light", "none"]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui43  # noqa: E402  (the stand-in with Anki's windows and a collection; makes nothing with "none")

from aqt import gui_hooks  # noqa: E402
from aqt.qt import (QApplication, QDialog, QDialogButtonBox, QEvent, QLabel, QLineEdit, QMenu,  # noqa: E402
                    QMessageBox, QPoint, QPushButton, QRect, QSpinBox, QTimer, QWidget, Qt)

import kioku.custom as custom  # noqa: E402
import old84  # noqa: E402

old84.look("browse_list")
import kioku.windows as windows  # noqa: E402
from kioku.custom.ui import look, menupanel, menuplace, menus, symbols  # noqa: E402
from kioku.custom.windows import alertpanel, dimming, parts  # noqa: E402

env, mw, col = ui43.env, ui43.mw, ui43.mw.col
W, H = ui43.ui39.W, ui43.ui39.H
FAILS, N = [], [0]
S = look.SHADOW


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok " if ok else "FAIL ") + name + ("" if ok else f" {detail}"))
    if not ok:
        FAILS.append(name)


def pump(seconds=0.3):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


def tap(menu, action):
    """A finger's tap on a menu's row (Qt closes the menu, then the row runs)."""
    from aqt.qt import QMouseEvent, QPointF

    r = menu.actionGeometry(action)
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        down = kind == QEvent.Type.MouseButtonPress
        ev = QMouseEvent(kind, QPointF(r.center()), QPointF(menu.mapToGlobal(r.center())), Qt.MouseButton.LeftButton,
                         Qt.MouseButton.LeftButton if down else Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(menu, ev)


def panel(menu):
    return menu.geometry().adjusted(S, S, -S, -S)


def front():
    return [w for w in QApplication.topLevelWidgets()
            if isinstance(w, QDialog) and w.isVisible() and w.objectName() != "kcAlertScrim"]


def theme(night):
    env.theme(night)
    gui_hooks.theme_did_change()
    pump(0.4)


def kit_errors():
    return [ln for ln in ui43.ui39.LOG.getvalue().splitlines()
            if ln.startswith("ERROR kioku.custom.") and "toast" not in ln]


menus._wrap_menus()  # (what main_window_did_init does in the app)
mw._kc_menu = None  # (the stand-in answers any other name with a mock)
mw.toolbarWeb = None  # (slate looks for the top bar's parents: the stand-in's mock had no end)
mw.kioku_nav = None  # (else settings_ui gave the stand-in's main window Preferences' sheet at a theme change)
mw.web = mw.bottomWeb = types.SimpleNamespace(  # (tone.py's shade; cardedge.page_view, -87)
    eval=lambda js: None, page=lambda: types.SimpleNamespace(setBackgroundColor=lambda colour: None))
mw.setGeometry(0, 0, W, H)
mw.show()
pump()

if LAND:
    # --- tall menus in landscape: the panel inside the safe area ---------------------------------------------
    safe = QRect(59, 0, W - 2 * 59, H - 21)  # (the island's side, the home indicator; iOS's numbers)
    menuplace.safe_rect = lambda: safe
    out = []
    for n in (6, 9, 12, 20, 40):
        for y in (40, 100, 200):
            menus.show(mw, [(f"Row {i}", lambda: None) for i in range(n)], QPoint(120, y))
            pump(0.2)
            m = mw._kc_menu
            p = panel(m)
            if not (safe.contains(p) or (p.top() >= safe.top() and p.bottom() <= safe.bottom()
                                          and p.left() >= safe.left() and p.right() <= safe.right())):
                out.append((n, y, p.getRect()))
            m.hide()
            pump(0.05)
    check("landscape: menus of 6 to 40 rows, opened at any height, inside the safe area "
          "(not 2 px into the home indicator's margin)", not out, out)
    sys.stdout.flush()
    os._exit(0)

# --- askUser's alert freed once answered ---------------------------------------------------------------------
import aqt.utils as utils  # noqa: E402

fake_exec = QDialog.exec
_real = ui43._orig_exec
QDialog.exec = lambda self, *a, **k: _real(self, *a, **k)  # (a real one: askUser waits for the answer)


def answer(which):
    def tap_it():
        boxes = [b for b in QApplication.topLevelWidgets() if isinstance(b, QMessageBox) and b.isVisible()]
        if not boxes:
            QTimer.singleShot(50, tap_it)
            return
        boxes[-1].button(which).click()
    QTimer.singleShot(300, tap_it)


def boxes_on(parent):
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QApplication.processEvents()
    return [b for b in parent.findChildren(QMessageBox)]


before = len(boxes_on(mw))
got = []
for which in (QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes):
    answer(which)
    got.append(utils.askUser("Delete the note?", parent=mw))
    pump(0.2)
QDialog.exec = fake_exec
check("askUser: Yes, No, Yes answered as tapped", got == [True, False, True], got)
left = len(boxes_on(mw)) - before
check("askUser: no box left on the window after three questions (-69: one per question, kept)", left == 0, left)
pump(0.3)
check("askUser: no dimming left", dimming._scrim is None or not dimming._scrim.isVisible())

# --- lists opened from a menu's rows, and Back, in the menu's place --------------------------------------------
subs = []
for name, rows in (("&Edit", ["Undo", "Select All", "Select Notes", "Invert Selection", "Create Filtered Deck…"]),
                   ("&Notes", ["Add Tags…", "Remove Tags…", "Clear Unused Tags", "Toggle Mark", "Find and Replace…",
                               "Find Duplicates…", "Manage Note Types…"]),
                   ("&Tools", ["Study Deck…", "Create Filtered Deck…", "Check Database", "Check Media…"])):
    sub = QMenu(name, mw)
    for r in rows:
        sub.addAction(r)
    subs.append(sub)
tops = [s_.menuAction() for s_ in subs]


def now_open():
    return menus._open[0]


def round_trips(anchor, align_right, name):
    """The menu, its list, Back, twice: each panel's (left or right edge, top)."""
    menus.show(mw, tops, anchor, align_right=align_right)
    pump(0.3)
    seen = []
    for _ in range(2):
        m = now_open()
        seen.append(panel(m))
        tap(m, [a for a in m.actions() if a.text().startswith(name)][0])
        pump(0.3)
        m = now_open()
        seen.append(panel(m))
        back = [a for a in m.actions() if a.property("kcBack")]
        if not back:
            break
        tap(m, back[0])
        pump(0.3)
    seen.append(panel(now_open()))
    now_open().hide()
    pump(0.1)
    return [((r.right() if align_right else r.left()), r.top()) for r in seen]


at = round_trips(QPoint(8, 99), False, "Tools")  # (☰: under the bar's left end)
check("☰ › Tools, Back, Tools, Back: every panel where ☰'s was (-69: the list 20 points higher, ☰ back "
      "there, and 20 higher at each list and Back after, up to the island)", len(at) == 5 and len(set(at)) == 1, at)
at = round_trips(QPoint(W - 11, 100), True, "Edit")  # (Browse's ⋯: its panel's right edge under the button)
check("Browse's ⋯ › Edit, Back, twice: every panel's right edge and top where the ⋯ menu's were "
      "(-69: Edit's left edge at the button, pushed in by the screen's edge)", len(at) == 5 and len(set(at)) == 1, at)
menus.show(mw, [("Sort By", [("Due", lambda: None), ("Created", lambda: None)]), ("Close", lambda: None)],
           QPoint(W - 11, 100), align_right=True)
pump(0.3)
first = panel(now_open())
tap(now_open(), [a for a in now_open().actions() if a.text().startswith("Sort By")][0])
pump(0.3)
listed = panel(now_open())
check("a right-aligned menu's (text, [rows]) list: in its place too", listed.right() == first.right()
      and listed.top() == first.top(), (first.getRect(), listed.getRect()))
now_open().hide()
pump(0.1)
for s_ in subs:
    s_.deleteLater()

# --- prompts without the desktop's colon -------------------------------------------------------------------
for alerts_on in (True, False):
    custom.config.save({"ios_alerts": alerts_on})
    p = ui43.get_text()  # (Add Deck: "New deck name:")
    p.show()
    pump(0.3)
    kind = "an alert" if alerts_on else "a card (iOS 26 Alerts off)"
    check(f"Add Deck's prompt, as {kind}: \"New deck name\", no colon (-69: kept under the title)",
          p.qlabel.text() == "New deck name", p.qlabel.text())
    p.close()
    pump(0.2)
custom.config.save({"ios_alerts": True})
p = utils.GetTextDialog(mw, "New name:")
p.show()
pump(0.3)
check("a prompt without a title: \"New name\" as its title, as before", p.qlabel.text() == "New name"
      and p.qlabel.property(alertpanel.TITLED) is True, p.qlabel.text())
p.close()
pump(0.2)
p = utils.GetTextDialog(mw, "<b>Tag</b> to add:", title="Add Tags")
p.show()
pump(0.3)
check("a rich-text question left as Anki wrote it", p.qlabel.text() == "<b>Tag</b> to add:", p.qlabel.text())
p.close()
pump(0.2)

# --- an add-on's config with a deck's id -------------------------------------------------------------------
import aqt.addons  # noqa: E402
import aqt.forms  # noqa: E402

hooked = []
real_hook = sys.excepthook
sys.excepthook = lambda *a: hooked.append(a[1])  # (Anki's error window, in the app)


class _Mgr:
    def addonConfigHelp(self, addon):  # noqa: N802
        return ""

    def addon_meta(self, addon):
        return types.SimpleNamespace(human_name=lambda: "Deck Stats")

    def addonConfigDefaults(self, addon):  # noqa: N802
        return {}


class _Holder(QWidget):
    mgr = _Mgr()


holder = _Holder()
errors_before = len(kit_errors())
ed = aqt.addons.ConfigEditor(holder, "x", {"deck_id": 1612345678901, "show": True})
pump(0.4)
form = getattr(ed, "_kc_form", None)
fields = [e for e in form.page.scroll.findChildren(QLineEdit)] if form else []
check("config with a deck's id (1612345678901): the form, the id in a field (-69: OverflowError, no form)",
      form is not None and [f.text() for f in fields] == ["1612345678901"] and len(kit_errors()) == errors_before,
      ([f.text() for f in fields], kit_errors()[errors_before:]))
if fields:
    fields[0].setText("1612345678902")
    fields[0].editingFinished.emit()
    value = json.loads(ed.form.editor.toPlainText())["deck_id"]
    check("the id edited in its field: written to the JSON as a whole number", value == 1612345678902
          and isinstance(value, int), value)
    fields[0].setText("12a")
    fields[0].editingFinished.emit()
    check("not a number typed: the JSON keeps the last one", json.loads(ed.form.editor.toPlainText())["deck_id"]
          == 1612345678902)
ed.close()
pump(0.2)
ed = aqt.addons.ConfigEditor(holder, "x", {"deck_id": 1, "show": True})
pump(0.4)
spins = ed._kc_form.page.scroll.findChildren(QSpinBox) if getattr(ed, "_kc_form", None) else []
check("a small whole number keeps the − | + stepper", [s.value() for s in spins] == [1], [s.value() for s in spins])
ed._kc_show_json(True)
ed.form.editor.setPlainText('{"deck_id": 1612345678901, "show": true}')
seg = [b for b in ed.findChildren(QPushButton) if b.objectName() == "kcSegment" and b.text() == "Settings"]
if seg:
    seg[0].click()
    pump(0.3)
fields = ed._kc_form.page.scroll.findChildren(QLineEdit)
check("the id typed into the JSON, then Settings: the form shows it, nothing reaches Anki's error window "
      "(-69: OverflowError there)", seg and not hooked and [f.text() for f in fields] == ["1612345678901"],
      ([f"{type(e).__name__}: {e}" for e in hooked], [f.text() for f in fields]))
ed.close()
pump(0.2)
sys.excepthook = real_hook

# --- the symbol table: no dead rows ---------------------------------------------------------------------
table = symbols.table()
check("no \"A+ Larger Text\" / \"A− Smaller Text\" in the symbols' table (no row reads so: cardtext's "
      "rows carry their own)", "A+ Larger Text" not in table and "A− Smaller Text" not in table)
m = QMenu(mw)
menupanel.dress(m)
a = m.addAction("Larger Text")
a.setProperty("kcSymbol", "text.larger")
m.addAction("Dark Mode")
menupanel.mark_rows(m)
check("a row's own symbol kept, the table's still given (Dark Mode: moon)",
      a.property("kcSymbol") == "text.larger" and m.actions()[1].property("kcSymbol") == "moon",
      (a.property("kcSymbol"), m.actions()[1].property("kcSymbol")))
m.deleteLater()

# --- the panels kept: within a size, the most recent first to stay ---------------------------------------------
menupanel._panels.clear()
# (windows, points: ☰'s, a 14-row ⋯ menu's, lists', Browse's ⋯, alerts', choices')
sizes = [(307, 401), (288, 666), (288, 320), (316, 343), (310, 220), (350, 262), (288, 412), (310, 180),
         (330, 300), (288, 260)]
t0 = time.perf_counter()
menupanel.panel_pixmap(307, 401, False, 3.0)
build_ms = (time.perf_counter() - t0) * 1000
for night in (False, True):
    for w_, h_ in sizes:
        menupanel.panel_pixmap(w_, h_, night, 3.0)
old = sum(math.ceil(w_ * 3) * math.ceil(h_ * 3) * 4 for w_, h_ in sizes) * 2
check(f"panels at the phone's 3x within {menupanel.CACHE_BYTES / 1e6:.0f} MB "
      f"(these 20 kept whole up to -69: {old / 1e6:.0f} MB; ☰'s drawn in {build_ms:.1f} ms)",
      menupanel.cache_bytes() <= menupanel.CACHE_BYTES, menupanel.cache_bytes())
last = menupanel.panel_pixmap(288, 260, True, 3.0)
check("the most recent panel kept and used again", menupanel.panel_pixmap(288, 260, True, 3.0) is last)
hamburger = menupanel.panel_pixmap(307, 401, True, 3.0)  # (☰ again, in dark)
for w_, h_ in sizes[2:5]:
    menupanel.panel_pixmap(w_, h_, True, 3.0)
check("☰'s panel, used again, kept past the next ones", menupanel.panel_pixmap(307, 401, True, 3.0) is hamburger)
big = menupanel.panel_pixmap(1000, 1400, False, 3.0)  # (50 MB: past the bound alone)
check("a panel larger than the bound still kept (the one in use)", menupanel.panel_pixmap(1000, 1400, False, 3.0)
      is big and len(menupanel._panels) == 1, len(menupanel._panels))
menupanel._panels.clear()

# --- an alert on the screen while the theme changes --------------------------------------------------------------


def fg(w):
    w.ensurePolished()
    return w.palette().color(w.foregroundRole()).name()


box = utils.MessageBox("Sync complete.", parent=mw)  # (opens itself)
pump(0.5)
lab = box.findChild(QLabel, "qt_msgbox_label")
light_fg = fg(lab)
theme(True)
dark_fg = fg(lab)
check("an alert open as the theme turns dark: its text light on the dark panel (-69: black)",
      light_fg == "#000000" and dark_fg == "#ffffff" and box.styleSheet() == alertpanel.style_sheet(True),
      (light_fg, dark_fg))
theme(False)
check("and dark again to light: black text", fg(lab) == "#000000", fg(lab))
box.done(0)
pump(0.3)
own = utils.MessageBox("Choose a key", parent=mw)
pump(0.4)
mixed = "QLabel#kcMine { color: red; }\n" + alertpanel.style_sheet(False)
own.setStyleSheet(mixed)  # (gamepadlook.py's button picker: its own rules with the alert's)
theme(True)
check("an alert with a sheet of its own left as it is", own.styleSheet() == mixed)
own.done(0)
pump(0.3)
theme(False)

# --- windows left in Anki's look keep it through a theme change ----------------------------------------------------
utils.showText("Database rebuilt and optimized.\n" * 3, parent=mw, title="Check Database")
pump(0.6)
d = front()[-1]
plain = d.property(parts.DONE) is True and d.property(parts.PLAIN) is True and d.styleSheet() == ""
theme(True)
check("Check Database's text: Anki's look, kept as the theme turns dark (-69: the kit's sheet, its Close a "
      "44-point capsule)", plain and d.styleSheet() == "", (plain, len(d.styleSheet())))
d.close()
pump(0.3)
theme(False)
cs = ui43.custom_study()
cs.show()
pump(0.5)
sheet = cs.styleSheet()
theme(True)
check("a window in the kit's look (Custom Study) still takes the new theme", sheet and cs.styleSheet() != sheet
      and cs.property(parts.PLAIN) is None)
cs.close()
pump(0.3)
theme(False)

# --- Anki's web-view windows (Qt's web view here; WebKit's on the phone) --------------------------------------------
import aqt.browser.card_info  # noqa: E402
import aqt.deckoptions  # noqa: E402
import aqt.stats  # noqa: E402
from aqt.webview import AnkiWebView  # noqa: E402

makers = {
    "Statistics": lambda: aqt.stats.NewDeckStats(mw),
    "Card Info": lambda: aqt.browser.card_info.CardInfoDialog(mw, mw, col.get_card(col.find_cards("")[0]),
                                                              window_title="Card Info"),
    "Deck Options": lambda: aqt.deckoptions.DeckOptionsDialog(mw, col.decks.get(col.decks.all_names_and_ids()[0].id)),
}
for name, make in makers.items():
    errors_before = len(kit_errors())
    try:
        make()
    except Exception as e:
        check(f"{name}: opens", False, repr(e))
        continue
    pump(1.0)
    d = front()[-1]
    views = [v for v in d.findChildren(AnkiWebView) if v.isVisible()]
    bar = d.findChild(windows.TitleBar)
    bar_bottom = bar.mapTo(d, QPoint(0, bar.height())).y() if bar is not None and bar.isVisible() else None
    top = views[0].mapTo(d, QPoint(0, 0)).y() if views else None
    plain, before = name == "Deck Options", d.styleSheet()  # (-124: the other two in the page's colour, pagewindows.py)
    check(f"{name}: the whole screen, Kioku's title bar above the page, " + ("Anki's look (not a form)" if plain else "in the page's colour"),
          d.size().width() == W and d.size().height() == H and bar_bottom is not None and top is not None
          and top >= bar_bottom and d.property(parts.PLAIN) is (True if plain else None) and (before == "") == plain
          and (plain or "#f5f5f5" in before),
          (d.geometry().getRect(), bar_bottom, top, d.property(parts.PLAIN), len(before)))
    theme(True)
    check(f"{name}: " + ("still Anki's look" if plain else "the page's dark colour") + " after the theme turns dark (-69: the kit's sheet)",
          (d.styleSheet() == "" if plain else "#2c2c2c" in d.styleSheet() and "#f5f5f5" not in d.styleSheet())
          and len(kit_errors()) == errors_before, (len(d.styleSheet()), kit_errors()[errors_before:]))
    d.close()
    pump(0.4)
    theme(False)

# --- a card's buttons after the phone turns ------------------------------------------------------------------------
from aqt.operations.scheduling import reposition_new_cards_dialog  # noqa: E402

col.sched.reposition_defaults = lambda: types.SimpleNamespace(random=False, shift=False)
cids = list(col.find_cards("is:new"))[:3]
portrait_avail = windows._screen_available
land, port = QRect(0, 0, 852, 393), QRect(0, 0, 393, 852)
windows._screen_available = lambda: land
reposition_new_cards_dialog(parent=mw, card_ids=cids)
pump(0.6)
d = front()[-1]
bb = d.findChild(QDialogButtonBox)


def halves(d, bb):
    bs = [b for b in bb.buttons() if b.isVisible()]
    room = d.width() - 2 * 18
    return (len(bs) == 2 and bs[0].y() == bs[1].y() and abs(bs[0].width() - bs[1].width()) <= 1
            and abs(bs[0].width() + bs[1].width() - room) <= 16
            and all(b.mapTo(d, QPoint(b.width(), 0)).x() <= d.width() for b in bs)), [b.geometry().getRect() for b in bs]


ok, geo = halves(d, bb)
check("Reposition in landscape: Cancel and OK halves of the card", ok, (d.geometry().getRect(), geo))
windows._screen_available = lambda: port
windows._manager._available_changed(port)
pump(0.6)
ok, geo = halves(d, bb)
check("turned to portrait: halves of the narrower card, side by side (-69: 219 each, stacked at its left)",
      ok, (d.geometry().getRect(), geo))
d.reject()
pump(0.3)
windows._screen_available = portrait_avail
windows._manager._available_changed(QRect(0, 0, W, H))
pump(0.2)

check("no kit errors logged", not kit_errors(), kit_errors()[:4])

# --- the same in landscape -----------------------------------------------------------------------------------------
env_ = dict(os.environ, T70A_LAND="1", UI39_SCREEN="852x393", UI39_SAFE="0,21",
            TMPDIR=tempfile.mkdtemp(prefix="t70a-land-"))  # (its own screen file: no frame)
r = subprocess.run([sys.executable, os.path.abspath(__file__)], env=env_, capture_output=True, text=True, timeout=240)
lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("ok ", "FAIL "))]
for ln in lines:
    ok = ln.startswith("ok ")
    check(ln[3:] if ok else ln[5:], ok)
if not lines:
    check("landscape run", False, r.stdout[-800:] + r.stderr[-800:])

print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
