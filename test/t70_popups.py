"""-70 review, pop-ups and Anki's own windows (menus.py, menupanel.py, alerts.py,
ankiwindows.py): menus without the desktop's underlined shortcut letters and with a
deck's "&" kept; a kept menu restyled only when its rows' kind changes and its swipe
filter standing aside for a short list; a deck's gear opening its RWKV list in place
(and back), the gear menu before freed; one fade animation per menu; the sync
window's spinner repainting its own box only; Browse's rows in 15 px from the start and its
columns across the table; Reposition, Reset and the AnkiWeb sign-in
as rounded cards in the middle of the dimmed screen (the sign-in headed by its title,
its address shown whole), square again with the setting off; dead names gone. Needs
KIOKU_APP and KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_popups.py

It runs itself once more in landscape (852 x 393) for the cards (there nearly as tall as the screen).
"""
import os
import statistics
import subprocess
import sys
import time
import types

LAND = os.environ.get("T70P_LAND") == "1"
sys.argv = [sys.argv[0], os.environ.get("T70P_OUT", "/tmp/t70p"), "light", "none"]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui43  # noqa: E402  (the stand-in with Anki's windows and a collection; makes nothing with "none")

import aqt  # noqa: E402
from aqt.qt import (QAction, QApplication, QDialog, QEvent, QLabel, QLineEdit, QMenu, QObject, QPoint,  # noqa: E402
                    QTextEdit, QVariantAnimation, QVBoxLayout, QDialogButtonBox, Qt)
from PyQt6 import sip  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

import kioku.custom as custom  # noqa: E402
import old84  # noqa: E402

old84.look("browse_list")
import kioku.windows as windows  # noqa: E402
from kioku.custom.ui import look, menus  # noqa: E402
from kioku.custom.windows import ankiwindows, browsewindow, dimming, parts, progressbox  # noqa: E402

env, mw, col = ui43.env, ui43.mw, ui43.mw.col
W, H = ui43.ui39.W, ui43.ui39.H
FAILS, N = [], [0]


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


def shown_menus():
    return [w for w in QApplication.topLevelWidgets() if isinstance(w, QMenu) and w.isVisible()]


def close_menus():
    for m in shown_menus():
        m.hide()
    pump(0.1)


def tap(menu, action):
    """A finger's tap on a menu's row (Qt closes the menu, then the row runs)."""
    from aqt.qt import QMouseEvent, QPointF

    r = menu.actionGeometry(action)
    for kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
        down = kind == QEvent.Type.MouseButtonPress
        ev = QMouseEvent(kind, QPointF(r.center()), QPointF(menu.mapToGlobal(r.center())), Qt.MouseButton.LeftButton,
                         Qt.MouseButton.LeftButton if down else Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(menu, ev)


def visible_dialog():
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QDialog) and w.isVisible() and w.objectName() != "kcAlertScrim":
            return w
    return None


menus._wrap_menus()  # (what main_window_did_init does in the app)
mw._kc_menu = None  # (the stand-in answers any other name with a mock)
mw.setGeometry(0, 0, W, H)
mw.show()
pump()

