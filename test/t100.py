"""-100: the Remaining Time box goes off the screen and comes back (bar.js, bar.py, rtbox.pulled_in), Browse's sidebar scrolls
sideways and Browse opens without the keyboard (browseside.py, on Anki's own Browser), the hint buttons (hintbuttons.py)."""
import asyncio
import json
import os
import sys
import types
import unittest.mock as mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import pageparts  # noqa: E402
import rtaddon  # noqa: E402
import ui39  # noqa: E402
import browse84  # noqa: E402

env = ui39.Env()
import aqt  # noqa: E402
import aqt.browser.sidebar.tree as tree  # noqa: E402
from aqt.qt import QApplication, QInputMethodQueryEvent, QLineEdit, QPointF, Qt  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.core import assets  # noqa: E402
from kioku.custom.input import edgeback, touch  # noqa: E402
from kioku.custom.review import hintbuttons  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


# --- Browse -------------------------------------------------------------------------------------------------------
class Op:
    def __init__(self, parent, op, success):  # noqa: ANN001
        self.op, self.success = op, success

    def run_in_background(self):
        self.success(self.op(env.mw.col))


tree.QueryOp = Op
col = env.mw.col
browse84._fill(col)
LONG = "Management of acute decompensated heart failure with preserved ejection fraction"
col.decks.id("Cardio::Failure::" + LONG)
b = browse84.opened(env)
side, table, search = b.sidebar, b.form.tableView, b.form.searchEdit
check("Browse opens with the list in front, not the search field", b.focusWidget() is table, b.focusWidget())
b.showSidebar(True)
env.settle()
bar = side.horizontalScrollBar()


def rows(parent=None):
    m = side.model()
    from aqt.qt import QModelIndex

    parent = parent or QModelIndex()
    for i in range(m.rowCount(parent)):
        at = m.index(i, 0, parent)
        yield at
        yield from rows(at)


for at in list(rows()):
    side.collapse(at)
env.settle()
check("nothing wide: as wide as the sidebar, nothing to scroll", bar.maximum() == 0
      and side.header().sectionSize(0) == side.viewport().width(), (bar.maximum(), side.header().sectionSize(0)))
for at in list(rows()):
    side.expand(at)
env.settle()
deep = next(i for i in rows() if i.data() == LONG)
check("a long deck opens: it scrolls sideways to its end", bar.maximum() > 100
      and side.visualRect(deep).right() >= side.visualRect(deep).left() + side.fontMetrics().horizontalAdvance(LONG), bar.maximum())
bar.setValue(90)
side.scrollTo(deep)
check("a tap on a row leaves it where it was scrolled to", bar.value() == 90, bar.value())
kit.config.save({"scrolling": False})
side._on_expansion(deep)
env.settle()
check("Swipe to Scroll off: as Anki has it", bar.maximum() == 0 and side.header().stretchLastSection())
kit.config.save({"scrolling": True})
side._on_expansion(deep)
env.settle()


def types_in(w):
    q = QInputMethodQueryEvent(Qt.InputMethodQuery.ImEnabled)
    QApplication.sendEvent(w, q)
    return bool(q.value(Qt.InputMethodQuery.ImEnabled))


check("the sidebar and the list ask for no keyboard, the search field does",
      (types_in(side), types_in(table), types_in(search.lineEdit())) == (False, False, True))
name = next(i for i in rows() if i.data() == "Biochemistry")
side.setCurrentIndex(name)
side.edit(name)
env.settle()
fields = side.viewport().findChildren(QLineEdit)
check("a rename's field does too", len(fields) == 1 and types_in(fields[0]), fields)
for f in fields:
    f.deleteLater()
b.form.actionFind.trigger()
env.settle()
check("Edit › Find goes to the search field", b.focusWidget() is search, b.focusWidget())
b.reopen(env.mw)
env.settle()
check("opened again for no card: the focus stays", b.focusWidget() is search, b.focusWidget())
card = col.get_card(col.find_cards("")[0])
b.reopen(env.mw, card=card)
env.settle()
check("opened again for a card: the list", b.focusWidget() is table, b.focusWidget())
kit.config.save({"no_auto_pad": False})
b.reopen(env.mw, card=card)
env.settle()
check("No Automatic Keyboard off: the search field, as in Anki", b.focusWidget() is search, b.focusWidget())
kit.config.save({"no_auto_pad": True})
b.hide()

