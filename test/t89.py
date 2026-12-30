"""-89: decks dragged onto each other (deckmenu), Cover Color's squares, a name typed in the iPhone's own alert
(nativeprompt), the usage drop-down grows to the right (usagepop.columns), smaller gaps in cards (cardspace.py), and
Settings gets its pages ready only while its list is still (warm.Warm). The top bar under the clock is
in t88.py. Needs KIOKU_APP and KIOKU_REAL (ui39); Playwright for the card.

    python3 t89.py
"""
import asyncio
import os
import sys
import time

sys.argv = [sys.argv[0]]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths  # noqa: E402
import ui39  # noqa: E402

FAILS, N = [], [0]


def check(name, ok, detail=""):
    N[0] += 1
    print(("ok   " if ok else "FAIL ") + name, "" if ok else detail)
    if not ok:
        FAILS.append(name)


env = ui39.Env(night=False, settings={})
import aqt  # noqa: E402
from aqt.qt import QLabel, QPoint  # noqa: E402

import kioku.custom as kit  # noqa: E402
from kioku.custom.review import cardspace  # noqa: E402
from kioku.custom.settings import warm  # noqa: E402
from kioku.custom.ui import look, menuplace, symbols  # noqa: E402
from kioku.custom.usage import charts, monitor as mon, readings, usagepop  # noqa: E402

# --- the usage drop-down -------------------------------------------------------------------------------------
cols = usagepop.columns
check("figures and two graphs: under one another", cols(2, 340, 700, 84) == 1)
check("a third graph: side by side", cols(3, 340, 700, 84) == 2)
check("two graphs in a low room: side by side as well (56 px each since -98)", (cols(2, 700, 190, 84), cols(2, 700, 200, 84)) == (2, 1))
check("five in a low room: as many as it takes", (cols(5, 800, 245, 84), cols(5, 800, 255, 84)) == (3, 2))
check("no room at the right: under one another", cols(4, 220, 700, 84) == 1)
check("no graphs", cols(0, 340, 700, 84) == 1)

m = mon.monitor
now = time.time()
m.fast.clear()
m.minutes.clear()
for i in range(40):  # (Low Power Mode and four figures of memory: the longest words)
    m.fast.append(readings.Sample(now - 80 + 2 * i, 25.0 + i % 7, 1180.0 + i, 0.65, False, True, 1))
for i in range(30):
    m.minutes.append(readings.Sample(now - 1800 + 60 * i, 13.0, 1170.0 + i, 0.70 - i * 0.002, False, True, 1))
kit.config.save({"usage_pill": True, "pop_summary": True, **{k: True for k, _ in charts.POP_CHARTS}})
rooms = {"upright": (346, 750), "landscape": (780, 255)}  # (the phone's, in Qt px at 100%)
for name, room in rooms.items():
    usagepop._room = lambda r=room: r
    menu = usagepop.DropDown(aqt.mw)
    menu.popup(menuplace.place(menu, QPoint(10, 60)))
    env.settle()
    tiles = [w for w in menu.findChildren(QLabel) if w.objectName() == "kcPopTile" and w.isVisible()]
    over = [w.text()[-30:] for w in tiles if w.sizeHint().width() > w.width()
            or w.mapTo(menu, QPoint(0, 0)).x() + w.sizeHint().width() > menu.sizeHint().width() - look.SHADOW]
    check(f"{name}: every figure whole and inside", len(tiles) == 6 and not over, over)
    graphs = [w for w in menu.findChildren(charts.Chart)]
    check(f"{name}: all five graphs, none under another", len(graphs) == 5 and len(
        {(g.mapTo(menu, QPoint(0, 0)).x(), g.mapTo(menu, QPoint(0, 0)).y()) for g in graphs}) == 5)
    check(f"{name}: more than one column, in the room there is", menu.across > 1
          and menu.sizeHint().width() <= room[0] + usagepop.AROUND and menu.sizeHint().height() <= room[1] + usagepop.FOOT + 2 * look.SHADOW + 20,
          (menu.across, menu.sizeHint()))
    check(f"{name}: opened again as it is", menu.fits())
    usagepop._room = lambda: (999, 555)
    check(f"{name}: the phone turned: built again", not menu.fits())
    menu.hide()
    env.settle()

