"""-46: search in Preferences, What's New, and on the deck list Today, pull
down to sync, hold a deck for its options, and the bottom bar's buttons in
the page when an add-on empties the bar. Needs KIOKU_APP.

    python3 t46.py [OUT]
"""
import asyncio
import os
import sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t46"
sys.argv = [sys.argv[0]]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages45  # noqa: E402
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    if not ok:
        FAILS.append(name)
        print("FAIL", name, detail)


os.makedirs(OUT, exist_ok=True)
W = pages45.W

# ---- Preferences: search and What's New ---------------------------------------------------------
from aqt.qt import QLineEdit  # noqa: E402
from overlaps import issues  # noqa: E402

for night in (False, True):
    tag = "dark" if night else "light"
    env = ui39.Env(night=night)
    prefs = env.preferences()
    nav = prefs.kioku_nav
    env.settle()
    s = nav.search
    check(f"{tag}: a search field under the title", s is not None and isinstance(s.field, QLineEdit)
          and s.field.isVisible() and s.field.placeholderText() == "Search")
    check(f"{tag}: nothing indexed before typing", s.entries is None)
    s.field.setText("button colors")
    s.show()
    env.settle()
    titles = [(e.title, " › ".join(e.path)) for e in s.shown]
    check(f"{tag}: 'button colors' finds Answer Bar › Button Colors first", titles and titles[0] == ("Button Colors", "Phone › Answer Bar › Buttons"),
          titles[:4])
    check(f"{tag}: results replace the list of pages", s.results.isVisible() and not any(w.isVisible() for w in s._others()))
    env.shot(prefs, f"search-{tag}", OUT)
    found = issues(prefs)
    check(f"{tag}: results laid out cleanly", not found, found[:3])
    s.field.setText("sync")
    s.show()
    env.settle()
    names = [e.title for e in s.shown]
    check(f"{tag}: Anki's and Kioku's pages are searched too", "Sync Audio and Images" in names
          and any(" › ".join(e.path).startswith("Advanced") for e in s.shown), names[:6])
    check(f"{tag}: no states or sentences as results", not any(t.endswith(".") or t in ("On", "Off") for t in names),
          [t for t in names if t.endswith(".")])
    anki = next(e for e in s.shown if e.title == "Sync Audio and Images")
    anki.go()
    env.settle()
    check(f"{tag}: an Anki result opens its page", nav.tabs.tabText(nav.tabs.currentIndex()).replace("&", "") == "Syncing",
          nav.tabs.tabText(nav.tabs.currentIndex()))
    nav.back()
    env.settle()
    s.field.setText("text size")
    s.show()
    env.settle()
    edge = next(e for e in s.shown if e.title == "Match iPhone's Text Size")
    edge.go()
    for _ in range(4):
        env.settle()
    from PyQt6.QtTest import QTest  # noqa: E402

    QTest.qWait(200)
    from aqt.qt import QWidget  # noqa: E402

    from aqt.qt import QLabel  # noqa: E402

    lit = [w for w in prefs.findChildren(QWidget) if w.property("kcFlash")
           and any(lb.text() == "Match iPhone's Text Size" for lb in w.findChildren(QLabel))]
    check(f"{tag}: a Phone result opens its page and lights its row",
          nav.tabs.tabText(nav.tabs.currentIndex()) == "Text Size" and len(lit) == 1, (nav.tabs.tabText(nav.tabs.currentIndex()), lit))
    nav.back()
    env.settle()
    check(f"{tag}: Back returns to the results", nav.tabs.currentIndex() == 0 and s.field.text() == "text size"
          and s.results.isVisible())
    s.field.setText("")
    s.show()
    env.settle()
    check(f"{tag}: an empty field shows the pages again", not s.results.isVisible()
          and all(w.isVisible() for w in s._others() if not w.property("kcKeepHidden")))
    s.field.setText("zzqx")
    s.show()
    env.settle()
    check(f"{tag}: No Results", s.shown == [] and s.box.count() == 1)
    s.field.setText("")
    s.show()
    phone = prefs.kioku_phone
    phone.go("Change Notes")
    env.settle()
    from kioku.custom.settings import whatsnew  # noqa: E402

    rows = sum(len(items) for _b, items in whatsnew.WHATS_NEW[:5])  # (-84: the newest five; the rest behind View Older)
    page = phone._pages["Change Notes"]
    shown = [w for w in page.scroll.widget().findChildren(QWidget, "kcRow")]
    check(f"{tag}: What's New lists the last builds' changes", len(shown) == rows, (len(shown), rows))
    env.shot(prefs, f"whatsnew-{tag}", OUT)
    found = issues(prefs)
    check(f"{tag}: What's New laid out cleanly", not found, found[:3])
    prefs.close()