# --- the box: what Python does ----------------------------------------------------------------------------------------
ADDON = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
sys.path.insert(0, os.path.dirname(ADDON))
store = {}
env.mw.addonManager = types.SimpleNamespace(
    getConfig=lambda name: store.get(name), writeConfig=lambda name, conf: store.update({name: conf}),
    addonFromModule=lambda name: name.split(".")[0], addonMeta=lambda d: {"config": store.get(d)})
aqt.mw = None
import rt_rwkv  # noqa: E402
from rt_rwkv import bar as rtbar  # noqa: E402
from rt_rwkv import config as rtconf  # noqa: E402

aqt.mw = env.mw

saved = {**json.load(open(os.path.join(ADDON, "config.json"), encoding="utf-8")), "bar_region": "right-column"}
check("made for the switch: on, the box on the screen", saved["bar_tuck"] is True and saved["bar_away"] == "")
rtconf.get, rtconf.save = lambda: dict(saved), lambda c: (saved.clear(), saved.update(c))
kind = next(v for v in vars(rt_rwkv).values() if isinstance(v, type) and hasattr(v, "_away"))
drawn = []
me = types.SimpleNamespace(bar=types.SimpleNamespace(refresh=lambda: drawn.append(1), hidden=False))
me._away = lambda text: kind._away(me, text)
me._away("left:40")
check("swiped off: kept, nothing drawn again", (saved["bar_away"], saved["bar_away_y"], drawn) == ("left", 40, []), saved)
me._away("up:400")
check("nonsense: on the screen, within bounds", (saved["bar_away"], saved["bar_away_y"], drawn) == ("", 100, [1]))
me._away(":40")
check("back: drawn at once, the tab's height kept", (saved["bar_away"], saved["bar_away_y"], drawn) == ("", 40, [1, 1]))

told = []
fake = types.SimpleNamespace(est=types.SimpleNamespace(snapshot=lambda today: told.append(("est", today)) or {"now": 1}), hidden=False)
real = next(v for v in vars(rtbar).values() if isinstance(v, type) and hasattr(v, "refresh"))
web = types.SimpleNamespace(eval=lambda js: told.append(js))
fake.mw = types.SimpleNamespace(state="review", reviewer=types.SimpleNamespace(web=web, card=object()), col=col)
saved["bar_away"] = "right"
real.refresh(fake)
check("away: the estimate goes on without today's reads, the page gets no numbers", len(told) == 2 and told[0] == ("est", False)
      and "rtBar.away(" in told[1] and "update(" not in told[1], told)

# a swipe back that begins on the tab
mw = env.mw
page = types.SimpleNamespace(height=lambda: 800, mapFromGlobal=lambda p: p, eval=lambda js: None)
stand = types.SimpleNamespace(state="review", web=page, mapToGlobal=lambda p: QPointF(p), moveToState=lambda s: told.append(s))
rt = types.SimpleNamespace(config=rtconf, addon=me)
with mock.patch.object(aqt, "mw", stand), mock.patch.object(rtbox, "addon", lambda: rt), \
        mock.patch.object(touch, "_front_window", lambda: None), mock.patch.object(edgeback, "on", lambda _key: True):
    for text, away, y, left, state in (("on the tab at the left: the box comes back", "left", 330, False, ""),
                                       ("elsewhere on the edge: the review is left", "left", 600, True, "left"),
                                       ("the tab at the right: the review is left", "right", 330, True, "right"),
                                       ("no tab: the review is left", "", 330, True, "")):
        saved.update(bar_away=away, bar_away_y=40)
        told.clear()
        edgeback._swiped(120, 4, y)
        check("swipe back " + text, (told == ["overview"]) == left and saved["bar_away"] == state, told, saved["bar_away"])

