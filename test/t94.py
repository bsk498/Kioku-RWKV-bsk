"""-94: Settings as one web page (webprefs, webpage): every row is on it, a tap there works Anki's and the kit's own
setting, and the widgets take over when the page can't. The page runs in Chromium (web94)."""
import sys

import web94
from aqt.qt import (QCheckBox, QComboBox, QGroupBox, QHBoxLayout, QLabel, QScrollArea, QSpinBox, QVBoxLayout,
                    QWidget)

import kioku.custom as kc
from kioku.custom.decks import pagetext
from kioku.custom.settings import onelist, webprefs, webreader
from kioku.custom.ui import adopt, cards

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *more, flush=True)
    if not ok:
        failed.append(name)


web94.FakeWeb.motion = "reduce"
b = web94.Bench()
# the next Kioku build: a switch of its own on Anki's Review page, and the row Anki's fork has from build 127 on
from aqt.forms.preferences import Ui_Preferences  # noqa: E402

setup = Ui_Preferences.setupUi


def newer(self, prefs):
    setup(self, prefs)
    self.use_new_model = QCheckBox("Use the newest model", self.reviewerGroup)
    self.reviewerGroup.layout().addWidget(self.use_new_model)
    self.include_beta_releases = QCheckBox("Include beta releases", self.updatesGroup)
    self.updatesGroup.layout().addWidget(self.include_beta_releases)


Ui_Preferences.setupUi = newer
check("the page is up before Settings opens", webprefs.ready())
p = b.open()
nav = p.kioku_nav
check("the page shows, the widgets don't", nav.web is b.host and b.host.shown and not nav.tabs.isVisible())

# one list, by subject: no Phone, no second Appearance, and Anki's pages on the kit's
rows = b.rows()
check("one list", "Phone" not in rows and rows.count("Appearance") == 1 and "Cards and Review" in rows
      and "Backups" not in rows and "Syncing" not in rows and "Review" not in rows, rows)

b.tap("Cards and Review")
b.tap("Use the newest model")
check("a new build's switch has a row, and works", p.form.use_new_model.isChecked())
b.back()
b.tap("Appearance")
check("beta releases, which do nothing on iOS, have none", "Include beta releases" not in b.rows()
      and "Check for Add-on Updates" in b.rows())
b.back()

# every row the search knows is on the page, under its name
entries = nav.search.index()
missing = []
lists = [e for e in entries if not e.path]  # (the rows of the list itself: a result does what a tap on the row does)
for e in lists:
    e.go()
    b.pump(3)
    if e.title in ("Appearance", "Answer Bar", "Gestures", "Sync and Backups") and nav.tabs.tabText(nav.tabs.currentIndex()) != e.title:
        missing.append((e.title, nav.tabs.tabText(nav.tabs.currentIndex())))
    while nav.tabs.currentIndex():
        b.back()
check("a row of the list is found too, and opens its page", len(lists) > 8 and not missing, (len(lists), missing))
for e in entries:
    if not e.path:
        continue
    e.go()
    b.pump(3)
    if webprefs._s["failed"]:
        break
    if not b.host.shown:
        continue  # (Experiments: Anki's own web page, by its widgets)
    if e.title == "(web page)":  # (ui39's stand-in for Anki's own page)
        continue
    if not b.top().locator(".row", has_text=e.title).count() and not b.top().locator(f'[aria-label="{e.title}"]').count():
        missing.append((e.title, e.path))
check(f"all {len(entries)} rows are on the page", len(entries) > 120 and not missing, missing[:8])
check("nothing failed", not webprefs._s["failed"] and not b.host.web.errors, webprefs._s["failed"], b.host.web.errors)
while nav.tabs.currentIndex():
    b.back()

# Anki's own controls: a switch, a number, a menu, a name
f = p.form
b.tap("Sync and Backups")
was = f.syncMedia.isChecked()
b.tap("Sync Audio and Images")
check("a switch", f.syncMedia.isChecked() is not was)
b.back()
b.tap("Cards and Review")
old = f.lrnCutoff.value()
plus = b.row("Learn Ahead Limit").locator(".step i").nth(1)
for _ in range(3):
    plus.tap()
