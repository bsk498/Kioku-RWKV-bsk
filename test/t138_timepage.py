"""-138, Remaining Time's page, on all its tabs with something on each:

- Its text: none is under 11 points on a phone at Text Size 85 % (393 points, 462 of the page's px), tables near 12.
- Whatever a finger can press answers over 44 points of height, and no control takes a tap from another's middle.
- It fits: at Text Size 85, 100 and 130 % and on its side no text is cut off, runs into another or makes the page or a
  table scroll sideways. On a computer the sizes are what they were.
- The range's buttons stay where they are as one is tapped, though the title beside them gets longer.
- A finger that goes along a chart reads it: the value stands over the chart, follows the finger, and is gone once it is
  lifted. Up and down the page scrolls. A tap still reads one value; a mouse reads as it moves. In every chart. A second
  finger on the page changes nothing for the first.

The window and its page are the real ones, beside a real collection (board135.py). RT_ADDONS: another copy of the
add-on. UI39_SCREEN is set here.

    KIOKU_APP=… KIOKU_REAL=… python3 t138_timepage.py
"""

import importlib
import os
import sys

os.environ["UI39_SCREEN"] = "462x1002"  # (the page's px at Text Size 85 %)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.argv = [sys.argv[0]]
sys.path.insert(0, HERE)
FAILS, COUNT = [], [0]


def check(name, ok, *detail):
    COUNT[0] += 1
    print(("ok   " if ok else "FAIL ") + name, *(() if ok else [str(d)[:900] for d in detail]), flush=True)
    if not ok:
        FAILS.append(name)


import board135  # noqa: E402

TABS = ("session", "days", "hours", "speed", "accuracy", "rwkv")
config = importlib.import_module("rt_rwkv.config")
b = board135.Board()
settings = {**config.get(), "daily_goal_minutes": 10}
config.get = lambda: settings
b.open("session", b.year(off=(*range(60, 75), 130, 131)))
page = b.view
check("(the page has what it is about)", page.locator("svg.chart").count() > 0 and b.dash.web.errors == [], b.dash.web.errors)

MEASURE = """(pt) => { const tab = document.querySelector('.tab.on'), main = document.querySelector('main');
  const out = {small: [], cut: [], over: [], axis: [], table: [], side: [document.documentElement.scrollWidth - innerWidth,
    main.scrollWidth - main.clientWidth, ...[...tab.querySelectorAll('table.t, .items')].map(t => t.scrollWidth - t.clientWidth)]};
  const texts = [], walk = document.createTreeWalker(tab, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) {
    const e = n.parentElement, r = document.createRange(), text = n.textContent.trim();
    if (!text || e.closest('title')) continue;
    r.selectNodeContents(n);
    const at = [...r.getClientRects()].filter(q => q.width), size = parseFloat(getComputedStyle(e).fontSize) * pt;
    if (!at.length) continue;
    if (e.closest('svg')) out.axis.push(size);
    if (e.closest('table')) out.table.push(size);
    if (size < 10.99) out.small.push([text.slice(0, 30), +size.toFixed(1)]);
    const card = e.closest('.card, .tile') || tab, c = card.getBoundingClientRect();
    at.forEach(q => { if (q.right > c.right - 2 || q.left < c.left + (card === tab ? 0 : 2)) out.cut.push(text.slice(0, 40)); texts.push([text, q, e]); });
  }
  texts.forEach(([t, a, e], i) => texts.slice(i + 1, i + 60).forEach(([u, q, f]) => {
    const near = e.closest('svg') && f.closest('svg') && Math.abs(a.top - q.top) < 3 ? 3 : 0;  // (two names on one axis)
    if (e !== f && a.left < q.right + near && q.left < a.right + near && a.top + 5 < q.bottom && q.top + 5 < a.bottom)
      out.over.push(t.slice(0, 30) + ' | ' + u.slice(0, 30)); }));
  return out; }"""