if not LAND:
    # --- menus: shortcut letters, a deck's "&" ----------------------------------------------------------
    check("no shortcut letter: &Import… reads Import…", menus._no_mnemonic("&Import…") == "Import…")
    check("a literal && stays one &", menus._no_mnemonic("Q&&A") == "Q&&A")
    stand = [QAction("&Import…", mw), QAction("E&xport…", mw)]
    menus.show(mw, stand, QPoint(20, 100), back=lambda: None, title="&File")
    pump()
    menu = mw._kc_menu
    texts = [a.text() for a in menu.actions() if not a.isSeparator()]
    check("☰ › File: rows and title without a shortcut letter",
          texts[:3] == ["File", "Import…", "Export…"], texts)
    close_menus()
    hit = []
    menus.show(mw, [("Pharm & Micro", lambda: hit.append(1), True), ("Cardiology", lambda: None, False)],
               QPoint(20, 100))
    pump()
    texts = [a.text() for a in mw._kc_menu.actions()]
    check("a choice's deck named with & keeps it (Qt shows && as &)", texts[0] == "Pharm && Micro", texts)
    close_menus()

    # --- a kept menu: restyled only when its rows' kind changes ------------------------------------------
    polished = []
    real_style = QMenu.style

    class _Count:
        def __init__(self, style):
            self.style = style

        def unpolish(self, w):
            polished.append(w)
            return self.style.unpolish(w)

        def __getattr__(self, name):
            return getattr(self.style, name)

    QMenu.style = lambda self: _Count(real_style(self))
    try:
        rows = [("One", lambda: None), ("Two", lambda: None)]
        counts = []
        for _ in range(4):
            before = len(polished)
            menus.show(mw, rows, QPoint(20, 100))
            pump(0.05)
            counts.append(len(polished) - before)
            close_menus()
        menus.show(mw, [("One", lambda: None, True), ("Two", lambda: None, False)], QPoint(20, 100))
        pump(0.05)
        ticked = len(polished) - sum(counts)
        close_menus()
    finally:
        del QMenu.style  # (QWidget's again)
    check("kept menu: restyled at its first opening, not again for the same kind of rows",
          counts[0] >= 1 and counts[1:] == [0, 0, 0], counts)
    check("kept menu: restyled when its rows gain ticks", ticked >= 1, ticked)

    # --- one fade animation per menu ---------------------------------------------------------------------
    for _ in range(12):
        menus.show(mw, rows, QPoint(20, 100))
        pump(0.02)
        close_menus()
    anims = mw._kc_menu.findChildren(QVariantAnimation)
    check("kept menu: one fade animation after 16 openings (-69: one per opening)", len(anims) == 1, len(anims))
    pump(0.3)
    check("kept menu: fully opaque after its fade (no timer left to see to it)",
          mw._kc_menu.windowOpacity() == 1.0, mw._kc_menu.windowOpacity())

    # --- CPU: opening ☰'s kept menu ----------------------------------------------------------------------
    burger = [("Decks", lambda: None), ("Add", lambda: None), ("Browse", lambda: None), None,
              ("File", [("Import…", lambda: None), ("Export…", lambda: None)]), ("Tools", lambda: None),
              ("Help", lambda: None), None, ("Sync", lambda: None)]
    times = []
    for _ in range(15):
        t = time.perf_counter()
        menus.show(mw, burger, QPoint(10, 100))
        times.append((time.perf_counter() - t) * 1000)
        pump(0.02)
        close_menus()
    ms = statistics.median(times[1:])
    print(f"   ☰ open (show()): median {ms:.2f} ms over 14 (first {times[0]:.2f} ms)")
    check("CPU: ☰ opens in under 3 ms (median, offscreen; -69: 1.06)", ms < 3.0, ms)

    # --- swipe: a kept menu's filter stands aside for a short list -------------------------------------------
    long_rows = [(f"Row {i}", lambda: None) for i in range(40)]
    menus.show(mw, long_rows, QPoint(10, 100))
    pump(0.2)
    made = getattr(mw._kc_menu, "_kc_touch", None)
    check("a list taller than the screen scrolls by swipe", made is not None and made.tall, made)
    close_menus()
    menus.show(mw, rows, QPoint(10, 100))
    pump(0.2)
    check("the same menu with a short list: the swipe filter stands aside (a lift picks the row)",
          made is not None and made.tall is False, made and made.tall)
    close_menus()

    # --- a deck's gear: its RWKV › row opens a list in place; Back; the old gear freed ----------------------
    import aqt.deckbrowser as db

    fake = types.SimpleNamespace(mw=mw, _rename=lambda *a: None, _options=lambda *a: None, _export=lambda *a: None,
                                 _delete=lambda *a: None, _reschedule_with_rwkv_curve=lambda *a: None,
                                 _reschedule_all_decks_with_rwkv_curve=lambda *a: None)
    from aqt.qt import QCursor

    QCursor.setPos(QPoint(W - 40, 220))
    db.DeckBrowser._showOptions(fake, "1")
    pump(0.3)
    gear = [m for m in shown_menus() if m is not getattr(mw, "_kc_menu", None)]
    gear = gear[-1] if gear else None
    subs = [a for a in gear.actions() if a.menu() is not None] if gear else []
    rows_ = [a for a in gear.actions() if "\t›" in a.text()] if gear else []
    check("gear: its submenu row is a row that opens a list (no Qt cascade)",
          gear is not None and not subs and len(rows_) == 1, (subs, [a.text() for a in rows_]))
    if rows_:
        tap(gear, rows_[0])
        pump(0.3)
        lst = mw._kc_menu
        names = [a.text() for a in lst.actions() if not a.isSeparator()]
        check("gear › RWKV: the list in place of the gear, headed by its name",
              lst.isVisible() and not gear.isVisible() and lst.actions()[0].property("kcBack") is True
              and len(names) >= 2, (lst.isVisible(), gear.isVisible(), names))
        dx = abs((lst.x() + look.SHADOW) - (gear.x() + look.SHADOW))
        check("gear › RWKV: the list's panel where the gear's was", abs(lst.y() - gear.y()) <= 2 and dx <= 400,
              (lst.geometry(), gear.geometry()))
        tap(lst, lst.actions()[0])  # the head row: back
        pump(0.3)
        check("gear › RWKV › back: the gear again", gear.isVisible() and not lst.isVisible(),
              (gear.isVisible(), lst.isVisible()))
    close_menus()
    db.DeckBrowser._showOptions(fake, "1")
    pump(0.2)
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete.value)
    pump(0.05)
    check("gear: the one before freed when the next is built (-69: one hidden window kept per tap)",
          gear is not None and sip.isdeleted(gear), gear)
    close_menus()

    # --- the sync window's spinner: its own box repainted, not the panel's top strip ------------------------
    from aqt.progress import ProgressDialog

    d = ProgressDialog(mw)
    d.form.progressBar.setMinimum(0)
    d.form.progressBar.setMaximum(0)
    d.form.label.setText("Checking…")
    d.setWindowTitle("Checking…")
    d.setWindowModality(Qt.WindowModality.ApplicationModal)
    d.show()
    pump(0.4)
    areas = []

    class Paints(QObject):
        def eventFilter(self, obj, evt):
            if evt.type() == QEvent.Type.Paint and obj is d:
                areas.append(evt.rect())
            return False

    paints = Paints()
    d.installEventFilter(paints)
    pump(1.0)
    d.removeEventFilter(paints)
    small = [r for r in areas if r.width() <= progressbox.SPIN + 4 and r.height() <= progressbox.SPIN + 4]
    print(f"   spinner: {len(areas)} paints in 1 s, {len(small)} of its own box "
          f"({progressbox.SPIN + 4} x {progressbox.SPIN + 4} = {(progressbox.SPIN + 4) ** 2} px; -69: {d.width()} x "
          f"{progressbox.HEAD_Y + progressbox.SPIN + 2} = {d.width() * (progressbox.HEAD_Y + progressbox.SPIN + 2)} px)")
    check("spinner: about 12 steps a second, each repainting its 34 x 34 box only",
          len(areas) >= 8 and len(small) >= len(areas) - 1, [(r.width(), r.height()) for r in areas[:4]])
    def paint_ms(rect):
        t = time.perf_counter()
        for _ in range(60):
            d.repaint(rect)
        return (time.perf_counter() - t) * 1000 / 60

    from aqt.qt import QRect

    box = QRect(d.width() // 2 - progressbox.SPIN // 2 - 2, progressbox.HEAD_Y - 2, progressbox.SPIN + 4, progressbox.SPIN + 4)
    strip = QRect(0, 0, d.width(), progressbox.HEAD_Y + progressbox.SPIN + 2)
    paint_ms(box)  # (warm)
    times = [(paint_ms(box), paint_ms(strip)) for _ in range(7)]  # (the best of each: one round was the machine's mood)
    new, old = (min(t) for t in zip(*times))
    t = time.perf_counter()
    for _ in range(60):
        d._kc_alert.tick()
    tick_ms = (time.perf_counter() - t) * 1000 / 60
    print(f"   spinner step: {tick_ms:.3f} ms, its paint {new:.3f} ms (-69's strip: {old:.3f} ms)")
    check("CPU: a spinner step's paint cheaper than the strip's", new < old, (new, old))
    d.cancel()
    pump(0.4)

# --- Reposition, Reset and the AnkiWeb sign-in: rounded cards in the middle -----------------------------
from aqt.operations.scheduling import forget_cards, reposition_new_cards_dialog  # noqa: E402
import aqt.sync  # noqa: E402

col.sched.reposition_defaults = lambda: types.SimpleNamespace(random=False, shift=False)
cids = list(col.find_cards("is:new"))[:3]
check("Anki's QDialog in the sign-in's and Reposition's modules is the kit's (dressed before it shows)",
      getattr(aqt.sync.QDialog, "_kc_anki_dialog", False)
      and getattr(aqt.operations.scheduling.QDialog, "_kc_anki_dialog", False))


def card_checks(name, make):
    make()
    pump(0.6)
    w = visible_dialog()
    if w is None:
        check(f"{name}: shown", False)
        return None
    avail = windows._available()
    name = ("landscape, " if LAND else "") + name
    g = w.geometry()
    want = windows._card_size(w, avail)
    mid = avail.y() + (avail.height() - g.height()) // 2
    check(f"{name}: a rounded card (see-through window, kit's rows)",
          w.property(parts.ROUND_CARD) is True and w.property(parts.DONE)
          and w.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground), w.property(parts.ROUND_CARD))
    check(f"{name}: in the middle of the screen (-69: Reposition's top at 395 of 852)",
          abs(g.y() - mid) <= 2 and abs(g.x() - (avail.width() - g.width()) // 2) <= 1, (g, mid))
    check(f"{name}: as tall as its rows need", g.height() >= want.height() - 1, (g.height(), want.height()))
    img = w.grab().toImage()
    corner, centre = img.pixelColor(1, 1).alpha(), img.pixelColor(img.width() // 2, 4).alpha()
    check(f"{name}: rounded corners (see-through at the corner, the panel at the top edge)",
          corner == 0 and centre == 255, (corner, centre))
    scrim = dimming._scrim
    check(f"{name}: the screen behind dimmed", scrim is not None and scrim.isVisible() and id(w) in dimming._alerts,
          scrim and scrim.isVisible())
    box = w.findChild(QDialogButtonBox)
    bottom = box.mapTo(w, QPoint(0, box.height())).y() + g.y() if box is not None else H
    check(f"{name}: its buttons on the screen", box is not None and box.isVisible() and bottom <= H, (bottom, H))
    if LAND:
        w.reject()
        pump(0.4)
    return w


w = card_checks("Reposition", lambda: reposition_new_cards_dialog(parent=mw, card_ids=cids))
if w is not None and not LAND:
    w.reject()
    pump(0.5)
    check("Reposition closed: the dimming gone", not dimming._alerts and not dimming._scrim.isVisible(),
          (dimming._alerts, dimming._scrim.isVisible()))
w = card_checks("Reset", lambda: forget_cards(parent=mw, card_ids=cids))
if w is not None and not LAND:
    w.reject()
    pump(0.4)
w = card_checks("AnkiWeb sign-in", lambda: aqt.sync.get_id_and_pass_from_user(mw, lambda u, p: None,
                                                                              "someone@example.com", ""))
if w is not None and not LAND:
    titles = [lab.text() for lab in w.findChildren(QLabel) if lab.property("kcAlertTitle") and lab.isVisible()]
    message = [lab for lab in w.findChildren(QLabel) if lab.property("kcAlertText") and lab.isVisible()]
    edits = [e for e in w.findChildren(QLineEdit) if e.isVisible()]
    top_edit = min((e.mapTo(w, QPoint(0, 0)).y() for e in edits), default=0)
    check("sign-in: headed by its title and message, above the fields (-69: a note under them, cut off)",
          titles == ["Account Required"] and len(message) == 1
          and message[0].mapTo(w, QPoint(0, message[0].height())).y() <= top_edit
          and "<h1" not in message[0].text(), (titles, len(message)))
    email = edits[0] if edits else None
    room = email.width() - 8 if email else 0
    need = email.fontMetrics().horizontalAdvance(email.text()) if email else 1
    check("sign-in: the address shown whole (-69: 'one@example.com')", email is not None and need <= room,
          (need, room))
    w.reject()
    pump(0.4)

if not LAND:
    # not a small dialog (a text box): Kioku fills the screen with it; not dressed
    big = aqt.operations.scheduling.QDialog(mw)
    lay = QVBoxLayout(big)
    lay.addWidget(QTextEdit())
    lay.addWidget(QDialogButtonBox(QDialogButtonBox.StandardButton.Ok))
    big.show()
    pump(0.4)
    check("a dialog that fills the screen (a text box) is not made a card",
          big.property(parts.ROUND_CARD) is False
          and not big.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground), big.property(parts.ROUND_CARD))
    big.close()
    pump(0.2)

    custom.config.save({"anki_windows": False})
    reposition_new_cards_dialog(parent=mw, card_ids=cids)
    pump(0.5)
    w = visible_dialog()
    check("iOS Look for Anki's Windows off: Reposition is Kioku's square card again",
          w is not None and w.property(parts.ROUND_CARD) is False
          and not w.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground), w and w.property(parts.ROUND_CARD))
    if w is not None:
        w.reject()
    pump(0.3)
    custom.config.save({"anki_windows": True})

    custom.config.save({"ios_alerts": False})
    reposition_new_cards_dialog(parent=mw, card_ids=cids)
    pump(0.5)
    w = visible_dialog()
    check("iOS 26 Alerts off: the card is rounded, the screen not dimmed",
          w is not None and w.property(parts.ROUND_CARD) is True
          and not (dimming._scrim is not None and dimming._scrim.isVisible()), w and w.property(parts.ROUND_CARD))
    if w is not None:
        w.reject()
    pump(0.3)
    custom.config.save({"ios_alerts": True})

    # --- Browse: its rows' type, its columns across the table --------------------------------------------
    b = ui43.browser()
    b.show()
    pump(0.6)
    table = b.form.tableView
    model = table.model()
    check("Browse: rows in the table's 15 px from the start (-69: the desktop's 12 px until a theme change)",
          table.font().pixelSize() == browsewindow.TABLE_PX, table.font().pixelSize())
    fonts = [model.data(model.index(0, c), Qt.ItemDataRole.FontRole) for c in range(model.columnCount())]
    sizes = [f.pixelSize() for f in fonts if hasattr(f, "pixelSize")]
    check("Browse: the Sort Field in the rows' type (-69: 12 px Arial, the rest 15)",
          sizes and all(px == browsewindow.TABLE_PX for px in sizes), sizes)
    hh = table.horizontalHeader()
    width = sum(hh.sectionSize(i) for i in range(hh.count()) if not hh.isSectionHidden(i))
    check("Browse: the columns within the table's width, no sideways scroll bar (-69: 2 px over)",
          width <= table.viewport().width() and not table.horizontalScrollBar().isVisible(),
          (width, table.viewport().width()))
    b.close()
    pump(0.3)

    # --- dead names --------------------------------------------------------------------------------------
    check("dead code gone: menus.MORE, menus._rows_that_fit, ankiwindows.MIN_LIST_ROWS",
          not hasattr(menus, "MORE") and not hasattr(menus, "_rows_that_fit")
          and not hasattr(ankiwindows, "MIN_LIST_ROWS"))

    # --- the same in landscape ---------------------------------------------------------------------------
    env_ = dict(os.environ, T70P_LAND="1", UI39_SCREEN="852x393", UI39_SAFE="0,21")
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], env=env_, capture_output=True, text=True,
                       timeout=240)
    lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("ok ", "FAIL "))]
    for ln in lines:
        ok = ln.startswith("ok ")
        check(ln[3:] if ok else ln[5:], ok)
    if not lines:
        check("landscape run", False, r.stdout[-800:] + r.stderr[-800:])

if LAND:
    sys.stdout.flush()
    os._exit(0)
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