env = ui39.Env(settings={"settings_search": False})
prefs = env.preferences()
check("setting off: no search field", prefs.kioku_nav.search is None)
prefs.close()

# ---- the deck list: Today, hold, pull ---------------------------------------------------------------
TOUCH = """
window.sent = []; window.pycmd = (c) => { window.sent.push(c); };
window.touch = (kind, el, x, y) => {
  const e = new Event(kind, {bubbles: true, cancelable: true});
  const pts = kind === 'touchend' ? [] : [{clientX: x, clientY: y, identifier: 1}];
  Object.defineProperty(e, 'touches', {value: pts});
  (el || document.body).dispatchEvent(e);
};
"""


async def deck_page(html, steps, shot=None):
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx = await browser.new_context(viewport={"width": W, "height": 900}, device_scale_factor=2)
        page = await ctx.new_page()
        await page.set_content(html)
        await page.wait_for_timeout(250)
        await page.evaluate("() => {" + TOUCH + "}")
        got = {}
        for name, script, wait in steps:
            got[name] = await page.evaluate(script)
            await page.wait_for_timeout(wait)
        if shot:
            await page.screenshot(path=shot)
        got["audit"] = await page.evaluate(open(pages45.DOM_AUDIT).read())
        got["sent"] = await page.evaluate("() => window.sent.filter(m => m !== 'kcread')")  # (-97: cardscript.py)
        await browser.close()
    return got


