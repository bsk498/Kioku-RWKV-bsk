"""-70 consistency pass: every screen the kit draws, made to agree where one area's look had
drifted from the rest (one look throughout, by adjustments and not an overhaul).

- Tools › Add-ons: its cards 16 px from both sides of the screen, as every other page's (Anki's
  hidden button column kept a 20 px spacer: 36 at the right);
- Phone › Live Usage: one line between two graphs, the graph's own (the card's row line 8 px
  under it drew two, where the readout's drop-down stacks the same graphs with none);
- the overview: its capsules 26 px under the last thing on the page, as on the deck list and
  the congrats page (54); the deck list: its page ending 46 px under them, as the overview's
  and the congrats page's (28, in the home indicator's 34 points);
- the kit's rounded cards (Reposition, Reset, the AnkiWeb sign-in): Cancel and OK the alerts'
  48 px capsules (42), the card as tall as before, and in dark the alerts' grey panel and grey
  Cancel (a black card on the screen dimmed to black, seen only by its rim).

Needs KIOKU_APP and KIOKU_REAL; Playwright (WebKit, else Chromium) for the overview.

    UI39_SCREEN=393x852 UI39_SAFE=59,34 python3 t70_consistency.py [OUT]
"""
import asyncio
import json
import os
import sys
import time
import types

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t70c"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = [sys.argv[0], OUT, "light", "none"]
import ui43  # noqa: E402  (the stand-in with Anki's windows and a collection; makes nothing with "none")

import aqt  # noqa: E402
from aqt.qt import (QApplication, QDialog, QDialogButtonBox, QFrame, QLabel, QPoint,  # noqa: E402
                    QPushButton, QTimer)

from kioku.custom.core import assets  # noqa: E402
from kioku.custom.ui import graph, look as ui_look, menus  # noqa: E402
from kioku.custom.usage import charts as ui_charts, usagepage  # noqa: E402
from kioku.custom.windows import alertpanel, parts, roundcards  # noqa: E402

env, mw, col = ui43.env, ui43.mw, ui43.mw.col
W, H = ui43.ui39.W, ui43.ui39.H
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


def edges(top, x):
    p = x.mapTo(top, QPoint(0, 0))
    return (p.x(), top.width() - p.x() - x.width())


LIGHT, DARK = ui_look.palette(False), ui_look.palette(True)

# ---- Tools › Add-ons: the list on the cards' inset ---------------------------------------------------
import aqt.addons  # noqa: E402
import aqt.forms  # noqa: E402

base = mw.pm.addonFolder()
for folder, meta in (("1771074083", {"name": "Review Heatmap"}), ("rt_rwkv", {"name": "rt_rwkv — Remaining Time"}),
                     ("1322529746", {"name": "AnkiHub", "disabled": True})):
    os.makedirs(os.path.join(base, folder), exist_ok=True)
    with open(os.path.join(base, folder, "__init__.py"), "w") as fh:
        fh.write("")
    with open(os.path.join(base, folder, "meta.json"), "w") as fh:
        json.dump(meta, fh)
aqt.forms.addonconf  # (loads the form module; its web view is stubbed, and put back for the pages below)
import aqt.webview  # noqa: E402

real_web = {m: m.AnkiWebView for m in list(sys.modules.values())
            if getattr(m, "AnkiWebView", None) is not None and getattr(m, "__name__", "").startswith(("aqt.", "_aqt."))}
ui43.ui39.stub_web_views()
mgr = aqt.addons.AddonManager(mw)
saved_mgr, mw.addonManager = mw.addonManager, mgr
dlg = aqt.addons.AddonsDialog(mgr)
pump(0.3)
cards = [c for c in dlg.findChildren(QFrame, "kcCard") if c.isVisible()]
sides = {edges(dlg, c) for c in cards}
check(f"Add-ons: its cards {ui_look.INSET} px from each side, as every page's (-69: 16 and 36, Anki's "
      "hidden button column kept 20 px)", len(cards) >= 2 and sides == {(ui_look.INSET, ui_look.INSET)}, sides)
names = [b for b in dlg.findChildren(QPushButton, "kcNav") if b.isVisible()]
check("... its rows still there and tappable (one per add-on)", len(names) == 3, len(names))
dlg.reject()
mw.addonManager = saved_mgr
for m, real in real_web.items():
    m.AnkiWebView = real
