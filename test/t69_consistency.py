"""-69 consistency pass: the same values across the app's surfaces, light and dark.

-69: one look throughout the app. Each check is one place that drew its own
value where the rest of the app uses a shared one (look: palette, RADIUS, INSET):

- the pages' accent and capsule tint (pagelook), the Undo capsule (undotoast) and the cards'
  corners on the deck list, overview, Today and actions (pagelook) and in Remaining Time's
  dashboard on the phone (web/dashboard-touch.css), as Preferences' cards;
- an editable combo box (Find and Replace, Browse's search) with no grey drop-down box;
- Preferences' search results: subtitles in the subtitle size, "No Results" as iOS's
  empty state (17, centred);
- a row's name in the rows' own weight (Anki's "<b>Find</b>:");
- the accept capsule of Anki's full-screen windows blue (it was grey: -69 regression);
- Anki's form windows, Add and Browse 16 px from each side, as the cards;
- Selective Study's section name the size of every section name;
- the ☰ / ⋯ rows that open a list: a grey chevron in the symbols' column, as a submenu's;
- a Kioku card dialog's frame (Reposition) in the theme's hairline grey, not Qt's mid grey.

Needs KIOKU_APP and KIOKU_REAL.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t69_consistency.py [OUT]
"""
import os
import re
import sys
import time

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t69c"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], OUT, "light", "none"]
import ui43  # noqa: E402  (the stand-in with Anki's windows; makes nothing with "none")

from aqt.qt import (QApplication, QColor, QComboBox, QDialog, QFontInfo, QFrame, QGroupBox, QLabel,  # noqa: E402
                    QListView, QMenu, QPoint, QPushButton, Qt, QVBoxLayout, QWidget)

from kioku.custom.core import assets  # noqa: E402
from kioku.custom.review import undotoast  # noqa: E402
from kioku.custom.ui import adopt, look, menupanel, menus, sheets  # noqa: E402

env = ui43.env
KIT = os.path.join(HERE, "..")
os.makedirs(OUT, exist_ok=True)

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


def pump(seconds=0.3):
    env.settle(6)
    t = time.time()
    while time.time() - t < seconds:
        QApplication.processEvents()


LIGHT, DARK = look.palette(False), look.palette(True)


def rgb(hex_):
    c = QColor(hex_)
    return f"{c.red()}, {c.green()}, {c.blue()}"


# ---- the pages and the dashboard: accent and corners --------------------------------------------
colours = assets.load("decks/colours.css")
light_accent = re.search(r":root \{[^}]*--kc-accent: (#[0-9a-f]+)", colours).group(1)
dark_accent = re.search(r":root\.night-mode \{[^}]*--kc-accent: (#[0-9a-f]+)", colours).group(1)
check("pages: the accent is look.palette's, light and dark",
      (light_accent, dark_accent) == (LIGHT["accent"], DARK["accent"]), (light_accent, dark_accent))
tints = re.findall(r"rgba\((\d+, \d+, \d+), \.\d+\)", assets.load("decks/capsules.css"))
check("pages: the small capsules tinted in the accent",
      tints and set(tints) == {rgb(LIGHT["accent"]), rgb(DARK["accent"])}, tints)
undo = re.findall(r"color: (#[0-9a-f]{6})", assets.load("review/undotoast.css"))
check("Undo toast: its button in the accent, light and dark",
      LIGHT["accent"] in undo and DARK["accent"] in undo and "#007aff" not in undo, undo)
# (-70: "actions" out: the card form of the page's buttons is gone, rules and all; they're capsules)
card_css = {"deck list": assets.load("decks/decklist.css"), "overview": assets.load("decks/deckpage.css"),
            "Today": assets.load("decks/today.css")}
for name, css in card_css.items():
    radii = set(re.findall(r"border-radius: (\d+)px", css)) | set(re.findall(r"round (\d+)px", css))
    check(f"pages: {name} card rounded {look.RADIUS} as Preferences' cards", str(look.RADIUS) in radii
          and "22" not in radii, radii)
with open(os.path.join(KIT, "addons", "rt_rwkv", "web", "dashboard-touch.css"), encoding="utf-8") as fh:
    dash = fh.read()
m = re.search(r"--ui-r:(\d+)px", dash)
check(f"Remaining Time dashboard (phone): cards rounded {look.RADIUS}", m and int(m.group(1)) == look.RADIUS,
      m and m.group(0))