TILES = "() => [...document.querySelectorAll('#kc-today .kc-tile')].map(t => [t.querySelector('b').textContent, t.querySelector('span').textContent])"
for night in (False, True):
    tag = "dark" if night else "light"
    env = ui39.Env(night=night, settings={"empty_bars": ["deck list", "overview"]})
    html = pages45.deck_list_page(env)
    got = asyncio.run(deck_page(html, [
        ("tiles", TILES, 0),
        ("line", "() => getComputedStyle(document.getElementById('studiedToday')).display", 0),
        ("bump", "() => { document.querySelector('tr.deck .review-count').textContent = '200'; }", 350),
        ("tiles2", TILES, 0),
        ("hold", "() => { const r = document.querySelectorAll('tr.deck')[2]; window.held = r.id;"
                 " touch('touchstart', r.querySelector('td:nth-child(3)'), 300, 260); }", 600),
        ("lift", "() => { touch('touchend', document.body); document.querySelectorAll('tr.deck')[2]"
                 ".querySelector('td:nth-child(3)').click(); return window.held; }", 50),
        ("short", "() => { const r = document.querySelectorAll('tr.deck')[3]; touch('touchstart', r, 300, 300);"
                  " touch('touchmove', r, 300, 330); }", 600),
        ("end", "() => touch('touchend', document.body)", 50),
        ("pull_small", "() => { touch('touchstart', document.body, 200, 100); touch('touchmove', document.body, 200, 150);"
                       " touch('touchend', document.body); }", 50),
        ("pull", "() => { touch('touchstart', document.body, 200, 100); touch('touchmove', document.body, 200, 160);"
                 " touch('touchmove', document.body, 200, 230); return document.getElementById('kc-pull').textContent; }", 50),
        ("release", "() => { touch('touchend', document.body); return document.getElementById('kc-pull').textContent; }", 50),
        ("actions", "() => [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent)", 0),
        ("tap_action", "() => document.querySelector('.kc-actions a').click()", 0),
    ], os.path.join(OUT, f"decks-{tag}.png")))
    check(f"{tag}: Today adds up the top-level decks (subdecks are in their parents)",
          got["tiles"] == [["251", "Due"], ["6", "Learning"], ["36", "New"]],
          got["tiles"])  # (-53: Learning apart; -54: in the middle, studied and minutes out)
    check(f"{tag}: Anki's line about today under the list (-111; hidden since -46)", got["line"] != "none", got["line"])
    check(f"{tag}: Today follows the counts when they change (RWKV's arrive later)",
          got["tiles2"][0] == ["266", "Due"], got["tiles2"])
    sent = got["sent"]
    check(f"{tag}: holding a deck opens its options; the lift doesn't open it", f"kcdk:hold:{got['lift']}" in sent
          and not any(c.startswith("open:") and c.endswith(got["lift"]) for c in sent), sent)
    check(f"{tag}: a hold that moves (a scroll) opens nothing", sent.count(f"kcdk:hold:{got['lift']}") == 1
          and len([c for c in sent if c.startswith(("opts:", "kcdk:hold:"))]) == 1, sent)
    check(f"{tag}: a short pull doesn't sync; a pull past 80 px says Release, and letting go syncs",
          "Release to Sync" in got["pull"] and "Syncing" in got["release"] and sent.count("kcsync") == 1, (got["pull"], sent))
    check(f"{tag}: the empty bar's buttons in the page", got["actions"] == ["Create Deck", "Import File", "Get Decks"]
          and "create" in sent, (got["actions"], sent))
    check(f"{tag}: deck list laid out cleanly", not got["audit"], got["audit"])
    ov = asyncio.run(deck_page(pages45.overview_page(env), [
        ("actions", "() => [...document.querySelectorAll('.kc-actions a')].map(a => a.textContent)", 0),
        ("taps", "() => document.querySelectorAll('.kc-actions a').forEach(a => a.click())", 0),
        ("order", "() => { const c = document.querySelector('.kc-actions'), t = document.querySelector('center > table');"
                  " return t.compareDocumentPosition(c) & Node.DOCUMENT_POSITION_FOLLOWING; }", 0),
    ], os.path.join(OUT, f"overview-{tag}.png")))
    check(f"{tag}: overview's empty bar's buttons under Study Now", ov["actions"] == ["Options", "Custom Study", "Description"]
          and ov["sent"] == ["opts", "studymore", "description"] and ov["order"], ov)
    check(f"{tag}: overview laid out cleanly", not ov["audit"], ov["audit"])

env = ui39.Env(settings={"today_card": False, "pull_sync": False})
got = asyncio.run(deck_page(pages45.deck_list_page(env), [
    ("card", "() => !!document.getElementById('kc-today')", 0),
    ("line", "() => getComputedStyle(document.getElementById('studiedToday')).display", 0),
    ("pull", "() => { touch('touchstart', document.body, 200, 100); touch('touchmove', document.body, 200, 260);"
             " touch('touchend', document.body); return !!document.getElementById('kc-pull'); }", 50),
    ("actions", "() => document.querySelectorAll('.kc-actions').length", 0),
]))
check("off: no Today card, Anki's line shown", not got["card"] and got["line"] != "none", got)
check("off: no pull to sync", not got["pull"] and "kcsync" not in got["sent"], got)
# (-57: with the iOS page look the deck list's bottom bar is always closed and its buttons are
# the page's capsules, once: a doubled bar)
check("the bar's buttons in the page once (the bar always closed)", got["actions"] == 1, got["actions"])

# ---- the sync message ----------------------------------------------------------------------------
from kioku.custom.core import pages  # noqa: E402
from kioku.custom.decks import pagelook  # noqa: E402
import aqt  # noqa: E402

pagelook.install()


class DeckBrowser:
    pass


class Overview:
    pass


calls = []
aqt.mw = type("M", (), {"on_sync_button_clicked": lambda self: calls.append("sync")})()
check("kcsync from the deck list: Sync", pages._hear((False, None), "kcsync", DeckBrowser()) == (True, None)
      and calls == ["sync"], calls)
check("other messages and pages pass through", pages._hear((False, None), "kcsync", Overview()) == (False, None)
      and pages._hear((False, None), "open:1", DeckBrowser()) == (False, None) and calls == ["sync"])

print(f"{N[0] - len(FAILS)} of {N[0]} checks passed")
sys.stdout.flush()
os._exit(1 if FAILS else 0)