REACH = """(pt) => [...document.querySelectorAll('nav button, .tab.on button, .tab.on [role=button]')].filter(e => e.offsetParent).map(e => {
  scrollTo(0, 0);
  let r = e.getBoundingClientRect();
  if (r.bottom > innerHeight - 60) { scrollTo(0, r.top + scrollY - 400); r = e.getBoundingClientRect(); }
  const x = r.left + r.width / 2, y = r.top + r.height / 2, on = to => e.contains(document.elementFromPoint(x, to));
  let up = 0, down = 0;
  while (up < 80 && on(y - up - 1)) up++;
  while (down < 80 && on(y + down + 1)) down++;
  return [e.textContent.trim().slice(0, 24) || e.ariaLabel, on(y) ? (up + down + 1) * pt : 0]; })"""


def widen(width):
    b.dash.web.wide = width
    for _ in range(3):  # (the page says its width, and is drawn for it)
        b.settle()
        page.wait_for_timeout(80)


def go(tab):
    b.tab(tab)
    b.settle(5)
    page.evaluate("scrollTo(0, 0)")


def pick(days):
    b.tap(page.locator(".tab.on .seg", has_text=f"{days}d"))
    b.settle(5)


def views():
    """Each tab, Days also with its longer ranges."""
    for tab in TABS:
        go(tab)
        yield tab
        if tab == "days":
            for days in (90, 365):
                pick(days)
                yield f"days, {days}d"
            pick(30)


# --- each tab, at each size of the page's text ------------------------------------------------------------------------------
for width, what in ((462, "Text Size 85 %"), (393, "100 %"), (302, "130 %"), (1002, "on its side")):
    widen(width)
    pt = 393 / width if width < 600 else 852 / width
    row = page.locator("nav .row").evaluate("e => e.scrollWidth - e.clientWidth")
    check(f"{what}: all tabs in sight", row <= 1, row)
    small, off, low, axis, table = [], [], [], set(), set()
    for view in views():
        got = page.evaluate(MEASURE, pt)
        small += [(view, *s) for s in got["small"]]
        off += [(view, k, got[k]) for k in ("cut", "over") if got[k]] + ([(view, "wider", got["side"])] if max(got["side"]) > 1 else [])
        low += [(view, *r) for r in page.evaluate(REACH, pt) if r[1] < 43.9]
        axis |= {round(a, 1) for a in got["axis"]}
        table |= {round(a, 1) for a in got["table"]}
    check("... no text under 11 points", not small, small[:20])
    check("... tables near 12, all of an axis one size", table and min(table) >= 11 and max(table) >= 11.8 and len(axis) == 1, table, axis)
    check("... nothing cut off, over another or wider than its card", not off, off)
    check("... each control answers over 44 points of height", not low, low)

# --- the range's buttons -------------------------------------------------------------------------------------------------------
for width in (462, 393):
    widen(width)
    go("days")
    where = []
    for days in (30, 90, 365, 30):
        pick(days)
        r = page.locator(".tab.on .segs").evaluate("e => { const r = e.getBoundingClientRect(); return [r.left, r.top]; }")
        where.append(r)
    check(f"{width} px: 30d, 90d and 365d stand where they stood", max(abs(x - where[0][0]) + abs(y - where[0][1]) for x, y in where) < 6, where)

# --- a finger along a chart ------------------------------------------------------------------------------------------------------
widen(462)
cdp = page.context.new_cdp_session(page)
SAID = """() => { const t = document.querySelectorAll('.rt-tip'), r = t.length && t[0].getBoundingClientRect(),
  lit = [...document.querySelectorAll('svg.chart .on')], l = lit.length && lit[0].getBoundingClientRect(), nav = document.querySelector('nav');
  return t.length ? {n: t.length, text: t[0].textContent, left: r.left, top: r.top, right: r.right, bottom: r.bottom,
    at: l && l.left + l.width / 2, lit: lit.length, line: document.querySelectorAll('svg .at').length, nav: nav.getBoundingClientRect().bottom}
    : lit.length || document.querySelector('svg .at') ? {n: 0, lit: lit.length} : null; }"""