b.pump()
check("three quick taps on +", f.lrnCutoff.value() == old + 3 * f.lrnCutoff.singleStep(), f.lrnCutoff.value())
box = b.row("Learn Ahead Limit").locator("input")
box.tap()
box.fill("45")
box.press("Enter")
b.pump()
check("a typed number", f.lrnCutoff.value() == 45, f.lrnCutoff.value())
check("shown with its unit", box.input_value().startswith("45 "), box.input_value())
b.back()
b.tap("Appearance")
combo = f.theme
b.row("Theme").locator("select").select_option(index=2)
b.pump()
check("a menu", combo.currentIndex() == 2, combo.currentText())
b.back()
b.tap("Sync and Backups")
field = b.row("Self-Hosted Server").locator("input")
field.fill("https://sync.example.com/")
field.blur()
b.pump()
check("a name", f.custom_sync_url.text() == "https://sync.example.com/", f.custom_sync_url.text())
b.back()

# the kit's: switch, menu, number, swatch, color, dragging, a page inside a page
b.tap("Gestures")
was = kc.config.settings()["swipe_grade"] if "swipe_grade" in kc.config.settings() else None
b.tap("Swipe to Grade")
check("a Phone switch", was is not None and kc.config.settings()["swipe_grade"] is not was, was)
b.back()
b.tap("Appearance")
now = kc.config.settings()["bar_color"] if "bar_color" in kc.config.settings() else None
sws = b.top().locator(".row.sws").first
sws.locator(".g i").nth(2).tap()
b.pump()
check("a color of a row", sws.locator(".g i").nth(2).get_attribute("class") == "on")
b.back()
b.tap("Answer Bar")
pin = b.top().locator(".pin img")
before = pin.get_attribute("src")
b.row("Timer Size").locator(".step i").nth(1).tap()
b.pump()
check("the preview follows", pin.get_attribute("src") != before)
b.tap("Button Colors")
b.row("Again").locator("input[type=color]").evaluate("(i) => { i.value = '#123456'; i.dispatchEvent(new Event('change')); }")
b.pump()
check("a button's color", kc.config.settings()["color_again"] == "#123456", kc.config.settings()["color_again"])
b.back()
b.back()

# the top bar's three figures (-122): each row offers what the other two don't show, again after a change
kc.config.save({"usage_bar": "", "usage_bar_2": "", "usage_bar_3": ""})
b.tap("Live Usage")
offered = lambda name: b.row(name).locator("select option").all_text_contents()  # noqa: E731
check("three figures for the top bar", all(len(offered(n)) == 10 for n in ("First Figure", "Second Figure", "Third Figure")), offered("First Figure"))
b.row("Second Figure").locator("select").select_option(label="Memory")
b.pump()
b.row("First Figure").locator("select").select_option(label="Minutes Studied Today")
b.pump()
check("... one that is shown isn't offered again", "Memory" not in offered("First Figure") and "Memory" in offered("Second Figure")
      and not {"Memory", "Minutes Studied Today"} & set(offered("Third Figure")), offered("Third Figure"))
b.row("Third Figure").locator("select").select_option(label="Heat")
b.pump()
check("... and each is saved as picked", [kc.config.value(k) for k in ("usage_bar", "usage_bar_2", "usage_bar_3")] == ["minutes", "mem", "heat"],
      [kc.config.value(k) for k in ("usage_bar", "usage_bar_2", "usage_bar_3")])
kc.config.save({"usage_bar": "", "usage_bar_2": "", "usage_bar_3": ""})
b.back()

# scrolled, then into a page and back: where it was
b.tap("Live Usage")
b.top().locator(".sc").evaluate("(s) => { s.scrollTop = 240; }")
b.view.wait_for_timeout(60)
check("the card fades out under the title", "moved" in (b.top().locator(".room").get_attribute("class")))
b.back()
sc = b.top().locator(".sc")
sc.evaluate("(s) => { s.scrollTop = 40; }")
b.view.wait_for_timeout(60)
b.tap("Decks")
b.back()
check("back where the list was", sc.evaluate("(s) => s.scrollTop") == 40)