# --- the box: the page ------------------------------------------------------------------------------------------------
JS = rtaddon.bar_js(ADDON)
CSS = open(os.path.join(ADDON, "web", "bar.css"), encoding="utf-8").read()
HELP = """
window.sent = []; window.pycmd = (m) => { sent.push(m); };
window.show = (conf) => { const now = Date.now() / 1000; rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9,
  done: 96, counts: [12, 3, 148], card_shown_at: now - 4, segments: [[10, 'rev', 3]], pace: 9.4, retention: .91, pred: .88}, conf); };
window.wait = (ms) => new Promise(r => setTimeout(r, ms));
window.fire = (el, type, x, y) => { const e = new Event(type, {bubbles: true, cancelable: true}), p = [{clientX: x, clientY: y}];
  e.touches = type === 'touchend' || type === 'touchcancel' ? [] : p; e.changedTouches = p; el.dispatchEvent(e); };
// from the middle of el by (dx, dy) in ms, held still for `rest` before it is let go
window.swipe = async (sel, dx, dy, ms, rest) => { const el = document.querySelector(sel), r = el.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2, n = Math.max(2, Math.round(ms / 16)); fire(el, 'touchstart', x, y);
  for (let i = 1; i <= n; i++) { await wait(16); fire(el, 'touchmove', x + dx * i / n, y + dy * i / n); }
  if (rest) await wait(rest);
  fire(el, 'touchend', x + dx, y + dy); await wait(450); };
window.state = () => { const e = document.getElementById('rt-bar'), t = e.querySelector('.rt-tab').getBoundingClientRect(),
  r = e.querySelector('.rt-row').getBoundingClientRect(); return {cls: e.className, away: e.classList.contains('rt-away'),
  tab: [t.left, t.top, t.right, t.bottom], row: [r.left, r.top, r.right, r.bottom], sent: sent.splice(0), w: innerWidth, h: innerHeight}; };
"""


async def box(browser):  # noqa: ANN001
    base = {**json.load(open(os.path.join(ADDON, "config.json"), encoding="utf-8")), "bar_region": "right-column",
            "column_vertical": 50, "bar_region_landscape": "right-column", "column_vertical_landscape": 50}
    for w, h in ((462, 780), (1002, 400)):
        errs, pages = [], []

        async def go(js, conf=None, **more):  # noqa: ANN001, ANN003
            """A page of its own for each: a swipe's place holds against older settings for a moment."""
            while pages:
                await pages.pop().close()
            pg = await browser.new_page(viewport={"width": w, "height": h})
            pages.append(pg)
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.set_content(f"<html><head><style>{CSS} body{{margin:0}}</style></head><body class=card><div id=qa>Card</div></body></html>")
            await pg.add_script_tag(content=HELP)
            await pg.evaluate(JS)
            await pg.evaluate("(c) => { show(c); sent.length = 0; }", {**base, **(conf or {}), **more})
            await pg.wait_for_timeout(40)
            await pg.evaluate(js)
            return await pg.evaluate("state()")

        at = f"{w}x{h}: "
        s = await go("wait(0)")
        home = s["row"]
        check(at + "on the screen: no tab", not s["away"] and s["tab"][2] == s["tab"][0], s)
        s = await go("swipe('.rt-row', 60, 0, 90)")
        check(at + "flung off the right: a tab at the edge, saved", s["away"] and s["sent"] == ["rt_rwkv:away:right:50"]
              and abs(s["tab"][2] - w) < 1 and 18 <= s["tab"][2] - s["tab"][0] <= 30 and s["row"][2] == s["row"][0], s)
        # the next card, Python's settings not yet saved; then saved
        pg = pages[0]
        await pg.evaluate("(c) => show(c)", base)
        s = await pg.evaluate("state()")
        check(at + "a card on its way before it was saved: still away", s["away"], s)
        gone = {**base, "bar_away": "right", "bar_away_y": 50}
        await pg.evaluate("(c) => rtBar.away(c)", gone)
        s = await pg.evaluate("state()")
        check(at + "the next card: still away", s["away"] and s["tab"][1] >= 8 and s["tab"][3] <= h - 8, s)
        await pg.evaluate("swipe('.rt-tab', 0, 60, 90)")
        s = await pg.evaluate("state()")
        y = s["sent"][0].split(":") if s["sent"] else []
        check(at + "the tab goes along the edge", s["away"] and len(s["sent"]) == 1 and y[2] == "right" and int(y[3]) > 55, s)
        await pg.evaluate("swipe('.rt-tab', 0, 2, 60)")
        s = await pg.evaluate("state()")
        check(at + "a tap calls the box back", s["sent"] and s["sent"][0].startswith("rt_rwkv:away::"), s)
        await pg.evaluate("(c) => show(c)", {**base, "bar_away_y": int(y[3])})
        await pg.wait_for_timeout(260)
        s = await pg.evaluate("state()")
        check(at + "... to where it was", not s["away"] and "rt-hidden" not in s["cls"]
              and all(abs(a - b) < 1.5 for a, b in zip(s["row"], home)), s["row"], home, s["cls"])
        s = await go("swipe('.rt-row', 90, 0, 400, 200)")
        check(at + "pushed more than half over the edge, slowly: away", s["away"], s)
        s = await go("swipe('.rt-row', 40, 0, 400, 200)")
        check(at + "less than half, slowly: it stays on the screen", not s["away"] and s["row"][2] <= w - 7, s)
        s = await go(f"swipe('.rt-row', {-(w - 90)}, 0, 120)")
        check(at + "thrown across: it docks at the other side", not s["away"] and '"left-column"' in s["sent"][0], s)
        s = await go("swipe('.rt-row', -60, 0, 90)", bar_region="left-column", bar_region_landscape="left-column")
        check(at + "off the left too", s["away"] and s["sent"][0].startswith("rt_rwkv:away:left:") and abs(s["tab"][0]) < 1, s)
        s = await go("swipe('.rt-tab', 60, 0, 90)", bar_away="left")
        check(at + "pulled in from the left", s["sent"] and s["sent"][0].startswith("rt_rwkv:away::"), s)
        s = await go("swipe('.rt-row', 60, 0, 90)", bar_tuck=False)
        check(at + "Swipe Off Screen off: it docks", not s["away"] and s["row"][2] <= w - 7, s)
        s = await go("wait(0)", bar_tuck=False, bar_away="right")
        check(at + "... and an old one that was away is back", not s["away"], s)
        check(at + "no script error", not errs, errs)
        await pages.pop().close()