# --- gaps in cards -------------------------------------------------------------------------------------------
G = "<span class=kc-gap><br></span>"
t = cardspace.tighten
check("a blank line is marked, the break that ends the text is not", t("Which?<br><br>[2]") == f"Which?<br>{G}[2]")
check("one item a line: as it was", t("a<br>b<br>c") == "a<br>b<br>c")
check("the editor's empty line", t("<div>a</div><div><br></div>b") == f"<div>a</div><div>{G}</div>b")
check("a line of &nbsp;", t("a<br>&nbsp;<br>b") == "a<br><span class=kc-gap>&nbsp;<br></span>b", t("a<br>&nbsp;<br>b"))
check("through bold", t("<b>a<br></b><br>b") == f"<b>a<br></b>{G}b")
check("after a picture: its line's end, then a blank one", t("<img src=x><br><br>b") == f"<img src=x><br>{G}b")
check("scripts, <pre> and list items are left alone", all(t(x) == x for x in (
    "<script>x='<br><br>'</script>a", "<pre>a<br><br></pre>", "<ul><li><br></li></ul>", "a <i>b</i> c")))
card = "<div id=text>Which symptoms?<br><br><b>Seizures</b></div>\n<br>\n<div class=timer id=s2></div>\n<br><br>\n<div id=extra>Extra</div>"
shown = cardspace._will_show(card, None, "reviewAnswer")
check("only in reviews, only with the switch on", shown != card and cardspace._will_show(card, None, "previewAnswer") == card
      and (kit.config.save({"tight_cards": False}), cardspace._will_show(card, None, "reviewAnswer"))[1] == card)
off_css = cardspace.css()
kit.config.save({"tight_cards": True})


async def heights():
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await paths.launch(p)
        page = await browser.new_page(viewport={"width": 462, "height": 700})
        out = []
        for html, css in ((card, ""), (shown, cardspace.css()), (shown, off_css)):
            await page.set_content(f"<!doctype html><style>body{{margin:0;font:28px/1.4 Arial}}{css}</style><div id=qa>{html}</div>")
            out.append(await page.evaluate("[document.querySelector('#extra').getBoundingClientRect().top, document.querySelector('b').getBoundingClientRect().top]"))
        await browser.close()
        return out


plain, tight, off = asyncio.run(heights())
check("question to answer, and answer to extra: the gaps small", tight[0] < plain[0] - 90 and tight[1] < plain[1] - 20
      and tight[0] > tight[1] + 28, (plain, tight))
check("the switch off with a marked card on screen: as the note has it", off == plain, (plain, off))

# --- a deck carried to another -------------------------------------------------------------------------------
import screens84  # noqa: E402
from kioku.custom.decks import covers, deckmenu, pagelook  # noqa: E402
from kioku.custom.ui import menus, nativeprompt  # noqa: E402

LEVELS = """() => [...document.querySelectorAll('tr.deck')].map(r => { const n = r.querySelector('td.decktd').firstChild;
  return [r.id, n && n.nodeType === 3 ? (n.data.match(/\\u00a0/g) || []).length : 0, r.querySelector('a.deck').textContent.trim()]; })"""


