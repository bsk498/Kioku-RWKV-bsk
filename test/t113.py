"""-113: the phone is turned without the Remaining Time box running to its place (bar.js, turning.py), and what loads comes in
in one piece: a review with its first card, a window's page, a window that closes (motion.py).

The box in Chromium, told of the turn bit by bit as on an iPhone: its new size, the island's side, the safe insets, the answer
bar's new height, and window.orientation last, 0.4 s after the turn. The cover and the pictures of the screen are iOS's: a stand-in.
"""
import asyncio
import json
import os
import sys
import time
import types

os.environ.setdefault("UI39_SCREEN", "393x852")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ui39  # noqa: E402

env = ui39.Env()
from aqt.qt import QApplication  # noqa: E402

app = QApplication.instance()
import paths  # noqa: E402
import rtaddon  # noqa: E402
import aqt  # noqa: E402
from aqt.qt import QDialog, QRect  # noqa: E402

import kioku.custom as kit  # noqa: E402

WEB = os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv")
from kioku.custom.config import save  # noqa: E402
from kioku.custom.core import pages as kit_pages  # noqa: E402
from kioku.custom.bars import barstyle, batteryicon, covers, motion, pagemoves, turning  # noqa: E402
from kioku.custom.input import touch  # noqa: E402
from kioku.custom.review import cardedge  # noqa: E402
from kioku.custom.rwkv import rtbox  # noqa: E402

failed = []


def check(name, ok, *more):
    print(("ok   " if ok else "FAIL ") + name, *(more if not ok else ()), flush=True)
    if not ok:
        failed.append(name)


def wait(until, most=2.0):
    end = time.monotonic() + most
    while not until() and time.monotonic() < end:
        app.processEvents()
        time.sleep(.004)
    return until()


# --- the box --------------------------------------------------------------------------------------------------

read = lambda *p: open(os.path.join(WEB, *p), encoding="utf-8").read()  # noqa: E731
CONF = json.loads(open(os.path.join(os.path.dirname(HERE), "addons", "rt_rwkv", "config.json"), encoding="utf-8").read())
barstyle.capsule, rtbox.joins = lambda: True, lambda: True
JS, CSS = rtaddon.bar_js(WEB), read("web", "bar.css") + "</style><style>" + rtbox._capsule_css()
HELP = """
window.pycmd = () => {};
window.show = (conf) => { const now = Date.now() / 1000; rtBar.update({now, start: now - 1100, remaining: 2520, card_seconds: 9,
  done: 96, counts: [12, 3, 148], card_shown_at: now - 4, segments: [], pace: 9.4, retention: .91, pred: .88}, conf); };
window.turn = (o) => Object.defineProperty(window, 'orientation', {value: o, configurable: true});
window.film = (ms) => { window.log = []; const t0 = performance.now(); (function f() {
  const e = document.querySelector('.rt-bar'), s = getComputedStyle(e);
  const r = (e.classList.contains('rt-away') ? e.querySelector('.rt-tab') : e).getBoundingClientRect();
  log.push([performance.now() - t0, innerWidth, s.visibility !== 'hidden' && s.display !== 'none',
    [r.left, innerWidth - r.right, r.top, r.height].map(Math.round).join()]);
  if (performance.now() - t0 < ms) requestAnimationFrame(f); })(); };
window.ios = (side, o) => { let done = false; addEventListener('resize', () => { if (done) return; done = true;
  if (side) setTimeout(() => { window.kcSide = side; rtBar.turned(); }, 20);
  setTimeout(() => { document.documentElement.style.cssText = '--kioku-safe-left:69px;--kioku-safe-right:69px;--kc-out-b:70px'; }, 60);
  setTimeout(() => { turn(o); dispatchEvent(new Event('orientationchange')); }, 400); }); };
"""