pump(0.2)

# ---- Phone › Live Usage: one line between two graphs --------------------------------------------------
prefs = env.preferences()
phone = prefs.kioku_phone
phone.go("Live Usage")
pump(0.5)
page = prefs.kioku_nav.tabs.currentWidget()
charts = [c for c in page.findChildren(ui_charts.Chart) if c.isVisible()]
pairs = [(a, b) for a, b in zip(charts, charts[1:]) if a.parentWidget() is b.parentWidget()]
seps_between = []
for a, b in pairs:
    lay = a.parentWidget().layout()
    i, j = lay.indexOf(a), lay.indexOf(b)
    seps_between += [lay.itemAt(k).widget() for k in range(i + 1, j)
                     if lay.itemAt(k).widget() is not None and lay.itemAt(k).widget().isVisible()]
check("Live Usage: no row line between two graphs (each pair: the graph above ends in its own)",
      len(pairs) == 5 and not seps_between, (len(pairs), len(seps_between)))  # (-73: 5 with the two-hour Memory graph)
# what the eye sees: between a graph's area and the next graph's title, one hairline
a, b = pairs[0]
card = a.parentWidget()
img = card.grab().toImage()
x = card.width() // 2
y0 = a.y() + 32 + graph.CHART_H - 6 - 3  # just above the graph's bottom line
y1 = b.y() + 6  # above the next graph's title
lines = [y for y in range(y0, y1) if img.pixelColor(x, y).name() == LIGHT["sep"]]
check("... in the picture: one hairline between the CPU and Memory graphs (two before, 8 px apart)",
      len(lines) == 1, lines)
outer = [w for w in page.findChildren(QFrame, "kcSep") if w.isVisible()]
check("... the rows of the other cards keep their lines", len(outer) >= 4, len(outer))
img.save(os.path.join(OUT, "live-usage-card.png"))
# Where the CPU Goes: its "Collecting…" in the grey of the graphs' own, a thread's name as a row's
waiting = [w for w in page.findChildren(QLabel) if w.isVisible() and w.text() == "Collecting…"]
check("Where the CPU Goes: \u201cCollecting\u2026\u201d in the graphs' grey, not a row title's black",
      len(waiting) == 1 and waiting[0].palette().color(waiting[0].foregroundRole()).name() == LIGHT["sub"],
      [(w.text(), w.palette().color(w.foregroundRole()).name()) for w in waiting])
monitor = usagepage.monitor
kept_threads = monitor.threads
monitor.threads = [("RWKV", 12.0), ("Main", 3.0)]
page.findChildren(usagepage._Live)[0].redraw()  # (the page's 2 s reading, at once)
pump(0.1)
names = {w.text(): w.palette().color(w.foregroundRole()).name() for w in page.findChildren(QLabel)
         if w.isVisible() and w.text() in ("RWKV", "Main", "Collecting…")}
check("... and a thread's name, once read, in the rows' own colour (Collecting… gone)",
      names == {"RWKV": LIGHT["fg"], "Main": LIGHT["fg"]}, names)
monitor.threads = kept_threads
prefs.close()
prefs.hide()  # (its close stops at the stand-in's missing kioku.background: off the screen all the same)
pump(0.3)

# ---- the kit's rounded cards and the alerts --------------------------------------------------------
import aqt.sync  # noqa: E402
import aqt.utils as utils  # noqa: E402
from aqt.operations.scheduling import reposition_new_cards_dialog  # noqa: E402
from aqt.theme import theme_manager  # noqa: E402

menus._wrap_menus()
mw.setGeometry(0, 0, W, H)
mw.show()
pump()
col.sched.reposition_defaults = lambda: types.SimpleNamespace(random=False, shift=False)
cids = list(col.find_cards("is:new"))[:3]


def dialogs():
    return [w for w in QApplication.topLevelWidgets()
            if isinstance(w, QDialog) and w.isVisible() and w.objectName() != "kcAlertScrim"]