async def carry():
    from playwright.async_api import async_playwright

    pagelook._phone = lambda: True
    scr = screens84.Screens(env)
    async with async_playwright() as p:
        browser = await paths.launch(p)
        ctx, pg = await screens84.open_frame(browser, scr.frame(scr.top("deckBrowser", ""), scr.decks()), 1)
        errs, sent = [], []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.wait_for_timeout(300)
        f = screens84.frame_of(pg, "page")
        cdp = await ctx.new_cdp_session(pg)
        deckmenu._s["loaded"] = False

        async def relay():
            for _w, msg in await pg.evaluate("window.__sent.splice(0)"):
                sent.append(str(msg))
                if msg == "kcdk:lift" and not deckmenu._s["loaded"]:
                    deckmenu._s["loaded"] = True
                    await f.evaluate("js => { (0, eval)(js); }", deckmenu.load_js())

        async def touch(kind, x=0.0, y=0.0):
            await cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": x, "y": y}]})

        async def mid(i):
            box = await (await f.query_selector_all("tr.deck"))[i].bounding_box()
            return box["x"] + 150, box["y"] + box["height"] / 2

        async def drag(i, to, hold=390, shot=None):
            """Row i held, then carried to a row (or a point) and dropped; what the page asked for."""
            sent.clear()
            await pg.wait_for_timeout(450)
            x, y = await mid(i)
            await touch("touchStart", x, y)
            await pg.wait_for_timeout(hold)
            await relay()
            await pg.wait_for_timeout(30)
            tx, ty = await mid(to) if isinstance(to, int) else to
            for k in range(1, 11):
                await touch("touchMove", x + (tx - x) * k / 10, y + (ty - y) * k / 10)
                await pg.wait_for_timeout(14)
            seen = await f.evaluate("""() => [(document.querySelector('#kd-ghost') || {}).innerText || '', !!document.getElementById('kd-top'),
                [...document.querySelectorAll('.kd-into')].map(e => e.id), document.querySelectorAll('.kd-moving').length, scrollY]""")
            if shot:
                await pg.screenshot(path=shot)
            await touch("touchEnd")
            await pg.wait_for_timeout(30)
            await relay()
            # (a slow machine can take longer than the 160 ms to the menu)
            return [m for m in sent if m.startswith("kcdk:") and not m.startswith("kcdk:dim") and (hold > 500 or not m.startswith("kcdk:hold"))], seen

        rows = await f.evaluate(LEVELS)
        sub_ = next(i for i, r in enumerate(rows) if r[1])  # (a subdeck; its parent is above it)
        parent = max(i for i in range(sub_) if rows[i][1] < rows[sub_][1])
        other = next(i for i, r in enumerate(rows) if not r[1] and i != parent and (i + 1 == len(rows) or not rows[i + 1][1]))
        out = os.environ.get("OUT89")
        got, seen = await drag(other, parent, shot=out and os.path.join(out, "drag.png"))
        check("a deck held and dropped on another", got == ["kcdk:lift", f"kcdk:move:{rows[other][0]}:{rows[parent][0]}"], got)
        check("... named under the finger, the other one marked", rows[other][2] in seen[0] and f"Into {rows[parent][2]}" in seen[0]
              and seen[2] == [rows[parent][0]] and not seen[1] and seen[3] == 1, seen)
        check("... the page didn't scroll with it", seen[4] == 0, seen)
        got, seen = await drag(parent, sub_)
        check("a deck can't go into its own subdeck", got == ["kcdk:lift"] and not seen[2] and seen[3] >= 2, (got, seen))
        got, seen = await drag(sub_, parent)
        check("dropped where it already is: nothing", got == ["kcdk:lift"] and seen[1], (got, seen))
        got, seen = await drag(sub_, other)
        check("a subdeck into another deck", got[-1] == f"kcdk:move:{rows[sub_][0]}:{rows[other][0]}", got)
        frame = await pg.evaluate("document.querySelector('iframe[name=page]').getBoundingClientRect().top")
        got, seen = await drag(sub_, (200, frame + 36), shot=out and os.path.join(out, "drag-top.png"))
        check("a subdeck to the main list, let go on the list's title", got[-1] == f"kcdk:move:{rows[sub_][0]}:0" and seen[2] == ["kd-top"], (got, seen))
        got, seen = await drag(other, parent, hold=560)
        check("held longer: its menu is asked for, and carried off after all", got[:2] == ["kcdk:lift", f"kcdk:hold:{rows[other][0]}"]
              and got[-1].startswith("kcdk:move:"), got)
        got, seen = await drag(other, parent, hold=60)
        check("a scroll carries nothing", got == [] and not seen[0], (got, seen))
        await pg.wait_for_timeout(400)
        left = await f.evaluate("[document.querySelectorAll('#kd-ghost, #kd-top, .kd-moving, .kd-into').length, !!window.kcHeld]")
        check("nothing stays behind", left == [0, False], left)
        check("no script errors", not errs, errs)
        await ctx.close()
        await browser.close()
    pagelook._phone = lambda: False