async def page(browser, conf, wide=False):
    pg = await browser.new_page(viewport={"width": 1002, "height": 392} if wide else {"width": 462, "height": 1002})
    pg.on("pageerror", lambda e: check("no script error", False, str(e)))
    await pg.set_content(f"<html style='--kioku-safe-top:69px'><head><style>{CSS}</style></head><body class=card><div id=qa>Card</div></body></html>")
    await pg.add_script_tag(content=HELP + "turn(0);")
    await pg.evaluate(JS)
    await pg.evaluate("c => show(c)", {**CONF, **conf})
    return pg


async def turned(browser, name, conf, side, o):
    pg = await page(browser, conf)
    await pg.wait_for_timeout(200)
    await pg.evaluate("([s, o]) => { ios(s, o); film(1300); }", [side, o])
    await pg.set_viewport_size({"width": 1002, "height": 392})
    await pg.wait_for_timeout(1250)
    wide = [x for x in await pg.evaluate("log") if x[1] == 1002]
    seen = [x for x in wide if x[2]]
    at = seen[0][0] - wide[0][0] if seen else -1
    places = list(dict.fromkeys(x[3] for x in seen))
    check(f"turned, {name}, side {side or 'told by the page'}: seen in one place only", len(places) == 1 and wide[-1][2], places)
    check(f"... after {at:.0f} ms", 0 < at < (330 if side else 750), at)
    await pg.close()
    return places[-1] if places else ""


async def box():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        away = {"bar_tuck": True, "bar_away": "right", "bar_away_y": 70}
        for name, conf in (("left", {"bar_region_landscape": "left-column"}), ("right", {"bar_region_landscape": "right-column"}),
                           ("at the bottom", {"bar_region_landscape": "bottom-right"}), ("off the screen", away)):
            ends = await asyncio.gather(*(turned(browser, name, conf, side, o) for side, o in (("", 90), ("left", 90), ("right", -90))))
            if name == "right":
                check("... 8 px from the edge where the island isn't", [e.split(",")[1] for e in ends] == ["8", "8", "69"], ends)
        pg = await page(browser, {"bar_region_landscape": "right-column"}, wide=True)
        await pg.evaluate("document.documentElement.style.cssText='--kioku-safe-left:69px;--kioku-safe-right:69px';window.kcSide='left';turn(-90);")
        await pg.evaluate("dispatchEvent(new Event('orientationchange'))")
        gap = await pg.evaluate("innerWidth - document.querySelector('.rt-bar').getBoundingClientRect().right")
        check("from one side straight to the other: the page's own word counts again", round(gap) == 69, gap)
        # something that never holds still doesn't keep it away
        await pg.evaluate("(function f() { document.querySelector('.rt-bar').style.height = 100 + Math.random() * 40 + 'px'; window.quiet || requestAnimationFrame(f); })()")
        await pg.set_viewport_size({"width": 462, "height": 1002})
        await pg.wait_for_timeout(100)
        early = await pg.evaluate("rtBar.turning()")
        await pg.wait_for_timeout(800)
        check("never away for long", early and not await pg.evaluate("rtBar.turning() || document.querySelector('.rt-turning')"), early)
        await pg.close()
        await pages(browser)
        await browser.close()


# --- the pages ------------------------------------------------------------------------------------------------