# ---- an editable combo box under the page sheet --------------------------------------------------
for night in (False, True):
    tag = "dark" if night else "light"
    w = QWidget()
    w.setStyleSheet(sheets.page(night))
    w.resize(393, 120)
    card = QFrame(w)
    card.setObjectName("kcCard")
    card.setGeometry(16, 10, 361, 100)
    lay = QVBoxLayout(card)
    box = QComboBox()
    box.setEditable(True)
    box.addItems(["x", "y"])
    lay.addWidget(box)
    w.show()
    pump(0.1)
    img = w.grab().toImage()
    r = box.geometry().translated(card.pos())
    y = r.center().y()
    field = img.pixelColor(r.left() + r.width() * 2 // 3, y).name()
    ends = {img.pixelColor(r.right() - k, y).name() for k in (8, 14, 20)}
    check(f"{tag}: an editable combo's drop-down has no box of its own", ends == {field}, (field, ends))
    w.close()

# ---- Preferences' search results -----------------------------------------------------------------
prefs = env.preferences()
nav = prefs.kioku_nav


def labels(root):
    return [(lab.text(), QFontInfo(lab.font()).pixelSize(), bool(lab.property("kcSubtitle")), lab)
            for lab in root.findChildren(QLabel) if lab.isVisible() and lab.text()]


nav.search.field.setText("timer")
pump(0.5)
found = labels(nav.search.card.frame)
subs = {s for _, s, sub, _ in found if sub}
titles = {s for _, s, sub, _ in found if not sub}
check("search results: titles 17, the path under them 15 (the size of every subtitle)",
      titles == {17} and subs == {15}, found[:6])
nav.search.field.setText("zzzzqq")
pump(0.5)
none = [x for x in labels(prefs) if "Results" in x[0]]
check("search: \"No Results\" 17 and centred (iOS's empty list)",
      len(none) == 1 and none[0][1] == 17 and none[0][3].alignment() & Qt.AlignmentFlag.AlignHCenter, none[:1])
nav.search.field.setText("")
prefs.close()
pump(0.3)

# ---- Anki's windows ------------------------------------------------------------------------------
lab = QLabel("<b>Find</b>:")
adopt.unbold(lab)
check("a row's name in the rows' weight: <b>Find</b>: → Find, plain",
      lab.text() == "Find" and lab.textFormat() == Qt.TextFormat.PlainText, (lab.text(), lab.textFormat()))
lab = QLabel("Find <i>this</i>")
adopt.unbold(lab)
check("…and other rich text is left alone", lab.text() == "Find <i>this</i>", lab.text())


def edges(top, x):
    p = x.mapTo(top, QPoint(0, 0))
    return (p.x(), top.width() - p.x() - x.width())


for name in ("custom-study", "find-replace", "filtered", "export"):
    win = ui43.NAMES[name]()
    win.show()
    pump(0.2)
    top = win.window()
    wide = [b for b in top.findChildren(QPushButton) if b.isVisible() and b.property("kcWide")]
    colours = set()
    for b in wide:
        img = b.grab().toImage()
        colours.add(img.pixelColor(img.width() // 2, 4).name())
    check(f"{name}: the wide accept capsule in the accent", wide and colours == {LIGHT["accent"]}, colours)
    cards = {edges(top, x) for x in top.findChildren(QWidget) if x.isVisible() and (
        x.objectName() == "kcCard" or isinstance(x, QGroupBox) and x.property("kcEmpty") is not True
        or isinstance(x, QListView) and x.property("kcList"))}
    sides = cards | {edges(top, b) for b in wide}
    check(f"{name}: cards and the wide capsule {look.INSET} px from each side",
          sides == {(look.INSET, look.INSET)}, sides)
    if name == "find-replace":
        bold = [x.text() for x in top.findChildren(QLabel) if x.isVisible() and "<b>" in x.text()]
        check("find-replace: the rows' names not bold", not bold, bold)
    top.close()
    pump(0.1)

d = ui43.addcards()
d.show()
pump(0.3)
cards = {edges(d, x) for x in d.findChildren(QFrame, "kcCard") if x.isVisible()}
shown = [x for x in d.form.buttonBox.buttons() if x.isVisible()]
btns = {(min(edges(d, x)[0] for x in shown), min(edges(d, x)[1] for x in shown))} if shown else set()
check(f"Add: the card and the buttons {look.INSET} px from each side", cards | btns == {(look.INSET, look.INSET)},
      (cards, btns))
d.close()
pump(0.1)

b = ui43.browser()
b.show()
pump(0.3)
tv = b.form.tableView
check(f"Browse: the list {look.INSET} px from each side (its scroll bar inside, not on the edge)",
      edges(b, tv) == (look.INSET, look.INSET), edges(b, tv))
b.close()
pump(0.1)

t = ui43.taglimit()
t.show()
pump(0.2)
sec = [x for x in t.window().findChildren(QLabel) if x.isVisible() and x.property("kcSectionLabel")]
rows = [x for x in t.window().findChildren(QLabel) if x.isVisible() and x.property("kcSectionLabel") is None
        and x.objectName() != "kcNote"]
check("Selective Study: the section name 17 px semibold, as every section name",
      sec and {QFontInfo(x.font()).pixelSize() for x in sec} == {17}, [(x.text(), QFontInfo(x.font()).pixelSize())
                                                                      for x in sec])
t.window().close()
pump(0.1)


# ---- the round menus: a row that opens a list --------------------------------------------------
def ink_x(img, r, light=235):
    xs = [x for x in range(r.left() + r.width() // 2, r.right()) for y in range(r.top() + 4, r.bottom() - 4)
          if img.pixelColor(x, y).lightness() < light and img.pixelColor(x, y).alpha() > 200]
    return (min(xs), max(xs)) if xs else None


host = QWidget()
host.resize(ui43.ui39.W, ui43.ui39.H)
host.show()
pump(0.1)
g = QMenu(host)
g.addAction("Rename")
g.addMenu("Options").addAction("x")
menupanel.dress(g)
menupanel.mark_rows(g)
g.popup(QPoint(10, 300))
pump(0.2)
img = g.grab().toImage()
arrow = ink_x(img, g.actionGeometry(g.actions()[1]))
gear_gap = g.width() - 1 - arrow[1] if arrow else None
g.hide()
for icons in (True, False):
    sub = QMenu("&File", host)
    sub.addAction("Import…")
    items = ([("Settings…", lambda: None)] if icons else [("Plain row", lambda: None)]) + [sub.menuAction()]
    menus.show(host, items, QPoint(10, 60))
    pump(0.2)
    m = menus._open[0]
    img = m.grab().toImage()
    img.save(os.path.join(OUT, f"menu-{int(icons)}.png"))
    a = [x for x in m.actions() if "\t›" in x.text()][0]
    r = m.actionGeometry(a)
    got = ink_x(img, r)
    dark_ink = ink_x(img, r, light=120)
    tag = "☰ with symbols" if icons else "a plain list"
    check(f"{tag}: a row that opens a list ends in the submenu's grey chevron at the edge",
          got is not None and arrow is not None and abs((m.width() - 1 - got[1]) - gear_gap) <= 1
          and dark_ink is None,  # (Qt's black "›" text, about 30 px in from it, covered)
          (got, dark_ink, m.width(), gear_gap))
    m.hide()
    pump(0.1)
host.close()

# ---- a Kioku card dialog (PopupBorder) ----------------------------------------------------------
from aqt.forms import reposition  # noqa: E402

from aqt.theme import theme_manager  # noqa: E402

for night in (False, True):
    theme_manager.night_mode = night  # (what alerts._night reads; a full theme change redraws every page)
    tag = "dark" if night else "light"
    d = QDialog(env.mw)
    f = reposition.Ui_Dialog()
    f.setupUi(d)
    d.setWindowModality(Qt.WindowModality.ApplicationModal)
    d.show()
    pump(0.4)
    borders = [w for w in QApplication.allWidgets() if type(w).__name__ == "PopupBorder" and w.isVisible()]
    frame = set()
    for bw in borders:
        img = bw.grab().toImage()
        frame.add(img.pixelColor(0, img.height() // 2).name())
    want = (DARK if night else LIGHT)["divider"]
    check(f"{tag}: a card dialog (Reposition) framed in the theme's hairline grey",
          borders and frame == {want}, (len(borders), frame, want))
    d.close()
    pump(0.3)
theme_manager.night_mode = False

print()
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
QApplication.instance().processEvents()
os._exit(1 if FAILS else 0)