def touch(kind, x=None, y=None):
    cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if x is None else [{"x": x, "y": y}]})
    page.wait_for_timeout(20)


def said():
    return page.evaluate(SAID)


def chart(i, at=300):
    """Where the tab's chart is, scrolled to that height."""
    svg = page.locator(".tab.on svg.chart").nth(i)
    svg.evaluate("(e, at) => scrollTo(0, e.getBoundingClientRect().top + scrollY - at)", at)
    page.wait_for_timeout(60)
    return svg.evaluate("e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }")


def lift(kind="touchEnd"):
    """After a moment: one that lets go in full flight is a fling to Chromium, which swallows the next tap to stop it."""
    page.wait_for_timeout(120)
    touch(kind)


def slide(i, begins, ends, at=300, down=0.6, steps=16):
    """What was said on the way. The finger stays down."""
    left, top, width, height = chart(i, at)
    y, out = top + height * down, []
    touch("touchStart", left + width * begins, y)
    for k in range(1, steps + 1):
        x = left + width * (begins + (ends - begins) * k / steps)
        touch("touchMove", x, y + k % 3)
        out.append((x, y, said()))
    page.wait_for_timeout(80)
    touch("touchMove", x, y + k % 3)
    return out


def first(told):
    return told and told["n"] and told["text"].split("\n")[0]


go("days")
pick(365)
for i, name in enumerate(("bars", "a line", "the other line")):
    way = slide(i, 0.2, 0.9)
    heard = [first(s) for _, _, s in way if s]
    check(f"365 days, {name}: a finger along it reads week after week", len(set(heard)) >= 12 and all(h.startswith("Week of ") for h in heard), heard)
    near = [abs(s["at"] - x) for x, _, s in way if s]
    check("... the one that it is on", near and max(near) < 9, near)
    over = [(s["bottom"] - y, s["left"], s["right"], s["top"] - s["nav"]) for _, y, s in way if s]
    check("... said over the finger and on the screen", all(d < -20 and x0 >= 5 and x1 <= 457 and up >= 5 for d, x0, x1, up in over), over)
    check("... one at a time, lit in the chart", all(s["n"] == 1 and s["lit"] == 1 and s["line"] == (1 if i else 0) for _, _, s in way if s))
    lift()
    check("... and gone once it is lifted", said() is None, said())
way = slide(0, 0.9, 0.2)
check("... from the right too", len({first(s) for _, _, s in way if s}) >= 12)
lift("touchCancel")
check("... gone when iOS takes the finger, for its swipe back", said() is None, said())
way = slide(0, 0.2, 0.7, at=60)
inside = [(s["left"], s["right"], x, s["top"] - s["nav"]) for x, _, s in way if s]
check("a chart at the top of the screen: beside the finger, not under the tabs", inside and all(up >= 5 and not l + 6 < x < r - 6 for l, r, x, up in inside), inside)
lift()
empty = {s["text"] for _, _, s in slide(0, 0.7, 0.95, steps=60) if s and "No study" in s["text"]}
lift()
check("a week without study says so", len(empty) == 1 and next(iter(empty)).startswith("Week of "), empty)

left, top, width, height = chart(0)
before = page.evaluate("scrollY")
touch("touchStart", left + width / 2, top + height * 0.7)
heard = []
for k in range(1, 13):
    touch("touchMove", left + width / 2 + k, top + height * 0.7 - 14 * k)
    heard.append(said())
touch("touchEnd")
page.wait_for_timeout(300)
check("up and down: the page scrolls and nothing is said", page.evaluate("scrollY") - before > 80 and not any(heard), page.evaluate("scrollY") - before, heard)