async def pages(browser):
    def dressed(add, context):
        page = types.SimpleNamespace(head="", body="", css=[], js=[])
        for one in (motion._page_content, add):
            one(page, context)
        return page

    sent = []
    reviewer = type("Reviewer", (), {})()
    reviewer.web = types.SimpleNamespace(eval=sent.append)
    pagemoves._s.way = "in"
    save({"card_was": [[250, 240, 230], None]})
    page_ = dressed(pagemoves._page_content, reviewer)
    check("the page that goes is told", sent == ["window.kcLeave&&kcLeave();"], sent)
    bar = dressed(pagemoves._answer_bar, type("ReviewerBottomBar", (), {})())
    check("the answer bar comes in with its review", "kc-in" in bar.head)
    again = dressed(pagemoves._answer_bar, type("ReviewerBottomBar", (), {})())
    check("... and only then", "kc-in" not in again.head)
    pg = await browser.new_page(viewport={"width": 462, "height": 800})
    pg.on("pageerror", lambda e: check("no script error", False, str(e)))
    anki = """<script>var q = Promise.resolve(); function _queueAction(a) { q = q.then(a); }
      function _showQuestion(t) { _queueAction(() => new Promise(r => setTimeout(() => { document.getElementById('qa').textContent = t; r(); }, 60))); }</script>"""
    await pg.set_content(f"<html><head>{page_.head}</head><body><div id=qa></div><div id=foot style='position:fixed;bottom:10px;left:0;height:40px'>x</div>{anki}{page_.body}</body></html>")
    now = "[getComputedStyle(document.body).opacity, getComputedStyle(document.documentElement).backgroundColor]"
    first = await pg.evaluate(now)
    check("before its first card: nothing but the last card's colour", first == ["0", "rgb(250, 240, 230)"], first)
    await pg.evaluate("_showQuestion('one')")
    await pg.wait_for_timeout(30)
    check("... until the card is in", (await pg.evaluate(now))[0] == "0")
    await pg.wait_for_timeout(350)
    then = await pg.evaluate("[getComputedStyle(document.body).opacity, qa.textContent, document.documentElement.classList.contains('kc-coming')]")
    check("then the whole page", then == ["1", "one", False], then)
    await pg.evaluate("_showQuestion('two')")
    await pg.wait_for_timeout(90)
    check("the next card doesn't fade", (await pg.evaluate(now))[0] == "1" and await pg.evaluate("document.body.getAnimations().length") == 0)
    await pg.evaluate("kcLeave()")
    await pg.set_viewport_size({"width": 462, "height": 900})
    await pg.wait_for_timeout(200)
    gone = await pg.evaluate("[getComputedStyle(document.body).opacity, foot.getBoundingClientRect().top]")
    check("the page that goes: faded, its foot where it was as the bar closes", gone == ["0", 750], gone)
    await pg.evaluate("kcBack()")
    back = await pg.evaluate("[getComputedStyle(document.body).opacity, foot.getBoundingClientRect().top]")
    check("... and all of it back if it stays", back == ["1", 850], back)
    await pg.set_content(f"<html><head>{page_.head}</head><body><div id=qa></div>{page_.body}</body></html>")
    await pg.wait_for_timeout(1800)
    check("a card that never comes doesn't leave the page empty", (await pg.evaluate(now))[0] == "1")
    await pg.close()
    pagemoves._s.way = ""
    plain = dressed(pagemoves._page_content, reviewer)
    check("the same screen again: at once", "kc-coming" not in plain.head and len(sent) == 1)


asyncio.run(box())

# --- the cover ------------------------------------------------------------------------------------------------


class Native:
    def __init__(self):
        self.log, self.sides = [], ["", "right"]

    def show(self, rgb):
        self.log.append(("cover", tuple(rgb), time.monotonic()))

    def fade(self, ms):
        self.log.append(("fade", ms, time.monotonic()))

    def drop(self):
        self.log.append(("gone", 0, time.monotonic()))

    def side(self):
        return self.sides.pop(0) if len(self.sides) > 1 else self.sides[0]


class Page:
    def __init__(self, told=None, shown=True):
        self._kc_told, self.shown, self.sent = told, shown, []

    def eval(self, js):
        self.sent.append(js)

    def isVisible(self):  # noqa: N802
        return self.shown

    def height(self):
        return 50


