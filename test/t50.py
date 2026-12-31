"""-50: iOS 26 menus (rounded panel, shadow, symbols, list headers, fade),
a round ☰ in the top bar, capsule messages in place of Anki's yellow
tooltips, a window's menu kept between openings. Needs KIOKU_APP.

    python3 t50.py [OUT]
"""
import asyncio
import os
import sys
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t50"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths  # noqa: E402
import ui39  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
env = ui39.Env()
from kioku import custom  # noqa: E402
from kioku.custom.bars import barpages, topbar  # noqa: E402
from kioku.custom.settings import whatsnew  # noqa: E402
from kioku.custom.ui import controls, look, menupanel, menus, symbols  # noqa: E402
from aqt.qt import (QAction, QApplication, QColor, QEvent, QImage, QMenu, QMouseEvent, QPoint,  # noqa: E402
                    QPointF, Qt, QWidget)
import aqt  # noqa: E402
import aqt.utils  # noqa: E402

app = QApplication.instance()


def setting(**kw):
    custom.config.settings().update(kw)


host = QWidget()
host.resize(462, 1002)
host.show()
env.settle()

# ---- the panel ----------------------------------------------------------------------------------
sheet = menus._style("")
check("the app's style sheet has the rounded menus' rules", 'QMenu[kcRound="true"]' in sheet
      and "border-radius: 13px" in sheet)
pm = menupanel.panel_pixmap(300, 200, False, 2.0)
img = pm.toImage()
check("panel: corners see-through", img.pixelColor(2, 2).alpha() == 0 and img.pixelColor(597, 2).alpha() == 0)
check("panel: white inside", img.pixelColor(300, 200).name() == "#ffffff" and img.pixelColor(300, 200).alpha() == 255)
below = img.pixelColor(300, 2 * (200 - look.SHADOW) + 8)
check("panel: a shadow under it", 0 < below.alpha() < 120, below.alpha())
check("panel: kept for the same size", menupanel.panel_pixmap(300, 200, False, 2.0) is pm)
dark = menupanel.panel_pixmap(300, 200, True, 2.0).toImage()
check("panel: dark", dark.pixelColor(300, 200).name() == "#2c2c2e")