asyncio.run(carry())
scr_ = screens84.Screens(env)
kit.config.save({"deck_drag": False})
check("the switch off: held as before, scrolls never wait", "drag = false, held" in (h := scr_.decks()) and "{passive: !drag}" in h, h[h.find("carry = false") - 90:][:120])
kit.config.save({"deck_drag": True})

moved, told = [], []


class Op:
    def success(self, fn):
        self.fn = fn
        return self

    def run_in_background(self):
        self.fn(None)


import types  # noqa: E402
from unittest import mock  # noqa: E402

names = {1: "Cardio", 2: "Cardio::Valves", 3: "Renal", 4: "Cram", 5: "Cardio::Renal"}
decks_ = types.SimpleNamespace(name=lambda d: names[d], is_filtered=lambda d: d == 4)
fake_ops = types.ModuleType("aqt.operations.deck")
def reparent_decks(parent, deck_ids, new_parent):
    """(Anki's: a name that is taken gets a +)"""
    moved.append((deck_ids, new_parent))
    if not new_parent:
        names[deck_ids[0]] = names[deck_ids[0]].split("::")[-1] + ("+" if deck_ids[0] == 5 else "")
    return Op()


fake_ops.reparent_decks = reparent_decks
with mock.patch.dict(sys.modules, {"aqt.operations.deck": fake_ops}), mock.patch.object(aqt.mw, "col", types.SimpleNamespace(decks=decks_)), \
        mock.patch("aqt.utils.tooltip", lambda text, **_k: told.append(text)):
    for did, to in ((3, 1), (1, 2), (1, 1), (2, 1), (3, 4), (3, 0), (2, 0), (5, 0)):
        deckmenu._move(did, to)
check("Anki's own move, only where it changes something", moved == [([3], 1), ([2], 0), ([5], 0)], moved)
check("... and says where it went", told == ["Moved into Cardio", "Valves is now in the main list", "Renal+ is now in the main list"], told)

# --- Cover Color shows the colors ----------------------------------------------------------------------------
rows_ = [(label, lambda: None, key == "red", None, (a, b)) for key, (label, a, b) in covers.COVERS.items()]
menus.show(aqt.mw, rows_, QPoint(20, 60), title="Cover Color")
env.settle()
menu = menus._open[0]
acts = [a for a in menu.actions() if a.property("kcSwatch")]
img = menu.grab().toImage()
k = img.width() / menu.width()
wrong = []
for a, (label, one, two) in zip(acts, covers.COVERS.values()):
    r = menu.actionGeometry(a)
    at = img.pixelColor(int((menu.width() - look.SHADOW - 6 - 12 - symbols.SIZE / 2) * k), int((r.center().y() + 0.5) * k))
    lo, hi = [tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) for h in (one, two)]
    got_ = (at.red(), at.green(), at.blue())
    if any(abs(g - (x + y) / 2) > 14 for g, x, y in zip(got_, lo, hi)):
        wrong.append((label, got_))
check("Cover Color: each row ends in its color", len(acts) == len(covers.COVERS) and not wrong, (len(acts), wrong))
if os.environ.get("OUT89"):
    menu.grab().save(os.path.join(os.environ["OUT89"], "covers.png"))
menu.hide()
env.settle()

# --- a name typed in the iPhone's own alert ------------------------------------------------------------------
from aqt.qt import QTimer  # noqa: E402