# --- the hint buttons ------------------------------------------------------------------------------------------------------
async def hints(browser):  # noqa: ANN001
    web = os.path.join(os.environ["KIOKU_APP"], "app_packages", "_aqt", "data", "web", "css")
    anki = "".join(open(os.path.join(web, n), encoding="utf-8").read() for n in ("webview.css", "reviewer.css"))
    note = (".button-general { border-radius: .12em; border: 1px solid #525253 !important; padding: 5px; display: inline-block;"
            " font-size: 9.5px; } .mobile .button-general { font-size: 18px; padding: ROOM; } .hints { display: none; }"
            " .expanded-button { display: block; margin: auto; width: 50% !important; }")
    dot = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='40' height='40'/%3E"

    def one(label, more=""):
        return (f'<span class="hintBtn">\n <a href="#" class="hint"></a>\n <button class="button-general {more}">\n'
                f' <img src="{dot}" style="height:12px"> {label}\n </button>\n <div class="hints">x</div>\n</span>')

    body = one("Lecture Notes") + one("First Aid") + one("") + one("Missed Questions", "expanded-button")
    look = """() => [...document.querySelectorAll('.button-general')].map((b) => { const r = b.getBoundingClientRect(), m = (r.top + r.bottom) / 2;
      const i = b.querySelector('img').getBoundingClientRect(), t = [...b.childNodes].filter((n) => n.nodeType === 3 && n.data.trim())[0];
      let text = 0; if (t) { const g = document.createRange(); g.selectNodeContents(t); const q = [...g.getClientRects()].pop(); text = (q.top + q.bottom) / 2 - m; }
      return {h: r.height, w: r.width, round: parseFloat(getComputedStyle(b).borderRadius) >= r.height / 2, text, icon: (i.top + i.bottom) / 2 - m}; })"""
    pg = await browser.new_page(viewport={"width": 462, "height": 700})
    for label, room in (("even room", "9px 7px"), ("less room below, as on the phone", "9px 7px 4.5px !important")):
        for css in ("", assets.load("review/hintbuttons.css")):
            await pg.set_content(f"<!doctype html><html class='fancy mobile'><head><style>{anki}</style><style>{css}</style></head>"
                                 f"<body class='card'><style>{note.replace('ROOM', room)}</style><div id=qa>{body}</div></body></html>")
            got = await pg.evaluate(look)
            if css:
                check(f"hint buttons, {label}: round ends", all(g["round"] for g in got), got)
                check(f"hint buttons, {label}: text and icon in the middle",
                      all(abs(g["text"]) <= 1 and abs(g["icon"]) <= 1.5 for g in got), got)
                check(f"hint buttons, {label}: all as high, as large as a finger needs", len({g["h"] for g in got}) == 1 and got[0]["h"] >= 36, got)
            elif "below" in label:
                check("(without it they are low and not round, as in a screenshot)", all(g["icon"] > 1.5 and not g["round"] for g in got), got)
    await pg.close()


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        await box(browser)
        await hints(browser)
        await browser.close()


asyncio.run(main())


class Reviewer:
    pass


for who, there in ((Reviewer(), True), (object(), False)):
    content = pageparts.part(who, hintbuttons)
    check("the style is in the review page" if there else "... and nowhere else", ("button-general" in content.head) == there)

print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
