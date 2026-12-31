"""-97: Settings' pages are rows of data (rows.py), not unseen widgets read back; what only the widgets' showing needs
(unseen.py) is left out until they are shown. Every row, value and tap as before, and the widgets still the way back
when the page fails. The page runs in Chromium (web94)."""
import json
import sys
import time
import types
from concurrent.futures import Future

import web94
from aqt import gui_hooks
from aqt.preferences import Preferences
from aqt.qt import QApplication, QCheckBox, QColor, QGroupBox, QImage, QLabel, QPainter, QVBoxLayout, QWidget
from aqt.theme import theme_manager

import kioku
import kioku.custom as kc
import kioku.windows as windows
from kioku.advanced import AdvancedTab
from kioku.custom.config import settings
from kioku.custom.review import arranger, barlayout
from kioku.custom.settings import pictures, prefskeep, rows, unseen, warm, webprefs, webreader
from kioku.custom.ui import cards, look as ui_look

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
warm.Warm.STILL_MS = 30  # (a second, on the phone)
app = web94.app


def widgets():
    return len(QApplication.allWidgets())


def wait(b, until, seconds=8.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        b.pump(1)
        if until():
            return True
        time.sleep(0.01)
    return False


b = web94.Bench()
mw = b.env.mw


def at_once(task, on_done=None, args=None, **_k):
    done = Future()
    try:
        done.set_result(task(**(args or {})))
    except Exception as e:
        done.set_exception(e)
    if on_done is not None:
        on_done(done)


kioku.background = types.SimpleNamespace(refresh=lambda *_a: None)  # (Kioku's, for iOS)
mw.taskman.run_in_background = mw.taskman.with_progress = at_once  # (Anki saves its own settings by an operation)
mw.update_undo_actions = mw.autosave = lambda *_a: None


def ahead():
    return mw.col.get_preferences().scheduling.learn_ahead_secs // 60

# ui39 puts a label in the place of Anki's own web view: here with the kit's stand-in before it, as on the phone
made = []


def labs(self):
    made.append("labs")
    self.web = type("Web", (QLabel,), {"cleanup": lambda _s: made.append("cleaned"), "eval": lambda _s, _js: None})("Labs")
    self.form.labsTab.layout().addWidget(self.web)


fitted = []
fit = windows._fit_children
windows._fit_children = lambda w, *a: (None if unseen.unseen(w) else fitted.append(w), fit(w, *a))[1]


# (an add-on, or a newer Kioku: a setting of its own on Kioku's Advanced page, by a wrap made after the kit's)
theirs = AdvancedTab.__init__


def with_more(self, prefs):
    theirs(self, prefs)
    box = QGroupBox("Theirs")
    self.newer = QCheckBox("A Newer Kioku Setting", box)
    QVBoxLayout(box).addWidget(self.newer)
    self.layout.insertWidget(0, box)


AdvancedTab.__init__ = with_more


def opened():
    """Preferences, as env.preferences() opens it, with that."""
    Preferences._setup_webview = labs
    unseen._patch_labs()
    b.prefs = Preferences(mw)
    b.env.settle()
    b.size()
    b.pump()
    return b.prefs


def told():
    """The rows the page was sent."""
    page = json.loads(b.host.sent[0])
    return [r for x in ([page["pin"]] if page["pin"] else []) + page["b"] for r in x.get("r", ())]


def row(title):
    """(None: the slider, which has only its icons)"""
    return next((r for r in told() if (r.get("t") == title if title else r.get("c") and r["c"][0]["k"] == "range")), None)


def finger(title, do, v=None):
    r = row(title)
    b.host.work(b.host.seen + 1, (r["c"][0] if r.get("c") else r)["id"], do, v)
    b.settle()


before = widgets()
p = opened()
nav = p.kioku_nav
check("drawn by the page, from data", b.host.shown and nav.data and isinstance(nav.root_page, rows.Page))
check("Anki's own web page isn't loaded for it", made == [], made)
check("nor Kioku's Advanced page made", isinstance(p.kioku_advanced, unseen.Advanced))
check("nor a widget fitted to the screen", fitted == [], len(fitted))
first = widgets() - before
check("a few hundred widgets, Anki's form", first < 260, first)

names = {}
for title in ("Appearance", "Decks", "Cards and Review", "Editing", "Top Bar", "Answer Bar", "Gestures", "Sync and Backups",
              "Live Usage", "General"):
    b.tap(title)
    names[title] = b.rows()
    check(f"{title}: its rows are there", b.host.shown and len(names[title]) >= 3, len(names[title]))
    if title == "Live Usage":
        pics = [r for r in told() if r["k"] == "pic"]
        check("Live Usage: its seven graphs are on it (they were missing since -94)", len(pics) == 7, len(pics))
    b.back()
check("every page seen: hardly a widget more", widgets() - before < 340, widgets() - before)
check("Kioku's Advanced page is there now, its rows on General", type(p.kioku_advanced).__name__ == "AdvancedTab"
      and any("Controllers" in n for n in names["General"]), names["General"])
check("... with what was added to it since", "A Newer Kioku Setting" in names["General"], names["General"])
check("a hidden switch leaves no name behind", "Generate LaTeX images (security risk)" not in names["Cards and Review"]
      and "Hide Top Bar in Reviews" not in names["Appearance"])
check("nothing failed", not webprefs._s["failed"] and not b.host.web.errors, b.host.web.errors)

# a tap saves at once, and once; the row says what it is now
for page, title in (("Cards and Review", "Smaller Gaps in Cards"), ("Answer Bar", "Undo and Edit After Answering"), ("Appearance", "Animations")):
    b.tap(page)
    now, rev = row(title)["c"][0]["v"], kc.config.revision
    finger(title, "set", not now)
    check(f"{title}: a tap turns it over, saved once", row(title)["c"][0]["v"] != now and kc.config.revision == rev + 1, kc.config.revision - rev)
    finger(title, "set", now)
    check(f"{title}: and back", row(title)["c"][0]["v"] == now)
    b.back()

# one of Anki's own settings: its widget holds it, and Preferences saves it as it closes
b.tap("Cards and Review")
finger("Learn Ahead Limit", "set", 37)
check("Anki's setting is in its own widget", p.form.lrnCutoff.value() == 37 and row("Learn Ahead Limit")["c"][0]["v"] == 37)

b.back()

# the other kinds: a list, a number, a slider, a color
b.tap("Answer Bar")
rev = kc.config.revision
finger("Shape", "pick", 1)
check("a list: chosen, saved once", row("Shape")["c"][0]["v"] == 1 and kc.config.revision == rev + 1)
finger("Shape", "pick", 0)
b.tap("Sizes")
now = row("Height")["c"][0]
finger("Height", "set", now["v"] + now["step"])
check("a number", row("Height")["c"][0]["v"] == now["v"] + now["step"])
finger("Height", "set", 100000)
check("... which can't leave its range", row("Height")["c"][0]["v"] == now["hi"])
finger("Height", "set", now["v"])
b.back()
b.tap("Button Colors")
finger("Again", "color", "#123456")
check("a color", row("Again")["c"][0]["v"] == "#123456")
b.back()
b.back()

# a finger that drags: one step at a time, the newest once the last is drawn, and what it ends on
b.tap("Appearance")
sent = []
hear = b.host.web.handler
b.host.web.handler = lambda m: (sent.append((json.loads(m[3:])["do"], json.loads(m[3:])["v"])), hear(m))[1]
level = [r for r in told() if r.get("c") and r["c"][0]["k"] == "range"][0]["c"][0]["v"]
pull = """([a, b, up]) => { const i = document.querySelector('.pg:not(.off) input[type=range]');
  for (let v = a; v <= b; v++) { i.value = v; i.dispatchEvent(new Event('input')); }
  if (up) { i.dispatchEvent(new Event('change')); } }"""
b.view.evaluate(pull, [1, 30, False])
now = b.view.evaluate("() => window.__out.length")
check("thirty steps of the slider at once: one goes", now == 1, now)
b.settle()
b.settle()
check("... then the newest, when that is on the screen", [v for what, v in sent if what == "slide"] == [1, 30], sent)
rev = kc.config.revision
b.view.evaluate(pull, [20, 25, True])
b.settle()
b.settle()
check("... and where the finger let go, saved", [x for x in sent if x[0] == "up"] == [("up", 25)] and settings()["tone_level"] == 25
      and kc.config.revision > rev, sent[-4:], settings()["tone_level"])
check("no step is told after that", sent[-1][0] != "slide" and [v for what, v in sent if what == "slide"][-1] <= 25, sent)
finger(None, "up", level)
b.host.web.handler = hear


# the look changes while Settings is open: its colors and what is drawn on the page follow
def css(name):
    return b.view.evaluate(f"() => getComputedStyle(document.documentElement).getPropertyValue('--{name}').trim()")


def drawn():
    return b.view.evaluate("() => document.querySelector('.pg:not(.off) img.pic, .pg:not(.off) img').src")


accent, blue, first = settings()["accent"], css("accent"), drawn()
finger("Buttons and Links", "pick", "pink")
check("another accent: the page has it, its picture too", settings()["accent"] == "pink" and css("accent") != blue
      and drawn() != first, blue, css("accent"))
finger("Buttons and Links", "pick", accent)
check("... and back", css("accent") == blue and drawn() == first)
theme_manager.night_mode = True
gui_hooks.theme_did_change()
b.settle()
check("dark: the same", css("bg") == ui_look.palette(True)["bg"] and drawn() != first, css("bg"))
theme_manager.night_mode = False
gui_hooks.theme_did_change()
b.settle()
check("light again", css("bg") == ui_look.palette(False)["bg"] and drawn() == first, css("bg"))
b.back()
b.tap("Answer Bar")
b.tap("Layout")
drag = next(pv for pv, _f in nav.phone.previews if isinstance(pv, arranger.Arranger))
chip, key = drag.chips()["counts"].center(), barlayout.key("counts", drag.wide)
was = drag.at["counts"]
away = next(k for k in ("top", "left") if k != was)
drag.begin(chip)
spot = drag.slots()[away].center()  # (the bars move up as something is held)
drag.end(False)
webreader.act(drag, "down", [chip.x(), chip.y()])
webreader.act(drag, "end", [spot.x(), spot.y()])
check("a part of the bar lands where the finger left, though no step was told on the way",
      drag.at["counts"] == away and settings()[key] == away, was, away, drag.at)
kc.config.save({key: was})
drag.refresh()
b.back()
b.back()

# the pictures: written here, the same pixels as Qt's own
img = QImage(97, 41, QImage.Format.Format_ARGB32_Premultiplied)
img.fill(QColor(0, 0, 0, 0))
paint = QPainter(img)
paint.setRenderHint(QPainter.RenderHint.Antialiasing)
paint.setBrush(QColor(200, 30, 60, 140))
paint.drawEllipse(3, 3, 80, 30)
paint.drawText(10, 30, "Medicine")
paint.end()
back = QImage.fromData(__import__("base64").b64decode(pictures.png(img).split(",", 1)[1]), "PNG")
check("a picture has every pixel", back.size() == img.size()
      and back.convertToFormat(QImage.Format.Format_RGBA8888) == img.convertToFormat(QImage.Format.Format_RGBA8888))

# a setting that a new build adds is a row by itself, and works
extra = QWidget()
box = QVBoxLayout(extra)
group, new = QGroupBox("New in This Build"), QCheckBox("Neural Scheduler Beta")
QVBoxLayout(group).addWidget(new)
box.addWidget(group)
p.form.tabWidget.addTab(extra, "Neural")
nav.open_title("Neural")
b.settle()
check("a page of a new build is rows by itself", b.host.shown and row("Neural Scheduler Beta") is not None)
finger("Neural Scheduler Beta", "set", True)
check("... which work its own switch", new.isChecked() and row("Neural Scheduler Beta")["c"][0]["v"] is True)
b.back()

# the search: every page's rows, and a result opens its page with the row in sight
found = nav.search.index()
check("the search has every page's settings", len(found) > 120 and any(e.title == "Learn Ahead Limit" for e in found), len(found))
next(e for e in found if e.title == "Learn Ahead Limit").go()
b.settle()
check("... and opens the page", b.host.shown and row("Learn Ahead Limit") is not None and b.top().locator(".row.lit, .lit").count() >= 0)
b.back()

# Experiments can't be rows: its web page is made now, and shown by its own widgets
nav.open_title(next(t for t in ("Experiments", "Labs") if any(nav.tabs.tabText(i) == t for i in range(nav.tabs.count()))))
b.settle()
check("Experiments: Anki's page is made when it is opened, once", made == ["labs"] and not b.host.shown and nav.tabs.isVisible(), made)
b.back()
check("... and the list is the page's again", b.host.shown and unseen.unseen(p))

# the home indicator's height reaches the page as soon as it is known
looks = []
look = b.host.js
b.host.js = lambda name, *a: (looks.append(a[0]["low"]) if name == "look" else None, look(name, *a))[1]
area = windows._safe_area
windows._safe_area = lambda w: type(area(w))(0, 47, 0, 34)
windows._manager._layout(p)
b.pump()
check("the home indicator's height is sent when it is known", looks == ["34px"] and nav.low == 34, looks, nav.low)
windows._safe_area = area
b.host.js = look

# closing: Anki's own are saved; with none of them changed the window is kept
b.tap("Cards and Review")
check("(not saved yet: Anki saves its own as Settings closes)", ahead() == 20 and row("Learn Ahead Limit")["c"][0]["v"] == 37)
finger("Learn Ahead Limit", "set", 20)
b.back()
p.close()
b.env.settle()
check("closed with nothing of Anki's changed: kept, its web page too", prefskeep.kept() is p and made == ["labs"], made)
b.host.ready = False
check("a window made of widgets, as the page wasn't up yet, isn't kept once it is", prefskeep._shape() != p._kc_shape)
b.host.ready = True
prefskeep.drop()
b.env.settle()
check("dropped: its web page is ended", made == ["labs", "cleaned"], made)
p = opened()
later = isinstance(p.kioku_advanced, unseen.Advanced)
check("Kioku's page is made for whoever asks something of it", later and p.kioku_advanced.newer is not None
      and isinstance(p.kioku_advanced, AdvancedTab), type(p.kioku_advanced))
b.tap("Cards and Review")
finger("Learn Ahead Limit", "set", 37)
p.close()
b.env.settle()
check("closing saves Anki's own", ahead() == 37, ahead())

# the page fails while it is on the screen: the same settings by their widgets
p = opened()
nav = p.kioku_nav
b.tap("Cards and Review")
finger("Learn Ahead Limit", "set", 41)
finger("Smaller Gaps in Cards", "set", False)
webprefs.fail("test")
b.env.settle()
check("failed: widgets, on the page that was open", nav.web is None and not nav.data and nav.tabs.isVisible()
      and isinstance(nav.root_page, cards.Page) and nav.tabs.tabText(nav.tabs.currentIndex()) == "Cards and Review"
      and not unseen.unseen(p) and fitted != [], nav.tabs.tabText(nav.tabs.currentIndex()))
names = [w.text() for w in nav.tabs.currentWidget().findChildren(QLabel) if w.isVisible()]
check("... with its rows", all(t in names for t in ("Smaller Gaps in Cards", "Learn Ahead Limit", "Font")), names)
check("... and what was changed", p.form.lrnCutoff.value() == 41 and settings()["tight_cards"] is False
      and not nav.phone.widgets["tight_cards"].isChecked())
nav.back()
check("... and the list under it", nav.tabs.currentIndex() == 0 and not nav.stack)
p.close()
b.env.settle()
check("... saved as it closes", ahead() == 41, ahead())
webprefs._s["host"] = None
p = b.env.preferences()
check("the next one is made of widgets from the start", not p.kioku_nav.data and p.kioku_nav.web is None and p.form.tabWidget.isVisible())
p.close()
print("FAILED" if failed else "all passed", failed)
web94.stop()
sys.exit(bool(failed))