try:
    from aqt.utils import GetTextDialog, getOnlyText, getText  # noqa: E402
except ImportError:
    GetTextDialog = None
t = nativeprompt.texts
check("Rename: title and question", t("Rename", "New deck name:") == ("Rename", "New deck name"))
check("no title of its own: the question is it", t("Anki", "Name for deck:") == ("Name for deck", ""))
check("the same twice: once", t("New name", "New name:") == ("New name", ""))
check("a long one: a message", t("Anki", "x" * 90) == ("", "x" * 90))


class Fake:
    """How the alert is answered: text, None (Cancel), "never" (iOS didn't show it) or "gone"."""

    def __init__(self):
        self.calls, self.away_, self.looks = [], 0, 0

    def show(self, title, message, text, secret, night, words, done):
        self.calls.append((title, message, text, secret))
        if self.how not in ("never", "gone"):
            QTimer.singleShot(5, lambda: done(self.how))
        self.looks = 0
        return "alert"

    def up(self, _shown):
        self.looks += 1
        return self.how != "never" and not (self.how == "gone" and self.looks > 2)

    def away(self, _shown):
        self.away_ += 1


fake = nativeprompt.state.native = Fake()
nativeprompt.WATCH_MS = 10
if GetTextDialog is None:
    check("aqt.utils has GetTextDialog here", False)
else:
    nativeprompt._patch()  # (once more changes nothing)
    fake.how = "Heart"
    check("a deck's new name", getOnlyText("New deck name:", default="Cardio", title="Rename") == "Heart"
          and fake.calls[-1] == ("Rename", "New deck name", "Cardio", False), fake.calls)
    fake.how = None
    check("Cancel: nothing changes", getOnlyText("New deck name:", default="Cardio", title="Rename") == "")
    fake.how = "gone"
    check("taken away by iOS: as Cancel", getText("Name:", default="A") [1] == 0)
    from aqt.qt import QLineEdit

    class Tags(QLineEdit):
        pass

    n = len(fake.calls)
    opened = []
    with mock.patch.object(GetTextDialog, "exec", lambda self: opened.append(self) or 1):  # (nobody taps in it here)
        nativeprompt._patch()
        getText("Tags:", edit=Tags())
        check("a field of its own kind: Anki's window", len(fake.calls) == n and len(opened) == 1, (len(fake.calls) - n, opened))
        kit.config.save({"native_prompts": False})
        getText("Name:", default="B")
        check("the switch off: Anki's window", len(fake.calls) == n and len(opened) == 2)
        kit.config.save({"native_prompts": True})
        fake.how = "never"
        check("iOS didn't show it: Anki's window after all", getText("Name:", default="C")[0] == "C" and len(opened) == 3 and fake.away_ == 1)
        getText("Name:", default="C")
        getText("Name:", default="C")
        check("... and after two of those, Anki's at once", len(fake.calls) == n + 2 and len(opened) == 5, (len(fake.calls) - n, len(opened)))

# --- Settings: no work under a scroll ------------------------------------------------------------------------
prefs = env.preferences()
ready = prefs.kioku_nav.warm
jobs, busy, clock = [], [True], [1000.0]
ready.timer.stop()
real = warm.time.monotonic
warm.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0])})
prefs.kioku_nav.busy = lambda: busy[0]
ready.todo = [lambda: jobs.append(1), lambda: jobs.append(2)]
ready.moved = clock[0]
for _ in range(20):
    clock[0] += 0.1
    ready._step()
check("no page is made ready while the list moves", not jobs)
busy[0] = False
for _ in range(9):
    clock[0] += 0.1
    ready._step()
check("... nor in the second after", not jobs, jobs)
for _ in range(4):
    clock[0] += 0.1
    ready._step()
check("... then one after another", jobs == [1, 2], jobs)
ready.timer.stop()
warm.time = time
prefs.close()

print(f"\n{N[0] - len(FAILS)} of {N[0]} passed")
sys.exit(1 if FAILS else 0)