fresh = QMenu(host)
fresh.addAction("Bury Note")
menupanel.dress(fresh)
check("a new menu is dressed: see-through window",
      fresh.property(look.ROUND) is True and fresh.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
shown = QMenu(host)
shown.addAction("x")
shown.popup(QPoint(10, 10))
env.settle(2)
shown.hide()
shown.setProperty(look.ROUND, None)
menupanel.dress(shown)
check("a menu shown before isn't (its window can't become see-through)", shown.property(look.ROUND) is False)
setting(round_menus=False)
plain = QMenu(host)
menupanel.dress(plain)
check("setting off: Qt's square menu", plain.property(look.ROUND) is False
      and not plain.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
setting(round_menus=True)

# ---- ☰ and its lists ----------------------------------------------------------------------------
def mk(title, rows, checks=()):
    m = QMenu(title, host)
    for r in rows:
        if r is None:
            m.addSeparator()
        else:
            a = m.addAction(r)
            if r in checks:
                a.setCheckable(True)
                a.setChecked(True)
    return m


menus._wrap_menus()
view = mk("&View", ["Zoom In", "Zoom Out", None, "Full Screen"], checks=("Full Screen",))
tools = mk("&Tools", ["Study Deck…", "Check Database"])
top = [("Phone Layout…", lambda: None), None, view.menuAction(), tools.menuAction()]
menus.show(host, top, QPoint(10, 60))
env.settle()
m = menus._open[0]
check("☰: a rounded menu", m.property(look.ROUND) is True)
check("☰: the panel starts where asked (the window's margin is for the shadow, past the screen's edge)",
      abs(m.pos().x() - (10 - look.SHADOW)) <= 2 and m.pos().y() == 60 - look.SHADOW, m.pos())
phone = [a for a in m.actions() if a.text() == "Phone Layout…"][0]
check("☰: Phone Layout has a symbol", phone.property("kcSymbol") == "sliders" and m.property("kcIcons") is True)
check("☰: rows with a list end in a chevron, no symbol",
      all(not a.property("kcSymbol") for a in m.actions() if "\t›" in a.text()))
QTest.qWait(menupanel.FADE_MS + 60)
check("☰: faded in", abs(m.windowOpacity() - 1.0) < 0.01, m.windowOpacity())
grab = m.grab().toImage()
check("☰: drawn see-through at the corners", grab.pixelColor(1, 1).alpha() == 0)
check("☰: white panel", grab.pixelColor(m.width() // 2, m.height() // 2).alpha() == 255)
first = m
m.hide()
env.settle()
menus.show(host, list(view.actions()), QPoint(10, 60), back=lambda: None, title="&View")
env.settle()
m = menus._open[0]
head = m.actions()[0]
check("a list opened from a row starts with its name", head.text() == "View" and head.property("kcBack") is True
      and head.font().bold())
check("... in the leading column's place", m.property("kcChecks") is True)
check("... no fade (in place of the menu before)", abs(m.windowOpacity() - 1.0) < 0.01, m.windowOpacity())
check("the window's menu is kept and its rows replaced", m is first and "Phone Layout…" not in [a.text() for a in m.actions()])
img_list = m.grab().toImage()
m.hide()
env.settle()
menus.show(host, [("One", lambda: None), ("Two", lambda: None)], QPoint(10, 60))
env.settle()
m = menus._open[0]
check("kept menu: last time's ticks and symbols gone", m.property("kcChecks") is False and m.property("kcIcons") is False)
m.hide()
env.settle()
setting(keep_menus=False)
menus.show(host, top, QPoint(10, 60))
check("keep_menus off: a new menu", menus._open[0] is not first)
menus._open[0].hide()
setting(keep_menus=True)
env.settle()

# a tap in the shadow's margin closes it
menus.show(host, top, QPoint(10, 60))
env.settle()
m = menus._open[0]
press = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(3, 3), QPointF(m.mapToGlobal(QPoint(3, 3))),
                    Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
QApplication.sendEvent(m, press)
env.settle()
check("a tap in the shadow closes the menu", not m.isVisible())

# a choice menu (popup_choices): right edge at the anchor's, ticked
anchor = QWidget(host)
anchor.setGeometry(300, 300, 120, 40)
anchor.show()
controls.popup_choices(anchor, [("Light", False), ("Dark", True)], lambda i: None)
env.settle()
m = menus._open[0]
right = m.pos().x() + m.width() - look.SHADOW
check("choice menu: its panel ends at the value's right edge",
      abs(right - anchor.mapToGlobal(QPoint(anchor.width(), 0)).x()) <= 1, right)
m.hide()
env.settle()

# ---- Anki's own menus (the review ⋯, a deck's gear) --------------------------------------------
from aqt.utils import tr  # noqa: E402

more = QMenu(host)
for t in ("Keep Screen On", "Dark Mode", tr.studying_bury_note(), tr.studying_delete_note(), "Card\t›"):
    more.addAction(t)
more.popup(QPoint(150, 200))
env.settle()
check("Anki's menu: dressed when it opens", more.property(look.ROUND) is True)
check("Anki's menu: its panel at the point asked", more.pos() == QPoint(150 - look.SHADOW, 200 - look.SHADOW),
      more.pos())
syms = {a.text(): a.property("kcSymbol") for a in more.actions()}
check("⋯ rows get symbols", syms.get("Keep Screen On") == "sun" and syms.get("Dark Mode") == "moon"
      and syms.get(tr.studying_bury_note()) == "eye.slash" and syms.get(tr.studying_delete_note()) == "trash"
      and not syms.get("Card\t›"), syms)
painted = more.grab().toImage()
check("⋯ drawn (symbols painted over Qt's rows)", painted.pixelColor(more.width() // 2, more.height() // 2).alpha() == 255)
more.hide()
more.setProperty("kcNoFadeOnce", True)
more.popup(QPoint(150, 200))
env.settle()
check("Back to the ⋯ menu: no fade", abs(more.windowOpacity() - 1.0) < 0.01, more.windowOpacity())
more.hide()
gear = QMenu(host)
for t in (tr.actions_rename(), tr.actions_options(), tr.actions_export(), tr.actions_delete()):
    gear.addAction(t)
gear.popup(QPoint(100, 300))
env.settle()
check("a deck's gear: pencil, gear, share, trash",
      [a.property("kcSymbol") for a in gear.actions()] == ["pencil", "gear", "share", "trash"])
gear.hide()
for name in ("gear", "sun", "moon", "star", "eye.slash", "pause.circle", "pause", "copy", "trash", "play.circle",
             "play", "speaker", "backward", "forward", "mic", "info", "clock", "calendar", "reset", "sliders",
             "pencil", "share", "text.larger", "text.smaller", "textformat"):
    canvas = QImage(40, 40, QImage.Format.Format_ARGB32_Premultiplied)
    canvas.fill(QColor(0, 0, 0, 0))
    from aqt.qt import QPainter  # noqa: E402

    p = QPainter(canvas)
    symbols.draw(p, name, 10, 10, QColor("#000000"))
    p.end()
    inked = sum(1 for x in range(40) for y in range(40) if canvas.pixelColor(x, y).alpha() > 60)
    if not 12 < inked < 500:
        check(f"symbol {name} drawn", False, inked)
check("every symbol draws", True)

# ---- capsule messages ---------------------------------------------------------------------------
from kioku.custom.core import tooltip  # noqa: E402
from kioku.custom.ui import toast  # noqa: E402

if not hasattr(aqt.utils, "_kioku_tooltip"):  # Kioku's patch, as on the phone
    def _tooltip(msg, period=3000, parent=None, x_offset=0, y_offset=100):
        _kioku_tooltip(msg, period, parent, x_offset, y_offset)  # noqa: F821
        _kioku_fit_tooltip(_tooltipLabel)  # noqa: F821

    def _fit_tooltip(label):
        screen = label.screen().availableGeometry()
        label.resize(min(label.sizeHint().width(), screen.width() - 16), label.sizeHint().height())
        label.move(screen.left() + 8, label.y())

    aqt.utils._kioku_tooltip = types.FunctionType(aqt.utils.tooltip.__code__, aqt.utils.__dict__, "tooltip",
                                                  aqt.utils.tooltip.__defaults__)
    aqt.utils._kioku_fit_tooltip = _fit_tooltip
    aqt.utils.tooltip.__code__ = _tooltip.__code__
    toast.install()
    tooltip.install()
env.mw.resize(462, 1002)
env.mw.show()
env.settle()
aqt.utils.tooltip("Card buried.", period=1000, parent=env.mw)  # (-135: was 200, up before a slower computer looked at it)
env.settle()
lab = aqt.utils._tooltipLabel
check("a capsule, not Anki's yellow box", toast.is_toast(lab))
screen = lab.screen().availableGeometry()
check("capsule: centred on the screen", abs(lab.x() + lab.width() / 2 - (screen.left() + screen.width() / 2)) <= 1,
      (lab.geometry(), screen))
check("capsule: Kioku's fitting left it alone (not moved to the left edge)", lab.x() > 40, lab.x())
QTest.qWait(toast.FADE_IN_MS + 60)
check("capsule: faded in", abs(lab.windowOpacity() - 1.0) < 0.01, lab.windowOpacity())
QTest.qWait(1000 + toast.FADE_OUT_MS + 150)
check("capsule: fades out and closes when its time is up", aqt.utils._tooltipLabel is None)
aqt.utils.tooltip("Note suspended.", period=3000, parent=env.mw)
env.settle()
lab = aqt.utils._tooltipLabel
QTest.mouseClick(lab, Qt.MouseButton.LeftButton)
check("a tap dismisses it", not lab.isVisible())
aqt.utils.closeTooltip()
long_msg = "The sync was interrupted. Your reviews are safe; it will try again when Kioku comes back to the screen."
aqt.utils.tooltip(long_msg, parent=env.mw)
env.settle()
lab = aqt.utils._tooltipLabel
check("a long message wraps within the screen", lab.wordWrap() and lab.width() <= screen.width())
img_toast = lab.grab().toImage()
check("capsule: see-through around it", img_toast.pixelColor(1, 1).alpha() == 0)
aqt.utils.closeTooltip()
bar = types.SimpleNamespace(isVisible=lambda: True, height=lambda: 90,
                            mapToGlobal=lambda p: QPoint(0, 900))
env.mw.bottomWeb = bar
aqt.utils.tooltip("Card buried.", parent=env.mw)
env.settle()
lab = aqt.utils._tooltipLabel
visible_bottom = lab.y() + lab.height() - look.SHADOW
check("on the main screen: above the bottom bar, clear of the Undo capsule",
      visible_bottom <= 900 - toast.ABOVE_BAR + 1, visible_bottom)
aqt.utils.closeTooltip()
del env.mw.bottomWeb
setting(ios_toasts=False)
aqt.utils.tooltip("Card buried.", parent=env.mw)
env.settle()
check("setting off: Anki's own", not toast.is_toast(aqt.utils._tooltipLabel))
aqt.utils.closeTooltip()
setting(ios_toasts=True)

# ---- the round ☰ in the top bar -----------------------------------------------------------------
# (-51: back to the three lines without a button, as asked for)
check("☰ button CSS: three lines, no circle", "border-radius: 50%" not in topbar.css())


async def bar_box():
    from playwright.async_api import async_playwright

    html = ("<html><head>" + barpages.head() + "<style>:root{--kc-top-h:36px;--kc-top-text:14px}"
            + topbar.css() + "</style></head><body class=fancy><div class=header><div class=left-tray>"
            "<div class=tray-item>" + topbar.MENU_BUTTON + "</div></div><div class=toolbar>"
            "<a class=hitem>Decks</a></div><div class=right-tray></div></div></body></html>")
    async with async_playwright() as p:
        b = await paths.launch(p)
        page = await (await b.new_context(viewport={"width": 462, "height": 60}, device_scale_factor=2.55)).new_page()
        await page.set_content(html)
        await page.wait_for_timeout(150)
        box = await page.evaluate("""() => { const r = document.querySelector('#kc-menu svg').getBoundingClientRect();
          const h = document.querySelector('.header').getBoundingClientRect();
          return [r.width, r.height, r.top - h.top, h.bottom - r.bottom, getComputedStyle(document.querySelector('#kc-menu')).borderRadius]; }""")
        await page.screenshot(path=os.path.join(OUT, "menu-button.png"))
        await b.close()
    return box


w, h, above, below, radius = asyncio.run(bar_box())
check("☰: the three lines drawn", w > 10 and h > 8, (w, h))
check("☰: centred in the bar", abs(above - below) <= 1, (above, below))

# ---- settings -----------------------------------------------------------------------------------
check("defaults on", all(custom.config.DEFAULTS[k] is True for k in ("round_menus", "ios_toasts", "keep_menus")))
check("Change Notes keep every build (-57)", len(whatsnew.WHATS_NEW) >= 3)  # -50 itself dropped from it in -53
prefs = env.preferences()
env.settle()
tab = prefs.kioku_phone
tab.go("General")
env.settle()
from aqt.qt import QLabel  # noqa: E402

tab.go("Redesigned Parts")
env.settle()
labels = [lb.text() for lb in tab._pages["Redesigned Parts"].scroll.widget().findChildren(QLabel)]
check("Redesigned Parts: Menus and Alerts, one switch for both", "Menus and Alerts" in labels)
img_list.save(os.path.join(OUT, "view-list.png"))
grab.save(os.path.join(OUT, "menu.png"))

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.exit(1 if FAILS else 0)