def alert_look():
    """An alert's button height, its grey button's and its panel's colours."""
    seen = {}

    def look():
        shown = [w for w in dialogs() if w.property(alertpanel.ALERT)]
        if not shown:
            return
        w = shown[-1]
        seen["alert"] = True
        buttons = [b for b in w.findChild(QDialogButtonBox).buttons() if b.isVisible()]
        img = w.grab().toImage()
        img.save(os.path.join(OUT, f"alert-{'dark' if theme_manager.night_mode else 'light'}.png"))
        grey = [b for b in buttons if not b.isDefault()]
        seen["h"] = {b.height() for b in buttons}
        if grey:
            g = grey[0]
            p = g.mapTo(w, QPoint(g.width() // 2, 4))
            seen["grey"] = img.pixelColor(p.x(), p.y()).name()
        seen["panel"] = img.pixelColor(img.width() // 2, alertpanel.SHADOW + 6).name()
        w.done(0)
    QTimer.singleShot(400, look)
    utils.askUser("Delete 3 notes?", parent=mw)
    pump(0.6)
    return seen


def card_look(make):
    before = dialogs()
    make()
    pump(0.6)
    new = [w for w in dialogs() if w not in before]
    if len(new) != 1:
        return None
    w = new[0]
    box = w.findChild(QDialogButtonBox)
    buttons = [b for b in box.buttons() if b.isVisible()]
    img = w.grab().toImage()
    out = {"h": {b.height() for b in buttons}, "round": w.property(parts.ROUND_CARD)}
    lay = w.layout()
    row = lay.itemAt(lay.count() - 1).layout() if lay is not None and lay.count() else None
    out["row"] = (row.contentsMargins().top(), row.contentsMargins().bottom()) if row is not None else None
    for b in buttons:
        p = b.mapTo(w, QPoint(b.width() // 2, 4))
        out["ok" if b.property("kcProminent") else "cancel"] = img.pixelColor(p.x(), p.y()).name()
    p = box.mapTo(w, QPoint(0, box.height() // 2))
    out["panel"] = img.pixelColor(max(3, p.x() // 2), p.y()).name()  # (between the card's edge and Cancel)
    out["rim"] = img.pixelColor(0, img.height() // 2).name()
    img.save(os.path.join(OUT, f"card-{'dark' if theme_manager.night_mode else 'light'}-{len(os.listdir(OUT))}.png"))
    w.reject()
    pump(0.4)
    return out


for night in (False, True):
    theme_manager.night_mode = night  # (what the kit's _night() reads; the cards are styled as they show)
    tag = "dark" if night else "light"
    pal = DARK if night else LIGHT
    rep = card_look(lambda: reposition_new_cards_dialog(parent=mw, card_ids=cids))
    sign = card_look(lambda: aqt.sync.get_id_and_pass_from_user(mw, lambda u, p: None, "someone@example.com", ""))
    al = alert_look()
    check(f"{tag}: an alert shown (the cards' measure)", al.get("alert") is True, al)
    for name, c in (("Reposition", rep), ("AnkiWeb sign-in", sign)):
        if c is None:
            check(f"{tag}: {name} shown", False)
            continue
        check(f"{tag}: {name}'s Cancel and OK {alertpanel.BUTTON_H} px capsules, as an alert's (44 with 42 drawn)",
              c["round"] is True and c["h"] == {alertpanel.BUTTON_H} == al.get("h"), (c["h"], al.get("h")))
        check(f"{tag}: {name}'s OK in the accent", c.get("ok") == pal["accent"], c)
        check(f"{tag}: {name} as tall as before (4 px less above its buttons: Reposition in landscape "
              "has 14 px of the screen to spare)", c["row"] == (0, 14), c["row"])
        if night:
            check(f"dark: {name} on the alerts' grey panel, its Cancel the alerts' grey (a black card before)",
                  c["panel"] == al.get("panel") == ui_look.menu_palette(True)["panel"]
                  and c.get("cancel") == al.get("grey") == alertpanel.colours(True)["button"], (c, al))
        else:
            check(f"light: {name} on the grouped grey, its rows white, Cancel grey (as before)",
                  c["panel"] == LIGHT["bg"] and c.get("cancel") not in (LIGHT["bg"], LIGHT["card"], None), c)
theme_manager.night_mode = False
check("card_panel: the alerts' panel in dark (not the page's black), the grouped grey in light",
      roundcards.panel(True) == ui_look.menu_palette(True)["panel"] != DARK["bg"]
      and roundcards.panel(False) == LIGHT["bg"], (roundcards.panel(True), roundcards.panel(False)))


# ---- the overview: its capsules where the deck list's are ---------------------------------------------
import pages45  # noqa: E402
import paths  # noqa: E402
from aqt import gui_hooks  # noqa: E402
from aqt.overview import Overview  # noqa: E402

HEAT = ('<div class="rh-container"><div class="heatmap"><svg width="583" height="77" viewBox="0 0 583 77">'
        '<rect width="583" height="77" fill="#7bc96f"/></svg></div><div class="streak">'
        '<span class="streak-info">Daily average:</span> <span class="sstats">240 cards</span></div></div>'
        '<style>.streak {margin-top: .5em} .rh-container {margin: 1.5em auto 0}</style>')
ESTIMATE = ('<div id="rt-estimate" style="margin:0.9em auto 0;text-align:center">About <b>42m</b> to finish '
            'today\'s cards</div>')
penv = ui43.ui39.Env(night=False, settings={"ios_pages": True, "today_card": True})


def heat_decks(_browser, content):  # noqa: ANN001
    content.stats += HEAT


def overview_html(extra):
    body = Overview._body
    Overview._body = body.replace("%(table)s", "%(table)s" + extra.replace("%", "%%"))
    try:
        return pages45.overview_page(penv, counts=(12, 3, 148))
    finally:
        Overview._body = body


gui_hooks.deck_browser_will_render_content.append(heat_decks)
try:
    decks_html = pages45.deck_list_page(penv)
finally:
    gui_hooks.deck_browser_will_render_content.remove(heat_decks)
# (from the capsules' top up to the last thing drawn above them: the overview's <center> and a
# table's body are boxes round the content, their padding no content of their own)
GAP = """() => {
  const caps = document.querySelector('.kc-actions'); if (!caps) return null;
  const top = caps.getBoundingClientRect().top; let bottom = 0;
  for (const e of document.querySelectorAll('body *')) {
    if (e === caps || caps.contains(e) || e.contains(caps)) continue;
    if (['STYLE', 'SCRIPT', 'CENTER', 'TBODY'].includes(e.tagName)) continue;
    const b = e.getBoundingClientRect();
    if (b.height > 0 && b.width > 0 && b.bottom <= top + 1 && getComputedStyle(e).visibility !== 'hidden')
      bottom = Math.max(bottom, b.bottom);
  }
  return [Math.round(top - bottom), Math.round(document.scrollingElement.scrollHeight
          - caps.getBoundingClientRect().bottom)]; }"""


async def gaps():
    from playwright.async_api import async_playwright

    got = {}
    async with async_playwright() as p:
        browser = await paths.launch(p)
        for name, html in (("decks", decks_html), ("overview", overview_html("")),
                           ("overview+", overview_html(ESTIMATE + HEAT))):
            ctx = await browser.new_context(viewport={"width": 462, "height": 400}, device_scale_factor=1)
            page_ = await ctx.new_page()
            await page_.set_content(html.replace("<head>", "<head><script>window.pycmd = function () {};</script>", 1))
            await page_.wait_for_timeout(250)
            got[name] = await page_.evaluate(GAP)
            await page_.screenshot(path=os.path.join(OUT, f"{name}.png"), full_page=True)
            await ctx.close()
        await browser.close()
    return got


try:
    got = asyncio.run(gaps())
except Exception as e:  # noqa: BLE001
    got = None
    print("  (no browser for the pages:", type(e).__name__, e, ")")
if got:
    check("overview: its capsules 26 px under the counts, as the deck list's under its last part (54 before)",
          got["overview"][0] == got["decks"][0] == 26, got)
    check("... and under Remaining Time's estimate and Review Heatmap", got["overview+"][0] == 26, got)
    check("deck list: the page ends 46 px or more under the capsules (108 with -84's tab bar), as the overview and the congrats page (28: "
          "its end a margin, merged with the capsules' 18)", got["decks"][1] >= 46, got)
    check("... the overview's still 46", got["overview+"][1] >= 46 and got["overview"][1] >= 46, got)
else:
    check("overview: no space of its own under the content (the capsules' 26 px is the gap)",
          "padding: 18px 16px 0;" in assets.load("decks/deckpage.css"))
    check("deck list: its end as padding (a margin merged with the capsules')",
          "margin: 14px 0 0 !important; padding-bottom: 28px;" in assets.load("decks/decklist.css"))

print()
print(f"{N[0] - len(FAILS)} of {N[0]} passed")
QApplication.instance().processEvents()
os._exit(1 if FAILS else 0)
