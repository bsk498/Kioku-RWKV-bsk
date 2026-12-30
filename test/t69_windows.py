"""-69 clean-up, pop-up and Anki windows: the iOS 26 alerts (alerts.py) with
long and changing texts, in landscape, tapped, over a rotation; the sync
window's height and width as Anki's updates change it; Anki's error pop-up;
the text prompt as an alert (prompts.py), one inset for all; Fields' right edge; an add-on's Config
form on a 393-point screen (addonsui). Needs KIOKU_APP and KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t69_windows.py

It runs itself once more in landscape (852 x 393) for the alerts' wrapping.
"""
import os
import subprocess
import sys
import time
import types

LAND = os.environ.get("T69W_LAND") == "1"
sys.argv = [sys.argv[0], os.environ.get("T69W_OUT", "/tmp/t69w"), "light", "none"]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from PyQt6.QtWidgets import QDialog  # noqa: E402

_EXEC = QDialog.__dict__["exec"]  # (ui43 makes exec() return at once; the boxes here block, as on the phone)
import ui43  # noqa: E402  (the stand-in with Anki's windows; makes nothing with "none")

QDialog.exec = _EXEC

import aqt  # noqa: E402
import aqt.utils as utils  # noqa: E402
from aqt.qt import (QApplication, QEvent, QLabel, QMessageBox, QPoint, QPushButton, QRect, Qt,  # noqa: E402
                    QTimer, QWidget)
from PyQt6.QtTest import QTest  # noqa: E402

from kioku.custom.ui import menupanel  # noqa: E402
from kioku.custom.windows import alertpanel, dimming, progressbox  # noqa: E402

env = ui43.env
W, H = ui43.ui39.W, ui43.ui39.H

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def pump(seconds=0.3):
    env.settle(4)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


def on_screen(r):
    return r.left() >= 0 and r.top() >= 0 and r.right() < W and r.bottom() < H


def modal_box():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QMessageBox) and w.isVisible():
            return w
    return None


def text_label(box):
    return box.findChild(QLabel, "qt_msgbox_label")


def visible_buttons(w):
    return [b for b in w.findChildren(QPushButton) if b.isVisible()]


def insets(w, buttons):
    """The panel's edge to its buttons: (left, right, bottom)."""
    left = min(b.mapTo(w, QPoint(0, 0)).x() for b in buttons)
    right = max(b.mapTo(w, QPoint(b.width(), 0)).x() for b in buttons)
    bottom = max(b.mapTo(w, QPoint(0, b.height())).y() for b in buttons)
    edge = alertpanel.SHADOW
    return (left - edge, w.width() - edge - right, w.height() - edge - bottom)


LONG = "The following error occurred:\n" + "Traceback (most recent call last): file x line 1 in y " * 30 + "\nend"
TWO_LINES = "Sync complete. 12 cards were updated on AnkiWeb and 3 notes were added."
seen = {}


def during(name, probe, ms=200):
    """probe(box) while the next message box is up, then close it."""
    def run():
        box = modal_box()
        if box is None:
            seen[name] = None
            return
        try:
            seen[name] = probe(box)
        except Exception as e:  # noqa: BLE001
            seen[name] = e
        box.done(0)
    QTimer.singleShot(ms, run)


def box_state(box):
    label = text_label(box)
    fm = label.fontMetrics()
    return dict(geo=box.geometry(), wrap=label.wordWrap(), label_h=label.height(), line=fm.lineSpacing(),
                buttons=[b.mapToGlobal(QPoint(0, 0)).y() + b.height() for b in visible_buttons(box)],
                size=box.size())


if LAND:
    # --- landscape (and an iPad): QMessageBox's own sizing unwrapped the text there
    during("land", box_state)
    utils.showInfo(TWO_LINES, parent=env.mw)
    st = seen.get("land") or {}
    check("landscape: the text wraps in the panel", st.get("wrap") and st.get("label_h", 0) >= 2 * st.get("line", 99),
          st)
    check("landscape: the alert's width", st and st["geo"].width() == alertpanel.panel_width(W) + 2 * alertpanel.SHADOW,
          st.get("geo"))
    during("land-long", box_state)
    utils.showWarning(LONG, parent=env.mw)
    st = seen.get("land-long") or {}
    check("landscape: a long text's box on the screen, OK too", st and on_screen(st["geo"])
          and all(y <= H for y in st["buttons"]), st)
    print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
    sys.exit(1 if FAILS else 0)