# a page that another build of Kioku or RWKV adds: rows for what it holds, with nothing in the kit knowing its name
extra = QWidget()
group = QGroupBox("New in RWKV")
form = QVBoxLayout(group)
tick, spin, pick = QCheckBox("Use the new model"), QSpinBox(), QComboBox()
spin.setSuffix(" threads")
pick.addItems(["CPU", "Neural Engine"])
form.addWidget(tick)
for name, w in (("Threads", spin), ("Runs on", pick)):
    line = QHBoxLayout()
    line.addWidget(QLabel(name))
    line.addWidget(w)
    form.addLayout(line)
QVBoxLayout(extra).addWidget(group)
area = QScrollArea()
area.setWidget(extra)
check("a new page is made a list", adopt.adopt_page(area))
reader = webreader.Reader(400, {})
rows = [r for x in reader.page(area)["b"] if x["k"] == "card" for r in x["r"]]
kinds = [(r["t"], [c["k"] for c in r.get("c", ())]) for r in rows]
check("and its rows are read", [k for _t, k in kinds] == [["sw"], ["num"], ["sel"]], kinds)
webreader.act(reader.ids[rows[0]["c"][0]["id"]], "set", True)
webreader.act(reader.ids[rows[2]["c"][0]["id"]], "pick", 1)
check("and worked", tick.isChecked() and pick.currentText() == "Neural Engine")

# a page that can't be put in rows, and a page that stops answering: the widgets
experiments = next(i for i in range(nav.tabs.count()) if nav.tabs.tabText(i) in ("Experiments", "Labs"))
for name in ("Experiments",):
    b.tap(name)
print("experiments by", "page" if b.host.shown else "widgets", experiments)
b.back()
check("the list is the page's again", b.host.shown)
b.host.tries = 2
b.host.silent()
offscreen = webprefs._s["failed"] == ""
if offscreen:  # (no app state on the offscreen platform)
    webprefs.fail("test")
check("failed: the widgets are there", nav.web is None and nav.tabs.isVisible() and not webprefs.ready())
nav.open_title("Appearance")
check("and work", nav.tabs.currentIndex() > 0)

# the widgets, with everything in one list, too
app = web94.app
nav.back()
for title in ("Appearance", "Cards and Review", "Sync and Backups", "General"):
    nav.phone.go({v: k for k, v in onelist.TITLES.items()}.get(title, title))
    app.processEvents()
    body = nav.tabs.currentWidget()
    boxes = [g for g in body.findChildren(QGroupBox) if g.isVisible() and g.findChildren(QLabel)]
    check(f"{title}: Anki's cards are on it", len(boxes) >= 2, len(boxes))
    nav.back()

# a page that can't be made a list: a row that opens it
page, odd = cards.Page("x"), QWidget()
nav.tabs.addTab(odd, "Odd")
nav.joined["Odd"] = "Decks"
onelist.join(nav, page, "Decks")
check("a page that won't be a list keeps its own, with a row to it", nav.tabs.indexOf(odd) > 0
      and any("Odd" in lb.text() for lb in page.scroll.findChildren(QLabel)))

# text sizes by screen: with the page's first paint, over Kioku's own 100%
class Content:
    head = ""


def shown(css: str) -> float:
    v = web94.browser().new_context(is_mobile=True, viewport={"width": 390, "height": 600}).new_page()
    v.set_content("<meta name=viewport content='width=device-width'>" + css + "<style>html { -webkit-text-size-adjust: 100%;"
                  " text-size-adjust: 100%; }</style><p id=p style='font-size:20px;line-height:1.2'>Medicine</p>")
    return v.evaluate("document.getElementById('p').getBoundingClientRect().height")


from aqt.deckbrowser import DeckBrowser  # noqa: E402

c = Content()
pagetext._page_content(c, DeckBrowser.__new__(DeckBrowser))
check("100%: nothing added", c.head == "")
kc.config.save({"decks_text": 150})
pagetext._page_content(c, DeckBrowser.__new__(DeckBrowser))
a, z = shown(""), shown(c.head)
check("150%: the deck list's text is half as large again", abs(z / a - 1.5) < 0.05, a, z)
web94.stop()
print("FAILED" if failed else "all passed", failed)
sys.exit(bool(failed))