native = Native()
main, top, foot = Page(), Page((393, 462.0)), Page((393, 462.0), shown=False)
real, aqt.mw = aqt.mw, types.SimpleNamespace(state="review", web=main, toolbarWeb=top, bottomWeb=foot, palette=app.palette, pm=aqt.mw.pm)
front, touch._front_window = touch._front_window, lambda: aqt.mw
vars(turning._s).update(native=native, wide=False, side="", n=0)
names = lambda: [x[0] for x in native.log]  # noqa: E731
turning.turned(QRect(0, 0, 852, 393))
check("turned: covered at once, in the page's colour", names() == ["cover"], native.log)
asked = [len([s for s in p.sent if "kc-turned" in s]) for p in (main, top, foot)]
check("the pages that show are asked", asked == [1, 1, 0], asked)
kit_pages._hear((False, None), "kc-turned:1", None)
wait(lambda: False, .15)
check("one of them has said so: still covered", names() == ["cover"])
check("the island's side, once iOS knows it", turning._s.side == "right" and any('kcSide="right"' in s and "rtBar.turned" in s for s in main.sent), main.sent)
check("another's message is left alone", kit_pages._hear((False, None), "else", None) == (False, None))
kit_pages._hear((False, None), "kc-turned:1", None)
check("both: it goes", names() == ["cover", "fade"], names())
wait(lambda: "gone" in names())
check("... and is taken away", names() == ["cover", "fade", "gone"], names())
content = types.SimpleNamespace(head="")
turning._card_page(content, type("Reviewer", (), {})())
check("a review opened on its side knows the island's", content.head == '<script>window.kcSide="right";</script>', content.head)
native.log.clear()
turning.turned(QRect(0, 0, 852, 390))
check("the same way round: nothing", not native.log)
turning.turned(QRect(0, 0, 393, 852))
turning.turned(QRect(0, 0, 852, 393))
wait(lambda: "gone" in names(), 1.5)
spent = [x[2] for x in native.log if x[0] == "fade"][0] - native.log[1][2]
check("turned twice and no page answers: covered until its time is up, once", names() == ["cover", "cover", "fade", "gone"] and .5 < spent < .9, names(), spent)
native.log.clear()
save({"page_moves": False})
turning.turned(QRect(0, 0, 393, 852))
content.head = ""
turning._card_page(content, type("Reviewer", (), {})())
check("Animations off: no cover; upright: no side", not native.log and turning._s.side == "" and not content.head, native.log)
save({"page_moves": True})
said = []
was = {k: getattr(batteryicon, k) for k in ("update_visibility", "_look_soon")}
batteryicon.update_visibility, batteryicon._look_soon = lambda hidden=None: said.append(hidden), lambda *_a: None
batteryicon._turned(QRect(0, 0, 852, 393))
batteryicon._turned(QRect(0, 0, 393, 852))
batteryicon._s.ways[True] = True
batteryicon._turned(QRect(0, 0, 852, 393))
check("the clock and battery in the top bar turn with it, as they were that way round", said == [False, True, True], said)
batteryicon._s.ways.clear()
for k, v in was.items():
    setattr(batteryicon, k, v)

# --- windows --------------------------------------------------------------------------------------------------

aqt.mw, touch._front_window = real, front
pictures = []
covers.take = lambda: types.SimpleNamespace(fade=pictures.append)
w = QDialog()
w._kc_closing = covers.Closing(w)
w.show()
env.settle()
check("a window that opens: no picture", not pictures)
w.close()
check("one that closes fades out", pictures == [covers.CLOSE_MS], pictures)
save({"page_moves": False})
w.show()
w.close()
check("... not with Animations off", len(pictures) == 1)
save({"page_moves": True})
import aqt.mediasrv as server  # noqa: E402

html = server._builtin_data(pagemoves.ANKI_PAGES)
check("Statistics' and Deck Options' page fades its contents in", b"kc-in" in html and html.count(b"</head>") == 1)
check("... no other file is touched", b"kc-in" not in server._builtin_data("data/web/js/reviewer.js"))
cardedge._s["set"] = (10, 20, 30)
night = cardedge.is_night()
cardedge._keep_colour()
wait(lambda: kit.config.value("card_was")[night] == [10, 20, 30], 2.5)
check("the last card's colour is kept for the next review", cardedge.last_colour() == "rgb(10, 20, 30)", kit.config.value("card_was"))
cardedge._s["set"] = None
from aqt import gui_hooks  # noqa: E402

note = types.SimpleNamespace(head="", body="", css=[], js=[])
gui_hooks.webview_will_set_content(note, type("Editor", (), {})())
check("the editor's fields come in too", note.head.count("kc-in") == 2 and ".note-editor" in note.head, note.head[-300:])
print(f"{len(failed)} failed: {failed}" if failed else "all passed")
sys.stdout.flush()
os._exit(1 if failed else 0)