# --- message boxes: a long text, a changed text, Qt's later layout requests -------------------------
during("long", box_state)
utils.showWarning(LONG, parent=env.mw)
st = seen.get("long") or {}
check("long text: the box stays on the screen", st and on_screen(st["geo"]), st.get("geo"))
check("long text: OK on the screen", st and st["buttons"] and all(y <= H for y in st["buttons"]), st)
check("long text: cut on a whole line", st and st["label_h"] % st["line"] == 0, st)


def grow(box):
    before = box.size()
    box.setText(TWO_LINES + "\n\n" + TWO_LINES + "\n\n" + TWO_LINES)
    pump(0.15)
    after = box.size()
    label = text_label(box)
    return dict(before=before, after=after, wrap=label.wordWrap(), fits=label.heightForWidth(label.width())
                <= label.height() + 1, geo=box.geometry())


during("grow", grow)
utils.showInfo("Short.", parent=env.mw)
st = seen.get("grow") or {}
check("a text changed while shown: the box grows to it", isinstance(st, dict) and st["after"].height() >
      st["before"].height() and st["fits"] and st["wrap"], st)
check("... at the alert's width, centred", isinstance(st, dict) and st["after"].width() ==
      alertpanel.panel_width(W) + 2 * alertpanel.SHADOW and abs(st["geo"].center().x() - W // 2) <= 2, st)


def requested(box):
    size = box.size()
    QApplication.postEvent(box, QEvent(QEvent.Type.LayoutRequest))
    pump(0.1)
    return dict(before=size, after=box.size())


during("request", requested)
utils.showInfo(TWO_LINES, parent=env.mw)
st = seen.get("request") or {}
check("Qt's later layout request leaves the fit alone", isinstance(st, dict) and st["before"] == st["after"], st)


def tapped(box):
    yes = [b for b in visible_buttons(box) if b.text() == "Yes"]
    no = [b for b in visible_buttons(box) if b.text() == "No"]
    if not yes or not no:
        return dict(texts=[b.text() for b in visible_buttons(box)])
    QTest.mousePress(yes[0], Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    state = dict(no_default=no[0].isDefault(), yes_default=yes[0].isDefault(),
                 texts=[b.text() for b in visible_buttons(box)], insets=insets(box, visible_buttons(box)))
    QTest.mouseRelease(yes[0], Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    return state


def tap_then_close():
    box = modal_box()
    seen["tap"] = tapped(box) if box is not None else {}
    box = modal_box()
    if box is not None:  # (not answered by the tap: the test goes on)
        box.done(0)


QTimer.singleShot(200, tap_then_close)
answer = utils.askUser("Delete 3 notes?", parent=env.mw, defaultno=True)
st = seen.get("tap") or {}
check("buttons without the desktop's &-shortcut", st.get("texts") and not any("&" in t for t in st["texts"]), st)
check("a tap keeps the blue button where it was (no swap while held)", st.get("no_default") is True
      and st.get("yes_default") is False, st)
check("... and the tap answers", answer is True, answer)
box_insets = st.get("insets")

# --- iOS's see-through layer, once per alert (menupanel.clear_layer) ----------------------------------
cleared = []
orig_clear = menupanel.clear_layer
menupanel.clear_layer = lambda w: cleared.append(w)
during("clear", lambda box: box)
utils.showInfo("Done.", parent=env.mw)
menupanel.clear_layer = orig_clear
check("an alert's layer is made see-through at its show", seen.get("clear") is not None
      and any(w is seen["clear"] for w in cleared), len(cleared))

# --- Anki's error pop-up (aqt.errors) ------------------------------------------------------------------
import aqt.errors as errors  # noqa: E402

check("aqt.errors makes the alert box", errors.QMessageBox is utils.QMessageBox)
mbox = errors._init_message_box("Anki encountered a problem.", "trace")
mbox.show()
pump(0.3)
check("the error pop-up is an alert", bool(mbox.property(alertpanel.ALERT)) and on_screen(mbox.geometry()),
      (mbox.property(alertpanel.ALERT), mbox.geometry()))
mbox.close()
pump(0.3)

# --- the sync window: height and width follow Anki's updates --------------------------------------------
from aqt.progress import ProgressBarUpdate, ProgressDialog  # noqa: E402

d = ProgressDialog(env.mw)
d.form.progressBar.setMinimum(0)
d.form.progressBar.setMaximum(100)
d.form.progressBar.setValue(30)
d.form.label.setText("Uploaded 1.2 MB of 3.0 MB")
d.setWindowTitle("Uploading")
d.setWindowModality(Qt.WindowModality.ApplicationModal)
d.setMinimumWidth(520)
d.show()
pump(0.4)
h1 = d.height()


def cancel_inside():
    c = d._kc_alert.cancel
    return c.mapTo(d, QPoint(0, c.height())).y() <= d.height() - alertpanel.SHADOW


d.form.label.setText("Optimizing presets: 3/10 (30%) | elapsed: 1m 02s | remaining: 2m 40s")
pump(0.3)
check("a longer label: the window grows to it", d.height() > h1, (h1, d.height()))
check("... Cancel stays inside the panel", cancel_inside(), (d.height(), d._kc_alert.cancel.geometry()))
d.set_details_text("[DONE] Default - 12s (1234 reviews, long-term: 1000, same-day: 234)\n[DONE] Latin - 40s")
pump(0.3)
width = alertpanel.panel_width(W) + 2 * alertpanel.SHADOW
check("Anki's log box: the window keeps the alert's width, on the screen", d.width() == width
      and on_screen(d.geometry()), d.geometry())
d.set_multi_progress_bars([ProgressBarUpdate("Animal Biology Lectures (40000 reviews)", 3, 10),
                           ProgressBarUpdate("Skills (2000 reviews)", 1, 4)])
pump(0.3)
check("bars: on the screen, Cancel inside", on_screen(d.geometry()) and cancel_inside(), d.geometry())
d.set_multi_progress_bars([])  # (Anki's adjustSize)
d.set_details_text(None)
pump(0.3)
check("bars gone: back to the alert's width, centred", d.width() == width
      and abs(d.geometry().center().x() - W // 2) <= 2, d.geometry())
check("the dimming is up for it", dimming._scrim is not None and dimming._scrim.isVisible())
sync_insets = insets(d, [d._kc_alert.cancel])

# a rotation: the dimming follows the screen (Kioku leaves tool windows alone)
s = dimming._scrim
s.setGeometry(QRect(0, 0, 100, 100))
QApplication.primaryScreen().geometryChanged.emit(QApplication.primaryScreen().geometry())
pump(0.05)
check("the dimming covers the screen after a screen change", s.geometry() == QApplication.primaryScreen().geometry(), s.geometry())
d.cancel()
pump(0.5)
check("no dimming left", not s.isVisible())

# --- the text prompt (Add Deck, Rename Deck): an alert as the others, its type, two equal buttons ------------
p = ui43.get_text()
p.setWindowModality(Qt.WindowModality.WindowModal)  # (as getText shows it)
p.show()
env.settle(10)
pump(0.3)
q = p.qlabel
check("prompt: an iOS alert (rounded panel, not the square card)", bool(p.property(alertpanel.ALERT)), p.property(alertpanel.ALERT))
check("prompt: the alert's width, centred", p.width() == alertpanel.panel_width(W) + 2 * alertpanel.SHADOW
      and abs(p.geometry().center().x() - W // 2) <= 2, p.geometry())
check("prompt: the screen dims behind it", dimming._scrim is not None and dimming._scrim.isVisible())
prompt_insets = insets(p, [b for b in p.findChildren(QPushButton) if b.isVisible()])
check("the same insets in every alert (message, sync, prompt)", box_insets == sync_insets == prompt_insets
      and box_insets[0] == box_insets[1] == box_insets[2] == alertpanel.PAD, (box_insets, sync_insets, prompt_insets))
p.l.setFocus()
cancel = [b for b in p.findChildren(QPushButton) if b.isVisible() and b.text() == "Cancel"]
if cancel:
    QTest.mousePress(cancel[0], Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    held = dict(focus=QApplication.focusWidget() is p.l, default=cancel[0].isDefault())
    QTest.mouseRelease(cancel[0], Qt.MouseButton.LeftButton, pos=QPoint(10, 300))  # (released off it)
else:
    held = {}
check("prompt: a tap on Cancel leaves the field focused and Cancel grey", held.get("focus") is True
      and held.get("default") is False, held)
check("prompt: the question in 15-point type (not the desktop's 9)", q.font().pixelSize() == 15,
      (q.font().pixelSize(), q.font().pointSizeF()))
check("prompt: the field at its iOS height", p.l.height() == 40, p.l.height())
bs = [b for b in p.findChildren(QPushButton) if b.isVisible()]
check("prompt: two equal buttons, side by side", len(bs) == 2 and bs[0].width() == bs[1].width()
      and bs[0].y() == bs[1].y() and bs[0].width() > 120, [b.geometry() for b in bs])
check("prompt: on the screen", on_screen(p.geometry()), p.geometry())
p.close()
env.settle()
pump(0.4)
check("prompt closed: no dimming left", not dimming._scrim.isVisible())
p = utils.GetTextDialog(env.mw, "New name:")  # (Anki's title "Anki": none shown)
p.show()
env.settle(10)
f = p.qlabel.font()
check("prompt without a title: its short question in the title's type, no colon", f.pixelSize() == 17
      and f.bold() and p.qlabel.text() == "New name", (f.pixelSize(), f.bold(), p.qlabel.text()))
p.close()
env.settle()
import kioku.custom as custom  # noqa: E402

custom.config.save({"ios_alerts": False})
p = ui43.get_text()
p.show()
env.settle(10)
check("iOS 26 Alerts off: the prompt is Kioku's card again", not p.property(alertpanel.ALERT)
      and p.width() > alertpanel.panel_width(W) + 2 * alertpanel.SHADOW, (p.property(alertpanel.ALERT), p.geometry()))
p.close()
env.settle()
custom.config.save({"ios_alerts": True})

# --- Fields: the list's right edge with the cards under it ------------------------------------------------
QDialog.exec = lambda self: (self.show(), 0)[1]  # (FieldDialog runs exec() in its __init__)
fd = ui43.fields()
QDialog.exec = _EXEC
fd.show()
env.settle(10)
lst = fd.form.fieldList
right = lst.mapTo(fd, QPoint(lst.width(), 0)).x()
cards = [c for c in fd.findChildren(QWidget, "kcCard") if c.isVisible()]
edges = {c.mapTo(fd, QPoint(c.width(), 0)).x() for c in cards}
check("Fields: the list ends where the cards do", cards and edges == {right}, (right, edges))
fd.close()
env.settle()

# --- an add-on's Config form on a 393-point screen: nothing past the edge ----------------------------------
import aqt.addons  # noqa: E402
import aqt.forms  # noqa: E402

aqt.forms.addonconf  # (loads the form; its web view is stubbed next)
ui43.ui39.stub_web_views()


class _Mgr:
    def addonConfigHelp(self, addon):  # noqa: N802
        return ""

    def addon_meta(self, addon):
        return types.SimpleNamespace(human_name=lambda: "rt_rwkv — Remaining Time")

    def addonConfigDefaults(self, addon):  # noqa: N802
        return {}


class _Holder(QWidget):
    mgr = _Mgr()


holder = _Holder()
conf = {"show_panel": True, "panel_opacity": 0.85, "refresh_seconds": 30, "label": "Time left",
        "colors": {"good": "#34c759", "late": "#ff383c", "dim": False}}
ed = aqt.addons.ConfigEditor(holder, "rt_rwkv", conf)
env.settle(10)
wide = [(type(w).__name__, w.objectName(), w.width()) for w in ed.findChildren(QWidget)
        if w.isVisible() and w.mapTo(ed, QPoint(w.width(), 0)).x() > ed.width() + 1]
check("Config form: no row past the screen's edge", getattr(ed, "_kc_form", None) is not None and not wide,
      wide[:4])


def box_buttons(w):
    return [b for b in w.findChildren(QPushButton) if b.isVisible()
            and b.parent().metaObject().className() == "QDialogButtonBox"]


config_box = ed.form.buttonBox
if config_box.orientation() != Qt.Orientation.Vertical:  # (Kioku stacks them where they don't fit a row, as with the iPhone's font)
    config_box.setOrientation(Qt.Orientation.Vertical)
    from kioku.custom.windows import addonconfig

    addonconfig.fill_buttons(config_box)
    env.settle(10)
spans = [(b.mapTo(ed, QPoint(0, 0)).x(), ed.width() - b.mapTo(ed, QPoint(b.width(), 0)).x()) for b in box_buttons(ed)]
check("Config: Save, Cancel and Restore Defaults across the page (16 a side, not 149 wide at the left)",
      len(spans) == 3 and all(sp == (16, 16) for sp in spans), spans)
ed.close()
env.settle()

# --- a card (Reposition): equal buttons, the grey capsule seen when focused -------------------------------
rp = ui43.reposition()
rp.show()
env.settle(10)
bs = box_buttons(rp)
check("card: Cancel and OK equal halves, side by side", len(bs) == 2 and bs[0].width() == bs[1].width()
      and bs[0].y() == bs[1].y() and bs[0].width() > 140, [(b.text(), b.geometry()) for b in bs])
cancel = [b for b in bs if b.text() == "Cancel"]
if cancel:
    cancel[0].setFocus()
    env.settle(2)
    img = rp.grab().toImage()
    at = cancel[0].mapTo(rp, QPoint(6, cancel[0].height() // 2))
    gap = cancel[0].mapTo(rp, QPoint(cancel[0].width() + 4, cancel[0].height() // 2))  # (between the two)
    fill, page = img.pixelColor(at).name(), img.pixelColor(gap).name()
else:
    fill = page = None
check("card: focused Cancel keeps its grey capsule (not plain text on the page)", fill is not None and fill != page,
      (fill, page))
rp.close()
env.settle()

# --- review of -69: the dimming's fades reuse one animation; a progress window whose dress fails stays
# Anki's (no see-through window, no tick failing 12 times a second); the tick slows while Kioku is away
from aqt.qt import QVariantAnimation  # noqa: E402

counts = []
for i in range(4):
    during(f"many-{i}", lambda box: True)
    utils.showInfo(f"Message {i}", parent=env.mw)
    pump(0.35)
    counts.append(len(dimming._scrim.findChildren(QVariantAnimation)) if dimming._scrim is not None else None)
check("the dimming: one animation however many alerts (none left behind)", counts and set(counts) == {1}, counts)

from aqt.progress import ProgressDialog  # noqa: E402

errors = []
old_hook = sys.excepthook
sys.excepthook = lambda *a: errors.append(a[1])
real_dress = progressbox.ProgressAlert.__init__


def _broken(self, w):
    raise AttributeError("form.verticalLayout")


progressbox.ProgressAlert.__init__ = _broken
try:
    pw = ProgressDialog(env.mw)
    pw.setWindowModality(Qt.WindowModality.ApplicationModal)
    pw.show()
    pump(0.6)
    check("a failed dress: Anki's own window (not see-through, no alert filter)",
          pw.property(alertpanel.ALERT) is False and not pw.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
          and getattr(pw, "_kc_alert", None) is None,
          (pw.property(alertpanel.ALERT), pw.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)))
    check("a failed dress: no errors from a tick", not errors, errors[:2])
    pw.hide()
    pump(0.2)
finally:
    progressbox.ProgressAlert.__init__ = real_dress
    sys.excepthook = old_hook

pw = ProgressDialog(env.mw)
pw.setWindowModality(Qt.WindowModality.ApplicationModal)
pw.show()
pump(0.3)
ticker = getattr(pw, "_kc_alert", None)
if ticker is not None:
    from aqt.qt import QGuiApplication

    real_state = QGuiApplication.applicationState
    QGuiApplication.applicationState = staticmethod(lambda: Qt.ApplicationState.ApplicationSuspended)
    try:
        ticker.tick()
        away = ticker.timer.interval()
    finally:
        QGuiApplication.applicationState = real_state
    ticker.tick()
    back = ticker.timer.interval()
    check("progress tick: once a second while Kioku is away, 12 a second when back",
          away == progressbox.AWAY_TICK_MS and back == progressbox.TICK_MS, (away, back))
else:
    check("progress window dressed as an alert", False)
pw.hide()
pump(0.2)

# --- landscape, in a run of its own ---------------------------------------------------------------------
envs = dict(os.environ, T69W_LAND="1", UI39_SCREEN="852x393", UI39_SAFE="0,21")
r = subprocess.run([sys.executable, os.path.abspath(__file__)], env=envs, capture_output=True, text=True,
                   timeout=240)
lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("ok ", "FAIL "))]
for ln in lines:
    print(ln)
    N[0] += 1
    if ln.startswith("FAIL"):
        FAILS.append(ln)
check("landscape run finished", r.returncode in (0, 1) and len(lines) >= 3, r.stdout[-400:] + r.stderr[-400:])

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