# (a thumb that rests on the page, or a second finger on the chart)
for name, where in (("on the chart", (left + width * 0.9, top + 60)), ("under it", (231, 940))):
    way = slide(0, 0.2, 0.5)
    left, top, width, height = chart(0)
    y, was = top + height * 0.6, first(way[-1][2])

    def fingers(kind, *at):
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": to, "id": i} for i, x, to in at]})
        page.wait_for_timeout(40)
        return said()

    fingers("touchStart", (0, left + width * 0.5, y), (1, *where))
    both = fingers("touchMove", (0, left + width * 0.65, y), (1, *where))
    one = fingers("touchEnd", (1, *where))  # (touchEnd: those that are lifted)
    on = fingers("touchMove", (0, left + width * 0.8, y))
    check(f"a second finger {name}: the first reads on", None not in (both, one, on) and len({was, first(both), first(on)}) == 3 and first(one) == first(both)
          and abs(on["at"] - left - width * 0.8) < 9, was, both, one, on)
    lift()
    check("... and the value is gone once it is lifted", said() is None, said())
    slide(0, 0.2, 0.5)
    fingers("touchStart", (0, left + width * 0.5, y), (1, *where))
    gone = fingers("touchEnd", (0, left + width * 0.5, y))
    check("... also when the other one stays", gone is None and fingers("touchMove", (1, where[0] - 30, where[1])) is None, gone, said())
    lift()
    page.touchscreen.tap(231, 960)
    page.wait_for_timeout(60)

slide(0, 0.3, 0.5)
b.dash._fill("days")
b.settle()
touch("touchMove", left + width * 0.6, top + 90)
check("drawn again under a finger: nothing stays behind", said() is None and b.dash.web.errors == [], said(), b.dash.web.errors)
lift()

left, top, width, height = chart(0)
page.touchscreen.tap(left + width * 0.5, top + height * 0.7)
page.wait_for_timeout(60)
tapped = said()
check("a tap reads the week that it is on", tapped and first(tapped).startswith("Week of ") and abs(tapped["at"] - left - width * 0.5) < 5, tapped)
page.touchscreen.tap(left + width * 0.7, top + height * 0.7)
page.wait_for_timeout(60)
check("... another one the next", said()["n"] == 1 and first(said()) != first(tapped), said())
page.touchscreen.tap(231, top + height + 40)
page.wait_for_timeout(60)
check("... and one beside the chart takes it away", said() is None, said())

heard = {}
for tab in TABS:
    go(tab)
    for i in range(page.locator(".tab.on svg.chart").count()):
        told = {s["text"] for _, _, s in slide(i, 0.1, 0.98) if s and s["n"] == 1}
        lift()
        heard[f"{tab} {i}"] = (len(told), said())
check("every chart on every tab is read by a finger", len(heard) == 15 and all(n >= 3 and after is None for n, after in heard.values()), heard)
go("hours")
way = slide(1, 0.1, 0.9)
lift()
both = [s for _, _, s in way if s and "All answers: " in s["text"] and "\nReviews: " in s["text"]]
check("two lines in a chart: both of an hour are said, the hour once", both and all(s["text"].count("M\n") == 1 and s["lit"] == 2 for s in both), way[-1])

# --- a mouse ------------------------------------------------------------------------------------------------------------------------
go("days")
left, top, width, height = chart(0)
heard = []
for k in range(8):
    page.mouse.move(left + width * (0.3 + k / 12), top + height * 0.5)
    heard.append(first(said()))
check("a mouse reads as it moves over a chart", len(set(heard)) == 8 and None not in heard, heard)
check("... and the browser's own box doesn't come as well", page.locator(".tab.on svg.chart").first.locator("title").count() == 0)
page.mouse.move(left + width * 0.3, top - 60)
check("... gone beside it", said() is None, said())
names = page.locator(".tab.on svg.chart").evaluate_all("s => s.map(e => [e.getAttribute('role'), e.getAttribute('aria-label')])")
check("VoiceOver: each chart is a picture with a sentence", all(r == "img" and n.endswith(".") and len(n) > 20 for r, n in names), names)
check("no error on the page", b.dash.web.errors == [], b.dash.web.errors)

print(f"{COUNT[0] - len(FAILS)} of {COUNT[0]} passed", FAILS or "")
sys.stdout.flush()
os._exit(bool(FAILS))
